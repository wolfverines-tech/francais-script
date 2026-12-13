"""
Tests de la transcription code → blocs → code, et des deux corrections
du langage trouvées en l'écrivant (pour à pas négatif, texte + nombre).

    python -m fs_v8.tests.test_blocs
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from ..blocs_transcription import expr, transcrire
from ..noyau.parseur import parser
from ..noyau.cible import obtenir_cible
from ..backends.backend_base import obtenir_backend

EXEMPLES = Path(__file__).parent.parent / "exemples"

TORTURE = '''#cible PC

LIMITE = 10
NOM = "Fab \\"le maker\\"\\nligne 2\\t(tab)"

fonction calcul(a, b, c)
    x = a - (b - c)
    y = a - b - c
    z = (a + b) * c - -a
    w = a / (b * c) + a % b
    si non (a > b) et (b <= c ou c == 3) alors
        retourner x + y * z
    sinon
        si a == 1 alors
            retourner -(x - y)
        sinon
            si (a < b) == (b < c) alors
                retourner 0.5 * w
            fin
        fin
    fin
    retourner
fin

fonction au_demarrage()
    afficher(NOM)
    afficher(calcul(7, 3, 2))
    afficher(calcul(1, 5, 3))
    afficher(calcul(2, 5, 9))
    l = [1, 2 + 3, "a"]
    afficher(l[1] * 2)
    pour i de LIMITE à 0 pas -3 faire
        afficher(i)
    fin
    n = 0
    tantque n < 3 et non (n == 99) faire
        n = n + 1
    fin
    afficher(n)
fin
'''

POUR_ET_TEXTE = '''#cible {cible}
fonction au_demarrage()
    s = ""
    pour i de 10 à 0 pas -3 faire
        s = s + i + " "
    fin
    afficher(s)
    p = -2
    s = ""
    pour i de 5 à 1 pas p faire
        s = s + i + " "
    fin
    afficher(s)
    s = ""
    pour i de 1 à 9 pas 4 faire
        s = s + i + " "
    fin
    afficher(s)
    a = 2
    b = 3
    afficher(a + b)
fin
'''
ATTENDU = ["10 7 4 1 ", "5 3 1 ", "1 5 9 ", "5"]


def compiler(code):
    prog = parser(code)
    res = obtenir_backend(obtenir_cible(prog.cible)).compiler(prog)
    assert res.succes, res.erreurs
    return res


def empreinte(code):
    """Ce qui doit être identique : le .hex (PIC), ou le code produit
    sans ses commentaires."""
    res = compiler(code)
    if "hex" in res.metadonnees:
        return res.metadonnees["hex"]
    return [l for l in res.code_source.splitlines()
            if not l.lstrip().startswith("#")]


def executer_pc(code_fs):
    chemin = os.path.join(tempfile.mkdtemp(), "prog.py")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(compiler(code_fs).code_source)
    return subprocess.run([sys.executable, chemin], capture_output=True,
                          text=True, encoding="utf-8", timeout=30,
                          env=dict(os.environ, PYTHONIOENCODING="utf-8"))


class TestExpressions(unittest.TestCase):
    """Le rédacteur d'expressions respecte les priorités du langage."""

    CAS = ["a - (b - c)", "a - b - c", "(a + b) * c - -a", "a / (b * c)",
           "a % b + 1", "non (a > b) et (b <= c ou c == 3)",
           "(a < b) == (b < c)", "-(x - y)", "non a", "-a * b",
           "f(a + 1, \"x\") + l[2 * i]", "[1, 2 + 3, \"a\"]",
           "a ou b et c", "(a ou b) et c", "2.5 * 4 - 1.25",
           '"guillemet \\" et \\\\ et \\n"']

    def test_aller_retour_exact(self):
        for t in self.CAS:
            with self.subTest(expression=t):
                src = f"#cible PC\nfonction f(a, b, c, x, y, i, l)\n" \
                      f"    r = {t}\nfin\n"
                noeud = parser(src).fonctions[0].corps[0].valeur
                reecrit = expr(noeud)
                src2 = src.replace(f"r = {t}", f"r = {reecrit}")
                self.assertEqual(empreinte(src), empreinte(src2), reecrit)

    def test_parentheses_seulement_utiles(self):
        n = parser("#cible PC\nfonction f(a, b, c)\n    r = a + b * c\nfin\n"
                   ).fonctions[0].corps[0].valeur
        self.assertEqual(expr(n), "a + b * c")


class TestTranscription(unittest.TestCase):

    def test_structure(self):
        t = transcrire((EXEMPLES / "variateur_pic877a.fsp").read_text(
            encoding="utf-8"))
        self.assertEqual(t.cible, "PIC16F877A")
        chapeaux = [g.chapeau.ident for g in t.groupes]
        self.assertEqual(chapeaux[0], "programme")
        self.assertIn("quand_demarrage", chapeaux)
        self.assertIn("quand_toujours", chapeaux)
        self.assertIn(["au_minuterie", ""],
                      [g.chapeau.valeurs for g in t.groupes])

    def test_programme_errone(self):
        with self.assertRaises(Exception):
            transcrire("#cible PC\nfonction f(\n")


def _affichage():
    try:
        import tkinter
        tkinter.Tk().destroy()
        return True
    except Exception:
        return False


@unittest.skipUnless(_affichage(), "pas d'affichage graphique")
class TestAllerRetourBlocs(unittest.TestCase):
    """code → blocs → code se compile EXACTEMENT comme l'original."""

    @classmethod
    def setUpClass(cls):
        import tkinter as tk
        from ..vue_blocs import VueBlocs
        cls.racine = tk.Tk()
        cls.vue = VueBlocs(cls.racine)

    @classmethod
    def tearDownClass(cls):
        cls.racine.destroy()

    def regenerer(self, code):
        self.vue.charger_code(code)
        return self.vue.generer_code()

    def test_tous_les_exemples(self):
        for f in sorted(EXEMPLES.glob("*.fsp")):
            with self.subTest(exemple=f.name):
                src = f.read_text(encoding="utf-8")
                self.assertEqual(empreinte(self.regenerer(src)),
                                 empreinte(src))

    def test_torture_compilation_et_execution(self):
        regen = self.regenerer(TORTURE)
        self.assertEqual(empreinte(regen), empreinte(TORTURE))
        a, b = executer_pc(TORTURE), executer_pc(regen)
        self.assertEqual(a.stdout, b.stdout, b.stderr)
        self.assertIn("10\n7\n4\n1\n", a.stdout)

    def test_sinon_et_imbrication(self):
        self.vue.charger_code((EXEMPLES / "calculatrice_fenetre.fsp")
                              .read_text(encoding="utf-8"))
        sinons = [b for b in self.vue.blocs if b.definition.id == "sinon"]
        self.assertTrue(sinons)
        # le « si » qui précède chaque « sinon » l'englobe
        for s in sinons:
            si = max((b for b in self.vue.blocs if b.definition.id == "si"
                      and abs(b.x - s.x) <= 5 and b.y < s.y),
                     key=lambda b: b.y)
            self.assertGreater(si.y + si.hauteur, s.y + s.hauteur)


class TestCorrectionsLangage(unittest.TestCase):
    """pour à pas négatif : borne incluse ; texte + nombre entre variables."""

    def test_pc(self):
        r = executer_pc(POUR_ET_TEXTE.format(cible="PC"))
        self.assertEqual(r.stdout.splitlines(), ATTENDU, r.stderr)

    def test_esp32_et_pico(self):
        from ..simulateur_ecran import Simulateur
        for cible, plateforme in (("ESP32-DevKit", "esp32"),
                                  ("RP2040-Pico", "rp2")):
            with self.subTest(cible=cible):
                code = compiler(POUR_ET_TEXTE.format(cible=cible)).code_source
                sortie = []
                sim = Simulateur(sortie=sortie.append, avec_ecran=False,
                                 plateforme=plateforme)
                sim.lancer(code)
                for _ in range(40):
                    if len(sortie) >= len(ATTENDU):
                        break
                    time.sleep(0.05)
                sim.arreter()
                self.assertEqual(sortie, ATTENDU)

    def test_pic_refuse_le_pas_negatif(self):
        prog = parser("#cible PIC16F628A\nfonction au_demarrage()\n"
                      "    pour i de 9 à 1 pas -1 faire\n"
                      "        basculer_pin(RB0)\n    fin\nfin\n")
        res = obtenir_backend(obtenir_cible("PIC16F628A")).compiler(prog)
        self.assertFalse(res.succes)
        self.assertIn("constante positive", " ".join(res.erreurs))


if __name__ == "__main__":
    unittest.main(verbosity=2)
