"""
Français'Script — ressources de la carte ESP32 JC3248W535
==========================================================

L'écran de la JC3248W535 (contrôleur AXS15231B en QSPI, tactile I2C)
demande un firmware MicroPython avec LVGL 9 et quatre pilotes Python.
Ils viennent du dépôt de Daniel H. « de-dh » (licence MIT), qui
s'appuie sur lvgl_micropython de Kevin G. Schlosser et sur les pilotes
de straga :

    https://github.com/de-dh/ESP32-JC3248W535-Micropython-LVGL

Les pilotes n'ayant pas tous une licence explicite, ils ne sont PAS
livrés avec Français'Script : ils sont téléchargés une seule fois, à
une version figée, vérifiés par empreinte SHA-256, puis gardés dans
Documents/FrancaisScript/jc3248w535 (ensuite : hors ligne).
"""
from __future__ import annotations

import hashlib
import urllib.request
from pathlib import Path
from typing import Callable

DEPOT = "de-dh/ESP32-JC3248W535-Micropython-LVGL"
VERSION = "0b3e425e229407f0a1b6f7c0b8aa68aa471c6801"   # 30 avril 2026
URL = f"https://raw.githubusercontent.com/{DEPOT}/{VERSION}/"
PAGE_DEPOT = f"https://github.com/{DEPOT}"

# Pilotes à déposer dans /lib sur la carte (portrait 320 x 480)
PILOTES = {
    "lib/_axs15231b_init.py":
        "ca4c2224b0be64e1fd204fed903039853b23ef4a41959c1e87cd4b7d6ad7e0a1",
    "lib/axs15231.py":
        "18209ad7c07d1d6a9fa0ad79a8f2a24d483a1546a8ad08861f70bff7ab20a5da",
    "lib/axs15231b.py":
        "5670ac03314c48de88df9aa4749c7bb1ee1d6b6235f7831c92d6d65c72b06bfc",
    "lib/lv_config.py":
        "dc244d973df287dbfd0938d23853969054702640362bcc382ef1e151f08959e8",
}

FIRMWARE = ("lvgl9_firmware/lvgl_micropy_ESP32_GENERIC_S3-SPIRAM_OCT-16_NEW_SPI.bin",
            "4e93f31f97d05bd38c2885fbdec2dd6b532b232be58c089af9468797f3272c9a")

# Options esptool du firmware (d'après le dépôt d'origine)
OPTIONS_FLASH = ["--flash-mode", "dio", "--flash-size", "16MB",
                 "--flash-freq", "80m"]


class ErreurRessources(Exception):
    pass


def dossier_cache() -> Path:
    from ..chemins import dossier_utilisateur
    d = dossier_utilisateur() / "jc3248w535"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _empreinte(chemin: Path) -> str:
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 16), b""):
            h.update(bloc)
    return h.hexdigest()


def _obtenir(relatif: str, empreinte: str,
             journal: Callable[[str], None]) -> Path:
    """Fichier du cache, téléchargé et vérifié si besoin."""
    local = dossier_cache() / relatif
    if local.exists() and _empreinte(local) == empreinte:
        return local
    local.parent.mkdir(parents=True, exist_ok=True)
    journal(f"→ Téléchargement de {Path(relatif).name}…")
    temporaire = local.with_suffix(local.suffix + ".part")
    try:
        with urllib.request.urlopen(URL + relatif, timeout=60) as r, \
                open(temporaire, "wb") as f:
            while True:
                bloc = r.read(1 << 16)
                if not bloc:
                    break
                f.write(bloc)
    except OSError as e:
        temporaire.unlink(missing_ok=True)
        raise ErreurRessources(
            f"Téléchargement impossible ({e}).\n"
            f"→ Vérifie la connexion Internet, ou copie les fichiers du "
            f"dépôt {PAGE_DEPOT}\n  dans {dossier_cache()}") from e
    if _empreinte(temporaire) != empreinte:
        temporaire.unlink(missing_ok=True)
        raise ErreurRessources(
            f"{Path(relatif).name} : empreinte inattendue, fichier refusé.")
    temporaire.replace(local)
    journal(f"✓ {Path(relatif).name} vérifié (SHA-256)")
    return local


def pilotes(journal: Callable[[str], None] = print) -> dict:
    """{chemin sur la carte : contenu} des pilotes à déposer dans /lib."""
    return {"/" + rel: _obtenir(rel, h, journal).read_text(encoding="utf-8")
            for rel, h in PILOTES.items()}


def firmware(journal: Callable[[str], None] = print) -> Path:
    return _obtenir(*FIRMWARE, journal)


def pilotes_en_cache() -> bool:
    return all((dossier_cache() / rel).exists() for rel in PILOTES)
