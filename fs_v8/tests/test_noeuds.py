"""Tests du mode Nœuds : graphe → Français'Script, sur toutes les familles."""
from __future__ import annotations

import json
import os
import unittest

from ..noyau.parseur import parser
from ..noyau.validation import valider
from ..noyau.cible import obtenir_cible
from ..backends.backend_base import obtenir_backend
from ..vue_noeuds import (NOEUDS, generer_fs, graphe_depuis_code, graphe_vide,
                          ordre_calcul, noeud_possible, ErreurNoeuds)

ICI = os.path.dirname(os.path.abspath(__file__))
EXEMPLES = os.path.join(os.path.dirname(ICI), "exemples")


def N(i, t, **p):
    pp = {k: v for k, _, v, _ in NOEUDS[t]["params"]}
    pp.update(p)
    return {"id": i, "type": t, "x": 0, "y": 0, "params": pp}


def F(a, pa, b, pb):
    return {"de": a, "port_de": pa, "vers": b, "port_vers": pb}


def petit_graphe(entree, sortie, adc):
    """Bouton → télérupteur, lumière → comparer → minuterie, OU → sortie."""
    return {"version": 1, "cadence": 20, "noeuds": [
        N(1, "entree", broche=entree, appui="1"), N(2, "telerupteur"),
        N(3, "entree_analogique", broche=adc), N(4, "comparer", op="<", seuil="100"),
        N(5, "minuterie", duree="500"), N(6, "ou"), N(7, "sortie", broche=sortie)],
        "fils": [F(1, "etat", 2, "e"), F(3, "valeur", 4, "a"), F(4, "s", 5, "go"),
                 F(2, "s", 6, "a"), F(5, "s", 6, "b"), F(6, "s", 7, "e")]}


def compiler(code):
    prog = parser(code)
    rap = valider(prog)
    assert rap.valide(), [e.message for e in rap.erreurs()]
    return obtenir_backend(rap.cible).compiler(prog)


class TestGeneration(unittest.TestCase):
    CARTES = [("ESP32-DevKit", "4", "2", "34"), ("RP2040-Pico", "14", "15", "26"),
              ("PICAXE-14M2", "C.3", "B.1", "B.2"), ("PIC16F877A", "RB0", "RB1", "AN0"),
              ("PIC12F675", "GP3", "GP0", "AN1"), ("RaspberryPi-400", "13", "11", "0")]

    def test_toutes_familles(self):
        for carte, e, s, a in self.CARTES:
            with self.subTest(carte):
                if obtenir_cible(carte) is None:
                    self.skipTest(carte)
                g = petit_graphe(e, s, a)
                if not noeud_possible("entree_analogique",
                                      obtenir_cible(carte).fonctions_natives()):
                    continue
                res = compiler(generer_fs(g, carte))
                self.assertTrue(res.succes, res.erreurs)

    def test_aller_retour(self):
        g = petit_graphe("4", "2", "34")
        code = generer_fs(g, "ESP32-DevKit")
        self.assertTrue(code.rstrip().splitlines()[-1].startswith("# @noeuds "))
        relu = graphe_depuis_code(code)
        self.assertEqual(json.dumps(relu["noeuds"], sort_keys=True),
                         json.dumps(g["noeuds"], sort_keys=True))
        self.assertEqual(relu["fils"], g["fils"])

    def test_sans_graphe(self):
        self.assertIsNone(graphe_depuis_code("fonction au_demarrage()\nfin\n"))
        self.assertEqual(graphe_vide()["noeuds"], [])

    def test_ordre(self):
        ordre = list(ordre_calcul(petit_graphe("4", "2", "34")))
        self.assertLess(ordre.index(1), ordre.index(2))
        self.assertLess(ordre.index(5), ordre.index(6))
        self.assertEqual(ordre[-1], 7)

    def test_boucle_refusee(self):
        g = {"version": 1, "cadence": 20,
             "noeuds": [N(1, "et"), N(2, "non")],
             "fils": [F(1, "s", 2, "a"), F(2, "s", 1, "a")]}
        with self.assertRaises(ErreurNoeuds):
            generer_fs(g, "ESP32-DevKit")

    def test_valeur_en_ligne(self):
        g = {"version": 1, "cadence": 20,
             "noeuds": [N(1, "valeur", valeur="7"), N(2, "sortie_pwm", broche="5")],
             "fils": [F(1, "valeur", 2, "e")]}
        code = generer_fs(g, "ESP32-DevKit")
        self.assertNotIn("n1_valeur", code.split("# @noeuds")[0])

    def test_afficher_grise_sans_texte(self):
        self.assertFalse(noeud_possible("afficher", {"afficher"}))
        self.assertTrue(noeud_possible("afficher", {"afficher", "texte"}))


class TestComposants(unittest.TestCase):
    """Nœuds de composants : afficheurs, servo, micro:bit, OSC."""

    def _ok(self, carte, noeuds, fils):
        g = {"version": 1, "cadence": 20, "noeuds": noeuds, "fils": fils}
        res = compiler(generer_fs(g, carte))
        self.assertTrue(res.succes, res.erreurs)
        return generer_fs(g, carte)

    def test_esp32(self):
        code = self._ok("ESP32-DevKit", [
            N(1, "entree_analogique", broche="34"), N(2, "servo"),
            N(3, "afficheur_4"), N(4, "lcd"), N(5, "osc"), N(6, "texte"),
            N(7, "lcd", ligne="2", texte="Bonjour")],
            [F(1, "valeur", 2, "e"), F(1, "valeur", 3, "e"),
             F(1, "valeur", 4, "e"), F(1, "valeur", 5, "e"),
             F(1, "valeur", 6, "e")])
        self.assertIn("creer_afficheur_tm1637(BROCHE_3_CLK, BROCHE_3_DIO)", code)
        self.assertIn('lcd_ecrire(ecran_0x27, 1, 0, "Bonjour")', code)
        self.assertIn("configurer_pwm(BROCHE_2, 50)", code)
        self.assertIn('OSC_destination("192.168.1.100", 8000)', code)

    def test_microbit(self):
        code = self._ok("microbit-v2", [
            N(1, "bouton_ab", bouton="B"), N(2, "image", image="triste"),
            N(3, "geste"), N(4, "hasard"), N(5, "nombre_matrice"),
            N(6, "note"), N(7, "accelerometre", axe="y"),
            N(8, "temperature")],
            [F(1, "etat", 2, "e"), F(3, "etat", 4, "tirer"),
             F(4, "valeur", 5, "e"), F(3, "etat", 6, "e")])
        self.assertIn('bouton_appuye("B")', code)
        self.assertIn('geste("shake")', code)
        self.assertIn("accelero_y()", code)

    def test_grise_selon_la_carte(self):
        from ..noyau.cible import obtenir_cible
        esp = obtenir_cible("ESP32-DevKit").fonctions_natives()
        mb = obtenir_cible("microbit-v2").fonctions_natives()
        pic = obtenir_cible("PIC16F877A").fonctions_natives()
        self.assertTrue(noeud_possible("afficheur_4", esp))
        self.assertFalse(noeud_possible("bouton_ab", esp))
        self.assertTrue(noeud_possible("bouton_ab", mb))
        self.assertFalse(noeud_possible("servo", pic))
        self.assertFalse(noeud_possible("lcd", pic))


class TestSequenceurEtAfficheurs(unittest.TestCase):
    def test_feu_tricolore_picaxe(self):
        from ..backends.simulateur_picaxe import SimulateurPICAXE
        with open(os.path.join(EXEMPLES, "picaxe_feu_tricolore_18m2_noeuds.fsp"),
                  encoding="utf-8") as f:
            res = compiler(f.read())
        attendu = {100: (1, 0, 0), 3200: (0, 1, 0), 6100: (0, 0, 1),
                   7200: (1, 0, 0)}
        for t, (rouge, vert, orange) in attendu.items():
            sim = SimulateurPICAXE(res.code_source)
            sim.executer(duree_ms=t)
            self.assertEqual((sim.sorties.get("B.0", 0), sim.sorties.get("B.2", 0),
                              sim.sorties.get("B.1", 0)), (rouge, vert, orange), t)

    def test_lcd_partage(self):
        code = generer_fs({"version": 1, "cadence": 20, "noeuds": [
            N(1, "lcd", texte="Haut"), N(2, "lcd", ligne="2", texte="Bas")],
            "fils": []}, "ESP32-DevKit")
        self.assertEqual(code.count("creer_lcd_i2c("), 1)

    def test_afficheurs_simules(self):
        """Le simulateur relève ce qu'affichent le TM1637 et le LCD."""
        import time
        from ..simulateur_ecran import Simulateur
        for nom, genre in (("compteur_tm1637_noeuds.fsp", "tm1637"),
                           ("station_meteo_lcd_noeuds.fsp", "lcd")):
            with open(os.path.join(EXEMPLES, nom), encoding="utf-8") as f:
                res = compiler(f.read())
            sim = Simulateur(sortie=lambda m: None, avec_ecran=False)
            sim.lancer(res.code_source)
            time.sleep(1.2)
            sim.arreter()
            recs = [r for r in sim.afficheurs_ext if r["genre"] == genre]
            self.assertEqual(len(recs), 1, nom)
            if genre == "tm1637":
                self.assertTrue(any(recs[0]["segs"]), recs[0])
            else:
                self.assertIn("Français Script", recs[0]["lignes"][0])
                self.assertIn("Potentio", recs[0]["lignes"][1])


class TestExemples(unittest.TestCase):
    def test_exemples(self):
        noms = [f for f in os.listdir(EXEMPLES) if f.endswith("_noeuds.fsp")]
        self.assertGreaterEqual(len(noms), 25)
        for n in noms:                  # chaque version en nœuds a son code
            self.assertTrue(os.path.exists(os.path.join(
                EXEMPLES, n.replace("_noeuds.fsp", ".fsp"))), n)
        for n in noms:
            with self.subTest(n):
                with open(os.path.join(EXEMPLES, n), encoding="utf-8") as f:
                    code = f.read()
                self.assertTrue(compiler(code).succes)
                self.assertIsNotNone(graphe_depuis_code(code))


class TestComportementPICAXE(unittest.TestCase):
    def lancer(self, entrees, adc, duree):
        from ..backends.simulateur_picaxe import SimulateurPICAXE
        res = compiler(generer_fs(petit_graphe("C.3", "B.1", "B.2"), "PICAXE-14M2"))
        self.assertTrue(res.succes, res.erreurs)
        sim = SimulateurPICAXE(res.code_source)
        sim.entrees.update(entrees)
        sim.adc.update(adc)
        sim.executer(duree_ms=duree)
        return sim

    def test_repos(self):
        sim = self.lancer({"C.3": 0}, {"B.2": 900}, 300)
        self.assertEqual(sim.sorties.get("B.1", 0), 0)

    def test_telerupteur(self):
        sim = self.lancer({"C.3": 1}, {"B.2": 900}, 300)
        self.assertEqual(sim.sorties.get("B.1"), 1)

    def test_minuterie_sur_obscurite(self):
        sim = self.lancer({"C.3": 0}, {"B.2": 10}, 300)
        self.assertEqual(sim.sorties.get("B.1"), 1)


if __name__ == "__main__":
    unittest.main()
