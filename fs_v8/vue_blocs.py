"""
Français'Script v8.1 — Vue Blocs (Blockly-like)
==================================================

Programmation par blocs façon Scratch/Blockly, en pur Tkinter Canvas.
Chaque bloc peut être :
- "chapeau" (événement au sommet, ex. quand_bouton_presse)
- "empilable" (stack, s'accroche au-dessus et en-dessous)
- "englobant" (c-block, avec un bras qui contient d'autres blocs)

Suit le mockup fs_v8_vue_blocs.html.
"""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from dataclasses import dataclass, field
from typing import Optional, Callable
from .echelle import Canevas, px, police_px


# ═════════════════════════════════════════════════════════════════════
# THÈME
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

    # Couleurs des 8 catégories de blocs
    CAT_EVENEMENT = "#eab308"    # jaune (chapeau)
    CAT_BROCHE = "#06b6d4"       # cyan (GPIO)
    CAT_ENTREE = "#3b82f6"       # bleu (lire ADC, bouton)
    CAT_CONTROLE = "#f97316"     # orange (si, tantque)
    CAT_TEMPS = "#a855f7"        # violet (attendre)
    CAT_MATHS = "#22c55e"        # vert (+, -, *, /)
    CAT_VARIABLE = "#ec4899"     # rose (variables)
    CAT_FONCTION = "#d946ef"     # magenta (fonctions)


# ═════════════════════════════════════════════════════════════════════
# CATALOGUE DE BLOCS
# ═════════════════════════════════════════════════════════════════════

@dataclass
class DefinitionBloc:
    """Description d'un type de bloc (dans la palette)."""
    id: str                          # ex. "quand_demarrage"
    categorie: str                   # "evenement", "broche", etc.
    forme: str                       # "chapeau", "stack", "cblock", "reporter"
    couleur: str                     # code couleur
    label: str                       # texte affiché
    inputs: list = field(default_factory=list)  # ["texte"], ["nombre"], etc.
    code_template: str = ""          # ex. "attendre({0})"


# 8 catégories × ~4-5 blocs chacune ≈ 35 blocs au total
CATALOGUE = [
    # ─── ÉVÉNEMENTS (chapeau, jaune)
    DefinitionBloc("quand_demarrage", "evenement", "chapeau",
                    Couleurs.CAT_EVENEMENT,
                    "Quand ça démarre",
                    code_template="fonction au_demarrage()"),
    DefinitionBloc("quand_toujours", "evenement", "chapeau",
                    Couleurs.CAT_EVENEMENT,
                    "Quand ça tourne (boucle)",
                    code_template="fonction au_toujours()"),
    DefinitionBloc("fonction", "evenement", "chapeau",
                    Couleurs.CAT_EVENEMENT,
                    "Fonction {0}({1})",
                    inputs=["texte", "texte"],
                    code_template="fonction {0}({1})"),
    DefinitionBloc("programme", "evenement", "chapeau",
                    Couleurs.CAT_EVENEMENT,
                    "Début du programme (constantes)",
                    code_template=""),
    DefinitionBloc("quand_front", "evenement", "stack",
                    Couleurs.CAT_EVENEMENT,
                    "Quand pin {0} appuyée, appeler {1}",
                    inputs=["nombre", "texte"],
                    code_template="quand_front({0}, {1})"),

    # ─── BROCHES (stack, cyan)
    DefinitionBloc("configurer_sortie", "broche", "stack",
                    Couleurs.CAT_BROCHE,
                    "Configurer pin {0} en sortie",
                    inputs=["nombre"],
                    code_template="configurer_pin({0}, SORTIE)"),
    DefinitionBloc("configurer_entree", "broche", "stack",
                    Couleurs.CAT_BROCHE,
                    "Configurer pin {0} en entrée",
                    inputs=["nombre"],
                    code_template="configurer_pin({0}, ENTREE)"),
    DefinitionBloc("allumer", "broche", "stack",
                    Couleurs.CAT_BROCHE,
                    "Allumer pin {0}",
                    inputs=["nombre"],
                    code_template="allumer_pin({0})"),
    DefinitionBloc("eteindre", "broche", "stack",
                    Couleurs.CAT_BROCHE,
                    "Éteindre pin {0}",
                    inputs=["nombre"],
                    code_template="eteindre_pin({0})"),
    DefinitionBloc("basculer", "broche", "stack",
                    Couleurs.CAT_BROCHE,
                    "Basculer pin {0}",
                    inputs=["nombre"],
                    code_template="basculer_pin({0})"),

    # ─── ENTRÉES (reporter arrondi, bleu)
    DefinitionBloc("lire_pin", "entree", "reporter",
                    Couleurs.CAT_ENTREE,
                    "Lire pin {0}",
                    inputs=["nombre"],
                    code_template="lire_pin({0})"),
    DefinitionBloc("lire_adc", "entree", "reporter",
                    Couleurs.CAT_ENTREE,
                    "Lire ADC pin {0}",
                    inputs=["nombre"],
                    code_template="lire_adc({0})"),

    # ─── CONTRÔLE (c-block, orange)
    DefinitionBloc("si", "controle", "cblock",
                    Couleurs.CAT_CONTROLE,
                    "Si {0}",
                    inputs=["condition"],
                    code_template="si {0} alors"),
    DefinitionBloc("tantque", "controle", "cblock",
                    Couleurs.CAT_CONTROLE,
                    "Tant que {0}",
                    inputs=["condition"],
                    code_template="tantque {0} faire"),
    DefinitionBloc("sinon", "controle", "sinon",
                    Couleurs.CAT_CONTROLE,
                    "Sinon",
                    code_template="sinon"),
    DefinitionBloc("pour", "controle", "cblock",
                    Couleurs.CAT_CONTROLE,
                    "Pour {0} de {1} à {2}",
                    inputs=["texte", "nombre", "nombre"],
                    code_template="pour {0} de {1} à {2} faire"),
    DefinitionBloc("pour_pas", "controle", "cblock",
                    Couleurs.CAT_CONTROLE,
                    "Pour {0} de {1} à {2} pas {3}",
                    inputs=["texte", "nombre", "nombre", "nombre"],
                    code_template="pour {0} de {1} à {2} pas {3} faire"),
    DefinitionBloc("retourner", "controle", "stack",
                    Couleurs.CAT_CONTROLE,
                    "Retourner {0}",
                    inputs=["expression"],
                    code_template="retourner {0}"),

    # ─── TEMPS (stack, violet)
    DefinitionBloc("attendre_ms", "temps", "stack",
                    Couleurs.CAT_TEMPS,
                    "Attendre {0} ms",
                    inputs=["nombre"],
                    code_template="attendre({0})"),

    # ─── MATHS (reporter, vert)
    DefinitionBloc("plus", "maths", "reporter",
                    Couleurs.CAT_MATHS,
                    "{0} + {1}",
                    inputs=["nombre", "nombre"],
                    code_template="({0} + {1})"),
    DefinitionBloc("moins", "maths", "reporter",
                    Couleurs.CAT_MATHS,
                    "{0} − {1}",
                    inputs=["nombre", "nombre"],
                    code_template="({0} - {1})"),
    DefinitionBloc("egal", "maths", "reporter",
                    Couleurs.CAT_MATHS,
                    "{0} = {1}",
                    inputs=["nombre", "nombre"],
                    code_template="({0} == {1})"),
    DefinitionBloc("plus_grand", "maths", "reporter",
                    Couleurs.CAT_MATHS,
                    "{0} > {1}",
                    inputs=["nombre", "nombre"],
                    code_template="({0} > {1})"),

    # ─── VARIABLES (stack, rose)
    DefinitionBloc("definir_variable", "variable", "stack",
                    Couleurs.CAT_VARIABLE,
                    "Définir {0} = {1}",
                    inputs=["texte", "expression"],
                    code_template="{0} = {1}"),

    # ─── FONCTIONS (stack, magenta)
    DefinitionBloc("afficher", "fonction", "stack",
                    Couleurs.CAT_FONCTION,
                    "Afficher {0}",
                    inputs=["expression"],
                    code_template="afficher({0})"),
    DefinitionBloc("appeler", "fonction", "stack",
                    Couleurs.CAT_FONCTION,
                    "Appeler {0}",
                    inputs=["expression"],
                    code_template="{0}"),
    DefinitionBloc("code", "fonction", "stack",
                    Couleurs.CAT_FONCTION,
                    "Code : {0}",
                    inputs=["expression"],
                    code_template="{0}"),
]

CATEGORIES = [
    ("evenement", "Événements", Couleurs.CAT_EVENEMENT, "★"),
    ("broche",    "Broches",    Couleurs.CAT_BROCHE,    "▸"),
    ("entree",    "Entrées",    Couleurs.CAT_ENTREE,    "⇤"),
    ("controle",  "Contrôle",   Couleurs.CAT_CONTROLE,  "⇄"),
    ("temps",     "Temps",      Couleurs.CAT_TEMPS,     "⏱"),
    ("maths",     "Maths",      Couleurs.CAT_MATHS,     "±"),
    ("variable",  "Variables",  Couleurs.CAT_VARIABLE,  "▣"),
    ("fonction",  "Fonctions",  Couleurs.CAT_FONCTION,  "⚡"),
]


# ═════════════════════════════════════════════════════════════════════
# BLOC INSTANCIÉ (dans l'espace de travail)
# ═════════════════════════════════════════════════════════════════════

@dataclass
class BlocInstance:
    """Un bloc placé sur le canvas."""
    id: int
    definition: DefinitionBloc
    x: int = 100
    y: int = 100
    valeurs_inputs: list = field(default_factory=list)  # valeurs remplies
    bloc_suivant: Optional['BlocInstance'] = None  # empilement vertical
    blocs_englobes: list = field(default_factory=list)  # dans un cblock
    largeur: int = 200
    hauteur: int = 40


# ═════════════════════════════════════════════════════════════════════
# VUE BLOCS
# ═════════════════════════════════════════════════════════════════════

class VueBlocs:
    """Vue programmation par blocs style Blockly."""

    def __init__(self, parent=None, on_code_change: Optional[Callable] = None):
        if parent is None:
            self.racine = tk.Tk()
            self.racine.title("Français'Script v8.1 — Vue Blocs")
            self.racine.geometry("1400x850")
            self.racine.configure(bg=Couleurs.BG_APP)
            self.autonome = True
        else:
            self.racine = parent
            self.autonome = False

        self.on_code_change = on_code_change

        # État
        self.blocs: list[BlocInstance] = []
        self.categorie_active = "evenement"
        self.compteur_id = 0
        self.bloc_selectionne: Optional[BlocInstance] = None
        self.drag_data = {"bloc": None, "x": 0, "y": 0}
        self.drag_from_palette = None

        self._creer_ui()

    def _creer_ui(self):
        conteneur = tk.Frame(self.racine, bg=Couleurs.BG_APP)
        conteneur.pack(fill="both", expand=True)

        self._creer_sidebar_categories(conteneur)
        self._creer_palette_blocs(conteneur)
        self._creer_espace_travail(conteneur)
        self._creer_panneau_code(conteneur)

    # ─────────────────────────────────────────────────────────────
    # Sidebar catégories (à gauche)
    # ─────────────────────────────────────────────────────────────

    def _creer_sidebar_categories(self, parent):
        """Colonne d'onglets pour les 8 catégories."""
        sidebar = tk.Frame(parent, bg=Couleurs.BG_PANEL_2, width=px(100))
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        tk.Label(sidebar, text="CATÉGORIES",
                 bg=Couleurs.BG_PANEL_2, fg="#f472b6",
                 font=("Segoe UI", 8, "bold")
                 ).pack(pady=(12, 8))

        self.boutons_cat = {}
        for code, label, couleur, icone in CATEGORIES:
            btn = tk.Button(sidebar,
                             text=f"{icone}\n{label}",
                             bg=Couleurs.BG_PANEL_2,
                             fg=couleur,
                             activebackground=Couleurs.BG_HOVER,
                             font=("Segoe UI", 8, "bold"),
                             relief="flat", bd=0,
                             cursor="hand2",
                             command=lambda c=code: self._changer_categorie(c))
            btn.pack(fill="x", padx=6, pady=2, ipady=8)
            self.boutons_cat[code] = btn

        # Style initial
        self._maj_style_categories()

    def _changer_categorie(self, code):
        self.categorie_active = code
        self._maj_style_categories()
        self._maj_palette_blocs()

    def _maj_style_categories(self):
        for code, btn in self.boutons_cat.items():
            if code == self.categorie_active:
                # Trouver la couleur de la catégorie
                couleur = next(c for k, l, c, i in CATEGORIES if k == code)
                btn.config(bg=couleur, fg=Couleurs.BG_APP)
            else:
                couleur = next(c for k, l, c, i in CATEGORIES if k == code)
                btn.config(bg=Couleurs.BG_PANEL_2, fg=couleur)

    # ─────────────────────────────────────────────────────────────
    # Palette de blocs (deuxième colonne)
    # ─────────────────────────────────────────────────────────────

    def _creer_palette_blocs(self, parent):
        """Palette des blocs de la catégorie active."""
        palette_frame = tk.Frame(parent, bg=Couleurs.BG_PANEL, width=px(270))
        palette_frame.pack(side="left", fill="y")
        palette_frame.pack_propagate(False)

        tk.Label(palette_frame, text="✐ Palette de blocs",
                 bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MAIN,
                 font=("Segoe UI", 9, "bold"),
                 anchor="w").pack(fill="x", padx=14, pady=(12, 8))

        tk.Frame(palette_frame, bg=Couleurs.BORDER, height=1).pack(fill="x")

        # Canvas pour dessiner les blocs de la palette
        self.canvas_palette = Canevas(
            palette_frame, bg=Couleurs.BG_PANEL,
            highlightthickness=0
        )
        self.canvas_palette.pack(fill="both", expand=True)

        self.canvas_palette.bind("<Button-1>", self._clic_palette)

        self._maj_palette_blocs()

    def _maj_palette_blocs(self):
        """Redessine la palette pour la catégorie active."""
        self.canvas_palette.delete("all")

        blocs_cat = [b for b in CATALOGUE if b.categorie == self.categorie_active]
        y = 20
        self.zones_palette = []  # [(y1, y2, definition), ...]

        for defbloc in blocs_cat:
            hauteur_bloc = self._dessiner_bloc_palette(defbloc, 10, y)
            self.zones_palette.append((y, y + hauteur_bloc, defbloc))
            y += hauteur_bloc + 12

        # Ajuster la taille du canvas
        self.canvas_palette.config(scrollregion=(0, 0, 240, y + 20))

    def _dessiner_bloc_palette(self, defbloc: DefinitionBloc,
                                x: int, y: int) -> int:
        """Dessine un bloc dans la palette. Retourne sa hauteur."""
        c = self.canvas_palette
        largeur = 245
        hauteur = 36 if defbloc.forme != "cblock" else 60

        if defbloc.forme == "chapeau":
            # Bloc chapeau : arrondi en haut
            self._dessiner_chapeau(c, x, y, largeur, hauteur, defbloc.couleur)
        elif defbloc.forme == "reporter":
            # Reporter : arrondi (ovale)
            self._dessiner_reporter(c, x, y, largeur, hauteur - 6,
                                     defbloc.couleur)
        elif defbloc.forme == "cblock":
            # C-block : avec bras qui englobe
            self._dessiner_cblock(c, x, y, largeur, hauteur, defbloc.couleur)
        else:  # stack
            self._dessiner_stack(c, x, y, largeur, hauteur, defbloc.couleur)

        # Label
        texte = self._formater_label(defbloc.label, defbloc.inputs, palette=True)
        c.create_text(x + 12, y + (18 if defbloc.forme == "cblock"
                                   else hauteur // 2),
                       text=texte, fill="white",
                       font=("Segoe UI", 9, "bold"),
                       anchor="w")

        return hauteur

    def _dessiner_stack(self, canvas, x, y, w, h, couleur):
        """Bloc empilable classique avec bosses en haut/bas."""
        # Corps principal
        canvas.create_rectangle(x, y + 4, x + w, y + h - 4,
                                 fill=couleur, outline="", width=0)
        # Bosse du haut (pour connexion)
        canvas.create_polygon(
            x + 12, y + 4, x + 20, y, x + 32, y, x + 40, y + 4,
            fill=couleur, outline=""
        )
        # Encoche du bas
        canvas.create_polygon(
            x + 12, y + h - 4, x + 20, y + h, x + 32, y + h,
            x + 40, y + h - 4,
            fill=couleur, outline=""
        )
        # Coins arrondis (approximation)
        canvas.create_oval(x - 2, y + 4, x + 4, y + h - 4,
                            fill=couleur, outline="")
        canvas.create_oval(x + w - 4, y + 4, x + w + 2, y + h - 4,
                            fill=couleur, outline="")

    def _dessiner_chapeau(self, canvas, x, y, w, h, couleur):
        """Bloc chapeau : arrondi en haut, encoche en bas."""
        # Corps
        canvas.create_rectangle(x, y + 8, x + w, y + h - 4,
                                 fill=couleur, outline="")
        # Sommet arrondi (arc)
        canvas.create_oval(x, y, x + w, y + 24,
                            fill=couleur, outline="")
        # Encoche du bas
        canvas.create_polygon(
            x + 12, y + h - 4, x + 20, y + h, x + 32, y + h,
            x + 40, y + h - 4,
            fill=couleur, outline=""
        )

    def _dessiner_reporter(self, canvas, x, y, w, h, couleur):
        """Reporter : ovale pour valeur retournée."""
        canvas.create_oval(x, y, x + w, y + h,
                            fill=couleur, outline="")

    def _dessiner_cblock(self, canvas, x, y, w, h, couleur):
        """C-block : bloc avec bras englobant en-dessous."""
        # Corps du haut
        canvas.create_rectangle(x, y + 4, x + w, y + 32,
                                 fill=couleur, outline="")
        # Bosse du haut
        canvas.create_polygon(
            x + 12, y + 4, x + 20, y, x + 32, y, x + 40, y + 4,
            fill=couleur, outline=""
        )
        # Bras vertical à gauche
        canvas.create_rectangle(x, y + 32, x + 18, y + h - 4,
                                 fill=couleur, outline="")
        # Barre du bas
        canvas.create_rectangle(x, y + h - 12, x + w, y + h - 4,
                                 fill=couleur, outline="")
        # Encoche du bas
        canvas.create_polygon(
            x + 12, y + h - 4, x + 20, y + h, x + 32, y + h,
            x + 40, y + h - 4,
            fill=couleur, outline=""
        )
        # Encoche intérieure (pour empiler dedans)
        canvas.create_polygon(
            x + 24, y + 32, x + 32, y + 36, x + 44, y + 36, x + 52, y + 32,
            fill=Couleurs.BG_PANEL, outline=""
        )

    def _formater_label(self, label: str, inputs: list,
                         palette: bool = False) -> str:
        """Remplace {0}, {1} par des placeholders visuels."""
        placeholders = ["⬤", "⬤", "⬤"] if palette else ["_", "_", "_"]
        for i in range(len(inputs)):
            label = label.replace(f"{{{i}}}", placeholders[i])
        return label

    def _clic_palette(self, event):
        """Clic sur la palette : trouve le bloc et l'ajoute au canvas."""
        for y1, y2, defbloc in self.zones_palette:
            if y1 <= event.y <= y2:
                self._creer_bloc(defbloc)
                break

    # ─────────────────────────────────────────────────────────────
    # Espace de travail (centre)
    # ─────────────────────────────────────────────────────────────

    def _creer_espace_travail(self, parent):
        """Zone centrale où on assemble les blocs."""
        et_frame = tk.Frame(parent, bg=Couleurs.BG_EDITOR)
        et_frame.pack(side="left", fill="both", expand=True)

        # Header
        header = tk.Frame(et_frame, bg=Couleurs.BG_EDITOR, height=px(36))
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(header, text="▤ Espace de travail",
                 bg=Couleurs.BG_EDITOR, fg=Couleurs.TEXT_MAIN,
                 font=("Segoe UI", 10, "bold")
                 ).pack(side="left", padx=12, pady=8)

        self.label_stats = tk.Label(
            header, text="0 blocs",
            bg=Couleurs.BG_EDITOR, fg=Couleurs.PRIMARY,
            font=("Consolas", 9)
        )
        self.label_stats.pack(side="right", padx=12, pady=8)

        tk.Frame(et_frame, bg=Couleurs.BORDER, height=1).pack(fill="x")

        # Canvas espace de travail (défile : un programme transcrit peut
        # être plus grand que l'écran)
        cadre = tk.Frame(et_frame, bg=Couleurs.BG_EDITOR)
        cadre.pack(fill="both", expand=True)
        self.canvas_travail = Canevas(
            cadre, bg="#f0efff",
            highlightthickness=0
        )
        barre_v = tk.Scrollbar(cadre, orient="vertical",
                               command=self.canvas_travail.yview)
        barre_h = tk.Scrollbar(cadre, orient="horizontal",
                               command=self.canvas_travail.xview)
        self.canvas_travail.configure(yscrollcommand=barre_v.set,
                                      xscrollcommand=barre_h.set)
        barre_v.pack(side="right", fill="y")
        barre_h.pack(side="bottom", fill="x")
        self.canvas_travail.pack(fill="both", expand=True)

        # Motif à points
        self._dessiner_fond_pointille()

        # Bindings
        # (coordonnées de la souris + décalage de défilement)
        for seq, gestion in (("<Button-1>", self._clic_travail),
                             ("<B1-Motion>", self._drag_travail),
                             ("<ButtonRelease-1>", self._release_travail),
                             ("<Button-3>", self._clic_droit_travail)):
            self.canvas_travail.bind(seq, self._avec_defilement(gestion))

    def _avec_defilement(self, gestion):
        from . import echelle

        def f(ev):
            c = self.canvas_travail
            ev.x += c.canvasx(0) / echelle.ECHELLE
            ev.y += c.canvasy(0) / echelle.ECHELLE
            return gestion(ev)
        return f

    def _dessiner_fond_pointille(self):
        """Motif à points pour visualiser la grille de snap."""
        for x in range(0, 900, 20):
            for y in range(0, 700, 20):
                self.canvas_travail.create_oval(
                    x - 1, y - 1, x + 1, y + 1,
                    fill="#c8c6df", outline="",
                    tags="fond"
                )

    def _creer_bloc(self, defbloc: DefinitionBloc):
        """Crée une instance de bloc au centre du canvas travail."""
        self.compteur_id += 1

        # Valeurs par défaut des inputs
        valeurs = []
        for type_input in defbloc.inputs:
            if type_input == "nombre":
                valeurs.append("0")
            elif type_input == "texte":
                valeurs.append({("pour", 0): "i", ("pour_pas", 0): "i",
                                ("fonction", 0): "ma_fonction",
                                ("quand_front", 1): "ma_fonction",
                                ("definir_variable", 0): "x"}
                               .get((defbloc.id, len(valeurs)), ""))
            elif type_input == "condition":
                valeurs.append("vrai")
            elif type_input == "expression":
                valeurs.append({"afficher": '"Bonjour"',
                                "appeler": "ma_fonction()",
                                "code": "# ma ligne"}.get(defbloc.id, "0"))

        bloc = BlocInstance(
            id=self.compteur_id,
            definition=defbloc,
            x=100 + (self.compteur_id % 5) * 30,
            y=100 + (self.compteur_id % 5) * 40,
            valeurs_inputs=valeurs
        )
        bloc.hauteur = 72 if defbloc.forme == "cblock" else 40
        self._ajuster_largeur(bloc)
        self.blocs.append(bloc)
        self._redessiner_travail()
        self._maj_stats()
        self._maj_code()

    def _ajuster_largeur(self, bloc: BlocInstance):
        """Largeur du bloc = largeur du texte + marges (min 160 px)."""
        if not hasattr(self, "_police_bloc"):
            self._police_bloc = tkfont.Font(family="Segoe UI", size=10,
                                            weight="bold")
        texte = self._formater_label_avec_valeurs(
            bloc.definition.label, bloc.valeurs_inputs)
        bloc.largeur = max(160, self._police_bloc.measure(texte) + 30)

    def _aimanter(self, bloc: BlocInstance):
        """Colle le bloc sous le bloc le plus proche (tolérance 25 px).

        Sous un c-block, un décalage à droite place le bloc DANS le bras.
        """
        if bloc.definition.forme in ("chapeau", "reporter"):
            return
        meilleur, dist_min = None, 26
        for autre in self.blocs:
            if autre is bloc or autre.definition.forme == "reporter":
                continue
            bas = autre.y + (36 if autre.definition.forme == "cblock"
                             else autre.hauteur)
            d = abs(bloc.y - bas) + abs(bloc.x - autre.x) * 0.3
            if abs(bloc.y - bas) < 26 and abs(bloc.x - autre.x) < 60 \
                    and d < dist_min:
                meilleur, dist_min = autre, d
        if meilleur:
            if meilleur.definition.forme == "cblock" and \
                    bloc.x > meilleur.x + 10:
                bloc.x, bloc.y = meilleur.x + 20, meilleur.y + 36
            else:
                bloc.x = meilleur.x
                bloc.y = meilleur.y + (36 if meilleur.definition.forme ==
                                       "cblock" else meilleur.hauteur)

    def _zone_defilement(self):
        boite = self.canvas_travail.bbox("all")
        if boite:
            self.canvas_travail.configure(scrollregion=(
                0, 0, max(boite[2] + 60, 400), max(boite[3] + 60, 300)))

    def _redessiner_travail(self):
        """Redessine tous les blocs sur le canvas."""
        # Effacer sauf le fond
        self.canvas_travail.delete("bloc")

        # Les c-blocks s'étirent pour englober leurs enfants (du bas vers
        # le haut, pour que les c-blocks imbriqués soient calculés d'abord)
        for cb in sorted((b for b in self.blocs
                          if b.definition.forme == "cblock"),
                         key=lambda b: -b.y):
            y_courant = cb.y + 36
            while True:
                enfant = next((b for b in self.blocs
                               if b is not cb and abs(b.y - y_courant) <= 4
                               and ((cb.x + 10 < b.x <= cb.x + 40) or
                                    (b.definition.forme == "sinon" and
                                     abs(b.x - cb.x) <= 5))), None)
                if enfant is None:
                    break
                y_courant = enfant.y + enfant.hauteur
            cb.hauteur = max(72, y_courant - cb.y + 20)

        for bloc in self.blocs:
            self._dessiner_bloc_instance(bloc)
        self._zone_defilement()

    def _dessiner_bloc_instance(self, bloc: BlocInstance):
        """Dessine un bloc dans l'espace de travail."""
        c = self.canvas_travail
        defbloc = bloc.definition
        x, y = bloc.x, bloc.y
        w = bloc.largeur
        h = bloc.hauteur
        couleur = defbloc.couleur

        tag = f"bloc_{bloc.id} bloc"

        if defbloc.forme == "chapeau":
            c.create_oval(x, y, x + w, y + 24, fill=couleur, outline="", tags=tag)
            c.create_rectangle(x, y + 8, x + w, y + h - 4,
                                fill=couleur, outline="", tags=tag)
            # Encoche du bas
            c.create_polygon(
                x + 12, y + h - 4, x + 20, y + h, x + 32, y + h,
                x + 40, y + h - 4,
                fill=couleur, outline="", tags=tag
            )
        elif defbloc.forme == "reporter":
            c.create_oval(x, y, x + w, y + h - 6,
                           fill=couleur, outline="", tags=tag)
        elif defbloc.forme == "cblock":
            # Corps du haut
            c.create_rectangle(x, y + 4, x + w, y + 32,
                                fill=couleur, outline="", tags=tag)
            # Bosse
            c.create_polygon(
                x + 12, y + 4, x + 20, y, x + 32, y, x + 40, y + 4,
                fill=couleur, outline="", tags=tag
            )
            # Bras
            c.create_rectangle(x, y + 32, x + 18, y + h - 4,
                                fill=couleur, outline="", tags=tag)
            # Barre du bas
            c.create_rectangle(x, y + h - 12, x + w, y + h - 4,
                                fill=couleur, outline="", tags=tag)
            # Encoche du bas
            c.create_polygon(
                x + 12, y + h - 4, x + 20, y + h, x + 32, y + h,
                x + 40, y + h - 4,
                fill=couleur, outline="", tags=tag
            )
        elif defbloc.forme == "sinon":
            c.create_rectangle(x, y + 4, x + w, y + h - 8,
                                fill=couleur, outline="", tags=tag)
            c.create_rectangle(x, y, x + 18, y + h,
                                fill=couleur, outline="", tags=tag)
        else:  # stack
            c.create_rectangle(x, y + 4, x + w, y + h - 4,
                                fill=couleur, outline="", tags=tag)
            # Bosse haut
            c.create_polygon(
                x + 12, y + 4, x + 20, y, x + 32, y, x + 40, y + 4,
                fill=couleur, outline="", tags=tag
            )
            # Encoche bas
            c.create_polygon(
                x + 12, y + h - 4, x + 20, y + h, x + 32, y + h,
                x + 40, y + h - 4,
                fill=couleur, outline="", tags=tag
            )

        # Label
        texte = self._formater_label_avec_valeurs(defbloc.label,
                                                   bloc.valeurs_inputs)
        c.create_text(
            x + 12, y + (24 if defbloc.forme == "cblock" else h // 2),
            text=texte, fill="white",
            font=("Segoe UI", 10, "bold"),
            anchor="w", tags=tag
        )

        # Sélection
        if self.bloc_selectionne and self.bloc_selectionne.id == bloc.id:
            c.create_rectangle(
                x - 3, y - 3, x + w + 3, y + h + 3,
                outline=Couleurs.PRIMARY, width=2, dash=(4, 2),
                tags=tag
            )

    def _formater_label_avec_valeurs(self, label: str,
                                      valeurs: list) -> str:
        """Remplace {0}, {1} par les valeurs réelles."""
        for i, val in enumerate(valeurs):
            # valeur vide (fonction sans paramètre, « retourner ») : rien
            label = label.replace(f"{{{i}}}", f"[{val}]" if str(val) else "")
        return label.replace(" ()", "()").rstrip()

    def _clic_travail(self, event):
        """Clic sur l'espace de travail : sélectionner un bloc."""
        items = self.canvas_travail.find_overlapping(
            event.x, event.y, event.x, event.y
        )
        bloc_clique = None
        for item in items:
            tags = self.canvas_travail.gettags(item)
            for tag in tags:
                if tag.startswith("bloc_"):
                    bloc_id = int(tag.split("_")[1])
                    for b in self.blocs:
                        if b.id == bloc_id:
                            bloc_clique = b
                            break
                    break
            if bloc_clique:
                break

        if bloc_clique:
            self.bloc_selectionne = bloc_clique
            self.drag_data = {"bloc": bloc_clique,
                              "x": event.x, "y": event.y}
        else:
            self.bloc_selectionne = None

        self._redessiner_travail()

    def _drag_travail(self, event):
        """Drag d'un bloc."""
        b = self.drag_data.get("bloc")
        if b is None: return

        dx = event.x - self.drag_data["x"]
        dy = event.y - self.drag_data["y"]
        b.x = max(0, b.x + dx)
        b.y = max(0, b.y + dy)
        self.drag_data["x"] = event.x
        self.drag_data["y"] = event.y
        self._redessiner_travail()

    def _release_travail(self, event):
        """Fin de drag : snap sur grille."""
        b = self.drag_data.get("bloc")
        if b:
            # Aimantation vers un bloc voisin, sinon snap grille 20 px
            x0, y0 = b.x, b.y
            self._aimanter(b)
            if (b.x, b.y) == (x0, y0):
                b.x = round(b.x / 20) * 20
                b.y = round(b.y / 20) * 20
            self._redessiner_travail()
            self._maj_code()
        self.drag_data = {"bloc": None, "x": 0, "y": 0}

    def _clic_droit_travail(self, event):
        """Clic droit : menu contextuel pour éditer ou supprimer."""
        items = self.canvas_travail.find_overlapping(
            event.x, event.y, event.x, event.y
        )
        bloc_clique = None
        for item in items:
            tags = self.canvas_travail.gettags(item)
            for tag in tags:
                if tag.startswith("bloc_"):
                    bloc_id = int(tag.split("_")[1])
                    for b in self.blocs:
                        if b.id == bloc_id:
                            bloc_clique = b
                            break
                    break

        if bloc_clique:
            menu = tk.Menu(self.racine, tearoff=0,
                            bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MAIN,
                            activebackground=Couleurs.PRIMARY)
            if bloc_clique.definition.inputs:
                menu.add_command(
                    label="✏ Éditer les valeurs",
                    command=lambda: self._editer_valeurs(bloc_clique)
                )
            menu.add_command(
                label="✖ Supprimer",
                command=lambda: self._supprimer_bloc(bloc_clique)
            )
            menu.tk_popup(event.x_root, event.y_root)

    def _editer_valeurs(self, bloc: BlocInstance):
        """Petite fenêtre pour éditer les valeurs des inputs."""
        top = tk.Toplevel(self.racine)
        top.title("Éditer les valeurs")
        top.configure(bg=Couleurs.BG_PANEL)
        top.geometry("300x200")

        tk.Label(top, text=f"Bloc : {bloc.definition.label}",
                 bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MAIN,
                 font=("Segoe UI", 10, "bold")).pack(pady=10)

        variables = []
        for i, (type_input, valeur) in enumerate(
            zip(bloc.definition.inputs, bloc.valeurs_inputs)
        ):
            frame = tk.Frame(top, bg=Couleurs.BG_PANEL)
            frame.pack(fill="x", padx=20, pady=4)
            tk.Label(frame, text=f"Valeur {i+1} ({type_input}) :",
                     bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_DIM
                     ).pack(side="left")
            var = tk.StringVar(value=valeur)
            entry = tk.Entry(frame, textvariable=var,
                              bg=Couleurs.BG_EDITOR,
                              fg=Couleurs.TEXT_MAIN,
                              font=("Consolas", 10))
            entry.pack(side="right", fill="x", expand=True, padx=(6, 0))
            variables.append(var)

        def valider():
            bloc.valeurs_inputs = [v.get() for v in variables]
            self._ajuster_largeur(bloc)
            self._redessiner_travail()
            self._maj_code()
            top.destroy()

        tk.Button(top, text="✓ Valider",
                   bg=Couleurs.PRIMARY, fg="white",
                   font=("Segoe UI", 9, "bold"),
                   relief="flat", padx=20, pady=6,
                   command=valider).pack(pady=10)

    def _supprimer_bloc(self, bloc: BlocInstance):
        self.blocs.remove(bloc)
        if self.bloc_selectionne == bloc:
            self.bloc_selectionne = None
        self._redessiner_travail()
        self._maj_code()
        self._maj_stats()

    # ─────────────────────────────────────────────────────────────
    # Panneau code (à droite)
    # ─────────────────────────────────────────────────────────────

    def _creer_panneau_code(self, parent):
        """Panneau droit : code Français'Script généré."""
        panel = tk.Frame(parent, bg=Couleurs.BG_PANEL, width=px(320))
        panel.pack(side="right", fill="y")
        panel.pack_propagate(False)

        tk.Label(panel, text="✦ Code Français'Script",
                 bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MAIN,
                 font=("Segoe UI", 10, "bold"),
                 anchor="w").pack(fill="x", padx=14, pady=(12, 8))

        tk.Frame(panel, bg=Couleurs.BORDER, height=1).pack(fill="x")

        code_frame = tk.Frame(panel, bg=Couleurs.BG_EDITOR)
        code_frame.pack(fill="both", expand=True, padx=8, pady=8)

        self.txt_code = tk.Text(
            code_frame, bd=0, padx=12, pady=8,
            bg=Couleurs.BG_EDITOR, fg=Couleurs.TEXT_MAIN,
            font=("Consolas", 10), wrap="word"
        )
        self.txt_code.pack(fill="both", expand=True)

        # Tags coloration
        self.txt_code.tag_config("kw", foreground="#c084fc",
                                  font=("Consolas", 10, "bold"))
        self.txt_code.tag_config("str", foreground="#fbbf24")
        self.txt_code.tag_config("num", foreground="#34d399")
        self.txt_code.tag_config("com", foreground="#6b7280",
                                  font=("Consolas", 10, "italic"))
        self.txt_code.tag_config("fn", foreground="#60a5fa")
        self.txt_code.tag_config("native", foreground="#22d3ee")

        self._maj_code()

    def _instancier(self, bloc: BlocInstance) -> str:
        t = bloc.definition.code_template
        for i, val in enumerate(bloc.valeurs_inputs):
            t = t.replace(f"{{{i}}}", str(val))
        return t.rstrip()          # « retourner » sans valeur

    def _attribuer_blocs(self):
        """Associe chaque bloc au chapeau situé juste au-dessus de lui.

        Retourne ({id_chapeau: [blocs triés par y]}, [orphelins]).
        """
        chapeaux = [b for b in self.blocs if b.definition.forme == "chapeau"]
        groupes = {c.id: [] for c in chapeaux}
        orphelins = []
        for b in self.blocs:
            if b.definition.forme == "chapeau":
                continue
            candidats = [c for c in chapeaux
                         if c.y < b.y and c.x - 20 <= b.x <= c.x + 600]
            if b.definition.forme == "reporter" or not candidats:
                orphelins.append(b)
                continue
            # la colonne du bloc (chapeau le plus à droite à sa gauche),
            # puis, dans cette colonne, le chapeau juste au-dessus
            colonne = max(c.x for c in candidats if c.x <= b.x + 20) \
                if any(c.x <= b.x + 20 for c in candidats) else \
                min(c.x for c in candidats)
            candidats = [c for c in candidats if abs(c.x - colonne) <= 5]
            proprio = max(candidats, key=lambda c: c.y)  # le plus proche
            groupes[proprio.id].append(b)
        for liste in groupes.values():
            liste.sort(key=lambda b: (b.y, b.x))
        return chapeaux, groupes, orphelins

    def generer_code(self) -> str:
        """Code FS complet ; l'imbrication suit le décalage horizontal.

        « Sinon » se place à la hauteur (x) de son « si », qu'il ne ferme
        pas ; « Début du programme » écrit ses blocs au niveau zéro."""
        code = f"#cible {getattr(self, 'cible', 'ESP32-DevKit')}\n\n"
        if not self.blocs:
            return code + "# Ajoute des blocs pour créer ton programme !\n"

        chapeaux, groupes, orphelins = self._attribuer_blocs()
        # le début du programme (constantes) passe toujours en premier
        # puis colonne par colonne, de haut en bas (sens de lecture)
        ordre = sorted(chapeaux, key=lambda c: (c.definition.id != "programme",
                                                c.x, c.y))
        for chapeau in ordre:
            niveau0 = chapeau.definition.id == "programme"
            base = 0 if niveau0 else 1
            if not niveau0:
                code += self._instancier(chapeau) + "\n"
            ouverts = []  # pile des c-blocks ouverts
            for b in groupes[chapeau.id]:
                if b.definition.forme == "sinon":
                    # ferme ce qui est plus à droite que le « si »
                    while ouverts and ouverts[-1].x > b.x + 5:
                        ouverts.pop()
                        code += "    " * (len(ouverts) + base) + "fin\n"
                    code += "    " * (len(ouverts) - 1 + base) + "sinon\n"
                    continue
                # Fermer les c-blocks dont on est sorti (x revenu à gauche)
                while ouverts and b.x <= ouverts[-1].x + 5:
                    ouverts.pop()
                    code += "    " * (len(ouverts) + base) + "fin\n"
                code += "    " * (len(ouverts) + base) + self._instancier(b) \
                    + "\n"
                if b.definition.forme == "cblock":
                    ouverts.append(b)
            while ouverts:
                ouverts.pop()
                code += "    " * (len(ouverts) + base) + "fin\n"
            code += "\n" if niveau0 else "fin\n\n"

        if orphelins:
            code += "# Blocs orphelins (à rattacher à un événement) :\n"
            for b in orphelins:
                code += f"# {self._instancier(b)}\n"
        return code

    def charger_code(self, code: str):
        """Transcrit un programme en blocs (remplace l'espace de travail).
        Renvoie la liste des avertissements."""
        from .blocs_transcription import transcrire
        t = transcrire(code)                  # ValueError si erreur
        par_id = {d.id: d for d in CATALOGUE}
        self.blocs = []
        self.cible = t.cible
        x_col, y, largeur_col = 40, 30, 0
        for g in t.groupes:
            if y > 1100:                      # nouvelle colonne
                x_col += largeur_col + 70
                y, largeur_col = 30, 0
            chapeau = self._poser(par_id[g.chapeau.ident], g.chapeau.valeurs,
                                  x_col, y)
            largeur_col = max(largeur_col, chapeau.largeur)
            y += chapeau.hauteur
            ouverts = []                      # (niveau, bloc c)
            for b in g.blocs:
                sinon = b.ident == "sinon"
                while ouverts and (ouverts[-1][0] > b.niveau or (
                        ouverts[-1][0] == b.niveau and not sinon)):
                    _, c = ouverts.pop()
                    c.hauteur = y + 20 - c.y
                    y += 20
                inst = self._poser(par_id[b.ident], b.valeurs,
                                   x_col + 20 * b.niveau, y)
                largeur_col = max(largeur_col, inst.x - x_col + inst.largeur)
                if inst.definition.forme == "cblock":
                    ouverts.append((b.niveau, inst))
                    y += 36
                else:
                    y += inst.hauteur
            while ouverts:
                _, c = ouverts.pop()
                c.hauteur = y + 20 - c.y
                y += 20
            y += 40
        self._redessiner_travail()
        self._maj_stats()
        self._maj_code()
        return t.avertissements

    def _poser(self, definition, valeurs, x, y):
        self.compteur_id += 1
        bloc = BlocInstance(id=self.compteur_id, definition=definition,
                            x=x, y=y, valeurs_inputs=list(valeurs))
        bloc.hauteur = 72 if definition.forme == "cblock" else 40
        self._ajuster_largeur(bloc)
        self.blocs.append(bloc)
        return bloc

    def _maj_code(self):
        """Régénère le code FS et met à jour le panneau."""
        code = self.generer_code()

        self.txt_code.config(state="normal")
        self.txt_code.delete("1.0", "end")
        self.txt_code.insert("1.0", code)
        self._colorer_code()
        self.txt_code.config(state="disabled")

        if self.on_code_change:
            self.on_code_change(code)

    def _colorer_code(self):
        MOTS_CLES = {"fonction", "fin", "si", "alors", "sinon",
                     "tantque", "faire", "pour", "de", "à"}
        NATIVES = {"afficher", "attendre", "configurer_pin",
                    "allumer_pin", "eteindre_pin", "basculer_pin",
                    "lire_pin", "lire_adc"}

        contenu = self.txt_code.get("1.0", "end")
        for i, ligne in enumerate(contenu.split("\n"), 1):
            pos = 0
            while pos < len(ligne):
                if ligne[pos] == "#":
                    self.txt_code.tag_add("com",
                                          f"{i}.{pos}", f"{i}.end")
                    break
                elif ligne[pos] == '"':
                    debut = pos
                    pos += 1
                    while pos < len(ligne) and ligne[pos] != '"':
                        pos += 1
                    pos = min(pos + 1, len(ligne))
                    self.txt_code.tag_add("str",
                                          f"{i}.{debut}", f"{i}.{pos}")
                elif ligne[pos].isdigit():
                    debut = pos
                    while pos < len(ligne) and ligne[pos].isdigit():
                        pos += 1
                    self.txt_code.tag_add("num",
                                          f"{i}.{debut}", f"{i}.{pos}")
                elif ligne[pos].isalpha() or ligne[pos] == "_":
                    debut = pos
                    while pos < len(ligne) and (
                        ligne[pos].isalnum() or ligne[pos] == "_"
                    ):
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

    def _maj_stats(self):
        self.label_stats.config(text=f"{len(self.blocs)} bloc(s)")

    def lancer(self):
        if self.autonome:
            self.racine.mainloop()


def main():
    vue = VueBlocs()
    vue.lancer()


if __name__ == "__main__":
    main()
