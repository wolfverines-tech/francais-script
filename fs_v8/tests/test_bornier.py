"""
Tests du bornier : un réglage posé devient un réglage pilotable
================================================================

    python -m pytest fs_v8/tests/test_bornier.py

Ces tests ne regardent que le code produit — ils ne demandent ni Établi
ni bouton physique. La preuve complète, bornier et appli en marche, est
dans essai-bornier.py à la racine des sources.
"""
from __future__ import annotations

import unittest

from ..backends.backend_base import obtenir_backend
from ..backends.runtime_bornier import FONCTIONS_BORNIER
from ..noyau.cible import obtenir_cible
from ..noyau.parseur import parser
from ..noyau.validation import valider


def compiler(code):
    prog = parser(code)
    rapport = valider(prog)
    assert rapport.valide(), [str(e) for e in rapport.erreurs()]
    res = obtenir_backend(obtenir_cible("PC")).compiler(prog)
    assert res.succes, res.erreurs
    return res.code_source


AVEC_REGLAGES = """#cible PC

fonction creer_interface()
    creer_fenetre("Variateur", 320, 200)
    vitesse = creer_slider(0, 240, 120, 16, 40, 280, au_changement_vitesse)
    consigne = creer_compteur(5, 30, 20, 16, 100, 80, au_changement_consigne)
fin

fonction au_changement_vitesse()
    afficher("vitesse ", lire_valeur(vitesse))
fin

fonction au_changement_consigne()
    afficher("consigne ", lire_valeur(consigne))
fin

fonction au_demarrage()
    creer_interface()
fin
"""

SANS_REGLAGE = """#cible PC

fonction creer_interface()
    creer_fenetre("Bonjour", 240, 120)
    message = creer_etiquette("Salut", 16, 16)
fin

fonction au_demarrage()
    creer_interface()
fin
"""

SANS_FENETRE = """#cible PC

fonction au_demarrage()
    afficher("bonjour")
fin
"""


class TestRuntimeAjoute(unittest.TestCase):
    """Le runtime n'arrive que là où il sert."""

    def test_present_avec_des_reglages(self):
        code = compiler(AVEC_REGLAGES)
        self.assertIn("class _FsBornier", code)
        self.assertIn("_fs_bornier_brancher()", code)

    def test_absent_sans_reglage(self):
        code = compiler(SANS_REGLAGE)
        self.assertNotIn("_FsBornier", code)
        self.assertNotIn("_fs_bornier_brancher", code)

    def test_absent_sans_fenetre(self):
        code = compiler(SANS_FENETRE)
        self.assertNotIn("_FsBornier", code)

    def test_branche_avant_la_boucle_de_fenetre(self):
        principal = compiler(AVEC_REGLAGES).split("if __name__")[-1]
        self.assertIn("_fs_bornier_brancher()", principal)
        self.assertLess(principal.index("_fs_bornier_brancher()"),
                        principal.index("_fs_lancer_gui()"))

    def test_les_deux_sortes_de_reglage_declenchent(self):
        for fonction in FONCTIONS_BORNIER:
            with self.subTest(fonction=fonction):
                self.assertIn(fonction, ("creer_slider", "creer_compteur"))


class TestCodeValide(unittest.TestCase):
    """Le programme produit reste du Python correct."""

    def test_compile_sans_erreur(self):
        for nom, source in (("avec", AVEC_REGLAGES), ("sans", SANS_REGLAGE)):
            with self.subTest(programme=nom):
                compile(compiler(source), "programme.py", "exec")

    def test_sans_bibliotheque_a_installer(self):
        """Rien d'autre que la bibliothèque standard."""
        code = compiler(AVEC_REGLAGES)
        debut = code.index("class _FsBornier")
        bloc = code[code.index("# ─── Le bornier"):debut]
        for ligne in bloc.splitlines():
            if ligne.startswith("import "):
                module = ligne.split()[1]
                self.assertIn(module, ("base64", "json", "os", "socket",
                                       "struct", "threading", "time"))


class TestDeclaration(unittest.TestCase):
    """Les réglages portent leur plage, sans qu'on ait rien écrit."""

    def test_le_curseur_garde_sa_plage(self):
        code = compiler(AVEC_REGLAGES)
        # le runtime prend mini/maxi des arguments mêmes du curseur
        self.assertIn("_fs_declarer_reglage(_fs_placer(w, x, y, largeur),\n"
                      "                                mini, maxi, valeur, "
                      "action)", code)
        self.assertIn("creer_slider(0, 240, 120, 16, 40, 280", code)
        self.assertIn("creer_compteur(5, 30, 20, 16, 100, 80", code)

    def test_le_nom_de_la_variable_devient_le_titre(self):
        code = compiler(AVEC_REGLAGES)
        espace = {}
        debut = code.index("def _fs_bornier_titre")
        fin = code.index("def _fs_bornier_brancher")
        exec(code[debut:fin], espace)
        titre = espace["_fs_bornier_titre"]
        self.assertEqual(titre("vitesse"), "Vitesse")
        self.assertEqual(titre("vitesse_moteur"), "Vitesse moteur")
        self.assertEqual(titre("curseur_1"), "Curseur 1")

    def test_un_reglage_declare_garde_son_action(self):
        espace = {"_fs_reglages": []}
        code = compiler(AVEC_REGLAGES)
        debut = code.index("def _fs_declarer_reglage")
        fin = code.index("def creer_fenetre")
        exec(code[debut:fin], espace)
        temoin = object()
        espace["_fs_declarer_reglage"](temoin, 0, 240, 120, "au_changement")
        r = espace["_fs_reglages"][0]
        self.assertEqual((r["mini"], r["maxi"], r["depart"]), (0, 240, 120))
        self.assertEqual(r["action"], "au_changement")
        self.assertIsNone(r["nom"])


if __name__ == "__main__":
    unittest.main()
