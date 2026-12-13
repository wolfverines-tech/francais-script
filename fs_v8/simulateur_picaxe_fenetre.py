"""
Français'Script 10 — Fenêtre de simulation PICAXE
==================================================

Fait tourner le BASIC produit pour une puce PICAXE, en temps réel :
LED sur les sorties, boutons à presser sur les entrées, curseurs pour
les tensions mesurées, barres pour le PWM et terminal série.
"""
from __future__ import annotations

import re
import tkinter as tk

from .backends.simulateur_picaxe import SimulateurPICAXE, ErreurSimulation
from .echelle import px

FOND = "#1a1830"
PANNEAU = "#232041"
PANNEAU_2 = "#2a2649"
TEXTE = "#e8e5f5"
TEXTE_DOUX = "#a8a3c8"
VIOLET = "#a78bfa"
VERT = "#10b981"
ROUGE = "#ef4444"
ORANGE = "#f59e0b"


class SimulateurPICAXEFenetre:
    PERIODE_MS = 40

    def __init__(self, parent, code_basic: str, titre: str = "PICAXE", a_la_fermeture=None, journal=None):
        self.code = code_basic
        self.a_la_fermeture = a_la_fermeture
        self.journal = journal or (lambda m: None)
        self.en_marche = True
        self.vitesse = 1
        self._apres = None

        self.f = tk.Toplevel(parent)
        self.f.title(f"Simulation — {titre}")
        self.f.configure(bg=FOND)
        self.f.geometry(f"{px(760)}x{px(560)}")
        self.f.protocol("WM_DELETE_WINDOW", self.fermer)

        haut = tk.Frame(self.f, bg=PANNEAU)
        haut.pack(fill="x")
        tk.Label(haut, text=f"⚙  {titre} simulée", bg=PANNEAU, fg=TEXTE,
                 font=("Segoe UI", 11, "bold")).pack(side="left", padx=12, pady=8)
        self.lbl_temps = tk.Label(haut, text="0,0 s", bg=PANNEAU, fg=VIOLET, font=("Consolas", 11, "bold"))
        self.lbl_temps.pack(side="left", padx=12)
        self.btn_pause = self._bouton(haut, "⏸  Pause", self._basculer_pause)
        self.btn_pause.pack(side="right", padx=(4, 12), pady=6)
        self._bouton(haut, "↺  Recommencer", self._recommencer).pack(side="right", padx=4, pady=6)
        self.var_vitesse = tk.StringVar(value="×1")
        menu = tk.OptionMenu(haut, self.var_vitesse, "×1", "×2", "×5", "×10", command=self._changer_vitesse)
        menu.config(bg=PANNEAU_2, fg=TEXTE, relief="flat", highlightthickness=0, activebackground=PANNEAU_2)
        menu.pack(side="right", padx=4)
        tk.Label(haut, text="Vitesse", bg=PANNEAU, fg=TEXTE_DOUX, font=("Segoe UI", 9)).pack(side="right")

        corps = tk.Frame(self.f, bg=FOND)
        corps.pack(fill="both", expand=True, padx=10, pady=10)
        self.zone_broches = tk.Frame(corps, bg=FOND)
        self.zone_broches.pack(side="left", fill="y", padx=(0, 10))
        droite = tk.Frame(corps, bg=FOND)
        droite.pack(side="left", fill="both", expand=True)
        tk.Label(droite, text="TERMINAL SÉRIE (afficher)", bg=FOND, fg="#f472b6",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w")
        self.terminal = tk.Text(droite, bg="#0f0e1e", fg="#d1fae5", font=("Consolas", 10),
                                bd=0, padx=8, pady=6, height=10, wrap="word")
        self.terminal.pack(fill="both", expand=True)
        self.lbl_etat = tk.Label(self.f, text="", bg=PANNEAU, fg=TEXTE_DOUX, font=("Segoe UI", 9), anchor="w")
        self.lbl_etat.pack(fill="x", side="bottom")

        self._recommencer()

    # ── outils ───────────────────────────────────────────────────────
    def _bouton(self, parent, texte, commande):
        return tk.Button(parent, text=texte, command=commande, bg=PANNEAU_2, fg=TEXTE,
                         activebackground="#322d5a", activeforeground=TEXTE, relief="flat",
                         font=("Segoe UI", 9), padx=10, pady=3, bd=0, cursor="hand2")

    def _broches_utilisees(self, sim):
        sorties, entrees, adc, pwm = [], [], [], []

        def ajout(liste, b):
            if b and b not in liste:
                liste.append(b)

        for l in sim.instr:
            m = re.match(r"(high|low|toggle|output)\s+(\S+)", l, re.I)
            if m:
                ajout(sorties, self._nom(sim, m.group(2)))
            m = re.match(r"input\s+(\S+)", l, re.I)
            if m:
                ajout(entrees, self._nom(sim, m.group(1)))
            for b in re.findall(r"pin([ABC]\.\d)", l, re.I):
                ajout(entrees, b.upper())
            m = re.match(r"readadc10\s+([^,]+),", l, re.I)
            if m:
                op = m.group(1).strip()
                if op.isdigit():        # X2 : n° de canal ADC
                    try:
                        ajout(adc, sim._canal_vers_broche(int(op)))
                    except Exception:
                        pass
                else:
                    ajout(adc, self._nom(sim, op))
            m = re.match(r"pwm(?:out|duty)\s+(?:pwmdiv\d+\s*,\s*)?([^,]+),", l, re.I)
            if m:
                ajout(pwm, self._nom(sim, m.group(1)))
        return sorties, entrees, adc, pwm

    @staticmethod
    def _nom(sim, op):
        try:
            return sim._broche(op)
        except Exception:
            return None

    # ── construction des commandes de broches ────────────────────────
    def _construire_broches(self):
        for w in self.zone_broches.winfo_children():
            w.destroy()
        sorties, entrees, adc, pwm = self._broches_utilisees(self.sim)
        self.voyants, self.barres_pwm = {}, {}

        def titre(t):
            tk.Label(self.zone_broches, text=t, bg=FOND, fg="#f472b6",
                     font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(8, 2))

        if sorties:
            titre("SORTIES (LED)")
            for b in sorties:
                ligne = tk.Frame(self.zone_broches, bg=FOND)
                ligne.pack(anchor="w", pady=1)
                c = tk.Canvas(ligne, width=px(22), height=px(22), bg=FOND, highlightthickness=0)
                c.pack(side="left")
                rond = c.create_oval(3, 3, px(19), px(19), fill="#3b1d1d", outline="#555")
                tk.Label(ligne, text=b, bg=FOND, fg=TEXTE, font=("Consolas", 10)).pack(side="left", padx=6)
                self.voyants[b] = (c, rond)
        if entrees:
            titre("ENTRÉES (boutons)")
            for b in entrees:
                ligne = tk.Frame(self.zone_broches, bg=FOND)
                ligne.pack(anchor="w", pady=2)
                btn = tk.Button(ligne, text=f"  {b}  appuyer  ", bg=PANNEAU_2, fg=TEXTE, relief="flat",
                                font=("Segoe UI", 9), bd=0, cursor="hand2", activebackground=VIOLET)
                btn.pack(side="left")
                btn.bind("<ButtonPress-1>", lambda e, bb=b, w=btn: self._appui(bb, 1, w))
                btn.bind("<ButtonRelease-1>", lambda e, bb=b, w=btn: self._appui(bb, self._maintenu[bb].get(), w))
                var = tk.IntVar(value=0)
                self._maintenu = getattr(self, "_maintenu", {})
                self._maintenu[b] = var
                tk.Checkbutton(ligne, text="maintenu", variable=var, bg=FOND, fg=TEXTE_DOUX,
                               selectcolor=PANNEAU_2, activebackground=FOND, font=("Segoe UI", 8),
                               command=lambda bb=b, v=var, w=btn: self._appui(bb, v.get(), w)).pack(side="left", padx=6)
        if adc:
            titre("TENSIONS MESURÉES (0 à 1023)")
            for b in adc:
                ligne = tk.Frame(self.zone_broches, bg=FOND)
                ligne.pack(anchor="w")
                tk.Label(ligne, text=b, bg=FOND, fg=TEXTE, font=("Consolas", 10), width=4).pack(side="left")
                s = tk.Scale(ligne, from_=0, to=1023, orient="horizontal", length=px(170), bg=FOND, fg=TEXTE,
                             troughcolor=PANNEAU_2, highlightthickness=0, bd=0, sliderrelief="flat",
                             command=lambda v, bb=b: self.sim.adc.__setitem__(bb, int(float(v))))
                s.set(self.sim.adc.get(b, 512))
                self.sim.adc[b] = s.get()
                s.pack(side="left")
        if pwm:
            titre("PWM (rapport cyclique)")
            for b in pwm:
                ligne = tk.Frame(self.zone_broches, bg=FOND)
                ligne.pack(anchor="w", pady=1)
                tk.Label(ligne, text=b, bg=FOND, fg=TEXTE, font=("Consolas", 10), width=4).pack(side="left")
                c = tk.Canvas(ligne, width=px(170), height=px(14), bg=PANNEAU_2, highlightthickness=0)
                c.pack(side="left", padx=4)
                barre = c.create_rectangle(0, 0, 0, px(14), fill=ORANGE, width=0)
                lbl = tk.Label(ligne, text="0 %", bg=FOND, fg=TEXTE_DOUX, font=("Consolas", 9), width=6)
                lbl.pack(side="left")
                self.barres_pwm[b] = (c, barre, lbl)
        if not (sorties or entrees or adc or pwm):
            tk.Label(self.zone_broches, text="(aucune broche utilisée)", bg=FOND, fg=TEXTE_DOUX).pack()

    def _appui(self, broche, valeur, bouton):
        self.sim.entrees[broche] = 1 if valeur else 0
        bouton.config(bg=VIOLET if valeur else PANNEAU_2)

    # ── marche ───────────────────────────────────────────────────────
    def _recommencer(self):
        if self._apres:
            self.f.after_cancel(self._apres)
        entrees = getattr(getattr(self, "sim", None), "entrees", {})
        adc = getattr(getattr(self, "sim", None), "adc", {})
        try:
            self.sim = SimulateurPICAXE(self.code)
        except ErreurSimulation as e:
            self.lbl_etat.config(text=f"  ✗ {e}", fg=ROUGE)
            return
        self.sim.entrees.update(entrees)
        self.sim.adc.update(adc)
        self._maintenu = {}
        self._construire_broches()
        self.terminal.delete("1.0", "end")
        self._deja_affiche = 0
        self.en_marche = True
        self.btn_pause.config(text="⏸  Pause")
        self.lbl_etat.config(text="  ▶ En marche", fg=VERT)
        self._tic()

    def _basculer_pause(self):
        self.en_marche = not self.en_marche
        self.btn_pause.config(text="⏸  Pause" if self.en_marche else "▶  Reprendre")
        self.lbl_etat.config(text="  ▶ En marche" if self.en_marche else "  ⏸ En pause",
                             fg=VERT if self.en_marche else ORANGE)
        if self.en_marche:
            self._tic()

    def _changer_vitesse(self, v):
        self.vitesse = int(v.strip("×"))

    def _tic(self):
        if not self.en_marche:
            return
        avant = self.sim.temps_ms
        try:
            etat = self.sim.executer(duree_ms=avant + self.PERIODE_MS * self.vitesse, pas_max=20000)
        except ErreurSimulation as e:
            self.lbl_etat.config(text=f"  ✗ {e}", fg=ROUGE)
            self.journal(f"✗ Simulation : {e}")
            return
        if self.sim.temps_ms == avant and etat != "fin":
            # programme qui tourne sans pause (il surveille une entrée) : le temps passe quand même
            self.sim.temps_ms += self.PERIODE_MS * self.vitesse
        self._rafraichir()
        if etat == "fin":
            self.lbl_etat.config(text="  ■ Programme terminé (end)", fg=TEXTE_DOUX)
            return
        self._apres = self.f.after(self.PERIODE_MS, self._tic)

    def _rafraichir(self):
        s = self.sim
        self.lbl_temps.config(text=f"{s.temps_ms / 1000:.1f} s".replace(".", ","))
        for b, (c, rond) in self.voyants.items():
            allume = s.sorties.get(b) == 1
            c.itemconfig(rond, fill=ROUGE if allume else "#3b1d1d", outline="#fca5a5" if allume else "#555")
        for b, (c, barre, lbl) in self.barres_pwm.items():
            periode, rapport = s.pwm.get(b, (0, 0))
            maxi = 4 * (periode + 1) if periode else 1
            pct = max(0, min(100, round(100 * rapport / maxi)))
            c.coords(barre, 0, 0, int(px(170) * pct / 100), px(14))
            lbl.config(text=f"{pct} %")
        if len(s.terminal) > self._deja_affiche:
            self.terminal.insert("end", s.terminal[self._deja_affiche:])
            self._deja_affiche = len(s.terminal)
            self.terminal.see("end")

    def fermer(self):
        self.en_marche = False
        if self._apres:
            try:
                self.f.after_cancel(self._apres)
            except Exception:
                pass
        try:
            self.f.destroy()
        except Exception:
            pass
        if self.a_la_fermeture:
            cb, self.a_la_fermeture = self.a_la_fermeture, None
            cb()
