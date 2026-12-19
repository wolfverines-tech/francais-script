"""
Français'Script 11 — l'atelier simplifié
=========================================

Une interface plus simple que celle de la version 10 :

- en haut, une barre de boutons : fichier, puis Lancer et le pas à pas ;
- au centre, le code ; en dessous, la console (messages, sortie du
  programme, saisie) ; à droite, les variables ;
- les autres outils sont des panneaux qu'on ouvre par le menu Affichage :
  Nœuds, Montage simulé, Exemples, Ma carte, Code produit ;
- thème clair ou foncé (menu Affichage › Thème) ;
- exécution pas à pas sur PC : la ligne en cours est surlignée et les
  variables se mettent à jour à chaque étape ; clic dans la marge des
  numéros = point d'arrêt.

Tout le reste (compilation, cartes, envoi, simulateurs) vient de
l'atelier de la version 10 (ide_graphique.IDEFrancaisScript).
"""
from __future__ import annotations

import json
import re
import tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox, scrolledtext

from . import chemins
from . import vue_noeuds
from .echelle import px
from .ide_graphique import (IDEFrancaisScript, Couleurs, InfoBulle,
                            appliquer_coloration)
from .noyau.cible import obtenir_cible, Famille
from .pas_a_pas import instrumenter, lire_message

VERSION = "11.5"

THEMES = {
    "clair": dict(
        BG_APP="#eef0f3", BG_PANEL="#f7f8fa", BG_PANEL_2="#e6e9ee",
        BG_EDITOR="#ffffff", BG_HOVER="#dde3ea", BORDER="#cfd5dd",
        TEXT_MAIN="#1f2328", TEXT_DIM="#57606a", TEXT_MUTED="#8b949e",
        PRIMARY="#2563eb", PRIMARY_DARK="#1d4ed8", ACCENT="#b45309",
        SUCCESS="#15803d", DANGER="#dc2626", INFO="#0369a1",
        SYN_KW="#7c3aed", SYN_STR="#b45309", SYN_NUM="#047857",
        SYN_COM="#8b949e", SYN_FN="#1d4ed8", SYN_DIR="#be185d",
        SYN_NATIVE="#0e7490"),
    "fonce": dict(
        BG_APP="#1a1830", BG_PANEL="#232041", BG_PANEL_2="#2a2649",
        BG_EDITOR="#1e1b35", BG_HOVER="#322d5a", BORDER="#3d3760",
        TEXT_MAIN="#e8e5f5", TEXT_DIM="#a8a3c8", TEXT_MUTED="#6d6890",
        PRIMARY="#a78bfa", PRIMARY_DARK="#8b5cf6", ACCENT="#f59e0b",
        SUCCESS="#10b981", DANGER="#ef4444", INFO="#3b82f6",
        SYN_KW="#c084fc", SYN_STR="#fbbf24", SYN_NUM="#34d399",
        SYN_COM="#6b7280", SYN_FN="#60a5fa", SYN_DIR="#f472b6",
        SYN_NATIVE="#22d3ee"),
}
# couleurs propres à l'atelier 11
EXTRA = {
    "clair": dict(LIGNE_PAS="#fff1a8", POINT="#dc2626", CHANGE="#fde68a",
                  ERREUR_LIGNE="#fde2e1", BOUTON_FG="#1f2328"),
    "fonce": dict(LIGNE_PAS="#5b4a1d", POINT="#f87171", CHANGE="#6b5a1e",
                  ERREUR_LIGNE="#5a1f2a", BOUTON_FG="#e8e5f5"),
}


def appliquer_theme(nom: str):
    for k, v in THEMES.get(nom, THEMES["clair"]).items():
        setattr(Couleurs, k, v)
    vue_noeuds.appliquer_theme(nom)
    from . import vue_montage
    vue_montage.appliquer_theme(nom)


def _prefs():
    try:
        from .preferences import charger_preferences
        return charger_preferences()
    except Exception:
        return {}


def _sauver_pref(cle, valeur):
    try:
        from .preferences import charger_preferences, sauver_preferences
        p = charger_preferences()
        p[cle] = valeur
        sauver_preferences(p)
    except Exception:
        pass


class IDESimple(IDEFrancaisScript):
    """Atelier Français'Script 11."""

    def __init__(self, etat=None):
        prefs = _prefs()
        self.theme = (etat or {}).get("theme") or prefs.get("fs11_theme", "clair")
        appliquer_theme(self.theme)
        self.X = EXTRA[self.theme if self.theme in EXTRA else "clair"]
        self.taille = int(prefs.get("fs11_taille", 11))
        self.panneaux_actifs = dict(prefs.get("fs11_panneaux") or
                                    {"variables": True})
        self._relancer = None

        self.racine = tk.Tk()
        self.racine.title(f"Français'Script {VERSION}")
        from .echelle import initialiser
        initialiser(self.racine)
        larg = min(px(1360), self.racine.winfo_screenwidth() - 40)
        haut = min(px(860), self.racine.winfo_screenheight() - 80)
        self.racine.geometry(f"{larg}x{haut}")
        self.racine.configure(bg=Couleurs.BG_APP)
        self.racine.minsize(min(px(900), larg), min(px(600), haut))
        try:
            if chemins.fichier_icone().exists():
                self.racine.iconbitmap(default=str(chemins.fichier_icone()))
        except tk.TclError:
            pass
        self.racine.report_callback_exception = self._erreur_interne

        # état (mêmes noms que l'atelier 10 : ses méthodes servent encore)
        self.fichier_actuel = None
        self.cible_actuelle = tk.StringVar(value="PC")
        self.modele_actuel = tk.StringVar(value="PC")
        self.projet_modifie = False
        self.mode_actif = "editeur"
        self.cle_active = "editeur"
        self.var_alim_pickit = tk.BooleanVar(value=False)
        self.frames_modes, self.vues_modes, self.code_visuel = {}, {}, {}
        self.famille_ui = "PC"
        self.points_arret = set()
        self.pas = None          # état du pas à pas (None = pas en cours)
        self._lignes_py = {}     # ligne Python → ligne Français'Script
        self._anciennes_vars = {}

        self._creer_style()
        self._creer_titlebar()
        self._creer_toolbar()
        self._creer_layout_principal()
        self._creer_statusbar()
        self._configurer_raccourcis()
        self._appliquer_taille()

        if etat and etat.get("contenu") is not None:
            self.editeur.insert("1.0", etat["contenu"])
            self.fichier_actuel = etat.get("fichier")
            self._on_editor_change()
            self._detecter_cible_dans_code()
            self.editeur.edit_modified(False)
            self.editeur.edit_reset()
            self.projet_modifie = etat.get("modifie", False)
            self._maj_titre_fichier()
        else:
            self._nouveau_rapide()
        self._maj_boutons()

    # ── style ttk ────────────────────────────────────────────────────
    def _creer_style(self):
        super()._creer_style()
        s = ttk.Style()
        C = Couleurs
        s.configure("FS.TNotebook", background=C.BG_APP, borderwidth=0,
                    tabmargins=(4, 4, 4, 0))
        s.configure("FS.TNotebook.Tab", background=C.BG_PANEL_2,
                    foreground=C.TEXT_DIM, padding=(px(12), px(4)),
                    font=("Segoe UI", 9), borderwidth=0)
        s.map("FS.TNotebook.Tab",
              background=[("selected", C.BG_EDITOR)],
              foreground=[("selected", C.TEXT_MAIN)])
        s.configure("Vars.Treeview", background=C.BG_EDITOR,
                    fieldbackground=C.BG_EDITOR, foreground=C.TEXT_MAIN,
                    rowheight=px(22), font=("Consolas", 10), borderwidth=0)
        s.configure("Vars.Treeview.Heading", background=C.BG_PANEL_2,
                    foreground=C.TEXT_DIM, font=("Segoe UI", 9, "bold"),
                    relief="flat")
        s.map("Vars.Treeview", background=[("selected", C.PRIMARY_DARK)],
              foreground=[("selected", "white")])
        for o in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
            s.configure(o, background=C.BG_PANEL_2, troughcolor=C.BG_PANEL,
                        bordercolor=C.BG_PANEL, arrowcolor=C.TEXT_DIM,
                        lightcolor=C.BG_PANEL_2, darkcolor=C.BG_PANEL_2)

    # ── menus ────────────────────────────────────────────────────────
    def _creer_titlebar(self):
        C = Couleurs
        coul = dict(bg=C.BG_PANEL, fg=C.TEXT_MAIN, tearoff=0,
                    activebackground=C.PRIMARY_DARK, activeforeground="white")
        barre = tk.Menu(self.racine, **{k: v for k, v in coul.items()
                                        if k != "tearoff"})
        self.racine.config(menu=barre)

        m = tk.Menu(barre, **coul)
        m.add_command(label="Nouveau", accelerator="Ctrl+N",
                      command=lambda: self._confirmer_abandon()
                      and self._nouveau_rapide())
        m.add_command(label="Nouveau projet guidé…",
                      command=self._nouveau_projet)
        m.add_command(label="Ouvrir…", accelerator="Ctrl+O",
                      command=self._ouvrir_projet)
        self.menu_exemples = tk.Menu(m, **coul)
        m.add_cascade(label="Exemples", menu=self.menu_exemples)
        m.add_separator()
        m.add_command(label="Enregistrer", accelerator="Ctrl+S",
                      command=self._sauvegarder)
        m.add_command(label="Enregistrer sous…",
                      command=self._sauvegarder_sous)
        m.add_separator()
        m.add_command(label="Ouvrir le dossier des projets",
                      command=self._ouvrir_dossier_projets)
        m.add_separator()
        m.add_command(label="Quitter", command=self._quitter)
        barre.add_cascade(label="Fichier", menu=m)

        m = tk.Menu(barre, **coul)
        for item in (("Annuler", "Ctrl+Z", "<<Undo>>"),
                     ("Rétablir", "Ctrl+Y", "<<Redo>>"), None,
                     ("Couper", "Ctrl+X", "<<Cut>>"),
                     ("Copier", "Ctrl+C", "<<Copy>>"),
                     ("Coller", "Ctrl+V", "<<Paste>>"), None,
                     ("Tout sélectionner", "Ctrl+A", "<<SelectAll>>")):
            if item is None:
                m.add_separator()
            else:
                m.add_command(label=item[0], accelerator=item[1],
                              command=lambda e=item[2]: self._edition(e))
        barre.add_cascade(label="Édition", menu=m)

        m = tk.Menu(barre, **coul)
        self.vars_panneaux = {}
        for cle, lib in (("variables", "Variables"),
                         ("noeuds", "Nœuds"),
                         ("montage", "Montage simulé"),
                         ("exemples", "Exemples"),
                         ("carte", "Ma carte"),
                         ("code", "Code produit")):
            v = tk.BooleanVar(value=bool(self.panneaux_actifs.get(cle)))
            self.vars_panneaux[cle] = v
            m.add_checkbutton(label=lib, variable=v,
                              command=lambda c=cle: self._basculer_panneau(c))
        m.add_separator()
        t = tk.Menu(m, **coul)
        self.var_theme = tk.StringVar(value=self.theme)
        t.add_radiobutton(label="Clair", value="clair", variable=self.var_theme,
                          command=lambda: self._changer_theme("clair"))
        t.add_radiobutton(label="Foncé", value="fonce", variable=self.var_theme,
                          command=lambda: self._changer_theme("fonce"))
        m.add_cascade(label="Thème", menu=t)
        m.add_command(label="Agrandir le texte", accelerator="Ctrl+plus",
                      command=lambda: self._changer_taille(1))
        m.add_command(label="Réduire le texte", accelerator="Ctrl+moins",
                      command=lambda: self._changer_taille(-1))
        barre.add_cascade(label="Affichage", menu=m)

        m = tk.Menu(barre, **coul)
        m.add_command(label="▶  Lancer", accelerator="F5",
                      command=self._lancer)
        m.add_command(label="⇣  Pas à pas", accelerator="Ctrl+F5",
                      command=self._lancer_pas_a_pas)
        m.add_command(label="↷  Ligne suivante", accelerator="F6",
                      command=lambda: self._ordre("suivant"))
        m.add_command(label="↘  Entrer dans la fonction", accelerator="F7",
                      command=lambda: self._ordre("pas"))
        m.add_command(label="↗  Sortir de la fonction", accelerator="Maj+F7",
                      command=lambda: self._ordre("sortir"))
        m.add_command(label="»  Continuer", accelerator="F8",
                      command=lambda: self._ordre("continuer"))
        m.add_command(label="■  Arrêter", accelerator="Ctrl+F2",
                      command=self._arreter_execution)
        m.add_separator()
        m.add_command(label="✔  Vérifier", accelerator="F9",
                      command=self._compiler)
        m.add_command(label="Simuler sans la carte",
                      command=self._apercu)
        m.add_command(label="Effacer les points d'arrêt",
                      command=self._effacer_points)
        barre.add_cascade(label="Programme", menu=m)

        m = tk.Menu(barre, **coul)
        m.add_command(label="Choisir la carte…", command=self._choisir_carte)
        m.add_separator()
        for code, icone, nom, _d, _f in self.FAMILLES_UI:
            sous = tk.Menu(m, **coul)
            for modele in self._modeles_famille(code):
                sous.add_radiobutton(
                    label=modele, variable=self.modele_actuel, value=modele,
                    command=lambda mm=modele: self._appliquer_carte(mm))
            m.add_cascade(label=f"{icone}  {nom}", menu=sous)
        m.add_separator()
        m.add_command(label="ESP32 / Pico : choisir le port…",
                      command=lambda: self._choisir_port_esp32(forcer=True))
        m.add_command(label="ESP32 / Pico : installer MicroPython…",
                      command=self._dialogue_installer_micropython)
        m.add_checkbutton(label="PIC : alimenter le montage par le PICkit (5 V)",
                          variable=self.var_alim_pickit)
        m.add_command(label="PIC : vérifier le programmateur PICkit 3",
                      command=self._verifier_pickit)
        barre.add_cascade(label="Carte", menu=m)

        m = tk.Menu(barre, **coul)
        m.add_command(label="Assistant IA…", accelerator="Ctrl+I",
                      command=self._ouvrir_assistant_ia)
        m.add_command(label="Ouvrir les fichiers .fsp avec Français'Script",
                      command=self._associer_fsp)
        barre.add_cascade(label="Outils", menu=m)

        m = tk.Menu(barre, **coul)
        m.add_command(label="Mode d'emploi (PDF)", accelerator="F1",
                      command=self._mode_emploi)
        m.add_command(label="Livre d'apprentissage (PDF)",
                      command=self._livre)
        m.add_command(label="Nouveautés de la version 11",
                      command=self._nouveautes)
        m.add_separator()
        m.add_command(label="À propos", command=self._a_propos)
        barre.add_cascade(label="Aide", menu=m)
        self.boutons_famille = {}

    # ── barre de boutons ─────────────────────────────────────────────
    def _bouton(self, parent, icone, texte, commande, couleur=None, bulle=""):
        C = Couleurs
        b = tk.Button(parent, text=f"{icone}\n{texte}", command=commande,
                      compound="top", justify="center",
                      font=("Segoe UI", 9), bg=C.BG_PANEL,
                      fg=couleur or self.X["BOUTON_FG"],
                      activebackground=C.BG_HOVER,
                      activeforeground=couleur or self.X["BOUTON_FG"],
                      disabledforeground=C.TEXT_MUTED,
                      relief="flat", bd=0, padx=px(9), pady=px(3),
                      cursor="hand2")
        b.bind("<Enter>", lambda e: b.cget("state") == "normal"
               and b.config(bg=C.BG_HOVER))
        b.bind("<Leave>", lambda e: b.config(bg=C.BG_PANEL))
        if bulle:
            InfoBulle(b, bulle)
        b.pack(side="left", padx=1, pady=px(3))
        return b

    def _creer_toolbar(self):
        C = Couleurs
        barre = tk.Frame(self.racine, bg=C.BG_PANEL)
        barre.pack(fill="x")
        tk.Frame(self.racine, bg=C.BORDER, height=1).pack(fill="x")

        def sep():
            tk.Frame(barre, bg=C.BORDER, width=1).pack(
                side="left", fill="y", padx=px(6), pady=px(8))

        self._bouton(barre, "✚", "Nouveau",
                     lambda: self._confirmer_abandon() and self._nouveau_rapide(),
                     bulle="Nouveau programme (Ctrl+N)")
        self._bouton(barre, "❐", "Ouvrir", self._ouvrir_projet,
                     bulle="Ouvrir un programme .fsp (Ctrl+O)")
        self._bouton(barre, "▣", "Enregistrer", self._sauvegarder,
                     bulle="Enregistrer (Ctrl+S)")
        sep()
        self.btn_lancer = self._bouton(
            barre, "▶", "Lancer", self._lancer, C.SUCCESS,
            "Lance le programme (F5).\nSur une carte : l'envoie à la carte.")
        self.btn_pas = self._bouton(
            barre, "⇣", "Pas à pas", self._lancer_pas_a_pas, C.PRIMARY,
            "Lance le programme ligne par ligne (Ctrl+F5).\n"
            "Sur PC seulement : la ligne en cours est surlignée,\n"
            "les variables s'affichent à droite.")
        self.btn_suivant = self._bouton(
            barre, "↷", "Ligne suivante", lambda: self._ordre("suivant"),
            bulle="Exécute la ligne surlignée et s'arrête à la suivante,\n"
                  "sans entrer dans les fonctions appelées (F6)")
        self.btn_entrer = self._bouton(
            barre, "↘", "Entrer", lambda: self._ordre("pas"),
            bulle="Si la ligne appelle une de tes fonctions,\n"
                  "s'arrête à sa première ligne (F7)")
        self.btn_sortir = self._bouton(
            barre, "↗", "Sortir", lambda: self._ordre("sortir"),
            bulle="Finit la fonction en cours et s'arrête\n"
                  "dans celle qui l'a appelée (Maj+F7)")
        self.btn_continuer = self._bouton(
            barre, "»", "Continuer", lambda: self._ordre("continuer"),
            bulle="Continue jusqu'au prochain point d'arrêt (F8).\n"
                  "Point d'arrêt : clic sur un numéro de ligne.")
        self.btn_stop = self._bouton(
            barre, "■", "Arrêter", self._arreter_execution, C.DANGER,
            "Arrête le programme ou la simulation (Ctrl+F2)")
        sep()
        self.btn_verifier = self._bouton(
            barre, "✔", "Vérifier", self._compiler,
            bulle="Vérifie le programme sans le lancer (F9)")
        self.btn_simuler = self._bouton(
            barre, "◉", "Simuler", self._apercu, C.INFO,
            "Essaie le programme sans la carte :\n"
            "puce ou carte simulée avec LED, boutons, potentiomètres")

        droite = tk.Frame(barre, bg=C.BG_PANEL)
        droite.pack(side="right", padx=px(10))
        tk.Label(droite, text="Carte", bg=C.BG_PANEL, fg=C.TEXT_DIM,
                 font=("Segoe UI", 9)).pack(anchor="e")
        self.btn_carte = tk.Button(
            droite, text="PC", command=self._choisir_carte,
            bg=C.BG_PANEL_2, fg=C.TEXT_MAIN, activebackground=C.BG_HOVER,
            activeforeground=C.TEXT_MAIN, font=("Segoe UI", 10, "bold"),
            relief="flat", bd=0, padx=px(12), pady=px(3), cursor="hand2")
        self.btn_carte.pack(anchor="e")
        InfoBulle(self.btn_carte, "La carte pour laquelle tu programmes.\n"
                                  "Clic pour en changer.")
        # compatibilité avec l'atelier 10
        self.label_fichier = tk.Label(barre)
        self.label_projet = tk.Label(barre)

    # ── disposition ──────────────────────────────────────────────────
    def _creer_layout_principal(self):
        C = Couleurs
        self.h_paned = tk.PanedWindow(self.racine, orient="horizontal",
                                      bg=C.BORDER, sashwidth=px(4), bd=0)
        self.h_paned.pack(fill="both", expand=True)
        # gauche : exemples
        self.panneau_exemples = self._cadre_panneau(self.h_paned, "Exemples",
                                                    "exemples")
        self._creer_arbre_exemples(self.panneau_exemples.corps)
        # centre : onglets (code, nœuds, montage) au-dessus de la console
        self.v_paned = tk.PanedWindow(self.h_paned, orient="vertical",
                                      bg=C.BORDER, sashwidth=px(4), bd=0)
        self.onglets = ttk.Notebook(self.v_paned, style="FS.TNotebook")
        self.cadre_code_ed = tk.Frame(self.onglets, bg=C.BG_EDITOR)
        self.onglets.add(self.cadre_code_ed, text="  (nouveau)  ")
        self._creer_editeur(self.cadre_code_ed)
        self.onglets.bind("<<NotebookTabChanged>>", self._onglet_change)
        bas = tk.Frame(self.v_paned, bg=C.BG_PANEL)
        self._creer_console(bas)
        self.v_paned.add(self.onglets, stretch="always", minsize=px(200))
        self.v_paned.add(bas, stretch="never", minsize=px(90),
                         height=px(200))
        # droite : variables, carte
        self.d_paned = tk.PanedWindow(self.h_paned, orient="vertical",
                                      bg=C.BORDER, sashwidth=px(4), bd=0)
        self.panneau_variables = self._cadre_panneau(self.d_paned,
                                                     "Variables", "variables")
        self._creer_variables(self.panneau_variables.corps)
        self.panneau_carte = self._cadre_panneau(self.d_paned, "Ma carte",
                                                 "carte")
        self.ressources_frame = tk.Frame(self.panneau_carte.corps,
                                         bg=C.BG_PANEL)
        self.ressources_frame.pack(fill="x", padx=px(12), pady=px(6))
        tk.Button(self.panneau_carte.corps, text="Changer de carte…",
                  command=self._choisir_carte, bg=C.BG_PANEL_2,
                  fg=C.TEXT_MAIN, relief="flat", bd=0, padx=10, pady=4,
                  cursor="hand2").pack(anchor="w", padx=px(12), pady=px(6))
        self._remplir_exemples()
        self._placer_panneaux()
        for cle in ("noeuds", "montage", "code"):
            if self.panneaux_actifs.get(cle):
                self._basculer_panneau(cle, sauver=False)

    def _cadre_panneau(self, parent, titre, cle):
        C = Couleurs
        f = tk.Frame(parent, bg=C.BG_PANEL)
        tete = tk.Frame(f, bg=C.BG_PANEL_2)
        tete.pack(fill="x")
        tk.Label(tete, text=titre, bg=C.BG_PANEL_2, fg=C.TEXT_MAIN,
                 font=("Segoe UI", 9, "bold")).pack(side="left", padx=px(10),
                                                    pady=px(3))
        x = tk.Label(tete, text="✕", bg=C.BG_PANEL_2, fg=C.TEXT_DIM,
                     font=("Segoe UI", 9), cursor="hand2")
        x.pack(side="right", padx=px(8))
        x.bind("<Button-1>", lambda e: (self.vars_panneaux[cle].set(False),
                                        self._basculer_panneau(cle)))
        InfoBulle(x, "Fermer le panneau (Affichage pour le rouvrir)")
        f.corps = tk.Frame(f, bg=C.BG_PANEL)
        f.corps.pack(fill="both", expand=True)
        return f

    def _placer_panneaux(self):
        """Place les panneaux latéraux selon le menu Affichage."""
        for w in self.h_paned.panes():
            self.h_paned.forget(w)
        for w in self.d_paned.panes():
            self.d_paned.forget(w)
        ex = self.vars_panneaux["exemples"].get()
        va = self.vars_panneaux["variables"].get()
        ca = self.vars_panneaux["carte"].get()
        if ex:
            self.h_paned.add(self.panneau_exemples, width=px(230),
                             minsize=px(150), stretch="never")
        self.h_paned.add(self.v_paned, stretch="always", minsize=px(400))
        if va or ca:
            if va:
                self.d_paned.add(self.panneau_variables, stretch="always",
                                 minsize=px(120))
            if ca:
                self.d_paned.add(self.panneau_carte, stretch="always",
                                 minsize=px(120))
            self.h_paned.add(self.d_paned, width=px(300), minsize=px(200),
                             stretch="never")

    def _basculer_panneau(self, cle, sauver=True):
        actif = self.vars_panneaux[cle].get()
        if cle in ("exemples", "variables", "carte"):
            self._placer_panneaux()
        elif cle == "code":
            if actif:
                self.onglets_bas.add(self.cadre_produit, text="  Code produit  ")
            else:
                self.onglets_bas.forget(self.cadre_produit)
        else:                                   # noeuds, montage : onglets
            if actif:
                self._ouvrir_onglet(cle)
            else:
                self._fermer_onglet(cle)
        if sauver:
            self.panneaux_actifs = {k: v.get()
                                    for k, v in self.vars_panneaux.items()}
            _sauver_pref("fs11_panneaux", self.panneaux_actifs)

    # ── exemples ─────────────────────────────────────────────────────
    def _creer_arbre_exemples(self, parent):
        C = Couleurs
        s = ttk.Style()
        s.configure("Exemples.Treeview", background=C.BG_PANEL,
                    fieldbackground=C.BG_PANEL, foreground=C.TEXT_MAIN,
                    borderwidth=0, rowheight=px(22), font=("Segoe UI", 9))
        s.map("Exemples.Treeview", background=[("selected", C.PRIMARY_DARK)],
              foreground=[("selected", "white")])
        s.layout("Exemples.Treeview",
                 [("Treeview.treearea", {"sticky": "nswe"})])
        self.arbre_exemples = ttk.Treeview(parent, show="tree",
                                           style="Exemples.Treeview",
                                           selectmode="browse")
        self.arbre_exemples.pack(fill="both", expand=True, padx=(4, 0),
                                 pady=4)
        self.arbre_exemples.bind("<<TreeviewSelect>>", self._exemple_choisi)
        self._chemins_exemples = {}

    @staticmethod
    def _joli_nom(chemin):
        nom = Path(chemin)
        if nom.stem.endswith("_noeuds"):
            nom = nom.with_name(nom.stem[:-len("_noeuds")] + ".fsp")
        n = nom.stem.replace("_", " ")
        n = re.sub(r"^(picaxe|pico|pic|linux)\s+", "", n)
        n = re.sub(r"\s+(\d+m2|pic\d+\w*|esp32|microbit|pc|raspberry|"
                   r"orangepi|12f675)$", "", n)
        return n[:1].upper() + n[1:]

    def _remplir_exemples(self):
        """Chaque exemple, puis juste dessous sa version en nœuds."""
        a = self.arbre_exemples
        a.delete(*a.get_children())
        self.menu_exemples.delete(0, "end")
        self._chemins_exemples = {}
        C = Couleurs
        groupes = self._exemples_par_famille()
        for code, icone, nom, _d, _f in self.FAMILLES_UI:
            fichiers = groupes.get(code, [])
            if not fichiers:
                continue
            noms = {f.name for f in fichiers}
            codes = [f for f in fichiers if not f.stem.endswith("_noeuds")]
            seuls = [f for f in fichiers if f.stem.endswith("_noeuds") and
                     f.name.replace("_noeuds.fsp", ".fsp") not in noms]
            noeud = a.insert("", "end", open=False,
                             text=f"{icone}  {nom}  ({len(codes) + len(seuls)})")
            sous = tk.Menu(self.menu_exemples, tearoff=0, bg=C.BG_PANEL,
                           fg=C.TEXT_MAIN, activebackground=C.PRIMARY_DARK,
                           activeforeground="white")
            for f in sorted(codes + seuls, key=lambda x: self._joli_nom(x)):
                jumeau = f.with_name(f.stem + "_noeuds.fsp")
                en_noeuds = f.stem.endswith("_noeuds")
                titre = self._joli_nom(f)
                iid = a.insert(noeud, "end", open=True,
                               text=f"  {titre}" + ("  (nœuds)" if en_noeuds
                                                    else ""))
                self._chemins_exemples[iid] = f
                sous.add_command(label=titre + ("  (nœuds)" if en_noeuds
                                                else "  (code)"),
                                 command=lambda p=f: self._ouvrir_exemple(p))
                if jumeau.name in noms:
                    j = a.insert(iid, "end", text="⊶ en nœuds")
                    self._chemins_exemples[j] = jumeau
                    sous.add_command(label=titre + "  (nœuds)",
                                     command=lambda p=jumeau:
                                     self._ouvrir_exemple(p))
            self.menu_exemples.add_cascade(label=f"{icone}  {nom}", menu=sous)

    def _ouvrir_exemple(self, chemin):
        super()._ouvrir_exemple(chemin)
        chemin = Path(chemin)
        if self.fichier_actuel is None or \
                Path(self.fichier_actuel).resolve() != chemin.resolve():
            return                              # ouverture annulée
        if chemin.stem.endswith("_noeuds"):
            self.vars_panneaux["noeuds"].set(True)
            self._basculer_panneau("noeuds")
            self._log("Exemple en nœuds : le schéma est dans l'onglet "
                      "Nœuds, le programme produit dans l'onglet du code. "
                      "Le même exemple écrit à la main : "
                      f"{chemin.name.replace('_noeuds.fsp', '.fsp')}", "info")
        elif chemin.with_name(chemin.stem + "_noeuds.fsp").exists():
            self._log("Cet exemple existe aussi en nœuds (« ⊶ en nœuds » "
                      "sous son nom, dans les exemples).", "info")

    # ── éditeur ──────────────────────────────────────────────────────
    def _creer_editeur(self, parent):
        C = Couleurs
        cont = tk.Frame(parent, bg=C.BG_EDITOR)
        cont.pack(fill="both", expand=True)
        self.line_numbers = tk.Text(
            cont, width=7, padx=6, pady=8, bd=0, bg=C.BG_PANEL, wrap="none",
            fg=C.TEXT_MUTED, font=("Consolas", self.taille), state="disabled",
            cursor="hand2", highlightthickness=0)
        self.line_numbers.pack(side="left", fill="y")
        self.line_numbers.tag_config("point", foreground="white",
                                     background=self.X["POINT"])
        self.line_numbers.tag_config("droite", justify="right")
        self.line_numbers.bind("<Button-1>", self._clic_marge)
        InfoBulle(self.line_numbers, "Clic sur un numéro : point d'arrêt ●\n"
                                     "(le pas à pas s'y arrête)")
        self.editeur = tk.Text(
            cont, bd=0, padx=10, pady=8, bg=C.BG_EDITOR, fg=C.TEXT_MAIN,
            font=("Consolas", self.taille), insertbackground=C.TEXT_MAIN,
            selectbackground=C.PRIMARY, selectforeground="white",
            wrap="none", undo=True, highlightthickness=0)
        self.editeur.pack(side="left", fill="both", expand=True)
        self.scroll_bar = ttk.Scrollbar(cont, orient="vertical",
                                        command=self._scroll_synced)
        self.scroll_bar.pack(side="right", fill="y")
        self.editeur.config(yscrollcommand=self._on_editor_scroll)
        self.line_numbers.config(yscrollcommand=self._on_editor_scroll)
        self.editeur.tag_config("pas", background=self.X["LIGNE_PAS"])
        self.editeur.tag_config("erreur", background=self.X["ERREUR_LIGNE"])
        self.editeur.tag_raise("sel")
        self.editeur.bind("<KeyRelease>", self._on_editor_change)
        self.editeur.bind("<<Modified>>", self._on_modified)
        self.editeur.bind("<ButtonRelease-1>", lambda e: self._maj_info_editeur())
        from .assistant_saisie import AssistantSaisie
        self.assistant = AssistantSaisie(self.editeur,
                                         cible_nom=self.modele_actuel.get)

    def _on_editor_change(self, event=None):
        super()._on_editor_change(event)
        t = self.taille
        self.editeur.tag_config("kw", font=("Consolas", t, "bold"))
        self.editeur.tag_config("com", font=("Consolas", t, "italic"))
        self.editeur.tag_config("dir", font=("Consolas", t, "bold"))
        if event is not None:
            self.editeur.tag_remove("erreur", "1.0", "end")

    def _maj_numeros_ligne(self):
        contenu = self.editeur.get("1.0", "end-1c")
        n = contenu.count("\n") + 1
        z = self.line_numbers
        z.config(state="normal")
        z.delete("1.0", "end")
        for i in range(1, n + 1):
            if i in self.points_arret:
                z.insert("end", f"● {i}", ("point", "droite"))
            else:
                z.insert("end", str(i), "droite")
            if i < n:
                z.insert("end", "\n", "droite")
        z.config(state="disabled")
        z.yview_moveto(self.editeur.yview()[0])

    def _clic_marge(self, e):
        idx = self.line_numbers.index(f"@{e.x},{e.y}")
        ligne = int(idx.split(".")[0])
        if ligne in self.points_arret:
            self.points_arret.discard(ligne)
        else:
            self.points_arret.add(ligne)
        self._maj_numeros_ligne()
        if self.pas and self.pas.get("pause"):
            self._envoyer("points " + " ".join(map(str, sorted(self.points_arret))))
        return "break"

    def _effacer_points(self):
        self.points_arret.clear()
        self._maj_numeros_ligne()

    def _maj_info_editeur(self):
        if not hasattr(self, "label_position"):
            return
        l, c = self.editeur.index("insert").split(".")
        n = int(self.editeur.index("end-1c").split(".")[0])
        self.label_position.config(text=f"Ligne {l}, colonne {int(c) + 1}  ·  {n} lignes")

    def _maj_titre_fichier(self):
        nom = self.fichier_actuel.name if self.fichier_actuel else "(nouveau)"
        etoile = " •" if self.projet_modifie else ""
        try:
            self.onglets.tab(self.cadre_code_ed, text=f"  {nom}{etoile}  ")
        except tk.TclError:
            pass
        self.racine.title(f"{nom}{etoile} — Français'Script {VERSION}")

    def _appliquer_taille(self):
        f = ("Consolas", self.taille)
        self.editeur.config(font=f)
        self.line_numbers.config(font=f)
        self.console.config(font=("Consolas", max(8, self.taille - 1)))
        self._on_editor_change()

    def _changer_taille(self, d):
        self.taille = max(8, min(24, self.taille + d))
        self._appliquer_taille()
        _sauver_pref("fs11_taille", self.taille)

    # ── console ──────────────────────────────────────────────────────
    def _creer_console(self, parent):
        C = Couleurs
        self.onglets_bas = ttk.Notebook(parent, style="FS.TNotebook")
        self.onglets_bas.pack(fill="both", expand=True)
        cadre = tk.Frame(self.onglets_bas, bg=C.BG_EDITOR)
        self.onglets_bas.add(cadre, text="  Console  ")
        haut = tk.Frame(cadre, bg=C.BG_EDITOR)
        haut.pack(fill="both", expand=True)
        self.console = scrolledtext.ScrolledText(
            haut, bd=0, padx=10, pady=6, bg=C.BG_EDITOR, fg=C.TEXT_MAIN,
            font=("Consolas", 10), wrap="word", height=6,
            highlightthickness=0)
        self.console.pack(fill="both", expand=True)
        for tag, coul in (("ok", C.SUCCESS), ("err", C.DANGER),
                          ("warn", C.ACCENT), ("info", C.INFO),
                          ("prog", C.TEXT_MAIN), ("saisie", C.PRIMARY)):
            self.console.tag_config(tag, foreground=coul)
        self.console.tag_config("titre", foreground=C.TEXT_DIM,
                                font=("Consolas", 10, "bold"))
        bas = tk.Frame(cadre, bg=C.BG_PANEL)
        bas.pack(fill="x")
        tk.Label(bas, text="Réponse au programme :", bg=C.BG_PANEL,
                 fg=C.TEXT_DIM, font=("Segoe UI", 9)).pack(side="left",
                                                          padx=(10, 4))
        self.saisie = tk.Entry(bas, bg=C.BG_EDITOR, fg=C.TEXT_MAIN,
                               insertbackground=C.TEXT_MAIN, relief="flat",
                               font=("Consolas", 10), state="disabled",
                               disabledbackground=C.BG_PANEL_2)
        self.saisie.pack(side="left", fill="x", expand=True, pady=4, ipady=2)
        self.saisie.bind("<Return>", self._envoyer_saisie)
        tk.Button(bas, text="Effacer la console", command=self._log_effacer,
                  bg=C.BG_PANEL_2, fg=C.TEXT_MAIN, relief="flat", bd=0,
                  padx=10, pady=2, cursor="hand2",
                  font=("Segoe UI", 9)).pack(side="right", padx=8, pady=4)
        # code produit (onglet optionnel)
        self.cadre_produit = tk.Frame(self.onglets_bas, bg=C.BG_EDITOR)
        barre = tk.Frame(self.cadre_produit, bg=C.BG_PANEL)
        barre.pack(fill="x")
        self.label_code_produit = tk.Label(barre, text="", bg=C.BG_PANEL,
                                           fg=C.TEXT_DIM, font=("Segoe UI", 9))
        self.label_code_produit.pack(side="left", padx=10)
        tk.Button(barre, text="Copier", command=self._copier_code_produit,
                  bg=C.BG_PANEL_2, fg=C.TEXT_MAIN, relief="flat", bd=0,
                  padx=10, pady=2, cursor="hand2").pack(side="right", padx=8,
                                                       pady=3)
        self.texte_code_produit = scrolledtext.ScrolledText(
            self.cadre_produit, bd=0, padx=10, pady=6, bg=C.BG_EDITOR,
            fg=C.TEXT_MAIN, font=("Consolas", 10), wrap="none", height=6)
        self.texte_code_produit.pack(fill="both", expand=True)
        self.texte_code_produit.insert(
            "1.0", "« Vérifier » ou « Lancer » : le code préparé pour la carte "
                   "(Python, assembleur, BASIC…) s'affiche ici.")
        self.texte_code_produit.config(state="disabled")
        self._log(f"Français'Script {VERSION} prêt. Écris ton programme, "
                  "puis ▶ Lancer.", "titre")

    def _onglet_bas(self, code):
        pass

    def _log(self, message, tag=None):
        if getattr(self, "_discret", False) and tag in ("ok", "info"):
            return
        super()._log(message, tag)

    def _log_titre(self, message):
        if getattr(self, "_discret", False):
            return
        self.console.insert("end", f"\n── {message} ──\n", "titre")
        self.console.see("end")

    def _envoyer_saisie(self, e=None):
        texte = self.saisie.get()
        self.saisie.delete(0, "end")
        self.console.insert("end", texte + "\n", "saisie")
        self.console.see("end")
        self._envoyer(texte)

    def _envoyer(self, texte):
        proc = getattr(self, "processus", None)
        if proc and proc.poll() is None and proc.stdin:
            try:
                proc.stdin.write(texte + "\n")
                proc.stdin.flush()
            except OSError:
                pass

    # ── variables ────────────────────────────────────────────────────
    def _creer_variables(self, parent):
        cadre = tk.Frame(parent, bg=Couleurs.BG_EDITOR)
        cadre.pack(fill="both", expand=True)
        a = ttk.Treeview(cadre, columns=("valeur",), style="Vars.Treeview",
                         selectmode="browse")
        a.heading("#0", text="Nom", anchor="w")
        a.heading("valeur", text="Valeur", anchor="w")
        a.column("#0", width=px(110), stretch=False)
        a.column("valeur", width=px(170), stretch=True)
        a.tag_configure("change", background=self.X["CHANGE"])
        a.tag_configure("section", foreground=Couleurs.TEXT_DIM,
                        font=("Segoe UI", 9, "bold"))
        a.pack(fill="both", expand=True)
        self.arbre_vars = a
        self.label_vars = tk.Label(
            parent, text="Les variables s'affichent pendant le pas à pas "
                         "et à la fin du programme.",
            bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_DIM, font=("Segoe UI", 8),
            wraplength=px(270), justify="left", anchor="w")
        self.label_vars.pack(fill="x", padx=8, pady=4)

    def _afficher_variables(self, globales, locales=None, fonction=None):
        a = self.arbre_vars
        a.delete(*a.get_children())
        anciennes = self._anciennes_vars
        nouvelles = {}

        def remplir(parent, espace, prefixe):
            for nom in sorted(espace, key=str.lower):
                v = espace[nom]
                cle = prefixe + nom
                nouvelles[cle] = v
                tags = ("change",) if (cle in anciennes and
                                       anciennes[cle] != v) or \
                    (anciennes and cle not in anciennes) else ()
                a.insert(parent, "end", text=nom, values=(v,), tags=tags)

        if locales:
            p = a.insert("", "end", text=f"Dans {fonction}()",
                         values=("",), open=True, tags=("section",))
            remplir(p, locales, fonction + ".")
            p = a.insert("", "end", text="Programme", values=("",),
                         open=True, tags=("section",))
            remplir(p, globales, "")
        else:
            remplir("", globales, "")
        self._anciennes_vars = nouvelles

    # ── onglets Nœuds et Montage ─────────────────────────────────────
    def _ouvrir_onglet(self, cle):
        if cle not in self.frames_modes:
            frame = tk.Frame(self.onglets, bg=Couleurs.BG_APP)
            if cle == "noeuds":
                vue = vue_noeuds.VueNoeuds(
                    frame, on_code_change=self._code_depuis_noeuds,
                    fonctions_carte=self._fonctions_carte,
                    cible_nom=lambda: self.modele_actuel.get())
            else:
                bandeau = tk.Frame(frame, bg=Couleurs.BG_PANEL_2)
                bandeau.pack(fill="x")
                tk.Label(bandeau, text="Montage déduit du code : appuie sur "
                         "les boutons, tourne les potentiomètres.",
                         bg=Couleurs.BG_PANEL_2, fg=Couleurs.TEXT_DIM,
                         font=("Segoe UI", 9)).pack(side="left", padx=10,
                                                    pady=4)
                tk.Button(bandeau, text="↻ Relire le code",
                          command=self._actualiser_montage,
                          bg=Couleurs.PRIMARY, fg="white", relief="flat",
                          bd=0, padx=10, pady=2, cursor="hand2").pack(
                    side="right", padx=8, pady=3)
                contenu = tk.Frame(frame, bg=Couleurs.BG_APP)
                contenu.pack(fill="both", expand=True)
                from .vue_montage import VueMontage
                vue = VueMontage(contenu)
            self.frames_modes[cle] = frame
            self.vues_modes[cle] = vue
        frame = self.frames_modes[cle]
        if str(frame) not in self.onglets.tabs():
            self.onglets.add(frame, text="  Nœuds  " if cle == "noeuds"
                             else "  Montage simulé  ")
        self.onglets.select(frame)

    def _fermer_onglet(self, cle):
        frame = self.frames_modes.get(cle)
        if frame is not None and str(frame) in self.onglets.tabs():
            if cle == "montage":
                try:
                    self.vues_modes["montage"].arreter()
                except Exception:
                    pass
            self.onglets.forget(frame)

    def _onglet_change(self, e=None):
        try:
            courant = self.onglets.select()
        except tk.TclError:
            return
        cle = "editeur"
        for k, f in self.frames_modes.items():
            if str(f) == courant:
                cle = k
        ancien = self.mode_actif
        if ancien == "montage" and cle != "montage":
            try:
                self.vues_modes["montage"].arreter()
            except Exception:
                pass
        self.mode_actif = self.cle_active = cle
        if cle == "noeuds":
            self._noeuds_depuis_editeur()
        elif cle == "montage":
            self._actualiser_montage()
        elif cle == "editeur":
            self.editeur.focus_set()

    def _changer_mode(self, mode):
        """Compatibilité : « editeur » ramène sur l'onglet du code."""
        if mode == "editeur":
            self.onglets.select(self.cadre_code_ed)
        elif mode in ("noeuds", "montage"):
            self.vars_panneaux[mode].set(True)
            self._basculer_panneau(mode)

    def _maj_boutons_modes(self):
        pass

    # ── carte ────────────────────────────────────────────────────────
    def _maj_ressources(self):
        super()._maj_ressources()
        self._maj_boutons()

    # ── barre d'état ─────────────────────────────────────────────────
    def _creer_statusbar(self):
        C = Couleurs
        status = tk.Frame(self.racine, bg=C.BG_PANEL_2)
        status.pack(fill="x", side="bottom",
                    before=self.racine.pack_slaves()[0])
        self.label_status = tk.Label(status, text=" Prêt", bg=C.BG_PANEL_2,
                                     fg=C.TEXT_DIM, font=("Segoe UI", 9))
        self.label_status.pack(side="left", padx=10, pady=2)
        self.label_status_cible = tk.Label(status, text="", bg=C.BG_PANEL_2,
                                           fg=C.TEXT_DIM, font=("Segoe UI", 9))
        self.label_status_cible.pack(side="right", padx=10)
        self.label_position = tk.Label(status, text="", bg=C.BG_PANEL_2,
                                       fg=C.TEXT_DIM, font=("Segoe UI", 9))
        self.label_position.pack(side="right", padx=10)
        self.label_editor_info = self.label_position
        self._maj_info_editeur()
        self._maj_ressources()

    def _statut(self, message, ok=True):
        self.label_status.config(text=f" {'' if ok else '✗ '}{message}",
                                 fg=Couleurs.TEXT_DIM if ok else Couleurs.DANGER)

    # ── raccourcis (en bonus des boutons et menus) ───────────────────
    def _configurer_raccourcis(self):
        r = self.racine
        r.bind("<Control-n>", lambda e: self._confirmer_abandon()
               and self._nouveau_rapide())
        r.bind("<Control-o>", lambda e: self._ouvrir_projet())
        r.bind("<Control-s>", lambda e: self._sauvegarder())
        r.bind("<F5>", lambda e: self._lancer())
        r.bind("<Control-F5>", lambda e: self._lancer_pas_a_pas())
        r.bind("<F6>", lambda e: self._ordre("suivant"))
        r.bind("<F7>", lambda e: self._ordre("pas"))
        r.bind("<Shift-F7>", lambda e: self._ordre("sortir"))
        r.bind("<F8>", lambda e: self._ordre("continuer"))
        r.bind("<Control-F2>", lambda e: self._arreter_execution())
        r.bind("<F9>", lambda e: self._compiler())
        r.bind("<F1>", lambda e: self._mode_emploi())
        r.bind("<Control-i>", lambda e: self._ouvrir_assistant_ia())
        r.bind("<Control-plus>", lambda e: self._changer_taille(1))
        r.bind("<Control-equal>", lambda e: self._changer_taille(1))
        r.bind("<Control-minus>", lambda e: self._changer_taille(-1))

    # ── états des boutons ────────────────────────────────────────────
    def _cible(self):
        return obtenir_cible(self.modele_actuel.get())

    def _maj_boutons(self):
        if not hasattr(self, "btn_suivant"):
            return
        cible = self._cible()
        pc = cible is not None and cible.famille == Famille.PC
        proc = getattr(self, "processus", None)
        tourne = (proc is not None and proc.poll() is None) or \
            getattr(self, "simulateur", None) is not None or \
            getattr(self, "simulateur_pic", None) is not None
        pause = bool(self.pas and self.pas.get("pause"))
        for b in (self.btn_suivant, self.btn_entrer, self.btn_sortir,
                  self.btn_continuer):
            b.config(state="normal" if pause else "disabled")
        self.btn_pas.config(state="normal" if pc and not tourne else "disabled")
        self.btn_stop.config(state="normal" if tourne else "disabled")
        self.btn_lancer.config(state="disabled" if self.pas else "normal")
        if cible is not None:
            nom = ("Lancer" if pc else
                   "Préparer" if cible.famille.value == "picaxe" else
                   "Envoyer")
            self.btn_lancer.config(text=f"▶\n{nom}")
        if pc:
            self.btn_simuler.pack_forget()
        elif not self.btn_simuler.winfo_ismapped():
            self.btn_simuler.pack(side="left", padx=1, pady=px(3),
                                  after=self.btn_verifier)
        try:
            self.saisie.config(state="normal" if (proc is not None and
                                                  proc.poll() is None and
                                                  not pause) else "disabled")
        except tk.TclError:
            pass
        if cible is not None:
            fam = self._famille_ui(cible)
            icone = next((i for c, i, *_ in self.FAMILLES_UI if c == fam), "")
            self.btn_carte.config(text=f"{icone}  {cible.nom}  ▾")
            self.label_status_cible.config(text=f"Carte : {cible.nom}")

    def _maj_bouton_stop(self):
        self._maj_boutons()
        proc = getattr(self, "processus", None)
        if proc is not None and proc.poll() is None:
            self.racine.after(500, self._maj_bouton_stop)

    # ── lancer, pas à pas ────────────────────────────────────────────
    def _lancer(self):
        if self.pas:
            self._ordre("continuer")
            return
        cible = self._cible()
        if cible is not None and cible.famille == Famille.PC:
            self._lancer_pc(pas_a_pas=False)
        else:
            self._compiler_et_flasher()

    def _lancer_pas_a_pas(self):
        cible = self._cible()
        if cible is None or cible.famille != Famille.PC:
            messagebox.showinfo(
                "Pas à pas",
                "Le pas à pas fonctionne pour les programmes PC.\n\n"
                "Pour une carte, utilise « Simuler » ou le panneau "
                "« Montage simulé » (menu Affichage).", parent=self.racine)
            return
        self._lancer_pc(pas_a_pas=True)

    def _lancer_pc(self, pas_a_pas):
        from .backends.backend_pc import BackendPC
        BackendPC.marquer_lignes = True
        self._discret = True
        try:
            resultat = self._compiler()
        finally:
            BackendPC.marquer_lignes = False
            self._discret = False
        if not resultat:
            return
        self._executer_pc(resultat.code_source, pas_a_pas=pas_a_pas,
                          titre="Pas à pas" if pas_a_pas else "Exécution")

    def _executer_pc(self, code_python, commande=None, titre="Exécution",
                     pas_a_pas=False):
        import os
        import queue
        import subprocess
        import tempfile
        import threading
        if getattr(self, "processus", None) and self.processus.poll() is None:
            self._arreter_execution()
        code = instrumenter(code_python, pas_a_pas, self.points_arret)
        self._lignes_py = {}
        for i, l in enumerate(code.splitlines(), 1):
            k = l.rfind("# @L")
            if k > 0 and l[k + 4:].strip().isdigit():
                self._lignes_py[i] = int(l[k + 4:])
        self.console.insert("end", f"\n▶ {titre}\n", "titre")
        dossier = (self.fichier_actuel.parent if self.fichier_actuel
                   else chemins.dossier_utilisateur())
        chemin = Path(tempfile.gettempdir()) / "fs_execution.py"
        chemin.write_text(code, encoding="utf-8")
        self._chemin_execution = chemin
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
        try:
            self.processus = subprocess.Popen(
                commande or chemins.commande_executer(chemin),
                cwd=str(dossier), stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, stdin=subprocess.PIPE, text=True,
                encoding="utf-8", errors="replace", env=env,
                **chemins.options_processus())
        except Exception as e:
            self._log(f"✗ Lancement impossible : {e}", "err")
            return
        self.pas = {"pause": False} if pas_a_pas else None
        self.editeur.tag_remove("pas", "1.0", "end")
        self.editeur.tag_remove("erreur", "1.0", "end")
        if pas_a_pas:
            self.editeur.config(state="disabled")
            self._anciennes_vars = {}
            self._statut("Pas à pas : ligne suivante (F6), entrer (F7), "
                         "continuer (F8)")
        else:
            self._statut("Programme en cours…")
        self._file_sortie = queue.Queue()

        def lecteur(proc=self.processus, q=self._file_sortie):
            for ligne in proc.stdout:
                q.put(ligne)
            q.put(None)

        threading.Thread(target=lecteur, daemon=True).start()
        self._maj_bouton_stop()
        self.racine.after(30, self._relever_sortie)

    def _relever_sortie(self):
        fini = False
        try:
            while True:
                ligne = self._file_sortie.get_nowait()
                if ligne is None:
                    fini = True
                    break
                msg = lire_message(ligne)
                if msg:
                    self._message_sonde(*msg)
                    continue
                self._ligne_programme(ligne.rstrip("\n"))
        except Exception:
            pass
        if fini:
            code = self.processus.wait()
            if code == 0:
                self._log("Programme terminé.", "ok")
                self._statut("Programme terminé")
            else:
                self._log(f"Programme arrêté (code {code}).", "err")
                self._statut("Programme arrêté", ok=False)
            self._fin_pas_a_pas()
        else:
            self.racine.after(30, self._relever_sortie)

    def _ligne_programme(self, texte):
        """Sortie du programme ; une erreur Python devient un message en
        français, surligné sur la ligne de ton programme."""
        if texte.startswith("Traceback"):
            self._dans_trace = True
            self._ligne_erreur = 0
            return
        if getattr(self, "_dans_trace", False):
            m = re.search(r'File ".*?fs_execution\.py", line (\d+)', texte)
            if m and self._lignes_py.get(int(m.group(1))):
                self._ligne_erreur = self._lignes_py[int(m.group(1))]
            if texte.startswith((" ", "\t")) or not texte.strip():
                return
            self._dans_trace = False
            ligne = self._ligne_erreur
            texte = self._traduire_erreur(texte)
            if ligne:
                texte = f"✗ Ligne {ligne} : {texte}"
                self.editeur.tag_add("erreur", f"{ligne}.0", f"{ligne + 1}.0")
                self.editeur.see(f"{ligne}.0")
            else:
                texte = f"✗ {texte}"
            self.console.insert("end", texte + "\n", "err")
            self.console.see("end")
            return
        self.console.insert("end", texte + "\n", "prog")
        self.console.see("end")

    @staticmethod
    def _traduire_erreur(t):
        genre, _, detail = t.partition(":")
        genre, detail = genre.strip(), detail.strip()
        if genre == "ZeroDivisionError":
            return "division par zéro"
        m = re.match(r"name '(\w+)' is not defined", detail)
        if genre == "NameError" and m:
            return f"« {m.group(1)} » est inconnu (variable jamais remplie ?)"
        noms = {"TypeError": "types incompatibles",
                "ValueError": "valeur incorrecte",
                "IndexError": "position en dehors de la liste",
                "KeyError": "clé absente",
                "RecursionError": "trop d'appels imbriqués",
                "FileNotFoundError": "fichier introuvable"}
        g = noms.get(genre)
        if g:
            return f"{g} ({detail})" if detail else g
        return t

    def _message_sonde(self, genre, d):
        if genre == "PAS":
            self.pas = self.pas or {}
            self.pas["pause"] = True
            ligne = d.get("ligne", 0)
            self.editeur.tag_remove("pas", "1.0", "end")
            self.editeur.tag_add("pas", f"{ligne}.0", f"{ligne + 1}.0")
            self.editeur.see(f"{ligne}.0")
            fn = d.get("fonction", "")
            self._afficher_variables(d.get("globales", {}),
                                     d.get("locales") or None, fn)
            self._statut(f"En pause ligne {ligne}"
                         + (f", dans {fn}()" if fn not in ("", "<module>")
                            else ""))
            self._maj_boutons()
        elif genre == "SAISIE":
            self.saisie.config(state="normal")
            self.saisie.focus_set()
            self._statut("Le programme attend ta réponse (en bas de la console)")
        elif genre == "FIN":
            self._afficher_variables(d.get("globales", {}))

    def _ordre(self, ordre):
        if not (self.pas and self.pas.get("pause")):
            return
        self.pas["pause"] = False
        self._envoyer(ordre)
        if ordre == "continuer":
            self.editeur.tag_remove("pas", "1.0", "end")
        self._maj_boutons()

    def _fin_pas_a_pas(self):
        if self.pas is not None:
            self.editeur.config(state="normal")
            self.editeur.tag_remove("pas", "1.0", "end")
        self.pas = None
        self._maj_boutons()

    def _arreter_execution(self):
        proc = getattr(self, "processus", None)
        if self.pas and proc and proc.poll() is None:
            self._envoyer("stop")
        super()._arreter_execution()
        self._fin_pas_a_pas()

    # ── nouveau programme / fichier ouvert : on repart à zéro ────────
    def _remise_a_zero(self):
        if hasattr(self, "arbre_vars"):
            self.arbre_vars.delete(*self.arbre_vars.get_children())
        self._anciennes_vars = {}
        self.points_arret.clear()
        self.editeur.tag_remove("erreur", "1.0", "end")
        self._maj_numeros_ligne()

    def _nouveau_rapide(self):
        super()._nouveau_rapide()
        self._remise_a_zero()

    def _ouvrir_fichier(self, chemin):
        if self.pas:
            self._arreter_execution()
        super()._ouvrir_fichier(chemin)
        self._remise_a_zero()

    # ── thème ────────────────────────────────────────────────────────
    def _changer_theme(self, nom):
        if nom == self.theme:
            return
        _sauver_pref("fs11_theme", nom)
        self._arreter_execution()
        self._relancer = {"theme": nom,
                          "contenu": self.editeur.get("1.0", "end-1c"),
                          "fichier": self.fichier_actuel,
                          "modifie": self.projet_modifie}
        self.racine.destroy()

    # ── textes ───────────────────────────────────────────────────────
    def _nouveautes(self):
        messagebox.showinfo(
            "Nouveautés de la version 11",
            "Français'Script 11 : une interface plus simple.\n\n"
            "• Le code, la console et les variables sur un seul écran.\n"
            "• Pas à pas : la ligne en cours est surlignée, les variables "
            "changent à chaque étape. Clic sur un numéro de ligne = point "
            "d'arrêt.\n"
            "• Une erreur du programme est surlignée sur sa ligne, en "
            "français.\n"
            "• La console accepte les réponses au programme (demander).\n"
            "• Nœuds, Montage simulé, Exemples, Ma carte et Code produit : "
            "panneaux à ouvrir par le menu Affichage.\n"
            "• Thème clair ou foncé, taille du texte réglable.\n"
            "• 11.1 : nœuds de composants (afficheur 4 chiffres, écran "
            "LCD, servo, micro:bit, envoi OSC…) et 11 nouveaux exemples "
            "en nœuds.\n"
            "• 11.2 : chaque exemple existe en code ET en nœuds (« ⊶ en "
            "nœuds » sous son nom) ; nouveaux nœuds Rampe et Séquenceur ; "
            "le montage simulé suit le thème, s'ajuste à la fenêtre et "
            "montre les afficheurs 4 chiffres et écrans LCD.\n"
            "• 11.2.1 : livre d'apprentissage (menu Aide) ; sur PC, vrai et "
            "faux s'affichent en français, une réponse à demander() qui est "
            "un nombre devient un nombre ; sur ESP32, Pico et micro:bit, "
            "une entrée a son tirage interne (bouton vers la masse).\n"
            "• 11.3 : PICAXE vérifiés avec le compilateur officiel et les "
            "manuels ; nouvelle puce PICAXE-28X2 ; « Préparer pour la puce » "
            "peut vérifier et envoyer le programme avec ton compilateur "
            "PICAXE installé ; nœud « Mise à l'échelle » sans débordement "
            "sur PIC et PICAXE.\n"
            "• 11.3.1 : édition Windows 7 (64 bits) ; installation de "
            "MicroPython compatible avec les deux versions de l'outil "
            "de programmation des ESP32.\n"
            "• 11.4 : la carte reçoit les ordres du PC par le câble USB : "
            "recevoir_valeur(\"LED\") et lire_message() (ESP32, Pico, "
            "micro:bit, PICAXE), nœud « Valeur reçue (câble) », exemples "
            "esp32_liaison_pc et picaxe_liaison_pc_14m2.\n"
            "• 11.5 : les curseurs et compteurs d'une appli deviennent "
            "pilotables par les boutons physiques, via le bornier d'Établi. "
            "Rien à écrire : poser le curseur suffit.",
            parent=self.racine)

    def _a_propos(self):
        messagebox.showinfo(
            "À propos",
            f"Français'Script {VERSION}\n\n"
            "Langage de programmation en français, pour le PC et les "
            "cartes : ESP32, Raspberry Pi Pico, micro:bit, PIC, PICAXE, "
            "Raspberry Pi et Orange Pi.\n\nCréé par Fabrice avec Claude.",
            parent=self.racine)

    def lancer(self):
        def quitter():
            if not self._confirmer_abandon():
                return
            self._arreter_execution()
            self.racine.destroy()
        self.racine.protocol("WM_DELETE_WINDOW", quitter)
        self.racine.mainloop()


def main(args=None):
    """Point d'entrée : lance l'atelier, éventuellement sur un fichier .fsp."""
    import sys
    args = sys.argv[1:] if args is None else args
    fichiers = [Path(a) for a in args if a.lower().endswith(".fsp")]
    ide = IDESimple()
    if fichiers and fichiers[0].exists():
        ide.racine.after(100, lambda: ide._ouvrir_fichier(fichiers[0]))
    while True:
        ide.lancer()
        if not ide._relancer:
            break
        ide = IDESimple(etat=ide._relancer)


if __name__ == "__main__":
    main()
