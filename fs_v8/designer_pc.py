"""
Français'Script v8.1 — Designer PC (Tkinter drag-and-drop)
=============================================================

Interface WYSIWYG pour construire des fenêtres Tkinter en glissant
des widgets depuis une palette vers un canvas. Le code Français'Script
est généré à la volée dans le panneau droit.

Suit le mockup fs_v8_vue_designer_pc.html.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk, colorchooser
from dataclasses import dataclass, field
from typing import Optional, Callable
from .echelle import Canevas, px, police_px


# ═════════════════════════════════════════════════════════════════════
# THÈME (identique à ide_graphique.py)
# ═════════════════════════════════════════════════════════════════════

class Couleurs:
    BG_APP = "#1a1830"
    BG_PANEL = "#232041"
    BG_PANEL_2 = "#2a2649"
    BG_EDITOR = "#1e1b35"
    BG_HOVER = "#322d5a"
    BORDER = "#3d3760"
    TEXT_MAIN = "#e8e5f5"
    TEXT_DIM = "#a8a3c8"
    TEXT_MUTED = "#6d6890"
    PRIMARY = "#a78bfa"
    PRIMARY_DARK = "#8b5cf6"
    ACCENT = "#f59e0b"
    SUCCESS = "#10b981"
    DANGER = "#ef4444"
    INFO = "#3b82f6"
    PC_COLOR = "#3b82f6"


# ═════════════════════════════════════════════════════════════════════
# MODÈLE DE WIDGET
# ═════════════════════════════════════════════════════════════════════

@dataclass
class WidgetModele:
    """Un widget placé sur le canvas."""
    id: int
    type: str                    # "etiquette", "bouton", "champ_texte"...
    nom: str                     # nom de variable dans le code FS
    x: int = 40
    y: int = 40
    largeur: int = 120
    hauteur: int = 28
    proprietes: dict = field(default_factory=dict)

    def code_fs(self) -> str:
        """Code Français'Script de ce widget (position incluse).

        Arguments positionnels uniquement : le parseur FS ne gère pas
        les arguments nommés. Ordre = celui du runtime backend_pc.
        """
        p = self.proprietes
        x, y = self.x, self.y

        def txt(v):
            return str(v).replace('"', "'")

        if self.type == "etiquette":
            return f'{self.nom} = creer_etiquette("{txt(p.get("texte", ""))}", {x}, {y})\n'
        if self.type == "bouton":
            action = p.get("action") or f"au_clic_{self.nom}"
            return (f'{self.nom} = creer_bouton("{txt(p.get("texte", "OK"))}", '
                    f'{action}, {x}, {y})\n')
        if self.type == "champ_texte":
            return (f'{self.nom} = creer_champ_texte("{txt(p.get("defaut", ""))}", '
                    f'{x}, {y}, {self.largeur})\n')
        if self.type == "case_a_cocher":
            coche = "vrai" if p.get("coche", False) else "faux"
            return (f'{self.nom} = creer_case_a_cocher("{txt(p.get("texte", ""))}", '
                    f'{coche}, {x}, {y})\n')
        if self.type == "slider":
            return (f'{self.nom} = creer_slider({p.get("min", 0)}, '
                    f'{p.get("max", 100)}, {p.get("defaut", 50)}, '
                    f'{x}, {y}, {self.largeur})\n')
        if self.type == "liste_deroulante":
            return (f'{self.nom} = creer_liste_deroulante('
                    f'"{txt(p.get("options", ""))}", {x}, {y}, {self.largeur})\n')
        return f'# widget inconnu : {self.type}\n'


# Palette : (type, icône, label, description, largeur, hauteur, prop_défaut)
PALETTE_WIDGETS = [
    ("etiquette",     "¶", "Étiquette",    "Label statique",
     120, 24,  {"texte": "Étiquette"}),
    ("champ_texte",   "▭", "Champ texte",  "Saisie mono-ligne",
     180, 28,  {"defaut": ""}),
    ("bouton",        "●", "Bouton",       "Bouton cliquable",
     100, 32,  {"texte": "Cliquer"}),
    ("case_a_cocher", "☑", "Case à cocher","Checkbox",
     150, 24,  {"texte": "Case", "coche": False}),
    ("liste_deroulante", "▾", "Liste déroulante", "Choix dans une liste",
     150, 26,  {"options": "Rouge, Vert, Bleu"}),
    ("slider",        "↔", "Slider",       "Curseur numérique",
     180, 32,  {"min": 0, "max": 100, "defaut": 50}),
]


# ═════════════════════════════════════════════════════════════════════
# DESIGNER PC
# ═════════════════════════════════════════════════════════════════════

class DesignerPC:
    """
    Designer graphique WYSIWYG pour Tkinter.

    Peut fonctionner :
    - Comme fenêtre autonome (main() en bas)
    - Comme frame intégrée dans l'IDE (constructeur avec parent)
    """

    def __init__(self, parent=None, on_code_change: Optional[Callable] = None):
        # Si autonome : créer une Toplevel, sinon utiliser parent
        if parent is None:
            self.racine = tk.Tk()
            self.racine.title("Français'Script v8.1 — Designer PC")
            self.racine.geometry("1400x850")
            self.racine.configure(bg=Couleurs.BG_APP)
            self.autonome = True
        else:
            self.racine = parent
            self.autonome = False

        self.on_code_change = on_code_change

        # État
        self.widgets: list[WidgetModele] = []
        self.widget_selectionne: Optional[WidgetModele] = None
        self.compteur_id = 0
        self.compteur_noms = {}  # {"bouton": 3} pour bouton1, bouton2, bouton3

        # Drag state
        self.drag_data = {"widget": None, "x": 0, "y": 0}
        self.drag_from_palette = None

        # UI
        self._creer_ui()

    # ─────────────────────────────────────────────────────────────
    # Construction UI
    # ─────────────────────────────────────────────────────────────

    def _creer_ui(self):
        """Layout principal : palette | canvas | propriétés."""
        conteneur = tk.Frame(self.racine, bg=Couleurs.BG_APP)
        conteneur.pack(fill="both", expand=True)

        self._creer_palette(conteneur)
        self._creer_canvas(conteneur)
        self._creer_panneau_proprietes(conteneur)

    def _creer_palette(self, parent):
        """Palette de widgets à glisser."""
        palette = tk.Frame(parent, bg=Couleurs.BG_PANEL, width=px(200))
        palette.pack(side="left", fill="y")
        palette.pack_propagate(False)

        # Header
        tk.Label(palette, text="◆ Widgets Tkinter",
                 bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MAIN,
                 font=("Segoe UI", 10, "bold"),
                 anchor="w").pack(fill="x", padx=14, pady=(12, 8))

        tk.Frame(palette, bg=Couleurs.BORDER, height=1).pack(fill="x")

        # Section
        tk.Label(palette, text="GLISSER VERS LE CANVAS",
                 bg=Couleurs.BG_PANEL, fg="#f472b6",
                 font=("Segoe UI", 8, "bold"),
                 anchor="w").pack(fill="x", padx=14, pady=(12, 4))

        # Items de la palette
        for type_widget, icone, label, desc, w, h, props in PALETTE_WIDGETS:
            item = tk.Frame(palette, bg=Couleurs.BG_PANEL,
                            cursor="hand2")
            item.pack(fill="x", padx=0, pady=1)

            # Fond hover
            def on_enter(e, it=item):
                it.config(bg=Couleurs.BG_HOVER)
                for c in it.winfo_children():
                    c.config(bg=Couleurs.BG_HOVER)

            def on_leave(e, it=item):
                it.config(bg=Couleurs.BG_PANEL)
                for c in it.winfo_children():
                    c.config(bg=Couleurs.BG_PANEL)

            item.bind("<Enter>", on_enter)
            item.bind("<Leave>", on_leave)

            # Layout intérieur
            inner = tk.Frame(item, bg=Couleurs.BG_PANEL)
            inner.pack(fill="x", padx=14, pady=6)

            # Icône
            icon_bg = tk.Label(inner, text=icone,
                                bg=Couleurs.BG_PANEL,
                                fg=Couleurs.PC_COLOR,
                                font=("Segoe UI", 14),
                                width=2)
            icon_bg.pack(side="left")

            # Texte
            txt_frame = tk.Frame(inner, bg=Couleurs.BG_PANEL)
            txt_frame.pack(side="left", fill="x", expand=True, padx=(6, 0))

            tk.Label(txt_frame, text=label,
                     bg=Couleurs.BG_PANEL,
                     fg=Couleurs.TEXT_MAIN,
                     font=("Segoe UI", 9, "bold"),
                     anchor="w").pack(fill="x")
            tk.Label(txt_frame, text=desc,
                     bg=Couleurs.BG_PANEL,
                     fg=Couleurs.TEXT_MUTED,
                     font=("Segoe UI", 8),
                     anchor="w").pack(fill="x")

            # Bind drag depuis palette
            def bind_all(widget, cfg):
                widget.bind("<Button-1>",
                            lambda e, c=cfg: self._debut_drag_palette(e, c))
                for c in widget.winfo_children():
                    bind_all(c, cfg)

            config_drag = (type_widget, icone, label, w, h, props)
            bind_all(item, config_drag)

    def _creer_canvas(self, parent):
        """Zone centrale : simulation d'une fenêtre Tkinter."""
        canvas_frame = tk.Frame(parent, bg=Couleurs.BG_EDITOR)
        canvas_frame.pack(side="left", fill="both", expand=True)

        # Header
        header = tk.Frame(canvas_frame, bg=Couleurs.BG_EDITOR, height=px(36))
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(header, text="✐ Vue Designer — Fenêtre Tkinter",
                 bg=Couleurs.BG_EDITOR, fg=Couleurs.TEXT_MAIN,
                 font=("Segoe UI", 10, "bold")
                 ).pack(side="left", padx=12, pady=8)

        self.label_info = tk.Label(header, text="0 widgets",
                                    bg=Couleurs.BG_EDITOR,
                                    fg=Couleurs.PC_COLOR,
                                    font=("Consolas", 9))
        self.label_info.pack(side="right", padx=12, pady=8)

        tk.Frame(canvas_frame, bg=Couleurs.BORDER, height=1).pack(fill="x")

        # Zone de canvas avec fond quadrillé
        canvas_container = tk.Frame(canvas_frame, bg=Couleurs.BG_EDITOR)
        canvas_container.pack(fill="both", expand=True, padx=30, pady=30)

        # Fenêtre Tkinter simulée (avec titlebar)
        tk_window = tk.Frame(canvas_container, bg="#ececec",
                              relief="solid", bd=1)
        tk_window.pack(anchor="center")

        # Titlebar simulée
        tk_titlebar = tk.Frame(tk_window, bg="#d8d8d8", height=px(28))
        tk_titlebar.pack(fill="x")
        tk_titlebar.pack_propagate(False)

        tk.Label(tk_titlebar, text="▥  Ma fenêtre",
                 bg="#d8d8d8", fg="#1a1a1a",
                 font=("Segoe UI", 9)).pack(side="left", padx=10)

        for label in ["−", "☐", "✕"]:
            tk.Label(tk_titlebar, text=label,
                     bg="#d8d8d8", fg="#666",
                     font=("Segoe UI", 9),
                     width=3).pack(side="right")

        # Le VRAI canvas (zone drag-and-drop)
        self.canvas = Canevas(tk_window,
                                 width=520, height=380,
                                 bg="#ececec",
                                 highlightthickness=0)
        self.canvas.pack()

        # Grille de fond (visuelle)
        self._dessiner_grille()

        # Bind events canvas
        self.canvas.bind("<Button-1>", self._clic_canvas)
        self.canvas.bind("<B1-Motion>", self._drag_canvas)
        self.canvas.bind("<ButtonRelease-1>", self._release_canvas)

        # Bind sur la racine pour drop depuis palette
        # Sur la fenêtre de plus haut niveau : en mode intégré, self.racine
        # est une Frame qui ne voit pas les relâchements de ses enfants.
        self.racine.winfo_toplevel().bind("<ButtonRelease-1>",
                                          self._release_global, add="+")

    def _dessiner_grille(self):
        """Trame quadrillée sur le canvas."""
        for x in range(0, 521, 20):
            self.canvas.create_line(x, 0, x, 380, fill="#e0e0e0")
        for y in range(0, 381, 20):
            self.canvas.create_line(0, y, 520, y, fill="#e0e0e0")

    def _creer_panneau_proprietes(self, parent):
        """Panneau droit : propriétés du widget sélectionné + code."""
        panel = tk.Frame(parent, bg=Couleurs.BG_PANEL, width=px(320))
        panel.pack(side="right", fill="y")
        panel.pack_propagate(False)

        # Header
        tk.Label(panel, text="⚙ Propriétés",
                 bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MAIN,
                 font=("Segoe UI", 10, "bold"),
                 anchor="w").pack(fill="x", padx=14, pady=(12, 8))

        tk.Frame(panel, bg=Couleurs.BORDER, height=1).pack(fill="x")

        # Zone titre widget sélectionné
        self.frame_selection = tk.Frame(panel, bg=Couleurs.BG_PANEL_2)
        self.frame_selection.pack(fill="x")

        self.label_selection = tk.Label(
            self.frame_selection,
            text="(aucun widget sélectionné)",
            bg=Couleurs.BG_PANEL_2, fg=Couleurs.PC_COLOR,
            font=("Segoe UI", 10, "bold"),
            anchor="w")
        self.label_selection.pack(fill="x", padx=14, pady=(10, 2))

        self.label_desc = tk.Label(
            self.frame_selection,
            text="Clique sur un widget pour l'éditer",
            bg=Couleurs.BG_PANEL_2, fg=Couleurs.TEXT_DIM,
            font=("Segoe UI", 8),
            anchor="w")
        self.label_desc.pack(fill="x", padx=14, pady=(0, 10))

        # Zone propriétés (dynamique)
        self.frame_props = tk.Frame(panel, bg=Couleurs.BG_PANEL)
        self.frame_props.pack(fill="both", expand=False, padx=14, pady=8)

        # Séparateur
        tk.Frame(panel, bg=Couleurs.BORDER, height=1).pack(fill="x")

        # Section code généré
        tk.Label(panel, text="✦ CODE FRANÇAIS'SCRIPT GÉNÉRÉ",
                 bg=Couleurs.BG_PANEL, fg="#f472b6",
                 font=("Segoe UI", 8, "bold"),
                 anchor="w").pack(fill="x", padx=14, pady=(12, 4))

        # Zone de code
        code_frame = tk.Frame(panel, bg=Couleurs.BG_EDITOR)
        code_frame.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        self.txt_code = tk.Text(
            code_frame, bd=0, padx=12, pady=8,
            bg=Couleurs.BG_EDITOR, fg=Couleurs.TEXT_MAIN,
            font=("Consolas", 9), wrap="word", height=14
        )
        self.txt_code.pack(fill="both", expand=True)

        # Tags de coloration
        self.txt_code.tag_config("kw", foreground="#c084fc",
                                  font=("Consolas", 9, "bold"))
        self.txt_code.tag_config("str", foreground="#fbbf24")
        self.txt_code.tag_config("num", foreground="#34d399")
        self.txt_code.tag_config("com", foreground="#6b7280",
                                  font=("Consolas", 9, "italic"))
        self.txt_code.tag_config("fn", foreground="#60a5fa")
        self.txt_code.tag_config("native", foreground="#22d3ee")

        # Boutons d'action
        actions = tk.Frame(panel, bg=Couleurs.BG_PANEL)
        actions.pack(fill="x", padx=8, pady=(0, 8))

        tk.Button(actions, text="✖ Supprimer sélection",
                   bg=Couleurs.DANGER, fg="white",
                   font=("Segoe UI", 9), relief="flat",
                   bd=0, padx=10, pady=6,
                   command=self._supprimer_selection
                   ).pack(fill="x", pady=2)

        tk.Button(actions, text="⌫ Effacer tout",
                   bg=Couleurs.BG_PANEL_2, fg=Couleurs.TEXT_MAIN,
                   font=("Segoe UI", 9), relief="flat",
                   bd=0, padx=10, pady=6,
                   command=self._effacer_tout
                   ).pack(fill="x", pady=2)

        # Init : afficher le code du programme vide
        self._maj_code()

    # ─────────────────────────────────────────────────────────────
    # Drag & Drop depuis la palette
    # ─────────────────────────────────────────────────────────────

    def _debut_drag_palette(self, event, config_widget):
        """Utilisateur clique sur un widget de la palette."""
        self.drag_from_palette = config_widget
        self.racine.config(cursor="plus")

    def _release_global(self, event):
        """Release au niveau racine : check si on est au-dessus du canvas."""
        if self.drag_from_palette is None:
            return
        self.racine.config(cursor="")

        # Convertir coords global vers canvas
        try:
            from .echelle import ECHELLE
            x_canvas = (event.x_root - self.canvas.winfo_rootx()) / ECHELLE
            y_canvas = (event.y_root - self.canvas.winfo_rooty()) / ECHELLE
            x_canvas, y_canvas = int(x_canvas), int(y_canvas)

            if (0 <= x_canvas <= self.canvas.largeur_logique() and
                0 <= y_canvas <= self.canvas.hauteur_logique()):
                # Créer le widget !
                type_w, icone, label, w, h, props = self.drag_from_palette
                self._creer_widget(type_w, x_canvas - w//2,
                                    y_canvas - h//2, w, h, dict(props))
        except Exception:
            pass

        self.drag_from_palette = None

    # ─────────────────────────────────────────────────────────────
    # Interactions canvas
    # ─────────────────────────────────────────────────────────────

    def _clic_canvas(self, event):
        """Clic sur le canvas : sélectionne ou désélectionne."""
        # Chercher un widget à cette position
        items = self.canvas.find_overlapping(event.x, event.y,
                                              event.x, event.y)
        widget_clique = None
        for item in items:
            tags = self.canvas.gettags(item)
            for tag in tags:
                if tag.startswith("widget_"):
                    widget_id = int(tag.split("_")[1])
                    widget_clique = self._trouver_widget(widget_id)
                    break
            if widget_clique:
                break

        if widget_clique:
            self._selectionner(widget_clique)
            self.drag_data = {
                "widget": widget_clique,
                "x": event.x, "y": event.y
            }
        else:
            self._deselectionner()

    def _drag_canvas(self, event):
        """Déplacement d'un widget par drag."""
        w = self.drag_data.get("widget")
        if w is None:
            return

        dx = event.x - self.drag_data["x"]
        dy = event.y - self.drag_data["y"]

        w.x = max(0, min(w.x + dx, 520 - w.largeur))
        w.y = max(0, min(w.y + dy, 380 - w.hauteur))

        self.drag_data["x"] = event.x
        self.drag_data["y"] = event.y

        self._redessiner()
        # Ne pas regenerer code à chaque frame (optimisation)

    def _release_canvas(self, event):
        """Fin de drag."""
        if self.drag_data.get("widget"):
            self._maj_code()
            self._maj_props()  # les x/y ont changé
        self.drag_data = {"widget": None, "x": 0, "y": 0}

    # ─────────────────────────────────────────────────────────────
    # Manipulation des widgets
    # ─────────────────────────────────────────────────────────────

    def _creer_widget(self, type_w: str, x: int, y: int,
                      w: int, h: int, props: dict):
        """Crée un nouveau widget et le sélectionne."""
        self.compteur_id += 1
        self.compteur_noms[type_w] = self.compteur_noms.get(type_w, 0) + 1

        nom = f"{type_w}_{self.compteur_noms[type_w]}"
        if type_w == "bouton":
            props.setdefault("action", f"au_clic_{nom}")

        widget = WidgetModele(
            id=self.compteur_id,
            type=type_w,
            nom=nom,
            x=max(0, x),
            y=max(0, y),
            largeur=w,
            hauteur=h,
            proprietes=props
        )
        self.widgets.append(widget)
        self._redessiner()
        self._selectionner(widget)
        self._maj_code()
        self._maj_info()

    def _trouver_widget(self, widget_id: int) -> Optional[WidgetModele]:
        for w in self.widgets:
            if w.id == widget_id:
                return w
        return None

    def _selectionner(self, widget: WidgetModele):
        self.widget_selectionne = widget
        self._redessiner()
        self._maj_props()

    def _deselectionner(self):
        self.widget_selectionne = None
        self._redessiner()
        self._maj_props()

    def _supprimer_selection(self):
        if self.widget_selectionne:
            self.widgets.remove(self.widget_selectionne)
            self.widget_selectionne = None
            self._redessiner()
            self._maj_props()
            self._maj_code()
            self._maj_info()

    def _effacer_tout(self):
        self.widgets.clear()
        self.widget_selectionne = None
        self.compteur_noms.clear()
        self._redessiner()
        self._maj_props()
        self._maj_code()
        self._maj_info()

    # ─────────────────────────────────────────────────────────────
    # Rendu des widgets sur le canvas
    # ─────────────────────────────────────────────────────────────

    def _redessiner(self):
        """Efface et redessine tous les widgets."""
        self.canvas.delete("widget_shape")
        self.canvas.delete("selection")

        for w in self.widgets:
            self._dessiner_widget(w)

        # Cadre de sélection
        if self.widget_selectionne:
            w = self.widget_selectionne
            self.canvas.create_rectangle(
                w.x - 3, w.y - 3, w.x + w.largeur + 3, w.y + w.hauteur + 3,
                outline=Couleurs.PRIMARY, width=2, dash=(4, 2),
                tags="selection"
            )
            # Poignées de coin
            for cx, cy in [(w.x, w.y), (w.x + w.largeur, w.y),
                           (w.x, w.y + w.hauteur),
                           (w.x + w.largeur, w.y + w.hauteur)]:
                self.canvas.create_rectangle(
                    cx - 3, cy - 3, cx + 3, cy + 3,
                    fill=Couleurs.PRIMARY, outline="white",
                    tags="selection"
                )

    def _dessiner_widget(self, w: WidgetModele):
        """Dessine un widget selon son type (aspect réaliste Tkinter)."""
        p = w.proprietes
        tag = f"widget_{w.id} widget_shape"

        if w.type == "etiquette":
            self.canvas.create_text(
                w.x + w.largeur // 2, w.y + w.hauteur // 2,
                text=p.get("texte", "Étiquette"),
                fill="#1a1a1a", font=("Segoe UI", 10),
                tags=tag
            )
            # Zone cliquable invisible
            self.canvas.create_rectangle(
                w.x, w.y, w.x + w.largeur, w.y + w.hauteur,
                fill="", outline="", tags=tag
            )

        elif w.type == "champ_texte":
            self.canvas.create_rectangle(
                w.x, w.y, w.x + w.largeur, w.y + w.hauteur,
                fill="white", outline="#999", width=1, tags=tag
            )
            self.canvas.create_text(
                w.x + 6, w.y + w.hauteur // 2,
                text=p.get("defaut", "") or "|",
                fill="#333", font=("Segoe UI", 10),
                anchor="w", tags=tag
            )

        elif w.type == "bouton":
            # Bouton avec effet 3D
            self.canvas.create_rectangle(
                w.x, w.y, w.x + w.largeur, w.y + w.hauteur,
                fill="#d8d8d8", outline="#999", width=1, tags=tag
            )
            # Highlight en haut
            self.canvas.create_line(
                w.x + 1, w.y + 1, w.x + w.largeur - 1, w.y + 1,
                fill="#f8f8f8", width=1, tags=tag
            )
            self.canvas.create_text(
                w.x + w.largeur // 2, w.y + w.hauteur // 2,
                text=p.get("texte", "Cliquer"),
                fill="#1a1a1a",
                font=("Segoe UI", 9, "bold"),
                tags=tag
            )

        elif w.type == "case_a_cocher":
            box_size = 14
            box_y = w.y + (w.hauteur - box_size) // 2
            self.canvas.create_rectangle(
                w.x, box_y, w.x + box_size, box_y + box_size,
                fill="white", outline="#666", width=1, tags=tag
            )
            if p.get("coche", False):
                self.canvas.create_line(
                    w.x + 3, box_y + 7, w.x + 6, box_y + 11,
                    fill="#1a1a1a", width=2, tags=tag
                )
                self.canvas.create_line(
                    w.x + 6, box_y + 11, w.x + 11, box_y + 3,
                    fill="#1a1a1a", width=2, tags=tag
                )
            self.canvas.create_text(
                w.x + box_size + 6, w.y + w.hauteur // 2,
                text=p.get("texte", "Case"),
                fill="#1a1a1a", font=("Segoe UI", 10),
                anchor="w", tags=tag
            )
            # Zone cliquable
            self.canvas.create_rectangle(
                w.x, w.y, w.x + w.largeur, w.y + w.hauteur,
                fill="", outline="", tags=tag
            )

        elif w.type == "liste_deroulante":
            self.canvas.create_rectangle(
                w.x, w.y, w.x + w.largeur, w.y + w.hauteur,
                fill="white", outline="#999", width=1, tags=tag
            )
            premier = (p.get("options", "").split(",")[0] or "").strip()
            self.canvas.create_text(
                w.x + 6, w.y + w.hauteur // 2, text=premier,
                fill="#1a1a1a", font=("Segoe UI", 10), anchor="w", tags=tag
            )
            bx = w.x + w.largeur - 18
            self.canvas.create_rectangle(bx, w.y + 1, w.x + w.largeur - 1,
                                         w.y + w.hauteur - 1,
                                         fill="#e5e5e5", outline="", tags=tag)
            cy = w.y + w.hauteur // 2
            self.canvas.create_polygon(bx + 5, cy - 2, bx + 13, cy - 2,
                                       bx + 9, cy + 3, fill="#333", tags=tag)

        elif w.type == "slider":
            # Rail
            rail_y = w.y + w.hauteur // 2
            self.canvas.create_rectangle(
                w.x + 4, rail_y - 2, w.x + w.largeur - 4, rail_y + 2,
                fill="#ccc", outline="", tags=tag
            )
            # Position du curseur
            mini = p.get("min", 0)
            maxi = p.get("max", 100)
            val = p.get("defaut", 50)
            ratio = (val - mini) / max(maxi - mini, 1)
            cx = w.x + 4 + int(ratio * (w.largeur - 8))
            # Curseur
            self.canvas.create_oval(
                cx - 7, rail_y - 7, cx + 7, rail_y + 7,
                fill="white", outline=Couleurs.PC_COLOR, width=2, tags=tag
            )
            # Valeur (au-dessus du curseur)
            self.canvas.create_text(
                cx, rail_y - 14,
                text=str(val),
                fill=Couleurs.PC_COLOR,
                font=("Consolas", 8, "bold"),
                tags=tag
            )
            self.canvas.create_rectangle(
                w.x, w.y, w.x + w.largeur, w.y + w.hauteur,
                fill="", outline="", tags=tag
            )

    # ─────────────────────────────────────────────────────────────
    # Panneau propriétés (dynamique selon widget sélectionné)
    # ─────────────────────────────────────────────────────────────

    def _maj_props(self):
        """Reconstruit le panneau de propriétés selon la sélection."""
        # Vider
        for child in self.frame_props.winfo_children():
            child.destroy()

        w = self.widget_selectionne
        if w is None:
            self.label_selection.config(text="(aucun widget sélectionné)")
            self.label_desc.config(text="Clique sur un widget pour l'éditer")
            return

        # Titre
        icone_map = {t: i for t, i, _, _, _, _, _ in PALETTE_WIDGETS}
        icone = icone_map.get(w.type, "⚙")
        self.label_selection.config(text=f"{icone} {w.type} · {w.nom}")
        self.label_desc.config(text=f"ID interne #{w.id}")

        # Propriété : nom variable
        self._champ_prop("Nom variable", w.nom,
                          lambda v: self._changer_nom(w, v),
                          largeur=20)

        # Position
        pos_frame = tk.Frame(self.frame_props, bg=Couleurs.BG_PANEL)
        pos_frame.pack(fill="x", pady=2)
        tk.Label(pos_frame, text="Position",
                 bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_DIM,
                 font=("Segoe UI", 9)).pack(side="left")
        tk.Label(pos_frame, text=f"x={w.x}  y={w.y}",
                 bg=Couleurs.BG_PANEL, fg=Couleurs.PC_COLOR,
                 font=("Consolas", 9)).pack(side="right")

        # Taille
        size_frame = tk.Frame(self.frame_props, bg=Couleurs.BG_PANEL)
        size_frame.pack(fill="x", pady=2)
        tk.Label(size_frame, text="Taille",
                 bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_DIM,
                 font=("Segoe UI", 9)).pack(side="left")
        tk.Label(size_frame, text=f"{w.largeur}×{w.hauteur}",
                 bg=Couleurs.BG_PANEL, fg=Couleurs.PC_COLOR,
                 font=("Consolas", 9)).pack(side="right")

        # Séparateur
        tk.Frame(self.frame_props, bg=Couleurs.BORDER, height=1
                 ).pack(fill="x", pady=8)

        # Propriétés spécifiques
        if w.type in ("etiquette", "bouton", "case_a_cocher"):
            self._champ_prop("Texte", w.proprietes.get("texte", ""),
                              lambda v: self._changer_prop(w, "texte", v))

        if w.type == "champ_texte":
            self._champ_prop("Valeur par défaut",
                              w.proprietes.get("defaut", ""),
                              lambda v: self._changer_prop(w, "defaut", v))

        if w.type == "case_a_cocher":
            self._champ_bool("Coché au départ",
                              w.proprietes.get("coche", False),
                              lambda v: self._changer_prop(w, "coche", v))

        if w.type == "bouton":
            self._champ_prop("Action (fonction)",
                              w.proprietes.get("action", ""),
                              lambda v: self._changer_prop(w, "action", v))

        if w.type == "slider":
            self._champ_prop("Min", str(w.proprietes.get("min", 0)),
                              lambda v: self._changer_prop_int(w, "min", v))
            self._champ_prop("Max", str(w.proprietes.get("max", 100)),
                              lambda v: self._changer_prop_int(w, "max", v))
            self._champ_prop("Défaut",
                              str(w.proprietes.get("defaut", 50)),
                              lambda v: self._changer_prop_int(w, "defaut", v))

        if w.type == "liste_deroulante":
            self._champ_prop("Choix (virgules)",
                              w.proprietes.get("options", ""),
                              lambda v: self._changer_prop(w, "options", v))

    def _champ_prop(self, label: str, valeur: str,
                     callback, largeur: int = 20):
        """Un champ propriété label + Entry."""
        frame = tk.Frame(self.frame_props, bg=Couleurs.BG_PANEL)
        frame.pack(fill="x", pady=2)
        tk.Label(frame, text=label,
                 bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_DIM,
                 font=("Segoe UI", 9)).pack(side="left")

        var = tk.StringVar(value=valeur)
        entry = tk.Entry(frame, textvariable=var,
                          bg=Couleurs.BG_EDITOR, fg=Couleurs.TEXT_MAIN,
                          insertbackground=Couleurs.PRIMARY,
                          relief="solid", bd=1, width=largeur,
                          font=("Consolas", 9))
        entry.pack(side="right", padx=2)

        def on_change(*args):
            callback(var.get())

        var.trace_add("write", on_change)

    def _champ_bool(self, label: str, valeur: bool, callback):
        """Champ booléen (case à cocher)."""
        frame = tk.Frame(self.frame_props, bg=Couleurs.BG_PANEL)
        frame.pack(fill="x", pady=2)
        tk.Label(frame, text=label,
                 bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_DIM,
                 font=("Segoe UI", 9)).pack(side="left")

        var = tk.BooleanVar(value=valeur)
        cb = tk.Checkbutton(frame, variable=var,
                             bg=Couleurs.BG_PANEL,
                             activebackground=Couleurs.BG_PANEL,
                             selectcolor=Couleurs.BG_EDITOR,
                             relief="flat", bd=0)
        cb.pack(side="right")

        def on_change(*args):
            callback(var.get())

        var.trace_add("write", on_change)

    def _changer_nom(self, w: WidgetModele, nouveau_nom: str):
        w.nom = nouveau_nom or w.nom
        self.label_selection.config(text=f"{w.type} · {w.nom}")
        self._maj_code()

    def _changer_prop(self, w: WidgetModele, cle: str, valeur):
        w.proprietes[cle] = valeur
        self._redessiner()
        self._maj_code()

    def _changer_prop_int(self, w: WidgetModele, cle: str, valeur: str):
        try:
            w.proprietes[cle] = int(valeur)
        except ValueError:
            pass
        self._redessiner()
        self._maj_code()

    # ─────────────────────────────────────────────────────────────
    # Génération du code Français'Script
    # ─────────────────────────────────────────────────────────────

    def _maj_code(self):
        """Régénère le code FS et met à jour l'affichage."""
        code = self.generer_code()

        self.txt_code.config(state="normal")
        self.txt_code.delete("1.0", "end")
        self.txt_code.insert("1.0", code)
        self._colorer_code()
        self.txt_code.config(state="disabled")

        # Callback IDE si intégré
        if self.on_code_change:
            self.on_code_change(code)

    def generer_code(self) -> str:
        """Génère le programme Français'Script complet."""
        code = "#cible PC\n\n"

        # Commentaire header
        if self.widgets:
            code += "# ═══ Widgets créés par le Designer ═══\n\n"

        # Fonction au_demarrage : création des widgets
        code += "fonction au_demarrage()\n"
        code += '    creer_fenetre("Ma fenêtre", 520, 380)\n\n'

        if not self.widgets:
            code += "    afficher(\"Aucun widget pour l'instant.\")\n"
        else:
            for w in self.widgets:
                # Indenter avec 4 espaces
                for ligne in w.code_fs().splitlines():
                    code += f"    {ligne}\n"

        code += "fin\n"

        # Générer les fonctions d'action pour chaque bouton
        boutons_actions = {}
        for w in self.widgets:
            if w.type == "bouton":
                action = w.proprietes.get("action") or f"au_clic_{w.nom}"
                if action not in boutons_actions:
                    boutons_actions[action] = w.nom

        if boutons_actions:
            code += "\n# ═══ Actions ═══\n"
            for action, bouton in boutons_actions.items():
                code += f"\nfonction {action}()\n"
                code += f'    afficher("Bouton {bouton} cliqué !")\n'
                code += "fin\n"

        return code

    def _colorer_code(self):
        """Coloration syntaxique dans le panneau code."""
        MOTS_CLES = {"fonction", "fin", "si", "alors", "sinon",
                     "tantque", "faire", "pour", "de", "à", "vrai", "faux"}
        NATIVES = {"afficher", "creer_fenetre", "creer_etiquette",
                    "creer_bouton", "creer_champ_texte",
                    "creer_case_a_cocher", "creer_slider",
                    "creer_liste_deroulante"}

        contenu = self.txt_code.get("1.0", "end")
        for i, ligne in enumerate(contenu.split("\n"), 1):
            pos = 0
            while pos < len(ligne):
                if ligne[pos] == "#":
                    if ligne[pos:pos+6] == "#cible":
                        self.txt_code.tag_add("com",
                                              f"{i}.{pos}", f"{i}.{pos+6}")
                        pos += 6
                    else:
                        self.txt_code.tag_add("com",
                                              f"{i}.{pos}", f"{i}.end")
                        break
                elif ligne[pos] == '"':
                    debut = pos
                    pos += 1
                    while pos < len(ligne) and ligne[pos] != '"':
                        pos += 1
                    pos = min(pos + 1, len(ligne))
                    self.txt_code.tag_add("str", f"{i}.{debut}", f"{i}.{pos}")
                elif ligne[pos].isdigit():
                    debut = pos
                    while pos < len(ligne) and (ligne[pos].isdigit()
                                                or ligne[pos] == "."):
                        pos += 1
                    self.txt_code.tag_add("num", f"{i}.{debut}", f"{i}.{pos}")
                elif ligne[pos].isalpha() or ligne[pos] == "_":
                    debut = pos
                    while pos < len(ligne) and (ligne[pos].isalnum()
                                                or ligne[pos] == "_"):
                        pos += 1
                    mot = ligne[debut:pos]
                    if mot in MOTS_CLES:
                        self.txt_code.tag_add("kw",
                                              f"{i}.{debut}", f"{i}.{pos}")
                    elif mot in NATIVES:
                        self.txt_code.tag_add("native",
                                              f"{i}.{debut}", f"{i}.{pos}")
                    elif pos < len(ligne) and ligne[pos] == "(":
                        self.txt_code.tag_add("fn",
                                              f"{i}.{debut}", f"{i}.{pos}")
                else:
                    pos += 1

    def _maj_info(self):
        """Info du header : nombre de widgets."""
        self.label_info.config(text=f"{len(self.widgets)} widget(s)")

    def lancer(self):
        """Lance le Designer (en mode autonome)."""
        if self.autonome:
            self.racine.mainloop()


def main():
    """Point d'entrée en mode autonome."""
    designer = DesignerPC()
    designer.lancer()


if __name__ == "__main__":
    main()
