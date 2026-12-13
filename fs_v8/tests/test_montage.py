"""
Tests du Montage (façon Fritzing / LabVIEW)
============================================

    python -m fs_v8.tests.test_montage
"""
from __future__ import annotations

import os
import unittest
from pathlib import Path

from .test_designer import AFFICHAGE, isole

EXEMPLES = Path(__file__).parent.parent / "exemples"

BOUTON_LED_628 = """#cible PIC16F628A
LED = 0
BOUTON = 1
fonction au_demarrage()
    configurer_pin(LED, SORTIE)
    configurer_pin(BOUTON, ENTREE)
fin
fonction au_toujours()
    si lire_pin(BOUTON) == 0 alors
        allumer_pin(LED)
    sinon
        eteindre_pin(LED)
    fin
fin
"""


def monter(code, nom_cible, scenario, duree_ms=2500):
    """Ouvre le montage, lance la simulation et joue le scénario
    (liste de (délai_ms, fonction(vue))). Renvoie les valeurs notées."""
    import tkinter as tk
    from ..vue_montage import VueMontage
    from ..noyau.cible import obtenir_cible
    r = tk.Tk()
    r.geometry("1300x680")
    v = VueMontage(r)
    notes = {}
    v.charger_code(code, obtenir_cible(nom_cible))
    v.demarrer()
    for delai, f in scenario:
        r.after(delai, lambda f=f: f(v, notes))
    r.after(duree_ms, lambda: (v.arreter(), r.destroy()))
    r.mainloop()
    return v, notes


def composant(v, genre):
    return next(c for c in v.composants if c["genre"] == genre)


def ecran(v, x, y):
    """Coordonnées du schéma → pixels du canevas (le montage est zoomé
    pour tenir dans la fenêtre)."""
    f = v.canvas._f() or 1
    return (round(x * f - v.canvas.canvasx(0)),
            round(y * f - v.canvas.canvasy(0)))


def cliquer(v, genre, evenement):
    c = composant(v, genre)
    x, y = ecran(v, *v.positions[c["id"]])
    v.canvas.event_generate(evenement, x=x + 10, y=y + 12)


class TestMontageDeduit(unittest.TestCase):

    @unittest.skipUnless(AFFICHAGE, "pas d'affichage graphique")
    @isole
    def test_composants_du_code(self):
        import tkinter as tk
        from ..vue_montage import VueMontage
        from ..noyau.cible import obtenir_cible
        r = tk.Tk()
        try:
            v = VueMontage(r)
            v.charger_code(BOUTON_LED_628, obtenir_cible("PIC16F628A"))
            self.assertEqual(sorted(c["genre"] for c in v.composants),
                             ["bouton", "led"])
            trip = (EXEMPLES / "trip_esp32.fsp").read_text(encoding="utf-8")
            v.charger_code(trip, obtenir_cible("ESP32-C3"))
            self.assertEqual(sorted(c["genre"] for c in v.composants),
                             ["bouton", "capteur", "lcd", "lcd"])
        finally:
            r.destroy()


@unittest.skipUnless(AFFICHAGE, "pas d'affichage graphique")
class TestSimulationVivante(unittest.TestCase):

    @isole
    def test_bouton_led_pic628(self):
        def mesure(nom):
            def f(v, notes):
                led = composant(v, "led")["broche"].index_io
                notes[nom] = v.moteur.sortie(led)
            return f
        scenario = [
            (600, mesure("relache")),
            (700, lambda v, n: cliquer(v, "bouton", "<ButtonPress-1>")),
            (1300, mesure("appuye")),
            (1400, lambda v, n: cliquer(v, "bouton", "<ButtonRelease-1>")),
            (2000, mesure("relache_2")),
        ]
        _, notes = monter(BOUTON_LED_628, "PIC16F628A", scenario)
        self.assertEqual(notes, {"relache": 0.0, "appuye": 1.0,
                                 "relache_2": 0.0})

    @isole
    def test_trip_esp32_afficheurs_et_capteur(self):
        trip = (EXEMPLES / "trip_esp32.fsp").read_text(encoding="utf-8")

        def regler(v, notes):
            cap = composant(v, "capteur")
            v.valeurs[cap["id"]] = 0.8
            v.moteur.impulsions(cap["broche"].index_io, 400)

        def lire(v, notes):
            notes["aff"] = [(d.allume, d.chiffres())
                            for d in v.moteur.afficheurs()]
            notes["terminal"] = v.terminal.get("1.0", "end")
        _, notes = monter(trip, "ESP32-C3",
                          [(300, regler), (3300, lire)], 3500)
        self.assertEqual(len(notes["aff"]), 2)
        self.assertTrue(all(allume for allume, _ in notes["aff"]))
        self.assertTrue(any(notes["aff"][0][1]))          # le partiel avance
        self.assertIn("Trip prêt", notes["terminal"])

    @isole
    def test_potentiometre_pico(self):
        src = (EXEMPLES / "pico_variateur.fsp").read_text(encoding="utf-8")

        def tourner(v, notes):
            pot = composant(v, "pot")
            mx, my = v.positions[pot["id"]]
            x, y = ecran(v, mx + 20, my + 20)
            _, y2 = ecran(v, mx + 20, my - 20)      # 40 unités plus haut
            v.canvas.event_generate("<ButtonPress-1>", x=x, y=y)
            v.canvas.event_generate("<B1-Motion>", x=x, y=y2)
            v.canvas.event_generate("<ButtonRelease-1>", x=x, y=y2)

        def lire(v, notes):
            notes["pwm"] = v.moteur.sortie(15)
        _, notes = monter(src, "RP2040-Pico", [(300, tourner), (1500, lire)],
                          1800)
        # potentiomètre tourné vers le haut : 0,5 + 40/150 ≈ 77 %
        self.assertAlmostEqual(notes["pwm"], 0.77, delta=0.02)


if __name__ == "__main__":
    unittest.main(verbosity=2)
