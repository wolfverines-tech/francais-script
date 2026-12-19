"""
Français'Script 10 — IDE Graphique Tkinter
=============================================

Interface principale de développement pour Français'Script 10.

Suit les mockups validés :
- Barre de titre avec sélecteur de cible (PC/ESP32/PIC)
- Barre d'outils avec Compiler/Flasher
- Sidebar gauche avec explorateur de projets
- Zone d'édition centrale avec coloration syntaxique
- Panneau droit avec aide contextuelle
- Barre d'état violette
"""
from __future__ import annotations

import json
import re
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext, font
from pathlib import Path
from typing import Optional

# Imports Français'Script
from .noyau.parseur import parser, ErreurLexicale, ErreurSyntaxique
from .noyau.validation import valider
from .noyau.cible import (
    lister_cibles, obtenir_cible, cibles_par_famille, Famille, CIBLES
)
from .backends.backend_base import obtenir_backend
from .designer_pc import DesignerPC
from .vue_blocs import VueBlocs
from .vue_cablage import VueCablage
from .wizard_nouveau_projet import WizardNouveauProjet
from . import chemins
from .echelle import Canevas, px, police_px


# ═════════════════════════════════════════════════════════════════════
# THÈME COULEURS (comme les mockups)
# ═════════════════════════════════════════════════════════════════════

class Couleurs:
    """Palette de couleurs violet/indigo du thème FS."""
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

    # Coloration syntaxique
    SYN_KW = "#c084fc"       # violet - mots-clés
    SYN_STR = "#fbbf24"      # jaune - chaînes
    SYN_NUM = "#34d399"      # vert - nombres
    SYN_COM = "#6b7280"      # gris - commentaires
    SYN_FN = "#60a5fa"       # bleu - fonctions
    SYN_DIR = "#f472b6"      # rose - directives
    SYN_NATIVE = "#22d3ee"   # cyan - natives


# ═════════════════════════════════════════════════════════════════════
# COLORATION SYNTAXIQUE
# ═════════════════════════════════════════════════════════════════════

MOTS_CLES = {
    "fonction", "fin", "si", "alors", "sinon", "tantque", "faire",
    "pour", "de", "à", "pas", "retourner", "vrai", "faux",
    "et", "ou", "non", "tant_que", "selon", "cas", "autrement",
    "variable", "retourne"
}

DIRECTIVES = {"#cible", "#horloge", "#alim"}

FONCTIONS_NATIVES = {
    "afficher", "attendre", "demander",
    "configurer_pin", "allumer_pin", "eteindre_pin",
    "lire_pin", "basculer_pin", "lire_adc",
    "configurer_pwm", "regler_pwm",
    "UART_envoyer", "UART_lire",
    "EEPROM_ecrire", "EEPROM_lire",
    "WiFi_connecter", "WiFi_adresse_ip",
    "OSC_envoyer", "OSC_recevoir", "recevoir_valeur", "lire_message",
    "aleatoire", "abs", "min", "max", "carre", "racine", "puissance",
    "creer_bouton", "creer_etiquette", "creer_slider",
    "creer_case_a_cocher", "creer_champ_texte",
}


def appliquer_coloration(text: tk.Text):
    """Applique la coloration syntaxique sur un widget Text."""
    # Reset tous les tags
    for tag in ["kw", "str", "num", "com", "fn", "dir", "native"]:
        text.tag_remove(tag, "1.0", "end")

    # Configurer les tags
    text.tag_config("kw", foreground=Couleurs.SYN_KW, font=("Consolas", 11, "bold"))
    text.tag_config("str", foreground=Couleurs.SYN_STR)
    text.tag_config("num", foreground=Couleurs.SYN_NUM)
    text.tag_config("com", foreground=Couleurs.SYN_COM, font=("Consolas", 11, "italic"))
    text.tag_config("fn", foreground=Couleurs.SYN_FN)
    text.tag_config("dir", foreground=Couleurs.SYN_DIR, font=("Consolas", 11, "bold"))
    text.tag_config("native", foreground=Couleurs.SYN_NATIVE)

    contenu = text.get("1.0", "end")
    lignes = contenu.split("\n")

    for numero, ligne in enumerate(lignes, start=1):
        pos = 0
        while pos < len(ligne):
            # Commentaire jusqu'à fin de ligne (mais pas les directives)
            if ligne[pos:pos+1] == "#" and not any(
                ligne[pos:].startswith(d) for d in DIRECTIVES
            ):
                debut = f"{numero}.{pos}"
                text.tag_add("com", debut, f"{numero}.end")
                break

            # Directive
            for directive in DIRECTIVES:
                if ligne[pos:].startswith(directive):
                    debut = f"{numero}.{pos}"
                    fin = f"{numero}.{pos + len(directive)}"
                    text.tag_add("dir", debut, fin)
                    pos += len(directive)
                    break
            else:
                # Chaîne
                if ligne[pos] == '"':
                    debut = f"{numero}.{pos}"
                    pos += 1
                    while pos < len(ligne) and ligne[pos] != '"':
                        if ligne[pos] == "\\":
                            pos += 2
                        else:
                            pos += 1
                    pos = min(pos + 1, len(ligne))
                    text.tag_add("str", debut, f"{numero}.{pos}")

                # Nombre
                elif ligne[pos].isdigit():
                    debut = f"{numero}.{pos}"
                    while pos < len(ligne) and (
                        ligne[pos].isdigit() or ligne[pos] in "._"
                    ):
                        pos += 1
                    text.tag_add("num", debut, f"{numero}.{pos}")

                # Identifiant / mot-clé / fonction native
                elif ligne[pos].isalpha() or ligne[pos] == "_":
                    debut_i = pos
                    while pos < len(ligne) and (
                        ligne[pos].isalnum() or ligne[pos] == "_"
                    ):
                        pos += 1
                    mot = ligne[debut_i:pos]
                    debut = f"{numero}.{debut_i}"
                    fin = f"{numero}.{pos}"
                    if mot in MOTS_CLES:
                        text.tag_add("kw", debut, fin)
                    elif mot in FONCTIONS_NATIVES:
                        text.tag_add("native", debut, fin)
                    elif pos < len(ligne) and ligne[pos] == "(":
                        text.tag_add("fn", debut, fin)

                else:
                    pos += 1


# ═════════════════════════════════════════════════════════════════════
# IDE PRINCIPALE
# ═════════════════════════════════════════════════════════════════════



class InfoBulle:
    """Étiquette flottante affichée quand la souris s'attarde sur un
    widget. Sert à expliquer un bouton ou une option."""

    def __init__(self, widget, texte: str, delai_ms: int = 500):
        self.widget = widget
        self.texte = texte
        self.delai_ms = delai_ms
        self.fenetre = None
        self._after_id = None
        widget.bind("<Enter>", self._entre)
        widget.bind("<Leave>", self._sort)
        widget.bind("<ButtonPress>", self._sort)

    def _entre(self, _):
        self._annuler()
        self._after_id = self.widget.after(self.delai_ms, self._afficher)

    def _sort(self, _=None):
        self._annuler()
        self._masquer()

    def _annuler(self):
        if self._after_id is not None:
            self.widget.after_cancel(self._after_id)
            self._after_id = None

    def _afficher(self):
        if self.fenetre is not None:
            return
        x = self.widget.winfo_rootx() + 8
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.fenetre = tk.Toplevel(self.widget)
        self.fenetre.overrideredirect(True)
        try:
            self.fenetre.attributes("-topmost", True)
        except tk.TclError:
            pass
        self.fenetre.configure(bg="#0f0e1e")
        tk.Label(self.fenetre, text=self.texte, bg="#0f0e1e", fg="#e8e5f5",
                 font=("Segoe UI", 9), justify="left",
                 bd=1, relief="solid", padx=8, pady=5).pack()
        self.fenetre.geometry(f"+{x}+{y}")

    def _masquer(self):
        if self.fenetre is not None:
            self.fenetre.destroy()
            self.fenetre = None

class IDEFrancaisScript:
    """Fenêtre principale de l'IDE."""

    def __init__(self):
        self.racine = tk.Tk()
        self.racine.title("Français'Script 10")
        from .echelle import initialiser
        f = initialiser(self.racine)            # écrans 150 %, 200 %…
        larg = min(px(1400), self.racine.winfo_screenwidth() - 40)
        haut = min(px(900), self.racine.winfo_screenheight() - 80)
        self.racine.geometry(f"{larg}x{haut}")
        self.racine.configure(bg=Couleurs.BG_APP)
        self.racine.minsize(min(px(1100), larg), min(px(700), haut))
        try:
            if chemins.fichier_icone().exists():
                self.racine.iconbitmap(default=str(chemins.fichier_icone()))
        except tk.TclError:
            pass  # .ico non géré (Linux) : icône par défaut
        self.racine.report_callback_exception = self._erreur_interne

        # État
        self.fichier_actuel: Optional[Path] = None
        self.cible_actuelle = tk.StringVar(value="PC")
        self.modele_actuel = tk.StringVar(value="PC")
        self.projet_modifie = False

        # Modes visuels (créés à la première ouverture)
        self.mode_actif = "editeur"
        self.var_alim_pickit = tk.BooleanVar(value=False)
        self.frames_modes = {}
        self.vues_modes = {}
        self.code_visuel = {}      # dernier code produit par Designer/Blocs
        self.boutons_modes = {}

        # Construction de l'UI
        self._creer_style()
        self._creer_titlebar()
        self._creer_toolbar()
        self._creer_layout_principal()
        self._creer_statusbar()

        # Raccourcis clavier
        self._configurer_raccourcis()

        # Ouvrir un template au démarrage (sans l'assistant)
        self._nouveau_rapide()

    def _creer_style(self):
        """Configure le style ttk pour matcher le thème."""
        style = ttk.Style()
        style.theme_use("clam")

        style.configure("TFrame", background=Couleurs.BG_APP)
        style.configure("Panel.TFrame", background=Couleurs.BG_PANEL)
        style.configure("Editor.TFrame", background=Couleurs.BG_EDITOR)

        style.configure("Title.TLabel",
                        background=Couleurs.BG_PANEL,
                        foreground=Couleurs.TEXT_MAIN,
                        font=("Segoe UI", 10, "bold"))

        style.configure("Dim.TLabel",
                        background=Couleurs.BG_PANEL,
                        foreground=Couleurs.TEXT_DIM,
                        font=("Segoe UI", 9))

        # Combobox de cible
        style.configure("Cible.TCombobox",
                        fieldbackground=Couleurs.BG_PANEL,
                        background=Couleurs.BG_PANEL,
                        foreground=Couleurs.TEXT_MAIN,
                        arrowcolor=Couleurs.TEXT_DIM)

    # ─────────────────────────────────────────────────────────────
    # Interface Français'Script 10 : une barre de menus, une barre d'outils
    # en trois groupes (fichier | programme | carte), les modes en colonne,
    # les exemples rangés par carte, les messages sous le code.
    # ─────────────────────────────────────────────────────────────

    FAMILLES_UI = [
        # code, icône, nom, description, familles du catalogue
        ("PC", "⌨", "Ordinateur", "Programmes et fenêtres sur ce PC", ("pc",)),
        ("ESP32", "≋", "ESP32", "Cartes WiFi / Bluetooth, écran tactile", ("esp32",)),
        ("RP2", "◈", "Raspberry Pi Pico", "Pico, Pico W, Pico 2", ("rp2",)),
        ("MICROBIT", "●", "micro:bit", "Carte éducative : matrice de LED, boutons", ("microbit",)),
        ("PIC", "▦", "PIC", "Microcontrôleurs 16F et 12F (programmateur PICkit 3)", ("pic16", "pic12")),
        ("PICAXE", "◆", "PICAXE", "Puces M2 programmées en BASIC", ("picaxe",)),
        ("LINUX", "▣", "Carte Linux", "Raspberry Pi, Orange Pi : Python et connecteur 40 broches", ("linux",)),
    ]

    def _famille_ui(self, cible) -> str:
        for code, _i, _n, _d, fams in self.FAMILLES_UI:
            if cible and cible.famille.value in fams:
                return code
        return "PC"

    def _modeles_famille(self, code: str) -> list:
        for c, _i, _n, _d, fams in self.FAMILLES_UI:
            if c == code:
                return [x.nom for x in lister_cibles() if x.famille.value in fams]
        return []

    # ── barre de menus ───────────────────────────────────────────────
    def _creer_titlebar(self):
        """Barre de menus classique (remplace les anciens faux menus)."""
        couleurs = dict(bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MAIN,
                        activebackground=Couleurs.PRIMARY_DARK, activeforeground="white",
                        tearoff=0)
        barre = tk.Menu(self.racine, **{k: v for k, v in couleurs.items() if k != "tearoff"})
        self.racine.config(menu=barre)

        m = tk.Menu(barre, **couleurs)
        m.add_command(label="Nouveau projet…", accelerator="Ctrl+N", command=self._nouveau_projet)
        m.add_command(label="Nouveau fichier vide", command=lambda: self._confirmer_abandon() and self._nouveau_rapide())
        m.add_command(label="Ouvrir…", accelerator="Ctrl+O", command=self._ouvrir_projet)
        self.menu_exemples = tk.Menu(m, **couleurs)
        m.add_cascade(label="Exemples", menu=self.menu_exemples)
        m.add_separator()
        m.add_command(label="Enregistrer", accelerator="Ctrl+S", command=self._sauvegarder)
        m.add_command(label="Enregistrer sous…", command=self._sauvegarder_sous)
        m.add_separator()
        m.add_command(label="Ouvrir le dossier des projets", command=self._ouvrir_dossier_projets)
        m.add_command(label="Ouvrir les fichiers .fsp avec Français'Script", command=self._associer_fsp)
        m.add_separator()
        m.add_command(label="Quitter", command=self._quitter)
        barre.add_cascade(label="Fichier", menu=m)

        m = tk.Menu(barre, **couleurs)
        m.add_command(label="Annuler", accelerator="Ctrl+Z", command=lambda: self._edition("<<Undo>>"))
        m.add_command(label="Rétablir", accelerator="Ctrl+Y", command=lambda: self._edition("<<Redo>>"))
        m.add_separator()
        m.add_command(label="Couper", accelerator="Ctrl+X", command=lambda: self._edition("<<Cut>>"))
        m.add_command(label="Copier", accelerator="Ctrl+C", command=lambda: self._edition("<<Copy>>"))
        m.add_command(label="Coller", accelerator="Ctrl+V", command=lambda: self._edition("<<Paste>>"))
        m.add_command(label="Tout sélectionner", accelerator="Ctrl+A", command=lambda: self._edition("<<SelectAll>>"))
        barre.add_cascade(label="Édition", menu=m)

        m = tk.Menu(barre, **couleurs)
        m.add_command(label="Choisir la carte…", command=self._choisir_carte)
        m.add_separator()
        for code, icone, nom, _d, _f in self.FAMILLES_UI:
            sous = tk.Menu(m, **couleurs)
            for modele in self._modeles_famille(code):
                sous.add_radiobutton(label=modele, variable=self.modele_actuel, value=modele,
                                     command=lambda mm=modele: self._appliquer_carte(mm))
            m.add_cascade(label=f"{icone}  {nom}", menu=sous)
        m.add_separator()
        m.add_command(label="ESP32 / Pico : choisir le port…", command=lambda: self._choisir_port_esp32(forcer=True))
        m.add_command(label="ESP32 / Pico : installer MicroPython…", command=self._dialogue_installer_micropython)
        m.add_checkbutton(label="PIC : alimenter le montage par le PICkit (5 V)", variable=self.var_alim_pickit)
        m.add_command(label="PIC : vérifier le programmateur PICkit 3", command=self._verifier_pickit)
        barre.add_cascade(label="Carte", menu=m)

        m = tk.Menu(barre, **couleurs)
        m.add_command(label="✔  Vérifier", accelerator="F5", command=self._compiler)
        m.add_command(label="▶  Simuler sans carte", accelerator="F6", command=self._apercu)
        m.add_command(label="⬆  Envoyer à la carte / Lancer", accelerator="F9", command=self._compiler_et_flasher)
        m.add_command(label="■  Arrêter", accelerator="Ctrl+F2", command=self._arreter_execution)
        barre.add_cascade(label="Programme", menu=m)

        m = tk.Menu(barre, **couleurs)
        self.var_mode_menu = tk.StringVar(value="editeur")
        for code, nom, raccourci in (("editeur", "Code", "Ctrl+1"), ("blocs", "Blocs", "Ctrl+2"),
                                     ("noeuds", "Nœuds", "Ctrl+5"),
                                     ("designer", "Dessin (fenêtre, écran ou montage)", "Ctrl+3"),
                                     ("cablage", "Câblage", "Ctrl+4")):
            m.add_radiobutton(label=nom, accelerator=raccourci, variable=self.var_mode_menu, value=code,
                              command=lambda c=code: self._changer_mode(c))
        m.add_separator()
        self.var_panneau_exemples = tk.BooleanVar(value=True)
        self.var_panneau_carte = tk.BooleanVar(value=True)
        m.add_checkbutton(label="Panneau des exemples", variable=self.var_panneau_exemples, command=self._maj_panneaux)
        m.add_checkbutton(label="Panneau de la carte", variable=self.var_panneau_carte, command=self._maj_panneaux)
        barre.add_cascade(label="Affichage", menu=m)

        m = tk.Menu(barre, **couleurs)
        m.add_command(label="✨  Assistant IA…", accelerator="Ctrl+I", command=self._ouvrir_assistant_ia)
        barre.add_cascade(label="Outils", menu=m)

        m = tk.Menu(barre, **couleurs)
        m.add_command(label="Mode d'emploi (PDF)", accelerator="F1", command=self._mode_emploi)
        m.add_command(label="Livre d'apprentissage (PDF)", command=self._livre)
        m.add_command(label="Nouveautés de la version 10", command=self._nouveautes)
        m.add_separator()
        m.add_command(label="À propos", command=self._a_propos)
        barre.add_cascade(label="Aide", menu=m)

        # compatibilité avec l'ancien code
        self.boutons_famille = {}
        self.famille_ui = "PC"

    def _edition(self, evenement):
        try:
            self.editeur.event_generate(evenement)
            self._on_editor_change()
        except tk.TclError:
            pass

    def _changer_famille(self, famille_code: str):
        """Choisit une famille (le premier modèle si le modèle actuel n'en fait pas partie)."""
        self.famille_ui = famille_code
        modeles = self._modeles_famille(famille_code)
        if modeles and self.modele_actuel.get() not in modeles:
            self.modele_actuel.set(modeles[0])

    def _changer_modele(self, event=None):
        self._maj_ressources()

    # ── barre d'outils ───────────────────────────────────────────────
    def _gros_bouton(self, parent, texte, commande, couleur=None, bulle=None, gras=True):
        fond = couleur or Couleurs.BG_PANEL_2
        b = tk.Button(parent, text=texte, command=commande,
                      bg=fond, fg="white" if couleur else Couleurs.TEXT_MAIN,
                      activebackground=Couleurs.BG_HOVER if not couleur else Couleurs.PRIMARY_DARK,
                      activeforeground="white", font=("Segoe UI", 10, "bold" if gras else "normal"),
                      relief="flat", padx=14, pady=6, bd=0, cursor="hand2")
        if bulle:
            InfoBulle(b, bulle)
        return b

    def _creer_toolbar(self):
        barre = tk.Frame(self.racine, bg=Couleurs.BG_PANEL, height=px(54))
        barre.pack(fill="x")
        barre.pack_propagate(False)

        tk.Label(barre, text="Français'Script", bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MAIN,
                 font=("Segoe UI", 13, "bold")).pack(side="left", padx=(14, 2))
        tk.Label(barre, text="v11.5", bg=Couleurs.BG_PANEL, fg=Couleurs.ACCENT,
                 font=("Segoe UI", 10, "bold")).pack(side="left", padx=(0, 14))

        def separateur():
            tk.Frame(barre, bg=Couleurs.BORDER, width=1).pack(side="left", fill="y", padx=10, pady=10)

        separateur()
        self._gros_bouton(barre, "✚ Nouveau", self._nouveau_projet, bulle="Nouveau projet guidé (Ctrl+N)", gras=False
                          ).pack(side="left", padx=2)
        self._gros_bouton(barre, "❐ Ouvrir", self._ouvrir_projet, bulle="Ouvrir un programme .fsp (Ctrl+O)", gras=False
                          ).pack(side="left", padx=2)
        self._gros_bouton(barre, "▣ Enregistrer", self._sauvegarder, bulle="Enregistrer le programme (Ctrl+S)", gras=False
                          ).pack(side="left", padx=2)
        separateur()
        self._gros_bouton(barre, "✔ Vérifier", self._compiler, Couleurs.PRIMARY_DARK,
                          "Vérifie le programme et prépare le fichier pour la carte (F5)").pack(side="left", padx=2)
        self.btn_simuler = self._gros_bouton(
            barre, "▶ Simuler", self._apercu, Couleurs.INFO,
            "Essayer le programme sans la carte (F6) :\n"
            "• PC → l'application s'ouvre dans une fenêtre\n"
            "• PIC, PICAXE → puce simulée : LED, boutons, potentiomètres\n"
            "• ESP32 / Pico / micro:bit → carte simulée")
        self.btn_simuler.pack(side="left", padx=2)
        self.btn_envoyer = self._gros_bouton(barre, "⬆ Envoyer à la carte", self._compiler_et_flasher, Couleurs.SUCCESS,
                                             "Vérifie puis envoie le programme dans la carte (F9)")
        self.btn_envoyer.pack(side="left", padx=2)
        self.btn_stop = tk.Button(barre, text="■ Arrêter", bg=Couleurs.BG_PANEL_2, fg=Couleurs.TEXT_DIM,
                                  font=("Segoe UI", 10, "bold"), relief="flat", padx=14, pady=6, bd=0,
                                  state="disabled", command=self._arreter_execution)
        self.btn_stop.pack(side="left", padx=2)
        InfoBulle(self.btn_stop, "Arrête le programme ou la simulation en cours (Ctrl+F2).\n"
                                 "Le bouton devient rouge quand quelque chose tourne.")

        self.btn_ia = self._gros_bouton(barre, "✨ Assistant", self._ouvrir_assistant_ia, "#7c3aed",
                                        "Décris ce que tu veux faire : l'IA propose du code (Ctrl+I)")
        self.btn_ia.pack(side="right", padx=(4, 12))
        self.btn_carte = tk.Button(barre, text="Carte", command=self._choisir_carte,
                                   bg=Couleurs.BG_PANEL_2, fg=Couleurs.TEXT_MAIN, activebackground=Couleurs.BG_HOVER,
                                   activeforeground="white", font=("Segoe UI", 10, "bold"), relief="flat",
                                   padx=14, pady=6, bd=0, cursor="hand2")
        self.btn_carte.pack(side="right", padx=4)
        InfoBulle(self.btn_carte, "La carte (ou la puce) pour laquelle tu programmes.\n"
                                  "Cliquer pour en changer : la ligne #cible du programme suit.")
        tk.Label(barre, text="Carte :", bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_DIM,
                 font=("Segoe UI", 9)).pack(side="right")
        # le nom du fichier est affiché dans l'en-tête de l'éditeur
        self.label_fichier = tk.Label(barre, bg=Couleurs.BG_PANEL)

    # ── zone centrale ────────────────────────────────────────────────
    def _creer_layout_principal(self):
        conteneur = tk.Frame(self.racine, bg=Couleurs.BG_APP)
        conteneur.pack(fill="both", expand=True)
        self._creer_rail_modes(conteneur)
        self.zone_centrale = tk.Frame(conteneur, bg=Couleurs.BG_APP)
        self.zone_centrale.pack(side="left", fill="both", expand=True)
        main = tk.Frame(self.zone_centrale, bg=Couleurs.BG_APP)
        main.pack(fill="both", expand=True)
        self.frame_editeur = main
        self._creer_sidebar_gauche(main)
        self._creer_panneau_droit(main)
        centre = tk.PanedWindow(main, orient="vertical", bg=Couleurs.BORDER, sashwidth=px(5),
                                bd=0, sashrelief="flat")
        centre.pack(side="left", fill="both", expand=True)
        haut = tk.Frame(centre, bg=Couleurs.BG_EDITOR)
        self._creer_editeur(haut)
        bas = tk.Frame(centre, bg=Couleurs.BG_PANEL)
        self._creer_console(bas)
        centre.add(haut, stretch="always", minsize=px(200))
        centre.add(bas, stretch="never", minsize=px(110), height=px(190))
        self.paned_centre = centre

    def _creer_rail_modes(self, parent):
        rail = tk.Frame(parent, bg=Couleurs.BG_PANEL, width=px(78))
        rail.pack(side="left", fill="y")
        rail.pack_propagate(False)
        tk.Frame(parent, bg=Couleurs.BORDER, width=1).pack(side="left", fill="y")
        self.boutons_modes = {}
        for code, icone, nom, bulle in (
                ("editeur", "✎", "Code", "Écrire le programme en texte (Ctrl+1)"),
                ("blocs", "▤", "Blocs", "Assembler le programme avec des blocs (Ctrl+2)"),
                ("noeuds", "⊶", "Nœuds", "Relier des nœuds par des fils, comme un schéma (Ctrl+5)"),
                ("designer", "✐", "Dessin", "Dessiner la fenêtre, l'écran ou le montage (Ctrl+3)"),
                ("cablage", "⚡", "Câblage", "Schéma de branchement et liste des composants (Ctrl+4)")):
            b = tk.Button(rail, text=f"{icone}\n{nom}", font=("Segoe UI", 9), relief="flat", bd=0,
                          padx=4, pady=8, cursor="hand2", justify="center", wraplength=px(70),
                          command=lambda c=code: self._changer_mode(c))
            b.pack(fill="x", padx=6, pady=(8, 0))
            InfoBulle(b, bulle)
            self.boutons_modes[code] = b
        self._maj_boutons_modes()

    def _creer_sidebar_gauche(self, parent):
        """Explorateur : le programme en cours et les exemples rangés par carte."""
        sidebar = tk.Frame(parent, bg=Couleurs.BG_PANEL, width=px(230))
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        self.sidebar = sidebar
        self._section_sidebar(sidebar, "MON PROGRAMME", "#f472b6")
        self.label_projet = tk.Label(sidebar, text="(nouveau)", bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MAIN,
                                     font=("Segoe UI", 10, "bold"), anchor="w")
        self.label_projet.pack(fill="x", padx=16, pady=(0, 6))
        self._section_sidebar(sidebar, "EXEMPLES (par carte)", "#f472b6")

        style = ttk.Style()
        style.configure("Exemples.Treeview", background=Couleurs.BG_PANEL, fieldbackground=Couleurs.BG_PANEL,
                        foreground=Couleurs.TEXT_MAIN, borderwidth=0, rowheight=px(22), font=("Segoe UI", 9))
        style.map("Exemples.Treeview", background=[("selected", Couleurs.PRIMARY_DARK)],
                  foreground=[("selected", "white")])
        style.layout("Exemples.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        cadre = tk.Frame(sidebar, bg=Couleurs.BG_PANEL)
        cadre.pack(fill="both", expand=True, padx=(6, 0), pady=(0, 8))
        self.arbre_exemples = ttk.Treeview(cadre, show="tree", style="Exemples.Treeview", selectmode="browse")
        defil = tk.Scrollbar(cadre, command=self.arbre_exemples.yview, bg=Couleurs.BG_PANEL,
                             troughcolor=Couleurs.BG_APP, width=px(10))
        self.arbre_exemples.configure(yscrollcommand=defil.set)
        defil.pack(side="right", fill="y")
        self.arbre_exemples.pack(side="left", fill="both", expand=True)
        self.arbre_exemples.bind("<<TreeviewSelect>>", self._exemple_choisi)
        self._chemins_exemples = {}
        self._remplir_exemples()

    def _exemples_par_famille(self) -> dict:
        groupes = {code: [] for code, *_ in self.FAMILLES_UI}
        dossier = chemins.dossier_exemples()
        if dossier.exists():
            for f in sorted(dossier.glob("*.fsp")):
                cible = None
                try:
                    for ligne in f.read_text(encoding="utf-8").splitlines():
                        if ligne.strip().startswith("#cible"):
                            parties = ligne.split()
                            cible = obtenir_cible(parties[1]) if len(parties) > 1 else None
                            break
                except OSError:
                    pass
                groupes[self._famille_ui(cible)].append(f)
        return groupes

    @staticmethod
    def _joli_nom(chemin: Path) -> str:
        n = chemin.stem.replace("_", " ")
        n = re.sub(r"^(picaxe|pico|pic)\s+", "", n)
        n = re.sub(r"\s+(\d+m2|pic\d+\w*|esp32|microbit|pc)$", "", n)
        return n[:1].upper() + n[1:]

    def _remplir_exemples(self):
        a = self.arbre_exemples
        a.delete(*a.get_children())
        self.menu_exemples.delete(0, "end")
        self._chemins_exemples = {}
        groupes = self._exemples_par_famille()
        for code, icone, nom, _d, _f in self.FAMILLES_UI:
            fichiers = groupes.get(code, [])
            if not fichiers:
                continue
            noeud = a.insert("", "end", text=f"{icone}  {nom}  ({len(fichiers)})", open=False)
            sous = tk.Menu(self.menu_exemples, tearoff=0, bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MAIN,
                           activebackground=Couleurs.PRIMARY_DARK, activeforeground="white")
            for f in fichiers:
                iid = a.insert(noeud, "end", text=f"   {self._joli_nom(f)}")
                self._chemins_exemples[iid] = f
                sous.add_command(label=self._joli_nom(f), command=lambda p=f: self._ouvrir_exemple(p))
            self.menu_exemples.add_cascade(label=f"{icone}  {nom}", menu=sous)

    def _exemple_choisi(self, event=None):
        sel = self.arbre_exemples.selection()
        if not sel:
            return
        iid = sel[0]
        if iid in self._chemins_exemples:
            self._ouvrir_exemple(self._chemins_exemples[iid])
        else:
            self.arbre_exemples.item(iid, open=not self.arbre_exemples.item(iid, "open"))
            self.arbre_exemples.selection_remove(iid)

    def _ouvrir_exemple(self, chemin: Path):
        if self._confirmer_abandon():
            self._changer_mode("editeur")
            self._ouvrir_fichier(chemin)

    def _section_sidebar(self, parent, titre, couleur):
        tk.Label(parent, text=titre, bg=parent.cget("bg"), fg=couleur,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=14, pady=(12, 4))

    def _maj_panneaux(self):
        """Affiche ou cache les panneaux latéraux (menu Affichage)."""
        if self.var_panneau_exemples.get():
            self.sidebar.pack(side="left", fill="y", before=self.paned_centre)
        else:
            self.sidebar.pack_forget()
        if self.var_panneau_carte.get():
            self.panneau_carte.pack(side="right", fill="y", before=self.paned_centre)
        else:
            self.panneau_carte.pack_forget()

    def _creer_editeur(self, parent):
        """Zone d'édition avec numéros de ligne."""
        editor_frame = tk.Frame(parent, bg=Couleurs.BG_EDITOR)
        editor_frame.pack(fill="both", expand=True)
        header = tk.Frame(editor_frame, bg=Couleurs.BG_EDITOR, height=px(32))
        header.pack(fill="x")
        header.pack_propagate(False)
        self.label_editor_titre = tk.Label(header, text="  ✎ (nouveau programme)", bg=Couleurs.BG_EDITOR,
                                           fg=Couleurs.TEXT_MAIN, font=("Segoe UI", 10, "bold"))
        self.label_editor_titre.pack(side="left", padx=8, pady=6)
        self.label_editor_info = tk.Label(header, text="0 lignes", bg=Couleurs.BG_EDITOR,
                                          fg=Couleurs.TEXT_MUTED, font=("Segoe UI", 9))
        self.label_editor_info.pack(side="right", padx=8, pady=6)
        tk.Frame(editor_frame, bg=Couleurs.BORDER, height=1).pack(fill="x")
        text_container = tk.Frame(editor_frame, bg=Couleurs.BG_EDITOR)
        text_container.pack(fill="both", expand=True)
        self.line_numbers = tk.Text(text_container, width=5, padx=8, pady=8, bd=0, bg=Couleurs.BG_PANEL,
                                    fg=Couleurs.TEXT_MUTED, font=("Consolas", 11), state="disabled")
        self.line_numbers.pack(side="left", fill="y")
        self.editeur = tk.Text(text_container, bd=0, padx=12, pady=8, bg=Couleurs.BG_EDITOR,
                               fg=Couleurs.TEXT_MAIN, font=("Consolas", 11), insertbackground=Couleurs.PRIMARY,
                               selectbackground=Couleurs.PRIMARY_DARK, selectforeground="white",
                               wrap="none", undo=True)
        self.editeur.pack(side="left", fill="both", expand=True)
        scroll = tk.Scrollbar(text_container, command=self._scroll_synced, bg=Couleurs.BG_PANEL,
                              troughcolor=Couleurs.BG_APP)
        scroll.pack(side="right", fill="y")
        self.editeur.config(yscrollcommand=self._on_editor_scroll)
        self.line_numbers.config(yscrollcommand=self._on_editor_scroll)
        self.scroll_bar = scroll
        self.editeur.bind("<KeyRelease>", self._on_editor_change)
        self.editeur.bind("<<Modified>>", self._on_modified)
        from .assistant_saisie import AssistantSaisie
        self.assistant = AssistantSaisie(self.editeur, cible_nom=self.modele_actuel.get)

    def _scroll_synced(self, *args):
        self.editeur.yview(*args)
        self.line_numbers.yview(*args)

    def _on_editor_scroll(self, *args):
        self.scroll_bar.set(*args)
        self.line_numbers.yview_moveto(args[0])

    def _on_editor_change(self, event=None):
        self._maj_numeros_ligne()
        appliquer_coloration(self.editeur)
        self._maj_info_editeur()
        # la ligne #cible commande la carte affichée
        cible = self._cible_du_code()
        if cible and cible.nom != self.modele_actuel.get():
            self.modele_actuel.set(cible.nom)
            self.famille_ui = self._famille_ui(cible)
            self._maj_ressources()

    def _on_modified(self, event=None):
        if self.editeur.edit_modified():
            self.projet_modifie = True
            self.editeur.edit_modified(False)
            self._maj_titre_fichier()

    def _maj_numeros_ligne(self):
        contenu = self.editeur.get("1.0", "end-1c")
        nb_lignes = contenu.count("\n") + 1
        self.line_numbers.config(state="normal")
        self.line_numbers.delete("1.0", "end")
        self.line_numbers.insert("1.0", "\n".join(str(i) for i in range(1, nb_lignes + 1)))
        self.line_numbers.config(state="disabled")

    def _maj_info_editeur(self):
        contenu = self.editeur.get("1.0", "end-1c")
        self.label_editor_info.config(text=f"{contenu.count(chr(10)) + 1} lignes · {len(contenu)} caractères")

    def _maj_titre_fichier(self):
        nom = self.fichier_actuel.name if self.fichier_actuel else "(nouveau programme)"
        etoile = "  •  modifié" if self.projet_modifie else ""
        self.label_editor_titre.config(text=f"  ✎ {nom}{etoile}")
        self.racine.title(f"{nom} — Français'Script 10")

    # ── messages et code produit (sous l'éditeur) ────────────────────
    def _creer_console(self, parent):
        onglets = tk.Frame(parent, bg=Couleurs.BG_PANEL, height=px(32))
        onglets.pack(fill="x")
        onglets.pack_propagate(False)
        self.onglets_bas = {}
        for code, nom in (("messages", "Messages"), ("code", "Code produit")):
            b = tk.Button(onglets, text=nom, font=("Segoe UI", 9, "bold"), relief="flat", bd=0, padx=12,
                          cursor="hand2", command=lambda c=code: self._onglet_bas(c))
            b.pack(side="left", padx=(8, 0), pady=4)
            self.onglets_bas[code] = b
        self.btn_copier_code = self._gros_bouton(onglets, "⧉ Copier", self._copier_code_produit, gras=False)
        self.btn_effacer = self._gros_bouton(onglets, "Effacer", self._log_effacer, gras=False)
        self.label_code_produit = tk.Label(onglets, text="", bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MUTED,
                                           font=("Segoe UI", 8))
        self.cadre_messages = tk.Frame(parent, bg=Couleurs.BG_PANEL)
        self.console = scrolledtext.ScrolledText(self.cadre_messages, bd=0, padx=10, pady=6, bg=Couleurs.BG_EDITOR,
                                                 fg=Couleurs.TEXT_MAIN, font=("Consolas", 10), wrap="word", height=6)
        self.console.pack(fill="both", expand=True)
        for tag, coul in (("ok", Couleurs.SUCCESS), ("err", Couleurs.DANGER), ("warn", Couleurs.ACCENT),
                          ("info", Couleurs.INFO)):
            self.console.tag_config(tag, foreground=coul)
        self.console.tag_config("titre", foreground=Couleurs.PRIMARY, font=("Consolas", 10, "bold"))
        self.cadre_code = tk.Frame(parent, bg=Couleurs.BG_PANEL)
        self.texte_code_produit = scrolledtext.ScrolledText(self.cadre_code, bd=0, padx=10, pady=6,
                                                            bg="#15132a", fg="#d1fae5", font=("Consolas", 10),
                                                            wrap="none", height=6)
        self.texte_code_produit.pack(fill="both", expand=True)
        self.texte_code_produit.insert("1.0", "Clique sur « ✔ Vérifier » : le code préparé pour la carte "
                                              "(Python, assembleur, BASIC…) s'affiche ici.")
        self.texte_code_produit.config(state="disabled")
        self._onglet_bas("messages")
        self._log_titre("Français'Script 10 prêt.")
        self._log("Choisis ta carte en haut à droite, puis écris ton programme ou ouvre un exemple.", "info")

    def _onglet_bas(self, code):
        self.onglet_bas_actif = code
        for c, b in self.onglets_bas.items():
            b.config(bg=Couleurs.PRIMARY_DARK if c == code else Couleurs.BG_PANEL_2,
                     fg="white" if c == code else Couleurs.TEXT_DIM)
        self.cadre_messages.pack_forget()
        self.cadre_code.pack_forget()
        self.btn_copier_code.pack_forget()
        self.btn_effacer.pack_forget()
        self.label_code_produit.pack_forget()
        if code == "messages":
            self.cadre_messages.pack(fill="both", expand=True)
            self.btn_effacer.pack(side="right", padx=8, pady=3)
        else:
            self.cadre_code.pack(fill="both", expand=True)
            self.btn_copier_code.pack(side="right", padx=8, pady=3)
            self.label_code_produit.pack(side="right", padx=8)

    def _montrer_code_produit(self, code: str, description: str):
        t = self.texte_code_produit
        t.config(state="normal")
        t.delete("1.0", "end")
        t.insert("1.0", code)
        t.config(state="disabled")
        self.label_code_produit.config(text=description)

    def _copier_code_produit(self):
        code = self.texte_code_produit.get("1.0", "end-1c")
        self.racine.clipboard_clear()
        self.racine.clipboard_append(code)
        self._statut("Code produit copié dans le presse-papiers")

    # ── panneau de la carte ──────────────────────────────────────────
    def _creer_panneau_droit(self, parent):
        panel = tk.Frame(parent, bg=Couleurs.BG_PANEL, width=px(260))
        panel.pack(side="right", fill="y")
        panel.pack_propagate(False)
        self.panneau_carte = panel
        self._section_sidebar(panel, "MA CARTE", "#f472b6")
        self.ressources_frame = tk.Frame(panel, bg=Couleurs.BG_PANEL)
        self.ressources_frame.pack(fill="x", padx=14, pady=4)
        self._gros_bouton(panel, "Changer de carte…", self._choisir_carte, gras=False
                          ).pack(fill="x", padx=14, pady=(10, 0))
        self._maj_ressources()

    def _maj_ressources(self):
        for w in self.ressources_frame.winfo_children():
            w.destroy()
        modele = self.modele_actuel.get()
        cible = obtenir_cible(modele)
        if hasattr(self, "label_status_cible"):
            self.label_status_cible.config(text=f"Carte : {modele}")
        if not cible:
            return
        famille = self._famille_ui(cible)
        icone = next((i for c, i, *_ in self.FAMILLES_UI if c == famille), "")
        if hasattr(self, "btn_carte"):
            self.btn_carte.config(text=f"{icone}  {modele}  ▾")
        if hasattr(self, "btn_envoyer"):
            self.btn_envoyer.config(text="▶ Lancer" if cible.famille == Famille.PC else
                                    "⬆ Préparer pour la puce" if cible.famille.value == "picaxe" else
                                    "⬆ Envoyer à la carte (réseau)" if cible.famille.value == "linux" else
                                    "⬆ Envoyer à la carte")
        if hasattr(self, "boutons_modes"):
            nom_dessin = ("Fenêtre" if cible.famille == Famille.PC else
                          "Écran" if cible.capacites.supports_ui_lvgl else "Montage")
            self.boutons_modes["designer"].config(text=f"✐\n{nom_dessin}")
        f = self.ressources_frame
        tk.Label(f, text=f"{icone}  {cible.nom}", bg=Couleurs.BG_PANEL, fg=Couleurs.PRIMARY,
                 font=("Segoe UI", 12, "bold"), anchor="w").pack(fill="x", pady=(2, 0))
        tk.Label(f, text=cible.description, bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_DIM, font=("Segoe UI", 9),
                 wraplength=px(230), anchor="w", justify="left").pack(fill="x", pady=(0, 8))
        r = cible.ressources
        pc = cible.famille == Famille.PC
        specs = [("Mémoire programme", f"{r.flash_ko():g} Ko" if not pc else "selon le PC"),
                 ("Mémoire vive", self._taille_ram(r.ram_octets) if not pc else "selon le PC"),
                 ("Broches", str(r.pins_io) if not pc else "—"),
                 ("Horloge", f"{r.frequence_hz / 1_000_000:g} MHz" if not pc else "selon le PC")]
        if cible.famille.value == "picaxe":
            specs[1] = ("Variables", "10 (0 à 65 535)")
        if cible.famille.value == "linux":
            specs[0] = ("Stockage", "carte micro-SD")
        for label, val in specs:
            ligne = tk.Frame(f, bg=Couleurs.BG_PANEL)
            ligne.pack(fill="x", pady=1)
            tk.Label(ligne, text=label, bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_DIM, font=("Segoe UI", 9)).pack(side="left")
            tk.Label(ligne, text=val, bg=Couleurs.BG_PANEL, fg=Couleurs.SYN_NATIVE, font=("Consolas", 9)).pack(side="right")
        cap = cible.capacites
        noms = [("supports_gpio", "Broches"), ("supports_adc", "Tensions"), ("supports_pwm", "PWM"),
                ("supports_uart", "Série"), ("supports_wifi", "WiFi"), ("supports_bluetooth", "Bluetooth"),
                ("supports_ui_tkinter", "Fenêtres"), ("supports_ui_lvgl", "Écran tactile")]
        caps = [n for a, n in noms if getattr(cap, a)]
        if caps:
            tk.Label(f, text="SAIT FAIRE", bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MUTED,
                     font=("Segoe UI", 7, "bold")).pack(anchor="w", pady=(10, 2))
            grille = tk.Frame(f, bg=Couleurs.BG_PANEL)
            grille.pack(fill="x")
            for k, c in enumerate(caps):
                tk.Label(grille, text=c, bg=Couleurs.SYN_NATIVE, fg=Couleurs.BG_APP, font=("Segoe UI", 8, "bold"),
                         padx=6, pady=1).grid(row=k // 3, column=k % 3, padx=2, pady=2, sticky="w")
        if cible.famille.value == "picaxe":
            from .backends.backend_picaxe import PUCES_PICAXE
            p = PUCES_PICAXE[cible.nom]
            tk.Label(f, text="BROCHES", bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MUTED,
                     font=("Segoe UI", 7, "bold")).pack(anchor="w", pady=(10, 2))
            for titre, liste in (("Toutes", p["broches"]), ("Tension (lire_adc)", p["adc"]),
                                 ("PWM", p["pwm"]), ("Entrée seule", p["entree_seule"])):
                tk.Label(f, text=f"{titre} : {', '.join(liste)}", bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_DIM,
                         font=("Segoe UI", 8), wraplength=px(230), justify="left", anchor="w").pack(fill="x")
            tk.Label(f, text='Écris une broche comme "B.0" ou "C.3".', bg=Couleurs.BG_PANEL,
                     fg=Couleurs.TEXT_MUTED, font=("Segoe UI", 8, "italic"), anchor="w").pack(fill="x", pady=(4, 0))

        if cible.famille.value == "linux":
            from .backends.backend_linux import brochage_carte, roles_carte
            b, roles = brochage_carte(cible.nom), roles_carte(cible.nom)
            tk.Label(f, text="CONNECTEUR 40 BROCHES", bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MUTED,
                     font=("Segoe UI", 7, "bold")).pack(anchor="w", pady=(10, 2))
            libres = [f"{p} ({n})" for p, (n, _, _) in sorted(b.items()) if p not in roles]
            speciales = [f"{p} ({b[p][0]}, {roles[p]})" for p in sorted(roles) if p in b]
            for titre, liste in (("Libres", libres), ("Aussi utilisables", speciales)):
                tk.Label(f, text=f"{titre} : {', '.join(liste)}", bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_DIM,
                         font=("Segoe UI", 8), wraplength=px(230), justify="left", anchor="w").pack(fill="x")
            tk.Label(f, text="Pas d'entrée analogique (lire_adc). Écris le numéro sur le connecteur : "
                     "LED = 11, ou le nom de la carte entre guillemets.", bg=Couleurs.BG_PANEL,
                     fg=Couleurs.TEXT_MUTED, font=("Segoe UI", 8, "italic"), wraplength=px(230),
                     justify="left", anchor="w").pack(fill="x", pady=(4, 0))

    # ── choix de la carte ────────────────────────────────────────────
    def _choisir_carte(self):
        f = tk.Toplevel(self.racine)
        f.title("Choisir la carte")
        f.configure(bg=Couleurs.BG_APP)
        f.transient(self.racine)
        f.geometry(f"{px(720)}x{px(460)}")
        tk.Label(f, text="Pour quelle carte veux-tu programmer ?", bg=Couleurs.BG_APP, fg=Couleurs.TEXT_MAIN,
                 font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=18, pady=(14, 8))
        corps = tk.Frame(f, bg=Couleurs.BG_APP)
        corps.pack(fill="both", expand=True, padx=14)
        gauche = tk.Frame(corps, bg=Couleurs.BG_APP)
        gauche.pack(side="left", fill="y")
        droite = tk.Frame(corps, bg=Couleurs.BG_PANEL)
        droite.pack(side="left", fill="both", expand=True, padx=(10, 4))
        actuelle = obtenir_cible(self.modele_actuel.get())
        choix = {"famille": self._famille_ui(actuelle), "modele": self.modele_actuel.get()}
        boutons = {}

        def montrer(code):
            choix["famille"] = code
            for c, b in boutons.items():
                b.config(bg=Couleurs.PRIMARY_DARK if c == code else Couleurs.BG_PANEL_2)
            for w in droite.winfo_children():
                w.destroy()
            modeles = self._modeles_famille(code)
            if choix["modele"] not in modeles:
                choix["modele"] = modeles[0] if modeles else ""
            var = tk.StringVar(f, value=choix["modele"])
            f._var_modele = var          # garder la variable en vie
            for m in modeles:
                c = obtenir_cible(m)
                ligne = tk.Frame(droite, bg=Couleurs.BG_PANEL)
                ligne.pack(fill="x", padx=10, pady=4)
                tk.Radiobutton(ligne, text=m, value=m, variable=var, command=lambda mm=m: choix.update(modele=mm),
                               bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MAIN, selectcolor=Couleurs.BG_APP,
                               activebackground=Couleurs.BG_PANEL, activeforeground=Couleurs.TEXT_MAIN,
                               font=("Segoe UI", 10, "bold"), anchor="w").pack(anchor="w")
                tk.Label(ligne, text=c.description, bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_DIM,
                         font=("Segoe UI", 9), wraplength=px(380), justify="left", anchor="w").pack(anchor="w", padx=24)

        for code, icone, nom, desc, _fams in self.FAMILLES_UI:
            b = tk.Button(gauche, text=f"{icone}  {nom}\n{desc}", justify="left", anchor="w",
                          bg=Couleurs.BG_PANEL_2, fg=Couleurs.TEXT_MAIN, activebackground=Couleurs.BG_HOVER,
                          activeforeground="white", relief="flat", bd=0, padx=12, pady=6, width=30,
                          font=("Segoe UI", 9), wraplength=px(230), cursor="hand2",
                          command=lambda c=code: montrer(c))
            b.pack(fill="x", pady=2)
            boutons[code] = b
        montrer(choix["famille"])
        bas = tk.Frame(f, bg=Couleurs.BG_APP)
        bas.pack(fill="x", padx=14, pady=12)

        def valider_choix():
            f.destroy()
            if choix["modele"]:
                self._appliquer_carte(choix["modele"])

        self._gros_bouton(bas, "Choisir cette carte", valider_choix, Couleurs.SUCCESS).pack(side="right")
        self._gros_bouton(bas, "Annuler", f.destroy, gras=False).pack(side="right", padx=8)
        f.grab_set()

    def _appliquer_carte(self, modele: str):
        """Change de carte et met à jour la ligne #cible du programme."""
        cible = obtenir_cible(modele)
        if not cible:
            return
        self.modele_actuel.set(modele)
        self.famille_ui = self._famille_ui(cible)
        contenu = self.editeur.get("1.0", "end-1c")
        lignes = contenu.split("\n")
        for k, l in enumerate(lignes):
            if l.strip().startswith("#cible"):
                if l.split()[1:2] != [modele]:
                    self.editeur.delete(f"{k + 1}.0", f"{k + 1}.end")
                    self.editeur.insert(f"{k + 1}.0", f"#cible {modele}")
                break
        else:
            # pas de #cible : l'ajouter après les commentaires du début
            k = 0
            while k < len(lignes) and lignes[k].strip().startswith("#"):
                k += 1
            self.editeur.insert(f"{k + 1}.0", f"#cible {modele}\n" + ("\n" if k < len(lignes) and lignes[k].strip() else ""))
        self._on_editor_change()
        self._maj_ressources()
        vue = self.vues_modes.get("noeuds")
        if vue is not None and self.mode_actif == "noeuds":
            vue.construire_palette()
            if vue.graphe["noeuds"]:
                vue._changement(memoriser=False)
        self._statut(f"Carte : {modele}")
        self._log(f"Carte choisie : {modele} — {cible.description}", "info")

    def _cible_du_code(self):
        for ligne in self.editeur.get("1.0", "end-1c").split("\n"):
            l = ligne.strip()
            if l.startswith("#cible"):
                p = l.split()
                return obtenir_cible(p[1]) if len(p) > 1 else None
        return None

    # ── journal ──────────────────────────────────────────────────────
    def _log(self, message, tag=None):
        self.console.insert("end", message + "\n", tag)
        self.console.see("end")
        self.racine.update_idletasks()

    def _log_titre(self, message):
        self.console.insert("end", f"\n═══ {message} ═══\n", "titre")
        self.console.see("end")

    def _log_effacer(self):
        self.console.delete("1.0", "end")

    # ── barre d'état ─────────────────────────────────────────────────
    def _creer_statusbar(self):
        status = tk.Frame(self.racine, bg=Couleurs.PRIMARY_DARK, height=px(26))
        status.pack(fill="x", side="bottom", before=self.racine.pack_slaves()[0])
        status.pack_propagate(False)
        self.label_status = tk.Label(status, text=" ✓ Prêt", bg=Couleurs.PRIMARY_DARK, fg="white",
                                     font=("Segoe UI", 9))
        self.label_status.pack(side="left", padx=12)
        self.label_status_cible = tk.Label(status, text=f"Carte : {self.modele_actuel.get()}",
                                           bg=Couleurs.PRIMARY_DARK, fg="white", font=("Segoe UI", 9))
        self.label_status_cible.pack(side="right", padx=12)

    def _statut(self, message, ok=True):
        self.label_status.config(text=f" {'✓' if ok else '✗'} {message}")

    def _quitter(self):
        if self._confirmer_abandon():
            self._arreter_execution()
            self.racine.destroy()

    def _nouveautes(self):
        messagebox.showinfo(
            "Nouveautés — Français'Script 10",
            "• Nouvelle carte : PICAXE 08M2, 14M2, 18M2 et 20M2 (BASIC correct, simulation intégrée)\n"
            "• Interface réorganisée : une barre de menus, la carte en un clic, les exemples rangés par carte,\n"
            "   les messages et le code produit sous l'éditeur\n"
            "• Langage : « sinon si » avec un seul fin, selon / cas, tant_que, variable x = …,\n"
            "   fin si / fin fonction / fin pour\n"
            "• Corrections : l'Assistant IA s'ouvre de nouveau correctement")

    def _a_propos(self):
        messagebox.showinfo(
            "À propos de Français'Script",
            "Français'Script 10\n\n"
            "Programmer en français :\n"
            "• l'ordinateur (programmes et fenêtres)\n"
            "• ESP32, Raspberry Pi Pico, micro:bit\n"
            "• PIC 16F et 12F\n"
            "• PICAXE 08M2, 14M2, 18M2, 20M2\n\n"
            "Mode d'emploi : F1\n\n"
            "Créé par Fabrice avec Claude.")

    # ─────────────────────────────────────────────────────────────
    # Actions : fichier
    # ─────────────────────────────────────────────────────────────

    def _configurer_raccourcis(self):
        """Raccourcis clavier."""
        self.racine.bind("<Control-n>", lambda e: self._nouveau_projet())
        self.racine.bind("<Control-o>", lambda e: self._ouvrir_projet())
        self.racine.bind("<Control-s>", lambda e: self._sauvegarder())
        self.racine.bind("<F5>", lambda e: self._compiler())
        self.racine.bind("<F9>", lambda e: self._compiler_et_flasher())
        self.racine.bind("<Control-F2>", lambda e: self._arreter_execution())
        self.racine.bind("<F6>", lambda e: self._apercu())
        self.racine.bind("<F1>", lambda e: self._mode_emploi())
        self.racine.bind("<Control-i>", lambda e: self._ouvrir_assistant_ia())
        self.racine.bind("<Control-I>", lambda e: self._ouvrir_assistant_ia())
        for i, m in enumerate(("editeur", "blocs", "designer", "cablage", "noeuds"), 1):
            self.racine.bind(f"<Control-Key-{i}>",
                             lambda e, mm=m: self._changer_mode(mm))

    def _confirmer_abandon(self) -> bool:
        """Propose de sauvegarder ; False si l'utilisateur annule."""
        if self.projet_modifie:
            r = messagebox.askyesnocancel(
                "Projet modifié",
                "Sauvegarder les changements avant de continuer ?"
            )
            if r is None:
                return False
            if r:
                self._sauvegarder()
        return True

    def _nouveau_projet(self):
        """Assistant « Nouveau projet » en 3 étapes (Ctrl+N)."""
        if not self._confirmer_abandon():
            return
        WizardNouveauProjet(self.racine, on_cree=self._projet_cree,
                            dossier_defaut=chemins.dossier_utilisateur())

    def _projet_cree(self, chemin: Path):
        self._changer_mode("editeur")
        self._ouvrir_fichier(chemin)
        self._log(f"Projet créé : {chemin}", "ok")
        self._statut(f"Nouveau projet : {chemin.name}")

    def _nouveau_rapide(self):
        """Template minimal pour la cible active (démarrage de l'IDE)."""
        template = self._template_pour_cible(self.modele_actuel.get())
        self.editeur.delete("1.0", "end")
        self.editeur.insert("1.0", template)
        self._on_editor_change()
        self.fichier_actuel = None
        self.label_fichier.config(text="☰ (nouveau projet)")
        self.label_projet.config(text="(nouveau)")
        self.editeur.edit_modified(False)
        self.editeur.edit_reset()
        self.projet_modifie = False
        self._maj_titre_fichier()

    def _template_pour_cible(self, modele: str) -> str:
        """Template de départ selon la cible."""
        cible = obtenir_cible(modele)
        if not cible:
            return "# Nouveau programme Français'Script\n\n"

        if cible.famille == Famille.PC:
            return f"""# Nouveau programme Français'Script
# Cible : {modele}

#cible {modele}

fonction au_demarrage()
    afficher("Salut de Français'Script !")
fin
"""
        elif cible.famille == Famille.RP2:
            return f"""# Nouveau programme Français'Script
# Cible : {modele}

#cible {modele}

fonction au_demarrage()
    afficher("Pico démarré")
fin

fonction au_toujours()
    basculer_pin(LED_CARTE)     # la LED soudée sur la carte
    attendre(500)
fin
"""
        elif cible.famille == Famille.ESP32:
            return f"""# Nouveau programme Français'Script
# Cible : {modele}

#cible {modele}

LED = 2

fonction au_demarrage()
    configurer_pin(LED, SORTIE)
    afficher("ESP32 démarré")
fin

fonction au_toujours()
    basculer_pin(LED)
    attendre(500)
fin
"""
        elif cible.famille == Famille.LINUX:
            return f"""# Nouveau programme Français'Script
# Carte : {cible.modele}
# Broches : numéro sur le connecteur 40 broches (LED + 330 ohms
# entre la broche 11 et la masse, broche 9).

#cible {modele}

LED = 11

fonction au_demarrage()
    configurer_pin(LED, SORTIE)
    afficher("Bonjour depuis la carte !")
fin

fonction au_toujours()
    basculer_pin(LED)
    attendre(500)
fin
"""
        elif cible.famille == Famille.PICAXE:
            from .backends.backend_picaxe import PUCES_PICAXE
            info = PUCES_PICAXE.get(modele, {})
            port = info.get("par_defaut", "B")
            return f"""# Nouveau programme Français'Script
# Puce : {modele}  (programme en BASIC PICAXE)

#cible {modele}

LED = "{port}.1"

fonction au_demarrage()
    configurer_pin(LED, SORTIE)
    afficher("Bonjour !")
fin

fonction au_toujours()
    basculer_pin(LED)
    attendre(500)
fin
"""
        else:  # PIC
            freq = cible.ressources.frequence_hz
            return f"""# Nouveau programme Français'Script
# Cible : {modele}

#cible {modele}
#horloge {freq}

LED = 0
DELAI = 500

fonction au_demarrage()
    configurer_pin(LED, SORTIE)
    eteindre_pin(LED)
fin

fonction au_toujours()
    basculer_pin(LED)
    attendre(DELAI)
fin
"""

    def _ouvrir_projet(self):
        """Ouvre un dialogue pour choisir un fichier .fsp."""
        f = filedialog.askopenfilename(
            title="Ouvrir un programme Français'Script",
            filetypes=[("Français'Script", "*.fsp"), ("Tous", "*.*")]
        )
        if f:
            self._ouvrir_fichier(Path(f))

    def _ouvrir_fichier(self, chemin: Path):
        """Charge un fichier dans l'éditeur."""
        try:
            with open(chemin, encoding="utf-8") as f:
                contenu = f.read()
            self.editeur.delete("1.0", "end")
            self.editeur.insert("1.0", contenu)
            self._on_editor_change()
            self.fichier_actuel = chemin
            self.label_fichier.config(text=f"✎ {chemin.name}")
            self.label_projet.config(text=chemin.stem)
            self.editeur.edit_modified(False)
            self.editeur.edit_reset()
            self.projet_modifie = False
            self._maj_titre_fichier()

            # Détecter la cible dans le code
            self._detecter_cible_dans_code()

            self._log(f"Fichier ouvert : {chemin.name}", "ok")
        except Exception as e:
            messagebox.showerror("Erreur", f"Impossible d'ouvrir : {e}")

    def _detecter_cible_dans_code(self):
        """Cherche #cible dans le code et met à jour l'UI."""
        contenu = self.editeur.get("1.0", "end")
        for ligne in contenu.split("\n"):
            l = ligne.strip()
            if l.startswith("#cible"):
                parties = l.split()
                if len(parties) >= 2:
                    modele = parties[1]
                    cible = obtenir_cible(modele)
                    if cible:
                        # Changer la famille UI
                        self._changer_famille(self._famille_ui(cible))
                        self.modele_actuel.set(modele)
                        self._maj_ressources()
                break

    def _sauvegarder(self):
        """Sauvegarde le fichier actuel."""
        if self.fichier_actuel is None:
            f = filedialog.asksaveasfilename(
                title="Sauvegarder sous",
                defaultextension=".fsp",
                filetypes=[("Français'Script", "*.fsp")]
            )
            if not f:
                return
            self.fichier_actuel = Path(f)

        try:
            with open(self.fichier_actuel, "w", encoding="utf-8") as f:
                f.write(self.editeur.get("1.0", "end-1c"))
            self.label_fichier.config(text=f"✎ {self.fichier_actuel.name}")
            self.editeur.edit_modified(False)
            self.editeur.edit_reset()
            self.projet_modifie = False
            self._maj_titre_fichier()
            self._log(f"Sauvegardé : {self.fichier_actuel.name}", "ok")
            self._statut(f"Sauvegardé : {self.fichier_actuel.name}")
        except Exception as e:
            messagebox.showerror("Erreur", f"Sauvegarde échouée : {e}")

    def _sauvegarder_sous(self):
        """Enregistre le programme sous un nouveau nom."""
        f = filedialog.asksaveasfilename(
            title="Enregistrer sous",
            defaultextension=".fsp",
            initialfile=(self.fichier_actuel.name if self.fichier_actuel
                         else "mon_programme.fsp"),
            filetypes=[("Français'Script", "*.fsp")])
        if not f:
            return
        self.fichier_actuel = Path(f)
        self._sauvegarder()
        self.label_projet.config(text=self.fichier_actuel.stem)
        self._maj_titre_fichier()

    # ─────────────────────────────────────────────────────────────
    # Actions : compilation
    # ─────────────────────────────────────────────────────────────

    def _compiler(self):
        """Compile le programme actuel."""
        self._log_titre("Compilation")

        source = self.editeur.get("1.0", "end-1c")
        if not source.strip():
            self._log("Rien à compiler.", "warn")
            return None

        # 1. Parser
        try:
            programme = parser(source)
            self._log(f"✓ Parsing OK ({len(programme.fonctions)} fonction(s))",
                       "ok")
        except (ErreurLexicale, ErreurSyntaxique) as e:
            self._log(f"✗ {e}", "err")
            self._statut("Erreur de syntaxe", ok=False)
            return None

        # 2. Valider
        rapport = valider(programme)

        for av in rapport.avertissements():
            self._log(f"⚠ {av.message}", "warn")

        for info in rapport.infos():
            self._log(f"✦ {info.message}", "info")

        if not rapport.valide():
            for err in rapport.erreurs():
                self._log(f"✗ {err.message}", "err")
                if err.suggestion:
                    self._log(f"   → {err.suggestion}", "info")
            self._statut("Validation échouée", ok=False)
            return None

        self._log("✓ Validation OK", "ok")

        # 3. Backend
        backend = obtenir_backend(rapport.cible)
        if backend is None:
            self._log(f"✗ Pas de backend pour {rapport.cible.nom}", "err")
            return None

        self._log(f"→ Cible : {rapport.cible.nom} (backend {backend.nom})",
                   "info")

        # 4. Compiler
        resultat = backend.compiler(programme)
        if not resultat.succes:
            for e in resultat.erreurs:
                self._log(f"✗ {e}", "err")
            self._statut("Compilation échouée", ok=False)
            return None

        nb_lignes = resultat.metadonnees.get(
            "lignes", resultat.code_source.count("\n") + 1)
        self._log(f"✓ Compilation OK ({nb_lignes} lignes)", "ok")
        langages = {".py": "Python", ".bas": "BASIC PICAXE", ".c": "C",
                    ".asm": "assembleur", ".ino": "C++ Arduino"}
        try:
            self._montrer_code_produit(
                resultat.code_source,
                f"{rapport.cible.nom} · "
                f"{langages.get(resultat.extension, resultat.extension)}"
                f" · {nb_lignes} lignes")
        except Exception:
            pass

        # 5. Écrire dans un fichier
        if self.fichier_actuel:
            sortie = self.fichier_actuel.with_suffix(resultat.extension)
        else:
            sortie = (chemins.dossier_utilisateur()
                      / f"sans_titre{resultat.extension}")

        try:
            with open(sortie, "w", encoding="utf-8") as f:
                f.write(resultat.code_source)
            self._log(f"✓ Fichier écrit : {sortie}", "ok")
            if resultat.metadonnees.get("hex"):
                fichier_hex = sortie.with_suffix(".hex")
                self.dernier_hex = fichier_hex
                fichier_hex.write_text(resultat.metadonnees["hex"],
                                       encoding="ascii")
                m = resultat.metadonnees
                self._log(f"✓ Fichier à flasher : {fichier_hex.name}  "
                          f"({m['instructions']} instructions, RAM "
                          f"{m['ram_octets']}/{m['ram_totale']} octets, "
                          f"pile {m['pile']}/8)", "ok")
            for a in resultat.avertissements:
                self._log(f"⚠ {a}", "warn")
        except Exception as e:
            self._log(f"⚠ Impossible d'écrire : {e}", "warn")

        self._statut("Compilation réussie")
        return resultat

    def _compiler_et_flasher(self):
        """Compile puis flashe (PIC seulement pour l'instant)."""
        resultat = self._compiler()
        if not resultat:
            return

        # Pour PC : exécuter dans la console
        cible = obtenir_cible(self.modele_actuel.get())
        if cible.famille == Famille.PC:
            self._executer_pc(resultat.code_source)
            self._maj_bouton_stop()

        elif cible.famille == Famille.PICAXE:
            self._preparer_picaxe(cible, resultat)

        elif cible.famille == Famille.LINUX:
            self._envoyer_linux(cible, resultat)

        elif cible.famille.value.startswith("pic"):
            self._flasher_pic(cible)

        elif cible.famille in (Famille.ESP32, Famille.RP2):
            self._flasher_esp32(resultat.code_source)

        elif cible.famille == Famille.MICROBIT:
            self._flasher_microbit(cible, resultat.code_source)

    # ─────────────────────────────────────────────────────────────
    # Exécution PC non bloquante
    # ─────────────────────────────────────────────────────────────

    def _executer_pc(self, code_python: str, commande=None, titre="Exécution"):
        """Lance le programme dans un processus séparé, sans geler l'IDE.

        - sys.executable : même Python que l'IDE (« python3 » n'existe
          souvent pas sous Windows)
        - Popen + thread lecteur : la sortie arrive dans la console au
          fil de l'eau, même si le programme ouvre une fenêtre
        """
        import subprocess, sys, tempfile, threading, queue, os
        if getattr(self, "processus", None) and self.processus.poll() is None:
            self._log("⚠ Un programme tourne déjà — arrêt de l'ancien", "warn")
            self._arreter_execution()

        self._log_titre(titre)
        dossier = (self.fichier_actuel.parent if self.fichier_actuel
                   else chemins.dossier_utilisateur())
        chemin = Path(tempfile.gettempdir()) / "fs_v8_execution.py"
        chemin.write_text(code_python, encoding="utf-8")

        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
        try:
            self._maj_bouton_stop_soon = True
            self.processus = subprocess.Popen(
                commande or chemins.commande_executer(chemin), cwd=str(dossier),
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL, text=True, encoding="utf-8",
                errors="replace", env=env,
                **chemins.options_processus())
        except Exception as e:
            self._log(f"✗ Lancement impossible : {e}", "err")
            return
        self._maj_bouton_stop()

        self._file_sortie = queue.Queue()

        def lecteur(proc=self.processus, q=self._file_sortie):
            for ligne in proc.stdout:
                q.put(ligne)
            q.put(None)

        threading.Thread(target=lecteur, daemon=True).start()
        self._log(f"▶ Programme lancé (PID {self.processus.pid}) — "
                  "Ctrl+F2 pour l'arrêter", "info")
        self._statut("Programme en cours d'exécution…")
        self.racine.after(50, self._relever_sortie)

    def _relever_sortie(self):
        fini = False
        try:
            while True:
                ligne = self._file_sortie.get_nowait()
                if ligne is None:
                    fini = True
                    break
                tag = "err" if ("Error" in ligne or "Traceback" in ligne) \
                    else "info"
                self._log(ligne.rstrip("\n"), tag)
        except Exception:
            pass
        if fini:
            code = self.processus.wait()
            self._log(f"→ Programme terminé (code {code})",
                      "ok" if code == 0 else "err")
            self._statut("Exécution terminée", ok=code == 0)
        else:
            self.racine.after(50, self._relever_sortie)

    def _arreter_execution(self):
        arrete = False
        sim_pic = getattr(self, "simulateur_pic", None)
        if sim_pic is not None:
            try:
                sim_pic.fermer()
            except Exception:
                pass
            self.simulateur_pic = None
            arrete = True
        sim = getattr(self, "simulateur", None)
        if sim is not None:
            try:
                sim.fermer()
            except Exception:
                pass
            self.simulateur = None
            arrete = True
        self._arreter_esp32()
        proc = getattr(self, "processus", None)
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except Exception:
                proc.kill()
            arrete = True
        if arrete:
            self._log("■ Simulation arrêtée", "warn")
        self._maj_bouton_stop()

    def _maj_bouton_stop(self):
        """Rouge quand quelque chose tourne, gris sinon."""
        if getattr(self, "btn_stop", None) is None:
            return
        proc = getattr(self, "processus", None)
        actif = (
            (proc is not None and proc.poll() is None)
            or getattr(self, "simulateur", None) is not None
            or getattr(self, "simulateur_pic", None) is not None
        )
        self.btn_stop.configure(
            state="normal" if actif else "disabled",
            bg=Couleurs.DANGER if actif else Couleurs.BG_PANEL,
            fg="white" if actif else Couleurs.TEXT_DIM)
        # se rappelle tant qu'un processus PC est actif (le simulateur PIC
        # / écran est détecté par sa présence, pas de sondage nécessaire)
        if actif and proc is not None:
            self.racine.after(500, self._maj_bouton_stop)

    # ─────────────────────────────────────────────────────────────
    # PIC : flashage par le PICkit 3 (MPLAB X IPE)
    # ─────────────────────────────────────────────────────────────

    def _flasher_pic(self, cible):
        import threading
        import queue
        from .backends import flasheur_pickit3 as fp
        fichier_hex = getattr(self, "dernier_hex", None)
        if not fichier_hex or not Path(fichier_hex).exists():
            self._log("✗ Pas de fichier .hex à flasher.", "err")
            return
        alimenter = self.var_alim_pickit.get()
        self._log_titre(f"Flashage {cible.nom} (PICkit 3)")
        if alimenter:
            self._log("✦ Montage alimenté en 5 V par le PICkit", "info")
        file = queue.Queue()

        def travail():
            r = fp.flasher(cible.nom, str(fichier_hex), alimenter,
                           journal=lambda m: file.put(("log", m)))
            file.put(("fin", r))

        def suivre():
            try:
                while True:
                    genre, contenu = file.get_nowait()
                    if genre == "log":
                        self._log(contenu, "info")
                        continue
                    r = contenu
                    if r.succes:
                        self._log(f"✓ {r.message} en {r.duree_s:.0f} s — "
                                  "le programme tourne sur le PIC", "ok")
                        self._statut("PIC programmé")
                    else:
                        self._log(f"✗ Échec : {r.message}", "err")
                        for ligne in r.solution.splitlines():
                            self._log(ligne, "warn")
                        self._statut("Flashage échoué", ok=False)
                    return
            except queue.Empty:
                pass
            self.racine.after(100, suivre)

        threading.Thread(target=travail, daemon=True).start()
        self._statut("Programmation du PIC…")
        suivre()

    def _verifier_pickit(self):
        from .backends import flasheur_pickit3 as fp
        toutes = fp.installations_mplab()
        inst, info = fp.choisir_mplab()
        lignes = ["Versions de MPLAB X trouvées : " + (", ".join(
            f"{i.texte_version}{'' if i.gere_pickit3 else ' (sans PICkit 3)'}"
            for i in toutes) or "aucune"), "",
            ("✓ " if inst else "✗ ") + info, "",
            "Le PICkit lui-même n'est interrogé qu'au moment de F9."]
        (messagebox.showinfo if inst else messagebox.showwarning)(
            "MPLAB X / PICkit 3", "\n".join(lignes))

    # ─────────────────────────────────────────────────────────────
    # ESP32 : envoi du programme + moniteur série
    # ─────────────────────────────────────────────────────────────

    BRUIT_REPL = ("MicroPython v", 'Type "help()"', "MPY: soft reboot",
                  ">>>", "raw REPL")

    def _choisir_port_esp32(self, forcer=False) -> Optional[str]:
        """Port mémorisé, sinon fenêtre de choix.

        On peut toujours taper un port à la main : certains pilotes ou
        adaptateurs n'apparaissent pas dans la liste de Windows.
        """
        from .backends.flasheur_esp32 import lister_ports
        ports = lister_ports()
        noms = [p.nom for p in ports]
        actuel = getattr(self, "port_esp32", None)
        if actuel and not forcer and (actuel in noms or
                                      getattr(self, "port_manuel", False)):
            return actuel
        if len(ports) == 1 and ports[0].probable_esp32 and not forcer:
            self.port_esp32, self.port_manuel = ports[0].nom, False
            return self.port_esp32

        fen = tk.Toplevel(self.racine)
        fen.title("Port de la carte ESP32")
        fen.configure(bg=Couleurs.BG_PANEL)
        fen.transient(self.racine)
        fen.resizable(False, False)
        style = dict(bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MAIN)
        tk.Label(fen, text="Sur quel port est branchée la carte ?",
                 font=("Segoe UI", 11, "bold"), **style
                 ).pack(padx=20, pady=(16, 8))
        choix = tk.StringVar(value=(actuel if actuel in noms else
                                    noms[0] if noms else "__manuel__"))
        radio = dict(variable=choix, selectcolor=Couleurs.BG_EDITOR,
                     activebackground=Couleurs.BG_PANEL,
                     font=("Segoe UI", 10), anchor="w", **style)
        for p in ports:
            tk.Radiobutton(fen, text=("★ " if p.probable_esp32 else "   ")
                           + p.libelle(), value=p.nom, **radio
                           ).pack(fill="x", padx=24)
        if not ports:
            tk.Label(fen, justify="left", bg=Couleurs.BG_PANEL,
                     fg=Couleurs.ACCENT, font=("Segoe UI", 9),
                     text="Aucune carte détectée automatiquement.\n"
                          "• Câble USB de données (pas « charge seule »)\n"
                          "• Pilote : CP210x (Silicon Labs) ou "
                          "CH340/CH9102 (WCH)\n"
                          "• Ou tape le port ci-dessous (Gestionnaire de "
                          "périphériques → Ports COM)"
                     ).pack(padx=24, anchor="w")
        ligne = tk.Frame(fen, bg=Couleurs.BG_PANEL)
        ligne.pack(fill="x", padx=24, pady=(6, 0))
        tk.Radiobutton(ligne, text="Autre port :", value="__manuel__",
                       **radio).pack(side="left")
        manuel = tk.StringVar(value=actuel if actuel and actuel not in noms
                              else "COM3")
        champ = tk.Entry(ligne, textvariable=manuel, width=12,
                         bg=Couleurs.BG_EDITOR, fg=Couleurs.TEXT_MAIN,
                         insertbackground=Couleurs.PRIMARY,
                         font=("Consolas", 10))
        champ.pack(side="left", padx=6)
        champ.bind("<FocusIn>", lambda e: choix.set("__manuel__"))
        if ports:
            tk.Label(fen, text="★ = puce USB d'ESP32 reconnue",
                     bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MUTED,
                     font=("Segoe UI", 8)).pack(pady=(6, 0))
        resultat = {"port": None}

        def valider():
            if choix.get() == "__manuel__":
                resultat["port"] = manuel.get().strip().upper() or None
                self.port_manuel = True
            else:
                resultat["port"] = choix.get()
                self.port_manuel = False
            fen.destroy()
        tk.Button(fen, text="✓ Utiliser ce port", command=valider,
                  bg=Couleurs.SUCCESS, fg="white", relief="flat",
                  padx=16, pady=6, font=("Segoe UI", 10, "bold")
                  ).pack(pady=14)
        fen.bind("<Return>", lambda e: valider())
        fen.bind("<Escape>", lambda e: fen.destroy())
        if not ports:
            champ.focus_set()
            champ.select_range(0, "end")
        fen.grab_set()
        fen.wait_window()
        if resultat["port"]:
            self.port_esp32 = resultat["port"]
            self._statut(f"Port ESP32 : {self.port_esp32}")
        return resultat["port"]

    def _flasher_microbit(self, cible, code_micropython: str):
        """Copie le programme sur le lecteur MICROBIT (v2)."""
        from .backends import flasheur_microbit as fmb
        self._log_titre(f"Flashage {cible.nom}")
        succes = fmb.flasher(cible.nom, code_micropython,
                             journal=lambda m: self._log(
                                 m.rstrip(),
                                 "ok" if m.startswith("\u2713") else
                                 ("warn" if m.startswith("\u26a0") else
                                  "err")))
        if succes:
            self._statut(f"micro:bit programmé ({cible.nom})")

    def _flasher_esp32(self, code_micropython: str):
        """Envoie main.py en arrière-plan puis affiche la sortie."""
        import threading
        import queue
        from .backends.flasheur_esp32 import envoyer_programme, ErreurESP32
        port = self._choisir_port_esp32()
        if not port:
            return
        self._arreter_execution()
        self._log_titre(f"Envoi sur l'ESP32 ({port})")
        self._file_esp = queue.Queue()

        ecran = "import lv_config" in code_micropython
        journal = lambda m: self._file_esp.put(("log", m))

        def travail():
            try:
                fichiers = None
                if ecran:
                    from .backends import carte_jc3248
                    fichiers = carte_jc3248.pilotes(journal)
                cx = envoyer_programme(
                    port, code_micropython, journal=journal,
                    fichiers=fichiers, redemarrage_materiel=ecran)
                self._file_esp.put(("pret", cx))
            except ErreurESP32 as e:
                self._file_esp.put(("erreur", str(e)))
            except OSError as e:
                self._file_esp.put(("erreur", f"Ressources de l'écran : {e}"))
            except Exception as e:
                self._file_esp.put(("erreur", f"{type(e).__name__} : {e}"))

        threading.Thread(target=travail, daemon=True).start()
        self._statut(f"Envoi sur {port}…")
        self.racine.after(50, self._suivre_envoi_esp32)

    def _suivre_envoi_esp32(self):
        import queue
        try:
            while True:
                genre, contenu = self._file_esp.get_nowait()
                if genre == "log":
                    self._log(contenu, "ok" if contenu.startswith("✓")
                              else "info")
                elif genre == "erreur":
                    lignes = contenu.splitlines()
                    self._log("✗ " + lignes[0], "err")
                    for ligne in lignes[1:]:
                        self._log(ligne, "warn")
                    self._statut("Envoi ESP32 échoué", ok=False)
                    return
                elif genre == "pret":
                    self.connexion_esp32 = contenu
                    self._log("── Sortie de la carte (Ctrl+F2 pour "
                              "arrêter) ──", "info")
                    self._statut("Programme en cours sur l'ESP32")
                    self._tampon_esp = ""
                    self.racine.after(50, self._moniteur_esp32)
                    return
        except queue.Empty:
            pass
        self.racine.after(50, self._suivre_envoi_esp32)

    def _moniteur_esp32(self):
        cx = getattr(self, "connexion_esp32", None)
        if cx is None:
            return
        try:
            texte = cx.lire()
        except Exception as e:
            self._log(f"✗ Liaison série perdue : {e}", "err")
            self.connexion_esp32 = None
            return
        if texte:
            self._tampon_esp += texte.replace("\r", "")
            *lignes, self._tampon_esp = self._tampon_esp.split("\n")
            for ligne in lignes:
                if ligne.strip() and not ligne.startswith(self.BRUIT_REPL):
                    erreur = "Traceback" in ligne or "Error" in ligne
                    self._log(ligne, "err" if erreur else "info")
        self.racine.after(40, self._moniteur_esp32)

    def _arreter_esp32(self):
        cx = getattr(self, "connexion_esp32", None)
        if cx:
            try:
                cx.interrompre()
            except Exception:
                pass
            cx.fermer()
            self.connexion_esp32 = None
            self._log("■ Programme ESP32 arrêté (port libéré)", "warn")

    def _installer_firmware_ecran(self, port):
        """JC3248W535 : firmware MicroPython + LVGL 9 (téléchargé, vérifié)."""
        import threading
        import queue
        from .backends import carte_jc3248
        from .backends.flasheur_esp32 import installer_micropython
        if not messagebox.askokcancel(
                "Installer MicroPython + LVGL",
                "Carte : ESP32 JC3248W535 (écran tactile)\n"
                f"Port : {port}\n\n"
                "Firmware MicroPython avec LVGL 9 et pilote d'écran "
                "AXS15231B,\npréparé par de-dh (licence MIT) :\n"
                f"{carte_jc3248.PAGE_DEPOT}\n\n"
                "Téléchargé une fois (3 Mo), vérifié par SHA-256, puis "
                "gardé sur ce PC.\n\n"
                "⚠ Tout le contenu actuel de la carte sera effacé."):
            return
        self._log_titre("Installation de MicroPython + LVGL")
        file = queue.Queue()

        def travail():
            try:
                bin_ = carte_jc3248.firmware(file.put)
                ok = installer_micropython(
                    port, str(bin_), "esp32s3", journal=file.put,
                    options_flash=carte_jc3248.OPTIONS_FLASH)
            except Exception as e:
                file.put(f"✗ {e}")
                ok = False
            if ok:
                file.put("✓ Au premier F9, les pilotes de l'écran seront "
                         "déposés dans /lib.")
            file.put(("fin", ok))

        def suivre():
            try:
                while True:
                    m = file.get_nowait()
                    if isinstance(m, tuple):
                        self._statut("MicroPython + LVGL installé" if m[1]
                                     else "Installation échouée", ok=m[1])
                        return
                    self._log(m, "err" if m.startswith("✗") else
                              "ok" if m.startswith("✓") else "info")
            except queue.Empty:
                pass
            self.racine.after(80, suivre)

        threading.Thread(target=travail, daemon=True).start()
        suivre()

    # ─── F6 : aperçu dans le simulateur ──────────────────────────

    def _apercu(self):
        """Exécute le programme ESP32 dans le simulateur (sans carte)."""
        import queue
        cible = obtenir_cible(self.modele_actuel.get())
        from .backends.pic16_puces import PUCES
        if cible is not None and cible.nom in PUCES:     # 16F et 12F675/683
            self._apercu_pic(cible)
            return
        if cible is not None and cible.famille == Famille.PICAXE:
            self._apercu_picaxe(cible)
            return
        if cible is not None and cible.famille == Famille.LINUX:
            resultat = self._compiler()
            if not resultat:
                return
            self._executer_pc(resultat.code_source, titre=f"Simulation {cible.modele} "
                              "(les broches s'affichent ici)")
            return
        if cible is not None and cible.famille == Famille.PC:
            # Sur PC, simuler = lancer le programme dans une fenêtre (F9)
            resultat = self._compiler()
            if not resultat:
                return
            self._log_titre(f"Simulation {cible.nom}")
            self._executer_pc(resultat.code_source)
            return
        if cible is None or cible.famille not in (Famille.ESP32, Famille.RP2,
                                                  Famille.MICROBIT):
            messagebox.showinfo(
                "Simuler",
                "Cette cible n\'a pas encore de simulation.\n\n"
                "PIC12F508 (cœur baseline) : pas encore géré.")
            return
        resultat = self._compiler()
        if not resultat:
            return
        from .simulateur_ecran import Simulateur
        if getattr(self, "simulateur", None):
            self.simulateur.fermer()
        self._file_sim = queue.Queue()
        self.simulateur = Simulateur(
            self.racine, sortie=self._file_sim.put,
            avec_ecran=cible.capacites.supports_ui_lvgl, titre=cible.nom,
            plateforme={Famille.RP2: "rp2",
                        Famille.MICROBIT: "microbit"}.get(cible.famille,
                                                          "esp32"))
        self._log_titre(f"Aperçu {cible.nom} (simulation)")
        self.simulateur.demarrer(resultat.code_source)
        self._maj_bouton_stop()
        self._relever_simulation()

    def _envoyer_linux(self, cible, resultat):
        """Envoie le programme sur la carte Linux par le réseau (SSH)."""
        from . import carte_linux
        import tempfile
        nom = (self.fichier_actuel.stem if self.fichier_actuel else "programme")
        nom = "".join(c if c.isalnum() or c in "_-" else "_" for c in nom) + ".py"
        local = Path(tempfile.gettempdir()) / nom
        local.write_text(resultat.code_source, encoding="utf-8")
        fenetre = bool(resultat.metadonnees.get("fenetre"))

        def envoyer(utilisateur, adresse):
            ok, msg = carte_linux.copier(utilisateur, adresse, local, nom)
            if not ok:
                self._log(f"✗ Envoi impossible : {msg}", "err")
                return False, msg
            self._log(f"✓ Programme copié sur la carte : ~/{carte_linux.DOSSIER_CARTE}/{nom}", "ok")
            self._executer_pc(resultat.code_source,
                              commande=carte_linux.commande_lancement(utilisateur, adresse, nom, fenetre),
                              titre=f"Sur la carte {cible.modele} ({adresse})")
            return True, ""

        carte_linux.DialogueCarteLinux(self.racine, Couleurs, cible, envoyer,
                                       lambda m: self._log(m, "info"))

    def _apercu_picaxe(self, cible):
        """Simuler sur PICAXE : sorties, entrées, potentiomètres, terminal."""
        resultat = self._compiler()
        if not resultat:
            return
        from .simulateur_picaxe_fenetre import SimulateurPICAXEFenetre
        if getattr(self, "simulateur_pic", None):
            try:
                self.simulateur_pic.fermer()
            except Exception:
                pass
        self._log_titre(f"Simulation {cible.nom}")

        def fermee():
            self.simulateur_pic = None
            self._maj_bouton_stop()

        self.simulateur_pic = SimulateurPICAXEFenetre(
            self.racine, resultat.code_source, titre=cible.nom,
            a_la_fermeture=fermee,
            journal=lambda m: self._log(m, "err" if m.startswith("✗")
                                        else "info"))
        self._maj_bouton_stop()

    def _preparer_picaxe(self, cible, resultat):
        """Envoyer sur PICAXE : le programme BASIC prêt à transférer."""
        if self.fichier_actuel:
            fichier_bas = self.fichier_actuel.with_suffix(".bas")
        else:
            fichier_bas = chemins.dossier_utilisateur() / "sans_titre.bas"
        code = resultat.code_source

        fen = tk.Toplevel(self.racine)
        fen.title(f"Préparer pour la puce {cible.nom}")
        fen.configure(bg=Couleurs.BG_APP)
        fen.geometry(f"{px(760)}x{px(560)}")
        fen.transient(self.racine)

        tk.Label(fen, text=f"Ton programme est prêt pour la {cible.nom}",
                 bg=Couleurs.BG_APP, fg=Couleurs.TEXT_MAIN,
                 font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=16,
                                                     pady=(14, 2))
        tk.Label(fen, justify="left", wraplength=px(720),
                 bg=Couleurs.BG_APP, fg=Couleurs.TEXT_DIM,
                 font=("Segoe UI", 10),
                 text=("Les puces PICAXE se programment en BASIC à travers "
                       "leur câble de téléchargement (prise jack 3,5 mm "
                       "reliée au port USB).\n"
                       "1. Clique sur « Copier le programme » ou "
                       "« Enregistrer le .bas ».\n"
                       "2. Ouvre ton logiciel de programmation PICAXE, colle "
                       "le texte ou ouvre le fichier .bas.\n"
                       "3. Vérifie que la puce choisie est bien la "
                       f"{cible.nom}, branche le câble, puis lance le "
                       "téléchargement.\n"
                       "Astuce : la ligne « #picaxe » en tête du programme "
                       "choisit la puce automatiquement.")
                 ).pack(anchor="w", padx=16, pady=(0, 8))

        zone = scrolledtext.ScrolledText(fen, font=("Consolas", 10),
                                         bg=Couleurs.BG_PANEL,
                                         fg=Couleurs.TEXT_MAIN,
                                         insertbackground="white",
                                         relief="flat", bd=0)
        zone.insert("1.0", code)
        zone.config(state="disabled")
        zone.pack(fill="both", expand=True, padx=16)

        barre = tk.Frame(fen, bg=Couleurs.BG_APP)
        barre.pack(fill="x", padx=16, pady=12)
        style = dict(relief="flat", bd=0, padx=14, pady=6, fg="white",
                     font=("Segoe UI", 10, "bold"), cursor="hand2")

        def copier():
            fen.clipboard_clear()
            fen.clipboard_append(code)
            self._log("✓ Programme BASIC copié dans le presse-papiers", "ok")
            b_copier.config(text="✓ Copié")

        def enregistrer():
            f = filedialog.asksaveasfilename(
                parent=fen, title="Enregistrer le programme BASIC",
                defaultextension=".bas", initialfile=fichier_bas.name,
                initialdir=str(fichier_bas.parent),
                filetypes=[("BASIC PICAXE", "*.bas"), ("Tous", "*.*")])
            if f:
                Path(f).write_text(code, encoding="utf-8")
                self._log(f"✓ Programme enregistré : {f}", "ok")

        b_copier = tk.Button(barre, text="⧉ Copier le programme",
                             bg=Couleurs.PRIMARY, command=copier, **style)
        b_copier.pack(side="left")
        tk.Button(barre, text="▣ Enregistrer le .bas", bg=Couleurs.SUCCESS,
                  command=enregistrer, **style).pack(side="left", padx=8)
        tk.Button(barre, text="Fermer", bg=Couleurs.BG_PANEL_2,
                  command=fen.destroy, **style).pack(side="right")
        self._zone_compilateur_picaxe(fen, cible, code, style)
        self._log(f"→ Programme BASIC prêt ({cible.nom}) — "
                  "copie-le ou enregistre-le pour le transférer", "info")

    def _zone_compilateur_picaxe(self, fen, cible, code, style):
        """Vérifier et envoyer avec le compilateur PICAXE officiel déjà
        installé sur l'ordinateur (jamais fourni avec Français'Script)."""
        import threading
        from .backends import compilateur_picaxe as cp
        from .preferences import charger_preferences, sauver_preferences

        cadre = tk.Frame(fen, bg=Couleurs.BG_PANEL)
        cadre.pack(fill="x", padx=16, pady=(0, 12))
        etat = tk.Label(cadre, bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_DIM,
                        font=("Segoe UI", 9), justify="left", anchor="w",
                        wraplength=px(700))
        etat.pack(fill="x", padx=10, pady=(8, 4))
        ligne = tk.Frame(cadre, bg=Couleurs.BG_PANEL)
        ligne.pack(fill="x", padx=10, pady=(0, 8))
        prefs = charger_preferences()
        reglages = prefs.setdefault("picaxe", {})
        exe = {"chemin": cp.chercher(cible.nom, reglages.get("dossier", ""))}

        def afficher_etat():
            if exe["chemin"]:
                etat.config(text=f"Compilateur officiel trouvé : {exe['chemin']}\n"
                                 "Tu peux vérifier le programme, puis l'envoyer "
                                 "directement dans la puce par le câble.",
                            fg=Couleurs.TEXT_DIM)
            else:
                etat.config(text="Compilateur officiel non trouvé. S'il est "
                                 "installé avec ton logiciel PICAXE, indique son "
                                 "dossier (celui qui contient "
                                 f"« {cp.NOMS[cible.nom]} ») pour vérifier et "
                                 "envoyer d'ici.", fg=Couleurs.TEXT_MUTED)
            for b in (b_verif, b_envoi):
                b.config(state="normal" if exe["chemin"] else "disabled")

        def choisir_dossier():
            d = filedialog.askdirectory(parent=fen, title="Dossier des "
                                        "compilateurs PICAXE")
            if d:
                reglages["dossier"] = d
                sauver_preferences(prefs)
                exe["chemin"] = cp.chercher(cible.nom, d)
                afficher_etat()

        def en_tache(fonction, titre):
            for b in (b_verif, b_envoi):
                b.config(state="disabled")
            etat.config(text=titre, fg=Couleurs.TEXT_MAIN)

            resultat = []

            def travail():
                resultat.append(fonction())

            def attendre():
                if not fen.winfo_exists():
                    return
                if resultat:
                    fin(resultat[0])
                else:
                    fen.after(200, attendre)

            def fin(r):
                afficher_etat()
                texte = ("✓ " if r.ok else "✗ ") + r.message
                if r.ligne:
                    texte += f" (ligne {r.ligne} du BASIC)"
                etat.config(text=texte, fg=Couleurs.SUCCESS if r.ok
                            else Couleurs.DANGER)
                self._log(f"PICAXE : {texte}", "ok" if r.ok else "err")
            threading.Thread(target=travail, daemon=True).start()
            fen.after(200, attendre)

        def verifier():
            en_tache(lambda: cp.verifier(exe["chemin"], code),
                     "Vérification par le compilateur officiel…")

        def envoyer():
            port = choix_port.get().strip()
            reglages["port"] = port
            sauver_preferences(prefs)
            en_tache(lambda: cp.envoyer(exe["chemin"], code, port),
                     f"Envoi dans la {cible.nom} par {port}… (si rien ne se "
                     "passe, coupez puis remettez l'alimentation de la carte)")

        def rafraichir_ports():
            ports = cp.ports_series()
            choix_port.config(values=ports)
            if not choix_port.get() and ports:
                choix_port.set(ports[0])

        tk.Button(ligne, text="▤ Dossier…", bg=Couleurs.BG_PANEL_2,
                  command=choisir_dossier, **style).pack(side="left")
        b_verif = tk.Button(ligne, text="✓ Vérifier", bg=Couleurs.PRIMARY,
                            command=verifier, **style)
        b_verif.pack(side="left", padx=8)
        tk.Label(ligne, text="Port du câble :", bg=Couleurs.BG_PANEL,
                 fg=Couleurs.TEXT_DIM, font=("Segoe UI", 9)).pack(side="left")
        choix_port = ttk.Combobox(ligne, width=14)
        choix_port.set(reglages.get("port", ""))
        choix_port.pack(side="left", padx=4)
        tk.Button(ligne, text="Actualiser", bg=Couleurs.BG_PANEL_2,
                  command=rafraichir_ports, **style).pack(side="left")
        b_envoi = tk.Button(ligne, text="⬆ Envoyer dans la puce",
                            bg=Couleurs.SUCCESS, command=envoyer, **style)
        b_envoi.pack(side="left", padx=8)
        rafraichir_ports()
        afficher_etat()

    def _apercu_pic(self, cible):
        """F6 sur PIC16 : puce simulée, LED, boutons, terminal série."""
        resultat = self._compiler()
        if not resultat:
            return
        from .simulateur_pic_fenetre import SimulateurPIC
        if getattr(self, "simulateur_pic", None):
            self.simulateur_pic.fermer()
        self._log_titre(f"Simulation {cible.nom}")
        self.simulateur_pic = SimulateurPIC(
            self.racine, cible.nom, resultat,
            sortie=lambda m: self._log(m, "err" if m.startswith("✗")
                                       else "info"))
        self.simulateur_pic.ouvrir()
        self._maj_bouton_stop()

    def _relever_simulation(self):
        import queue
        sim = getattr(self, "simulateur", None)
        try:
            while True:
                m = self._file_sim.get_nowait()
                self._log(m, "err" if m.startswith("✗") else "info")
        except queue.Empty:
            pass
        if sim and sim.fen is not None:
            self.racine.after(80, self._relever_simulation)

    def _installer_uf2(self, cible):
        """Pico : copie du firmware .uf2 sur le lecteur BOOTSEL."""
        import threading
        import queue
        from .backends.flasheur_esp32 import (installer_uf2, FIRMWARE_PICO,
                                              PAGE_FIRMWARE_PICO)
        nom = FIRMWARE_PICO.get(cible.nom, "RPI_PICO")
        if not messagebox.askokcancel(
                "Installer MicroPython sur le Pico",
                f"Carte : {cible.modele}\n\n"
                f"1. Télécharge le firmware « {nom} » (fichier .uf2) sur\n"
                f"   {PAGE_FIRMWARE_PICO}{nom}/\n"
                "2. Débranche le Pico, maintiens le bouton BOOTSEL et\n"
                "   rebranche-le : un lecteur USB apparaît.\n\n"
                "Choisir le fichier .uf2 maintenant ?"):
            return
        fichier = filedialog.askopenfilename(
            title=f"Firmware MicroPython {nom}",
            filetypes=[("Firmware Pico", "*.uf2"), ("Tous", "*.*")])
        if not fichier:
            return
        self._log_titre("Installation de MicroPython (Pico)")
        file = queue.Queue()

        def travail():
            ok = installer_uf2(fichier, cible.nom, journal=file.put)
            file.put(("fin", ok))

        def suivre():
            try:
                while True:
                    m = file.get_nowait()
                    if isinstance(m, tuple):
                        self._statut("MicroPython installé" if m[1]
                                     else "Installation échouée", ok=m[1])
                        return
                    self._log(m, "err" if m.startswith("✗") else
                              "ok" if m.startswith("✓") else "info")
            except queue.Empty:
                pass
            self.racine.after(80, suivre)

        threading.Thread(target=travail, daemon=True).start()
        suivre()

    def _dialogue_installer_micropython(self):
        """Installe MicroPython sur une carte vierge (esptool ou .uf2)."""
        import threading
        import queue
        import webbrowser
        cible = obtenir_cible(self.modele_actuel.get())
        if cible and cible.famille == Famille.RP2:
            self._installer_uf2(cible)
            return
        from .backends.flasheur_esp32 import (
            installer_micropython, PUCE_PAR_CIBLE, FIRMWARE_CONSEILLE,
            PAGE_FIRMWARES)
        self._arreter_esp32()
        port = self._choisir_port_esp32(forcer=True)
        if not port:
            return
        puce = PUCE_PAR_CIBLE.get(self.modele_actuel.get(), "esp32")
        conseil = FIRMWARE_CONSEILLE[puce]
        if self.modele_actuel.get() == "ESP32-JC3248W535":
            self._installer_firmware_ecran(port)
            return
        if not messagebox.askokcancel(
                "Installer MicroPython",
                f"Carte : {self.modele_actuel.get()}  (puce {puce})\n"
                f"Port : {port}\n\n"
                f"Il faut le firmware « {conseil} » (fichier .bin),\n"
                f"téléchargé sur {PAGE_FIRMWARES}\n\n"
                "⚠ Tout le contenu actuel de la carte sera effacé.\n\n"
                "Choisir le fichier .bin maintenant ?"):
            return
        fichier = filedialog.askopenfilename(
            title=f"Firmware MicroPython {conseil}",
            filetypes=[("Firmware ESP32", "*.bin")])
        if not fichier:
            if messagebox.askyesno("Firmware", "Ouvrir la page de "
                                   "téléchargement de MicroPython ?"):
                webbrowser.open(PAGE_FIRMWARES + conseil + "/")
            return
        self._log_titre("Installation de MicroPython")
        file = queue.Queue()

        def travail():
            ok = installer_micropython(port, fichier, puce,
                                       journal=lambda m: file.put(m))
            file.put(("fin", ok))

        def suivre():
            try:
                while True:
                    m = file.get_nowait()
                    if isinstance(m, tuple):
                        self._statut("MicroPython installé" if m[1]
                                     else "Installation échouée", ok=m[1])
                        return
                    self._log(m, "err" if m.startswith("✗") else
                              "ok" if m.startswith("✓") else "info")
            except queue.Empty:
                pass
            self.racine.after(80, suivre)

        threading.Thread(target=travail, daemon=True).start()
        suivre()

    # ─────────────────────────────────────────────────────────────
    # Modes visuels : Blocs / Designer / Câblage
    # ─────────────────────────────────────────────────────────────

    def _maj_boutons_modes(self):
        for code, btn in self.boutons_modes.items():
            actif = code == self.mode_actif
            btn.config(bg=Couleurs.PRIMARY if actif else Couleurs.BG_PANEL,
                       fg="white" if actif else Couleurs.TEXT_DIM)

    @staticmethod
    def _taille_ram(octets: int) -> str:
        if octets >= 1024 * 1024:
            return f"{octets / 1048576:g} Mo"
        if octets >= 4096:
            return f"{octets // 1024} Ko"
        return f"{octets} octets"

    def _cle_mode(self, mode: str) -> str:
        """Le mode Designer dépend de la cible : écran tactile ou PC."""
        if mode == "designer":
            cible = obtenir_cible(self.modele_actuel.get())
            if cible and cible.capacites.supports_ui_lvgl:
                return "designer_ecran"
            if cible and cible.famille != Famille.PC:
                return "montage"          # cartes : platine d'essai
        return mode

    def _changer_mode(self, mode: str):
        cle = self._cle_mode(mode)
        if mode == self.mode_actif and cle == getattr(self, "cle_active",
                                                      mode):
            if mode == "cablage":
                self._actualiser_cablage()
            return
        # Cacher le mode courant
        if self.mode_actif == "editeur":
            self.frame_editeur.pack_forget()
        else:
            self.frames_modes[self.cle_active].pack_forget()
            if self.cle_active == "montage":
                self.vues_modes["montage"].arreter()
        self.mode_actif = mode
        self.cle_active = cle
        self._maj_boutons_modes()

        if mode == "editeur":
            self.frame_editeur.pack(fill="both", expand=True)
            self.editeur.focus_set()
            self._statut("Mode Éditeur")
            return
        if cle not in self.frames_modes:
            self._creer_frame_mode(cle)
        self.frames_modes[cle].pack(fill="both", expand=True)
        if cle in ("designer", "designer_ecran"):
            self.vues_modes[cle].charger_code(self._code_editeur())
        elif cle == "montage":
            self._actualiser_montage()
        elif cle == "noeuds":
            self._noeuds_depuis_editeur()
        elif cle == "blocs":
            vue = self.vues_modes["blocs"]
            vue.cible = self.modele_actuel.get()
            code = self._code_editeur()
            if code.strip() and code != getattr(vue, "_code_transcrit",
                                                None):
                self._blocs_depuis_editeur()
        if mode == "cablage":
            self._actualiser_cablage()
        noms = {"blocs": "Blocs", "noeuds": "Nœuds", "designer": "Designer PC",
                "designer_ecran": "Designer d'écran (JC3248W535)",
                "montage": "Montage (platine simulée)",
                "cablage": "Schéma de câblage"}
        self._statut(f"Mode {noms[cle]}")

    def _creer_frame_mode(self, mode: str):
        frame = tk.Frame(self.zone_centrale, bg=Couleurs.BG_APP)
        bandeau = tk.Frame(frame, bg=Couleurs.BG_PANEL_2, height=px(34))
        bandeau.pack(fill="x")
        bandeau.pack_propagate(False)
        aides = {
            "blocs": "Ton programme en blocs · clic droit pour éditer une "
                     "valeur · glisser pour réorganiser",
            "designer": "Fenêtre à composer, synchronisée avec "
                        "l'éditeur · double-clic sur un bouton = écrire son "
                        "code",
            "designer_ecran": "Écran tactile synchronisé avec l'éditeur · "
                              "rendu identique à F6 et à la carte",
            "montage": "Montage déduit du code · ▶ Simuler : presse les "
                       "boutons, tourne les potentiomètres · glisser = "
                       "déplacer un composant",
            "cablage": "Schéma déduit du code de l'éditeur (broches, "
                       "composants, nomenclature).",
            "noeuds": "Relie les nœuds par des fils · le programme "
                      "Français'Script s'écrit tout seul dans l'onglet Code",
        }
        tk.Label(bandeau, text=aides[mode], bg=Couleurs.BG_PANEL_2,
                 fg=Couleurs.TEXT_DIM, font=("Segoe UI", 9)
                 ).pack(side="left", padx=12)
        style = dict(relief="flat", bd=0, padx=12, pady=3,
                     font=("Segoe UI", 9, "bold"), cursor="hand2")
        if mode == "cablage":
            tk.Button(bandeau, text="↻ Actualiser depuis l'éditeur",
                      bg=Couleurs.PRIMARY, fg="white",
                      command=self._actualiser_cablage, **style
                      ).pack(side="right", padx=8, pady=4)
        elif mode == "montage":
            tk.Button(bandeau, text="↻ Relire le code", bg=Couleurs.PRIMARY,
                      fg="white", command=self._actualiser_montage, **style
                      ).pack(side="right", padx=8, pady=4)
        elif mode == "noeuds":
            tk.Button(bandeau, text="Voir le programme produit",
                      bg=Couleurs.PRIMARY, fg="white",
                      command=lambda: self._changer_mode("editeur"), **style
                      ).pack(side="right", padx=8, pady=4)
        elif mode not in ("designer", "designer_ecran"):   # synchronisés
            tk.Button(bandeau, text="⇤ Envoyer vers l'éditeur",
                      bg=Couleurs.SUCCESS, fg="white",
                      command=lambda: self._envoyer_vers_editeur(mode),
                      **style).pack(side="right", padx=8, pady=4)
            if mode == "blocs":
                tk.Button(bandeau, text="⇥ Transcrire le code de l'éditeur",
                          bg=Couleurs.PRIMARY, fg="white",
                          command=self._blocs_depuis_editeur, **style
                          ).pack(side="right", padx=(8, 0), pady=4)

        contenu = tk.Frame(frame, bg=Couleurs.BG_APP)
        contenu.pack(fill="both", expand=True)

        def memoriser(code, m=mode):
            self.code_visuel[m] = code

        if mode == "designer":
            from .designer_fenetre import DesignerFenetre
            vue = DesignerFenetre(contenu,
                                  on_code_change=self._code_depuis_designer,
                                  on_aller_au_code=self._aller_a_fonction)
        elif mode == "designer_ecran":
            from .designer_ecran import DesignerEcran
            vue = DesignerEcran(contenu,
                                on_code_change=self._code_depuis_designer,
                                on_aller_au_code=self._aller_a_fonction)
        elif mode == "montage":
            from .vue_montage import VueMontage
            vue = VueMontage(contenu)
        elif mode == "noeuds":
            from .vue_noeuds import VueNoeuds
            vue = VueNoeuds(contenu, on_code_change=self._code_depuis_noeuds,
                            fonctions_carte=self._fonctions_carte,
                            cible_nom=lambda: self.modele_actuel.get())
        elif mode == "blocs":
            vue = VueBlocs(contenu, on_code_change=memoriser)
            self.code_visuel[mode] = vue.generer_code()
        else:
            vue = VueCablage(contenu, code=self._code_editeur())
        self.frames_modes[mode] = frame
        self.vues_modes[mode] = vue

    def _code_editeur(self) -> str:
        return self.editeur.get("1.0", "end-1c")

    # ── mode Nœuds ───────────────────────────────────────────────────
    def _fonctions_carte(self):
        cible = obtenir_cible(self.modele_actuel.get())
        if not cible:
            return None
        fns = set(cible.fonctions_natives())
        if cible.capacites.supports_texte:
            fns.add("texte")
        return fns

    def _noeuds_depuis_editeur(self):
        """Retrouve le schéma rangé dans le programme de l'éditeur."""
        from .vue_noeuds import graphe_depuis_code, graphe_vide
        vue = self.vues_modes["noeuds"]
        code = self._code_editeur()
        g = graphe_depuis_code(code)
        self._noeuds_remplace_ok = g is not None
        if g is None:
            # programme sans schéma : il ne sera remplacé qu'après accord
            utile = [l for l in code.splitlines()
                     if l.strip() and not l.strip().startswith("#")]
            self._noeuds_remplace_ok = not utile
            g = graphe_vide()
        if json.dumps(g, sort_keys=True) != getattr(vue, "_dernier", None):
            vue.charger(g)
            vue._dernier = json.dumps(g, sort_keys=True)
        else:
            vue.construire_palette()

    def _code_depuis_noeuds(self, code: str):
        """Le schéma a changé : réécrit le programme de l'éditeur."""
        if not getattr(self, "_noeuds_remplace_ok", True):
            if not messagebox.askyesno(
                    "Mode Nœuds",
                    "Ce programme a été écrit en texte, sans schéma de nœuds."
                    "\n\nLe mode Nœuds va le remplacer par le programme "
                    "construit avec les nœuds. Continuer ?\n\n(Non garde "
                    "ton programme ; tu peux d'abord l'enregistrer sous un "
                    "autre nom.)", parent=self.racine):
                return
            self._noeuds_remplace_ok = True
        from .vue_noeuds import graphe_depuis_code
        vue = self.vues_modes.get("noeuds")
        if vue is not None:
            vue._dernier = json.dumps(graphe_depuis_code(code), sort_keys=True)
        self.editeur.delete("1.0", "end")
        self.editeur.insert("1.0", code)
        self.projet_modifie = True
        self._on_editor_change()
        self._maj_titre_fichier()

    def _actualiser_montage(self):
        vue = self.vues_modes.get("montage")
        cible = obtenir_cible(self.modele_actuel.get())
        if vue and cible:
            vue.charger_code(self._code_editeur(), cible)

    def _blocs_depuis_editeur(self):
        """Transcrit le programme de l'éditeur en blocs.
        Appelé automatiquement en entrant en mode Blocs si l'éditeur a
        changé, ou à la demande par le bouton « Transcrire ». Si les blocs
        existent déjà et sont différents, on demande confirmation."""
        vue = self.vues_modes.get("blocs")
        if vue is None:
            return
        code = self._code_editeur()
        deja = getattr(vue, "_code_transcrit", None)
        # confirmation seulement à la demande explicite quand des blocs
        # existent ET ne viennent pas d'une transcription automatique
        if vue.blocs and deja is None and not messagebox.askyesno(
                "Transcrire le code",
                "Remplacer les blocs actuels par la transcription du "
                "programme de l\'éditeur ?"):
            return
        try:
            avert = vue.charger_code(code)
        except Exception as e:
            self._log(f"✗ Transcription en blocs impossible : {e}", "err")
            self._statut("Blocs : le programme contient une erreur",
                         ok=False)
            return
        vue._code_transcrit = code
        self._log(f"Programme transcrit en {len(vue.blocs)} blocs"
                  + (f" ({'; '.join(avert)})" if avert else ""), "ok")
        self._statut(f"Blocs : {len(vue.blocs)} blocs transcrits")

    def _code_depuis_designer(self, code: str):
        """Le Designer a réécrit le bloc Interface : on met l'éditeur à
        jour (même fichier, annulable par Ctrl+Z)."""
        if code == self._code_editeur():
            return
        haut = self.editeur.yview()[0]
        try:
            self.editeur.edit_separator()
        except tk.TclError:
            pass
        self.editeur.delete("1.0", "end")
        self.editeur.insert("1.0", code)
        try:
            self.editeur.edit_separator()
        except tk.TclError:
            pass
        self.editeur.yview_moveto(haut)
        self._on_editor_change()
        self.projet_modifie = True

    def _aller_a_fonction(self, nom: str, code: str):
        """Double-clic dans le Designer : on écrit le code de l'événement."""
        from .designer_modele import ligne_de_fonction
        self._code_depuis_designer(code)
        self._changer_mode("editeur")
        n = ligne_de_fonction(self._code_editeur(), nom)
        if n:
            self.editeur.mark_set("insert", f"{n + 1}.end")
            self.editeur.see(f"{n}.0")
            self.editeur.tag_remove("fs_repere", "1.0", "end")
            self.editeur.tag_add("fs_repere", f"{n}.0", f"{n + 1}.end")
            self.editeur.tag_configure("fs_repere", background="#3b3470")
            self.racine.after(2500, lambda: self.editeur.tag_remove(
                "fs_repere", "1.0", "end"))
        self.editeur.focus_set()
        self._statut(f"Code de l'événement : {nom}()")

    def _actualiser_cablage(self):
        vue = self.vues_modes.get("cablage")
        if vue:
            vue.charger_code(self._code_editeur())
            nb = len(vue.schema.broches)
            self._statut(f"Câblage : {nb} broche(s) — {vue.schema.titre}")

    def _envoyer_vers_editeur(self, mode: str):
        code = self.code_visuel.get(mode, "")
        if not code.strip():
            return
        if self.projet_modifie and not messagebox.askyesno(
                "Remplacer le code ?",
                "Le code de l'éditeur a été modifié.\n"
                "Le remplacer par celui généré visuellement ?"):
            return
        self.editeur.delete("1.0", "end")
        self.editeur.insert("1.0", code)
        self._on_editor_change()
        # Le code importé est un NOUVEAU programme : on le détache du
        # fichier ouvert, sinon Ctrl+S écraserait ce fichier.
        self.fichier_actuel = None
        self.label_fichier.config(text="☰ (non enregistré)")
        self.label_projet.config(text=f"(depuis {mode})")
        self.projet_modifie = True
        self._detecter_cible_dans_code()
        self._changer_mode("editeur")
        self._log(f"Code importé depuis le mode {mode} "
                  f"({len(code.splitlines())} lignes)", "ok")

    # ─────────────────────────────────────────────────────────────
    # Menus
    # ─────────────────────────────────────────────────────────────

    def _menu_fichier(self, event):
        menu = tk.Menu(self.racine, tearoff=0,
                       bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MAIN,
                       activebackground=Couleurs.PRIMARY,
                       activeforeground="white")
        menu.add_command(label="Nouveau projet…  (Ctrl+N)",
                         command=self._nouveau_projet)
        menu.add_command(label="Nouveau fichier vide",
                         command=lambda: self._confirmer_abandon()
                         and self._nouveau_rapide())
        menu.add_command(label="Ouvrir…  (Ctrl+O)", command=self._ouvrir_projet)
        menu.add_command(label="Sauvegarder  (Ctrl+S)", command=self._sauvegarder)
        menu.add_separator()
        menu.add_command(label="Quitter", command=self.racine.quit)
        menu.tk_popup(event.x_root, event.y_root)

    def _menu_compilation(self, event):
        menu = tk.Menu(self.racine, tearoff=0,
                       bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MAIN,
                       activebackground=Couleurs.PRIMARY,
                       activeforeground="white")
        menu.add_command(label="Compiler  (F5)", command=self._compiler)
        menu.add_command(label="Compiler + Flasher  (F9)",
                         command=self._compiler_et_flasher)
        menu.add_command(label="Aperçu sans carte (simulation)  (F6)",
                         command=self._apercu)
        menu.add_command(label="Arrêter le programme  (Ctrl+F2)",
                         command=self._arreter_execution)
        menu.add_separator()
        menu.add_command(label="ESP32 / Pico : choisir le port…",
                         command=lambda: self._choisir_port_esp32(forcer=True))
        menu.add_command(label="ESP32 / Pico : installer MicroPython…",
                         command=self._dialogue_installer_micropython)
        menu.add_separator()
        menu.add_checkbutton(
            label="PIC : alimenter le montage par le PICkit (5 V)",
            variable=self.var_alim_pickit)
        menu.add_command(label="PIC : vérifier MPLAB X / PICkit 3",
                         command=self._verifier_pickit)
        menu.tk_popup(event.x_root, event.y_root)

    def _ouvrir_assistant_ia(self):
        """Ouvre le dialogue d'assistance par IA (Ctrl+I)."""
        from .dialogue_ia import DialogueIA
        DialogueIA(
            parent=self.racine,
            cible_actuelle=self._cible_actuelle(),
            inserer_code=self._inserer_dans_editeur,
            journal=lambda msg: self._log(msg, "info"))

    def _cible_actuelle(self):
        """Renvoie la Cible sélectionnée dans la barre du haut."""
        return obtenir_cible(self.modele_actuel.get())

    def _inserer_dans_editeur(self, code: str):
        """Insère un morceau de code au curseur dans l'éditeur."""
        try:
            self.editeur.insert("insert", code)
            self.editeur.focus_set()
            self._on_editor_change()
        except Exception as e:
            self._log(f"Impossible d'insérer le code : {e}", "err")

    def _mode_emploi(self):
        """Ouvre le mode d'emploi PDF dans le lecteur de l'ordinateur."""
        self._ouvrir_pdf("Francais_Script_mode_emploi.pdf", "Mode d'emploi")

    def _livre(self):
        """Ouvre le livre d'apprentissage PDF."""
        self._ouvrir_pdf("Francais_Script_livre_apprentissage.pdf",
                         "Livre d'apprentissage")

    def _ouvrir_pdf(self, fichier, titre):
        import os
        import sys
        from .chemins import dossier_ressources
        pdf = dossier_ressources() / "ressources" / fichier
        if not pdf.exists():
            messagebox.showerror(titre, f"Fichier introuvable :\n{pdf}")
            return
        try:
            if sys.platform == "win32":
                os.startfile(str(pdf))
            else:
                import webbrowser
                webbrowser.open(pdf.as_uri())
            self._statut(f"{titre} ouvert")
        except OSError as e:
            messagebox.showerror(titre,
                                 f"Impossible d'ouvrir le PDF :\n{e}\n\n"
                                 f"Il se trouve ici :\n{pdf}")

    def _menu_aide(self, event):
        menu = tk.Menu(self.racine, tearoff=0,
                       bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MAIN,
                       activebackground=Couleurs.PRIMARY,
                       activeforeground="white")
        menu.add_command(label="Mode d'emploi (PDF)  (F1)",
                         command=self._mode_emploi)
        menu.add_separator()
        menu.add_command(
            label="Associer les fichiers .fsp à Français'Script",
            command=self._associer_fsp)
        menu.add_command(
            label="Ouvrir le dossier des projets",
            command=self._ouvrir_dossier_projets)
        menu.add_separator()
        menu.add_command(label="À propos",
                         command=lambda: messagebox.showinfo(
                             "À propos de Français'Script",
                             "Français'Script 10\n\n"
                             "Compilateur multi-cibles :\n"
                             "• PC (Python / Tkinter, fenêtres façon VB)\n"
                             "• ESP32 (MicroPython / LVGL)\n"
                             "• Raspberry Pi Pico (RP2040 / RP2350)\n"
                             "• PIC 16F et 12F629/675/683 (assembleur et "
                             "simulateur intégrés, PICkit 3)\n\n"
                             "Mode d'emploi : F1\n\n"
                             "Créé par Fabrice avec Claude."))
        menu.tk_popup(event.x_root, event.y_root)

    # ─────────────────────────────────────────────────────────────
    # Lancement
    # ─────────────────────────────────────────────────────────────

    def _associer_fsp(self):
        try:
            messagebox.showinfo("Fichiers .fsp",
                                chemins.associer_extension_fsp())
        except Exception as e:
            messagebox.showerror("Fichiers .fsp", f"Association impossible : {e}")

    def _ouvrir_dossier_projets(self):
        import os, subprocess, sys
        d = chemins.dossier_utilisateur()
        if sys.platform == "win32":
            os.startfile(d)
        else:
            subprocess.Popen(["xdg-open", str(d)])

    def _erreur_interne(self, type_exc, valeur, tb):
        """Exception dans un callback Tk : journal + message, sans crash."""
        import traceback, datetime
        texte = "".join(traceback.format_exception(type_exc, valeur, tb))
        journal = chemins.dossier_utilisateur() / "erreurs.log"
        try:
            with open(journal, "a", encoding="utf-8") as f:
                f.write(f"\n=== {datetime.datetime.now():%Y-%m-%d %H:%M:%S}"
                        f" ===\n{texte}")
        except OSError:
            pass
        try:
            self._log(f"✗ Erreur interne : {valeur}", "err")
        except Exception:
            pass
        messagebox.showerror(
            "Erreur interne",
            f"{type_exc.__name__} : {valeur}\n\n"
            f"Le détail est enregistré dans :\n{journal}")

    def lancer(self):
        """Lance la boucle principale de l'IDE."""
        def quitter():
            self._arreter_execution()
            self.racine.destroy()
        self.racine.protocol("WM_DELETE_WINDOW", quitter)
        self.racine.mainloop()


def main(args=None):
    """Point d'entrée : lance l'IDE, éventuellement sur un fichier .fsp."""
    import sys
    args = sys.argv[1:] if args is None else args
    ide = IDEFrancaisScript()
    fichiers = [Path(a) for a in args if a.lower().endswith(".fsp")]
    if fichiers and fichiers[0].exists():
        ide.racine.after(100, lambda: ide._ouvrir_fichier(fichiers[0]))
    ide.lancer()


if __name__ == "__main__":
    main()
