"""Tests de la sonde Français'Script 11 : pas à pas, points d'arrêt,
variables, saisie, repérage des lignes."""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ..noyau.parseur import parser
from ..noyau.validation import valider
from ..backends.backend_base import obtenir_backend
from ..pas_a_pas import instrumenter, lire_message

PROGRAMME = '''#cible PC
variable total = 0

fonction carre_de(n)
    r = n * n
    retourner r
fin

fonction au_demarrage()
    pour i de 1 à 3 faire
        total = total + carre_de(i)
    fin
    afficher("Total : " + total)
    nom = demander("Ton prénom ?")
    afficher("Bonjour " + nom)
fin
'''


def compiler(code, marquer=True):
    p = parser(code)
    r = valider(p)
    b = obtenir_backend(r.cible)
    b.marquer_lignes = marquer
    return b.compiler(p).code_source


def executer(code_py, ordres, reponse="Fabrice"):
    """Lance le programme, répond aux arrêts dans l'ordre donné."""
    f = Path(tempfile.gettempdir()) / "fs_test_pas.py"
    f.write_text(code_py, encoding="utf-8")
    proc = subprocess.Popen([sys.executable, str(f)], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8")
    arrets, sortie, fin = [], [], None
    ordres = list(ordres)
    for ligne in proc.stdout:
        m = lire_message(ligne)
        if m is None:
            sortie.append(ligne.rstrip("\n"))
            continue
        genre, d = m
        if genre == "PAS":
            arrets.append(d)
            proc.stdin.write((ordres.pop(0) if ordres else "continuer") + "\n")
            proc.stdin.flush()
        elif genre == "SAISIE":
            proc.stdin.write(reponse + "\n")
            proc.stdin.flush()
        elif genre == "FIN":
            fin = d
    proc.wait(timeout=20)
    proc.stdin.close()
    proc.stdout.close()
    return arrets, sortie, fin


class TestMarquage(unittest.TestCase):
    def test_lignes_marquees(self):
        py = compiler(PROGRAMME)
        self.assertIn("r = (n * n)  # @L5", py.replace("_fs_plus", ""))
        self.assertIn("# @L10", py)

    def test_sans_marquage_par_defaut(self):
        self.assertNotIn("# @L", compiler(PROGRAMME, marquer=False))


class TestPasAPas(unittest.TestCase):
    def test_suivant_et_entrer(self):
        py = instrumenter(compiler(PROGRAMME), pas_a_pas=True)
        arrets, sortie, fin = executer(
            py, ["suivant", "pas", "pas", "suivant", "continuer"])
        lignes = [a["ligne"] for a in arrets]
        self.assertEqual(lignes, [10, 11, 5, 6, 10])
        self.assertEqual(arrets[2]["fonction"], "carre_de")
        self.assertEqual(arrets[2]["locales"], {"n": "1"})
        self.assertIn("Total : 14", sortie)
        self.assertIn("Bonjour Fabrice", sortie)
        self.assertEqual(fin["globales"]["total"], "14")
        self.assertEqual(fin["globales"]["nom"], '"Fabrice"')

    def test_sortir(self):
        py = instrumenter(compiler(PROGRAMME), pas_a_pas=True)
        arrets, _, _ = executer(py, ["suivant", "pas", "sortir", "continuer"])
        self.assertEqual([a["ligne"] for a in arrets], [10, 11, 5, 10])

    def test_point_arret(self):
        py = instrumenter(compiler(PROGRAMME), pas_a_pas=True, points=[13])
        arrets, _, _ = executer(py, ["continuer", "continuer"])
        self.assertEqual([a["ligne"] for a in arrets], [10, 13])
        self.assertEqual(arrets[1]["globales"]["total"], "14")

    def test_stop(self):
        py = instrumenter(compiler(PROGRAMME), pas_a_pas=True)
        arrets, sortie, _ = executer(py, ["stop"])
        self.assertEqual(len(arrets), 1)
        self.assertNotIn("Total : 14", sortie)


class TestExecutionNormale(unittest.TestCase):
    def test_variables_en_fin(self):
        py = instrumenter(compiler(PROGRAMME), pas_a_pas=False)
        arrets, sortie, fin = executer(py, [])
        self.assertEqual(arrets, [])
        self.assertEqual(sortie[:2], ["Total : 14", "Ton prénom ?"])
        self.assertEqual(fin["globales"]["total"], "14")

    def test_message_ordinaire(self):
        self.assertIsNone(lire_message("bonjour\n"))
        self.assertEqual(lire_message('\x1eFIN {"globales": {}}\n'),
                         ("FIN", {"globales": {}}))


class TestErreurs(unittest.TestCase):
    def test_traduction(self):
        from ..ide_simple import IDESimple
        t = IDESimple._traduire_erreur
        self.assertEqual(t("ZeroDivisionError: division by zero"),
                         "division par zéro")
        self.assertIn("« x » est inconnu",
                      t("NameError: name 'x' is not defined"))


if __name__ == "__main__":
    unittest.main()
