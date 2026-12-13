"""
Français'Script 11 — exécution pas à pas et relevé des variables
=================================================================

Le programme compilé pour le PC (Python) reçoit une « sonde » :

- chaque instruction porte sa ligne Français'Script (« # @L12 ») ;
- en pas à pas, sys.settrace arrête le programme avant chaque ligne,
  envoie à l'atelier la ligne et les variables, puis attend un ordre ;
- dans tous les cas, à la fin du programme, la sonde envoie les
  variables pour le panneau « Variables ».

Messages envoyés à l'atelier (une ligne sur la sortie standard) :
    \\x1ePAS {"ligne": 12, "fonction": "...", "globales": {...}, "locales": {...}}
    \\x1eFIN {"globales": {...}}
Ordres reçus sur l'entrée standard, un par ligne :
    pas        → s'arrêter à la ligne suivante, même dans une fonction appelée
    suivant    → s'arrêter à la ligne suivante de la même fonction (ou après)
    sortir     → finir la fonction en cours et s'arrêter dans l'appelante
    continuer  → courir jusqu'au prochain point d'arrêt
    points 3 8 → remplacer la liste des points d'arrêt
    stop       → arrêter le programme
"""
from __future__ import annotations

import json

MARQUE = "\x1e"

SONDE = r'''
# ═════════════════════════════════════════════════════════
#   SONDE FRANÇAIS'SCRIPT (variables et pas à pas)
# ═════════════════════════════════════════════════════════
import sys as _fs_sys, json as _fs_json, atexit as _fs_atexit, types as _fs_types

for _fs_flux in (_fs_sys.stdout, _fs_sys.stdin):
    try:
        _fs_flux.reconfigure(encoding="utf-8")
    except Exception:
        pass

_FS_PAS_A_PAS = __PAS_A_PAS__
_FS_POINTS = set(__POINTS__)
_FS_LIGNES = {}
_FS_FICHIER = __file__
_FS_MODE = ["pas" if _FS_PAS_A_PAS else "continuer", 0]
_FS_CACHES = set(__CACHES__)


def _fs_lire_lignes():
    try:
        with open(_FS_FICHIER, encoding="utf-8") as f:
            for i, l in enumerate(f, 1):
                k = l.rfind("# @L")
                if k > 0 and l[k + 4:].strip().isdigit():
                    _FS_LIGNES[i] = int(l[k + 4:])
    except Exception:
        pass


def _fs_valeur(v):
    if isinstance(v, bool):
        return "vrai" if v else "faux"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return '"' + (v if len(v) <= 60 else v[:57] + "…") + '"'
    if hasattr(v, "winfo_exists"):
        return "‹" + type(v).__name__ + "›"
    if isinstance(v, (list, tuple)):
        t = "[" + ", ".join(_fs_valeur(x) for x in list(v)[:12]) + \
            (", …" if len(v) > 12 else "") + "]"
        return t
    if isinstance(v, dict):
        return "{" + ", ".join(str(k) + ": " + _fs_valeur(x)
                               for k, x in list(v.items())[:8]) + "}"
    t = repr(v)
    return t if len(t) <= 60 else t[:57] + "…"


def _fs_variables(espace, globales):
    r = {}
    for k, v in espace.items():
        if k.startswith("_") or (globales and k in _FS_CACHES):
            continue
        if isinstance(v, (_fs_types.ModuleType, _fs_types.FunctionType,
                          type, _fs_types.BuiltinFunctionType)):
            continue
        try:
            r[k] = _fs_valeur(v)
        except Exception:
            r[k] = "?"
    return r


def _fs_profondeur(frame):
    n = 0
    while frame is not None:
        if frame.f_code.co_filename == _FS_FICHIER:
            n += 1
        frame = frame.f_back
    return n


def _fs_envoyer(genre, donnees):
    try:
        _fs_sys.stdout.write("\x1e" + genre + " " + _fs_json.dumps(donnees, ensure_ascii=False) + "\n")
        _fs_sys.stdout.flush()
    except Exception:
        pass


def _fs_attendre_ordre(frame, ligne):
    loc = {} if frame.f_globals is frame.f_locals else _fs_variables(frame.f_locals, False)
    _fs_envoyer("PAS", {"ligne": ligne, "fonction": frame.f_code.co_name,
                        "globales": _fs_variables(frame.f_globals, True),
                        "locales": loc})
    while True:
        ordre = _fs_sys.stdin.readline()
        if not ordre:                  # l'atelier est parti
            _fs_sys.settrace(None)
            raise SystemExit(0)
        ordre = ordre.strip().split()
        if not ordre:
            continue
        if ordre[0] == "points":
            _FS_POINTS.clear()
            _FS_POINTS.update(int(x) for x in ordre[1:] if x.isdigit())
            continue
        if ordre[0] == "stop":
            _fs_sys.settrace(None)
            raise SystemExit(0)
        _FS_MODE[0] = ordre[0]
        _FS_MODE[1] = _fs_profondeur(frame)
        return


def _fs_trace(frame, evenement, arg):
    if frame.f_code.co_filename != _FS_FICHIER:
        return None
    if evenement == "line":
        ligne = _FS_LIGNES.get(frame.f_lineno)
        if ligne:
            mode, prof = _FS_MODE
            arret = ligne in _FS_POINTS
            if mode == "pas":
                arret = True
            elif mode == "suivant":
                arret = arret or _fs_profondeur(frame) <= prof
            elif mode == "sortir":
                arret = arret or _fs_profondeur(frame) < prof
            if arret:
                _fs_attendre_ordre(frame, ligne)
    return _fs_trace


def _fs_fin():
    _fs_sys.settrace(None)
    _fs_envoyer("FIN", {"globales": _fs_variables(globals(), True)})


def _fs_demander(question=""):
    _fs_sys.stdout.write(str(question) + "\n")
    _fs_envoyer("SAISIE", {"question": str(question)})
    ligne = _fs_sys.stdin.readline()
    return ligne.rstrip("\r\n")


import builtins as _fs_builtins
_fs_builtins.input = _fs_demander
_fs_lire_lignes()
_fs_atexit.register(_fs_fin)
if _FS_PAS_A_PAS:
    _fs_sys.settrace(_fs_trace)

'''


def instrumenter(code_python: str, pas_a_pas: bool = False,
                 points=()) -> str:
    """Ajoute la sonde au programme compilé (juste avant le lancement)."""
    import re
    debut = code_python.find("PROGRAMME COMPILÉ")
    runtime = code_python[:debut] if debut > 0 else ""
    caches = sorted(set(re.findall(r"^([A-Za-z]\w*)\s*=", runtime, re.M)))
    sonde = (SONDE.replace("__PAS_A_PAS__", "True" if pas_a_pas else "False")
             .replace("__POINTS__", repr(sorted(int(p) for p in points)))
             .replace("__CACHES__", repr(caches)))
    cle = "\nif __name__ == '__main__':"
    k = code_python.find(cle)
    if k < 0:
        return code_python + "\n" + sonde
    return code_python[:k] + "\n" + sonde + code_python[k:]


def lire_message(ligne: str):
    """« \\x1ePAS {...} » → ("PAS", {...}) ; None pour une ligne ordinaire."""
    if not ligne.startswith(MARQUE):
        return None
    genre, _, reste = ligne[1:].partition(" ")
    try:
        return genre, json.loads(reste)
    except ValueError:
        return None
