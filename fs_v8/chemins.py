"""
Français'Script — chemins et environnement d'exécution
=======================================================

Tout ce qui diffère entre « lancé avec Python » et « lancé depuis
FrancaisScript.exe » (PyInstaller) est centralisé ici.

- est_exe()               : vrai dans le .exe
- dossier_ressources()    : fichiers livrés en lecture seule
- dossier_utilisateur()   : Documents/FrancaisScript (projets, exemples)
- dossier_exemples()      : copie modifiable des exemples
- commande_executer(py)   : commande pour lancer un programme compilé
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def est_exe() -> bool:
    """Vrai quand on tourne dans un exécutable PyInstaller."""
    return getattr(sys, "frozen", False)


def dossier_ressources() -> Path:
    """Dossier du paquet fs_v8 (dans le .exe : extraction temporaire)."""
    if est_exe():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) \
            / "fs_v8"
    return Path(__file__).parent


def _dossier_documents() -> Path:
    """Dossier « Documents » de l'utilisateur (Windows : même redirigé)."""
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes
            tampon = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
            # CSIDL_PERSONAL = 5 → « Mes documents », suit OneDrive
            ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, tampon)
            if tampon.value:
                return Path(tampon.value)
        except Exception:
            pass
    docs = Path.home() / "Documents"
    return docs if docs.exists() else Path.home()


def dossier_utilisateur() -> Path:
    """Documents/FrancaisScript, créé au besoin."""
    d = _dossier_documents() / "FrancaisScript"
    d.mkdir(parents=True, exist_ok=True)
    return d


def dossier_exemples() -> Path:
    """Exemples modifiables.

    En mode développement : le dossier exemples/ du paquet.
    Dans le .exe : copiés une fois dans Documents/FrancaisScript/exemples,
    car le dossier d'extraction du .exe est effacé à la fermeture.
    Les exemples déjà présents ne sont jamais écrasés (modifs gardées).
    """
    source = dossier_ressources() / "exemples"
    if not est_exe():
        return source
    cible = dossier_utilisateur() / "exemples"
    cible.mkdir(parents=True, exist_ok=True)
    if source.exists():
        for f in source.glob("*.fsp"):
            if not (cible / f.name).exists():
                # copie directe (pas de dépendance à CopyFile2 de Windows)
                (cible / f.name).write_bytes(f.read_bytes())
    return cible


def fichier_icone() -> Path:
    return dossier_ressources() / "ressources" / "francais_script.ico"


def commande_executer(chemin_py: Path) -> list:
    """Commande qui exécute un programme Python compilé.

    Dans le .exe il n'y a pas de python.exe : le .exe se relance
    lui-même avec « --executer » (voir lanceur.py). Tkinter, math,
    time et random sont embarqués, donc les programmes à fenêtre
    fonctionnent aussi.
    """
    if est_exe():
        return [sys.executable, "--executer", str(chemin_py)]
    return [sys.executable, str(chemin_py)]


def options_processus() -> dict:
    """Options Popen : pas de fenêtre console qui clignote sous Windows."""
    if sys.platform == "win32":
        return {"creationflags": 0x08000000}  # CREATE_NO_WINDOW
    return {}


def reparer_flux_standard():
    """Exe sans console : sys.stdout vaut None.

    Si le processus parent (l'IDE) a fourni un tube, on s'y rebranche ;
    sinon on écrit dans le vide plutôt que de planter.
    """
    for nom, poignee, mode in (("stdout", -11, "w"), ("stderr", -12, "w"),
                               ("stdin", -10, "r")):
        if getattr(sys, nom) is not None:
            continue
        flux = None
        if sys.platform == "win32":
            try:
                import ctypes
                import msvcrt
                h = ctypes.windll.kernel32.GetStdHandle(poignee)
                if h not in (0, -1, None):
                    fd = msvcrt.open_osfhandle(h, 0)
                    flux = (open(fd, "w", encoding="utf-8", buffering=1)
                            if mode == "w" else
                            open(fd, "r", encoding="utf-8"))
            except Exception:
                flux = None
        setattr(sys, nom, flux or open(os.devnull, mode, encoding="utf-8"))


def activer_dpi_windows():
    """Évite l'IDE floue sur les écrans haute résolution (Windows 8.1+)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def associer_extension_fsp() -> str:
    """Associe les fichiers .fsp à Français'Script (Windows, sans admin).

    Écrit dans HKEY_CURRENT_USER\\Software\\Classes : ne concerne que
    l'utilisateur courant. Retourne un message à afficher.
    """
    if sys.platform != "win32":
        return "L'association de fichiers ne concerne que Windows."
    import winreg
    if est_exe():
        commande = f'"{sys.executable}" "%1"'
        icone = f'"{sys.executable}",0'
    else:
        lanceur = Path(__file__).parent.parent / "lanceur_francais_script.py"
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        commande = f'"{pythonw}" "{lanceur}" "%1"'
        icone = str(fichier_icone())
    classes = r"Software\Classes"
    progid = "FrancaisScript.Programme"
    entrees = [
        (rf"{classes}\.fsp", progid),
        (rf"{classes}\{progid}", "Programme Français'Script"),
        (rf"{classes}\{progid}\DefaultIcon", icone),
        (rf"{classes}\{progid}\shell\open\command", commande),
    ]
    for cle, valeur in entrees:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, cle) as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, valeur)
    try:  # rafraîchir les icônes de l'Explorateur
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
    except Exception:
        pass
    return ("Les fichiers .fsp s'ouvrent maintenant avec Français'Script "
            "(double-clic dans l'Explorateur).")


def console_utf8():
    """Sortie console en UTF-8 (Windows : cp1252 si redirigée).

    Sans ça, « print('✓') » plante dès que la sortie est redirigée
    vers un fichier ou un autre programme.
    """
    for flux in (sys.stdout, sys.stderr):
        try:
            flux.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
