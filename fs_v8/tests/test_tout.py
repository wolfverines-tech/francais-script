"""
Tests unitaires pour Français'Script v8.

Usage :
    python3 -m unittest fs_v8.tests.test_tout
"""
from __future__ import annotations

import unittest
import sys
from pathlib import Path

# Permettre l'exécution en direct
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from fs_v8.noyau.lexer import tokeniser, TypeJeton, ErreurLexicale
from fs_v8.noyau.parseur import parser, ErreurSyntaxique
from fs_v8.noyau.validation import valider
from fs_v8.noyau.cible import obtenir_cible, lister_cibles, Famille, cibles_par_famille
from fs_v8.backends.backend_base import obtenir_backend
from fs_v8.backends.backend_pc import BackendPC
from fs_v8.backends.backend_pic16 import BackendPIC16
from fs_v8.backends.backend_esp32 import BackendESP32


class TestCatalogueCibles(unittest.TestCase):
    """Tests du catalogue des cibles."""

    def test_cible_pc_existe(self):
        c = obtenir_cible("PC")
        self.assertIsNotNone(c)
        self.assertEqual(c.famille, Famille.PC)

    def test_cible_pic16f84a(self):
        c = obtenir_cible("PIC16F84A")
        self.assertIsNotNone(c)
        self.assertEqual(c.ressources.flash_octets, 1024)
        self.assertEqual(c.ressources.ram_octets, 68)

    def test_toutes_cibles_esp32_ont_wifi(self):
        for c in cibles_par_famille(Famille.ESP32):
            self.assertTrue(c.capacites.supports_wifi,
                            f"{c.nom} devrait avoir WiFi")

    def test_pic_pas_de_wifi(self):
        for c in cibles_par_famille(Famille.PIC16):
            self.assertFalse(c.capacites.supports_wifi,
                             f"{c.nom} ne devrait pas avoir WiFi")

    def test_cible_inconnue(self):
        self.assertIsNone(obtenir_cible("PIC99F00X"))

    def test_nb_cibles_min(self):
        self.assertGreaterEqual(len(lister_cibles()), 10)


class TestLexer(unittest.TestCase):
    """Tests du lexer."""

    def test_directive_cible(self):
        jetons = tokeniser("#cible PIC16F84A")
        types = [j.type for j in jetons if j.type != TypeJeton.FIN_FICHIER]
        # Filtrer NOUVELLE_LIGNE
        types = [t for t in types if t != TypeJeton.NOUVELLE_LIGNE]
        self.assertEqual(types, [TypeJeton.DIRECTIVE_CIBLE, TypeJeton.IDENTIFIANT])

    def test_directive_horloge(self):
        jetons = tokeniser("#horloge 4000000")
        types = [j.type for j in jetons if j.type not in
                 (TypeJeton.FIN_FICHIER, TypeJeton.NOUVELLE_LIGNE)]
        self.assertEqual(types, [TypeJeton.DIRECTIVE_HORLOGE, TypeJeton.NOMBRE])

    def test_mots_cles(self):
        source = "fonction si alors sinon fin"
        jetons = tokeniser(source)
        types = [j.type for j in jetons if j.type not in
                 (TypeJeton.FIN_FICHIER, TypeJeton.NOUVELLE_LIGNE)]
        self.assertEqual(types, [
            TypeJeton.FONCTION, TypeJeton.SI, TypeJeton.ALORS,
            TypeJeton.SINON, TypeJeton.FIN
        ])

    def test_nombre_decimal(self):
        jetons = tokeniser("3.14")
        self.assertEqual(jetons[0].valeur, "3.14")

    def test_chaine_avec_echappement(self):
        jetons = tokeniser(r'"Bonjour\nMonde"')
        self.assertEqual(jetons[0].valeur, "Bonjour\nMonde")

    def test_commentaire_ignore(self):
        jetons = tokeniser("# ceci est un commentaire\nfonction")
        self.assertEqual(jetons[0].type, TypeJeton.FONCTION)

    def test_erreur_chaine_non_fermee(self):
        with self.assertRaises(ErreurLexicale):
            tokeniser('"chaine non fermee\n')


class TestParseur(unittest.TestCase):
    """Tests du parseur."""

    def test_programme_minimal(self):
        prog = parser("#cible PC")
        self.assertEqual(prog.cible, "PC")

    def test_fonction_simple(self):
        prog = parser("""
fonction ma_fonction()
    afficher("test")
fin
""")
        self.assertEqual(len(prog.fonctions), 1)
        self.assertEqual(prog.fonctions[0].nom, "ma_fonction")

    def test_fonction_avec_parametres(self):
        prog = parser("""
fonction addition(x, y)
    retourner x + y
fin
""")
        self.assertEqual(prog.fonctions[0].parametres, ["x", "y"])

    def test_si_sinon(self):
        prog = parser("""
fonction test()
    si x > 5 alors
        afficher("grand")
    sinon
        afficher("petit")
    fin
fin
""")
        # Vérifier qu'on a une instruction Si
        from fs_v8.noyau.arbre import Si
        instr = prog.fonctions[0].corps[0]
        self.assertIsInstance(instr, Si)
        self.assertTrue(len(instr.corps_sinon) > 0)

    def test_boucle_pour(self):
        prog = parser("""
fonction test()
    pour i de 1 à 10 faire
        afficher(i)
    fin
fin
""")
        from fs_v8.noyau.arbre import Pour
        instr = prog.fonctions[0].corps[0]
        self.assertIsInstance(instr, Pour)
        self.assertEqual(instr.variable, "i")

    def test_directives_multiples(self):
        prog = parser("#cible PIC16F84A\n#horloge 4000000\n")
        self.assertEqual(prog.cible, "PIC16F84A")
        self.assertEqual(prog.horloge, 4_000_000)


class TestValidation(unittest.TestCase):
    """Tests de la validation."""

    def test_programme_pc_valide(self):
        prog = parser("""
#cible PC
fonction au_demarrage()
    afficher("Hello")
fin
""")
        rapport = valider(prog)
        self.assertTrue(rapport.valide())

    def test_wifi_sur_pic_erreur(self):
        prog = parser("""
#cible PIC16F84A
fonction au_demarrage()
    WiFi_connecter("test", "pass")
fin
""")
        rapport = valider(prog)
        self.assertFalse(rapport.valide())

    def test_cible_inconnue(self):
        prog = parser("#cible FAUX_MODELE\nfonction f() fin")
        rapport = valider(prog)
        self.assertFalse(rapport.valide())

    def test_suggestion_cible(self):
        prog = parser("#cible PIC16F84\nfonction f() fin")
        rapport = valider(prog)
        # Doit y avoir une suggestion PIC16F84A
        erreurs = rapport.erreurs()
        self.assertTrue(any("PIC16F84A" in (e.suggestion or "") for e in erreurs))


class TestBackendPC(unittest.TestCase):
    """Tests du backend PC."""

    def _compiler(self, source: str) -> str:
        prog = parser(source)
        cible = obtenir_cible(prog.cible)
        backend = BackendPC(cible)
        r = backend.compiler(prog)
        self.assertTrue(r.succes, f"Erreurs : {r.erreurs}")
        return r.code_source

    def test_texte_variable_plus_nombre_et_booleens(self):
        """Une variable texte + un calcul se colle ; vrai/faux en français."""
        import subprocess, sys, tempfile, os
        src = ('#cible PC\nfonction au_demarrage()\n    t = ""\n'
               '    t = t + (2 * 3) + "!"\n    afficher(t)\n'
               '    afficher(5 > 3)\n    afficher("ok : " + (1 > 2))\nfin\n')
        code = self._compiler(src) if hasattr(self, "_compiler") else None
        if code is None:
            from fs_v8.noyau.parseur import parser
            from fs_v8.backends.backend_base import obtenir_backend
            from fs_v8.noyau.validation import valider
            p = parser(src)
            code = obtenir_backend(valider(p).cible).compiler(p).code_source
        f = os.path.join(tempfile.mkdtemp(), "p.py")
        open(f, "w", encoding="utf-8").write(code)
        r = subprocess.run([sys.executable, f], capture_output=True,
                           text=True, encoding="utf-8")
        self.assertEqual(r.stdout.split("\n")[:3], ["6!", "vrai", "ok : faux"])

    def test_afficher_simple(self):
        code = self._compiler('''
#cible PC
fonction au_demarrage()
    afficher("Hello")
fin
''')
        self.assertIn('_fs_afficher("Hello")', code)

    def test_boucle_pour(self):
        code = self._compiler('''
#cible PC
fonction au_demarrage()
    pour i de 1 à 5 faire
        afficher(i)
    fin
fin
''')
        self.assertIn("for i in range(1, (5) + 1)", code)

    def test_condition_si(self):
        code = self._compiler('''
#cible PC
fonction test()
    si x > 5 alors
        afficher("grand")
    fin
fin
''')
        self.assertIn("if (x > 5):", code)


class TestBackendPIC16(unittest.TestCase):
    """Tests du backend PIC16."""

    def _compiler(self, source: str) -> str:
        prog = parser(source)
        cible = obtenir_cible(prog.cible)
        backend = BackendPIC16(cible)
        r = backend.compiler(prog)
        self.assertTrue(r.succes, f"Erreurs : {r.erreurs}")
        return r.code_source

    def test_configurer_pin_sortie(self):
        code = self._compiler('''
#cible PIC16F84A
fonction au_demarrage()
    configurer_pin(0, SORTIE)
fin
''')
        self.assertIn("BCF     TRISB,0", code)

    def test_allumer_pin(self):
        code = self._compiler('''
#cible PIC16F84A
fonction au_toujours()
    allumer_pin(0)
fin
''')
        # v9 : registre fantôme puis copie dans PORTB (évite le piège
        # lire-modifier-écrire des PIC mid-range)
        self.assertIn("BSF     _SH_B,0", code)
        self.assertIn("MOVWF   PORTB", code)
        self.assertIn("BCF     TRISB,0", code)   # sortie configurée d'office

    def test_entete_config(self):
        code = self._compiler('''
#cible PIC16F84A
fonction au_demarrage()
fin
''')
        self.assertIn("__CONFIG", code)
        self.assertIn("LIST    p=16F84A", code)


class TestBackendESP32(unittest.TestCase):
    """Tests du backend ESP32."""

    def _compiler(self, source: str) -> str:
        prog = parser(source)
        cible = obtenir_cible(prog.cible)
        backend = BackendESP32(cible)
        r = backend.compiler(prog)
        self.assertTrue(r.succes, f"Erreurs : {r.erreurs}")
        return r.code_source

    def test_import_machine(self):
        code = self._compiler('''
#cible ESP32-DevKit
fonction au_demarrage()
    configurer_pin(2, SORTIE)
fin
''')
        self.assertIn("from machine import", code)

    def test_wifi_disponible(self):
        code = self._compiler('''
#cible ESP32-DevKit
fonction au_demarrage()
    WiFi_connecter("test", "pass")
fin
''')
        self.assertIn("import network", code)
        self.assertIn("_fs_wifi_connecter", code)

    def test_esp32_c3_pas_de_lvgl(self):
        # C3 n'a pas d'écran donc pas LVGL
        code = self._compiler('''
#cible ESP32-C3
fonction au_demarrage()
    configurer_pin(2, SORTIE)
fin
''')
        self.assertNotIn("import lvgl", code)


class TestIntegration(unittest.TestCase):
    """Tests d'intégration bout-en-bout."""

    def test_exemple_hello_pc(self):
        chemin = Path(__file__).resolve().parents[1] / "exemples" / "hello_pc.fsp"
        with open(chemin, encoding="utf-8") as f:
            source = f.read()

        prog = parser(source)
        rapport = valider(prog)
        self.assertTrue(rapport.valide())

    def test_exemple_clignotant_pic(self):
        chemin = Path(__file__).resolve().parents[1] / "exemples" / "clignotant_pic.fsp"
        with open(chemin, encoding="utf-8") as f:
            source = f.read()

        prog = parser(source)
        rapport = valider(prog)
        self.assertTrue(rapport.valide())

        backend = obtenir_backend(rapport.cible)
        resultat = backend.compiler(prog)
        self.assertTrue(resultat.succes)
        self.assertIn("PORTB", resultat.code_source)  # MPASM produit du GPIO


class TestCatalogueCoherent(unittest.TestCase):
    """Chaque fonction déclarée pour une cible se compile réellement
    (sinon le validateur accepterait un programme qui échoue ensuite)."""

    def test_fonctions_declarees_compilees(self):
        from ..noyau.cible import obtenir_cible, lister_cibles
        from ..backends.backend_base import obtenir_backend
        from ..noyau.parseur import parser
        for cible in lister_cibles():
            backend = obtenir_backend(cible)
            if backend is None:
                continue
            for f in cible.fonctions_natives():
                with self.subTest(cible=cible.nom, fonction=f):
                    src = (f"#cible {cible.nom}\nfonction au_demarrage()\n"
                           f"    x = {f}(1, 2)\nfin\n")
                    res = backend.compiler(parser(src))
                    erreurs = " ".join(res.erreurs)
                    self.assertNotIn("pas disponible", erreurs)
                    self.assertNotIn("prévu", erreurs)


class TestModeEmploi(unittest.TestCase):
    """Le mode d'emploi PDF est livré avec le logiciel (Aide, F1) et
    correspond à la version du logiciel."""

    def test_pdf_present_et_a_jour(self):
        import re
        from pathlib import Path
        from ..chemins import dossier_ressources
        pdf = dossier_ressources() / "ressources" / \
            "Francais_Script_mode_emploi.pdf"
        livre = pdf.with_name("Francais_Script_livre_apprentissage.pdf")
        self.assertTrue(livre.exists(), livre)
        self.assertTrue(livre.read_bytes().startswith(b"%PDF"))
        self.assertTrue(pdf.exists(), pdf)
        donnees = pdf.read_bytes()
        self.assertTrue(donnees.startswith(b"%PDF"))
        self.assertGreater(len(donnees), 200_000)
        ide = (Path(__file__).parent.parent / "ide_simple.py").read_text(
            encoding="utf-8")
        version = re.search(r'^VERSION = "([\d.]+)"', ide, re.M).group(1)
        self.assertIn(f"version={version}".encode(), donnees,
                      "mode d'emploi d'une autre version : le régénérer")


if __name__ == "__main__":
    unittest.main(verbosity=2)
