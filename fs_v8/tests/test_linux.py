"""Tests de la famille « Carte Linux » (Raspberry Pi, Orange Pi)."""
from __future__ import annotations

import contextlib
import glob as _glob
import io
import os
import sys
import tempfile
import textwrap
import time
import types
import unittest

from ..noyau.parseur import parser
from ..noyau.validation import valider
from ..noyau.cible import obtenir_cible, lister_cibles, Famille
from ..backends.backend_base import obtenir_backend
from ..backends.backend_linux import (brochage_carte, alias_carte,
                                      ALIMENTATIONS)

ICI = os.path.dirname(os.path.abspath(__file__))
EXEMPLES = os.path.join(os.path.dirname(ICI), "exemples")


def compiler(code, cible="RaspberryPi-400"):
    prog = parser(f"#cible {cible}\n" + textwrap.dedent(code))
    return obtenir_backend(obtenir_cible(cible)).compiler(prog)


FAUX_GPIOD_V2 = '''
import enum, types
JOURNAL = []
class _D(enum.Enum): INPUT = 1; OUTPUT = 2
class _V(enum.Enum): INACTIVE = 0; ACTIVE = 1
class _B(enum.Enum): PULL_UP = 1
line = types.SimpleNamespace(Direction=_D, Value=_V, Bias=_B)
PUCES = {"/dev/gpiochip0": ("pinctrl-bcm2711", {"GPIO17": 17, "GPIO27": 27})}
class LineSettings:
    def __init__(self, direction=None, output_value=None):
        self.direction, self.output_value, self.bias = direction, output_value, None
class Chip:
    def __init__(s, p): s.p = p
    def __enter__(s): return s
    def __exit__(s, *a): pass
    def get_info(s): return types.SimpleNamespace(label=PUCES[s.p][0])
    def line_offset_from_id(s, n):
        if n in PUCES[s.p][1]: return PUCES[s.p][1][n]
        raise OSError(n)
class _Req:
    def __init__(s, p, c):
        s.p = p
        JOURNAL.append(("req", {o: (r.direction.name, r.bias) for o, r in c.items()}))
    def set_value(s, o, v): JOURNAL.append(("set", o, v.name))
    def get_value(s, o): return _V.INACTIVE
    def release(s): pass
def request_lines(p, consumer, config): return _Req(p, config)
'''

FAUX_GPIOD_V1 = '''
JOURNAL = []
LINE_REQ_DIR_OUT = 1; LINE_REQ_DIR_IN = 2; LINE_REQ_FLAG_BIAS_PULL_UP = 32
class _L:
    def __init__(s, i): s.i = i
    def name(s): return ""
    def request(s, consumer, type, default_vals=None, flags=0):
        JOURNAL.append(("req", s.i, type, flags))
    def set_value(s, v): JOURNAL.append(("set", s.i, v))
    def get_value(s): return 0
    def release(s): pass
class Chip:
    def __init__(s, p): s.p = p
    def label(s): return "1c20800.pinctrl"
    def num_lines(s): return 224
    def get_line(s, i): return _L(i)
    def close(s): pass
'''

PROGRAMME = """
LED = 11
fonction au_demarrage()
    configurer_pin(LED, SORTIE)
    configurer_pin(13, ENTREE)
    allumer_pin(LED)
    si lire_pin(13) == 0 alors
        eteindre_pin(LED)
    fin
fin
"""


def executer_avec(faux_module, code):
    """Exécute le code produit avec une fausse bibliothèque gpiod."""
    d = tempfile.mkdtemp()
    with open(os.path.join(d, "gpiod.py"), "w", encoding="utf-8") as f:
        f.write(faux_module)
    sys.path.insert(0, d)
    sys.modules.pop("gpiod", None)
    sys.modules.pop("_fs_sim", None)
    vrai_glob = _glob.glob
    _glob.glob = lambda m: (["/dev/gpiochip0"] if "gpiochip" in m
                            else vrai_glob(m))
    try:
        import gpiod
        ns = {"__name__": "__main__"}
        with contextlib.redirect_stdout(io.StringIO()):
            exec(compile(code, "prog", "exec"), ns)
        return ns, gpiod.JOURNAL
    finally:
        _glob.glob = vrai_glob
        sys.path.remove(d)
        sys.modules.pop("gpiod", None)


class TestCatalogue(unittest.TestCase):
    def test_cartes(self):
        noms = [c.nom for c in lister_cibles() if c.famille == Famille.LINUX]
        for n in ("RaspberryPi-400", "RaspberryPi-5", "OrangePi-One"):
            self.assertIn(n, noms)

    def test_fonctions(self):
        c = obtenir_cible("OrangePi-One")
        for f in ("configurer_pin", "lire_pin", "regler_pwm",
                  "creer_fenetre", "port_ouvrir", "sauvegarder"):
            self.assertTrue(c.peut_faire(f), f)
        self.assertFalse(c.peut_faire("lire_adc"))

    def test_brochage(self):
        for carte in ("RaspberryPi-400", "OrangePi-One"):
            b = brochage_carte(carte)
            self.assertEqual(len(b), 28)
            self.assertFalse(set(b) & set(ALIMENTATIONS))
            self.assertEqual(len(set(b) | set(ALIMENTATIONS)), 40)
        self.assertEqual(alias_carte("RaspberryPi-5")["GPIO17"], 11)
        self.assertEqual(alias_carte("OrangePi-One")["PA7"], 29)


class TestCompilation(unittest.TestCase):
    def test_programme(self):
        r = compiler(PROGRAMME)
        self.assertTrue(r.succes, r.erreurs)
        self.assertIn("libgpiod", r.code_source)

    def test_broche_alimentation(self):
        r = compiler("fonction au_demarrage()\n    allumer_pin(6)\nfin\n")
        self.assertFalse(r.succes)
        self.assertIn("GND", r.erreurs[0])

    def test_nom_de_carte(self):
        self.assertTrue(compiler('B = "GPIO27"\nfonction au_demarrage()\n'
                                 '    configurer_pin(B, ENTREE)\nfin\n').succes)
        r = compiler('B = "PA7"\nfonction au_demarrage()\n'
                     '    configurer_pin(B, ENTREE)\nfin\n')
        self.assertFalse(r.succes)
        self.assertIn("GPIO17", r.erreurs[0])

    def test_pas_d_adc(self):
        prog = parser("#cible OrangePi-One\nfonction au_demarrage()\n"
                      "    v = lire_adc(3)\nfin\n")
        self.assertFalse(valider(prog).valide())


class TestExecution(unittest.TestCase):
    def test_gpiod_v2_raspberry(self):
        ns, j = executer_avec(FAUX_GPIOD_V2, compiler(PROGRAMME).code_source)
        self.assertEqual(ns["_fs_mode"], "gpiod2")
        self.assertIn(("req", {17: ("OUTPUT", None)}), j)
        self.assertTrue(any(x[0] == "req" and 27 in x[1]
                            and x[1][27][1] is not None for x in j))
        self.assertEqual([x for x in j if x[0] == "set"][-1],
                         ("set", 17, "INACTIVE"))

    def test_gpiod_v1_orange(self):
        code = compiler(PROGRAMME, "OrangePi-One").code_source
        ns, j = executer_avec(FAUX_GPIOD_V1, code)
        self.assertEqual(ns["_fs_mode"], "gpiod1")
        self.assertIn(("req", 1, 1, 0), j)            # broche 11 = PA1
        self.assertIn(("req", 0, 2, 32), j)           # broche 13 = PA0
        self.assertEqual([x for x in j if x[0] == "set"][-1], ("set", 1, 0))

    def test_simulation_console(self):
        code = compiler(PROGRAMME).code_source
        sys.modules.pop("_fs_sim", None)
        vrai_glob = _glob.glob
        _glob.glob = lambda m: [] if "gpiochip" in m else vrai_glob(m)
        sortie = io.StringIO()
        try:
            with contextlib.redirect_stdout(sortie):
                exec(compile(code, "prog", "exec"), {"__name__": "__main__"})
        finally:
            _glob.glob = vrai_glob
        self.assertIn("broche 11 (GPIO17) → allumée", sortie.getvalue())

    def test_montage(self):
        from ..vue_montage import MoteurLinux
        r = compiler("""
        LED = 11
        fonction au_demarrage()
            configurer_pin(LED, SORTIE)
            configurer_pin(13, ENTREE)
        fin
        fonction au_toujours()
            si lire_pin(13) == 0 alors
                allumer_pin(LED)
            sinon
                eteindre_pin(LED)
            fin
            attendre(10)
        fin
        """)
        m = MoteurLinux(r, lambda t: None)
        try:
            time.sleep(0.15)
            self.assertEqual(m.sortie(11), 0.0)
            m.appuyer(13, True)
            time.sleep(0.15)
            self.assertEqual(m.sortie(11), 1.0)
        finally:
            m.arreter()
            time.sleep(0.05)
            sys.modules.pop("_fs_sim", None)


class TestOutils(unittest.TestCase):
    def test_exemples(self):
        noms = [f for f in os.listdir(EXEMPLES) if f.startswith("linux_")]
        self.assertGreaterEqual(len(noms), 4)
        for n in noms:
            with self.subTest(n):
                with open(os.path.join(EXEMPLES, n), encoding="utf-8") as f:
                    prog = parser(f.read())
                rap = valider(prog)
                self.assertTrue(rap.valide())
                self.assertTrue(obtenir_backend(rap.cible).compiler(prog).succes)

    def test_assistant(self):
        from ..wizard_nouveau_projet import (MODELES, generer_code,
                                             cibles_de_famille)
        for c in cibles_de_famille("LINUX"):
            modeles = [m for m in MODELES if m.compatible(c)]
            self.assertGreaterEqual(len(modeles), 5)
            for m in modeles:
                prog = parser(generer_code(m.id, c.nom, "Essai"))
                self.assertTrue(obtenir_backend(c).compiler(prog).succes,
                                (c.nom, m.id))

    def test_cablage(self):
        from ..vue_cablage import analyser_cablage
        s = analyser_cablage('#cible OrangePi-One\nLED = "PA7"\n'
                             'fonction au_demarrage()\n'
                             '    configurer_pin(LED, SORTIE)\nfin\n')
        self.assertEqual(s.broches[0].physique[0], 29)

    def test_preparation_carte(self):
        from .. import carte_linux
        script = carte_linux.script_preparation()
        self.assertIn("python3-libgpiod", script)
        self.assertNotIn('"', carte_linux.commande_preparation())
        cmds = carte_linux.commandes_association("pi", "192.168.1.42")
        self.assertIn("authorized_keys", cmds[-1])


if __name__ == "__main__":
    unittest.main()
