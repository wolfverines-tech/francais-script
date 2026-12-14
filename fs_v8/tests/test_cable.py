"""Messages reçus par le câble USB : recevoir_valeur et lire_message
(11.4). La carte reçoit des lignes « NOM=valeur » d'une appli du PC."""
from __future__ import annotations

import time
import unittest
from pathlib import Path

from ..noyau.cible import obtenir_cible
from ..noyau.parseur import parser
from ..noyau.validation import valider
from ..backends.backend_base import obtenir_backend
from ..backends.simulateur_picaxe import SimulateurPICAXE

EXEMPLES = Path(__file__).resolve().parent.parent / "exemples"

PROG = """LED = 2
fonction au_demarrage()
    configurer_pin(LED, SORTIE)
fin
fonction au_toujours()
    si recevoir_valeur("led") == 1 alors
        allumer_pin(LED)
    sinon
        eteindre_pin(LED)
    fin
    m = lire_message()
    si m != "" alors
        afficher("reçu " + m)
    fin
    attendre(20)
fin
"""


def compiler(src, cible):
    if "#cible" not in src:
        src = f"#cible {cible}\n" + src
    p = parser(src)
    r = valider(p)
    assert r.valide(), [e.message for e in r.erreurs()]
    return obtenir_backend(obtenir_cible(cible)).compiler(p)


class TestCableMicroPython(unittest.TestCase):
    def test_compile_pour_les_cartes(self):
        for cible in ("ESP32-DevKit", "RP2040-Pico", "microbit-v2"):
            r = compiler(PROG.replace("LED = 2", "LED = 1"), cible)
            self.assertTrue(r.succes, (cible, r.erreurs))
            compile(r.code_source, "main.py", "exec")
            self.assertIn("def _fs_recevoir_valeur", r.code_source)

    def test_simulation(self):
        from ..simulateur_ecran import Simulateur
        r = compiler(PROG, "ESP32-DevKit")
        journal = []
        sim = Simulateur(sortie=journal.append, avec_ecran=False,
                         plateforme="esp32")
        sim.lancer(r.code_source)
        def attendre(condition, delai=5.0):
            fin = time.monotonic() + delai
            while time.monotonic() < fin and not condition():
                time.sleep(0.05)
            return condition()
        try:
            self.assertTrue(attendre(lambda: sim.broches.get(2) == 0))
            sim.envoyer_cable("LED=1")
            sim.envoyer_cable("bonjour")
            self.assertTrue(attendre(lambda: sim.broches.get(2) == 1))
            sim.envoyer_cable("Led = 0")          # majuscules indifférentes
            self.assertTrue(attendre(lambda: sim.broches.get(2) == 0))
            self.assertTrue(attendre(lambda: "reçu bonjour" in journal))
        finally:
            sim.arreter()


class TestCablePicaxe(unittest.TestCase):
    def test_serrxd_et_disconnect(self):
        src = ('LED = "C.1"\nfonction au_toujours()\n'
               '    si recevoir_valeur("LED") == 1 alors\n'
               '        allumer_pin(LED)\n    sinon\n'
               '        eteindre_pin(LED)\n    fin\nfin\n')
        r = compiler(src, "PICAXE-08M2")
        self.assertIn("disconnect", r.code_source)
        self.assertIn('serrxd [100, recu_1], ("LED="), #recu_LED', r.code_source)
        s = SimulateurPICAXE(r.code_source)
        s.executer(duree_ms=300)
        self.assertEqual(s.sorties.get("C.1"), 0)
        s.entree_serie += "LED=1\r\n"
        s.executer(duree_ms=700)
        self.assertEqual(s.sorties.get("C.1"), 1)
        s.entree_serie += "LED=0\r\n"
        s.executer(duree_ms=1200)
        self.assertEqual(s.sorties.get("C.1"), 0)

    def test_nom_obligatoirement_entre_guillemets(self):
        p = parser('n = "LED"\nfonction au_toujours()\n'
                   '    x = recevoir_valeur(n)\n    afficher(x)\nfin\n')
        r = obtenir_backend(obtenir_cible("PICAXE-08M2")).compiler(p)
        self.assertFalse(r.succes)
        self.assertIn("guillemets", r.erreurs[0])

    def test_exemples_code_et_noeuds(self):
        for nom in ("picaxe_liaison_pc_14m2", "picaxe_liaison_pc_14m2_noeuds"):
            src = (EXEMPLES / f"{nom}.fsp").read_text(encoding="utf-8")
            r = compiler(src, "PICAXE-14M2")
            s = SimulateurPICAXE(r.code_source)
            s.adc["B.2"] = 700
            s.executer(duree_ms=400)
            s.entree_serie += "LED=1\r\n"
            s.executer(duree_ms=900)
            self.assertEqual(s.sorties.get("B.1"), 1, nom)
            self.assertIn("POT=700", s.terminal, nom)


if __name__ == "__main__":
    unittest.main()
