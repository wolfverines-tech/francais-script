"""
Français'Script v8.1 — Flasheur ESP32 (MicroPython)
=====================================================

Envoie un programme compilé sur un ESP32 qui fait tourner MicroPython,
sans outil externe : on parle directement au « raw REPL » par le port
série (protocole documenté de MicroPython).

    lister_ports()                 → ports série, ESP32 probables en tête
    Connexion(port)                → connexion MicroPython
        .entrer_raw()              → Ctrl-C puis Ctrl-A
        .executer(code)            → exécute du Python sur la carte
        .ecrire_fichier(nom, txt)  → écrit un fichier (vérifié par taille)
        .redemarrer()              → redémarrage logiciel : main.py tourne
        .lire()                    → texte reçu depuis la carte
        .interrompre()             → Ctrl-C
    installer_micropython(port, bin, puce, journal)
                                   → efface et flashe le firmware (esptool)

Ligne de commande :
    python -m fs_v8.backends.flasheur_esp32              (liste des ports)
    python -m fs_v8.backends.flasheur_esp32 COM5 prog.fsp
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable, Optional

try:
    import serial
    from serial.tools import list_ports
except ImportError:  # l'IDE affichera un message clair
    serial = None
    list_ports = None


# Puces USB-série des cartes ESP32 courantes (VID → nom)
PUCES_USB = {
    0x10C4: "CP210x (Silicon Labs)",
    0x1A86: "CH340 / CH9102 (WCH)",
    0x303A: "USB natif Espressif (C3 / S3)",
    0x2E8A: "Raspberry Pi Pico (RP2040 / RP2350)",
    0x0403: "FTDI",
}

CTRL_A, CTRL_B, CTRL_C, CTRL_D = b"\x01", b"\x02", b"\x03", b"\x04"
INVITE_RAW = b"raw REPL; CTRL-B to exit\r\n>"


class ErreurESP32(Exception):
    """Erreur de communication, avec un message lisible pour l'IDE."""


@dataclass
class PortSerie:
    nom: str            # COM5, /dev/ttyUSB0…
    description: str
    puce: str           # puce USB reconnue, ou ""

    @property
    def probable_esp32(self) -> bool:
        return bool(self.puce)

    def libelle(self) -> str:
        return f"{self.nom} — {self.puce or self.description}"


def lister_ports() -> list:
    """Ports série disponibles, ESP32 probables en premier."""
    if list_ports is None:
        return []
    ports = []
    for p in list_ports.comports():
        ports.append(PortSerie(p.device, p.description or "",
                               PUCES_USB.get(p.vid or -1, "")))
    return sorted(ports, key=lambda p: (not p.probable_esp32, p.nom))


# ═════════════════════════════════════════════════════════════════════
# CONNEXION MICROPYTHON (raw REPL)
# ═════════════════════════════════════════════════════════════════════

class Connexion:
    """Dialogue avec MicroPython par le port série."""

    TAILLE_BLOC = 256

    def __init__(self, port: str, vitesse: int = 115200, serie=None):
        if serial is None and serie is None:
            raise ErreurESP32("Le module pyserial est absent.")
        try:
            self.serie = serie or serial.Serial(port, vitesse, timeout=0.1)
        except Exception as e:
            raise ErreurESP32(
                f"Impossible d'ouvrir {port} : {e}\n"
                "→ Port déjà utilisé (un autre logiciel ouvert sur ce port) ou carte "
                "débranchée ?") from e
        self.port = port
        self.vitesse = vitesse
        self._injectee = serie is not None
        self._reste = b""

    def fermer(self):
        try:
            self.serie.close()
        except Exception:
            pass

    # ─── lecture bas niveau ──────────────────────────────────────

    def _lire_jusqua(self, fin: bytes, delai: float) -> bytes:
        """Renvoie les octets jusqu'au marqueur inclus.

        Ce qui arrive APRÈS le marqueur reste dans self._reste pour la
        lecture suivante : la carte envoie souvent « OK », la sortie et
        les séparateurs d'un seul bloc.
        """
        limite = time.monotonic() + delai
        while True:
            i = self._reste.find(fin)
            if i >= 0:
                bloc = self._reste[:i + len(fin)]
                self._reste = self._reste[i + len(fin):]
                return bloc
            if time.monotonic() >= limite:
                raise TimeoutError(self._reste)
            n = self.serie.in_waiting
            morceau = self.serie.read(n or 1)
            if morceau:
                self._reste += morceau
            elif not n:
                time.sleep(0.005)

    def _vider(self):
        self._reste = b""
        self.serie.reset_input_buffer()

    def lire(self) -> str:
        """Ce que la carte a envoyé depuis la dernière lecture."""
        n = self.serie.in_waiting
        donnees = self._reste + (self.serie.read(n) if n else b"")
        self._reste = b""
        return donnees.decode("utf-8", "replace")

    # ─── protocole ───────────────────────────────────────────────

    def interrompre(self):
        self.serie.write(CTRL_C + CTRL_C)

    def entrer_raw(self, tentatives: int = 6):
        """Interrompt le programme en cours et passe en raw REPL.

        Plusieurs tentatives : à l'ouverture du port, certaines cartes
        redémarrent et mettent une à deux secondes à afficher l'invite.
        """
        for _ in range(tentatives):
            self.serie.write(b"\r" + CTRL_C + CTRL_C)
            time.sleep(0.15)
            self._vider()
            self.serie.write(b"\r" + CTRL_A)
            try:
                self._lire_jusqua(INVITE_RAW, 1.0)
                return
            except TimeoutError:
                continue
        raise ErreurESP32(
            "MicroPython ne répond pas sur ce port.\n"
            "→ Carte sans MicroPython ? Utilise « Installer MicroPython… ».\n"
            "→ Mauvais port, ou câble USB « charge seule » (sans données) ?")

    def sortir_raw(self):
        self.serie.write(CTRL_B)

    def executer(self, code: str, delai: float = 10.0) -> str:
        """Exécute du code sur la carte (en raw REPL), renvoie sa sortie."""
        donnees = code.encode("utf-8")
        for i in range(0, len(donnees), self.TAILLE_BLOC):
            self.serie.write(donnees[i:i + self.TAILLE_BLOC])
            time.sleep(0.01)  # laisse l'ESP32 vider son tampon USB
        self.serie.write(CTRL_D)
        try:
            self._lire_jusqua(b"OK", 2.0)
            sortie = self._lire_jusqua(CTRL_D, delai)[:-1]
            erreur = self._lire_jusqua(CTRL_D, delai)[:-1]
            self._lire_jusqua(b">", 1.0)
        except TimeoutError as e:
            raise ErreurESP32("La carte ne répond plus (délai dépassé).") from e
        if erreur.strip():
            raise ErreurESP32("Erreur sur la carte :\n" +
                              erreur.decode("utf-8", "replace").strip())
        return sortie.decode("utf-8", "replace")

    def ecrire_fichier(self, nom: str, contenu: str,
                       progression: Optional[Callable[[float], None]] = None):
        """Écrit un fichier sur la carte puis vérifie sa taille."""
        octets = contenu.encode("utf-8")
        self.executer(f"_f = open({nom!r}, 'wb')\n_w = _f.write")
        pas = 512
        for i in range(0, len(octets), pas):
            self.executer(f"_w({octets[i:i + pas]!r})")
            if progression:
                progression(min(1.0, (i + pas) / max(len(octets), 1)))
        self.executer("_f.close()\ndel _f, _w")
        recu = self.executer(
            f"import os\nprint(os.stat({nom!r})[6])").strip()
        if recu != str(len(octets)):
            raise ErreurESP32(f"{nom} : {recu} octets reçus au lieu de "
                              f"{len(octets)}. Réessaie l'envoi.")

    def infos_carte(self) -> str:
        return self.executer(
            "import sys\nprint(sys.implementation.name, "
            "'.'.join(str(n) for n in sys.implementation.version[:3]), "
            "'—', sys.platform)").strip()

    def empreinte_fichier(self, nom: str) -> str:
        """SHA-256 d'un fichier calculé SUR la carte ("" s'il manque)."""
        return self.executer(
            "import hashlib, binascii\n"
            "try:\n"
            "    _h = hashlib.sha256()\n"
            f"    with open({nom!r}, 'rb') as _f:\n"
            "        while True:\n"
            "            _b = _f.read(1024)\n"
            "            if not _b:\n"
            "                break\n"
            "            _h.update(_b)\n"
            "    print(binascii.hexlify(_h.digest()).decode())\n"
            "except OSError:\n"
            "    print('')\n").strip()

    def creer_dossier(self, nom: str):
        self.executer(f"import os\ntry:\n    os.mkdir({nom!r})\n"
                      "except OSError:\n    pass")

    def synchroniser(self, fichiers: dict, journal=print) -> int:
        """Dépose les fichiers absents ou différents. Renvoie le nombre
        de fichiers envoyés."""
        import hashlib
        envoyes = 0
        for nom, contenu in fichiers.items():
            dossier = nom.rsplit("/", 1)[0]
            if dossier:
                self.creer_dossier(dossier)
            attendu = hashlib.sha256(contenu.encode("utf-8")).hexdigest()
            if self.empreinte_fichier(nom) != attendu:
                journal(f"→ Dépôt de {nom} sur la carte…")
                self.ecrire_fichier(nom, contenu)
                envoyes += 1
        return envoyes

    def redemarrer_materiel(self, delai: float = 15.0):
        """machine.reset() puis reconnexion.

        Nécessaire pour LVGL (un redémarrage logiciel laisse l'écran dans
        un état invalide). Avec l'USB natif de l'ESP32-S3, le port
        disparaît quelques secondes : on le rouvre dès qu'il revient.
        """
        self.serie.write(b"import machine\r\nmachine.reset()\r\n" + CTRL_D)
        time.sleep(0.3)
        if self._injectee:
            return
        self.fermer()
        time.sleep(1.0)
        limite = time.monotonic() + delai
        while True:
            try:
                self.serie = serial.Serial(self.port, self.vitesse,
                                           timeout=0.1)
                self._reste = b""
                return
            except Exception:
                if time.monotonic() > limite:
                    raise ErreurESP32(
                        f"La carte n'est pas revenue sur {self.port} après "
                        "le redémarrage.\n→ Débranche/rebranche le câble "
                        "USB, puis relance F9.")
                time.sleep(0.5)

    def redemarrer(self):
        """Quitte le raw REPL et fait un redémarrage logiciel.

        MicroPython relance alors boot.py puis main.py : le programme
        démarre et sa sortie arrive par le port série.
        """
        self.sortir_raw()
        time.sleep(0.05)
        self.serie.write(CTRL_D)


def envoyer_programme(port: str, code_micropython: str,
                      journal: Callable[[str], None] = print,
                      serie=None, fichiers: Optional[dict] = None,
                      redemarrage_materiel: bool = False) -> "Connexion":
    """Chaîne complète : connexion, envoi de main.py, redémarrage.

    Renvoie la connexion ouverte pour que l'appelant affiche la sortie.
    """
    cx = Connexion(port, serie=serie)
    try:
        journal(f"→ Connexion à {port}…")
        cx.entrer_raw()
        journal(f"✓ {cx.infos_carte()}")
        if fichiers:
            n = cx.synchroniser(fichiers, journal)
            journal(f"✓ Pilotes : {n} fichier(s) déposé(s)" if n
                    else "✓ Pilotes déjà à jour sur la carte")
        taille = len(code_micropython.encode("utf-8"))
        journal(f"→ Envoi de main.py ({taille} octets)…")
        cx.ecrire_fichier("main.py", code_micropython)
        journal("✓ main.py écrit et vérifié")
        if redemarrage_materiel:
            journal("→ Redémarrage matériel de la carte…")
            cx.redemarrer_materiel()
        else:
            cx.redemarrer()
        journal("▶ Programme démarré sur la carte")
        return cx
    except Exception:
        cx.fermer()
        raise


# ═════════════════════════════════════════════════════════════════════
# INSTALLATION DE MICROPYTHON (esptool)
# ═════════════════════════════════════════════════════════════════════

# Adresse du firmware MicroPython selon la puce
ADRESSE_FIRMWARE = {"esp32": "0x1000", "esp32c3": "0x0", "esp32s3": "0x0"}
PUCE_PAR_CIBLE = {"ESP32-DevKit": "esp32", "ESP32-C3": "esp32c3",
                  "ESP32-JC3248W535": "esp32s3"}
FIRMWARE_CONSEILLE = {
    "esp32": "ESP32_GENERIC",
    "esp32c3": "ESP32_GENERIC_C3",
    "esp32s3": "ESP32_GENERIC_S3",
}
PAGE_FIRMWARES = "https://micropython.org/download/"


def installer_micropython(port: str, fichier_bin: str, puce: str,
                          journal: Callable[[str], None] = print,
                          options_flash: Optional[list] = None) -> bool:
    """Efface la flash puis écrit le firmware MicroPython.

    Utilise esptool comme bibliothèque : rien à installer à part.
    Sa sortie texte est redirigée vers journal().
    """
    import contextlib
    import io
    try:
        import esptool
    except ImportError:
        journal("✗ esptool absent")
        return False

    class Flux(io.TextIOBase):
        def write(self, t):
            for ligne in t.replace("\r", "\n").splitlines():
                if ligne.strip():
                    journal(ligne.rstrip())
            return len(t)

    adresse = ADRESSE_FIRMWARE.get(puce, "0x1000")
    etapes = [
        ("Effacement de la flash", ["--chip", puce, "--port", port,
                                    "erase-flash"]),
        ("Écriture de MicroPython", ["--chip", puce, "--port", port,
                                     "--baud", "460800", "write-flash",
                                     *(options_flash or []),
                                     "-z", adresse, fichier_bin]),
    ]
    # esptool 4 (celui de l'édition Windows 7) n'accepte que les noms
    # avec « _ » (erase_flash, --flash_mode) ; esptool 5 préfère les « - »
    version = str(getattr(esptool, "__version__", "5"))
    if version.split(".")[0].isdigit() and int(version.split(".")[0]) < 5:
        def ancien(a):
            if a in ("erase-flash", "write-flash", "read-flash", "chip-id",
                     "flash-id", "read-mac") or a.startswith("--flash-"):
                return a[:2] + a[2:].replace("-", "_") if a.startswith("--") \
                    else a.replace("-", "_")
            return a
        etapes = [(t, [ancien(a) for a in args]) for t, args in etapes]
    for titre, args in etapes:
        journal(f"═══ {titre} ═══")
        try:
            with contextlib.redirect_stdout(Flux()), \
                    contextlib.redirect_stderr(Flux()):
                esptool.main(args)
        except SystemExit as e:
            if e.code not in (0, None):
                journal(f"✗ {titre} : échec (code {e.code})")
                return False
        except Exception as e:
            journal(f"✗ {titre} : {e}")
            journal("→ Sur certaines cartes : maintiens BOOT enfoncé, "
                    "appuie sur EN/RST, relâche BOOT, puis recommence.")
            return False
    journal("✓ MicroPython installé. Débranche/rebranche la carte si besoin.")
    return True


# ═════════════════════════════════════════════════════════════════════
# LIGNE DE COMMANDE
# ═════════════════════════════════════════════════════════════════════

def main(argv=None):
    from ..chemins import console_utf8
    console_utf8()
    import sys
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        ports = lister_ports()
        print("Ports série :" if ports else "Aucun port série détecté.")
        for p in ports:
            print(f"  {'★' if p.probable_esp32 else ' '} {p.libelle()}")
        return 0
    port, fichier = argv[0], argv[1]
    from pathlib import Path
    from ..noyau.parseur import parser
    from ..noyau.validation import valider
    from ..noyau.cible import obtenir_cible
    from .backend_base import obtenir_backend
    source = Path(fichier).read_text(encoding="utf-8")
    prog = parser(source)
    rapport = valider(prog)
    if not rapport.valide():
        for e in rapport.erreurs():
            print("✗", e)
        return 1
    import re
    nom_cible = re.search(r"#cible\s+(\S+)", source).group(1)
    res = obtenir_backend(obtenir_cible(nom_cible)).compiler(prog)
    if not res.succes:
        print("\n".join(res.erreurs))
        return 1
    cx = envoyer_programme(port, res.code_source)
    print("── Sortie de la carte (Ctrl+C pour arrêter) ──")
    try:
        while True:
            t = cx.lire()
            if t:
                print(t, end="", flush=True)
            time.sleep(0.05)
    except KeyboardInterrupt:
        cx.interrompre()
        cx.fermer()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


# ═════════════════════════════════════════════════════════════════════
# RASPBERRY PI PICO : installation de MicroPython (fichier .uf2)
# ═════════════════════════════════════════════════════════════════════
# Pas d'esptool : on branche le Pico en maintenant BOOTSEL, il apparaît
# comme une clé USB (« RPI-RP2 » pour le RP2040, « RP2350 » pour le
# RP2350) ; copier le .uf2 dessus suffit, la carte redémarre seule.

FIRMWARE_PICO = {
    "RP2040-Pico": "RPI_PICO", "RP2040-PicoW": "RPI_PICO_W",
    "RP2350-Pico2": "RPI_PICO2", "RP2350-Pico2W": "RPI_PICO2_W",
}
PAGE_FIRMWARE_PICO = "https://micropython.org/download/"


def lecteurs_bootsel(candidats=None) -> list:
    """Lecteurs USB d'un Pico en mode BOOTSEL : [(chemin, puce)]."""
    import os
    import string
    from pathlib import Path
    if candidats is not None:
        candidats = [Path(c) for c in candidats]
    elif os.name == "nt":
        candidats = [Path(f"{l}:/") for l in string.ascii_uppercase[3:]]
    else:
        candidats = []
        for base in ("/media", "/run/media", "/Volumes"):
            b = Path(base)
            if b.exists():
                candidats += [d for d in b.glob("*") if d.is_dir()]
                candidats += [d for d in b.glob("*/*") if d.is_dir()]
    trouves = []
    for d in candidats:
        info = d / "INFO_UF2.TXT"
        try:
            texte = info.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if "RP2350" in texte:
            trouves.append((d, "RP2350"))
        elif "RPI-RP2" in texte or "RP2040" in texte:
            trouves.append((d, "RP2040"))
    return trouves


def installer_uf2(fichier_uf2: str, cible: str,
                  journal: Callable[[str], None] = print,
                  candidats=None) -> bool:
    """Copie le firmware .uf2 sur le Pico en mode BOOTSEL."""
    from pathlib import Path
    attendu = "RP2350" if cible.startswith("RP2350") else "RP2040"
    lecteurs = lecteurs_bootsel(candidats)
    if not lecteurs:
        journal("✗ Aucun Pico en mode BOOTSEL.\n→ Débranche le Pico, "
                "maintiens le bouton BOOTSEL, rebranche-le : un lecteur "
                "« RPI-RP2 » (Pico) ou « RP2350 » (Pico 2) apparaît.")
        return False
    bons = [(d, p) for d, p in lecteurs if p == attendu]
    if not bons:
        journal(f"✗ Le Pico branché est un {lecteurs[0][1]}, mais la cible "
                f"est un {attendu} : change de cible ou de carte.")
        return False
    nom = Path(fichier_uf2).name.upper()
    if FIRMWARE_PICO.get(cible, "") and \
            not nom.startswith(FIRMWARE_PICO[cible] + "-") and \
            not nom.startswith(FIRMWARE_PICO[cible] + "_"):
        journal(f"⚠ Le fichier ne semble pas prévu pour {cible} "
                f"(attendu : {FIRMWARE_PICO[cible]}-….uf2).")
    lecteur = bons[0][0]
    journal(f"→ Copie de {Path(fichier_uf2).name} sur {lecteur}…")
    try:
        (Path(lecteur) / Path(fichier_uf2).name).write_bytes(
            Path(fichier_uf2).read_bytes())
    except OSError as e:
        # le Pico redémarre dès la fin de la copie : le lecteur disparaît
        if Path(lecteur).exists():
            journal(f"✗ Copie impossible : {e}")
            return False
    journal("✓ MicroPython installé : le Pico redémarre (quelques "
            "secondes), puis F9 pour envoyer ton programme.")
    return True
