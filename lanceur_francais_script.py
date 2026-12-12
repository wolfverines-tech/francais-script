"""
Français'Script — point d'entrée de FrancaisScript.exe
=======================================================

  FrancaisScript.exe                      → ouvre l'IDE
  FrancaisScript.exe mon_prog.fsp         → ouvre l'IDE sur ce fichier
                                            (double-clic sur un .fsp)
  FrancaisScript.exe --executer prog.py   → exécute un programme compilé
                                            (utilisé par F9 dans l'IDE)
  FrancaisScript.exe --diagnostic         → vérifie l'installation
                                            (écrit diagnostic.txt)

En développement : python lanceur_francais_script.py [...]
"""

import sys

# Modules utilisés par les programmes compilés pour PC : les importer ici
# garantit que PyInstaller les embarque dans le .exe.
import math      # noqa: F401
import random    # noqa: F401
import time      # noqa: F401
import tkinter   # noqa: F401
from tkinter import ttk  # noqa: F401


def executer_programme(chemin: str) -> int:
    """Exécute un programme Python compilé par le backend PC."""
    import runpy
    import traceback
    from fs_v8.chemins import reparer_flux_standard
    reparer_flux_standard()
    # Windows écrit en cp1252 par défaut : l'IDE lit de l'UTF-8.
    for flux in (sys.stdout, sys.stderr, sys.stdin):
        try:
            flux.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    sys.argv = [chemin]
    try:
        runpy.run_path(chemin, run_name="__main__")
        return 0
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 0
    except KeyboardInterrupt:
        return 130
    except BaseException:
        # Dans le .exe sans console, une exception non gérée ouvrirait
        # une boîte PyInstaller : on l'envoie plutôt à la console de l'IDE.
        traceback.print_exc()
        return 1
    finally:
        for flux in (sys.stdout, sys.stderr):
            try:
                flux.flush()
            except Exception:
                pass


def diagnostic() -> int:
    """État de l'installation : modules, données esptool, ports série."""
    import platform
    from pathlib import Path
    from fs_v8 import chemins
    lignes = [f"Français'Script 9.15 — diagnostic",
              f"Python {platform.python_version()} ({platform.system()} "
              f"{platform.release()}) — exe : {chemins.est_exe()}"]

    def verifier(nom, test):
        try:
            lignes.append(f"  ✓ {nom} : {test()}")
        except Exception as e:
            lignes.append(f"  ✗ {nom} : {type(e).__name__} {e}")

    verifier("Tkinter", lambda: tkinter.TkVersion)
    verifier("pyserial", lambda: __import__("serial").__version__)

    def esptool_ok():
        import esptool
        base = Path(esptool.__file__).parent
        stubs = list(base.rglob("*.json"))
        if not stubs:
            raise FileNotFoundError("stub flashers absents")
        return f"{esptool.__version__} ({len(stubs)} stub flashers)"
    verifier("esptool", esptool_ok)

    def uflash_ok():
        import uflash
        # le firmware universel est embarqué dans le fichier
        return f"{uflash._VERSION} (MicroPython v1 {uflash.MICROPYTHON_V1_VERSION}, v2 {uflash.MICROPYTHON_V2_VERSION})"
    verifier("uflash (flash micro:bit)", uflash_ok)
    verifier("compilateur", lambda: __import__(
        "fs_v8.backends.backend_esp32", fromlist=["x"]).BackendESP32.__name__)
    verifier("exemples", lambda: ", ".join(
        f.name for f in chemins.dossier_exemples().glob("*.fsp")))
    verifier("mode d'emploi", lambda: str(
        (chemins.dossier_ressources() / "ressources" /
         "Francais_Script_mode_emploi.pdf").stat().st_size // 1024) + " Ko")
    def assistant_ia_ok():
        from fs_v8 import assistant_ia, preferences
        prefs = preferences.charger_preferences()
        f = prefs.get("ia", {}).get("fournisseur", "gemini")
        libelle = assistant_ia.CATALOGUE.get(f)
        n = len(assistant_ia.CATALOGUE)
        return f"{n} fournisseurs, actuel : {libelle.nom_affichage}"
    verifier("assistant IA", assistant_ia_ok)
    try:
        from fs_v8.backends import flasheur_pickit3 as fp
        inst, info = fp.choisir_mplab()
        lignes.append(f"  {'✓' if inst else '✗'} PICkit 3 : "
                      + info.splitlines()[0])
    except Exception as e:
        lignes.append(f"  ✗ PICkit 3 : {e}")
    try:
        from fs_v8.backends.flasheur_esp32 import lister_ports
        ports = lister_ports()
        lignes.append(f"  Ports série : {len(ports)}")
        lignes += [f"    {'★' if p.probable_esp32 else ' '} {p.libelle()}"
                   for p in ports]
    except Exception as e:
        lignes.append(f"  ✗ ports : {e}")
    texte = "\n".join(lignes)
    rapport = chemins.dossier_utilisateur() / "diagnostic.txt"
    rapport.write_text(texte + "\n", encoding="utf-8")
    from fs_v8.chemins import reparer_flux_standard
    reparer_flux_standard()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    print(texte)
    print(f"(copie dans {rapport})")
    essentiels = [l for l in lignes if "✗" in l and "PICkit" not in l]
    return 1 if essentiels else 0


def main() -> int:
    args = sys.argv[1:]
    if len(args) >= 2 and args[0] == "--executer":
        return executer_programme(args[1])
    if args[:1] == ["--diagnostic"]:
        return diagnostic()

    from fs_v8.chemins import activer_dpi_windows
    activer_dpi_windows()
    from fs_v8.ide_simple import main as lancer_ide
    lancer_ide(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
