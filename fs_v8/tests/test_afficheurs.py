"""
Tests des nouveaux afficheurs :
- TM1637 (4 chiffres LED 7-segments, 2 fils)
- LCD I2C (HD44780 + PCF8574, 16×2 ou 20×4)

    python -m fs_v8.tests.test_afficheurs
"""
from __future__ import annotations

import unittest

from ..noyau.parseur import parser
from ..noyau.cible import obtenir_cible
from ..backends.backend_base import obtenir_backend


def compiler(source):
    prog = parser(source)
    return obtenir_backend(obtenir_cible(prog.cible)).compiler(prog)


# ═════════════════════════════════════════════════════════════

class TestCatalogue(unittest.TestCase):

    def test_esp32_a_les_deux_familles(self):
        n = set(obtenir_cible("ESP32-DevKit").fonctions_natives())
        for f in ("creer_afficheur_tm1637", "afficher_texte",
                  "creer_lcd_i2c", "lcd_ecrire", "lcd_effacer"):
            self.assertIn(f, n, f)

    def test_pico_aussi(self):
        n = set(obtenir_cible("RP2040-PicoW").fonctions_natives())
        for f in ("creer_afficheur_tm1637", "creer_lcd_i2c"):
            self.assertIn(f, n, f)

    def test_microbit_aussi(self):
        n = set(obtenir_cible("microbit-v2").fonctions_natives())
        for f in ("creer_afficheur_tm1637", "creer_lcd_i2c"):
            self.assertIn(f, n, f)

    def test_pas_sur_pic(self):
        # les afficheurs LCD alphanumériques et TM1637 sont MicroPython
        n = set(obtenir_cible("PIC16F877A").fonctions_natives())
        self.assertNotIn("creer_afficheur_tm1637", n)
        self.assertNotIn("creer_lcd_i2c", n)


# ═════════════════════════════════════════════════════════════

class TestCompilationTM1637(unittest.TestCase):

    SRC = ('#cible ESP32-DevKit\n'
           'fonction au_demarrage()\n'
           '    a = creer_afficheur_tm1637(18, 19)\n'
           '    afficher_nombre(a, 1234)\n'
           '    afficher_texte(a, "HELP")\n'
           '    afficher_nombre(a, 3.14, 2)\n'
           '    effacer_afficheur(a)\n'
           'fin\n')

    def test_compile(self):
        r = compiler(self.SRC)
        self.assertTrue(r.succes, r.erreurs)

    def test_le_pilote_est_embarque(self):
        code = compiler(self.SRC).code_source
        # la classe TM1637 doit se trouver dans le code généré
        self.assertIn("class _FsTM1637", code)
        # et pas le HT1621 (que ce code n'utilise pas)
        self.assertNotIn("class _FsHT1621", code)

    def test_pilote_ht1621_pas_embarque_a_tort(self):
        """Si on n'utilise que TM1637, le pilote HT1621 ne doit pas être
        embarqué. Économie de RAM sur ESP32."""
        code = compiler(self.SRC).code_source
        self.assertNotIn("class _FsHT1621", code)


# ═════════════════════════════════════════════════════════════

class TestCompilationLCDI2C(unittest.TestCase):

    SRC = ('#cible ESP32-DevKit\n'
           'fonction au_demarrage()\n'
           '    e = creer_lcd_i2c(0x27, 16, 2)\n'
           '    lcd_ecrire(e, 0, 0, "Bonjour")\n'
           '    lcd_ecrire(e, 1, 0, "monde")\n'
           '    attendre(1000)\n'
           '    lcd_effacer(e)\n'
           'fin\n')

    def test_compile(self):
        r = compiler(self.SRC)
        self.assertTrue(r.succes, r.erreurs)

    def test_pilote_embarque(self):
        code = compiler(self.SRC).code_source
        self.assertIn("class _FsLcdI2c", code)
        # séquence d'initialisation HD44780 (mode 4 bits)
        self.assertIn("0x33", code)
        self.assertIn("0x28", code)


# ═════════════════════════════════════════════════════════════

class TestDeuxAfficheursMemeProgramme(unittest.TestCase):

    def test_tm1637_et_lcd_dans_le_meme_programme(self):
        """Un programme peut piloter les deux à la fois."""
        src = ('#cible ESP32-DevKit\n'
               'fonction au_demarrage()\n'
               '    a = creer_afficheur_tm1637(18, 19)\n'
               '    e = creer_lcd_i2c(0x27, 16, 2)\n'
               '    afficher_nombre(a, 42)\n'
               '    lcd_ecrire(e, 0, 0, "42")\n'
               'fin\n')
        r = compiler(src)
        self.assertTrue(r.succes, r.erreurs)
        self.assertIn("class _FsTM1637", r.code_source)
        self.assertIn("class _FsLcdI2c", r.code_source)


if __name__ == "__main__":
    unittest.main(verbosity=2)
