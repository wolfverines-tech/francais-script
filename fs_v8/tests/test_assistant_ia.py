"""
Tests du module assistant_ia et des préférences.

    python -m fs_v8.tests.test_assistant_ia
"""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from .. import assistant_ia, preferences, prompt_ia
from ..noyau.cible import obtenir_cible


# ═════════════════════════════════════════════════════════════

class TestCatalogueFournisseurs(unittest.TestCase):

    def test_les_six_fournisseurs_promis(self):
        for f in ("gemini", "groq", "mistral", "anthropic", "openai",
                  "ollama"):
            self.assertIn(f, assistant_ia.CATALOGUE, f)

    def test_ollama_ne_demande_pas_de_cle(self):
        self.assertFalse(assistant_ia.CATALOGUE["ollama"].besoin_cle)

    def test_les_autres_demandent_une_cle(self):
        for f in ("gemini", "groq", "mistral", "anthropic", "openai"):
            self.assertTrue(assistant_ia.CATALOGUE[f].besoin_cle, f)

    def test_defaut_est_gemini(self):
        self.assertEqual(assistant_ia.DEFAUT, "gemini")

    def test_chaque_fournisseur_a_un_lien(self):
        for f in assistant_ia.CATALOGUE.values():
            self.assertTrue(f.lien_cle.startswith("http"), f.identifiant)


class TestRefusSansCle(unittest.TestCase):

    def test_refus_gemini_sans_cle(self):
        with self.assertRaises(assistant_ia.ErreurIA) as e:
            assistant_ia.interroger("test", "test",
                                     fournisseur="gemini", cle="")
        self.assertIn("Clé API manquante", str(e.exception))
        self.assertIn("aistudio.google.com", str(e.exception))

    def test_refus_fournisseur_inconnu(self):
        with self.assertRaises(assistant_ia.ErreurIA):
            assistant_ia.interroger("test", "test",
                                     fournisseur="pastèque", cle="")


# ═════════════════════════════════════════════════════════════

class TestPromptSysteme(unittest.TestCase):

    def test_prompt_esp32(self):
        s = prompt_ia.systeme_pour(obtenir_cible("ESP32-DevKit"))
        self.assertIn("ESP32-DevKit", s)
        self.assertIn("allumer_pin", s)
        self.assertIn("WiFi_connecter", s)
        # ne mentionne pas les fonctions micro:bit dans la LISTE
        # (afficher_image peut apparaître dans les exemples de syntaxe)
        liste = s.split("FONCTIONS NATIVES")[1].split("N\'UTILISE")[0]
        self.assertNotIn("afficher_image", liste)
        self.assertNotIn("accelero_x", liste)

    def test_prompt_microbit(self):
        s = prompt_ia.systeme_pour(obtenir_cible("microbit-v2"))
        self.assertIn("microbit-v2", s)
        self.assertIn("afficher_image", s)
        self.assertIn("accelero_x", s)

    def test_prompt_pic(self):
        s = prompt_ia.systeme_pour(obtenir_cible("PIC16F877A"))
        self.assertIn("0..255", s)
        self.assertIn("récursion", s)
        # ne mentionne pas WiFi ni LCD I2C (indisponibles sur PIC)
        self.assertNotIn("WiFi_connecter", s)

    def test_prompt_16f84a_refuse_i2c(self):
        s = prompt_ia.systeme_pour(obtenir_cible("PIC16F84A"))
        self.assertIn("I2C_init", s)   # dans la liste des contraintes
        self.assertIn("n'a PAS d'I2C", s)

    def test_mode_expliquer_versus_coder(self):
        c = obtenir_cible("ESP32-DevKit")
        s_expl = prompt_ia.systeme_pour(c, mode="expliquer")
        s_code = prompt_ia.systeme_pour(c, mode="coder")
        self.assertIn("explication en français", s_expl)
        self.assertIn("Uniquement le code", s_code)


# ═════════════════════════════════════════════════════════════

class TestPreferences(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._patch = patch.object(preferences, "_dossier_prefs",
                                    return_value=Path(self.tmp))
        self._patch.start()

    def tearDown(self):
        self._patch.stop()

    def test_charger_sans_fichier_donne_les_defauts(self):
        p = preferences.charger_preferences()
        self.assertEqual(p["ia"]["fournisseur"], "gemini")
        self.assertEqual(p["ia"]["mode"], "expliquer")

    def test_sauver_puis_charger(self):
        p = preferences.charger_preferences()
        p["ia"]["fournisseur"] = "anthropic"
        p["ia"]["mode"] = "coder"
        self.assertTrue(preferences.sauver_preferences(p))
        p2 = preferences.charger_preferences()
        self.assertEqual(p2["ia"]["fournisseur"], "anthropic")
        self.assertEqual(p2["ia"]["mode"], "coder")

    def test_cle_obscurcie(self):
        p = preferences.charger_preferences()
        preferences.ecrire_cle(p, "gemini", "AIzaSy-secret-key-1234")
        preferences.sauver_preferences(p)
        # Sur le disque, la clé ne doit pas apparaître en clair
        contenu = (Path(self.tmp) / "preferences.json").read_text()
        self.assertNotIn("AIzaSy-secret-key-1234", contenu)
        # Mais on la relit correctement
        p2 = preferences.charger_preferences()
        self.assertEqual(preferences.lire_cle(p2, "gemini"),
                          "AIzaSy-secret-key-1234")

    def test_ecrire_cle_vide_enleve_la_cle(self):
        p = preferences.charger_preferences()
        preferences.ecrire_cle(p, "gemini", "AIzaXXX")
        preferences.ecrire_cle(p, "gemini", "")
        self.assertNotIn("gemini", p["ia"]["cles_obscurcies"])

    def test_cle_non_obscurcie_reste_lisible(self):
        # rétrocompatibilité : si quelqu'un met une clé en clair à la
        # main dans le JSON, on la lit quand même
        self.assertEqual(preferences.deobscurcir("AIzaXXX"), "AIzaXXX")


# ═════════════════════════════════════════════════════════════

class TestExtractionCode(unittest.TestCase):
    """Le dialogue extrait le code des blocs ``` de la réponse Markdown."""

    def test_extrait_un_bloc(self):
        from ..dialogue_ia import _extraire_code
        rep = ("Voici ton programme :\n\n"
               "```\n"
               "#cible ESP32-DevKit\n"
               "fonction au_demarrage()\n"
               "    allumer_pin(2)\n"
               "fin\n"
               "```\n\n"
               "Il allume la LED.")
        code = _extraire_code(rep)
        self.assertIn("#cible ESP32-DevKit", code)
        self.assertIn("allumer_pin(2)", code)
        self.assertNotIn("Voici", code)
        self.assertNotIn("allume la LED", code)

    def test_extrait_avec_langage(self):
        from ..dialogue_ia import _extraire_code
        rep = "```python\nprint('salut')\n```"
        code = _extraire_code(rep)
        self.assertIn("print('salut')", code)

    def test_pas_de_bloc(self):
        from ..dialogue_ia import _extraire_code
        code = _extraire_code("juste du texte")
        self.assertEqual(code, "juste du texte")


# ═════════════════════════════════════════════════════════════

class TestOllama(unittest.TestCase):

    def test_disponibilite_renvoie_faux_si_absent(self):
        # Le test tourne sur la CI sans Ollama : la fonction doit
        # renvoyer False proprement, pas planter
        self.assertIsInstance(assistant_ia.ollama_disponible(), bool)


class TestBoucleCompilation(unittest.TestCase):
    """Le module boucle_compilation vérifie que le code proposé compile."""

    def test_code_correct_pour_esp32(self):
        from ..boucle_compilation import tester_code
        rep = ('```\n'
               '#cible ESP32-DevKit\n'
               'fonction au_toujours()\n'
               '    allumer_pin(2)\n'
               '    attendre(500)\n'
               '    eteindre_pin(2)\n'
               '    attendre(500)\n'
               'fin\n'
               '```')
        essai = tester_code(rep, obtenir_cible("ESP32-DevKit"))
        self.assertTrue(essai.reussi, essai.erreurs)

    def test_ajoute_directive_cible_si_absente(self):
        from ..boucle_compilation import tester_code
        rep = ('```\n'
               'fonction au_toujours()\n'
               '    allumer_pin(2)\n'
               'fin\n'
               '```')
        essai = tester_code(rep, obtenir_cible("ESP32-DevKit"))
        self.assertTrue(essai.reussi)
        self.assertIn("#cible ESP32-DevKit", essai.code_extrait)

    def test_detecte_fonction_inexistante(self):
        from ..boucle_compilation import tester_code, prompt_de_correction
        rep = ('```\n'
               '#cible microbit-v2\n'
               'fonction au_demarrage()\n'
               '    magie_arc_en_ciel(42)\n'
               'fin\n'
               '```')
        essai = tester_code(rep, obtenir_cible("microbit-v2"))
        self.assertFalse(essai.reussi)
        self.assertTrue(any("magie" in e for e in essai.erreurs))
        # le prompt de correction doit contenir l'erreur
        p = prompt_de_correction(essai)
        self.assertIn("magie", p)
        self.assertIn("bloc ```", p)

    def test_detecte_cible_incompatible(self):
        from ..boucle_compilation import tester_code
        # LCD I2C n'existe pas sur PIC
        rep = ('```\n'
               '#cible PIC16F877A\n'
               'fonction au_demarrage()\n'
               '    e = creer_lcd_i2c(0x27, 16, 2)\n'
               'fin\n'
               '```')
        essai = tester_code(rep, obtenir_cible("PIC16F877A"))
        self.assertFalse(essai.reussi)

    def test_pas_de_code_du_tout(self):
        from ..boucle_compilation import tester_code
        essai = tester_code("", obtenir_cible("ESP32-DevKit"))
        self.assertFalse(essai.reussi)
        self.assertIn("Aucun code", essai.erreurs[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
