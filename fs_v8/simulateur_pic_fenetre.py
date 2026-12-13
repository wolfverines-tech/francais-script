"""
Français'Script — fenêtre de simulation PIC16 (F6)
===================================================

Dessine la puce avec son vrai brochage (le même que le schéma de
câblage) et fait tourner le .hex dans le simulateur intégré :

- sorties : LED rouge (allumée / éteinte), luminosité en % sur la PWM ;
- entrées : bouton-poussoir vers la masse (appuyé = 0), comme sur le
  schéma avec sa résistance de tirage ;
- canaux analogiques : curseur 0 à 5 V ;
- liaison série : terminal (afficher / UART_envoyer / UART_lire) ;
- EEPROM : contenu des premiers octets.

La simulation avance par tranches dans la boucle Tkinter, calées sur le
temps réel ; si le programme est trop lourd pour suivre, la vitesse
réelle est affichée (ex. « × 0,6 »).
"""
from __future__ import annotations

import time
import tkinter as tk
from typing import Callable, Optional

from .backends.simulateur_pic16 import depuis_hex, ErreurSimulation
from .backends.pic16_puces import PUCES
from .vue_cablage import brochage
from .echelle import Canevas, px, police_px

FOND = "#1a1830"
PANNEAU = "#232041"
EDITEUR = "#1e1b35"
TEXTE = "#e8e5f5"
PALE = "#a8a3c8"
DISCRET = "#6d6890"
ROSE = "#f472b6"
VIOLET = "#8b5cf6"
PAS_BROCHE = 26


class SimulateurPIC:
    def __init__(self, parent, nom_puce: str, resultat,
                 sortie: Optional[Callable[[str], None]] = None):
        self.parent = parent
        self.nom = nom_puce
        self.meta = resultat.metadonnees
        self.hex = self.meta["hex"]
        self.fosc = self.meta["horloge"]
        self.journal = sortie or (lambda m: None)
        self.fen = None
        self.en_pause = False
        self.boutons = {}            # code → état appuyé
        self.leds = {}               # code → id canevas
        self._construire_cpu()

    # ─── processeur ─────────────────────────────────────────────

    def _construire_cpu(self):
        self.cpu = depuis_hex(self.nom, self.hex, self.fosc)
        # entrées utilisées : tirées à 1 (pull-up), comme sur le schéma
        for code in self.meta["entrees"]:
            self.cpu.niveaux_externes[code] = 0 if self.boutons.get(code) \
                else 1
        self.cpu.sortie_serie = self._octet_recu
        self.tampon_utf8 = bytearray()
        self.debut_reel = time.monotonic()
        self.debut_sim = 0
        self.erreur = None

    def _octet_recu(self, octet):
        self.tampon_utf8.append(octet)
        try:
            texte = self.tampon_utf8.decode("utf-8")
        except UnicodeDecodeError:
            if len(self.tampon_utf8) < 4:
                return               # caractère multi-octets incomplet
            texte = self.tampon_utf8.decode("latin-1")
        self.tampon_utf8.clear()
        if self.fen and hasattr(self, "terminal"):
            self.terminal.configure(state="normal")
            self.terminal.insert("end", texte.replace("\r", ""))
            self.terminal.see("end")
            self.terminal.configure(state="disabled")

    # ─── fenêtre ────────────────────────────────────────────────

    def ouvrir(self):
        self.fen = tk.Toplevel(self.parent) if self.parent else tk.Tk()
        if not self.parent:
            from .echelle import initialiser
            initialiser(self.fen)
        self.fen.title(f"Simulation {self.nom} — "
                       f"{self.fosc / 1e6:g} MHz")
        self.fen.configure(bg=FOND)
        self.fen.resizable(False, False)
        self.fen.protocol("WM_DELETE_WINDOW", self.fermer)

        g, d, boitier, _, titre = brochage(self.nom)
        self.gauche, self.droite = g, d
        n = max(len(g), len(d))
        haut = n * PAS_BROCHE + 60
        self.canvas = Canevas(self.fen, width=520, height=haut + 20,
                                bg=EDITEUR, highlightthickness=0)
        self.canvas.pack(side="left", padx=12, pady=12)
        self.canvas.bind("<ButtonPress-1>", self._appui)
        self.canvas.bind("<ButtonRelease-1>", self._relache)
        self._dessiner_puce(titre)

        p = tk.Frame(self.fen, bg=PANNEAU, width=px(300))
        p.pack(side="left", fill="y", padx=(0, 12), pady=12)
        self._titre(p, "SIMULATION")
        self.lbl_temps = tk.Label(p, text="", bg=PANNEAU, fg=TEXTE,
                                  font=("Consolas", 10), justify="left")
        self.lbl_temps.pack(anchor="w", padx=12)
        tk.Label(p, text="Clique sur un bouton pour l'appuyer\n"
                         "(il relie la broche à la masse).",
                 bg=PANNEAU, fg=PALE, font=("Segoe UI", 8),
                 justify="left").pack(anchor="w", padx=12, pady=(2, 6))
        barre = tk.Frame(p, bg=PANNEAU)
        barre.pack(fill="x", padx=12, pady=4)
        style = dict(relief="flat", bd=0, pady=4, font=("Segoe UI", 9))
        self.btn_pause = tk.Button(barre, text="⏸ Pause", bg=VIOLET,
                                   fg="white", command=self._pause, **style)
        self.btn_pause.pack(side="left", expand=True, fill="x", padx=(0, 4))
        tk.Button(barre, text="↻ Relancer", bg="#2a2649", fg=TEXTE,
                  command=self._relancer, **style
                  ).pack(side="left", expand=True, fill="x")

        if self.meta["adc"]:
            self._titre(p, "ENTRÉES ANALOGIQUES")
            self.curseurs = {}
            for canal in self.meta["adc"]:
                ligne = tk.Frame(p, bg=PANNEAU)
                ligne.pack(fill="x", padx=12)
                tk.Label(ligne, text=f"AN{canal}", bg=PANNEAU, fg=TEXTE,
                         width=4, font=("Consolas", 9)).pack(side="left")
                c = tk.Scale(ligne, from_=0, to=5.0, resolution=0.05,
                             orient="horizontal", bg=PANNEAU, fg=TEXTE,
                             troughcolor=EDITEUR, highlightthickness=0,
                             length=200, command=lambda v, k=canal:
                             self._analogique(k, float(v)))
                c.set(2.5)
                c.pack(side="left")
                self.curseurs[canal] = c

        if self.meta["uart"]:
            self._titre(p, "TERMINAL SÉRIE (9600 bauds)")
            self.terminal = tk.Text(p, height=10, width=34, bg=EDITEUR,
                                    fg="#34d399", font=("Consolas", 9),
                                    state="disabled", bd=0)
            self.terminal.pack(padx=12)
            envoi = tk.Entry(p, bg=EDITEUR, fg=TEXTE, font=("Consolas", 9),
                             insertbackground=TEXTE)
            envoi.pack(fill="x", padx=12, pady=(4, 0))
            envoi.bind("<Return>", lambda e: (
                self.cpu.recevoir(envoi.get().encode("utf-8")),
                envoi.delete(0, "end")))
            tk.Label(p, text="Entrée : envoie le texte au PIC",
                     bg=PANNEAU, fg=DISCRET, font=("Segoe UI", 8)
                     ).pack(anchor="w", padx=12)

        self._titre(p, "EEPROM (16 premiers octets)")
        self.lbl_eeprom = tk.Label(p, text="", bg=PANNEAU, fg=PALE,
                                   font=("Consolas", 8), justify="left")
        self.lbl_eeprom.pack(anchor="w", padx=12, pady=(0, 10))

        self.debut_reel = time.monotonic()
        self._boucle()

    def _titre(self, parent, texte):
        tk.Label(parent, text=texte, bg=PANNEAU, fg=ROSE,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=12,
                                                    pady=(12, 2))

    # ─── dessin de la puce ──────────────────────────────────────

    def _dessiner_puce(self, titre):
        c = self.canvas
        n = max(len(self.gauche), len(self.droite))
        x_g, x_d, y0 = 180, 340, 40
        c.create_text(260, 18, text=titre, fill=PALE, font=("Segoe UI", 9))
        c.create_rectangle(x_g, y0, x_d, y0 + n * PAS_BROCHE + 10,
                           fill="#2a2649", outline="#8b5cf6", width=2)
        c.create_arc(248, y0 - 12, 272, y0 + 12, start=180, extent=180,
                     style="arc", outline="#8b5cf6", width=2)
        c.create_text(260, y0 + n * PAS_BROCHE / 2, text=self.nom,
                      fill=TEXTE, font=("Segoe UI", 10, "bold"), angle=90)
        self.zones_boutons = []
        from .backends.pic16_puces import PUCES
        canaux = PUCES[self.nom].adc_canaux
        self.analogiques_code = {canaux[k]: f"AN{k} ◐" for k in
                                 self.meta["adc"] if k in canaux}
        for cote, broches, sens in (("g", self.gauche, -1),
                                    ("d", self.droite, 1)):
            x = x_g if cote == "g" else x_d
            for i, (num, lib, role, code) in enumerate(broches):
                y = y0 + 18 + i * PAS_BROCHE
                c.create_line(x, y, x + sens * 12, y, fill=DISCRET, width=2)
                c.create_text(x - sens * 6, y, text=lib, fill=PALE,
                              font=("Segoe UI", 7),
                              anchor="w" if sens < 0 else "e")
                if num != "":
                    c.create_text(x + sens * 6, y - 8, text=str(num),
                                  fill=DISCRET, font=("Segoe UI", 6))
                if code is None:
                    continue
                xi = x + sens * 40
                if code in self.meta["sorties"] or code == self.meta["pwm"]:
                    c.create_line(x + sens * 12, y, xi - sens * 10, y,
                                  fill="#dc2626", width=2)
                    self.leds[code] = (c.create_oval(xi - 9, y - 9, xi + 9,
                                                     y + 9, fill="#3a1010",
                                                     outline="#dc2626"),
                                       c.create_text(xi + sens * 26, y,
                                                     text="", fill=TEXTE,
                                                     font=("Consolas", 8)))
                elif code in self.analogiques_code:
                    c.create_line(x + sens * 12, y, x + sens * 30, y,
                                  fill="#059669", width=2)
                    c.create_text(x + sens * 34, y,
                                  text=self.analogiques_code[code],
                                  fill="#34d399", font=("Consolas", 8, "bold"),
                                  anchor="w" if sens > 0 else "e")
                elif code in self.meta["entrees"]:
                    c.create_line(x + sens * 12, y, x + sens * 26, y,
                                  fill="#2563eb", width=2)
                    xi = x + sens * 46
                    r = c.create_rectangle(xi - 20, y - 9, xi + 20, y + 9,
                                           fill="#1e3a8a", outline="#60a5fa")
                    t = c.create_text(xi, y, text="appui", fill=TEXTE,
                                      font=("Segoe UI", 7))
                    self.zones_boutons.append((xi - 20, y - 9, xi + 20,
                                               y + 9, code, r, t))

    # ─── interaction ────────────────────────────────────────────

    def _bouton_sous(self, x, y):
        for x1, y1, x2, y2, code, r, t in self.zones_boutons:
            if x1 <= x <= x2 and y1 <= y <= y2:
                return code, r, t
        return None

    def _appui(self, ev):
        b = self._bouton_sous(ev.x, ev.y)
        if b:
            code, r, t = b
            self.boutons[code] = True
            self.cpu.niveaux_externes[code] = 0
            self.canvas.itemconfigure(r, fill="#60a5fa")
            self.canvas.itemconfigure(t, text="appuyé")
            self._appuye = b

    def _relache(self, ev):
        b = getattr(self, "_appuye", None)
        if b:
            code, r, t = b
            self.boutons[code] = False
            self.cpu.niveaux_externes[code] = 1
            self.canvas.itemconfigure(r, fill="#1e3a8a")
            self.canvas.itemconfigure(t, text="appui")
            self._appuye = None

    def _analogique(self, canal, volts):
        self.cpu.analogiques[canal] = round(volts / 5.0 * 1023)

    def _pause(self):
        self.en_pause = not self.en_pause
        self.btn_pause.configure(text="▶ Reprendre" if self.en_pause
                                 else "⏸ Pause")
        if not self.en_pause:
            self.debut_reel = time.monotonic()
            self.debut_sim = self.cpu.cycles

    def _relancer(self):
        self._construire_cpu()
        if hasattr(self, "curseurs"):
            for k, c in self.curseurs.items():
                self._analogique(k, float(c.get()))
        if hasattr(self, "terminal"):
            self.terminal.configure(state="normal")
            self.terminal.delete("1.0", "end")
            self.terminal.configure(state="disabled")
        self.journal("↻ Simulation relancée")

    # ─── boucle temps réel ──────────────────────────────────────

    def _boucle(self):
        if not self.fen or not self.fen.winfo_exists():
            return
        if not self.en_pause and self.erreur is None:
            ecoule = time.monotonic() - self.debut_reel
            cible = self.debut_sim + int(ecoule * self.fosc / 4)
            fin_tranche = time.monotonic() + 0.025       # 25 ms de calcul
            try:
                while self.cpu.cycles < cible and \
                        time.monotonic() < fin_tranche:
                    self.cpu.executer(min(cible, self.cpu.cycles + 2000))
            except ErreurSimulation as e:
                self.erreur = str(e)
                self.journal(f"✗ Simulation arrêtée : {e}")
            if self.cpu.cycles < cible - self.fosc / 4 * 0.2:
                # trop lent : on n'accumule pas de retard
                self.debut_reel = time.monotonic()
                self.debut_sim = self.cpu.cycles
                self.vitesse_lente = True
            else:
                self.vitesse_lente = False
        self._afficher()
        self.fen.after(20, self._boucle)

    def _afficher(self):
        c = self.canvas
        for code, (led, txt) in self.leds.items():
            if code == self.meta["pwm"] and self.cpu.ram[
                    self.cpu.adr["CCP1CON"]] & 0x0C == 0x0C:
                pr2 = self.cpu.ram[self.cpu.adr["PR2"]] + 1
                pct = min(100, round(self.cpu.ram[self.cpu.adr["CCPR1L"]]
                                     / pr2 * 100))
                rouge = int(58 + (255 - 58) * pct / 100)
                c.itemconfigure(led, fill=f"#{rouge:02x}{16:02x}{16:02x}")
                c.itemconfigure(txt, text=f"{pct} %")
            else:
                allumee = self.cpu.niveau_sortie(code) == 1
                c.itemconfigure(led, fill="#ff3030" if allumee
                                else "#3a1010")
        secondes = self.cpu.cycles / (self.fosc / 4)
        etat = "en pause" if self.en_pause else (
            "trop lourd pour le temps réel" if getattr(
                self, "vitesse_lente", False) else "temps réel")
        if self.erreur:
            etat = "arrêtée (erreur)"
        self.lbl_temps.configure(
            text=f"Temps simulé : {secondes:8.2f} s\n"
                 f"Cycles       : {self.cpu.cycles:,}".replace(",", " ")
                 + f"\nÉtat         : {etat}")
        octets = self.cpu.eeprom[:16]
        self.lbl_eeprom.configure(
            text=" ".join(f"{b:02X}" for b in octets[:8]) + "\n" +
                 " ".join(f"{b:02X}" for b in octets[8:]))

    def fermer(self):
        if self.fen:
            self.fen.destroy()
            self.fen = None
