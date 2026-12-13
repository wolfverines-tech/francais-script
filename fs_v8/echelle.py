"""
Français'Script — mise à l'échelle pour les écrans haute résolution
====================================================================

Sous Windows avec une mise à l'échelle de 150 % ou 200 %, Tk agrandit les
polices (exprimées en points) mais pas les tailles en pixels : les cadres
de taille fixe coupaient alors les textes (barres, panneaux, dessins).

- ECHELLE : facteur mesuré au démarrage (DPI réel / 96), au moins 1 ;
- px(n)   : n pixels « logiques » → pixels réels ;
- Canevas : tk.Canvas qui agrandit toutes les coordonnées de dessin et
            ramène les clics de souris en coordonnées logiques. Le code
            de dessin reste écrit pour un écran à 100 %.
"""
from __future__ import annotations

import tkinter as tk

ECHELLE = 1.0


def initialiser(racine) -> float:
    """À appeler une fois la fenêtre principale créée."""
    global ECHELLE
    try:
        ECHELLE = max(1.0, round(racine.winfo_fpixels("1i") / 96, 2))
    except tk.TclError:
        ECHELLE = 1.0
    return ECHELLE


def px(n) -> int:
    return int(round(n * ECHELLE))


def police_px(taille: int) -> int:
    """Taille de police en pixels (négative pour Tk), mise à l'échelle."""
    return -max(1, int(round(taille * ECHELLE)))


def _agrandir(valeurs, f):
    if isinstance(valeurs, (int, float)):
        return valeurs * f
    if isinstance(valeurs, (list, tuple)):
        return type(valeurs)(_agrandir(v, f) for v in valeurs)
    return valeurs


class Canevas(tk.Canvas):
    """Canvas dessiné en coordonnées logiques (écran à 100 %)."""

    def __init__(self, master=None, **kw):
        for cle in ("width", "height"):
            if cle in kw:
                kw[cle] = px(kw[cle])
        if "scrollregion" in kw:
            kw["scrollregion"] = _agrandir(tuple(kw["scrollregion"]), ECHELLE)
        super().__init__(master, **kw)

    # ─── dessin ─────────────────────────────────────────────────
    def _create(self, genre, args, kw):
        f = ECHELLE
        if f != 1:
            args = _agrandir(args, f)
            if "width" in kw and genre != "window":
                try:
                    kw["width"] = float(kw["width"]) * f
                except (TypeError, ValueError):
                    pass
            if "arrowshape" in kw:
                kw["arrowshape"] = _agrandir(tuple(kw["arrowshape"]), f)
        return super()._create(genre, args, kw)

    def coords(self, *args):
        if ECHELLE != 1 and len(args) > 1:
            args = (args[0],) + _agrandir(tuple(args[1:]), ECHELLE)
        r = super().coords(*args)
        return [v / ECHELLE for v in r] if isinstance(r, list) else r

    def move(self, tag, dx, dy):
        return super().move(tag, dx * ECHELLE, dy * ECHELLE)

    def bbox(self, *args):
        r = super().bbox(*args)
        return tuple(v / ECHELLE for v in r) if r else r

    def find_overlapping(self, x1, y1, x2, y2):
        f = ECHELLE
        return super().find_overlapping(x1 * f, y1 * f, x2 * f, y2 * f)

    def configure(self, cnf=None, **kw):
        for cle in ("width", "height"):
            if cle in kw:
                kw[cle] = px(kw[cle])
        if "scrollregion" in kw:
            kw["scrollregion"] = _agrandir(tuple(kw["scrollregion"]), ECHELLE)
        return super().configure(cnf, **kw)

    config = configure

    # ─── souris : clics ramenés en coordonnées logiques ─────────
    def bind(self, sequence=None, func=None, add=None):
        if func is not None and ECHELLE != 1:
            orig = func

            def func(ev, orig=orig):
                ev.x = int(ev.x / ECHELLE)
                ev.y = int(ev.y / ECHELLE)
                return orig(ev)
        return super().bind(sequence, func, add)

    def largeur_logique(self):
        return self.winfo_width() / ECHELLE

    def hauteur_logique(self):
        return self.winfo_height() / ECHELLE
