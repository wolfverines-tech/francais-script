"""
Préférences persistantes de Français'Script — un simple JSON dans
%APPDATA%/FrancaisScript/preferences.json (Windows) ou ~/.config/
FrancaisScript/preferences.json (Linux/Mac).

Les clés API sont obscurcies (XOR avec une clé dérivée de l'environnement)
avant d'être écrites. Ce n'est pas du chiffrement fort — impossible sans
demander un mot de passe à chaque démarrage — mais ça évite qu'une clé
apparaisse en clair dans une capture d'écran ou une copie du fichier.

Utilisation :

    prefs = charger_preferences()
    prefs["ia"]["fournisseur"] = "gemini"
    prefs["ia"]["cles"]["gemini"] = "AIza..."
    sauver_preferences(prefs)
"""

from __future__ import annotations
import base64
import getpass
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any


def _dossier_prefs() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA",
                                    Path.home() / "AppData/Roaming"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library/Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME",
                                    Path.home() / ".config"))
    dossier = base / "FrancaisScript"
    dossier.mkdir(parents=True, exist_ok=True)
    return dossier


def _fichier_prefs() -> Path:
    return _dossier_prefs() / "preferences.json"


# ═════════════════════════════════════════════════════════════
# Obscurcissement des clés API
# ═════════════════════════════════════════════════════════════

def _cle_obscurcissement() -> bytes:
    """Clé dérivée du nom d'utilisateur : la même sur ce PC, pas ailleurs."""
    try:
        user = getpass.getuser()
    except Exception:
        user = "francais-script"
    graine = f"FrancaisScript::{user}::v9"
    return hashlib.sha256(graine.encode("utf-8")).digest()


def obscurcir(texte: str) -> str:
    """Encode une chaîne pour qu'elle ne soit pas lisible d'un coup d'œil."""
    if not texte:
        return ""
    cle = _cle_obscurcissement()
    octets = texte.encode("utf-8")
    xor = bytes(o ^ cle[i % len(cle)] for i, o in enumerate(octets))
    return "@" + base64.urlsafe_b64encode(xor).decode("ascii")


def deobscurcir(texte: str) -> str:
    """Inverse d'obscurcir. Renvoie "" si le texte n'est pas obscurci."""
    if not texte:
        return ""
    if not texte.startswith("@"):
        return texte           # laissé en clair volontairement
    try:
        xor = base64.urlsafe_b64decode(texte[1:])
        cle = _cle_obscurcissement()
        octets = bytes(o ^ cle[i % len(cle)] for i, o in enumerate(xor))
        return octets.decode("utf-8")
    except Exception:
        return ""


# ═════════════════════════════════════════════════════════════
# Chargement / sauvegarde
# ═════════════════════════════════════════════════════════════

_DEFAUT = {
    "ia": {
        "fournisseur": "gemini",
        "modeles": {},               # fournisseur → modèle explicite
        "cles_obscurcies": {},       # fournisseur → clé obscurcie
        "mode": "expliquer",         # "coder" ou "expliquer"
        "auto_compiler": True,       # boucle de correction si erreur
    },
}


def _fusionner(base: dict, patch: dict) -> dict:
    """Fusion récursive : les clés manquantes prennent la valeur par défaut."""
    resultat = dict(base)
    for k, v in patch.items():
        if isinstance(v, dict) and isinstance(resultat.get(k), dict):
            resultat[k] = _fusionner(resultat[k], v)
        else:
            resultat[k] = v
    return resultat


def charger_preferences() -> dict:
    """Charge les préférences ; renvoie les valeurs par défaut si absent."""
    fichier = _fichier_prefs()
    if not fichier.exists():
        return json.loads(json.dumps(_DEFAUT))     # copie profonde
    try:
        stockees = json.loads(fichier.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return json.loads(json.dumps(_DEFAUT))
    return _fusionner(_DEFAUT, stockees)


def sauver_preferences(prefs: dict) -> bool:
    """Enregistre les préférences dans le fichier utilisateur."""
    try:
        _fichier_prefs().write_text(
            json.dumps(prefs, indent=2, ensure_ascii=False),
            encoding="utf-8")
        return True
    except OSError:
        return False


# ═════════════════════════════════════════════════════════════
# Aides pour la gestion des clés
# ═════════════════════════════════════════════════════════════

def lire_cle(prefs: dict, fournisseur: str) -> str:
    obscurcie = prefs.get("ia", {}).get("cles_obscurcies", {}).get(
        fournisseur, "")
    return deobscurcir(obscurcie)


def ecrire_cle(prefs: dict, fournisseur: str, cle: str) -> None:
    prefs.setdefault("ia", {}).setdefault("cles_obscurcies", {})
    if cle:
        prefs["ia"]["cles_obscurcies"][fournisseur] = obscurcir(cle)
    else:
        prefs["ia"]["cles_obscurcies"].pop(fournisseur, None)
