"""
Tests du module microbit du simulateur.

On teste directement les fonctions de fabriquer_microbit et fabriquer_music,
sans passer par une fenêtre Tk. Le rendu graphique (matrice LED, boutons
dessinés, réactivité au clic) reste validé manuellement dans l'IDE en
appuyant sur F6 sur une cible micro:bit.
"""
from __future__ import annotations

import types
import unittest

from ..backends.backend_base import obtenir_backend
from ..noyau.cible import obtenir_cible
from ..noyau.parseur import parser
from ..simulateur_ecran import fabriquer_microbit, fabriquer_music


def compile_microbit(code_fsp):
    prog = parser(code_fsp)
    return obtenir_backend(obtenir_cible("microbit-v2")).compiler(prog)


class SimFactice:
    """Un faux simulateur qui expose juste ce qu'attend fabriquer_microbit."""

    def __init__(self):
        self.matrice = [[0] * 5 for _ in range(5)]
        self.mb_bouton_a = False
        self.mb_bouton_b = False
        self.mb_ax = 0
        self.mb_ay = 0
        self.mb_az = -1000
        self.mb_geste = ""
        self.modifie = False
        self.journal = []

    def journal(self, msg):
        self.journal.append(msg)

    def _matrice_afficher(self, motif):
        for y, ligne in enumerate(str(motif).split(":")):
            for x, c in enumerate(ligne):
                if y < 5 and x < 5 and c.isdigit():
                    self.matrice[y][x] = int(c)
        self.modifie = True

    def _matrice_pixel(self, x, y, valeur):
        if 0 <= x < 5 and 0 <= y < 5:
            self.matrice[y][x] = max(0, min(9, valeur))
            self.modifie = True

    def _sleep_ms(self, ms):
        pass


# ═════════════════════════════════════════════════════════════

class TestModuleMicrobit(unittest.TestCase):
    """Test de fabriquer_microbit sans fenêtre Tk."""

    def setUp(self):
        self.sim = SimFactice()
        self.mb = fabriquer_microbit(self.sim)

    def test_display_show_coeur(self):
        self.mb.display.show(self.mb.Image.HEART)
        # Le motif HEART allume plus de 10 LED
        allumees = sum(sum(1 for v in ligne if v > 0)
                        for ligne in self.sim.matrice)
        self.assertGreater(allumees, 10)

    def test_display_set_pixel(self):
        self.mb.display.set_pixel(2, 3, 7)
        self.assertEqual(self.sim.matrice[3][2], 7)

    def test_display_clear(self):
        self.mb.display.show(self.mb.Image.HEART)
        self.mb.display.clear()
        for ligne in self.sim.matrice:
            for v in ligne:
                self.assertEqual(v, 0)

    def test_bouton_is_pressed(self):
        self.assertFalse(self.mb.button_a.is_pressed())
        self.sim.mb_bouton_a = True
        self.assertTrue(self.mb.button_a.is_pressed())
        self.sim.mb_bouton_a = False
        self.assertFalse(self.mb.button_a.is_pressed())

    def test_bouton_was_pressed(self):
        self.sim.mb_bouton_a_was = True
        self.assertTrue(self.mb.button_a.was_pressed())
        # Devient faux après lecture
        self.assertFalse(self.mb.button_a.was_pressed())

    def test_accelerometre_valeurs(self):
        self.sim.mb_ax = 500
        self.sim.mb_ay = -200
        self.sim.mb_az = -800
        self.assertEqual(self.mb.accelerometer.get_x(), 500)
        self.assertEqual(self.mb.accelerometer.get_y(), -200)
        self.assertEqual(self.mb.accelerometer.get_z(), -800)
        self.assertEqual(self.mb.accelerometer.get_values(),
                          (500, -200, -800))

    def test_accelerometre_geste(self):
        self.sim.mb_geste = "shake"
        self.assertTrue(self.mb.accelerometer.is_gesture("shake"))
        self.assertFalse(self.mb.accelerometer.is_gesture("freefall"))
        self.assertEqual(self.mb.accelerometer.current_gesture(), "shake")

    def test_temperature(self):
        self.assertIsInstance(self.mb.temperature(), int)

    def test_catalogue_images(self):
        # 20+ images doivent exister
        images = [attr for attr in dir(self.mb.Image)
                   if not attr.startswith("_")]
        self.assertGreater(len(images), 20)
        # Toutes ont un motif
        for nom in ("HEART", "HAPPY", "SAD", "YES", "NO"):
            im = getattr(self.mb.Image, nom)
            self.assertTrue(im.motif)
            # Motif = 5 lignes de 5 chiffres séparées par ":"
            lignes = im.motif.split(":")
            self.assertEqual(len(lignes), 5, nom)


class TestModuleMusic(unittest.TestCase):

    def test_pitch_journalise(self):
        sim = SimFactice()
        journal = []
        sim.journal = journal.append  # remplacer la méthode
        music = fabriquer_music(sim)
        music.pitch(440, duration=100)
        self.assertTrue(any("440" in m for m in journal))


class TestCompilationMicroBit(unittest.TestCase):
    """Les programmes micro:bit compilent bien pour les deux versions."""

    def test_programme_avec_display_compile(self):
        for v in ("microbit-v1", "microbit-v2"):
            with self.subTest(cible=v):
                prog = parser(
                    f'#cible {v}\n'
                    'fonction au_demarrage()\n'
                    '    afficher_image("coeur")\n'
                    '    attendre(500)\n'
                    '    matrice_effacer()\n'
                    'fin\n')
                r = obtenir_backend(obtenir_cible(v)).compiler(prog)
                self.assertTrue(r.succes, r.erreurs)

    def test_programme_avec_boutons_compile(self):
        prog = parser(
            '#cible microbit-v2\n'
            'fonction au_toujours()\n'
            '    si bouton_appuye("A") alors\n'
            '        afficher_image("content")\n'
            '    fin\n'
            'fin\n')
        r = obtenir_backend(obtenir_cible("microbit-v2")).compiler(prog)
        self.assertTrue(r.succes, r.erreurs)


if __name__ == "__main__":
    unittest.main(verbosity=2)
