# -*- mode: python ; coding: utf-8 -*-
# ════════════════════════════════════════════════════════════════
#  Construction de FrancaisScript.exe (PyInstaller)
#  Utilisation :  pyinstaller --noconfirm FrancaisScript.spec
#  Résultat    :  dist/FrancaisScript/  (FrancaisScript.exe + _internal)
#
#  Variante « un seul fichier » (portable, à poser n'importe où) :
#     set FS_UN_FICHIER=1  puis la même commande
#  Résultat    :  dist/FrancaisScript_portable.exe
#
#  Format « dossier » et non « un seul fichier » : un exe à fichier unique
#  s'extrait dans un dossier temporaire à chaque lancement, comportement
#  que les antivirus jugent suspect (faux positifs « virus détecté »).
#  En dossier : pas d'extraction, démarrage plus rapide.
# ════════════════════════════════════════════════════════════════
import os
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

UN_FICHIER = os.environ.get("FS_UN_FICHIER") == "1"

bloc = Analysis(
    ["lanceur_francais_script.py"],
    pathex=["."],
    datas=[
        ("fs_v8/exemples", "fs_v8/exemples"),
        ("fs_v8/ressources", "fs_v8/ressources"),
        ("fs_v8/README.md", "fs_v8"),
        # stub flashers d'esptool (fichiers JSON chargés dans l'ESP32)
        *collect_data_files("esptool"),
    ],
    # Tous les modules du compilateur (backends chargés dynamiquement)
    hiddenimports=[m for m in collect_submodules("fs_v8")
                   if not m.startswith("fs_v8.tests")]
                  + collect_submodules("esptool")
                  # pyserial charge ses URL (loop://, socket://…) à la volée
                  + collect_submodules("serial")
                  + ["serial", "serial.tools.list_ports", "uflash"]
                  + collect_submodules("uflash"),
    excludes=[
        # Inutile dans l'IDE : allège le .exe
        "fs_v8.tests", "unittest", "pydoc", "numpy", "PIL",
        "matplotlib", "pandas", "scipy", "IPython", "pytest",
    ],
    noarchive=False,
)
pyz = PYZ(bloc.pure)

if UN_FICHIER:
    exe = EXE(
        pyz,
        bloc.scripts,
        bloc.binaries,
        bloc.datas,
        [],
        name="FrancaisScript_portable",
        icon="fs_v8/ressources/francais_script.ico",
        version="version_windows.txt",
        console=False,
        upx=False,
        strip=False,
    )
else:
    exe = EXE(
        pyz,
        bloc.scripts,
        [],
        exclude_binaries=True,  # format dossier : bibliothèques à côté
        name="FrancaisScript",
        icon="fs_v8/ressources/francais_script.ico",
        version="version_windows.txt",
        console=False,          # appli fenêtrée : pas de console noire
        upx=False,              # UPX augmente les faux positifs antivirus
        strip=False,
    )
    dossier = COLLECT(
        exe,
        bloc.binaries,
        bloc.datas,
        upx=False,
        strip=False,
        name="FrancaisScript",
    )
