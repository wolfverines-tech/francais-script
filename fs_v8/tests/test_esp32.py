"""
Tests ESP32 — exécution réelle du MicroPython généré + flasheur
================================================================

Aucune carte ni port série requis, et portable Windows / Linux :
- un faux module « machine » permet d'EXÉCUTER le code généré ;
- une fausse liaison série rejoue le protocole raw REPL de MicroPython.

    python -m fs_v8.tests.test_esp32
"""
from __future__ import annotations

import builtins
import io
import struct
import sys
import time
import types
import unittest

from ..noyau.parseur import parser
from ..noyau.cible import obtenir_cible
from ..backends.backend_base import obtenir_backend
from ..backends.flasheur_esp32 import Connexion, ErreurESP32, envoyer_programme
from ..wizard_nouveau_projet import MODELES, generer_code


# ═════════════════════════════════════════════════════════════════════
# Faux matériel MicroPython
# ═════════════════════════════════════════════════════════════════════

def installer_faux_micropython():
    """Modules machine / network / bluetooth factices + time.sleep_ms."""
    journal = []

    class Pin:
        OUT, IN, PULL_UP = 1, 0, 2

        def __init__(self, n, mode=None, pull=None):
            self.n, self.v = n, 0
            journal.append(("pin", n, mode))

        def value(self, v=None):
            if v is None:
                return self.v
            self.v = v
            journal.append(("écrit", self.n, v))

    class ADC:
        ATTN_11DB = 3

        def __init__(self, pin):
            pass

        def atten(self, a):
            pass

        def read(self):
            return 2048

    class PWM:
        def __init__(self, pin, freq=1000, duty=0):
            journal.append(("pwm", pin.n, freq))

        def duty(self, d):
            journal.append(("rapport", d))

    class Bus:
        def __init__(self, *a, **k):
            pass

        def write(self, d):
            journal.append(("uart", d))

        def read(self):
            return b"OK"

        def writeto(self, a, d):
            journal.append(("i2c", a, list(d)))

        def readfrom(self, a, n):
            return bytes(range(n))

        def write_readinto(self, w, r):
            r[:] = bytes(b ^ 0xFF for b in w)

    machine = types.ModuleType("machine")
    machine.Pin, machine.ADC, machine.PWM = Pin, ADC, PWM
    machine.UART = machine.I2C = machine.SPI = Bus

    class WLAN:
        def __init__(self, i):
            self.ok = False

        def active(self, a=None):
            return True

        def connect(self, s, p):
            self.ok = True

        def disconnect(self):
            self.ok = False

        def isconnected(self):
            return self.ok

        def ifconfig(self):
            return ("192.168.1.42", "", "", "")

    network = types.ModuleType("network")
    network.STA_IF, network.WLAN = 0, WLAN

    sys.modules["machine"] = machine
    sys.modules["network"] = network
    time.sleep_ms = lambda ms: None
    time.ticks_ms = lambda: int(time.time() * 1000)
    time.ticks_diff = lambda a, b: a - b
    return journal


def compiler_esp(code, cible="ESP32-DevKit"):
    return obtenir_backend(obtenir_cible(cible)).compiler(parser(code))


def executer_une_fois(code_python):
    """Exécute au_demarrage() puis un seul tour de au_toujours()."""
    # Sans le point d'entrée : sur la carte il lance une boucle infinie
    code_python = code_python.split("# ─── Point d'entrée ───")[0]
    espace = {"__name__": "essai"}
    exec(compile(code_python, "main.py", "exec"), espace)
    sortie = io.StringIO()
    anc = sys.stdout
    sys.stdout = sortie
    try:
        if "au_demarrage" in espace:
            espace["au_demarrage"]()
        if "au_toujours" in espace:
            espace["au_toujours"]()
    finally:
        sys.stdout = anc
    return sortie.getvalue(), espace


class TestExecutionMicroPython(unittest.TestCase):
    """Bug : du code validé et compilé plantait sur la carte."""

    @classmethod
    def setUpClass(cls):
        cls.journal = installer_faux_micropython()

    def test_modeles_du_wizard_s_executent(self):
        for cible in ("ESP32-DevKit", "ESP32-C3", "ESP32-JC3248W535"):
            for m in MODELES:
                # les modèles à écran sont testés dans le simulateur
                # (test_ecran), qui fournit l'imitation de LVGL ; les
                # modèles à afficheur externe (TM1637, LCD I2C) sont
                # testés dans test_afficheurs qui a le vrai runtime
                if m.compatible(obtenir_cible(cible)) and \
                        "creer_ecran" not in m.natives and \
                        not m.id.startswith("aff_"):
                    with self.subTest(cible=cible, modele=m.id):
                        res = compiler_esp(generer_code(m.id, cible, "x"),
                                           cible)
                        self.assertTrue(res.succes)
                        executer_une_fois(res.code_source)

    def test_texte_plus_nombre(self):
        res = compiler_esp('#cible ESP32-DevKit\nfonction au_demarrage()\n'
                           '    afficher("adc=" + lire_adc(34))\nfin\n')
        sortie, _ = executer_une_fois(res.code_source)
        self.assertIn("adc=2048", sortie)

    def test_allumer_sans_configurer(self):
        """La broche se configure seule au lieu de ne rien faire."""
        self.journal.clear()
        res = compiler_esp('#cible ESP32-DevKit\nfonction au_demarrage()\n'
                           '    allumer_pin(2)\nfin\n')
        executer_une_fois(res.code_source)
        self.assertIn(("écrit", 2, 1), self.journal)

    def test_toutes_les_natives(self):
        res = compiler_esp("""#cible ESP32-DevKit
fonction au_demarrage()
    WiFi_connecter("r", "m")
    regler_pwm(5, 50)
    UART_envoyer("x")
    I2C_ecrire(60, [0, 1])
    afficher("i2c=" + I2C_lire(60, 2))
    afficher("spi=" + SPI_transfert([1]))
    WiFi_deconnecter()
fin
""")
        self.assertTrue(res.succes, res.erreurs)
        sortie, _ = executer_une_fois(res.code_source)
        self.assertIn("i2c=[0, 1]", sortie)
        self.assertIn("spi=[254]", sortie)

    def test_fonction_non_disponible_refusee_a_la_compilation(self):
        res = compiler_esp('#cible ESP32-DevKit\nfonction au_demarrage()\n'
                           '    BLE_connecter("AA")\nfin\n')
        self.assertFalse(res.succes)
        self.assertIn("pas encore disponible", res.erreurs[0])

    def test_pas_de_lvgl_ni_wifi_inutiles(self):
        res = compiler_esp('#cible ESP32-JC3248W535\n'
                           'fonction au_demarrage()\n    allumer_pin(5)\nfin\n',
                           "ESP32-JC3248W535")
        self.assertNotIn("lvgl", res.code_source)
        self.assertNotIn("network", res.code_source)

    def test_encodage_osc(self):
        """Format OSC 1.0 : chaînes alignées sur 4 octets, big-endian."""
        res = compiler_esp('#cible ESP32-DevKit\nfonction au_demarrage()\n'
                           '    OSC_envoyer("/a", 1)\nfin\n')
        _, espace = executer_une_fois(res.code_source)
        envoyes = []

        class Sock:
            def sendto(self, d, a):
                envoyes.append(d)
        espace["_osc_sock"] = Sock()
        espace["_osc_dest"] = ("127.0.0.1", 8000)
        espace["_fs_osc_envoyer"]("/a", 0.5)
        espace["_fs_osc_envoyer"]("/cue", 12, "Go")
        self.assertEqual(envoyes[0],
                         b"/a\x00\x00,f\x00\x00" + struct.pack(">f", 0.5))
        self.assertEqual(envoyes[1],
                         b"/cue\x00\x00\x00\x00,is\x00" +
                         struct.pack(">i", 12) + b"Go\x00\x00")


# ═════════════════════════════════════════════════════════════════════
# Fausse liaison série : protocole raw REPL
# ═════════════════════════════════════════════════════════════════════

class FausseSerie:
    """Carte MicroPython simulée, entièrement en mémoire."""

    def __init__(self, avec_micropython=True):
        self.sortie = b""
        self.raw = False
        self.tampon = b""
        self.fs = {}
        self.upy = avec_micropython
        self.espace = {}

    # API pyserial utilisée par Connexion
    @property
    def in_waiting(self):
        return len(self.sortie)

    def read(self, n=1):
        d, self.sortie = self.sortie[:n], self.sortie[n:]
        return d

    def reset_input_buffer(self):
        self.sortie = b""

    def close(self):
        pass

    def write(self, donnees):
        if not self.upy:
            self.sortie += b"ets Jun  8 2016\r\n"
            return
        for c in donnees:
            c = bytes([c])
            if self.raw:
                if c == b"\x04":
                    if not self.tampon:
                        self.raw = False
                        self.sortie += b"MPY: soft reboot\r\n"
                        continue
                    self._executer()
                elif c == b"\x02":
                    self.raw = False
                elif c == b"\x01":
                    self.tampon = b""
                    self.sortie += b"raw REPL; CTRL-B to exit\r\n>"
                elif c == b"\x03":
                    self.tampon = b""
                else:
                    self.tampon += c
            elif c == b"\x01":
                self.raw, self.tampon = True, b""
                self.sortie += b"\r\nraw REPL; CTRL-B to exit\r\n>"
            elif c == b"\x04":
                self.sortie += b"MPY: soft reboot\r\n"

    def _executer(self):
        carte = self

        class Fichier(io.BytesIO):
            def __init__(s, nom):
                super().__init__()
                s.nom = nom

            def close(s):
                carte.fs[s.nom] = s.getvalue()
                super().close()

        os_faux = types.SimpleNamespace(
            stat=lambda n: (0,) * 6 + (len(self.fs[n]),),
            mkdir=lambda n: None)
        tampon = io.StringIO()

        def ouvrir(n, m="r"):
            if "w" in m:
                return Fichier(n)
            if n not in self.fs:
                raise OSError(2, "ENOENT")
            return io.BytesIO(self.fs[n]) if "b" in m else \
                io.StringIO(self.fs[n].decode())
        self.espace.update(
            open=ouvrir,
            print=lambda *a, **k: builtins.print(*a, **{**k, "file": tampon}),
            __name__="__main__")
        code = self.tampon.decode("utf-8").replace("import os\n", "")
        if "machine.reset()" in code:          # redémarrage matériel
            self.sortie += b"OK\x04\x04>"
            self.redemarrages = getattr(self, "redemarrages", 0) + 1
            self.tampon = b""
            return
        self.espace["os"] = os_faux
        try:
            exec(code, self.espace)
            erreur = b""
        except Exception as e:
            erreur = f"Traceback:\r\n{type(e).__name__}: {e}\r\n".encode()
        # Tout arrive d'un seul bloc, comme sur une carte rapide
        self.sortie += (b"OK" + tampon.getvalue().encode() + b"\x04"
                        + erreur + b"\x04>")
        self.tampon = b""


class TestFlasheur(unittest.TestCase):

    def test_envoi_verifie_et_identique(self):
        serie = FausseSerie()
        code = "# é à ç\n" + "x = 1\n" * 400   # > 1 bloc, avec accents
        cx = envoyer_programme("TEST", code, journal=lambda m: None,
                               serie=serie)
        self.assertEqual(serie.fs["main.py"].decode("utf-8"), code)
        self.assertIn(b"MPY: soft reboot", serie.sortie)
        cx.fermer()

    def test_reponse_groupee_ok_sortie(self):
        """Bug : « OK + sortie + séparateurs » en un bloc perdait la sortie."""
        cx = Connexion("TEST", serie=FausseSerie())
        cx.entrer_raw()
        self.assertEqual(cx.executer("print(6 * 7)").strip(), "42")
        self.assertEqual(cx.executer("print('é')").strip(), "é")

    def test_erreur_sur_la_carte(self):
        cx = Connexion("TEST", serie=FausseSerie())
        cx.entrer_raw()
        with self.assertRaises(ErreurESP32) as ctx:
            cx.executer("1/0")
        self.assertIn("ZeroDivisionError", str(ctx.exception))

    def test_pilotes_deposes_une_seule_fois(self):
        serie = FausseSerie()
        pilotes = {"/lib/lv_config.py": "WIDTH = 320\n",
                   "/lib/axs15231b.py": "# pilote é\n" * 300}
        journal = []
        envoyer_programme("TEST", "print(1)\n", journal=journal.append,
                          serie=serie, fichiers=pilotes,
                          redemarrage_materiel=True)
        self.assertEqual(serie.fs["/lib/axs15231b.py"].decode(),
                         pilotes["/lib/axs15231b.py"])
        self.assertIn("✓ Pilotes : 2 fichier(s) déposé(s)", journal)
        self.assertEqual(serie.redemarrages, 1)
        journal.clear()
        envoyer_programme("TEST", "print(2)\n", journal=journal.append,
                          serie=serie, fichiers=pilotes,
                          redemarrage_materiel=True)
        self.assertIn("✓ Pilotes déjà à jour sur la carte", journal)
        # un pilote modifié est renvoyé, et lui seul
        pilotes["/lib/lv_config.py"] = "WIDTH = 480\n"
        journal.clear()
        envoyer_programme("TEST", "print(3)\n", journal=journal.append,
                          serie=serie, fichiers=pilotes)
        self.assertIn("✓ Pilotes : 1 fichier(s) déposé(s)", journal)

    def test_carte_sans_micropython(self):
        cx = Connexion("TEST", serie=FausseSerie(avec_micropython=False))
        with self.assertRaises(ErreurESP32) as ctx:
            cx.entrer_raw(tentatives=1)
        self.assertIn("Installer MicroPython", str(ctx.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
