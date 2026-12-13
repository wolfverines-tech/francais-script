"""
Tests du backend PIC16 v9
==========================

- Tests d'exécution : le programme est assemblé par gpasm et exécuté dans
  gpsim (simulateur de PIC) ; on lit ensuite la RAM, les registres, les
  cycles écoulés et les octets envoyés sur la liaison série.
  → ignorés si gputils / gpsim ne sont pas installés.
- Tests de compilation (erreurs claires) : partout.

    python -m fs_v8.tests.test_pic16
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import unittest

from ..noyau.parseur import parser
from ..noyau.cible import obtenir_cible
from ..backends.backend_base import obtenir_backend
from ..backends.pic16_puces import PUCES

OUTILS = bool(shutil.which("gpasm") and shutil.which("gpsim"))
EXEMPLES = os.path.join(os.path.dirname(__file__), "..", "exemples")


def compiler(source):
    prog = parser(source)
    nom = re.search(r"#cible\s+(\S+)", source).group(1)
    return nom, obtenir_backend(obtenir_cible(nom)).compiler(prog)


class Simulation:
    """Assemble avec gpasm puis exécute dans gpsim."""

    def __init__(self, source):
        self.nom, self.res = compiler(source)
        assert self.res.succes, self.res.erreurs
        self.dossier = tempfile.mkdtemp()
        with open(os.path.join(self.dossier, "p.asm"), "w",
                  encoding="utf-8") as f:
            f.write(self.res.code_source)
        g = subprocess.run(["gpasm", "-q", "-o", "p.hex", "p.asm"],
                           cwd=self.dossier, capture_output=True, text=True)
        assert g.returncode == 0, g.stdout + g.stderr
        self.adr = {m.group(1): int(m.group(2), 16) for m in re.finditer(
            r"^(\w+)\s+EQU H'([0-9A-F]+)'", self.res.code_source, re.M)}

    def gpsim(self, lignes):
        script = [f"processor {PUCES[self.nom].gpsim}", "load p.hex"]
        script += lignes + ["quit"]
        with open(os.path.join(self.dossier, "s.stc"), "w",
                  encoding="utf-8") as f:
            f.write("\n".join(script) + "\n")
        return subprocess.run(
            ["gpsim", "-i", "-S", "disable", "-c", "s.stc"],
            capture_output=True, text=True, cwd=self.dossier,
            timeout=240).stdout

    def variables(self, noms, cycles=30000):
        out = self.gpsim([f"break c {cycles}", "run"] +
                         [f"x {self.adr['v_' + n]:#x}" for n in noms])
        val = {}
        for n in noms:
            a = self.adr["v_" + n]
            m = re.search(rf"\[0x{a:x}\] = 0x([0-9a-f]+)", out, re.I)
            val[n] = int(m.group(1), 16) if m else None
        return val

    def registres(self, noms, cycles=5000):
        out = self.gpsim([f"break c {cycles}", "run"] + list(noms))
        # la 1re réponse suit l'invite « **gpsim> » sur la même ligne
        return {n: int(re.search(rf"\b{n} = 0x([0-9a-f]+)", out,
                                 re.I).group(1), 16) for n in noms}

    def serie(self, cycles=400000):
        self.gpsim(["log on tx.log", "log w 0x19", f"break c {cycles}",
                    "run"])
        with open(os.path.join(self.dossier, "tx.log"),
                  encoding="latin-1") as f:
            octets = re.findall(r"Wrote: 0x([0-9A-Fa-f]+) to txreg", f.read())
        return bytes(int(o, 16) for o in octets).decode("utf-8")

    def cycles_jusqua(self, motif):
        with open(os.path.join(self.dossier, "p.lst"),
                  encoding="latin-1") as f:
            lst = f.read()
        adr = int(re.search(rf"^([0-9A-F]{{4}})\s+[0-9A-F]{{4}}\s+.*"
                            rf"{re.escape(motif)}", lst, re.M).group(1), 16)
        out = self.gpsim([f"break e {adr:#x}", "break c 5000000", "run",
                          "cycles"])
        return int(re.findall(r"(\d+) = 0x[0-9a-fA-F]{8}", out)[-1])


@unittest.skipUnless(OUTILS, "gpasm / gpsim non installés")
class TestExecutionPIC(unittest.TestCase):

    def test_calculs(self):
        s = Simulation("""#cible PIC16F84A
fonction au_demarrage()
    a = 200
    b = 7
    somme = a + b
    diff = b - a
    produit = 13 * b
    quotient = a / b
    reste = a % b
    div_zero = a / 0
fin
""")
        self.assertEqual(s.variables(["somme", "diff", "produit", "quotient",
                                      "reste", "div_zero"]),
                         dict(somme=207, diff=63, produit=91, quotient=28,
                              reste=4, div_zero=255))

    def test_comparaisons_aux_limites(self):
        ops = ["==", "!=", "<", ">", "<=", ">="]
        valeurs = [0, 1, 127, 128, 255]
        paires = [(a, b) for a in valeurs for b in valeurs]
        # par lots de 5 paires : 5 × 8 = 40 variables (RAM limitée)
        for debut in range(0, len(paires), 5):
            lignes, attendu = [], {}
            for k, (a, b) in enumerate(paires[debut:debut + 5]):
                lignes += [f"    x{k} = {a}", f"    y{k} = {b}"]
                for j, op in enumerate(ops):
                    lignes.append(f"    r{k}_{j} = x{k} {op} y{k}")
                    attendu[f"r{k}_{j}"] = int(eval(f"{a} {op} {b}"))
            s = Simulation("#cible PIC16F877A\nfonction au_demarrage()\n"
                           + "\n".join(lignes) + "\nfin\n")
            self.assertEqual(s.variables(list(attendu), 20000), attendu)

    def test_controle_et_fonctions(self):
        s = Simulation("""#cible PIC16F628A
total = 0
fonction au_demarrage()
    somme = 0
    pour i de 1 à 10 faire
        somme = somme + i
    fin
    n = 0
    pour j de 250 à 255 faire
        n = n + 1
    fin
    compte = 0
    tantque compte < 37 faire
        compte = compte + 3
    fin
    logique = 0
    si somme == 55 et non (compte == 0) alors
        logique = logique + 1
    fin
    imbrique = ajoute(1, ajoute(2, 3))
    tour()
    tour()
fin
fonction ajoute(a, b)
    retourner a + b
fin
fonction tour()
    total = total + 10
fin
""")
        self.assertEqual(
            s.variables(["somme", "n", "compte", "logique", "imbrique",
                         "total"]),
            dict(somme=55, n=6, compte=39, logique=1, imbrique=6, total=20))

    def test_attendre_au_cycle_pres(self):
        for fosc in (4_000_000, 20_000_000):
            def mesure(ms):
                return Simulation(
                    f"#cible PIC16F877A\n#horloge {fosc}\n"
                    f"fonction au_demarrage()\n    attendre({ms})\n"
                    "    allumer_pin(RD0)\nfin\n"
                ).cycles_jusqua("BSF     _SH_D,0")
            ms = (mesure(500) - mesure(1)) / (fosc / 4) * 1000 + 1
            self.assertAlmostEqual(ms, 500, places=3)

    def test_interruptions_sans_corrompre_le_programme(self):
        s = Simulation("""#cible PIC16F84A
tics = 0
erreurs = 0
fonction au_minuterie()
    tics = tics + 1
fin
fonction au_toujours()
    a = 9
    verif = a * 3
    si verif != 27 alors
        erreurs = erreurs + 1
    fin
fin
""")
        v = s.variables(["tics", "erreurs"], 500_000)     # 0,5 s
        self.assertIn(v["tics"], (48, 49, 50))
        self.assertEqual(v["erreurs"], 0)

    def test_eeprom_trois_architectures(self):
        for puce in ("PIC16F84A", "PIC16F628A", "PIC16F877A"):
            with self.subTest(puce=puce):
                s = Simulation(f"""#cible {puce}
fonction au_demarrage()
    EEPROM_ecrire(5, 123)
    EEPROM_ecrire(6, 45)
    lu = EEPROM_lire(5) + EEPROM_lire(6)
fin
""")
                self.assertEqual(s.variables(["lu"], 60000)["lu"], 168)

    def test_afficher_sur_liaison_serie(self):
        s = Simulation("""#cible PIC16F628A
fonction au_demarrage()
    t = 7
    afficher("Temp : " + t * 3 + " °C")
    afficher(0)
    afficher(255)
fin
""")
        self.assertEqual(s.serie(), "Temp : 21 °C\r\n0\r\n255\r\n")

    def test_pwm(self):
        s = Simulation("""#cible PIC16F628A
fonction au_demarrage()
    configurer_pwm(RB3, 1000)
    regler_pwm(RB3, 50)
fin
""")
        self.assertEqual(s.registres(["ccp1con", "pr2", "ccpr1l"]),
                         dict(ccp1con=0x0C, pr2=255, ccpr1l=128))

    def test_exemple_clignotant(self):
        with open(os.path.join(EXEMPLES, "clignotant_pic.fsp"),
                  encoding="utf-8") as f:
            s = Simulation(f.read())
        lignes = []
        for t in range(250_000, 2_250_000, 250_000):
            lignes += [f"break c {t}", "run", "portb"]
        out = s.gpsim(lignes)
        led = [int(v, 16) & 1 for v in re.findall(r"portb = 0x([0-9a-f]+)",
                                                  out)]
        self.assertEqual(led, [1, 1, 0, 0, 1, 1, 0, 0])


class TestErreursPIC(unittest.TestCase):
    """Sur PIC, ce qui est impossible est refusé avec une explication."""

    def erreur(self, source):
        _, res = compiler(source)
        self.assertFalse(res.succes)
        return res.erreurs[0]

    def test_messages(self):
        cas = {
            "fonction au_demarrage()\n    x = f(3)\nfin\n"
            "fonction f(n)\n    retourner f(n)\nfin\n": "Récursion",
            "fonction au_demarrage()\n    n = 3\n    allumer_pin(n)\nfin\n":
                "constante",
            "fonction au_demarrage()\n    allumer_pin(RC0)\nfin\n": "RC0",
            "fonction au_demarrage()\n    x = 300\nfin\n": "0 à 255",
            "fonction au_minuterie()\n    attendre(5)\nfin\n": "attendre",
            "fonction au_demarrage()\n    x = y + 1\nfin\n": "inconnue",
            "fonction au_demarrage()\n" +
            "".join(f"    v{i} = {i}\n" for i in range(80)) + "fin\n":
                "RAM insuffisante",
        }
        for corps, attendu in cas.items():
            with self.subTest(attendu=attendu):
                self.assertIn(attendu,
                              self.erreur("#cible PIC16F84A\n" + corps))

    def test_pile_limitee_a_8(self):
        corps = "fonction au_demarrage()\n    a()\nfin\n" + "".join(
            f"fonction {c}()\n    {chr(ord(c) + 1)}()\nfin\n"
            for c in "abcdefg") + "fonction h()\n    attendre(1)\nfin\n"
        self.assertIn("8 niveaux", self.erreur("#cible PIC16F84A\n" + corps))

    def test_negatif_modulo_256_avec_avertissement(self):
        _, res = compiler("#cible PIC16F84A\nfonction au_demarrage()\n"
                          "    x = -5\nfin\n")
        self.assertTrue(res.succes)
        self.assertIn("251", res.avertissements[0])
        self.assertIn("Ligne 3", res.avertissements[0])


# ═════════════════════════════════════════════════════════════════════
# ASSEMBLEUR INTÉGRÉ
# ═════════════════════════════════════════════════════════════════════

from ..backends.assembleur_pic16 import (Assembleur, ErreurAssemblage,
                                         assembler, lire_hex, vers_hex)


class TestAssembleur(unittest.TestCase):
    """Portable : aucune dépendance externe."""

    def mot(self, ligne, puce="PIC16F84A"):
        return Assembleur(puce).assembler(f"        {ligne}\n        END\n")[0]

    def test_codages_de_reference(self):
        # valeurs de la fiche technique PIC16F84A (jeu d'instructions)
        cas = {
            "MOVLW   H'2A'": 0x302A, "GOTO    5": 0x2805,
            "CALL    D'100'": 0x2064, "BSF     STATUS,RP0": 0x1683,
            "BCF     STATUS,RP0": 0x1283, "CLRF    PORTB": 0x0186,
            "MOVWF   TRISB": 0x0086, "DECFSZ  H'0C',F": 0x0B8C,
            "MOVF    H'0C',W": 0x080C, "BTFSS   STATUS,C": 0x1C03,
            "BTFSC   INTCON,GIE": 0x1B8B, "ADDLW   D'255'": 0x3EFF,
            "SUBLW   0": 0x3C00, "RETLW   0": 0x3400, "XORLW   1": 0x3A01,
            "RETURN": 0x0008, "RETFIE": 0x0009, "NOP": 0x0000,
            "SWAPF   STATUS,W": 0x0E03, "RLF     H'20',F": 0x0DA0,
        }
        for ligne, attendu in cas.items():
            with self.subTest(ligne=ligne):
                self.assertEqual(self.mot(ligne), attendu)

    def test_config_propre_a_chaque_puce(self):
        src = "        __CONFIG {} & _CP_OFF & _WDT_OFF & _PWRTE_ON\n" \
              "        END\n"
        m84 = Assembleur("PIC16F84A").assembler(src.format("_XT_OSC"))
        m628 = Assembleur("PIC16F628A").assembler(src.format("_XT_OSC"))
        self.assertEqual(m84[0x2007], 0x3FF1)
        self.assertEqual(m628[0x2007], 0x3FE1)   # _XT_OSC diffère !

    def test_hex_aller_retour_et_sommes(self):
        memoire = {0: 0x2805, 1: 0x3FFF, 5: 0x0008, 0x2007: 0x3FF1}
        texte = vers_hex(memoire)
        self.assertTrue(texte.startswith(":020000040000FA"))
        self.assertTrue(texte.rstrip().endswith(":00000001FF"))
        self.assertEqual(lire_hex(texte), memoire)
        abime = texte.replace("0528", "0529", 1)
        with self.assertRaises(ValueError):
            lire_hex(abime)

    def test_erreurs(self):
        cas = {"MOVLW   D'300'": "hors de 0-255", "GOTO    inconnu": "inconnu",
               "BSF     PORTB,9": "hors de 0-7", "GOTO    H'900'": "2048",
               "FOO     1": "inconnue"}
        for ligne, attendu in cas.items():
            with self.subTest(ligne=ligne):
                with self.assertRaises(ErreurAssemblage) as e:
                    self.mot(ligne)
                self.assertIn(attendu, str(e.exception))

    def test_compilateur_fournit_le_hex(self):
        with open(os.path.join(EXEMPLES, "clignotant_pic.fsp"),
                  encoding="utf-8") as f:
            _, res = compiler(f.read())
        memoire = lire_hex(res.metadonnees["hex"])
        self.assertEqual(memoire[0x2007], 0x3FF1)
        self.assertEqual(memoire[0] & 0x3800, 0x2800)      # GOTO _debut


@unittest.skipUnless(shutil.which("gpasm"), "gpasm non installé")
class TestAssembleurContreGpasm(unittest.TestCase):
    """Image mémoire identique à gpasm sur des programmes variés."""

    PROGRAMMES = {
        "calculs": """fonction au_demarrage()
    a = 200
    s = a * 3 / 7 % 5 + 1
    si a > s et non (s == 0) alors
        s = s - 1
    fin
    pour i de 1 à 10 pas 2 faire
        s = s + i
    fin
    x = f(1, f(2, 3))
fin
fonction f(u, v)
    retourner u * 3 - v
fin
""",
        "materiel": """tics = 0
fonction au_minuterie()
    tics = tics + 1
    basculer_pin(RB7)
fin
fonction au_toujours()
    si lire_pin(RB4) == 0 alors
        attendre(500)
    fin
    EEPROM_ecrire(3, tics)
fin
""",
    }

    def test_corpus(self):
        for puce in ("PIC16F84A", "PIC16F628A", "PIC16F648A", "PIC16F877A"):
            for nom, corps in self.PROGRAMMES.items():
                for fosc in (4_000_000, 20_000_000):
                    with self.subTest(puce=puce, prog=nom, fosc=fosc):
                        _, res = compiler(f"#cible {puce}\n#horloge {fosc}"
                                          f"\n{corps}")
                        d = tempfile.mkdtemp()
                        with open(os.path.join(d, "p.asm"), "w",
                                  encoding="utf-8") as f:
                            f.write(res.code_source)
                        subprocess.run(["gpasm", "-q", "-o", "p.hex",
                                        "p.asm"], cwd=d, check=True)
                        with open(os.path.join(d, "p.hex"),
                                  encoding="ascii") as f:
                            reference = lire_hex(f.read())
                        self.assertEqual(lire_hex(res.metadonnees["hex"]),
                                         reference)


# ═════════════════════════════════════════════════════════════════════
# SIMULATEUR INTÉGRÉ (portable : tourne aussi sous Windows)
# ═════════════════════════════════════════════════════════════════════

from ..backends.simulateur_pic16 import depuis_hex
from ..backends.assembleur_pic16 import adresse_de


class SimIntegre:
    def __init__(self, source):
        self.nom, self.res = compiler(source)
        assert self.res.succes, self.res.erreurs
        m = re.search(r"#horloge\s+(\d+)", source)
        self.fosc = int(m.group(1)) if m else 4_000_000
        self.cpu = depuis_hex(self.nom, self.res.metadonnees["hex"],
                              self.fosc)
        self.adr = {k: int(v, 16) for k, v in re.findall(
            r"^(\w+)\s+EQU H'([0-9A-F]+)'", self.res.code_source, re.M)}
        self.serie = bytearray()
        self.cpu.sortie_serie = self.serie.append

    def variables(self, noms, cycles=30000):
        self.cpu.executer(cycles)
        return {n: self.cpu.ram[self.cpu.canonique(self.adr["v_" + n])]
                for n in noms}

    def jusqua(self, motif):
        return self.cpu.executer_jusqua(
            adresse_de(self.res.code_source, self.nom, motif))


class TestSimulateurIntegre(unittest.TestCase):
    """Mêmes vérifications que dans gpsim, avec le simulateur intégré."""

    def test_calculs(self):
        s = SimIntegre("""#cible PIC16F84A
fonction au_demarrage()
    a = 200
    b = 7
    somme = a + b
    diff = b - a
    produit = 13 * b
    quotient = a / b
    reste = a % b
    div_zero = a / 0
fin
""")
        self.assertEqual(s.variables(["somme", "diff", "produit", "quotient",
                                      "reste", "div_zero"]),
                         dict(somme=207, diff=63, produit=91, quotient=28,
                              reste=4, div_zero=255))

    def test_comparaisons_aux_limites(self):
        ops = ["==", "!=", "<", ">", "<=", ">="]
        valeurs = [0, 1, 127, 128, 254, 255]
        paires = [(a, b) for a in valeurs for b in valeurs]
        for debut in range(0, len(paires), 5):
            lignes, attendu = [], {}
            for k, (a, b) in enumerate(paires[debut:debut + 5]):
                lignes += [f"    x{k} = {a}", f"    y{k} = {b}"]
                for j, op in enumerate(ops):
                    lignes.append(f"    r{k}_{j} = x{k} {op} y{k}")
                    attendu[f"r{k}_{j}"] = int(eval(f"{a} {op} {b}"))
            s = SimIntegre("#cible PIC16F877A\nfonction au_demarrage()\n" +
                           "\n".join(lignes) + "\nfin\n")
            self.assertEqual(s.variables(list(attendu), 20000), attendu)

    def test_controle_et_fonctions(self):
        s = SimIntegre("""#cible PIC16F628A
total = 0
fonction au_demarrage()
    somme = 0
    pour i de 1 à 10 faire
        somme = somme + i
    fin
    n = 0
    pour j de 250 à 255 faire
        n = n + 1
    fin
    imbrique = ajoute(1, ajoute(2, 3))
    tour()
    tour()
fin
fonction ajoute(a, b)
    retourner a + b
fin
fonction tour()
    total = total + 10
fin
""")
        self.assertEqual(s.variables(["somme", "n", "imbrique", "total"]),
                         dict(somme=55, n=6, imbrique=6, total=20))

    def test_attendre_au_cycle_pres(self):
        for fosc in (4_000_000, 20_000_000):
            def mesure(ms):
                return SimIntegre(
                    f"#cible PIC16F877A\n#horloge {fosc}\n"
                    f"fonction au_demarrage()\n    attendre({ms})\n"
                    "    allumer_pin(RD0)\nfin\n").jusqua("BSF     _SH_D,0")
            ms = (mesure(500) - mesure(1)) / (fosc / 4) * 1000 + 1
            self.assertAlmostEqual(ms, 500, places=3)

    def test_interruptions(self):
        s = SimIntegre("""#cible PIC16F84A
tics = 0
erreurs = 0
fonction au_minuterie()
    tics = tics + 1
fin
fonction au_toujours()
    a = 9
    verif = a * 3
    si verif != 27 alors
        erreurs = erreurs + 1
    fin
fin
""")
        v = s.variables(["tics", "erreurs"], 500_000)
        self.assertIn(v["tics"], (48, 49, 50))
        self.assertEqual(v["erreurs"], 0)

    def test_bouton_sur_rb0(self):
        s = SimIntegre("""#cible PIC16F84A
fronts = 0
fonction au_front_rb0()
    fronts = fronts + 1
fin
""")
        cpu = s.cpu
        cpu.executer(1000)
        for t in range(3):                      # 3 appuis-relâchers
            cpu.niveaux_externes[0] = 0
            cpu.executer(cpu.cycles + 2000)
            cpu.niveaux_externes[0] = 1
            cpu.executer(cpu.cycles + 2000)
        self.assertEqual(s.variables(["fronts"], cpu.cycles + 10)["fronts"], 3)

    def test_eeprom_trois_architectures(self):
        for puce in ("PIC16F84A", "PIC16F628A", "PIC16F877A"):
            with self.subTest(puce=puce):
                s = SimIntegre(f"""#cible {puce}
fonction au_demarrage()
    EEPROM_ecrire(5, 123)
    EEPROM_ecrire(6, 45)
    lu = EEPROM_lire(5) + EEPROM_lire(6)
fin
""")
                self.assertEqual(s.variables(["lu"], 60000)["lu"], 168)
                self.assertEqual(s.cpu.eeprom[5:7], [123, 45])

    def test_serie_dans_les_deux_sens(self):
        s = SimIntegre("""#cible PIC16F628A
fonction au_demarrage()
    t = 7
    afficher("Temp : " + t * 3 + " °C")
fin
fonction au_toujours()
    c = UART_lire()
    si c != 0 alors
        UART_envoyer(c + 1)
    fin
fin
""")
        s.cpu.executer(200_000)
        s.cpu.recevoir(b"HAL")
        s.cpu.executer(400_000)
        self.assertEqual(s.serie.decode("utf-8"), "Temp : 21 °C\r\nIBM")

    def test_adc(self):
        s = SimIntegre("""#cible PIC16F877A
v = 0
fonction au_toujours()
    v = lire_adc(3)
fin
""")
        s.cpu.analogiques[3] = 512                  # ≈ 2,5 V
        self.assertEqual(s.variables(["v"], 5000)["v"], 128)

    def test_exemple_clignotant(self):
        with open(os.path.join(EXEMPLES, "clignotant_pic.fsp"),
                  encoding="utf-8") as f:
            s = SimIntegre(f.read())
        led = []
        for t in range(250_000, 2_250_000, 250_000):
            s.cpu.executer(t)
            led.append(s.cpu.niveau_sortie(0))
        self.assertEqual(led, [1, 1, 0, 0, 1, 1, 0, 0])
        s.cpu.niveaux_externes[1] = 0              # bouton appuyé : éteinte
        s.cpu.executer(s.cpu.cycles + 600_000)
        self.assertEqual(s.cpu.niveau_sortie(0), 0)


class TestExempleVariateur(unittest.TestCase):
    """L'exemple livré pour le 877A, de bout en bout."""

    def test_variateur(self):
        with open(os.path.join(EXEMPLES, "variateur_pic877a.fsp"),
                  encoding="utf-8") as f:
            s = SimIntegre(f.read())
        cpu = s.cpu
        meta = s.res.metadonnees
        self.assertEqual((meta["sorties"], meta["entrees"], meta["adc"],
                          meta["pwm"], meta["uart"]),
                         ([24], [1], [0], 18, True))
        cpu.niveaux_externes[1] = 1                 # bouton relâché
        cpu.analogiques[0] = 512                    # 2,5 V
        cpu.executer(1_700_000)
        self.assertEqual(cpu.ram[cpu.adr["CCPR1L"]], 128)   # 50 %
        self.assertEqual(cpu.niveau_sortie(24), 0)
        cpu.niveaux_externes[1] = 0                 # appui 100 ms
        cpu.executer(1_800_000)
        cpu.niveaux_externes[1] = 1
        cpu.executer(3_500_000)
        self.assertEqual(cpu.niveau_sortie(24), 1)
        self.assertEqual(s.serie.decode("utf-8").replace("\r", ""),
                         "Variateur prêt\n" + "".join(
                             f"t={k} s  luminosité=50 %\n"
                             for k in (1, 2, 3)))


@unittest.skipUnless(OUTILS, "gpasm / gpsim non installés")
class TestSimulateurContreGpsim(unittest.TestCase):

    def test_interruptions_au_meme_cycle(self):
        src = """#cible PIC16F628A
tics = 0
fonction au_minuterie()
    tics = tics + 1
fin
fonction au_toujours()
    si tics > 50 alors
        tics = 0
    fin
fin
"""
        g = Simulation(src)
        out = g.gpsim(["break e 0x4"] + ["run", "cycles"] * 12)
        ref = [int(x) for x in re.findall(r"(\d+) = 0x[0-9a-fA-F]{8}", out)]
        cpu = SimIntegre(src).cpu
        nous = []
        while len(nous) < len(ref):
            pc = cpu.pc
            cpu.pas()
            if cpu.pc == 4 and pc != 3:
                nous.append(cpu.cycles)
        self.assertEqual(nous, ref)

    def test_memes_variables_au_meme_point(self):
        src = """#cible PIC16F877A
fonction au_demarrage()
    s = 0
    pour i de 1 à 30 faire
        s = s + i * 3 % 7
        EEPROM_ecrire(i, s)
    fin
    fini = EEPROM_lire(12)
    allumer_pin(RD7)
fin
"""
        g = Simulation(src)
        adr = adresse_de(g.res.code_source, "PIC16F877A", "BSF     _SH_D,7")
        out = g.gpsim([f"break e {adr:#x}", "run"] +
                      [f"x {g.adr['v_' + n]:#x}" for n in ("s", "i", "fini")])
        ref = {n: int(re.search(rf"\[0x{g.adr['v_' + n]:x}\] = 0x"
                                r"([0-9a-f]+)", out).group(1), 16)
               for n in ("s", "i", "fini")}
        s = SimIntegre(src)
        s.jusqua("BSF     _SH_D,7")
        nous = {n: s.cpu.ram[s.cpu.canonique(s.adr["v_" + n])]
                for n in ("s", "i", "fini")}
        self.assertEqual(nous, ref)


# ═════════════════════════════════════════════════════════════════════
# FLASHAGE PICKIT 3 (faux ipecmd en Python : portable)
# ═════════════════════════════════════════════════════════════════════

import sys
from pathlib import Path
from ..backends import flasheur_pickit3 as fp

FAUX_IPECMD = r"""
import sys, pathlib
pathlib.Path("commande.txt").write_text(" ".join(sys.argv[1:]))
scenario = pathlib.Path("scenario.txt").read_text()
print("DFP Version Used : PIC16Fxxx_DFP,1.3.42,Microchip")
if scenario == "ok":
    print("Programming/Verify complete"); sys.exit(0)
if scenario == "sans_alim":
    print("no voltage has been detected on VDD"); print("Connection Failed.")
    sys.exit(5)
if scenario == "cablage":
    print("Target Device ID (0x0) is an Invalid Device ID."); sys.exit(6)
print("Connection Failed."); sys.exit(7)
"""


class TestFlasheurPICkit3(unittest.TestCase):

    def setUp(self):
        self.dossier = Path(tempfile.mkdtemp())
        faux = self.dossier / "faux_ipecmd.py"
        faux.write_text(FAUX_IPECMD, encoding="utf-8")
        self.inst = fp.InstallationMPLAB(self.dossier, (6, 20),
                                         [sys.executable, str(faux)])
        with open(os.path.join(EXEMPLES, "clignotant_pic.fsp"),
                  encoding="utf-8") as f:
            _, res = compiler(f.read())
        # chemin avec espace et accent : ipecmd doit recevoir un nom simple
        sous = self.dossier / "Mes projets été"
        sous.mkdir()
        self.hex = sous / "clignotant éclair.hex"
        self.hex.write_text(res.metadonnees["hex"], encoding="ascii")

    def flasher(self, scenario, alimenter=False):
        (self.hex.parent / "scenario.txt").write_text(scenario,
                                                      encoding="utf-8")
        return fp.flasher("PIC16F84A", str(self.hex), alimenter,
                          journal=lambda m: None, installation=self.inst)

    def test_succes_et_commande(self):
        r = self.flasher("ok", alimenter=True)
        self.assertTrue(r.succes, r.message)
        cmd = (self.hex.parent / "commande.txt").read_text(encoding="utf-8")
        self.assertEqual(cmd, "-TPPK3 -P16F84A -Ffs_flash.hex -M -Y -OL -W5")
        self.assertFalse((self.hex.parent / "fs_flash.hex").exists())

    def test_diagnostics(self):
        cas = {"sans_alim": ("pas alimenté", "alimenter le montage"),
               "cablage": ("ne voit pas le PIC", "ICSP"),
               "autre": ("non détecté", "≤ 6.20")}
        for scenario, (message, solution) in cas.items():
            with self.subTest(scenario=scenario):
                r = self.flasher(scenario)
                self.assertFalse(r.succes)
                self.assertIn(message, r.message)
                self.assertIn(solution, r.solution)

    def test_alimentation_pickit_insuffisante(self):
        r = self.flasher("sans_alim", alimenter=True)
        self.assertIn("n'arrive pas à alimenter", r.message)
        self.assertIn("30 mA", r.solution)

    def test_choix_de_version_mplab(self):
        base = self.dossier / "Microchip"
        for v in ("v5.35", "v6.20", "v6.25"):
            ipe = base / v / "mplab_platform" / "mplab_ipe"
            ipe.mkdir(parents=True)
            (ipe / ("ipecmd.exe" if os.name == "nt" else "ipecmd.sh")
             ).write_text("", encoding="utf-8")
        os.environ["MPLABX_DIR"] = str(base)
        try:
            inst, info = fp.choisir_mplab()
            self.assertEqual(inst.version, (6, 20))    # pas la 6.25
            for v in ("v5.35", "v6.20"):
                import shutil as sh
                sh.rmtree(base / v)
            inst, info = fp.choisir_mplab()
            self.assertIsNone(inst)
            self.assertIn("6.25", info)
            self.assertIn("v6.20", info)
        finally:
            del os.environ["MPLABX_DIR"]


# ═════════════════════════════════════════════════════════════════════
# PIC12F675 / PIC12F683 (cœur mid-range, 8 broches)
# ═════════════════════════════════════════════════════════════════════

PROG_12F = """#cible {puce}
LED = GP2
BOUTON = GP3
compte = 0
fronts = 0
tics = 0
v = 0
fonction au_demarrage()
    a = 200
    somme = a + 7
    pour i de 1 à 10 faire
        compte = compte + i
    fin
    EEPROM_ecrire(3, 99)
    lu = EEPROM_lire(3)
fin
fonction au_minuterie()
    tics = tics + 1
fin
fonction au_toujours()
    si lire_pin(BOUTON) == 0 alors
        allumer_pin(GP4)
    sinon
        eteindre_pin(GP4)
    fin
    v = lire_adc(1)
fin
"""


class TestPIC12F(unittest.TestCase):

    def test_programme_complet(self):
        for puce in ("PIC12F675", "PIC12F683"):
            with self.subTest(puce=puce):
                s = SimIntegre(PROG_12F.format(puce=puce))
                cpu = s.cpu
                cpu.niveaux_externes[3] = 1          # bouton relâché
                cpu.analogiques[1] = 800
                v = s.variables(["somme", "compte", "lu", "tics", "v"],
                                100_000)
                self.assertEqual((v["somme"], v["compte"], v["lu"]),
                                 (207, 55, 99))
                self.assertIn(v["tics"], (9, 10))  # 100 ms / 10 ms
                self.assertEqual(v["v"], 800 >> 2)
                self.assertEqual(cpu.niveau_sortie(4), 0)
                cpu.niveaux_externes[3] = 0          # appui sur GP3
                cpu.executer(cpu.cycles + 2000)
                self.assertEqual(cpu.niveau_sortie(4), 1)

    def test_mclr_coupe_si_gp3_est_lue(self):
        _, res = compiler(PROG_12F.format(puce="PIC12F675"))
        self.assertIn("_MCLRE_OFF", res.code_source)
        _, res = compiler("#cible PIC12F675\nfonction au_demarrage()\n"
                          "    allumer_pin(GP0)\nfin\n")
        self.assertIn("_MCLRE_ON", res.code_source)

    def test_osccal_charge_mais_jamais_ecrase(self):
        s = SimIntegre(PROG_12F.format(puce="PIC12F675"))
        self.assertNotIn(0x3FF, lire_hex(s.res.metadonnees["hex"]))
        s.cpu.executer(200)
        self.assertEqual(s.cpu.ram[s.cpu.adr["OSCCAL"]], 0x80)

    def test_ansel_regle_sinon_broche_lue_zero(self):
        s = SimIntegre("#cible PIC12F675\nx = 0\nfonction au_toujours()\n"
                       "    x = lire_pin(GP0)\nfin\n")
        s.cpu.niveaux_externes[0] = 1
        self.assertEqual(s.variables(["x"], 2000)["x"], 1)
        self.assertEqual(s.cpu.ram[s.cpu.adr["ANSEL"]], 0)
        s.cpu.ram[s.cpu.adr["ANSEL"]] = 0x01        # si ANSEL était oublié
        self.assertEqual(s.cpu.lire_port("GP") & 1, 0)

    def test_front_sur_gp2(self):
        s = SimIntegre("#cible PIC12F683\nfronts = 0\n"
                       "fonction au_front_gp2()\n    fronts = fronts + 1\n"
                       "fin\n")
        cpu = s.cpu
        cpu.niveaux_externes[2] = 1
        cpu.executer(1000)
        for _ in range(4):
            cpu.niveaux_externes[2] = 0
            cpu.executer(cpu.cycles + 1000)
            cpu.niveaux_externes[2] = 1
            cpu.executer(cpu.cycles + 1000)
        self.assertEqual(s.variables(["fronts"], cpu.cycles + 5)["fronts"], 4)

    def test_pwm_683_sur_gp2(self):
        s = SimIntegre("#cible PIC12F683\nfonction au_demarrage()\n"
                       "    configurer_pwm(GP2, 1000)\n"
                       "    regler_pwm(GP2, 50)\nfin\n")
        s.cpu.executer(3000)
        a = s.cpu.adr
        self.assertEqual((s.cpu.ram[a["CCP1CON"]], s.cpu.ram[a["CCPR1L"]]),
                         (0x0C, 128))

    def test_683_frequences(self):
        _, res = compiler("#cible PIC12F683\n#horloge 8000000\n"
                          "fonction au_demarrage()\n    attendre(1)\nfin\n")
        self.assertIn("B'01110000'", res.code_source)       # IRCF = 111
        _, res = compiler("#cible PIC12F675\n#horloge 8000000\n"
                          "fonction au_demarrage()\n    attendre(1)\nfin\n")
        self.assertIn("4 MHz", res.erreurs[0])

    def test_erreurs_propres_aux_12f(self):
        cas = {"allumer_pin(RB0)": "RB0 n'existe pas",
               "allumer_pin(GP3)": "entrée seule",
               "x = lire_adc(4)": "0 à 3"}
        for corps, attendu in cas.items():
            with self.subTest(corps=corps):
                _, res = compiler("#cible PIC12F675\nfonction au_demarrage()"
                                  f"\n    {corps}\nfin\n")
                self.assertIn(attendu, res.erreurs[0])


class TestPIC12F629(unittest.TestCase):
    """12F675 sans ADC : pas d'ANSEL, même calibration OSCCAL."""

    SOURCE = """#cible PIC12F629
compte = 0
fonction au_demarrage()
    pour i de 1 à 10 faire
        compte = compte + i
    fin
    EEPROM_ecrire(3, 99)
    lu = EEPROM_lire(3)
fin
fonction au_toujours()
    si lire_pin(GP3) == 0 alors
        allumer_pin(GP2)
    sinon
        eteindre_pin(GP2)
    fin
fin
"""

    def test_simulateur(self):
        s = SimIntegre(self.SOURCE)
        self.assertNotIn("ANSEL", s.res.code_source)
        self.assertIn("OSCCAL", s.res.code_source)
        s.cpu.niveaux_externes[3] = 1
        self.assertEqual(s.variables(["compte", "lu"], 60000),
                         dict(compte=55, lu=99))
        self.assertEqual(s.cpu.niveau_sortie(2), 0)
        s.cpu.niveaux_externes[3] = 0
        s.cpu.executer(s.cpu.cycles + 2000)
        self.assertEqual(s.cpu.niveau_sortie(2), 1)

    def test_pas_d_adc(self):
        _, res = compiler("#cible PIC12F629\nfonction au_demarrage()\n"
                          "    x = lire_adc(0)\nfin\n")
        self.assertIn("pas de convertisseur", res.erreurs[0])

    @unittest.skipUnless(OUTILS, "gpasm / gpsim non installés")
    def test_contre_gpasm_et_gpsim(self):
        from ..backends.assembleur_pic16 import vers_hex
        g = Simulation(self.SOURCE)
        with open(os.path.join(g.dossier, "p.hex"), encoding="ascii") as f:
            self.assertEqual(lire_hex(f.read()),
                             lire_hex(g.res.metadonnees["hex"]))
        memoire = lire_hex(g.res.metadonnees["hex"])
        memoire.setdefault(0x3FF, 0x3480)
        with open(os.path.join(g.dossier, "p.hex"), "w",
                  encoding="ascii") as f:
            f.write(vers_hex(memoire))
        self.assertEqual(g.variables(["compte", "lu"], 60000),
                         dict(compte=55, lu=99))


class TestExempleClignoteur12F(unittest.TestCase):

    def test_vitesse_reglee_par_le_potentiometre(self):
        with open(os.path.join(EXEMPLES, "clignoteur_12f675.fsp"),
                  encoding="utf-8") as f:
            s = SimIntegre(f.read())
        cpu = s.cpu
        cpu.niveaux_externes[3] = 1

        def bascules(volts):
            cpu.analogiques[1] = volts / 5 * 1023
            n, prec, fin = 0, cpu.niveau_sortie(2), cpu.cycles + 2_000_000
            while cpu.cycles < fin:
                cpu.executer(cpu.cycles + 1000)
                if cpu.niveau_sortie(2) != prec:
                    n, prec = n + 1, cpu.niveau_sortie(2)
            return n
        rapide, lent = bascules(0), bascules(5)
        self.assertGreater(rapide, 90)          # ≈ 20 ms
        self.assertLess(lent, 20)               # ≈ 147 ms
        cpu.niveaux_externes[3] = 0             # bouton : pause
        etat = cpu.niveau_sortie(2)
        cpu.executer(cpu.cycles + 1_000_000)
        self.assertEqual(cpu.niveau_sortie(2), etat)


@unittest.skipUnless(OUTILS, "gpasm / gpsim non installés")
class TestPIC12FContreReferences(unittest.TestCase):

    def test_gpasm_et_gpsim(self):
        from ..backends.assembleur_pic16 import vers_hex
        for puce in ("PIC12F675", "PIC12F683"):
            with self.subTest(puce=puce):
                g = Simulation(PROG_12F.format(puce=puce))
                with open(os.path.join(g.dossier, "p.hex"),
                          encoding="ascii") as f:
                    self.assertEqual(lire_hex(f.read()),
                                     lire_hex(g.res.metadonnees["hex"]))
                # gpsim : calibration d'usine en 0x3FF (simulation seulement)
                memoire = lire_hex(g.res.metadonnees["hex"])
                memoire.setdefault(0x3FF, 0x3480)
                with open(os.path.join(g.dossier, "p.hex"), "w",
                          encoding="ascii") as f:
                    f.write(vers_hex(memoire))
                v = g.variables(["somme", "compte", "lu"], 100_000)
                self.assertEqual(v, dict(somme=207, compte=55, lu=99))


if __name__ == "__main__":
    unittest.main(verbosity=2)
