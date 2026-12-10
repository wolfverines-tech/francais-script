"""
Boîte de dialogue des préférences de l'Assistant IA de Français'Script.

Permet de choisir le fournisseur (Gemini, Groq, Mistral, Anthropic,
OpenAI, Ollama) et de saisir sa clé API. Un bouton « Tester » vérifie
la clé en envoyant un mini-prompt.
"""

from __future__ import annotations
import threading
import tkinter as tk
import webbrowser
from tkinter import ttk

from . import assistant_ia, preferences


FOND = "#1e1b35"
PANNEAU = "#232041"
TEXTE = "#e8e5f5"
PALE = "#a8a3c8"
ROSE = "#f472b6"
VIOLET = "#a78bfa"


class DialoguePreferencesIA:

    def __init__(self, parent, on_ferme=None):
        self.parent = parent
        self.on_ferme = on_ferme
        self.prefs = preferences.charger_preferences()
        self._construire()

    def _construire(self):
        self.fen = tk.Toplevel(self.parent)
        self.fen.title("Préférences — Assistant IA")
        self.fen.geometry("560x480")
        self.fen.configure(bg=FOND)
        self.fen.transient(self.parent)
        self.fen.grab_set()

        tk.Label(self.fen, text="Choix du fournisseur d'IA",
                 bg=FOND, fg=ROSE,
                 font=("Segoe UI", 11, "bold")).pack(anchor="w",
                                                      padx=12, pady=(12, 6))

        self.var_fournisseur = tk.StringVar(
            value=self.prefs["ia"]["fournisseur"])
        cadre_liste = tk.Frame(self.fen, bg=FOND)
        cadre_liste.pack(fill="x", padx=12)
        for ident, f in assistant_ia.CATALOGUE.items():
            r = tk.Radiobutton(cadre_liste,
                text=f"{f.nom_affichage}   —   {f.palier_gratuit}",
                variable=self.var_fournisseur, value=ident,
                bg=FOND, fg=TEXTE, selectcolor=PANNEAU,
                activebackground=FOND, activeforeground=TEXTE,
                font=("Segoe UI", 9),
                command=self._changement_fournisseur)
            r.pack(anchor="w", pady=2)
            if ident == "ollama":
                dispo = assistant_ia.ollama_disponible()
                if not dispo:
                    tk.Label(cadre_liste,
                        text="       ✗ Ollama n'est pas lancé sur ce PC "
                             "(à installer depuis ollama.com/download)",
                        bg=FOND, fg=PALE,
                        font=("Segoe UI", 8, "italic")).pack(anchor="w")
                else:
                    modeles = assistant_ia.ollama_modeles()
                    txt = ("       ✓ Ollama tourne, modèles installés : "
                           + (", ".join(modeles) if modeles
                              else "aucun (utilise `ollama pull qwen2.5-coder`)"))
                    tk.Label(cadre_liste, text=txt, bg=FOND, fg="#a7f3d0",
                             font=("Segoe UI", 8, "italic")).pack(anchor="w")

        # Zone clé API
        self.cadre_cle = tk.Frame(self.fen, bg=PANNEAU)
        self.cadre_cle.pack(fill="x", padx=12, pady=12)
        self.lbl_cle = tk.Label(self.cadre_cle, text="Clé API :",
                                 bg=PANNEAU, fg=TEXTE,
                                 font=("Segoe UI", 9, "bold"))
        self.lbl_cle.pack(anchor="w", padx=8, pady=(8, 4))
        self.var_cle = tk.StringVar()
        self.champ_cle = tk.Entry(self.cadre_cle, textvariable=self.var_cle,
            bg=FOND, fg=TEXTE, insertbackground=TEXTE, relief="flat",
            show="•", font=("Consolas", 10))
        self.champ_cle.pack(fill="x", padx=8, pady=2)
        cadre_boutons_cle = tk.Frame(self.cadre_cle, bg=PANNEAU)
        cadre_boutons_cle.pack(fill="x", padx=8, pady=6)
        self.btn_voir = tk.Button(cadre_boutons_cle, text="👁 Voir",
            bg=PANNEAU, fg=TEXTE, relief="flat", bd=0, cursor="hand2",
            font=("Segoe UI", 9), command=self._basculer_visibilite)
        self.btn_voir.pack(side="left")
        self.btn_page = tk.Button(cadre_boutons_cle,
            text="🌐 Où récupérer ma clé ?",
            bg=PANNEAU, fg=VIOLET, relief="flat", bd=0, cursor="hand2",
            font=("Segoe UI", 9), command=self._ouvrir_page_cle)
        self.btn_page.pack(side="left", padx=8)
        self.btn_tester = tk.Button(cadre_boutons_cle, text="🔎 Tester",
            bg="#10b981", fg="white", relief="flat", bd=0, cursor="hand2",
            padx=10, font=("Segoe UI", 9, "bold"),
            command=self._tester)
        self.btn_tester.pack(side="right")

        # Bandeau d'état
        self.lbl_etat = tk.Label(self.fen, text="",
                                  bg=FOND, fg=PALE, anchor="w",
                                  font=("Segoe UI", 9))
        self.lbl_etat.pack(fill="x", padx=12, pady=2)

        # Boutons du bas
        bas = tk.Frame(self.fen, bg=FOND)
        bas.pack(fill="x", side="bottom", padx=12, pady=12)
        tk.Button(bas, text="Annuler", bg=PANNEAU, fg=TEXTE,
            relief="flat", bd=0, padx=12, pady=4, cursor="hand2",
            font=("Segoe UI", 9),
            command=self.fen.destroy).pack(side="right")
        tk.Button(bas, text="Enregistrer",
            bg=VIOLET, fg="white", relief="flat", bd=0, padx=12, pady=4,
            cursor="hand2", font=("Segoe UI", 9, "bold"),
            command=self._enregistrer).pack(side="right", padx=6)

        self._changement_fournisseur()

    def _fournisseur_actuel(self):
        return assistant_ia.CATALOGUE[self.var_fournisseur.get()]

    def _changement_fournisseur(self):
        f = self._fournisseur_actuel()
        if f.besoin_cle:
            self.cadre_cle.pack_configure()
            self.lbl_cle.configure(text=f"Clé API pour {f.nom_affichage} :")
            self.var_cle.set(preferences.lire_cle(self.prefs, f.identifiant))
            self.btn_page.configure(state="normal")
            self.btn_tester.configure(state="normal")
        else:
            self.var_cle.set("")
            self.btn_page.configure(state="normal")
            self.btn_tester.configure(state="normal")
            self.lbl_cle.configure(text="Ollama : aucune clé requise.")

    def _basculer_visibilite(self):
        actuel = self.champ_cle.cget("show")
        self.champ_cle.configure(show="" if actuel == "•" else "•")

    def _ouvrir_page_cle(self):
        webbrowser.open(self._fournisseur_actuel().lien_cle)

    def _tester(self):
        self.btn_tester.configure(state="disabled", text="…")
        self.lbl_etat.configure(text="Test en cours…", fg=PALE)
        f = self.var_fournisseur.get()
        cle = self.var_cle.get().strip()
        threading.Thread(target=self._tester_fil, args=(f, cle),
                         daemon=True).start()

    def _tester_fil(self, fournisseur, cle):
        try:
            reponse = assistant_ia.interroger(
                "Réponds « pong » et rien d'autre.",
                "Tu es un serveur de test. Réponds uniquement par pong.",
                fournisseur=fournisseur, cle=cle, timeout=20)
            ok = "pong" in reponse.lower()
            msg = ("✓ Clé valide, l'IA répond." if ok
                   else f"⚠ L'IA a répondu mais pas comme attendu : "
                        f"{reponse[:80]}")
            couleur = "#a7f3d0" if ok else "#fbbf24"
        except assistant_ia.ErreurIA as e:
            msg = f"✗ {e}"
            couleur = "#f87171"
        except Exception as e:
            msg = f"✗ Erreur inattendue : {e}"
            couleur = "#f87171"
        self.fen.after(0, self._afficher_test, msg, couleur)

    def _afficher_test(self, msg, couleur):
        self.btn_tester.configure(state="normal", text="🔎 Tester")
        self.lbl_etat.configure(text=msg, fg=couleur)

    def _enregistrer(self):
        f = self.var_fournisseur.get()
        self.prefs["ia"]["fournisseur"] = f
        if assistant_ia.CATALOGUE[f].besoin_cle:
            preferences.ecrire_cle(self.prefs, f,
                                    self.var_cle.get().strip())
        preferences.sauver_preferences(self.prefs)
        if self.on_ferme:
            self.on_ferme()
        self.fen.destroy()
