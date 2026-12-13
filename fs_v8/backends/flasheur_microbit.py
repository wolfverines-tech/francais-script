"""
Flasheur BBC micro:bit — dépose le programme MicroPython sur la carte.

Pour v1 comme v2, on utilise uflash pour fabriquer un fichier HEX
universel (Universal Hex), qui embarque le firmware MicroPython des
deux versions ainsi que le programme utilisateur, puis on le copie
sur le lecteur USB « MICROBIT ». La carte se re-programme au vol.

Le repérage suit la même logique que pour le Pico : on parcourt les
volumes amovibles et on cherche un DETAILS.TXT qui contient
« micro:bit », ou à défaut un nom de volume « MICROBIT ».
"""

from __future__ import annotations
import os
import string
from pathlib import Path
from typing import Callable


def lecteurs_microbit(candidats=None) -> list:
    """Liste les micro:bit branchés en USB (comme des clés)."""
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
        details = d / "DETAILS.TXT"
        try:
            texte = details.read_text(encoding="utf-8",
                                       errors="replace").lower()
        except OSError:
            texte = ""
        if "micro:bit" in texte or "microbit" in texte:
            trouves.append(d)
            continue
        if d.name.upper() == "MICROBIT":
            trouves.append(d)
    return trouves


def fabriquer_hex(code_micropython: str) -> str:
    """Fabrique un fichier HEX universel embarquant le programme.
    Marche pour v1 et v2 : uflash embarque les deux firmwares."""
    import uflash
    return uflash.embed_fs_uhex(uflash._RUNTIME,
                                code_micropython.encode("utf-8"))


def flasher(cible_nom: str, code_micropython: str,
            journal: Callable[[str], None] = print,
            candidats=None) -> bool:
    """Envoie le programme sur le micro:bit. Renvoie True si OK.

    cible_nom : "microbit-v1" ou "microbit-v2" ; sert seulement au message.
    Le HEX universel embarque les deux firmwares donc la même méthode
    marche des deux côtés.
    """
    lecteurs = lecteurs_microbit(candidats)
    if not lecteurs:
        journal(
            "\u2717 Aucun micro:bit d\u00e9tect\u00e9.\n"
            "\u2192 Branche-le en USB avec un vrai c\u00e2ble (pas un "
            "c\u00e2ble de charge seule) ;\n  un lecteur \u00ab MICROBIT "
            "\u00bb doit appara\u00eetre dans l'explorateur.\n")
        return False

    if len(lecteurs) > 1:
        journal(f"\u26a0 Plusieurs micro:bit branch\u00e9s : "
                f"j'utilise le premier ({lecteurs[0]}).\n")
    lecteur = lecteurs[0]

    try:
        hex_data = fabriquer_hex(code_micropython)
    except Exception as e:
        journal(f"\u2717 Impossible de fabriquer le HEX : {e}\n")
        return False

    destination = lecteur / "programme.hex"
    try:
        # (open plutôt que write_text(newline=…), qui n'existe pas avant Python 3.10)
        with open(destination, "w", encoding="ascii", newline="\n") as f:
            f.write(hex_data)
    except OSError as e:
        journal(f"\u2717 Impossible d'\u00e9crire sur le micro:bit : {e}\n")
        return False

    version = "v1" if cible_nom == "microbit-v1" else "v2"
    journal(f"\u2713 Firmware et programme copi\u00e9s sur {lecteur} "
            f"(cible {version}).\n"
            "\u2713 Le micro:bit se reprogramme et red\u00e9marre.\n")
    return True
