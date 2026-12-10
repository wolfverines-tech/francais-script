"""
Français'Script — assistant de saisie de l'éditeur
==================================================

Se branche sur un tk.Text : propose la complétion en cours de frappe,
affiche l'aide aux paramètres après « nom( » et suggère la ligne suivante
en gris.

Touches :
    Ctrl+Espace    ouvrir manuellement la liste des propositions
    ↑ ↓            naviguer dans la liste
    Entrée / Tab   accepter la proposition sélectionnée
    Tab (hors      accepter la préemption grise si elle est visible
    liste)
    Échap          fermer la liste ou la préemption
    (frappe)       filtre la liste, ou l'ouvre après 2 lettres
"""

from __future__ import annotations
import tkinter as tk

from .autocompletion import (analyser_contexte, suggerer, developper,
                             aide_appel, preemption)


COULEURS_CATEGORIE = {
    "fonction":   "#c4b5fd",
    "fonction ↳": "#f0abfc",   # définie par l'utilisateur
    "mot-clé":    "#f9a8d4",
    "directive":  "#fbbf24",
    "constante":  "#a3e635",
    "variable":   "#93c5fd",
    "broche":     "#7dd3fc",
    "structure":  "#fdba74",
}


class AssistantSaisie:
    """Se colle à un tk.Text existant sans le remplacer."""

    def __init__(self, editeur: tk.Text, cible_nom=lambda: "PC"):
        self.editeur = editeur
        self.cible_nom = cible_nom
        self.liste = None                # Toplevel avec Listbox
        self.propositions = []
        self.mot_debut = None            # (ligne, colonne) où commence le mot
        self.tag_pre = "assistant_preemption"
        self.tag_signature = "assistant_signature"
        editeur.tag_configure(self.tag_pre, foreground="#6d6890")
        # aide aux paramètres : petite étiquette flottante
        self.aide = tk.Label(editeur, bg="#0f0e1e", fg="#e8e5f5",
                             bd=1, relief="solid",
                             font=("Consolas", 9), padx=6, pady=2,
                             wraplength=520, justify="left")
        # branchements sur les évènements de l'éditeur
        editeur.bind("<KeyRelease>", self._apres_frappe, add="+")
        editeur.bind("<Key>", self._avant_frappe, add="+")
        editeur.bind("<Control-space>", self._ouvrir_a_la_main)
        editeur.bind("<ButtonPress-1>", lambda e: self._tout_fermer())
        editeur.bind("<FocusOut>", lambda e: self._tout_fermer())
        self.actif = True

    # ─── contexte ───────────────────────────────────────────────

    def _contexte(self):
        code = self.editeur.get("1.0", "end-1c")
        return analyser_contexte(code, self.cible_nom())

    def _mot_en_cours(self):
        """Le mot à l'endroit du curseur (identifiant en cours de frappe)."""
        ligne, col = map(int, self.editeur.index("insert").split("."))
        debut_ligne = self.editeur.get(f"{ligne}.0", f"{ligne}.{col}")
        i = len(debut_ligne)
        while i > 0 and (debut_ligne[i - 1].isalnum()
                         or debut_ligne[i - 1] == "_"):
            i -= 1
        return debut_ligne[i:], (ligne, i)

    # ─── frappe ─────────────────────────────────────────────────

    def _avant_frappe(self, event):
        if not self.actif:
            return None
        # navigation dans la liste ouverte
        if self.liste is not None and event.keysym in (
                "Up", "Down", "Return", "Tab", "Escape"):
            if event.keysym == "Up":
                self._deplacer_selection(-1)
                return "break"
            if event.keysym == "Down":
                self._deplacer_selection(+1)
                return "break"
            if event.keysym in ("Return", "Tab"):
                self._accepter_liste()
                return "break"
            if event.keysym == "Escape":
                self._fermer_liste()
                return "break"
        # Tab hors liste : accepter la préemption si elle est là
        if event.keysym == "Tab" and self._preemption_visible():
            self._accepter_preemption()
            return "break"
        if event.keysym == "Escape":
            self._effacer_preemption()

    def _apres_frappe(self, event):
        if not self.actif:
            return
        if event.keysym in ("Up", "Down", "Tab", "Escape",
                            "Left", "Right", "Home", "End",
                            "Prior", "Next"):
            return
        if event.keysym == "Return":
            self._suggérer_preemption()
            return
        mot, debut = self._mot_en_cours()
        if len(mot) >= 2 or self.liste is not None:
            self._ouvrir_ou_maj(mot, debut)
        else:
            self._fermer_liste()
        self._maj_aide_parametres()

    def _ouvrir_a_la_main(self, event):
        if not self.actif:
            return
        mot, debut = self._mot_en_cours()
        self._ouvrir_ou_maj(mot, debut, forcer=True)
        return "break"

    # ─── liste de propositions ──────────────────────────────────

    def _ouvrir_ou_maj(self, mot, debut, forcer=False):
        contexte = self._contexte()
        self.propositions = suggerer(mot, contexte) if mot else \
            (suggerer("", contexte) if forcer else [])
        if not self.propositions:
            self._fermer_liste()
            return
        self.mot_debut = debut
        if self.liste is None:
            self._creer_liste()
        self._remplir_liste()
        self._placer_liste()

    def _creer_liste(self):
        haut = tk.Toplevel(self.editeur)
        haut.overrideredirect(True)
        haut.configure(bg="#141225")
        try:
            haut.attributes("-topmost", True)
        except tk.TclError:
            pass
        cadre = tk.Frame(haut, bg="#141225", bd=1, relief="solid",
                         highlightbackground="#a78bfa",
                         highlightthickness=1)
        cadre.pack(fill="both", expand=True)
        self.boite = tk.Listbox(cadre, bg="#1e1b35", fg="#e8e5f5",
                                selectbackground="#8b5cf6",
                                selectforeground="white", bd=0,
                                activestyle="none", exportselection=False,
                                font=("Consolas", 10), height=8, width=42)
        self.boite.pack(side="left", fill="both")
        self.detail = tk.Label(cadre, bg="#141225", fg="#a8a3c8",
                               font=("Segoe UI", 9), justify="left",
                               anchor="nw", padx=8, pady=6,
                               wraplength=320)
        self.detail.pack(side="right", fill="both", expand=True)
        self.boite.bind("<Double-Button-1>", lambda e: self._accepter_liste())
        self.boite.bind("<<ListboxSelect>>", lambda e: self._maj_detail())
        self.liste = haut

    def _remplir_liste(self):
        self.boite.delete(0, "end")
        for p in self.propositions:
            self.boite.insert("end", f"  {p['texte']}")
        self.boite.selection_set(0)
        self._maj_detail()

    def _placer_liste(self):
        ligne, col = self.mot_debut
        x, y, _, h = self.editeur.bbox(f"{ligne}.{col}") or (0, 0, 0, 14)
        rx = self.editeur.winfo_rootx() + x
        ry = self.editeur.winfo_rooty() + y + h + 2
        # ne dépasse pas de l'écran
        largeur = 42 * 8 + 340
        ecran = self.editeur.winfo_screenwidth()
        if rx + largeur > ecran:
            rx = max(0, ecran - largeur - 20)
        self.liste.geometry(f"+{rx}+{ry}")

    def _maj_detail(self):
        sel = self.boite.curselection()
        if not sel:
            return
        p = self.propositions[sel[0]]
        from .autocompletion import SIGNATURES
        titre = f"{p['categorie']}\n\n"
        sig = SIGNATURES.get(p["texte"])
        if sig:
            texte = titre + sig.texte() + "\n\n" + sig.role
            if sig.exemple:
                texte += "\n\nExemple :\n" + sig.exemple
        else:
            texte = titre + (p["description"] or "")
        self.detail.configure(text=texte,
                              fg=COULEURS_CATEGORIE.get(p["categorie"],
                                                        "#a8a3c8"))

    def _deplacer_selection(self, delta):
        sel = self.boite.curselection()
        if not sel:
            return
        n = self.boite.size()
        i = (sel[0] + delta) % n
        self.boite.selection_clear(0, "end")
        self.boite.selection_set(i)
        self.boite.see(i)
        self._maj_detail()

    def _accepter_liste(self):
        sel = self.boite.curselection()
        if not sel:
            return
        p = self.propositions[sel[0]]
        # remplace le mot en cours par la vraie forme (avec structure)
        ligne, col_debut = self.mot_debut
        ligne_texte = self.editeur.get(f"{ligne}.0", f"{ligne}.end")
        indent = ""
        for c in ligne_texte:
            if c in " \t":
                indent += c
            else:
                break
        texte, decalage = developper(p["texte"], indent)
        col_fin = int(self.editeur.index("insert").split(".")[1])
        self.editeur.delete(f"{ligne}.{col_debut}", f"{ligne}.{col_fin}")
        self.editeur.insert(f"{ligne}.{col_debut}", texte)
        # calcule où placer le curseur (peut être sur une ligne différente)
        lignes_ajoutees = texte[:decalage].count("\n")
        if lignes_ajoutees:
            derniere = texte[:decalage].rfind("\n")
            col_curseur = decalage - derniere - 1
        else:
            col_curseur = col_debut + decalage
        self.editeur.mark_set("insert",
                              f"{ligne + lignes_ajoutees}.{col_curseur}")
        self._fermer_liste()
        self._maj_aide_parametres()
        self._suggérer_preemption()
        self.editeur.event_generate("<KeyRelease>")

    def _fermer_liste(self):
        if self.liste is not None:
            self.liste.destroy()
            self.liste = None

    # ─── aide aux paramètres ────────────────────────────────────

    def _maj_aide_parametres(self):
        ligne, col = map(int, self.editeur.index("insert").split("."))
        ligne_texte = self.editeur.get(f"{ligne}.0", f"{ligne}.end")
        info = aide_appel(ligne_texte, col)
        if info is None:
            self.aide.place_forget()
            return
        sig, courant = info
        # met en gras le paramètre à l'index courant
        parts = []
        for i, (n, t, d) in enumerate(sig.parametres):
            item = f"{n}={d}" if d is not None else n
            if i == courant and i < len(sig.parametres):
                item = "◆" + item + "◆"
            parts.append(item)
        libelle = f"{sig.nom}({', '.join(parts)})"
        if courant < len(sig.parametres):
            n, t, _ = sig.parametres[courant]
            libelle += f"    ← {n} : {t}"
        else:
            libelle += "    ← trop d'arguments"
        self.aide.configure(text=libelle)
        x, y, _, h = self.editeur.bbox(f"{ligne}.{col}") or (0, 0, 0, 14)
        # sous la ligne du curseur pour ne pas cacher la ligne précédente
        self.aide.place(x=max(0, x), y=y + h + 2)
        self.aide.lift()

    # ─── préemption ─────────────────────────────────────────────

    def _preemption_visible(self):
        r = self.editeur.tag_ranges(self.tag_pre)
        if not r:
            return False
        # le curseur doit être juste avant la préemption
        return str(self.editeur.index("insert")) == str(r[0])

    def _effacer_preemption(self):
        for _ in range(50):
            r = self.editeur.tag_ranges(self.tag_pre)
            if not r:
                break
            self.editeur.delete(r[0], r[1])

    def _suggérer_preemption(self):
        self._effacer_preemption()
        curseur = self.editeur.index("insert")
        # préemption seulement si la ligne actuelle est vide (Entrée juste
        # tapé, ou curseur amené sur une ligne vide)
        debut_ligne = self.editeur.get(f"{curseur} linestart", curseur)
        fin_ligne = self.editeur.get(curseur, f"{curseur} lineend")
        if fin_ligne.strip() or debut_ligne.strip():
            return
        # coupe le programme à la ligne précédente pour l'analyse
        ligne, _ = map(int, str(curseur).split("."))
        avant = self.editeur.get("1.0", f"{ligne}.0")
        if not avant.strip():
            return
        contexte = self._contexte()
        ligne_suivante = preemption(avant, contexte)
        if not ligne_suivante:
            return
        # affiche la ligne en gris ; le curseur reste là où il est
        # retire l'éventuelle indentation en trop : l'éditeur en a peut-être
        # ajouté à Entrée, et preemption() en a mis pour respecter le style
        marque = self.editeur.index("insert")
        deja = self.editeur.get(f"{marque} linestart", marque)
        if ligne_suivante.startswith(deja):
            ligne_suivante = ligne_suivante[len(deja):]
        self.editeur.insert(marque, ligne_suivante, self.tag_pre)
        self.editeur.mark_set("insert", marque)

    def _accepter_preemption(self):
        r = self.editeur.tag_ranges(self.tag_pre)
        if not r:
            return
        debut, fin = r[0], r[1]
        texte = self.editeur.get(debut, fin)
        self.editeur.delete(debut, fin)
        self.editeur.insert(debut, texte)
        self.editeur.mark_set("insert",
                              str(debut) + f" + {len(texte)}c")

    # ─── fermeture globale ──────────────────────────────────────

    def _tout_fermer(self):
        self._fermer_liste()
        self.aide.place_forget()
        self._effacer_preemption()
