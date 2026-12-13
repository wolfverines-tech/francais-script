"""
Français'Script 11.3 — Compilateurs PICAXE officiels de l'utilisateur
=====================================================================

Français'Script ne contient PAS les compilateurs PICAXE : leur licence
interdit de les redistribuer. Ce module se contente de retrouver ceux que
l'utilisateur a installés lui-même (avec le logiciel de programmation
PICAXE, ou téléchargés sur le site du fabricant) et de les lancer :

    -s            vérification complète de la syntaxe, sans la puce ;
    -cPORT        téléchargement dans la puce par le câble USB.

    chercher(puce, dossier_prefere)  → chemin de l'exécutable ou None
    verifier(exe, code)              → Rapport(ok, message, octets, maxi)
    envoyer(exe, code, port)         → Rapport (attend la fin du transfert)
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

# nom de la puce Français'Script → nom du compilateur
NOMS = {
    "PICAXE-08M2": "picaxe08m2",
    "PICAXE-14M2": "picaxe14m2",
    "PICAXE-18M2": "picaxe18m2",
    "PICAXE-20M2": "picaxe20m2",
    "PICAXE-28X2": "picaxe28x2",
}

# emplacements habituels (le dossier choisi dans les préférences passe avant)
_DOSSIERS_WINDOWS = [
    r"C:\Program Files (x86)\Revolution Education\PICAXE Editor 6\Compilers",
    r"C:\Program Files\Revolution Education\PICAXE Editor 6\Compilers",
    r"C:\Program Files (x86)\Revolution Education\PICAXE Editor 6",
    r"C:\Program Files\Revolution Education\PICAXE Editor 6",
]
_DOSSIERS_LINUX = ["~/picaxe", "~/linaxe/compiler_linux", "/usr/local/bin",
                   "/opt/picaxe"]


@dataclass
class Rapport:
    ok: bool
    message: str
    octets: int = 0
    maxi: int = 0
    ligne: int = 0          # ligne du .bas en cause (0 si inconnue)


def _nom_exe(puce: str) -> str | None:
    base = NOMS.get(puce)
    if not base:
        return None
    return base + (".exe" if sys.platform.startswith("win") else "")


def chercher(puce: str, dossier_prefere: str = "") -> Path | None:
    """Chemin du compilateur officiel pour cette puce, ou None."""
    nom = _nom_exe(puce)
    if not nom:
        return None
    dossiers = [dossier_prefere] if dossier_prefere else []
    dossiers += _DOSSIERS_WINDOWS if sys.platform.startswith("win") \
        else _DOSSIERS_LINUX
    for d in dossiers:
        if not d:
            continue
        racine = Path(os.path.expanduser(d))
        for candidat in (racine / nom, racine / "Compilers" / nom):
            if candidat.is_file():
                return candidat
    return None


def _lancer(exe: Path, options: list[str], code: str,
            delai: float) -> tuple[int, str, str]:
    """Écrit le .bas dans un dossier temporaire et lance le compilateur.
    Renvoie (code retour, sortie, contenu du fichier .err)."""
    d = tempfile.mkdtemp(prefix="fs_picaxe_")
    fichier = Path(d) / "programme.bas"
    # le compilateur lit un texte ANSI : les accents des commentaires
    # sont remplacés plutôt que de bloquer la compilation
    fichier.write_text(code, encoding="latin-1", errors="replace")
    options_proc = {}
    if sys.platform.startswith("win"):
        options_proc["creationflags"] = 0x08000000      # pas de console
    p = subprocess.run([str(exe), *options, str(fichier)], cwd=d,
                       capture_output=True, timeout=delai,
                       **options_proc)
    sortie = (p.stdout + p.stderr).decode("latin-1", errors="replace")
    err = fichier.with_suffix(".err")
    texte_err = err.read_text(encoding="latin-1", errors="replace") \
        if err.exists() else ""
    return p.returncode, sortie, texte_err


def _analyser(retour: int, sortie: str, err: str) -> Rapport:
    m = re.search(r"Memory used\s*=\s*(\d+)\s*out of\s*(\d+)", sortie)
    if retour == 0:
        if m:
            return Rapport(True, f"programme accepté : {m.group(1)} octets "
                                 f"sur {m.group(2)}", int(m.group(1)),
                           int(m.group(2)))
        return Rapport(True, "programme accepté")
    texte = (err or sortie).strip()
    ml = re.search(r"line#\s*(\d+)", texte)
    lignes = [l for l in texte.splitlines() if l.strip()]
    resume = lignes[-1] if lignes else "erreur inconnue"
    resume = resume.replace("Error:", "erreur :").replace("syntax error",
                                                          "erreur de syntaxe")
    if not ml and re.search(r"hardware not found|not found|no response",
                            texte, re.I):
        resume = ("puce introuvable : vérifiez le câble, l'alimentation de "
                  "la carte et le port choisi")
    return Rapport(False, resume, ligne=int(ml.group(1)) if ml else 0)


def verifier(exe: Path, code: str) -> Rapport:
    """Vérification de la syntaxe par le compilateur officiel (option -s)."""
    try:
        return _analyser(*_lancer(exe, ["-s"], code, 30))
    except (OSError, subprocess.SubprocessError) as e:
        return Rapport(False, f"le compilateur n'a pas pu être lancé : {e}")


def envoyer(exe: Path, code: str, port: str) -> Rapport:
    """Téléchargement dans la puce par le câble (option -cPORT)."""
    if not port:
        return Rapport(False, "choisissez d'abord le port du câble")
    try:
        return _analyser(*_lancer(exe, [f"-c{port}"], code, 120))
    except subprocess.TimeoutExpired:
        return Rapport(False, "pas de réponse de la puce en 2 minutes : "
                              "coupez puis remettez l'alimentation de la carte "
                              "pendant l'envoi")
    except (OSError, subprocess.SubprocessError) as e:
        return Rapport(False, f"le compilateur n'a pas pu être lancé : {e}")


def ports_series() -> list[str]:
    """Ports série présents (le câble USB apparaît comme l'un d'eux)."""
    try:
        from serial.tools import list_ports
        return [p.device for p in list_ports.comports()]
    except Exception:
        return []
