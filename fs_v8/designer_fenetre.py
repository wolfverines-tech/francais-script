"""
Français'Script — Designer de fenêtres façon Visual Basic
==========================================================

Boîte à outils, fenêtre en cours de conception, propriétés et événements.
La fenêtre est construite avec les VRAIES fonctions du runtime (celles qui
s'exécutent au lancement du programme) : ce que l'on voit est ce que l'on
obtient.

Souris : outil puis clic dans la fenêtre = poser ; glisser = déplacer ;
poignée = redimensionner ; double-clic = écrire le code de l'événement.
Clavier : flèches (Maj = 8 px) = déplacer ; Suppr = effacer.

Synchronisé avec l'éditeur : chaque modification réécrit le bloc
« Interface » du programme, et rien d'autre (voir designer_modele.py).
"""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox
from typing import Callable, Optional

from .designer_modele import (CATALOGUE, Interface, Element, lire_interface,
                              integrer, ligne_de_fonction, fonctions_du_code)
from .echelle import px
from . import echelle

FOND = "#1a1830"
PANNEAU = "#232041"
PANNEAU_2 = "#2a2649"
EDITEUR = "#1e1b35"
TEXTE = "#e8e5f5"
PALE = "#a8a3c8"
DISCRET = "#6d6890"
VIOLET = "#a78bfa"
ROSE = "#f472b6"
GRILLE = 4                 # pas du magnétisme (unités logiques)


class DesignerFenetre:
    def __init__(self, parent=None,
                 on_code_change: Optional[Callable[[str], None]] = None,
                 on_aller_au_code: Optional[Callable[[str, str], None]] = None):
        if parent is None:
            self.racine = tk.Tk()
            self.racine.title("Français'Script — Designer de fenêtres")
            self.racine.configure(bg=FOND)
            echelle.initialiser(self.racine)
            self.racine.geometry(f"{px(1200)}x{px(760)}")
            self.autonome = True
        else:
            self.racine = parent
            self.autonome = False
        self.on_code_change = on_code_change
        self.on_aller_au_code = on_aller_au_code
        self.code = "#cible PC\n"
        self.lecture = lire_interface(self.code)
        self.ui: Interface = self.lecture.ui
        self.selection: Optional[Element] = None
        self.outil: Optional[str] = None
        self.widgets = {}              # nom → widget Tk de la vue
        self.glisse = None
        self._runtime()
        self._construire()
        self.reconstruire()

    # ═════════════════════════════════════════════════════════════
    # RUNTIME : les vraies fonctions de fenêtre
    # ═════════════════════════════════════════════════════════════

    def _runtime(self):
        from .backends.backend_pc import RUNTIME_GUI
        self.rt = {"__name__": "fs_designer"}
        exec(RUNTIME_GUI, self.rt)

    # ═════════════════════════════════════════════════════════════
    # INTERFACE DU DESIGNER
    # ═════════════════════════════════════════════════════════════

    def _construire(self):
        tout = tk.Frame(self.racine, bg=FOND)
        tout.pack(fill="both", expand=True)
        self.tout = tout

        # ─── boîte à outils
        outils = tk.Frame(tout, bg=PANNEAU, width=px(190))
        outils.pack(side="left", fill="y")
        outils.pack_propagate(False)
        tk.Label(outils, text="BOÎTE À OUTILS", bg=PANNEAU, fg=ROSE,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=10,
                                                    pady=(10, 0))
        tk.Label(outils, text="Clique un outil, puis dans la fenêtre.",
                 bg=PANNEAU, fg=DISCRET, font=("Segoe UI", 7)
                 ).pack(anchor="w", padx=10, pady=(0, 4))
        self.boutons_outils = {}
        section = None
        for t in CATALOGUE.values():
            if t.section != section:
                section = t.section
                tk.Label(outils, text=section, bg=PANNEAU, fg=VIOLET,
                         font=("Segoe UI", 8, "bold")
                         ).pack(anchor="w", padx=10, pady=(6, 0))
            b = tk.Label(outils, text=f" {t.icone}  {t.libelle}", bg=PANNEAU,
                         fg=TEXTE, anchor="w", font=("Segoe UI", 9),
                         cursor="hand2")
            b.pack(fill="x", padx=6)
            b.bind("<Button-1>", lambda e, g=t.genre: self.choisir_outil(g))
            b.bind("<Double-Button-1>",
                   lambda e, g=t.genre: self.ajouter(g))
            self.boutons_outils[t.genre] = b

        # ─── zone de conception
        centre = tk.Frame(tout, bg=EDITEUR)
        centre.pack(side="left", fill="both", expand=True)
        self.lbl_etat = tk.Label(centre, text="", bg=EDITEUR, fg=PALE,
                                 font=("Consolas", 8), anchor="w")
        self.lbl_etat.pack(fill="x", padx=12, pady=(8, 0))
        self.zone = tk.Frame(centre, bg=EDITEUR)
        self.zone.pack(fill="both", expand=True, padx=16, pady=10)
        # fenêtre en conception : bordure + barre de titre + menus + client
        self.bord = tk.Frame(self.zone, bg="#4b5563", padx=1, pady=1)
        self.bord.place(x=0, y=0)
        self.titre = tk.Frame(self.bord, bg="#1f6feb", height=px(26))
        self.titre.pack(fill="x")
        self.titre.pack_propagate(False)
        self.lbl_titre = tk.Label(self.titre, bg="#1f6feb", fg="white",
                                  font=("Segoe UI", 9), anchor="w")
        self.lbl_titre.pack(side="left", padx=8)
        for s in ("✕", "□", "–"):
            tk.Label(self.titre, text=s, bg="#1f6feb", fg="white",
                     font=("Segoe UI", 9)).pack(side="right", padx=6)
        self.barre_menus = tk.Frame(self.bord, bg="#f3f4f6")
        self.client = tk.Frame(self.bord, bg="#f0f0f0", cursor="arrow")
        self.client.pack()
        self.client.pack_propagate(False)
        self.client.bind("<Button-1>", self._clic_fond)
        self.titre.bind("<Button-1>", self._clic_fond)
        self.lbl_titre.bind("<Button-1>", self._clic_fond)
        # composants invisibles (menus, minuteries)
        tk.Label(centre, text="Composants invisibles", bg=EDITEUR, fg=DISCRET,
                 font=("Segoe UI", 8)).pack(anchor="w", padx=16)
        self.plateau = tk.Frame(centre, bg=PANNEAU_2, height=px(40))
        self.plateau.pack(fill="x", padx=16, pady=(0, 10))
        self.plateau.pack_propagate(False)

        # ─── propriétés
        droite = tk.Frame(tout, bg=PANNEAU, width=px(300))
        droite.pack(side="left", fill="y")
        droite.pack_propagate(False)
        self.lbl_objet = tk.Label(droite, text="", bg=PANNEAU, fg=VIOLET,
                                  font=("Segoe UI", 10, "bold"), anchor="w")
        self.lbl_objet.pack(fill="x", padx=12, pady=(10, 4))
        self.props = tk.Frame(droite, bg=PANNEAU)
        self.props.pack(fill="both", expand=True, padx=12)
        barre = tk.Frame(droite, bg=PANNEAU)
        barre.pack(fill="x", padx=12, pady=10)
        style = dict(relief="flat", bd=0, pady=4, font=("Segoe UI", 9))
        tk.Button(barre, text="✖ Supprimer", bg="#ef4444", fg="white",
                  command=self.supprimer, **style
                  ).pack(side="left", expand=True, fill="x", padx=(0, 3))
        tk.Button(barre, text="⇧ Devant", bg=PANNEAU_2, fg=TEXTE,
                  command=lambda: self.ordre(+1), **style
                  ).pack(side="left", expand=True, fill="x", padx=3)
        tk.Button(barre, text="⇩ Derrière", bg=PANNEAU_2, fg=TEXTE,
                  command=lambda: self.ordre(-1), **style
                  ).pack(side="left", expand=True, fill="x", padx=(3, 0))

        # clavier (quand la souris survole le Designer)
        for seq, d in (("<Left>", (-1, 0)), ("<Right>", (1, 0)),
                       ("<Up>", (0, -1)), ("<Down>", (0, 1))):
            self.racine.bind_all(seq, lambda e, d=d: self._fleche(e, d),
                                 add="+")
        self.racine.bind_all("<Delete>", self._touche_suppr, add="+")
        self.racine.bind_all("<Escape>", lambda e: self.choisir_outil(None),
                             add="+")

    def _actif(self):
        """Le Designer est-il visible (et le focus hors d'un champ) ?"""
        try:
            if not self.tout.winfo_ismapped():
                return False
            f = self.racine.focus_get()
            return not isinstance(f, (tk.Entry, tk.Text, tk.Spinbox))
        except (KeyError, tk.TclError):
            return False

    # ═════════════════════════════════════════════════════════════
    # CHARGEMENT / SYNCHRONISATION AVEC LE CODE
    # ═════════════════════════════════════════════════════════════

    def charger_code(self, code: str) -> Optional[str]:
        """Lit l'interface d'un programme ; renvoie une erreur ou None."""
        try:
            lecture = lire_interface(code)
        except ValueError as e:
            # programme illisible : on n'y touche pas
            self.erreur = str(e)
            self.lbl_etat.configure(
                text=f"✗ {e} — corrige-la dans l'éditeur ; le Designer ne "
                     "modifiera pas ce programme.", fg="#ef4444")
            return str(e)
        self.erreur = None
        self.code, self.lecture, self.ui = code, lecture, lecture.ui
        self.selection = None
        self.reconstruire()
        n = len(lecture.ui.conservees)
        self.lbl_etat.configure(
            text=f"{len(self.ui.elements)} élément(s) lu(s) dans le programme"
                 + (f" · {n} ligne(s) conservée(s) telle(s) quelle(s)"
                    if n else ""), fg="#10b981")
        return None

    def _code_modifie(self):
        """Réécrit le bloc Interface et prévient l'éditeur."""
        if getattr(self, "erreur", None):
            return
        self.code = integrer(self.code, self.ui, self.lecture)
        self.lecture = lire_interface(self.code)
        # les objets du modèle restent ceux que l'on manipule
        self.lecture.ui = self.ui
        if self.on_code_change:
            self.on_code_change(self.code)

    # ═════════════════════════════════════════════════════════════
    # RENDU : les vrais widgets du runtime
    # ═════════════════════════════════════════════════════════════

    def reconstruire(self):
        f = self.ui.fenetre
        self.lbl_titre.configure(text=f.titre)
        self.client.configure(width=px(f.largeur), height=px(f.hauteur),
                              bg=f.couleur or "#f0f0f0")
        for w in self.client.winfo_children():
            w.destroy()
        self.widgets.clear()
        rt = self.rt
        rt["_fs_fenetre"] = self.client
        rt["_fs_echelle"] = echelle.ECHELLE
        rt["_fs_radios"] = {}
        rt["_fs_reglages"] = []        # la vue se refait : on repart à vide
        for e in self.ui.elements:
            if not e.type.visuel:
                continue
            args = self._args_runtime(e)
            try:
                w = rt[e.type.fonction](*args)
            except Exception as ex:                    # valeur invalide…
                w = tk.Label(self.client, text=f"⚠ {e.nom} : {ex}",
                             fg="red", bg="#fff0f0")
                rt["_fs_placer"](w, *e.geo()[:2])
            try:
                if e.police:
                    rt["changer_police"](w, *e.police)
                if e.fond or e.couleur_texte:
                    rt["changer_couleurs"](w, e.fond, e.couleur_texte)
                if not e.actif:
                    rt["activer"](w, False)
            except Exception:
                pass
            self._rendre_editable(w, e)
            self.widgets[e.nom] = w
        self._dessiner_menus()
        self._dessiner_plateau()
        self._dessiner_poignees()
        self._afficher_props()

    def _args_runtime(self, e: Element):
        vals = []
        for cle, sorte, defaut in e.type.args:
            v = e.props.get(cle, defaut)
            vals.append(None if sorte == "action" else v)
        return vals

    def _rendre_editable(self, w, e: Element):
        """Les clics sur un widget servent à le sélectionner / déplacer."""
        cibles = [w] + list(w.winfo_children())
        for c in cibles:
            try:
                c.configure(takefocus=0)
            except tk.TclError:
                pass
            c.bind("<ButtonPress-1>", lambda ev, e=e: self._appui(ev, e))
            c.bind("<B1-Motion>", lambda ev, e=e: self._glisser(ev, e))
            c.bind("<ButtonRelease-1>", lambda ev, e=e: self._relacher(ev, e))
            c.bind("<Double-Button-1>", lambda ev, e=e: self._double(e))
            for seq in ("<Button-3>", "<MouseWheel>", "<Key>"):
                c.bind(seq, lambda ev: "break")

    def _dessiner_menus(self):
        for w in self.barre_menus.winfo_children():
            w.destroy()
        menus = [e for e in self.ui.elements if e.genre == "menu"]
        if menus:
            self.barre_menus.pack(fill="x", before=self.client)
            for e in menus:
                l = tk.Label(self.barre_menus, text=e.props.get("titre", ""),
                             bg="#e5e7eb" if e is self.selection
                             else "#f3f4f6", fg="#111827",
                             font=("Segoe UI", 9), padx=8)
                l.pack(side="left")
                l.bind("<Button-1>", lambda ev, e=e: self.selectionner(e))
                l.bind("<Double-Button-1>", lambda ev, e=e: self._double(e))
        else:
            self.barre_menus.pack_forget()

    def _dessiner_plateau(self):
        for w in self.plateau.winfo_children():
            w.destroy()
        for e in self.ui.elements:
            if e.type.visuel:
                continue
            txt = f"{e.type.icone} {e.nom}"
            if e.genre == "minuterie":
                txt += f"  ({e.props.get('periode', 1000)} ms)"
            l = tk.Label(self.plateau, text=txt, padx=8, pady=3,
                         bg=VIOLET if e is self.selection else PANNEAU,
                         fg="white" if e is self.selection else TEXTE,
                         font=("Segoe UI", 8), cursor="hand2")
            l.pack(side="left", padx=4, pady=6)
            l.bind("<Button-1>", lambda ev, e=e: self.selectionner(e))
            l.bind("<Double-Button-1>", lambda ev, e=e: self._double(e))

    # ─── sélection et poignées ───────────────────────────────────

    def _dessiner_poignees(self):
        for p in getattr(self, "poignees", []):
            p.destroy()
        self.poignees = []
        e = self.selection
        w = self.widgets.get(e.nom) if e else None
        if w is None:
            return
        self.client.update_idletasks()
        x, y = w.winfo_x(), w.winfo_y()
        l, h = w.winfo_width(), w.winfo_height()
        t = px(6)
        positions = {"no": (x - t, y - t), "ne": (x + l, y - t),
                     "so": (x - t, y + h), "se": (x + l, y + h),
                     "e": (x + l, y + h // 2 - t // 2),
                     "s": (x + l // 2 - t // 2, y + h)}
        for cote, (px_, py_) in positions.items():
            redim = (("e" in cote and "l" in e.type.redim) or
                     ("s" in cote and "h" in e.type.redim)) and \
                cote in ("se", "e", "s")
            p = tk.Frame(self.client, width=t, height=t,
                         bg=VIOLET if redim else "#c4b5fd",
                         cursor="sizing" if redim else "arrow")
            p.place(x=px_, y=py_)
            if redim:
                p.bind("<ButtonPress-1>",
                       lambda ev, c=cote: self._debut_redim(ev, c))
                p.bind("<B1-Motion>", self._redim)
                p.bind("<ButtonRelease-1>", self._fin_redim)
            self.poignees.append(p)

    def selectionner(self, e: Optional[Element]):
        self.selection = e
        self._dessiner_menus()
        self._dessiner_plateau()
        self._dessiner_poignees()
        self._afficher_props()

    # ═════════════════════════════════════════════════════════════
    # SOURIS ET CLAVIER
    # ═════════════════════════════════════════════════════════════

    def choisir_outil(self, genre):
        self.outil = genre
        for g, b in self.boutons_outils.items():
            b.configure(bg=VIOLET if g == genre else PANNEAU,
                        fg="white" if g == genre else TEXTE)
        self.client.configure(cursor="crosshair" if genre else "arrow")
        if genre and not CATALOGUE[genre].visuel:
            self.ajouter(genre)           # menus, minuteries : directement

    def ajouter(self, genre, x=None, y=None) -> Element:
        if x is None:
            bas = 10
            for e in self.ui.elements:
                w = self.widgets.get(e.nom)
                if w is not None:
                    bas = max(bas, int((w.winfo_y() + w.winfo_height())
                                       / echelle.ECHELLE) + 8)
            x, y = 12, min(bas, max(10, self.ui.fenetre.hauteur - 40))
        e = self.ui.nouvel_element(genre, x, y)
        if self.outil:
            self.choisir_outil(None)
        self.selection = e
        self.reconstruire()
        self._code_modifie()
        return e

    def _logique(self, ev, widget=None):
        """Coordonnées logiques d'un événement dans la fenêtre cliente."""
        x = ev.x_root - self.client.winfo_rootx()
        y = ev.y_root - self.client.winfo_rooty()
        return x / echelle.ECHELLE, y / echelle.ECHELLE

    def _clic_fond(self, ev):
        if self.outil and CATALOGUE[self.outil].visuel:
            x, y = self._logique(ev)
            self.ajouter(self.outil, int(x) // GRILLE * GRILLE,
                         int(y) // GRILLE * GRILLE)
            return
        self.selectionner(None)

    def _appui(self, ev, e: Element):
        if self.outil and CATALOGUE[self.outil].visuel:
            self._clic_fond(ev)          # poser sur un widget (ex. un cadre)
            return "break"
        self.selectionner(e)
        x, y = self._logique(ev)
        ex, ey = e.geo()[:2]
        self.glisse = (x - ex, y - ey, False)
        return "break"

    def _glisser(self, ev, e: Element):
        if not self.glisse:
            return "break"
        dx, dy, _ = self.glisse
        x, y = self._logique(ev)
        nx = max(0, round((x - dx) / GRILLE) * GRILLE)
        ny = max(0, round((y - dy) / GRILLE) * GRILLE)
        if (nx, ny) != tuple(e.geo()[:2]):
            e.props["x"], e.props["y"] = nx, ny
            w = self.widgets[e.nom]
            self.rt["_fs_placer"](w, nx, ny, *e.geo()[2:])
            self._dessiner_poignees()
            self.glisse = (dx, dy, True)
        return "break"

    def _relacher(self, ev, e: Element):
        if self.glisse and self.glisse[2]:
            self._code_modifie()
            self._afficher_props()
        self.glisse = None
        return "break"

    def _debut_redim(self, ev, cote):
        e = self.selection
        w = self.widgets[e.nom]
        self.redim = (cote, ev.x_root, ev.y_root,
                      w.winfo_width() / echelle.ECHELLE,
                      w.winfo_height() / echelle.ECHELLE)
        return "break"

    def _redim(self, ev):
        e = self.selection
        if not getattr(self, "redim", None) or e is None:
            return "break"
        cote, x0, y0, l0, h0 = self.redim
        f = echelle.ECHELLE
        if "e" in cote and "l" in e.type.redim:
            e.props["largeur"] = max(8, round((l0 + (ev.x_root - x0) / f)
                                              / GRILLE) * GRILLE)
        if "s" in cote and "h" in e.type.redim:
            e.props["hauteur"] = max(8, round((h0 + (ev.y_root - y0) / f)
                                              / GRILLE) * GRILLE)
        self.rt["_fs_placer"](self.widgets[e.nom], *e.geo())
        self._dessiner_poignees()
        return "break"

    def _fin_redim(self, ev):
        if getattr(self, "redim", None):
            self.redim = None
            self._code_modifie()
            self._afficher_props()
        return "break"

    def _double(self, e: Element):
        """Double-clic : écrire le code de l'événement (comme en VB)."""
        t = e.type
        if not t.evenement:
            return "break"
        nom = e.props.get("action")
        if not nom:
            nom = t.evenement[0] + e.nom
            e.props["action"] = nom
        self._code_modifie()
        if self.on_aller_au_code:
            self.on_aller_au_code(nom, self.code)
        return "break"

    def _fleche(self, ev, d):
        if not self._actif() or self.selection is None or \
                not self.selection.type.visuel:
            return
        pas = 8 if ev.state & 0x1 else 1
        e = self.selection
        e.props["x"] = max(0, e.props.get("x", 0) + d[0] * pas)
        e.props["y"] = max(0, e.props.get("y", 0) + d[1] * pas)
        self.rt["_fs_placer"](self.widgets[e.nom], *e.geo())
        self._dessiner_poignees()
        self._code_modifie()
        self._afficher_props()
        return "break"

    def _touche_suppr(self, ev):
        if self._actif() and self.selection is not None:
            self.supprimer()
            return "break"

    def supprimer(self):
        if self.selection in self.ui.elements:
            self.ui.elements.remove(self.selection)
            self.selection = None
            self.reconstruire()
            self._code_modifie()

    def ordre(self, sens):
        e = self.selection
        if e not in self.ui.elements:
            return
        l = self.ui.elements
        i = l.index(e)
        j = len(l) - 1 if sens > 0 else 0
        l.insert(j, l.pop(i))
        self.reconstruire()
        self._code_modifie()

    # ═════════════════════════════════════════════════════════════
    # PROPRIÉTÉS
    # ═════════════════════════════════════════════════════════════

    def _afficher_props(self):
        for w in self.props.winfo_children():
            w.destroy()
        e = self.selection
        if e is None:
            f = self.ui.fenetre
            self.lbl_objet.configure(text="▭ Fenêtre")
            self._champ("Titre", f.titre, lambda v: self._fenetre("titre", v))
            self._champ("Largeur", f.largeur,
                        lambda v: self._fenetre("largeur", v, int))
            self._champ("Hauteur", f.hauteur,
                        lambda v: self._fenetre("hauteur", v, int))
            self._champ("Couleur de fond", f.couleur or "",
                        lambda v: self._fenetre("couleur", v or None))
            tk.Label(self.props, text="\nAstuce : double-clic sur un bouton\n"
                     "pour écrire ce qu'il fait.", bg=PANNEAU, fg=DISCRET,
                     font=("Segoe UI", 8), justify="left").pack(anchor="w")
            return
        t = e.type
        self.lbl_objet.configure(text=f"{t.icone} {t.libelle}")
        self._champ("(Nom)", e.nom, lambda v: self._renommer(e, v))
        libelles = {"texte": "Texte", "titre": "Titre", "options":
                    "Éléments (a;b;c)", "colonnes": "Colonnes (a;b)",
                    "elements": "Éléments (a;-;b)", "groupe": "Groupe",
                    "fichier": "Fichier image", "couleur": "Couleur",
                    "mini": "Minimum", "maxi": "Maximum", "valeur": "Valeur",
                    "periode": "Période (ms)", "x": "Gauche (x)",
                    "y": "Haut (y)", "largeur": "Largeur",
                    "hauteur": "Hauteur"}
        for cle, sorte, defaut in t.args:
            if sorte == "action":
                continue
            if sorte == "bool":
                self._case({"coche": "Cochée", "choisi": "Choisi",
                            "active": "Active au départ"}.get(cle, cle),
                           bool(e.props.get(cle, defaut)),
                           lambda v, c=cle: self._prop(e, c, v))
                continue
            v = e.props.get(cle, defaut)
            conv = int if sorte in ("entier", "x", "y", "largeur",
                                    "hauteur") else str
            self._champ(libelles.get(cle, cle), "" if v is None else v,
                        lambda s, c=cle, k=conv: self._prop(e, c, s, k))
        if t.visuel:
            tk.Label(self.props, text="Apparence", bg=PANNEAU, fg=VIOLET,
                     font=("Segoe UI", 8, "bold")).pack(anchor="w",
                                                        pady=(8, 0))
            taille, gras = e.police or ("", False)
            self._champ("Taille du texte", taille,
                        lambda v: self._police(e, v, None))
            self._case("Gras", bool(gras), lambda v: self._police(e, None, v))
            self._champ("Fond #RRGGBB", e.fond or "",
                        lambda v: self._couleur(e, "fond", v))
            self._champ("Texte #RRGGBB", e.couleur_texte or "",
                        lambda v: self._couleur(e, "couleur_texte", v))
            self._case("Actif", e.actif, lambda v: self._actif_prop(e, v))
        if t.evenement:
            tk.Label(self.props, text="Événement", bg=PANNEAU, fg=VIOLET,
                     font=("Segoe UI", 8, "bold")).pack(anchor="w",
                                                        pady=(8, 0))
            self._champ("Fonction appelée", e.props.get("action") or "",
                        lambda v: self._prop(e, "action", v or None))
            tk.Button(self.props, text="✎ Écrire le code de l'événement",
                      bg="#10b981", fg="white", relief="flat", bd=0, pady=4,
                      command=lambda: self._double(e)
                      ).pack(fill="x", pady=(4, 0))

    def _champ(self, libelle, valeur, rappel):
        ligne = tk.Frame(self.props, bg=PANNEAU)
        ligne.pack(fill="x", pady=1)
        tk.Label(ligne, text=libelle, bg=PANNEAU, fg=PALE, width=16,
                 anchor="w", font=("Segoe UI", 8)).pack(side="left")
        var = tk.StringVar(value=str(valeur))
        ent = tk.Entry(ligne, textvariable=var, bg=EDITEUR, fg=TEXTE,
                       insertbackground=TEXTE, relief="flat",
                       font=("Consolas", 9))
        ent.pack(side="left", fill="x", expand=True)

        def valider(_=None):
            rappel(var.get())
        ent.bind("<Return>", valider)
        ent.bind("<FocusOut>", valider)

    def _case(self, libelle, valeur, rappel):
        var = tk.BooleanVar(value=valeur)
        tk.Checkbutton(self.props, text=libelle, variable=var, bg=PANNEAU,
                       fg=TEXTE, selectcolor=EDITEUR, activebackground=PANNEAU,
                       font=("Segoe UI", 8),
                       command=lambda: rappel(var.get())).pack(anchor="w")

    # ─── modifications ───────────────────────────────────────────

    def _appliquer(self):
        self.reconstruire()
        self._code_modifie()

    def _fenetre(self, cle, v, conv=str):
        try:
            v = conv(v) if v not in (None, "") else v
        except ValueError:
            return
        if getattr(self.ui.fenetre, cle) != v:
            setattr(self.ui.fenetre, cle, v)
            self._appliquer()

    def _prop(self, e, cle, v, conv=None):
        try:
            if conv is int:
                v = None if str(v).strip() == "" else int(v)
            elif conv is str:
                v = str(v)
        except ValueError:
            return
        if e.props.get(cle) != v:
            e.props[cle] = v
            self._appliquer()

    def _renommer(self, e, nom):
        import re
        nom = nom.strip()
        if nom == e.nom or not re.fullmatch(r"[A-Za-z_]\w*", nom) or \
                any(x.nom == nom for x in self.ui.elements):
            return
        ancien = e.nom
        e.nom = nom
        # l'événement suit le nouveau nom s'il avait le nom automatique
        if e.type.evenement and e.props.get("action") == \
                e.type.evenement[0] + ancien and \
                e.props["action"] not in fonctions_du_code(self.code):
            e.props["action"] = e.type.evenement[0] + nom
        self._appliquer()

    def _police(self, e, taille, gras):
        t0, g0 = e.police or (10, False)
        if taille is not None:
            if str(taille).strip() == "":
                e.police = None if not g0 else (10, g0)
                self._appliquer()
                return
            try:
                t0 = int(taille)
            except ValueError:
                return
        if gras is not None:
            g0 = bool(gras)
        if (t0, g0) != (e.police or (None, None)):
            e.police = (t0, g0)
            self._appliquer()

    def _couleur(self, e, attr, v):
        import re
        v = v.strip()
        if v and not re.fullmatch(r"#[0-9A-Fa-f]{6}|[a-z]+", v):
            return
        if getattr(e, attr) != (v or None):
            setattr(e, attr, v or None)
            self._appliquer()

    def _actif_prop(self, e, v):
        e.actif = bool(v)
        self._appliquer()

    def lancer(self):
        if self.autonome:
            self.racine.mainloop()


def main():
    DesignerFenetre().lancer()


if __name__ == "__main__":
    main()
