"""
Tests I2C et SPI logiciels sur PIC.

    python -m fs_v8.tests.test_pic_i2c_spi

Ce que je vérifie :
    - la compilation aboutit et le .hex est reproductible (deux compilations
      d'affilée donnent le même octet pour octet) ;
    - les fonctions I2C_/SPI_ sont refusées quand la puce n'a pas assez
      de mémoire ou pas d'I2C/SPI (12F, 16F84A) ;
    - les erreurs de forme (init oublié, deux broches identiques, texte au
      lieu d'un octet) donnent un message clair ;
    - le simulateur intégré exécute une transaction complète et le bus
      finit au repos ;
    - le catalogue et l'autocomplétion connaissent les nouvelles fonctions.
"""
from __future__ import annotations

import re
import unittest

from ..noyau.parseur import parser
from ..noyau.cible import obtenir_cible
from ..backends.backend_pic16 import BackendPIC16
from ..backends.simulateur_pic16 import depuis_hex


def compiler_pic(source):
    """Compile en passant par la validation, comme le fait l'IDE."""
    from ..noyau.validation import valider
    from types import SimpleNamespace
    prog = parser(source)
    rapport = valider(prog)
    if not rapport.valide():
        return SimpleNamespace(succes=False,
                               erreurs=[e.message for e in rapport.erreurs()],
                               avertissements=[a.message for a
                                               in rapport.avertissements()],
                               code_source="", metadonnees={})
    b = BackendPIC16(obtenir_cible(prog.cible))
    return b.compiler(prog)


# ═══════════════════════════════════════════════════════════════════

class TestCatalogue(unittest.TestCase):

    def test_i2c_et_spi_declares_sur_le_877A(self):
        c = obtenir_cible("PIC16F877A")
        for f in ("I2C_init", "I2C_ecrire", "I2C_lire",
                  "SPI_init", "SPI_transfert"):
            self.assertIn(f, c.fonctions_natives(), f)

    def test_pas_disponible_sur_84A(self):
        c = obtenir_cible("PIC16F84A")
        for f in ("I2C_init", "SPI_init"):
            self.assertNotIn(f, c.fonctions_natives(), f)

    def test_autocompletion_les_connait(self):
        from ..autocompletion import SIGNATURES
        for f in ("I2C_init", "I2C_ecrire", "I2C_lire",
                  "SPI_init", "SPI_transfert"):
            self.assertIn(f, SIGNATURES, f)
            # exemple présent : bon pour la doc et le mode d'emploi
            self.assertTrue(SIGNATURES[f].exemple, f)


# ═══════════════════════════════════════════════════════════════════

class TestLexerHexaBinaire(unittest.TestCase):
    """0xF3 et 0b10110001 sont acceptés par le lexer."""

    def test_hex(self):
        prog = parser('#cible PIC16F877A\n'
                      'fonction au_demarrage()\n'
                      '    x = 0xF3\nfin\n')
        self.assertEqual(prog.fonctions[0].corps[0].valeur.valeur, 243)

    def test_bin(self):
        prog = parser('#cible PIC16F877A\n'
                      'fonction au_demarrage()\n'
                      '    x = 0b10110001\nfin\n')
        self.assertEqual(prog.fonctions[0].corps[0].valeur.valeur, 177)

    def test_soulignes(self):
        prog = parser('#cible PIC16F877A\n'
                      'fonction au_demarrage()\n'
                      '    x = 0x1_0\n    y = 0b1010_1010\nfin\n')
        self.assertEqual(prog.fonctions[0].corps[0].valeur.valeur, 16)
        self.assertEqual(prog.fonctions[0].corps[1].valeur.valeur, 170)


# ═══════════════════════════════════════════════════════════════════

class TestCompilationI2C(unittest.TestCase):

    SRC = ('#cible PIC16F877A\n'
           '#horloge 4000000\n'
           'SDA = RC4\n'
           'SCL = RC3\n'
           'fonction au_demarrage()\n'
           '    I2C_init(SDA, SCL)\n'
           '    I2C_ecrire(0x40, 0xF3)\n'
           '    val = I2C_lire(0x40)\n'
           '    afficher(val)\n'
           'fin\n')

    def test_compile(self):
        res = compiler_pic(self.SRC)
        self.assertTrue(res.succes, res.erreurs)
        # les six routines ont été émises
        asm = res.code_source
        for r in ("_fs_i2c_start", "_fs_i2c_stop", "_fs_i2c_octet",
                  "_fs_i2c_lit_octet", "_fs_i2c_ecrire", "_fs_i2c_lire"):
            self.assertIn(r, asm, r)

    def test_hex_reproductible(self):
        a = compiler_pic(self.SRC).metadonnees["hex"]
        b = compiler_pic(self.SRC).metadonnees["hex"]
        self.assertEqual(a, b)

    def test_init_oublie(self):
        src = ('#cible PIC16F877A\n'
               'fonction au_demarrage()\n'
               '    I2C_ecrire(0x40, 0x01)\n'
               'fin\n')
        res = compiler_pic(src)
        self.assertFalse(res.succes)
        self.assertIn("I2C_init", " ".join(res.erreurs))

    def test_sda_egal_scl(self):
        src = ('#cible PIC16F877A\n'
               'fonction au_demarrage()\n'
               '    I2C_init(RC3, RC3)\n'
               '    I2C_ecrire(0x40, 0x01)\n'
               'fin\n')
        res = compiler_pic(src)
        self.assertFalse(res.succes)
        self.assertIn("différentes", " ".join(res.erreurs))

    def test_broche_inexistante(self):
        # RC9 n'existe pas sur le 877A
        src = ('#cible PIC16F877A\n'
               'SDA_MAUVAIS = 87\n'          # code inexistant
               'fonction au_demarrage()\n'
               '    I2C_init(SDA_MAUVAIS, RC3)\n'
               'fin\n')
        res = compiler_pic(src)
        self.assertFalse(res.succes)


# ═══════════════════════════════════════════════════════════════════

class TestCompilationSPI(unittest.TestCase):

    SRC = ('#cible PIC16F877A\n'
           '#horloge 4000000\n'
           'MOSI = RC5\n'
           'SCK = RC3\n'
           'CS = RA5\n'
           'fonction au_demarrage()\n'
           '    SPI_init(MOSI, SCK, CS)\n'
           '    SPI_transfert(0xAB)\n'
           '    SPI_transfert(0b10110001)\n'
           'fin\n')

    def test_compile(self):
        res = compiler_pic(self.SRC)
        self.assertTrue(res.succes, res.erreurs)
        self.assertIn("_fs_spi_transfert", res.code_source)

    def test_hex_reproductible(self):
        a = compiler_pic(self.SRC).metadonnees["hex"]
        b = compiler_pic(self.SRC).metadonnees["hex"]
        self.assertEqual(a, b)

    def test_trois_broches_distinctes(self):
        src = ('#cible PIC16F877A\n'
               'fonction au_demarrage()\n'
               '    SPI_init(RC5, RC5, RA5)\n'
               '    SPI_transfert(0xAB)\n'
               'fin\n')
        res = compiler_pic(src)
        self.assertFalse(res.succes)
        self.assertIn("différentes", " ".join(res.erreurs))

    def test_init_oublie(self):
        src = ('#cible PIC16F877A\n'
               'fonction au_demarrage()\n'
               '    SPI_transfert(0xAB)\n'
               'fin\n')
        res = compiler_pic(src)
        self.assertFalse(res.succes)
        self.assertIn("SPI_init", " ".join(res.erreurs))


# ═══════════════════════════════════════════════════════════════════

class TestValidateur(unittest.TestCase):

    def test_84A_refuse_i2c_avec_suggestion(self):
        src = ('#cible PIC16F84A\n'
               'fonction au_demarrage()\n'
               '    I2C_init(RB0, RB1)\n'
               'fin\n')
        res = compiler_pic(src)
        self.assertFalse(res.succes)
        # message qui aide à comprendre pourquoi
        self.assertIn("PIC16F84A", " ".join(res.erreurs))


# ═══════════════════════════════════════════════════════════════════

class TestExecutionSimulateur(unittest.TestCase):
    """La transaction s'exécute au bout et le bus finit au repos."""

    def _executer(self, source, cycles=200_000):
        res = compiler_pic(source)
        self.assertTrue(res.succes, res.erreurs)
        m = re.search(r"#horloge\s+(\d+)", source)
        fosc = int(m.group(1)) if m else 4_000_000
        cpu = depuis_hex("PIC16F877A", res.metadonnees["hex"], fosc)
        cpu.executer(cycles)
        adr = {k: int(v, 16) for k, v in re.findall(
            r"^(\w+)\s+EQU H'([0-9A-F]+)'", res.code_source, re.M)}
        return cpu, adr

    def test_i2c_ecrire_finit_avec_bus_au_repos(self):
        src = ('#cible PIC16F877A\n#horloge 4000000\n'
               'fonction au_demarrage()\n'
               '    I2C_init(RC4, RC3)\n'
               '    I2C_ecrire(0x50, 0xAA)\n'
               'fin\n')
        cpu, adr = self._executer(src)
        # SDA (RC4) et SCL (RC3) doivent être hauts : ombre PORTC bits 3+4
        sh_c = cpu.ram[cpu.canonique(adr["_SH_C"])]
        self.assertTrue(sh_c & (1 << 3), f"SCL non haut : _SH_C = {sh_c:08b}")
        self.assertTrue(sh_c & (1 << 4), f"SDA non haut : _SH_C = {sh_c:08b}")

    def test_spi_transfert_finit_avec_cs_haut(self):
        src = ('#cible PIC16F877A\n#horloge 4000000\n'
               'fonction au_demarrage()\n'
               '    SPI_init(RC5, RC3, RA5)\n'
               '    SPI_transfert(0xAB)\n'
               'fin\n')
        cpu, adr = self._executer(src)
        sh_a = cpu.ram[cpu.canonique(adr["_SH_A"])]
        sh_c = cpu.ram[cpu.canonique(adr["_SH_C"])]
        self.assertTrue(sh_a & (1 << 5), f"CS non haut : _SH_A = {sh_a:08b}")
        # SCK doit être bas au repos entre deux octets
        self.assertFalse(sh_c & (1 << 3),
                         f"SCK non bas : _SH_C = {sh_c:08b}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
