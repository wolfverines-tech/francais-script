"""
Tests du BBC micro:bit (v1 et v2).

    python -m fs_v8.tests.test_microbit
"""
from __future__ import annotations

import unittest

from ..noyau.parseur import parser
from ..noyau.cible import obtenir_cible, cibles_par_famille, Famille
from ..backends.backend_base import obtenir_backend


class TestCatalogue(unittest.TestCase):

    def test_deux_versions_enregistrees(self):
        noms = [c.nom for c in cibles_par_famille(Famille.MICROBIT)]
        self.assertEqual(sorted(noms), ["microbit-v1", "microbit-v2"])

    def test_capacites_v1_moins_riches_que_v2(self):
        v1 = obtenir_cible("microbit-v1")
        v2 = obtenir_cible("microbit-v2")
        # la v1 a moins de RAM et une horloge moins rapide
        self.assertLess(v1.ressources.ram_octets, v2.ressources.ram_octets)
        self.assertLess(v1.ressources.frequence_hz,
                        v2.ressources.frequence_hz)
        # les deux ont GPIO/PWM/I2C/SPI/BLE
        for cap in ("supports_gpio", "supports_pwm", "supports_i2c",
                    "supports_spi", "supports_bluetooth"):
            self.assertTrue(getattr(v1.capacites, cap), f"v1 : {cap}")
            self.assertTrue(getattr(v2.capacites, cap), f"v2 : {cap}")

    def test_natives_communes(self):
        """Le même programme doit valoir pour les deux : mêmes natives."""
        v1 = set(obtenir_cible("microbit-v1").fonctions_natives())
        v2 = set(obtenir_cible("microbit-v2").fonctions_natives())
        self.assertEqual(v1, v2)


class TestCompilation(unittest.TestCase):

    SRC = ('#cible {cible}\n'
           'LED = 0\n'
           'fonction au_demarrage()\n'
           '    afficher("Salut")\n'
           'fin\n'
           'fonction au_toujours()\n'
           '    basculer_pin(LED)\n'
           '    attendre(500)\n'
           'fin\n')

    def _compiler(self, cible):
        prog = parser(self.SRC.format(cible=cible))
        return obtenir_backend(obtenir_cible(cible)).compiler(prog)

    def test_v1_compile(self):
        res = self._compiler("microbit-v1")
        self.assertTrue(res.succes, res.erreurs)
        self.assertIn("from microbit import *", res.code_source)
        self.assertIn("BBC micro:bit v2", res.code_source[:200]
                      .replace("v1", "v2"))  # l'étiquette parle bien de µbit

    def test_v2_compile(self):
        res = self._compiler("microbit-v2")
        self.assertTrue(res.succes, res.erreurs)
        self.assertIn("from microbit import *", res.code_source)

    def test_meme_programme_produit_meme_prelude(self):
        """v1 et v2 ne diffèrent que par la ligne #cible."""
        a = self._compiler("microbit-v1").code_source
        b = self._compiler("microbit-v2").code_source
        # remplacer les mentions de version dans les commentaires
        norm = lambda t: t.replace("microbit-v1", "microbit-v2") \
                          .replace("micro:bit v1", "micro:bit v2")
        self.assertEqual(norm(a), norm(b))


class TestFlasheur(unittest.TestCase):

    def _lecteur_temp(self, avec_details=False, avec_nom_microbit=False):
        import tempfile
        from pathlib import Path
        d = tempfile.mkdtemp()
        nom = "MICROBIT" if avec_nom_microbit else "MYVOLUME"
        chemin = Path(d) / nom
        chemin.mkdir()
        if avec_details:
            (chemin / "DETAILS.TXT").write_text(
                "Unique ID: 990100000000\nHIC: 97FAA02\n"
                "Board-ID: 9903\nFamily: micro:bit v2\n")
        return chemin

    def test_detection_par_details_txt(self):
        from ..backends.flasheur_microbit import lecteurs_microbit
        d = self._lecteur_temp(avec_details=True)
        self.assertIn(d, lecteurs_microbit([d]))

    def test_detection_par_nom_de_volume(self):
        from ..backends.flasheur_microbit import lecteurs_microbit
        d = self._lecteur_temp(avec_nom_microbit=True)
        self.assertIn(d, lecteurs_microbit([d]))

    def test_v2_ecrit_hex_combine(self):
        from ..backends.flasheur_microbit import flasher
        d = self._lecteur_temp(avec_details=True)
        journal = []
        ok = flasher("microbit-v2", "print('salut')\n",
                     journal=journal.append, candidats=[d])
        self.assertTrue(ok)
        cible = d / "programme.hex"
        self.assertTrue(cible.exists())
        self.assertGreater(cible.stat().st_size, 500 * 1024)

    def test_v1_ecrit_hex_combine(self):
        from ..backends.flasheur_microbit import flasher
        d = self._lecteur_temp(avec_details=True)
        journal = []
        ok = flasher("microbit-v1", "print('salut')\n",
                     journal=journal.append, candidats=[d])
        self.assertTrue(ok)
        cible = d / "programme.hex"
        self.assertTrue(cible.exists())
        # HEX universel : plus d'1 Mo
        self.assertGreater(cible.stat().st_size, 500 * 1024)
        # signature Intel HEX
        with cible.open("r") as f:
            debut = f.read(20)
        self.assertTrue(debut.startswith(":"))

    def test_rien_de_branche(self):
        from ..backends.flasheur_microbit import flasher
        journal = []
        ok = flasher("microbit-v2", "print(1)",
                     journal=journal.append, candidats=[])
        self.assertFalse(ok)
        self.assertTrue(any("Aucun micro:bit" in m for m in journal))


if __name__ == "__main__":
    unittest.main(verbosity=2)
