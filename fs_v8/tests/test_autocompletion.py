"""
Tests du moteur d'autocomplétion, de l'aide aux paramètres et de la
préemption.

    python -m fs_v8.tests.test_autocompletion
"""
from __future__ import annotations

import unittest

from ..autocompletion import (SIGNATURES, MOTS_CLES, STRUCTURES,
                              analyser_contexte, suggerer, developper,
                              aide_appel, preemption)
from ..noyau.cible import obtenir_cible


class TestCatalogueCoherent(unittest.TestCase):
    """Les signatures correspondent aux fonctions du langage."""

    def test_toutes_les_fonctions_natives_ont_une_signature(self):
        toutes = set()
        for cible in ("PC", "ESP32-DevKit", "ESP32-JC3248W535",
                      "RP2040-Pico", "RP2040-PicoW",
                      "microbit-v1", "microbit-v2",
                      "PIC16F877A", "PIC16F628A", "PIC12F675"):
            toutes |= set(obtenir_cible(cible).fonctions_natives())
        manquantes = toutes - set(SIGNATURES)
        self.assertFalse(manquantes,
                         f"Sans signature d'autocomplétion : {manquantes}")

    def test_pas_de_signature_orpheline(self):
        toutes = set()
        for cible in ("PC", "ESP32-DevKit", "ESP32-JC3248W535",
                      "RP2040-Pico", "RP2040-PicoW",
                      "microbit-v1", "microbit-v2",
                      "PIC16F877A", "PIC16F628A", "PIC12F675"):
            toutes |= set(obtenir_cible(cible).fonctions_natives())
        orphelines = set(SIGNATURES) - toutes
        self.assertFalse(orphelines,
                         f"Signatures décrivant du vide : {orphelines}")

    def test_signatures_ecrivent_du_code_valide(self):
        for nom, sig in SIGNATURES.items():
            with self.subTest(fonction=nom):
                texte = sig.texte()
                self.assertRegex(texte, r"^[A-Za-z_]\w*\([^\)]*\)$")


class TestContexte(unittest.TestCase):

    def test_constantes_variables_fonctions(self):
        code = ('#cible PIC16F877A\n'
                'LED = RB0\n'
                'BOUTON = RB1\n'
                'fonction ma_fonction()\n'
                '    x = 3\n'
                'fin\n')
        ctx = analyser_contexte(code, "PIC16F877A")
        self.assertEqual(ctx.constantes, ["LED", "BOUTON"])
        self.assertIn("ma_fonction", ctx.fonctions)
        self.assertIn("x", ctx.variables)
        # broches réelles du 877A
        self.assertIn("RA0", ctx.broches)
        self.assertIn("RB7", ctx.broches)

    def test_code_partiel_tolere(self):
        # code inachevé (pas de fin) : suggerer doit rester utilisable
        ctx = analyser_contexte(
            "#cible PC\nfonction f()\n    x = 3\n", "PC")
        self.assertIn("f", ctx.fonctions)

    def test_natives_selon_la_cible(self):
        pic = analyser_contexte("#cible PIC12F675\n", "PIC12F675")
        esp = analyser_contexte("#cible ESP32-DevKit\n", "ESP32-DevKit")
        self.assertNotIn("creer_afficheur_ht1621", pic.natives)
        self.assertNotIn("creer_fenetre", esp.natives)
        self.assertIn("creer_afficheur_ht1621", esp.natives)


class TestSuggerer(unittest.TestCase):

    def setUp(self):
        self.ctx = analyser_contexte(
            "#cible ESP32-DevKit\nLED = 2\nCAPTEUR = 4\n"
            "fonction ma_fonction()\nfin\n", "ESP32-DevKit")

    def test_prefixe_pertinent(self):
        r = [s["texte"] for s in suggerer("all", self.ctx)]
        self.assertEqual(r, ["allumer_pin"])

    def test_constantes_utilisateur(self):
        r = [s["texte"] for s in suggerer("CAP", self.ctx)]
        self.assertIn("CAPTEUR", r)

    def test_fonctions_definies_par_utilisateur(self):
        r = [s["texte"] for s in suggerer("ma_", self.ctx)]
        self.assertEqual(r, ["ma_fonction"])

    def test_ne_propose_pas_ce_qui_manque_sur_la_cible(self):
        pic = analyser_contexte("#cible PIC12F675\n", "PIC12F675")
        r = [s["texte"] for s in suggerer("creer", pic)]
        self.assertNotIn("creer_afficheur_ht1621", r)
        self.assertNotIn("creer_fenetre", r)

    def test_broches_selon_la_carte(self):
        r_esp = [s["texte"] for s in suggerer("GPIO", self.ctx)]
        self.assertIn("GPIO0", r_esp)
        pico = analyser_contexte("#cible RP2040-Pico\n", "RP2040-Pico")
        r_pico = [s["texte"] for s in suggerer("GP2", pico, max_lignes=20)]
        self.assertIn("GP25", r_pico)
        self.assertIn("GP28", r_pico)      # dernier GPIO du Pico


class TestDevelopper(unittest.TestCase):

    def test_appel_de_fonction(self):
        t, d = developper("regler_pwm")
        self.assertEqual(t, "regler_pwm(")
        self.assertEqual(d, 11)

    def test_structure_indente(self):
        t, d = developper("si", "    ")
        self.assertIn("si ", t)
        self.assertIn("fin", t)
        # les lignes internes sont indentées
        self.assertIn("\n    ", t)
        # curseur juste après « si »
        self.assertEqual(t[:d], "si ")

    def test_fonction_sans_signature_passe_telle_quelle(self):
        t, d = developper("mon_nom")
        self.assertEqual((t, d), ("mon_nom", 7))


class TestAideAppel(unittest.TestCase):

    def test_avant_la_virgule(self):
        info = aide_appel("regler_pwm(", 11)
        self.assertIsNotNone(info)
        self.assertEqual(info[0].nom, "regler_pwm")
        self.assertEqual(info[1], 0)

    def test_apres_une_virgule(self):
        info = aide_appel("regler_pwm(LED, ", 16)
        self.assertEqual(info[1], 1)

    def test_apres_deux_virgules(self):
        info = aide_appel("configurer_pwm(LED, 1000, ", 26)
        self.assertEqual(info[1], 2)

    def test_virgule_dans_un_texte_ne_compte_pas(self):
        info = aide_appel('afficher("regler_pwm(x, y")', 27)
        self.assertIsNone(info)

    def test_hors_appel(self):
        self.assertIsNone(aide_appel("x = 3", 5))

    def test_ne_reconnait_pas_ce_qui_n_existe_pas(self):
        self.assertIsNone(aide_appel("truc_inconnu(", 13))


class TestPreemption(unittest.TestCase):

    def _ctx(self, cible):
        return analyser_contexte(f"#cible {cible}\n", cible)

    def test_pwm_suivi_du_reglage(self):
        r = preemption("configurer_pwm(LED, 1000)\n", self._ctx("PIC16F877A"))
        self.assertEqual(r, "regler_pwm(LED, 50)")

    def test_ht1621_sur_esp32(self):
        r = preemption("aff = creer_afficheur_ht1621(5, 6, 7)\n",
                       self._ctx("ESP32-DevKit"))
        self.assertEqual(r, "afficher_nombre(aff, 0, 1)")

    def test_ht1621_pas_sur_pic(self):
        r = preemption("aff = creer_afficheur_ht1621(5, 6, 7)\n",
                       self._ctx("PIC16F877A"))
        self.assertIsNone(r)

    def test_comptage_sur_esp32(self):
        r = preemption("demarrer_comptage(CAPTEUR)\n",
                       self._ctx("ESP32-DevKit"))
        self.assertIsNotNone(r)
        self.assertIn("lire_comptage(CAPTEUR)", r)

    def test_configurer_pin_sortie(self):
        r = preemption("configurer_pin(LED, SORTIE)\n",
                       self._ctx("PIC16F84A"))
        self.assertEqual(r, "allumer_pin(LED)")

    def test_configurer_pin_entree(self):
        r = preemption("configurer_pin(BOUTON, ENTREE)\n",
                       self._ctx("PIC16F84A"))
        self.assertEqual(r, "etat = lire_pin(BOUTON)")

    def test_quand_front_avec_nom_de_fonction(self):
        r = preemption("quand_front(BOUTON, au_appui)\n",
                       self._ctx("ESP32-DevKit"))
        self.assertIn("au_appui", r)

    def test_indentation_preservee(self):
        r = preemption("    configurer_pwm(LED, 1000)\n",
                       self._ctx("PIC16F877A"))
        self.assertTrue(r.startswith("    "))

    def test_pas_de_suggestion_pour_ligne_vide_ou_commentaire(self):
        c = self._ctx("PC")
        self.assertIsNone(preemption("", c))
        self.assertIsNone(preemption("# un commentaire\n", c))


if __name__ == "__main__":
    unittest.main(verbosity=2)
