"""
Français'Script — Designer d'écran tactile (ESP32 JC3248W535, LVGL 9)
=======================================================================

On place les widgets à la souris sur l'écran 320 × 480 ; le code
Français'Script est généré en direct.

Le rendu n'est PAS un dessin approximatif : à chaque modification, le
code généré est compilé en MicroPython puis exécuté par le simulateur
LVGL de F6 (mode statique). Ce que montre le Designer est donc, par
construction, ce que montrera F6 — et ce qu'exécutera la carte.
"""
from __future__ import annotations

import re
import tkinter as tk
import tkinter.font as tkfont
from dataclasses import dataclass, field
from typing import Callable, Optional

from .designer_modele import DEBUT, FIN, integrer_bloc, fonctions_du_code
from .simulateur_ecran import Simulateur, LARGEUR, HAUTEUR
from .echelle import Canevas, px, police_px

FOND = "#1a1830"
PANNEAU = "#232041"
PANNEAU_2 = "#2a2649"
EDITEUR = "#1e1b35"
BORD = "#3d3760"
TEXTE = "#e8e5f5"
PALE = "#a8a3c8"
DISCRET = "#6d6890"
VIOLET = "#a78bfa"
ROSE = "#f472b6"
CIBLE = "ESP32-JC3248W535"

# genre : (symbole, libellé, description, propriétés par défaut)
PALETTE = [
    ("etiquette", "¶", "Étiquette", "Texte fixe ou mis à jour",
     {"texte": "Texte", "taille": 16}),
    ("bouton", "●", "Bouton", "Déclenche une action",
     {"texte": "GO", "largeur": 120, "hauteur": 48, "action": True}),
    ("slider", "↔", "Curseur", "Choisir une valeur",
     {"mini": 0, "maxi": 100, "valeur": 50, "largeur": 220,
      "action": True}),
    ("switch", "◐", "Interrupteur", "Marche / arrêt",
     {"etat": False, "action": True}),
    ("jauge", "◎", "Jauge", "Affiche une valeur en arc",
     {"mini": 0, "maxi": 100, "valeur": 40, "taille": 140}),
    ("barre", "▭", "Barre", "Niveau horizontal",
     {"mini": 0, "maxi": 100, "valeur": 40, "largeur": 220}),
    ("voyant", "✦", "Voyant", "Témoin lumineux",
     {"couleur": "#ff3030", "allume": True}),
    ("carte", "▢", "Carte", "Panneau de fond",
     {"largeur": 300, "hauteur": 120, "couleur": "#24243a"}),
]
INFO = {g: (sym, lib, desc, props) for g, sym, lib, desc, props in PALETTE}

# Arguments de chaque fonction, dans l'ordre, avec les défauts EXACTS du
# runtime ESP32 (backend_esp32 : _fs_etiquette…) : un argument omis, relu
# puis réécrit, ne change rien.
_XY = [("x", "entier", 10), ("y", "entier", 10)]
_XY20 = [("x", "entier", 20), ("y", "entier", 20)]
CATALOGUE_ECRAN = {
    "etiquette": ("creer_etiquette", [("texte", "texte", "")] + _XY +
                  [("taille", "entier", 14)], None),
    "bouton": ("creer_bouton", [("texte", "texte", "OK"),
                                ("action", "action", None)] + _XY +
               [("largeur", "entier", 0), ("hauteur", "entier", 48)],
               "au_clic_"),
    "slider": ("creer_slider", [("mini", "entier", 0), ("maxi", "entier", 100),
                                ("valeur", "entier", 50)] + _XY20 +
               [("largeur", "entier", 200), ("action", "action", None)],
               "au_changement_"),
    "switch": ("creer_switch", [("etat", "bool", False)] + _XY20 +
               [("action", "action", None)], "au_bascule_"),
    "jauge": ("creer_jauge", [("mini", "entier", 0), ("maxi", "entier", 100),
                              ("valeur", "entier", 0)] + _XY20 +
              [("taille", "entier", 140)], None),
    "barre": ("creer_barre", [("mini", "entier", 0), ("maxi", "entier", 100),
                              ("valeur", "entier", 0)] + _XY20 +
              [("largeur", "entier", 200)], None),
    "voyant": ("creer_voyant", [("couleur", "texte", "#ff3030")] + _XY20 +
               [("allume", "bool", True)], None),
    "carte": ("creer_carte", [("x", "entier", 10), ("y", "entier", 10),
                              ("largeur", "entier", 300),
                              ("hauteur", "entier", 120),
                              ("couleur", "texte", "#24243a")], None),
}
PAR_FONCTION_ECRAN = {f: g for g, (f, _, _) in CATALOGUE_ECRAN.items()}
PAR_FONCTION_ECRAN.update({"creer_bouton_tactile": "bouton",   # anciens noms
                           "creer_slider_tactile": "slider"})


@dataclass
class WidgetEcran:
    genre: str
    nom: str
    x: int
    y: int
    props: dict = field(default_factory=dict)


def _texte(v) -> str:
    return str(v).replace('"', "'")


def _vf(v) -> str:
    return "vrai" if v else "faux"


class DesignerEcran:
    def __init__(self, parent=None,
                 on_code_change: Optional[Callable[[str], None]] = None,
                 on_aller_au_code: Optional[Callable] = None):
        if parent is None:
            self.racine = tk.Tk()
            from .echelle import initialiser
            initialiser(self.racine)
            self.racine.title("Français'Script — Designer d'écran JC3248W535")
            self.racine.configure(bg=FOND)
            self.autonome = True
        else:
            self.racine = parent
            self.autonome = False
        self.on_code_change = on_code_change
        self.on_aller_au_code = on_aller_au_code
        from .designer_modele import Lecture
        self.code = f"#cible {CIBLE}\n"
        self.lecture = Lecture(None, "vide")
        self.conservees = []
        self.erreur = None
        self.widgets: list = []
        self.fond = "#101018"
        self.selection: Optional[WidgetEcran] = None
        self.compteurs = {}
        self.sim = Simulateur(sortie=lambda m: None)
        self.glisse = None
        self._construire_ui()
        self.mettre_a_jour(ecrire=False)      # s'ouvrir n'écrit rien

    # ═════════════════════════════════════════════════════════════
    # INTERFACE
    # ═════════════════════════════════════════════════════════════

    def _construire_ui(self):
        tout = tk.Frame(self.racine, bg=FOND)
        tout.pack(fill="both", expand=True)

        # Palette
        palette = tk.Frame(tout, bg=PANNEAU, width=px(190))
        palette.pack(side="left", fill="y")
        palette.pack_propagate(False)
        tk.Label(palette, text="WIDGETS DE L'ÉCRAN", bg=PANNEAU, fg=ROSE,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=12,
                                                    pady=(12, 2))
        tk.Label(palette, text="Clique pour ajouter,\npuis glisse sur l'écran.",
                 bg=PANNEAU, fg=DISCRET, font=("Segoe UI", 8),
                 justify="left").pack(anchor="w", padx=12, pady=(0, 6))
        for genre, sym, lib, desc, _ in PALETTE:
            ligne = tk.Frame(palette, bg=PANNEAU, cursor="hand2")
            ligne.pack(fill="x", padx=6, pady=1)
            a = tk.Label(ligne, text=sym, bg=PANNEAU, fg=VIOLET, width=2,
                         font=("Segoe UI", 13))
            a.pack(side="left", padx=(4, 6))
            t = tk.Frame(ligne, bg=PANNEAU)
            t.pack(side="left", fill="x")
            b = tk.Label(t, text=lib, bg=PANNEAU, fg=TEXTE, anchor="w",
                         font=("Segoe UI", 9, "bold"))
            b.pack(fill="x")
            c = tk.Label(t, text=desc, bg=PANNEAU, fg=DISCRET, anchor="w",
                         font=("Segoe UI", 7))
            c.pack(fill="x")
            for w in (ligne, a, t, b, c):
                w.bind("<Button-1>", lambda e, g=genre: self.ajouter(g))

        # Écran
        centre = tk.Frame(tout, bg=EDITEUR)
        centre.pack(side="left", fill="both", expand=True)
        entete = tk.Frame(centre, bg=EDITEUR)
        entete.pack(fill="x", padx=12, pady=(10, 4))
        tk.Label(entete, text="Fond de l'écran", bg=EDITEUR, fg=PALE,
                 font=("Segoe UI", 9)).pack(side="left")
        self.var_fond = tk.StringVar(value=self.fond)
        e = tk.Entry(entete, textvariable=self.var_fond, width=9,
                     bg=PANNEAU_2, fg=TEXTE, insertbackground=TEXTE,
                     font=("Consolas", 9), relief="flat")
        e.pack(side="left", padx=6)
        self.var_fond.trace_add("write", lambda *a: self._fond_change())
        self.lbl_etat = tk.Label(entete, text="", bg=EDITEUR, fg=PALE,
                                 font=("Consolas", 8))
        self.lbl_etat.pack(side="right")
        cadre = tk.Frame(centre, bg="#0b0b10", padx=14, pady=18)
        cadre.pack(pady=6)
        self.canvas = Canevas(cadre, width=LARGEUR, height=HAUTEUR,
                                highlightthickness=0, bg=self.fond)
        self.canvas.pack()
        tk.Label(cadre, text="JC3248W535 · 320 × 480", bg="#0b0b10",
                 fg=DISCRET, font=("Segoe UI", 8)).pack(pady=(6, 0))
        self.canvas.bind("<ButtonPress-1>", self._appui)
        self.canvas.bind("<B1-Motion>", self._glisser)
        self.canvas.bind("<ButtonRelease-1>", self._relacher)
        self.polices = {t: tkfont.Font(family="Segoe UI", size=police_px(t))
                        for t in (12, 14, 16)}

        # Propriétés + code
        droite = tk.Frame(tout, bg=PANNEAU, width=px(330))
        droite.pack(side="left", fill="y")
        droite.pack_propagate(False)
        tk.Label(droite, text="PROPRIÉTÉS", bg=PANNEAU, fg=ROSE,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=12,
                                                    pady=(12, 2))
        self.cadre_props = tk.Frame(droite, bg=PANNEAU)
        self.cadre_props.pack(fill="x", padx=12)
        boutons = tk.Frame(droite, bg=PANNEAU)
        boutons.pack(fill="x", padx=12, pady=6)
        style = dict(relief="flat", bd=0, pady=4, font=("Segoe UI", 9))
        tk.Button(boutons, text="✖ Supprimer", bg="#ef4444", fg="white",
                  command=self.supprimer, **style
                  ).pack(side="left", expand=True, fill="x", padx=(0, 4))
        tk.Button(boutons, text="⇧ Devant", bg=PANNEAU_2, fg=TEXTE,
                  command=self.devant, **style
                  ).pack(side="left", expand=True, fill="x")
        tk.Label(droite, text="CODE FRANÇAIS'SCRIPT GÉNÉRÉ", bg=PANNEAU,
                 fg=ROSE, font=("Segoe UI", 8, "bold")
                 ).pack(anchor="w", padx=12, pady=(8, 2))
        self.txt_code = tk.Text(droite, bg=EDITEUR, fg=TEXTE, bd=0,
                                font=("Consolas", 8), wrap="none")
        self.txt_code.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        for tag, coul in (("kw", "#c084fc"), ("str", "#fbbf24"),
                          ("num", "#34d399"), ("com", "#6b7280"),
                          ("nat", "#22d3ee")):
            self.txt_code.tag_config(tag, foreground=coul)
        self._afficher_props()

    # ═════════════════════════════════════════════════════════════
    # MODÈLE
    # ═════════════════════════════════════════════════════════════

    def _nom_libre(self, genre):
        base = {"slider": "curseur", "switch": "inter"}.get(genre, genre)
        pris = {w.nom for w in self.widgets}
        while True:
            self.compteurs[base] = self.compteurs.get(base, 0) + 1
            nom = f"{base}_{self.compteurs[base]}"
            if nom not in pris:
                return nom

    def ajouter(self, genre, x=None, y=None):
        props = dict(INFO[genre][3])
        if y is None:
            # sous le widget le plus bas (retour en haut si l'écran est plein)
            bas = max([self._boite(w)[1] + self._boite(w)[3]
                       for w in self.widgets if w.genre != "carte"] + [0])
            y = bas + 12 if bas + 12 < HAUTEUR - 60 else 20
        w = WidgetEcran(genre, self._nom_libre(genre),
                        20 if x is None else x, y, props)
        prefixe = CATALOGUE_ECRAN[genre][2]
        w.props["action"] = f"{prefixe}{w.nom}" if props.get("action") \
            else None
        if not prefixe:
            w.props.pop("action", None)
        if genre == "carte":
            self.widgets.insert(0, w)       # les cartes restent au fond
        else:
            self.widgets.append(w)
        self.selection = w
        self.mettre_a_jour()
        return w

    def supprimer(self):
        if self.selection in self.widgets:
            self.widgets.remove(self.selection)
            self.selection = None
            self.mettre_a_jour()

    def devant(self):
        if self.selection in self.widgets:
            self.widgets.remove(self.selection)
            self.widgets.append(self.selection)
            self.mettre_a_jour()

    def _fond_change(self):
        v = self.var_fond.get().strip()
        if v == self.fond:
            return                    # pas un changement (ex. à la lecture)
        if re.fullmatch(r"#[0-9A-Fa-f]{6}", v):
            self.fond = v
            self.mettre_a_jour()

    # ═════════════════════════════════════════════════════════════
    # GÉNÉRATION DU CODE
    # ═════════════════════════════════════════════════════════════

    def _ligne(self, w: WidgetEcran) -> str:
        """creer_…(…) ; seuls les derniers arguments absents sont omis."""
        from .designer_modele import litteral
        fonction, args, _ = CATALOGUE_ECRAN[w.genre]
        valeurs = []
        for cle, sorte, defaut in args:
            v = getattr(w, cle) if cle in ("x", "y") else \
                w.props.get(cle, defaut)
            valeurs.append(v if sorte == "action" and v else
                           None if sorte == "action" or v is None
                           else litteral(v))
        while valeurs and valeurs[-1] is None:
            valeurs.pop()
        return f"{fonction}({', '.join(v if v is not None else 'rien' for v in valeurs)})"

    def _bloc(self, avec_conservees=True) -> str:
        from .designer_modele import litteral
        lignes = [DEBUT, "# (réécrit par le Designer d'écran ; le reste du "
                         "programme n'est jamais modifié)",
                  "fonction creer_interface()",
                  f"    creer_ecran({litteral(self.fond)})"]
        for w in self.widgets:
            lignes.append(f"    {w.nom} = {self._ligne(w)}")
        if avec_conservees:
            lignes += ["    " + l.strip() for l in self.conservees]
        lignes += ["fin", FIN]
        return "\n".join(lignes)

    def _actions(self):
        """(fonction, widget) des actions utilisées."""
        return [(w.props["action"], w) for w in self.widgets
                if w.props.get("action")]

    @staticmethod
    def _corps_action(nom, w):
        if w.genre == "bouton":
            return f'    afficher("{w.nom} appuyé")'
        return f'    afficher("{w.nom} = " + lire_valeur({w.nom}))'

    def _fonctions_manquantes(self, code) -> str:
        existantes = fonctions_du_code(code)
        ajouts = []
        for nom, w in self._actions():
            if nom not in existantes:
                ajouts.append(f"fonction {nom}()\n"
                              f"{self._corps_action(nom, w)}\nfin")
                existantes.add(nom)
        if re.search(r"\brien\b", self._bloc()) and "rien" not in existantes:
            ajouts.append("fonction rien()\nfin")
        if ajouts:
            code = code.rstrip("\n") + "\n\n" + "\n\n".join(ajouts) + "\n"
        return code

    def generer_code(self) -> str:
        """Programme autonome servant à l'aperçu : l'interface seule."""
        code = (f"#cible {CIBLE}\n\n{self._bloc(avec_conservees=False)}\n\n"
                "fonction au_demarrage()\n    creer_interface()\nfin\n")
        return self._fonctions_manquantes(code)

    # ═════════════════════════════════════════════════════════════
    # ALLER-RETOUR AVEC LE PROGRAMME DE L'ÉDITEUR
    # ═════════════════════════════════════════════════════════════

    def charger_code(self, code: str):
        """Lit l'écran d'un programme ; renvoie une erreur ou None."""
        from .designer_modele import (analyser_bloc, valeur_litterale,
                                      NonLitteral)
        from .noyau.arbre import Identifiant
        widgets, fond = [], ["#101018"]
        anonymes = [0]

        def traiter(nom, a):
            if a.nom == "creer_ecran" and nom is None:
                vals = [valeur_litterale(x) for x in a.arguments]
                if vals:
                    fond[0] = str(vals[0])
                return True
            genre = PAR_FONCTION_ECRAN.get(a.nom)
            if genre is None:
                return False
            _, args, _ = CATALOGUE_ECRAN[genre]
            if len(a.arguments) > len(args):
                return False
            props = {cle: defaut for cle, sorte, defaut in args}
            for (cle, sorte, defaut), arg in zip(args, a.arguments):
                if sorte == "action":
                    if not isinstance(arg, Identifiant):
                        raise NonLitteral()
                    props[cle] = None if arg.nom == "rien" else arg.nom
                else:
                    props[cle] = valeur_litterale(arg)
            if nom is None:
                anonymes[0] += 1
                nom = f"{genre}_s{anonymes[0]}"
            x, y = props.pop("x"), props.pop("y")
            widgets.append(WidgetEcran(genre, nom, x, y, props))
            return True
        try:
            lecture = analyser_bloc(code, traiter, "creer_ecran")
        except ValueError as e:
            self.erreur = str(e)
            self.lbl_etat.configure(
                text=f"✗ {e}"[:70] + " — le Designer ne modifiera pas ce "
                     "programme", fg="#ef4444")
            return str(e)
        self.erreur = None
        self.code, self.lecture = code, lecture
        self.widgets, self.fond = widgets, fond[0]
        self.conservees = list(lecture.conservees)
        self.selection = None
        self.var_fond.set(self.fond)
        self.mettre_a_jour(ecrire=False)
        return None

    def _code_modifie(self):
        """Réécrit le bloc Interface du programme, et rien d'autre."""
        if getattr(self, "erreur", None):
            return
        from .designer_modele import analyser_bloc
        code = integrer_bloc(self.code, self._bloc(), self.lecture)
        code = self._fonctions_manquantes(code)
        if code != self.code:
            self.code = code
            self.lecture = analyser_bloc(code, lambda n, a: True,
                                         "creer_ecran")
            if self.on_code_change:
                self.on_code_change(code)

    # ═════════════════════════════════════════════════════════════
    # RENDU (par le simulateur LVGL de F6)
    # ═════════════════════════════════════════════════════════════

    def mettre_a_jour(self, code_seul=False, ecrire=True):
        from .noyau.parseur import parser
        from .noyau.cible import obtenir_cible
        from .backends.backend_base import obtenir_backend
        code = self.generer_code()
        erreur = None
        try:
            res = obtenir_backend(obtenir_cible(CIBLE)).compiler(parser(code))
            if not res.succes:
                erreur = res.erreurs[0]
            else:
                erreur = self.sim.construire(res.code_source)
        except Exception as ex:                  # nom de variable invalide…
            erreur = f"{type(ex).__name__} : {ex}"
        self.lbl_etat.configure(
            text="✗ " + erreur[:60] if erreur else
            f"{len(self.widgets)} widget(s) · compilé ✓",
            fg="#ef4444" if erreur else "#10b981")
        self.sim.dessiner_sur(self.canvas, self.polices)
        self._dessiner_selection()
        if ecrire and not erreur:
            self._code_modifie()
        self._afficher_code(self.code)
        if not code_seul:
            self._afficher_props()

    def _boite(self, w: WidgetEcran):
        i = self.widgets.index(w)
        enfants = self.sim.ecran.enfants
        if i < len(enfants):
            return self.sim.boite(enfants[i])
        return (w.x, w.y, 40, 20)

    def _dessiner_selection(self):
        self.canvas.delete("selection")
        if self.selection in self.widgets:
            x, y, l, h = self._boite(self.selection)
            self.canvas.create_rectangle(x - 3, y - 3, x + l + 3, y + h + 3,
                                         outline=VIOLET, dash=(4, 2),
                                         width=2, tags="selection")
            self.canvas.create_text(x, y - 6, anchor="sw",
                                    text=self.selection.nom, fill=VIOLET,
                                    font=("Consolas", 8), tags="selection")

    def _afficher_code(self, code):
        t = self.txt_code
        t.configure(state="normal")
        t.delete("1.0", "end")
        t.insert("1.0", code)
        motifs = [("com", r"#.*$"), ("str", r'"[^"]*"'),
                  ("num", r"\b\d+\b"),
                  ("kw", r"\b(fonction|fin|vrai|faux)\b"),
                  ("nat", r"\b(creer_\w+|afficher|lire_valeur)\b")]
        for n, ligne in enumerate(code.splitlines(), 1):
            for tag, motif in motifs:
                for m in re.finditer(motif, ligne):
                    t.tag_add(tag, f"{n}.{m.start()}", f"{n}.{m.end()}")
        t.configure(state="disabled")

    # ═════════════════════════════════════════════════════════════
    # SOURIS
    # ═════════════════════════════════════════════════════════════

    def _sous(self, x, y):
        for w in reversed(self.widgets):          # le plus au-dessus
            bx, by, l, h = self._boite(w)
            if bx - 4 <= x <= bx + l + 4 and by - 4 <= y <= by + h + 4:
                return w
        return None

    def _appui(self, ev):
        w = self._sous(ev.x, ev.y)
        self.selection = w
        self.glisse = (ev.x - w.x, ev.y - w.y) if w else None
        self._dessiner_selection()
        self._afficher_props()

    def _glisser(self, ev):
        if not (self.glisse and self.selection):
            return
        dx, dy = self.glisse
        w = self.selection
        w.x = max(0, min(LARGEUR - 10, round((ev.x - dx) / 2) * 2))
        w.y = max(0, min(HAUTEUR - 10, round((ev.y - dy) / 2) * 2))
        self.mettre_a_jour(code_seul=True)

    def _relacher(self, ev):
        if self.glisse:
            self.glisse = None
            self._afficher_props()

    # ═════════════════════════════════════════════════════════════
    # PROPRIÉTÉS
    # ═════════════════════════════════════════════════════════════

    def _afficher_props(self):
        for enfant in self.cadre_props.winfo_children():
            enfant.destroy()
        w = self.selection
        if w is None:
            tk.Label(self.cadre_props, text="Aucun widget sélectionné.\n"
                     "Clique un widget de la palette,\npuis sur l'écran pour "
                     "le déplacer.", bg=PANNEAU, fg=DISCRET, justify="left",
                     font=("Segoe UI", 9)).pack(anchor="w", pady=4)
            return
        sym, lib, _, _ = INFO[w.genre]
        tk.Label(self.cadre_props, text=f"{sym} {lib}", bg=PANNEAU,
                 fg=VIOLET, font=("Segoe UI", 10, "bold")
                 ).pack(anchor="w", pady=(0, 4))
        self._champ("nom", "Nom (variable)", w.nom, texte=True, attr=True)
        self._champ("x", "Position x", w.x, attr=True)
        self._champ("y", "Position y", w.y, attr=True)
        libelles = {"texte": "Texte", "taille": "Taille",
                    "largeur": "Largeur", "hauteur": "Hauteur",
                    "mini": "Minimum", "maxi": "Maximum", "valeur": "Valeur",
                    "couleur": "Couleur #RRGGBB"}
        for cle, lib in libelles.items():
            if cle in w.props:
                self._champ(cle, lib + (" (12, 14, 16)" if cle == "taille" and
                                        w.genre == "etiquette" else ""),
                            w.props[cle], texte=cle in ("texte", "couleur"))
        for cle, lib in (("etat", "Allumé au départ"),
                         ("allume", "Allumé au départ")):
            if cle in w.props:
                var = tk.BooleanVar(value=bool(w.props[cle]))
                tk.Checkbutton(self.cadre_props, text=lib, variable=var,
                               bg=PANNEAU, fg=TEXTE, selectcolor=EDITEUR,
                               activebackground=PANNEAU,
                               command=lambda c=cle, v=var: self._maj(
                                   c, v.get())).pack(anchor="w")
        if CATALOGUE_ECRAN[w.genre][2]:
            self._champ("action", "Fonction d'action",
                        w.props.get("action") or "", texte=True)
            tk.Button(self.cadre_props, text="✎ Écrire le code de l'action",
                      bg="#10b981", fg="white", relief="flat", bd=0, pady=4,
                      command=self.aller_au_code).pack(fill="x", pady=(4, 0))

    def _champ(self, cle, libelle, valeur, texte=False, attr=False):
        ligne = tk.Frame(self.cadre_props, bg=PANNEAU)
        ligne.pack(fill="x", pady=1)
        tk.Label(ligne, text=libelle, bg=PANNEAU, fg=PALE, width=18,
                 anchor="w", font=("Segoe UI", 8)).pack(side="left")
        var = tk.StringVar(value=str(valeur))
        tk.Entry(ligne, textvariable=var, bg=EDITEUR, fg=TEXTE, width=14,
                 insertbackground=TEXTE, relief="flat",
                 font=("Consolas", 9)).pack(side="left")
        var.trace_add("write", lambda *a: self._maj(cle, var.get(), texte,
                                                    attr))

    def _maj(self, cle, valeur, texte=True, attr=False):
        w = self.selection
        if w is None:
            return
        if cle == "nom":
            if not re.fullmatch(r"[A-Za-z_]\w*", valeur):
                return                            # nom invalide : ignoré
            w.nom = valeur
        elif cle in ("x", "y") or not texte and not isinstance(valeur, bool):
            try:
                v = int(valeur)
            except (TypeError, ValueError):
                return
            if cle in ("x", "y"):
                setattr(w, cle, v)
            else:
                w.props[cle] = v
        elif cle == "couleur" and not re.fullmatch(r"#[0-9A-Fa-f]{6}",
                                                   str(valeur)):
            return
        elif cle == "action":
            v = str(valeur).strip()
            if v and not re.fullmatch(r"[A-Za-z_]\w*", v):
                return
            w.props["action"] = v or None
        else:
            w.props[cle] = valeur
        self.mettre_a_jour(code_seul=True)

    def aller_au_code(self):
        """Ouvre l'éditeur dans la fonction d'action du widget choisi."""
        w = self.selection
        prefixe = CATALOGUE_ECRAN[w.genre][2] if w else None
        if w is None or not prefixe:
            return
        if not w.props.get("action"):
            w.props["action"] = f"{prefixe}{w.nom}"
            self.mettre_a_jour()
        if self.on_aller_au_code:
            self.on_aller_au_code(w.props["action"], self.code)

    def lancer(self):
        if self.autonome:
            self.racine.mainloop()


def main():
    DesignerEcran().lancer()


if __name__ == "__main__":
    main()
