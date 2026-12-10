"""
Boîte de dialogue « Assistant IA » de Français'Script.

Ouverte par Ctrl+I. L'utilisateur saisit ce qu'il veut, l'IA renvoie du
code Français'Script prêt à insérer dans l'éditeur. Optionnellement,
FS compile le code en fond ; s'il ne compile pas, il demande à l'IA de
corriger avec l'erreur en contexte (jusqu'à 2 essais).

Le vrai savoir-faire est dans le prompt système fabriqué au moment de
l'appel : il donne à l'IA la syntaxe, la cible en cours et les
fonctions natives disponibles. Voir prompt_ia.py.
"""

from __future__ import annotations
import threading
import tkinter as tk
from tkinter import ttk, messagebox

from . import assistant_ia, preferences, prompt_ia, boucle_compilation


FOND = "#1e1b35"
PANNEAU = "#232041"
TEXTE = "#e8e5f5"
PALE = "#a8a3c8"
ROSE = "#f472b6"
VIOLET = "#a78bfa"


class DialogueIA:
    """Une fenêtre modale non-modale pour dialoguer avec l'IA."""

    def __init__(self, parent, cible_actuelle, inserer_code, journal=print):
        """
        parent : la fenêtre principale de FS
        cible_actuelle : la Cible sélectionnée (pour le prompt système)
        inserer_code : fonction(code_str) appelée si l'utilisateur insère
        journal : fonction(str) pour la console
        """
        self.parent = parent
        self.cible = cible_actuelle
        self.inserer_code = inserer_code
        self.journal = journal
        self.prefs = preferences.charger_preferences()
        self.derniere_reponse = ""
        self._construire()

    def _construire(self):
        self.fen = tk.Toplevel(self.parent)
        self.fen.title("Assistant IA — Français'Script")
        self.fen.geometry("720x620")
        self.fen.configure(bg=FOND)
        self.fen.transient(self.parent)

        # En-tête : cible et fournisseur
        haut = tk.Frame(self.fen, bg=PANNEAU)
        haut.pack(fill="x", padx=0, pady=0)
        tk.Label(haut, text=f"Cible : {self.cible.nom}", bg=PANNEAU,
                 fg=PALE, font=("Segoe UI", 9)).pack(side="left",
                                                     padx=10, pady=6)
        f = self.prefs["ia"]["fournisseur"]
        libelle_f = assistant_ia.CATALOGUE.get(
            f, assistant_ia.CATALOGUE[assistant_ia.DEFAUT]).nom_affichage
        self.lbl_fournisseur = tk.Label(haut,
            text=f"Fournisseur : {libelle_f}",
            bg=PANNEAU, fg=PALE, font=("Segoe UI", 9))
        self.lbl_fournisseur.pack(side="left", padx=10)
        tk.Button(haut, text="⚙ Préférences", bg=PANNEAU, fg=TEXTE,
                  relief="flat", bd=0, cursor="hand2",
                  command=self._ouvrir_preferences,
                  font=("Segoe UI", 9)).pack(side="right", padx=8, pady=6)

        # Zone du prompt
        tk.Label(self.fen, text="Que veux-tu faire ?",
                 bg=FOND, fg=ROSE,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w",
                                                     padx=12, pady=(10, 4))
        cadre_prompt = tk.Frame(self.fen, bg=FOND)
        cadre_prompt.pack(fill="x", padx=12)
        self.zone_prompt = tk.Text(cadre_prompt, height=5, bg=PANNEAU,
            fg=TEXTE, insertbackground=TEXTE, relief="flat",
            font=("Segoe UI", 10), wrap="word")
        self.zone_prompt.pack(fill="x", expand=True)
        self.zone_prompt.insert("1.0",
            "Exemple : fais clignoter la LED soudée sur la carte "
            "toutes les 500 ms.")
        self.zone_prompt.tag_add("exemple", "1.0", "end")
        self.zone_prompt.tag_configure("exemple", foreground=PALE)
        self.zone_prompt.bind("<FocusIn>", self._effacer_exemple, add="+")
        self.zone_prompt.focus_set()

        # Mode et bouton Demander
        cadre_actions = tk.Frame(self.fen, bg=FOND)
        cadre_actions.pack(fill="x", padx=12, pady=8)
        tk.Label(cadre_actions, text="Mode :", bg=FOND, fg=PALE,
                 font=("Segoe UI", 9)).pack(side="left")
        self.var_mode = tk.StringVar(value=self.prefs["ia"]["mode"])
        ttk.Combobox(cadre_actions, textvariable=self.var_mode,
                     values=("expliquer", "coder"), width=12,
                     state="readonly").pack(side="left", padx=6)
        tk.Label(cadre_actions,
                 text="   expliquer = code + commentaires en français",
                 bg=FOND, fg=PALE,
                 font=("Segoe UI", 8)).pack(side="left")
        self.btn_demander = tk.Button(cadre_actions, text="▶ Demander",
            bg="#10b981", fg="white", relief="flat", bd=0,
            padx=16, pady=4, cursor="hand2",
            font=("Segoe UI", 10, "bold"),
            command=self._demander)
        self.btn_demander.pack(side="right")
        self.fen.bind("<Control-Return>", lambda _: self._demander())

        # Bandeau d'état
        self.lbl_etat = tk.Label(self.fen, text="",
                                  bg=FOND, fg=PALE, anchor="w",
                                  font=("Segoe UI", 9))
        self.lbl_etat.pack(fill="x", padx=12)

        # Zone de résultat
        tk.Label(self.fen, text="Réponse de l'IA :",
                 bg=FOND, fg=ROSE,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w",
                                                     padx=12, pady=(10, 4))
        cadre_res = tk.Frame(self.fen, bg=FOND)
        cadre_res.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        scr = tk.Scrollbar(cadre_res)
        scr.pack(side="right", fill="y")
        self.zone_reponse = tk.Text(cadre_res, bg=PANNEAU, fg=TEXTE,
            relief="flat", font=("Consolas", 10), wrap="word",
            yscrollcommand=scr.set)
        self.zone_reponse.pack(fill="both", expand=True)
        scr.configure(command=self.zone_reponse.yview)
        self.zone_reponse.tag_configure("code", background="#2a2650",
                                         font=("Consolas", 10))
        self.zone_reponse.tag_configure("commentaire", foreground=PALE,
                                         font=("Segoe UI", 10, "italic"))

        # Boutons du bas
        bas = tk.Frame(self.fen, bg=FOND)
        bas.pack(fill="x", padx=12, pady=8)
        self.btn_inserer = tk.Button(bas, text="↓ Insérer dans l'éditeur",
            bg=VIOLET, fg="white", relief="flat", bd=0, padx=12, pady=4,
            cursor="hand2", font=("Segoe UI", 9, "bold"),
            state="disabled", command=self._inserer)
        self.btn_inserer.pack(side="left")
        self.btn_copier = tk.Button(bas, text="⧉ Copier le code",
            bg=PANNEAU, fg=TEXTE, relief="flat", bd=0, padx=12, pady=4,
            cursor="hand2", font=("Segoe UI", 9),
            state="disabled", command=self._copier)
        self.btn_copier.pack(side="left", padx=6)
        tk.Button(bas, text="Fermer",
            bg=PANNEAU, fg=TEXTE, relief="flat", bd=0, padx=12, pady=4,
            cursor="hand2", font=("Segoe UI", 9),
            command=self.fen.destroy).pack(side="right")

    def _effacer_exemple(self, _ev=None):
        if self.zone_prompt.tag_ranges("exemple"):
            self.zone_prompt.delete("1.0", "end")
            self.zone_prompt.tag_remove("exemple", "1.0", "end")

    def _demander(self):
        prompt = self.zone_prompt.get("1.0", "end").strip()
        if not prompt or self.zone_prompt.tag_ranges("exemple"):
            self.lbl_etat.configure(text="⚠ Décris d'abord ce que tu veux.",
                                     fg="#fbbf24")
            return
        self.btn_demander.configure(state="disabled", text="…")
        self.lbl_etat.configure(text="Envoi à l'IA…", fg=PALE)
        self.zone_reponse.delete("1.0", "end")
        self.btn_inserer.configure(state="disabled")
        self.btn_copier.configure(state="disabled")
        threading.Thread(target=self._appel_fil, args=(prompt,),
                         daemon=True).start()

    def _appel_fil(self, prompt):
        """Appel fait dans un fil, pour ne pas geler l'IDE."""
        try:
            systeme = prompt_ia.systeme_pour(self.cible,
                                              mode=self.var_mode.get())
            f = self.prefs["ia"]["fournisseur"]
            modele = self.prefs["ia"]["modeles"].get(f, "")
            cle = preferences.lire_cle(self.prefs, f)
            self.fen.after(0, self.lbl_etat.configure,
                            {"text": "Envoi à l\'IA…", "fg": PALE})
            reponse = assistant_ia.interroger(prompt, systeme,
                                               fournisseur=f, cle=cle,
                                               modele=modele,
                                               journal=self.journal)
            # Boucle de correction : si le code ne compile pas, on
            # demande à l\'IA de corriger, jusqu\'à 2 fois.
            auto = self.prefs["ia"].get("auto_compiler", True)
            avertissement = None
            if auto:
                essai = boucle_compilation.tester_code(reponse, self.cible)
                for tentative in range(2):
                    if essai.reussi:
                        break
                    self.fen.after(0, self.lbl_etat.configure,
                        {"text": f"Le code ne compile pas, "
                                 f"correction en cours ({tentative + 1}/2)…",
                         "fg": "#fbbf24"})
                    correction = boucle_compilation.prompt_de_correction(essai)
                    reponse = assistant_ia.interroger(
                        correction, systeme,
                        fournisseur=f, cle=cle, modele=modele)
                    essai = boucle_compilation.tester_code(
                        reponse, self.cible)
                if not essai.reussi:
                    avertissement = (
                        "Ce code ne compile pas encore après 3 essais : "
                        + "; ".join(essai.erreurs[:2]))
            self.fen.after(0, self._afficher, reponse, None, avertissement)
        except assistant_ia.ErreurIA as e:
            self.fen.after(0, self._afficher, "", str(e), None)
        except Exception as e:
            self.fen.after(0, self._afficher, "",
                           f"Erreur inattendue : {e}", None)

    def _afficher(self, reponse, erreur, avertissement=None):
        self.btn_demander.configure(state="normal", text="▶ Demander")
        if erreur:
            self.lbl_etat.configure(text=f"✗ {erreur}", fg="#f87171")
            return
        if avertissement:
            self.lbl_etat.configure(text=f"⚠ {avertissement}", fg="#fbbf24")
        else:
            self.lbl_etat.configure(text="✓ Réponse reçue, code vérifié.",
                                     fg="#a7f3d0")
        self.derniere_reponse = reponse
        # Colorer les blocs de code
        for morceau, en_code in _decouper_reponse(reponse):
            self.zone_reponse.insert("end", morceau,
                                      "code" if en_code else "")
        # Sauver le choix de mode s'il a changé
        if self.var_mode.get() != self.prefs["ia"]["mode"]:
            self.prefs["ia"]["mode"] = self.var_mode.get()
            preferences.sauver_preferences(self.prefs)
        # Activer les boutons uniquement s'il y a du code
        if _extraire_code(reponse):
            self.btn_inserer.configure(state="normal")
            self.btn_copier.configure(state="normal")

    def _extrait(self) -> str:
        return _extraire_code(self.derniere_reponse)

    def _inserer(self):
        code = self._extrait()
        if code:
            self.inserer_code(code)
            self.lbl_etat.configure(text="✓ Code inséré dans l'éditeur.",
                                     fg="#a7f3d0")

    def _copier(self):
        code = self._extrait()
        if code:
            self.fen.clipboard_clear()
            self.fen.clipboard_append(code)
            self.lbl_etat.configure(text="✓ Code copié.", fg="#a7f3d0")

    def _ouvrir_preferences(self):
        from .preferences_dialogue import DialoguePreferencesIA
        DialoguePreferencesIA(self.fen, on_ferme=self._recharger_prefs)

    def _recharger_prefs(self):
        self.prefs = preferences.charger_preferences()
        f = self.prefs["ia"]["fournisseur"]
        libelle = assistant_ia.CATALOGUE.get(
            f, assistant_ia.CATALOGUE[assistant_ia.DEFAUT]).nom_affichage
        self.lbl_fournisseur.configure(text=f"Fournisseur : {libelle}")


# ═════════════════════════════════════════════════════════════
# Aide au découpage de la réponse
# ═════════════════════════════════════════════════════════════

def _decouper_reponse(texte: str):
    """Découpe une réponse Markdown en (morceau, en_code)."""
    lignes = texte.split("\n")
    en_code = False
    tampon = []
    resultat = []
    for l in lignes:
        if l.strip().startswith("```"):
            if tampon:
                resultat.append(("\n".join(tampon) + "\n", en_code))
                tampon = []
            en_code = not en_code
            continue
        tampon.append(l)
    if tampon:
        resultat.append(("\n".join(tampon) + "\n", en_code))
    return resultat


def _extraire_code(texte: str) -> str:
    """Renvoie le contenu des blocs ```code``` d'une réponse Markdown.
    S'il n'y en a pas, tente d'attraper les lignes qui ressemblent à du
    code FS (« fonction », « fin », « si », « tantque »)."""
    if not texte:
        return ""
    blocs = []
    lignes = texte.split("\n")
    dedans = False
    courant = []
    for l in lignes:
        if l.strip().startswith("```"):
            if dedans and courant:
                blocs.append("\n".join(courant))
                courant = []
            dedans = not dedans
            continue
        if dedans:
            courant.append(l)
    if courant:
        blocs.append("\n".join(courant))
    if blocs:
        return "\n\n".join(blocs).strip()
    # fallback : rien détecté, on renvoie tout brut
    return texte.strip()
