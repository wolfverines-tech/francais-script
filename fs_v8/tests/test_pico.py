"""
Tests Raspberry Pi Pico (RP2040 / RP2350) — portables
======================================================

Le code MicroPython généré est exécuté dans le simulateur avec une
imitation STRICTE du module machine du port rp2 (read_u16, duty_u16,
ADC seulement sur GP26-29) : du code écrit pour l'ESP32 y échoue,
comme sur un vrai Pico.

    python -m fs_v8.tests.test_pico
"""
from __future__ import annotations

import os
import tempfile
import time
import unittest
from pathlib import Path

from ..noyau.parseur import parser
from ..noyau.validation import valider
from ..noyau.cible import obtenir_cible, cibles_par_famille, Famille
from ..backends.backend_base import obtenir_backend
from ..backends.flasheur_esp32 import (installer_uf2, lecteurs_bootsel,
                                       PUCES_USB)
from ..simulateur_ecran import Simulateur
from ..vue_cablage import analyser_cablage, brochage

PICOS = ["RP2040-Pico", "RP2040-PicoW", "RP2350-Pico2", "RP2350-Pico2W"]
EXEMPLES = Path(__file__).parent.parent / "exemples"

PROGRAMME = """#cible {cible}
fonction au_demarrage()
    configurer_pwm(15, 1000)
fin
fonction au_toujours()
    basculer_pin(LED_CARTE)
    v = lire_adc(26)
    regler_pwm(15, v * 100 / 4095)
    afficher("adc=" + v)
    attendre(100)
fin
"""


def compiler(source, cible):
    prog = parser(source)
    assert valider(prog).valide()
    res = obtenir_backend(obtenir_cible(cible)).compiler(prog)
    return res


def executer(code, adc=2048, duree=0.3):
    journal = []
    sim = Simulateur(sortie=journal.append, avec_ecran=False,
                     plateforme="rp2")
    sim.valeur_adc = adc
    sim.lancer(code)
    time.sleep(duree)
    sim.arreter()
    return sim, journal


class TestCibles(unittest.TestCase):

    def test_quatre_cartes(self):
        noms = sorted(c.nom for c in cibles_par_famille(Famille.RP2))
        self.assertEqual(noms, sorted(PICOS))
        for nom in PICOS:
            wifi = nom.endswith("W")
            c = obtenir_cible(nom)
            self.assertEqual(c.capacites.supports_wifi, wifi, nom)
            self.assertEqual("WiFi_connecter" in c.fonctions_natives(), wifi)

    def test_usb_raspberry_reconnu(self):
        self.assertIn(0x2E8A, PUCES_USB)


class TestGeneration(unittest.TestCase):

    def test_api_rp2(self):
        for nom in PICOS:
            with self.subTest(carte=nom):
                code = compiler(PROGRAMME.format(cible=nom), nom).code_source
                self.assertIn("read_u16", code)
                self.assertIn("duty_u16", code)
                self.assertNotIn("ATTN_11DB", code)
                led = '"LED"' if nom.endswith("W") else "25"
                self.assertIn(f"LED_CARTE = {led}", code)

    def test_esp32_inchange(self):
        code = compiler(PROGRAMME.format(cible="ESP32-DevKit").replace(
            "26", "34"), "ESP32-DevKit").code_source
        self.assertIn("ATTN_11DB", code)
        self.assertNotIn("read_u16", code)

    def test_adc_hors_gp26_28_refuse(self):
        res = compiler("#cible RP2040-Pico\nPOT = 34\nfonction au_toujours()"
                       "\n    x = lire_adc(POT)\nfin\n", "RP2040-Pico")
        self.assertFalse(res.succes)
        self.assertIn("GP26, GP27 ou GP28", res.erreurs[0])

    def test_bus_du_pico(self):
        code = compiler("#cible RP2040-Pico\nfonction au_demarrage()\n"
                        '    UART_envoyer("x")\n    I2C_ecrire(60, 0)\n'
                        "    SPI_transfert(1)\nfin\n",
                        "RP2040-Pico").code_source
        self.assertIn("UART(0, baudrate=9600, tx=0, rx=1)", code)
        self.assertIn("I2C(0, scl=Pin(5), sda=Pin(4)", code)
        self.assertIn("SPI(0, baudrate=1000000, sck=Pin(18)", code)


class TestExecution(unittest.TestCase):

    def test_programme_sur_chaque_carte(self):
        for nom in PICOS:
            with self.subTest(carte=nom):
                code = compiler(PROGRAMME.format(cible=nom), nom).code_source
                sim, journal = executer(code, adc=2048)
                self.assertEqual(journal[:2], ["adc=2048", "adc=2048"])
                self.assertEqual(sim.broches[15], 0.5)
                cle = "LED" if nom.endswith("W") else 25
                self.assertIn(cle, sim.broches)

    def test_code_esp32_echoue_sur_pico(self):
        code = compiler(PROGRAMME.format(cible="ESP32-DevKit"),
                        "ESP32-DevKit").code_source
        _, journal = executer(code)
        self.assertTrue(journal and journal[-1].startswith("✗"))

    def test_exemple_variateur(self):
        src = (EXEMPLES / "pico_variateur.fsp").read_text(encoding="utf-8")
        code = compiler(src, "RP2040-Pico").code_source
        sim, journal = executer(code, adc=3000, duree=0.4)
        self.assertEqual(journal[0], "Variateur Pico prêt")
        self.assertEqual(sim.broches[15], 0.73)

    def test_modeles_du_wizard(self):
        from ..wizard_nouveau_projet import MODELES, generer_code
        for nom in PICOS:
            for m in MODELES:
                if not m.compatible(obtenir_cible(nom)):
                    continue
                with self.subTest(carte=nom, modele=m.id):
                    src = generer_code(m.id, nom, "essai")
                    res = compiler(src, nom)
                    self.assertTrue(res.succes, res.erreurs)
                    _, journal = executer(res.code_source, duree=0.15)
                    self.assertFalse([l for l in journal
                                      if l.startswith("✗")])
                    erreurs = [a for n, a in
                               analyser_cablage(src).avertissements
                               if n == "err"]
                    self.assertEqual(erreurs, [])


class TestCablage(unittest.TestCase):

    def test_brochage_officiel(self):
        g, d, _, tension, _ = brochage("RP2040-Pico")
        self.assertEqual(tension, 3.3)
        par_num = {b[0]: b[1] for b in g + d}
        self.assertEqual((par_num[1], par_num[20], par_num[21], par_num[31],
                          par_num[34], par_num[36], par_num[40]),
                         ("GP0", "GP15", "GP16", "GP26", "GP28", "3V3",
                          "VBUS"))

    def test_regles(self):
        s = analyser_cablage("#cible RP2040-Pico\nlire_adc(15)\n"
                             "basculer_pin(LED_CARTE)\n")
        erreurs = [a for n, a in s.avertissements if n == "err"]
        self.assertTrue(any("GP26, GP27 et GP28" in e for e in erreurs))
        self.assertTrue(any("LED_CARTE" in a for n, a in s.avertissements))


class TestInstallationUF2(unittest.TestCase):

    def setUp(self):
        self.dossier = Path(tempfile.mkdtemp())
        self.lecteur = self.dossier / "RPI-RP2"
        self.lecteur.mkdir()
        (self.lecteur / "INFO_UF2.TXT").write_text(
            "UF2 Bootloader v3.0\nModel: Raspberry Pi RP2\n"
            "Board-ID: RPI-RP2\n", encoding="utf-8")
        self.uf2 = self.dossier / "RPI_PICO_W-20260401-v1.28.0.uf2"
        self.uf2.write_bytes(os.urandom(4096))

    def test_detection_et_copie(self):
        self.assertEqual(lecteurs_bootsel([self.lecteur, self.dossier]),
                         [(self.lecteur, "RP2040")])
        journal = []
        self.assertTrue(installer_uf2(str(self.uf2), "RP2040-PicoW",
                                      journal.append, [self.lecteur]))
        self.assertEqual((self.lecteur / self.uf2.name).read_bytes(),
                         self.uf2.read_bytes())

    def test_mauvaise_puce(self):
        journal = []
        self.assertFalse(installer_uf2(str(self.uf2), "RP2350-Pico2W",
                                       journal.append, [self.lecteur]))
        self.assertIn("RP2040", journal[-1])

    def test_pas_de_pico(self):
        journal = []
        self.assertFalse(installer_uf2(str(self.uf2), "RP2040-Pico",
                                       journal.append, [self.dossier]))
        self.assertIn("BOOTSEL", journal[-1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
