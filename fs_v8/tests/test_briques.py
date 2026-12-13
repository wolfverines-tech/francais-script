"""
Tests des briques « trip » : comptage d'impulsions, afficheurs HT1621,
sauvegarde, port série du PC — portables (Windows compris).

    python -m fs_v8.tests.test_briques
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path

from ..noyau.parseur import parser
from ..noyau.validation import valider
from ..noyau.cible import obtenir_cible
from ..backends.backend_base import obtenir_backend, litteral_texte
from ..backends.backend_esp32 import RUNTIME_ESP32, BROCHES_BUS
from ..simulateur_ecran import Simulateur

EXEMPLES = Path(__file__).parent.parent / "exemples"
SEG = {"0": 0x7D, "1": 0x60, "2": 0x3E, "3": 0x7A, "4": 0x63, "5": 0x5B,
       "6": 0x5F, "7": 0x70, "8": 0x7F, "9": 0x7B, " ": 0, "-": 0x02}


def compiler(source, cible):
    prog = parser(source)
    assert valider(prog).valide()
    res = obtenir_backend(obtenir_cible(cible)).compiler(prog)
    assert res.succes, res.erreurs
    return res.code_source


class TestHT1621(unittest.TestCase):
    """Trames comparées à l'algorithme de valerionew/ht1621-7-seg."""

    def setUp(self):
        niveaux, self.trames, en_cours = {}, [], []

        class Pin:
            OUT, IN = 1, 0

            def __init__(s, n, mode=None, pull=None, value=None):
                s.n = n
                if value is not None:
                    s.value(value)

            def value(s, v=None):
                if v is None:
                    return niveaux.get(s.n, 0)
                ancien = niveaux.get(s.n)
                niveaux[s.n] = v
                if s.n == 5 and ancien == 0 and v == 1 and \
                        niveaux.get(4) == 0:
                    en_cours.append(niveaux.get(6, 0))
                if s.n == 4 and v == 1 and ancien == 0:
                    self.trames.append(en_cours[:])
                    en_cours.clear()
        espace = {"Pin": Pin}
        exec(RUNTIME_ESP32["ht1621"].format(**BROCHES_BUS["defaut"]), espace)
        self.aff = espace["_FsHT1621"](4, 5, 6)

    def ram(self):
        return {int("".join(map(str, t[3:9])), 2):
                int("".join(map(str, t[9:])), 2)
                for t in self.trames if len(t) == 17 and t[:3] == [1, 0, 1]}

    def test_initialisation(self):
        init = [int("".join(map(str, t)), 2) for t in self.trames[:6]]
        self.assertEqual(init, [0x852, 0x830, 0x800, 0x80A, 0x802, 0x806])

    def test_nombres(self):
        cas = [(123.45, 2, "12345", 2), (7, -1, "7", 0), (-12.5, 1, "-125", 1),
               (0.5, 2, "050", 2), (999999, 0, "999999", 0),
               (1.2345, -1, "123", 2), (42.0, 3, "42000", 3)]
        for valeur, dec, chiffres, prec in cas:
            with self.subTest(valeur=valeur):
                self.trames.clear()
                self.aff.nombre(valeur, dec)
                buf = [SEG[c] for c in chiffres.rjust(6)]
                if prec:
                    buf[6 - prec] |= 0x80
                attendu = {(5 - i) * 2: o for i, o in enumerate(buf)}
                self.assertEqual(self.ram(), attendu)

    def test_depassement(self):
        self.trames.clear()
        self.aff.nombre(1234567, 0)
        r = self.ram()
        self.assertEqual([r[k] for k in (10, 8, 6, 4, 2, 0)],
                         [0, 0, 0, 0x1F, 0x06, 0x06])          # « Err »


class TestTripSimule(unittest.TestCase):
    """Comptage, afficheurs décodés et sauvegarde dans le simulateur F6."""

    def lancer(self, cible="ESP32-C3", impulsions=0, fichiers=None):
        code = compiler((EXEMPLES / "trip_esp32.fsp").read_text(
            encoding="utf-8").replace("ESP32-C3", cible), cible)
        journal = []
        sim = Simulateur(sortie=journal.append, avec_ecran=False,
                         plateforme="rp2" if cible.startswith("RP2")
                         else "esp32")
        if fichiers:
            sim.fichiers.update(fichiers)
        sim.impulsions_par_s = impulsions
        sim.lancer(code)
        return sim, journal

    def test_comptage_et_afficheurs(self):
        for cible in ("ESP32-C3", "RP2040-Pico"):
            with self.subTest(cible=cible):
                sim, journal = self.lancer(cible, impulsions=400)
                time.sleep(1.2)
                n = sim.espace["_fs_compteurs"][4]
                sim.arreter()
                self.assertTrue(300 < n < 520, n)
                self.assertEqual(len(sim.afficheurs), 2)
                self.assertTrue(all(d.allume for d in sim.afficheurs))
                partiel = sim.afficheurs[0].chiffres()
                self.assertTrue(any(o & 0x80 for o in partiel[3:]))

    def test_sauvegarde_survit_au_redemarrage(self):
        sim, _ = self.lancer(impulsions=1000)
        time.sleep(1.0)
        sim.impulsions_par_s = 0
        time.sleep(0.6)                 # arrêt du véhicule → sauvegarde
        sim.arreter()
        self.assertIn("fs_donnees.json", sim.fichiers)
        self.assertNotIn("fs_donnees.json.tmp", sim.fichiers)
        sauve = dict(sim.fichiers)
        sim2, journal = self.lancer(fichiers=sauve)
        time.sleep(0.3)
        sim2.arreter()
        self.assertTrue(journal[0].startswith("Trip prêt"))
        self.assertNotIn("total 0.0 km", journal[0])

    def test_bouton_non_alimente_par_le_curseur(self):
        sim, journal = self.lancer(impulsions=500)
        time.sleep(0.5)
        sim.arreter()
        self.assertFalse([l for l in journal if "remis à zéro" in l])


class TestCablageTrip(unittest.TestCase):

    def test_capteur_bouton_afficheurs(self):
        from ..vue_cablage import analyser_cablage
        s = analyser_cablage((EXEMPLES / "trip_esp32.fsp").read_text(
            encoding="utf-8"))
        par_broche = {b.index_io: b for b in s.broches}
        self.assertEqual(par_broche[4].role, "entree")          # capteur
        self.assertIn("CAP1", par_broche[4].composants)
        self.assertEqual(par_broche[9].role, "entree")          # bouton RAZ
        self.assertEqual(par_broche[5].composants, ["AFF1.CS", "AFF2.CS"])
        self.assertEqual(par_broche[10].composants, ["AFF2.WR"])
        bom = {v: n for t, v, n, _ in s.nomenclature()}
        self.assertEqual(bom["LCD HT1621 (PDC-6X1)"], 2)
        self.assertEqual([a for n, a in s.avertissements if n == "err"], [])


class TestTextes(unittest.TestCase):

    def test_litteraux(self):
        for t in ("OK\r\n", 'a"b', "c:\\x", "été\t\x02"):
            self.assertEqual(eval(litteral_texte(t)), t)

    def test_saut_de_ligne_compile(self):
        for cible in ("PC", "ESP32-DevKit"):
            code = compiler(f'#cible {cible}\nfonction au_demarrage()\n'
                            '    afficher("a\\r\\nb")\nfin\n', cible)
            compile(code, "prog.py", "exec")


class TestPortSeriePC(unittest.TestCase):
    """Port virtuel en boucle de pyserial (loop://) : portable."""

    def test_boucle(self):
        try:
            import serial      # noqa: F401
        except ImportError:
            self.skipTest("pyserial absent")
        src = ('#cible PC\nfonction au_demarrage()\n'
               '    si port_ouvrir("loop://", 9600) alors\n'
               '        port_ecrire("TRIP 12.5\\r\\n")\n'
               '        afficher("ligne=" + port_lire_ligne())\n'
               '        port_ecrire("AB")\n'
               '        afficher("hexa=" + port_lire_hexa())\n'
               '        port_fermer()\n    fin\n'
               '    sauvegarder("essai", 42)\n'
               '    afficher("relu=" + charger("essai", 0))\nfin\n')
        dossier = tempfile.mkdtemp()
        chemin = os.path.join(dossier, "prog.py")
        with open(chemin, "w", encoding="utf-8") as f:
            f.write(compiler(src, "PC"))
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        sortie = subprocess.run([sys.executable, chemin], capture_output=True,
                                text=True, encoding="utf-8", timeout=30,
                                env=env)
        self.assertEqual(sortie.stdout.split(),
                         ["ligne=TRIP", "12.5", "hexa=41", "42", "relu=42"],
                         sortie.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
