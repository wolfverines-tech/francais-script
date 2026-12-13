"""
Tests de non-régression Français'Script v8.1
=============================================

Chaque test verrouille un bug réellement rencontré pendant le
développement de la v8.1. Aucun écran requis.

    python3 -m fs_v8.tests.test_v81
"""
from __future__ import annotations

import unittest

from ..noyau.parseur import parser
from ..noyau.validation import valider
from ..noyau.cible import lister_cibles, obtenir_cible
from ..backends.backend_base import obtenir_backend
from ..designer_pc import WidgetModele
from ..vue_cablage import analyser_cablage, bandes_resistance
from ..wizard_nouveau_projet import MODELES, generer_code, nom_valide


def compiler(code: str):
    prog = parser(code)
    rapport = valider(prog)
    assert rapport.valide(), [str(e) for e in rapport.erreurs()]
    cible = obtenir_cible(prog.cible) if hasattr(prog, "cible") else None
    import re
    nom = re.search(r"#cible\s+(\S+)", code).group(1)
    return obtenir_backend(obtenir_cible(nom)).compiler(prog)


class TestDesignerPC(unittest.TestCase):
    """Bug : le code du Designer était refusé ou plantait à l'exécution."""

    def _programme(self, *widgets):
        corps = "".join("    " + w.code_fs() for w in widgets)
        return ("#cible PC\n\nfonction au_demarrage()\n"
                '    creer_fenetre("Test", 300, 200)\n' + corps + "fin\n"
                "\nfonction au_clic_b()\n    afficher(\"ok\")\nfin\n")

    def test_pas_d_arguments_nommes(self):
        w = WidgetModele(1, "slider", "s", 10, 20, 180, 32,
                         {"min": 0, "max": 10, "defaut": 5})
        self.assertNotIn("=", w.code_fs().split("=", 1)[1])

    def test_positions_transmises(self):
        w = WidgetModele(1, "etiquette", "e", 42, 77, proprietes={"texte": "x"})
        self.assertIn("42, 77", w.code_fs())

    def test_tous_les_widgets_compilent(self):
        widgets = [
            WidgetModele(1, "etiquette", "e", 1, 1, proprietes={"texte": "a"}),
            WidgetModele(2, "champ_texte", "c", 1, 1, proprietes={}),
            WidgetModele(3, "bouton", "b", 1, 1,
                         proprietes={"texte": "OK", "action": "au_clic_b"}),
            WidgetModele(4, "case_a_cocher", "k", 1, 1, proprietes={}),
            WidgetModele(5, "slider", "s", 1, 1, proprietes={}),
            WidgetModele(6, "liste_deroulante", "l", 1, 1,
                         proprietes={"options": "A, B"}),
        ]
        res = compiler(self._programme(*widgets))
        self.assertTrue(res.succes)

    def test_runtime_gui_present_si_fenetre(self):
        res = compiler(self._programme(
            WidgetModele(1, "etiquette", "e", 1, 1, proprietes={})))
        self.assertIn("def creer_etiquette", res.code_source)
        self.assertIn("_fs_lancer_gui()", res.code_source)
        compile(res.code_source, "<pc>", "exec")

    def test_pas_de_tkinter_sans_fenetre(self):
        res = compiler('#cible PC\n\nfonction au_demarrage()\n'
                       '    afficher("x")\nfin\n')
        self.assertNotIn("tkinter", res.code_source)


class TestCablage(unittest.TestCase):

    def test_convention_pic16_pin_egal_rb(self):
        s = analyser_cablage("#cible PIC16F84A\nconfigurer_pin(0, SORTIE)")
        self.assertEqual(s.broches[0].physique[:2], (6, "RB0"))

    def test_constantes_resolues(self):
        s = analyser_cablage("#cible PIC16F84A\nLED = 3\nallumer_pin(LED)")
        self.assertEqual(s.broches[0].nom, "LED")
        self.assertEqual(s.broches[0].physique[1], "RB3")

    def test_codes_couleur(self):
        noms = lambda o: [n for n, _ in bandes_resistance(o)]
        self.assertEqual(noms(330), ["orange", "orange", "marron", "or"])
        self.assertEqual(noms(10_000), ["marron", "noir", "orange", "or"])
        self.assertEqual(noms(220), ["rouge", "rouge", "marron", "or"])

    def test_esp32_entree_seule_en_sortie(self):
        s = analyser_cablage("#cible ESP32-DevKit\nconfigurer_pin(35, SORTIE)")
        self.assertTrue(any(n == "err" and "entrée seule" in t
                            for n, t in s.avertissements))

    def test_quartz_seulement_sans_oscillateur_interne(self):
        self.assertTrue(analyser_cablage("#cible PIC16F84A\n").quartz)
        self.assertFalse(analyser_cablage("#cible PIC16F628A\n").quartz)

    def test_pic_sans_adc(self):
        s = analyser_cablage("#cible PIC16F84A\nlire_adc(1)")
        self.assertTrue(any("ADC" in t for n, t in s.avertissements
                            if n == "err"))


class TestWizard(unittest.TestCase):
    """Chaque modèle de départ proposé doit compiler."""

    def test_toutes_combinaisons_compilables(self):
        for c in lister_cibles():
            if obtenir_backend(c) is None:
                continue  # PIC12 : backend prévu en v10
            for m in MODELES:
                if m.compatible(c):
                    with self.subTest(cible=c.nom, modele=m.id):
                        res = compiler(generer_code(m.id, c.nom, "essai"))
                        self.assertTrue(res.succes)

    def test_schema_sans_erreur(self):
        for c in lister_cibles():
            for m in MODELES:
                if m.compatible(c):
                    s = analyser_cablage(generer_code(m.id, c.nom, "x"))
                    errs = [t for n, t in s.avertissements if n == "err"]
                    self.assertEqual(errs, [], f"{c.nom}/{m.id}")

    def test_noms_de_projet(self):
        self.assertIsNone(nom_valide("clignotant"))
        self.assertIsNone(nom_valide("été_2026"))
        self.assertIsNotNone(nom_valide("mon projet"))
        self.assertIsNotNone(nom_valide(""))


class TestCompatibiliteWindows(unittest.TestCase):
    """Bug : sous Windows (Tk 8.6), les emojis U+1F… s'affichent « □□ »."""

    def test_aucun_emoji_hors_plan_de_base(self):
        from pathlib import Path
        from ..outils_icones import FICHIERS_UI, hors_bmp
        base = Path(__file__).parent.parent
        for nom in FICHIERS_UI:
            with self.subTest(fichier=nom):
                texte = (base / nom).read_text(encoding="utf-8")
                self.assertEqual(hors_bmp(texte), set())

    def test_tous_les_open_precisent_l_encodage(self):
        """Bug : sous Windows, open() sans encoding lit en cp1252."""
        import re
        from pathlib import Path
        base = Path(__file__).parent.parent
        fautifs = []
        for f in base.rglob("*.py"):
            for n, ligne in enumerate(f.read_text(encoding="utf-8")
                                      .splitlines(), 1):
                if "# carte MicroPython" in ligne:
                    continue          # code exécuté sur la carte (UTF-8)
                code = ligne.split("#")[0]
                if re.search(r"(?<![\w.])open\(", code) \
                        and "encoding" not in code and "os.devnull" not in code \
                        and "open_osfhandle" not in code \
                        and not re.search(r"""['"][rwa]b['"]""", code) \
                        and not code.rstrip().endswith(","):
                    fautifs.append(f"{f.name}:{n}")
        self.assertEqual(fautifs, [])

    def test_bat_en_fins_de_ligne_windows(self):
        """Un .bat en fins de ligne Unix se comporte mal dans cmd.exe."""
        from pathlib import Path
        bat = Path(__file__).parent.parent.parent / "construire_exe.bat"
        if not bat.exists():
            self.skipTest("construire_exe.bat absent (paquet seul)")
        brut = bat.read_bytes()
        self.assertEqual(brut.count(b"\n"), brut.count(b"\r\n"))

    def test_commande_executer_hors_exe(self):
        import sys
        from pathlib import Path
        from ..chemins import commande_executer
        self.assertEqual(commande_executer(Path("a.py"))[0], sys.executable)
        self.assertNotIn("--executer", commande_executer(Path("a.py")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
