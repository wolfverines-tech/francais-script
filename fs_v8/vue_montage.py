"""
Français'Script — Montage sur platine d'essai et simulation vivante (face
avant) pour les microcontrôleurs
========================================================================

Le montage est déduit du code, comme le schéma de câblage : la puce sur
une platine d'essai, et pour chaque broche utilisée son composant câblé
(LED + résistance, bouton, potentiomètre, capteur de roue, afficheur
HT1621). Les composants se déplacent à la souris.

▶ Simuler : le programme tourne dans le simulateur de la puce (PIC :
instruction par instruction ; ESP32 / Pico : MicroPython) et le montage
devient une face avant : LED allumées, boutons à presser (clic maintenu),
potentiomètres à tourner (glisser), afficheurs animés, terminal série.
"""
from __future__ import annotations

import math
import time
import tkinter as tk
from typing import Optional

from .echelle import Canevas, px
from .vue_cablage import analyser_cablage, brochage

FOND = "#1e1b35"
PANNEAU = "#232041"
TEXTE = "#e8e5f5"
PALE = "#a8a3c8"
ROSE = "#f472b6"
VIOLET = "#a78bfa"
PLATINE = "#f4f1e8"
TROU = "#c9c3b0"
TERM_FOND, TERM_TEXTE = "#141225", "#34d399"
ATTENTE_FOND, ATTENTE_TEXTE = "#3b3466", "#fcd34d"
ACTIF_FOND, ACTIF_TEXTE = "#065f46", "#a7f3d0"

THEMES = {
    "fonce": dict(FOND="#1e1b35", PANNEAU="#232041", TEXTE="#e8e5f5",
                  PALE="#a8a3c8", ROSE="#f472b6", VIOLET="#a78bfa",
                  TERM_FOND="#141225", TERM_TEXTE="#34d399",
                  ATTENTE_FOND="#3b3466", ATTENTE_TEXTE="#fcd34d",
                  ACTIF_FOND="#065f46", ACTIF_TEXTE="#a7f3d0"),
    "clair": dict(FOND="#e9ecf0", PANNEAU="#f6f7f9", TEXTE="#1f2328",
                  PALE="#57606a", ROSE="#be185d", VIOLET="#6d28d9",
                  TERM_FOND="#ffffff", TERM_TEXTE="#065f46",
                  ATTENTE_FOND="#fff7d6", ATTENTE_TEXTE="#7c5800",
                  ACTIF_FOND="#dcfce7", ACTIF_TEXTE="#14532d"),
}


def appliquer_theme(nom: str):
    """« clair » ou « fonce » : à appeler avant de créer la vue."""
    globals().update(THEMES.get(nom, THEMES["fonce"]))


class CanevasZoom(Canevas):
    """Canevas en coordonnées logiques, avec un zoom qui fait tenir la
    platine dans la fenêtre (textes compris)."""
    zoom = 1.0

    def _f(self):
        from . import echelle
        return echelle.ECHELLE * self.zoom

    def _create(self, genre, args, kw):
        f = self._f()
        args = tuple(a * f if isinstance(a, (int, float)) else a
                     for a in (args[0] if len(args) == 1 and
                               isinstance(args[0], (list, tuple))
                               else args))
        if "width" in kw and genre != "window":
            try:
                kw["width"] = max(1, float(kw["width"]) * f)
            except (TypeError, ValueError):
                pass
        if "font" in kw and isinstance(kw["font"], tuple) and \
                len(kw["font"]) > 1:
            fo = list(kw["font"])
            fo[1] = max(6, round(fo[1] * self.zoom))
            kw["font"] = tuple(fo)
        if genre == "text" and "width" in kw:
            pass
        return tk.Canvas._create(self, genre, args, kw)

    def coords(self, *args):
        f = self._f()
        if len(args) > 1:
            args = (args[0],) + tuple(a * f for a in args[1:])
        r = tk.Canvas.coords(self, *args)
        return [v / f for v in r] if isinstance(r, list) else r

    def move(self, tag, dx, dy):
        f = self._f()
        return tk.Canvas.move(self, tag, dx * f, dy * f)

    def bbox(self, *args):
        f = self._f()
        r = tk.Canvas.bbox(self, *args)
        return tuple(v / f for v in r) if r else r

    def find_overlapping(self, x1, y1, x2, y2):
        f = self._f()
        return tk.Canvas.find_overlapping(self, x1 * f, y1 * f, x2 * f,
                                          y2 * f)

    def configure(self, cnf=None, **kw):
        if "scrollregion" in kw:
            f = self._f()
            kw["scrollregion"] = tuple(v * f for v in kw["scrollregion"])
        return tk.Canvas.configure(self, cnf, **kw)

    config = configure

    def bind(self, sequence=None, func=None, add=None):
        if func is not None and sequence and ("Button" in sequence or
                                              "Motion" in sequence):
            orig = func

            def func(ev, orig=orig):
                f = self._f() or 1
                ev.x = int(self.canvasx(ev.x) / f)
                ev.y = int(self.canvasy(ev.y) / f)
                return orig(ev)
        return tk.Canvas.bind(self, sequence, func, add)


FIL = {"sortie": "#f59e0b", "entree": "#3b82f6", "adc": "#10b981",
       "compteur": "#a855f7", "ht1621": "#ec4899", "vcc": "#dc2626",
       "gnd": "#111827"}


# ═════════════════════════════════════════════════════════════════════
# MOTEURS : une interface commune aux simulateurs
# ═════════════════════════════════════════════════════════════════════

class MoteurPIC:
    """Simulateur PIC intégré (exécute le vrai .hex)."""

    def __init__(self, nom_puce, resultat, journal):
        from .backends.simulateur_pic16 import depuis_hex
        from .backends.pic16_puces import PUCES
        self.puce = PUCES[nom_puce]
        self.meta = resultat.metadonnees
        self.fosc = self.meta["horloge"]
        self.cpu = depuis_hex(nom_puce, self.meta["hex"], self.fosc)
        for c in self.meta["entrees"]:
            self.cpu.niveaux_externes[c] = 1          # tirage à 1
        self.tampon = bytearray()
        self.journal = journal
        self.cpu.sortie_serie = self._octet
        self.t0 = time.monotonic()
        self.cycles0 = 0
        self.lent = False

    def _octet(self, o):
        self.tampon.append(o)
        try:
            t = self.tampon.decode("utf-8")
        except UnicodeDecodeError:
            return
        self.tampon.clear()
        self.journal(t)

    def avancer(self):
        cible = self.cycles0 + int((time.monotonic() - self.t0)
                                   * self.fosc / 4)
        fin = time.monotonic() + 0.030                # 30 ms de calcul
        while self.cpu.cycles < cible and time.monotonic() < fin:
            self.cpu.executer(min(cible, self.cpu.cycles + 2000))
        self.lent = self.cpu.cycles < cible - self.fosc / 4 * 0.2
        if self.lent:
            self.t0, self.cycles0 = time.monotonic(), self.cpu.cycles

    def sortie(self, code):
        if code == self.meta.get("pwm") and \
                self.cpu.ram[self.cpu.adr["CCP1CON"]] & 0x0C == 0x0C:
            pr2 = self.cpu.ram[self.cpu.adr["PR2"]] + 1
            return min(1.0, self.cpu.ram[self.cpu.adr["CCPR1L"]] / pr2)
        v = self.cpu.niveau_sortie(code)
        return None if v is None else float(v)

    def appuyer(self, code, appuye):
        self.cpu.niveaux_externes[code] = 0 if appuye else 1

    def analogique(self, code, fraction):
        for canal, c in self.puce.adc_canaux.items():
            if c == code:
                self.cpu.analogiques[canal] = round(fraction * 1023)

    def impulsions(self, code, par_s):
        pass

    def afficheurs(self):
        return []

    def temps(self):
        return self.cpu.cycles / (self.fosc / 4)

    def envoyer(self, texte):
        self.cpu.recevoir(texte.encode("utf-8"))

    def arreter(self):
        pass


class MoteurPICAXE:
    """Simulateur du BASIC PICAXE produit par le compilateur."""

    def __init__(self, resultat, journal):
        from .backends.simulateur_picaxe import SimulateurPICAXE
        from .vue_cablage import picaxe_nom
        self.nom = picaxe_nom
        self.sim = SimulateurPICAXE(resultat.code_source)
        self.journal = journal
        self.t0 = time.monotonic()
        self.lu = 0
        self.lent = False

    def avancer(self):
        cible = (time.monotonic() - self.t0) * 1000
        self.sim.executer(duree_ms=cible, pas_max=20_000)
        if self.sim.temps_ms < cible - 500:          # boucle sans pause
            self.t0 = time.monotonic() - self.sim.temps_ms / 1000
        t = self.sim.terminal
        if len(t) > self.lu:
            self.journal(t[self.lu:])
            self.lu = len(t)

    def sortie(self, code):
        b = self.nom(code)
        if b in self.sim.pwm:
            periode, duty = self.sim.pwm[b]
            return min(1.0, duty / max(1, 4 * (periode + 1)))
        v = self.sim.sorties.get(b)
        return None if v is None else float(v)

    def appuyer(self, code, appuye):
        self.sim.entrees[self.nom(code)] = 1 if appuye else 0

    def analogique(self, code, fraction):
        self.sim.adc[self.nom(code)] = round(fraction * 1023)

    def impulsions(self, code, par_s):
        pass

    def afficheurs(self):
        return []

    def temps(self):
        return self.sim.temps_ms / 1000

    def envoyer(self, texte):
        self.sim.entree_serie += texte + "\r\n"   # lu par serrxd

    def arreter(self):
        pass


class MoteurLinux:
    """Programme Python d'une carte Linux, exécuté dans l'IDE : les broches
    sont reliées au montage dessiné (module _fs_sim)."""

    def __init__(self, resultat, journal):
        import sys
        import threading
        import types
        self.sorties, self.entrees, self.pwm = {}, {}, {}
        self.arret = threading.Event()
        self.t0 = time.monotonic()
        self.lent = False
        m = types.ModuleType("_fs_sim")
        m.ecrire = lambda b, v: self.sorties.__setitem__(b, v)
        m.configurer = lambda b, mode: None
        m.lire = lambda b: self.entrees.get(b, 1)
        m.pwm = lambda b, pc: self.pwm.__setitem__(b, pc)

        def attendre(ms):
            if self.arret.wait(max(0, ms) / 1000):
                raise SystemExit
        m.attendre = attendre
        sys.modules["_fs_sim"] = m
        if resultat.metadonnees.get("fenetre"):
            journal("Ce programme ouvre une fenêtre : utilise ▶ Simuler "
                    "pour le voir ; le montage montre seulement les broches.\n")
        espace = {"__name__": "__main__",
                  "print": lambda *a, sep=" ", end="\n", **k:
                  journal(sep.join(str(x) for x in a) + "\n")}

        def trace(frame, evt, arg):
            if self.arret.is_set():
                raise SystemExit
            return trace if evt == "call" else None

        def tourner():
            sys.settrace(trace)
            try:
                exec(compile(resultat.code_source, "programme.py", "exec"),
                     espace)
            except SystemExit:
                pass
            except Exception as e:
                journal(f"✗ {type(e).__name__} : {e}\n")
            finally:
                sys.settrace(None)
        threading.Thread(target=tourner, daemon=True).start()

    def avancer(self):
        pass

    def sortie(self, code):
        if code in self.pwm:
            return self.pwm[code] / 100
        v = self.sorties.get(code)
        return None if v is None else float(v)

    def appuyer(self, code, appuye):
        self.entrees[code] = 0 if appuye else 1   # tirage interne à 1

    def analogique(self, code, fraction):
        pass

    def impulsions(self, code, par_s):
        pass

    def afficheurs(self):
        return []

    def temps(self):
        return time.monotonic() - self.t0

    def envoyer(self, texte):
        pass

    def arreter(self):
        self.arret.set()


class MoteurMicroPython:
    """Simulateur MicroPython (ESP32 / Pico), programme dans un fil."""

    def __init__(self, cible, resultat, journal):
        from .simulateur_ecran import Simulateur
        self.sim = Simulateur(sortie=lambda m: journal(m + "\n"),
                              avec_ecran=False,
                              plateforme="rp2" if cible.famille.value ==
                              "rp2" else "esp32")
        self.sim.lancer(resultat.code_source)
        self.t0 = time.monotonic()
        self.lent = False

    def avancer(self):
        pass                                   # le programme a son fil

    def sortie(self, code):
        v = self.sim.broches.get(code)
        return None if v is None else float(v)

    def appuyer(self, code, appuye):
        s = self.sim
        s.broches[code] = 0 if appuye else 1
        gestion = s.interruptions.get(code)
        if appuye and gestion and code not in s.broches_comptage():
            s.evenements.put(lambda _e, g=gestion, n=code: g(n))

    def analogique(self, code, fraction):
        # une tension par broche (plusieurs potentiomètres indépendants)
        self.sim.valeurs_adc[code] = round(fraction * 4095)

    def impulsions(self, code, par_s):
        self.sim.impulsions_par_s = float(par_s)

    def afficheurs(self):
        return list(self.sim.afficheurs)

    def afficheurs_ext(self):
        return list(self.sim.afficheurs_ext)

    def temps(self):
        return time.monotonic() - self.t0

    def envoyer(self, texte):
        self.sim.envoyer_cable(texte)           # lu par recevoir_valeur

    def arreter(self):
        self.sim.arreter()


# ═════════════════════════════════════════════════════════════════════
# SEGMENTS (afficheurs HT1621 : bit → segment, tables vérifiées)
# ═════════════════════════════════════════════════════════════════════
# bit 7 · 6 c · 5 b · 4 a · 3 d · 2 e · 1 g · 0 f
SEGMENTS = {"a": 4, "b": 5, "c": 6, "d": 3, "e": 2, "f": 0, "g": 1}


def dessiner_chiffre(c, x, y, o, allume=True, t=1.0):
    """Un chiffre 7 segments (octet HT1621) en (x, y), taille t."""
    l, h, e = 14 * t, 13 * t, 2.6 * t
    pos = {"a": (x, y, x + l, y), "b": (x + l, y, x + l, y + h),
           "c": (x + l, y + h, x + l, y + 2 * h), "d": (x, y + 2 * h, x + l,
                                                    y + 2 * h),
           "e": (x, y + h, x, y + 2 * h), "f": (x, y, x, y + h),
           "g": (x, y + h, x + l, y + h)}
    for seg, (x1, y1, x2, y2) in pos.items():
        on = allume and o >> SEGMENTS[seg] & 1
        c.create_line(x1, y1, x2, y2, width=e, capstyle="round",
                      fill="#1f2a14" if on else "#b5c49a")
    if allume and o & 0x80:
        c.create_oval(x - 5 * t, y + 2 * h - 1.5 * t, x - 2 * t,
                      y + 2 * h + 1.5 * t, fill="#1f2a14", outline="")


# ═════════════════════════════════════════════════════════════════════
# VUE MONTAGE
# ═════════════════════════════════════════════════════════════════════

class VueMontage:
    LARGEUR, HAUTEUR = 980, 600

    def __init__(self, parent, journal=None):
        self.parent = parent
        self.journal_ide = journal or (lambda m, n="info": None)
        self.code = ""
        self.cible = None
        self.schema = None
        self.moteur = None
        self.positions = {}          # identifiant de composant → (x, y)
        self.valeurs = {}            # potentiomètres / capteurs : 0..1
        self.appuyes = set()
        self._construire()

    # ─── interface ──────────────────────────────────────────────

    def _construire(self):
        haut = tk.Frame(self.parent, bg=PANNEAU)
        haut.pack(fill="x")
        style = dict(relief="flat", bd=0, padx=12, pady=4,
                     font=("Segoe UI", 9, "bold"), cursor="hand2")
        self.btn = tk.Button(haut, text="▶ Simuler", bg="#10b981",
                             fg="white", command=self.basculer, **style)
        self.btn.pack(side="left", padx=8, pady=6)
        self.lbl = tk.Label(haut, text="", bg=PANNEAU, fg=PALE,
                            font=("Consolas", 9))
        self.lbl.pack(side="left", padx=8)

        # Bandeau d'aide en gros dessous : dit ce que l'utilisateur peut
        # faire selon l'état de la simulation. Change couleur+texte quand
        # basculer() est appelé.
        self.bandeau = tk.Frame(self.parent, bg=ATTENTE_FOND)
        self.bandeau.pack(fill="x")
        self.lbl_aide = tk.Label(self.bandeau,
            text="  ●  Clique sur ▶ Simuler pour lancer le programme.  "
                 "Les LED s\'allumeront, tu pourras appuyer sur les boutons "
                 "et tourner les potentiomètres.",
            bg=ATTENTE_FOND, fg=ATTENTE_TEXTE, anchor="w",
            font=("Segoe UI", 9, "bold"))
        self.lbl_aide.pack(fill="x", padx=10, pady=5)
        corps = tk.Frame(self.parent, bg=FOND)
        corps.pack(fill="both", expand=True)
        cadre = tk.Frame(corps, bg=FOND)
        cadre.pack(side="left", fill="both", expand=True)
        self.canvas = CanevasZoom(cadre, width=300, height=200,
                                  bg=FOND, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=6, pady=6)
        self.canvas.bind("<Configure>", self._ajuster)
        self.canvas.bind("<ButtonPress-1>", self._appui)
        self.canvas.bind("<B1-Motion>", self._glisser)
        self.canvas.bind("<ButtonRelease-1>", self._relacher)
        droite = tk.Frame(corps, bg=PANNEAU, width=px(280))
        droite.pack(side="left", fill="y")
        droite.pack_propagate(False)
        tk.Label(droite, text="SONDES", bg=PANNEAU, fg=ROSE,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=10,
                                                    pady=(10, 2))
        self.sondes = tk.Label(droite, text="", bg=PANNEAU, fg=TEXTE,
                               font=("Consolas", 9), justify="left",
                               anchor="nw")
        self.sondes.pack(fill="x", padx=10)
        tk.Label(droite, text="TERMINAL", bg=PANNEAU, fg=ROSE,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=10,
                                                    pady=(12, 2))
        self.terminal = tk.Text(droite, height=12, bg=TERM_FOND,
                                fg=TERM_TEXTE, font=("Consolas", 9), bd=0,
                                state="disabled", wrap="word")
        self.terminal.pack(fill="both", expand=True, padx=10)
        self.saisie = tk.Entry(droite, bg=TERM_FOND, fg=TEXTE,
                               insertbackground=TEXTE, font=("Consolas", 9))
        self.saisie.pack(fill="x", padx=10, pady=(4, 10))
        self.saisie.bind("<Return>", self._envoyer)

    def _ajuster(self, ev=None):
        """Zoom pour que toute la platine tienne dans la fenêtre."""
        from . import echelle
        c = self.canvas
        w, h = c.winfo_width(), c.winfo_height()
        if w < 50 or h < 50:
            return
        z = min(w / (self.LARGEUR * echelle.ECHELLE),
                h / (self.HAUTEUR * echelle.ECHELLE))
        z = max(0.35, min(1.4, z))
        if abs(z - c.zoom) < 0.01 and not getattr(self, "_forcer", False):
            return
        self._forcer = False
        c.zoom = z
        c.configure(scrollregion=(0, 0, self.LARGEUR, self.HAUTEUR))
        if hasattr(self, "brochage"):
            self.dessiner()
        elif self.cible is not None:
            self._sans_montage(self.cible)

    # ─── chargement ─────────────────────────────────────────────

    def charger_code(self, code: str, cible):
        self.arreter()
        self.code, self.cible = code, cible
        self.schema = analyser_cablage(code)
        if brochage(self.schema.cible) is None:
            self._sans_montage(cible)
            return
        self.composants = self._composants()
        self._disposer()
        self.dessiner()
        n = len(self.composants)
        erreurs = [a for niv, a in self.schema.avertissements if niv == "err"]
        self.lbl.configure(
            text=f"{self.schema.titre} · {n} composant(s)"
                 + (f" · ⚠ {erreurs[0]}" if erreurs else
                    " · ▶ Simuler pour le faire vivre"))

    def _sans_montage(self, cible):
        """PC, micro:bit, écran tactile : pas de platine à dessiner."""
        self.composants = []
        if hasattr(self, "brochage"):
            del self.brochage
        c = self.canvas
        c.delete("all")
        nom = getattr(cible, "nom", "cette carte")
        fam = getattr(getattr(cible, "famille", None), "value", "")
        conseil = ("Pour le micro:bit, le bouton ◉ Simuler montre la carte "
                   "avec sa matrice de LED et ses boutons."
                   if fam == "microbit" else
                   "Le montage simulé sert aux cartes à broches : ESP32, "
                   "Pico, PIC, PICAXE, Raspberry Pi, Orange Pi.\n"
                   "Choisis une de ces cartes (bouton Carte, en haut à "
                   "droite).")
        c.create_text(40, 60, anchor="nw", width=620, fill=TEXTE,
                      font=("Segoe UI", 12, "bold"),
                      text=f"Pas de montage pour {nom}")
        c.create_text(40, 100, anchor="nw", width=620, fill=PALE,
                      font=("Segoe UI", 10), text=conseil)
        self.lbl.configure(text=f"{nom} · pas de platine")

    def _composants(self):
        """Un composant par broche utilisée (déduit du schéma)."""
        s, liste = self.schema, []
        comptage = set()
        ht = {}
        import re
        for m in re.finditer(r"demarrer_comptage\s*\(\s*(\w+)", self.code):
            comptage.add(m.group(1))
        for b in s.broches:
            if b.physique is None:
                continue
            comps = b.composants
            if any(str(c).startswith("AFF") for c in comps):
                for c in comps:
                    nom, _, sig = str(c).partition(".")
                    ht.setdefault(nom, {})[sig] = b
                continue
            genre = {"sortie": "led", "entree": "bouton",
                     "adc": "pot"}.get(b.role, "led")
            if b.nom in comptage or f"pin {b.index_io}" in comptage or \
                    str(b.index_io) in comptage:
                genre = "capteur"
            if any(str(c).startswith("CAP") for c in comps):
                genre = "capteur"
            liste.append({"id": f"{genre}:{b.index_io}", "genre": genre,
                          "broche": b})
        for nom, sig in sorted(ht.items()):
            liste.append({"id": f"lcd:{nom}", "genre": "lcd", "signaux": sig,
                          "nom": nom})
        liste += self._afficheurs_par_fonctions()
        return liste

    # broches I2C par défaut du bus 0 (MicroPython)
    I2C_DEFAUT = {"esp32": {"SDA": 19, "SCL": 18},
                  "rp2": {"SDA": 8, "SCL": 9}}

    def _afficheurs_par_fonctions(self):
        """TM1637 et LCD I2C, repérés dans le code."""
        import re
        from types import SimpleNamespace as NS
        consts = {}
        for m in re.finditer(r"^\s*(\w+)\s*=\s*(\d+)\s*(?:#.*)?$", self.code,
                             re.M):
            consts[m.group(1)] = int(m.group(2))

        def broche(t):
            t = t.strip()
            if t.isdigit():
                return int(t)
            return consts.get(t)
        liste = []
        for k, m in enumerate(re.finditer(
                r"creer_afficheur_tm1637\s*\(\s*(\w+)\s*,\s*(\w+)",
                self.code)):
            sig = {}
            for nom, t in (("CLK", m.group(1)), ("DIO", m.group(2))):
                b = broche(t)
                if b is not None:
                    sig[nom] = NS(index_io=b, nom=f"{nom} {b}")
            liste.append({"id": f"tm:{k}", "genre": "tm1637",
                          "signaux": sig, "nom": f"Afficheur {k + 1}",
                          "rang": k})
        fam = getattr(getattr(self.cible, "famille", None), "value", "")
        for k, m in enumerate(re.finditer(r"creer_lcd_i2c\s*\(([^)]*)\)",
                                          self.code)):
            sig = {n: NS(index_io=b, nom=f"{n} {b}")
                   for n, b in self.I2C_DEFAUT.get(fam, {}).items()}
            liste.append({"id": f"lcdi2c:{k}", "genre": "lcdi2c",
                          "signaux": sig, "nom": f"Écran LCD {k + 1}",
                          "rang": k})
        return liste

    # ─── disposition : puce au centre, chaque composant du côté de sa ───
    # broche et à sa hauteur, afficheurs sous la puce (pas de fil qui fait
    # le tour de la puce). Les positions réglées à la souris sont gardées.

    LARGEURS = {"led": 84, "bouton": 32, "pot": 40, "capteur": 40}
    TAILLES = {"lcd": (150, 56), "tm1637": (152, 64), "lcdi2c": (240, 72)}

    def _disposer(self):
        g, d, boitier, _, titre = brochage(self.schema.cible)
        self.brochage = (g, d, boitier, titre)
        n = max(len(g), len(d))
        self.pas = 22 if n <= 20 else 13
        self.puce_l = 150 if boitier != "module" else 170
        self.puce_x = (self.LARGEUR - self.puce_l) // 2
        self.puce_y = 110
        self.puce_h = n * self.pas + 20
        MODULES = ("lcd", "tm1637", "lcdi2c")
        petits = [c for c in self.composants if c["genre"] not in MODULES]
        lcds = [c for c in self.composants if c["genre"] in MODULES]
        libre = {"g": 90, "d": 90}

        def ordre(c):
            p = self._pos_broche(c["broche"].index_io)
            return p[1] if p else 0
        for c in sorted(petits, key=ordre):
            p = self._pos_broche(c["broche"].index_io)
            _, yb, cote = p if p else (0, self.puce_y, "d")
            y = max(yb - 20, libre[cote])
            libre[cote] = y + 78
            if c["id"] not in self.positions:
                larg = self.LARGEURS.get(c["genre"], 60)
                x = self.puce_x - 110 - larg if cote == "g" else \
                    self.puce_x + self.puce_l + 110
                self.positions[c["id"]] = (x, y)
        # afficheurs empilés sous la puce : leurs fils descendent dans les
        # couloirs de chaque côté de la puce sans traverser d'afficheur
        y_lcd = max(self.puce_y + self.puce_h, *libre.values()) + 40
        for i, c in enumerate(lcds):
            larg = self.TAILLES.get(c["genre"], (150, 56))[0]
            x_lcd = self.puce_x + (self.puce_l - larg) // 2
            if c["id"] not in self.positions:
                self.positions[c["id"]] = (x_lcd, y_lcd)
            y_lcd += self.TAILLES.get(c["genre"], (150, 56))[1] + 50
        # la platine s'allonge si besoin (défilement vertical)
        bas = max([y for _, y in self.positions.values()] +
                  [self.puce_y + self.puce_h]) + 130
        self.HAUTEUR = max(600, bas)
        self._forcer = True           # la taille a pu changer
        self._ajuster()

    def _pos_broche(self, code):
        g, d, _, _ = self.brochage
        for i, b in enumerate(g):
            if b[3] == code and b[2] == "io":
                return self.puce_x, self.puce_y + 18 + i * self.pas, "g"
        for i, b in enumerate(d):
            if b[3] == code and b[2] == "io":
                return (self.puce_x + self.puce_l, self.puce_y + 18 +
                        i * self.pas, "d")
        return None

    # ─── dessin ─────────────────────────────────────────────────

    def dessiner(self):
        c = self.canvas
        c.delete("all")
        self._couloir = 0
        L, H = self.LARGEUR, self.HAUTEUR
        # platine d'essai
        c.create_rectangle(20, 30, L - 20, H - 20, fill=PLATINE,
                           outline="#d6d0bd", width=2)
        for y, coul in ((44, "#dc2626"), (56, "#2563eb"),
                        (H - 46, "#dc2626"), (H - 34, "#2563eb")):
            c.create_line(40, y, L - 40, y, fill=coul, width=2)
        for x in range(46, L - 40, 14):
            for y in range(80, H - 60, 14):
                c.create_rectangle(x, y, x + 3, y + 3, fill=TROU,
                                   outline="")
        c.create_text(46, 22, anchor="w", text="+ VCC   − GND",
                      fill=PALE, font=("Segoe UI", 8))
        self._dessiner_puce()
        # les fils d'abord, les composants par-dessus (comme sur une platine)
        for comp in self.composants:
            self._dessiner_composant(comp, "fils")
        self._dessiner_vivant()

    def _dessiner_vivant(self):
        """Seuls les composants changent pendant la simulation : on ne
        redessine qu'eux (la platine, la puce et les fils restent)."""
        c = self.canvas
        c.delete("vivant")
        dernier = (c.find_all() or (0,))[-1]
        for comp in self.composants:
            self._dessiner_composant(comp, "corps")
        for ident in range(dernier + 1, (c.find_all() or (0,))[-1] + 1):
            c.addtag_withtag("vivant", ident)

    def _dessiner_puce(self):
        c = self.canvas
        g, d, boitier, titre = self.brochage
        x, y, l, h = self.puce_x, self.puce_y, self.puce_l, self.puce_h
        module = boitier == "module"
        fond = "#14532d" if "Pico" in titre else (
            "#111827" if module else "#27272a")
        c.create_rectangle(x, y, x + l, y + h, fill=fond,
                           outline="#52525b", width=2)
        if not module:
            c.create_arc(x + l / 2 - 10, y - 10, x + l / 2 + 10, y + 10,
                         start=180, extent=180, style="arc",
                         outline="#71717a", width=2)
        nom = self.schema.cible
        c.create_text(x + l / 2, y + h / 2, text=nom, angle=90,
                      fill="#e5e7eb", font=("Segoe UI", 11, "bold"))
        for cote, broches in (("g", g), ("d", d)):
            for i, (num, lib, role, code) in enumerate(broches):
                by = y + 18 + i * self.pas
                bx = x if cote == "g" else x + l
                sens = -1 if cote == "g" else 1
                c.create_line(bx, by, bx + sens * 10, by, fill="#a1a1aa",
                              width=3)
                c.create_text(bx - sens * 4, by, text=lib,
                              anchor="e" if cote == "d" else "w",
                              fill="#d4d4d8", font=("Segoe UI", 7))

    def _fil(self, x1, y1, x2, y2, coul, cote="d"):
        """Fil de platine : horizontal, vertical, horizontal, chacun dans
        son couloir (décalé) pour que les fils restent distincts."""
        self._couloir = getattr(self, "_couloir", 0) + 1
        k = self._couloir
        if cote == "g":
            xg = min(x1 - 20 - 8 * k, x2 + 18 + 6 * k) if x2 < x1 \
                else x1 - 20 - 8 * k
            pts = (x1, y1, xg, y1, xg, y2, x2, y2)
        else:
            xm = max(x1 + 20 + 8 * k, x2 - 18 - 6 * k)
            pts = (x1, y1, xm, y1, xm, y2, x2, y2)
        self.canvas.create_line(*pts, fill=coul, width=3, joinstyle="round",
                                capstyle="round")

    def _dessiner_composant(self, comp, phase="corps"):
        c = self.canvas
        x, y = self.positions[comp["id"]]
        g = comp["genre"]
        tag = ("comp", comp["id"])
        # Halo bleu autour des composants interactifs pendant la simulation :
        # comme cela l\'utilisateur sait qu\'il peut cliquer ou glisser.
        if (phase == "corps" and self.moteur is not None
                and g in ("bouton", "pot", "capteur")):
            lg = self.LARGEURS.get(g, 40)
            c.create_rectangle(x - 6, y - 6, x + lg + 6, y + 46,
                               outline="#38bdf8", width=2, dash=(4, 3),
                               tags=tag)
        if g == "lcd":
            self._dessiner_lcd(comp, x, y, phase)
            return
        if g in ("tm1637", "lcdi2c"):
            self._dessiner_module(comp, x, y, phase)
            return
        b = comp["broche"]
        p = self._pos_broche(b.index_io)
        if phase == "fils":
            if not p:
                return
            px_, py_, cote = p
            depart = px_ + (10 if cote == "d" else -10)
            coul = FIL["compteur" if g == "capteur" else
                       {"led": "sortie", "bouton": "entree",
                        "pot": "adc"}[g]]
            arrivee = x + self.LARGEURS.get(g, 0) if cote == "g" else x
            self._fil(depart, py_, arrivee, y + 20, coul, cote)
            return
        valeur = self.moteur.sortie(b.index_io) if self.moteur else None
        if g == "led":
            # résistance
            c.create_rectangle(x, y + 16, x + 34, y + 24, fill="#e7d3a8",
                               outline="#a38b5a", tags=tag)
            for k, bande in enumerate(("#a16207", "#ef4444", "#78350f")):
                c.create_line(x + 8 + k * 7, y + 16, x + 8 + k * 7, y + 24,
                              fill=bande, width=2, tags=tag)
            c.create_line(x + 34, y + 20, x + 52, y + 20, fill="#71717a",
                          width=2, tags=tag)
            # LED (allumée selon la sortie ou le taux PWM)
            niveau = 0.0 if valeur is None else max(0.0, min(1.0, valeur))
            r = int(90 + 165 * niveau)
            if niveau > 0.05:
                c.create_oval(x + 44, y - 2, x + 84, y + 38,
                              fill="#fca5a5", outline="", stipple="gray50",
                              tags=tag)
            c.create_oval(x + 52, y + 6, x + 76, y + 30,
                          fill=f"#{r:02x}{int(30 + 40 * niveau):02x}20",
                          outline="#7f1d1d", width=2, tags=tag)
            c.create_line(x + 64, y + 30, x + 64, self.HAUTEUR - 34,
                          fill=FIL["gnd"], width=2, dash=(4, 3))
            txt = b.nom if valeur is None or valeur in (0, 1) \
                else f"{b.nom} {round(valeur * 100)} %"
            c.create_text(x + 42, y + 46, text=txt, fill="#374151",
                          font=("Segoe UI", 8), tags=tag)
        elif g == "bouton":
            appuye = b.index_io in self.appuyes
            c.create_rectangle(x, y + 4, x + 32, y + 36, fill="#1f2937",
                               outline="#111827", tags=tag)
            c.create_oval(x + 7, y + 11, x + 25, y + 29,
                          fill="#ef4444" if appuye else "#dc2626",
                          outline="#7f1d1d", width=3 if appuye else 1,
                          tags=tag)
            c.create_line(x + 16, y + 36, x + 16, self.HAUTEUR - 34,
                          fill=FIL["gnd"], width=2, dash=(4, 3))
            c.create_text(x + 16, y + 48, text=b.nom +
                          (" (appuyé)" if appuye else " (clic)"),
                          fill="#374151", font=("Segoe UI", 8), tags=tag)
        else:                                  # potentiomètre / capteur
            v = self.valeurs.get(comp["id"], 0.5 if g == "pot" else 0.0)
            coul = "#1d4ed8" if g == "pot" else "#7e22ce"
            c.create_oval(x, y, x + 40, y + 40, fill=coul,
                          outline="#1e3a8a", width=2, tags=tag)
            angle = math.radians(225 - 270 * v)
            c.create_line(x + 20, y + 20, x + 20 + 15 * math.cos(angle),
                          y + 20 - 15 * math.sin(angle), fill="white",
                          width=3, tags=tag)
            if g == "pot":
                txt = f"{b.nom} {v * self.schema.tension:.2f} V"
                c.create_line(x + 34, y + 36, x + 34, 44, fill=FIL["vcc"],
                              width=2, dash=(4, 3))
                c.create_line(x + 6, y + 36, x + 6, self.HAUTEUR - 34,
                              fill=FIL["gnd"], width=2, dash=(4, 3))
            else:
                txt = f"{b.nom} {round(v * 500)} imp/s"
            droite = x > self.puce_x + self.puce_l / 2
            c.create_text(x + 48 if droite else x - 8, y + 20,
                          text=txt + "\n(glisser)", justify="left" if droite
                          else "right", anchor="w" if droite else "e",
                          fill="#374151", font=("Segoe UI", 8), tags=tag)

    def _bornes_a_droite(self, comp):
        """Bornes de l'afficheur du côté où arrivent ses fils."""
        cotes = [p[2] for b in comp["signaux"].values()
                 for p in [self._pos_broche(b.index_io)] if p]
        return cotes.count("d") > cotes.count("g")

    def _dessiner_lcd(self, comp, x, y, phase="corps"):
        c = self.canvas
        tag = ("comp", comp["id"])
        droite = self._bornes_a_droite(comp)
        if phase == "fils":
            for k, (sig, b) in enumerate(sorted(comp["signaux"].items())):
                p = self._pos_broche(b.index_io)
                if p:
                    px_, py_, cote = p
                    self._fil(px_ + (10 if cote == "d" else -10), py_,
                              x + 150 if droite else x, y + 14 + k * 14,
                              FIL["ht1621"], cote)
            return
        c.create_rectangle(x, y, x + 150, y + 56, fill="#0f766e",
                           outline="#134e4a", width=2, tags=tag)
        c.create_rectangle(x + 8, y + 8, x + 142, y + 48, fill="#c7d6a8",
                           outline="#3f6212", tags=tag)
        affs = self.moteur.afficheurs() if self.moteur else []
        idx = sorted(n for n in {cc["nom"] for cc in self.composants
                                 if cc["genre"] == "lcd"}).index(comp["nom"])
        dec = affs[idx] if idx < len(affs) else None
        octets = dec.chiffres() if dec else [0] * 6
        for k, o in enumerate(octets):
            dessiner_chiffre(c, x + 16 + k * 21, y + 14, o,
                             allume=bool(dec and dec.allume), t=0.85)
        for k, (sig, b) in enumerate(sorted(comp["signaux"].items())):
            c.create_text(x + 154 if droite else x - 4, y + 14 + k * 14,
                          text=sig, anchor="w" if droite else "e",
                          fill="#374151", font=("Segoe UI", 7))
        c.create_text(x + 75, y + 66, text=f"{comp['nom']} (HT1621)",
                      fill="#374151", font=("Segoe UI", 8), tags=tag)

    def _dessiner_module(self, comp, x, y, phase="corps"):
        """Afficheur 4 chiffres TM1637 ou écran LCD I2C 16×2."""
        from .simulateur_ecran import dessiner_tm1637, dessiner_lcd16
        c = self.canvas
        tag = ("comp", comp["id"])
        larg, haut = self.TAILLES[comp["genre"]]
        droite = self._bornes_a_droite(comp)
        if phase == "fils":
            for k, (sig, b) in enumerate(sorted(comp["signaux"].items())):
                p = self._pos_broche(b.index_io)
                if p:
                    px_, py_, cote = p
                    self._fil(px_ + (10 if cote == "d" else -10), py_,
                              x + larg if droite else x, y + 16 + k * 16,
                              FIL["ht1621"], cote)
            return
        recs = [r for r in (self.moteur.afficheurs_ext()
                            if self.moteur and hasattr(self.moteur,
                                                       "afficheurs_ext")
                            else [])
                if r["genre"] == ("tm1637" if comp["genre"] == "tm1637"
                                  else "lcd")]
        rec = recs[comp["rang"]] if comp["rang"] < len(recs) else {}
        if comp["genre"] == "tm1637":
            dessiner_tm1637(c, rec or {"segs": [0] * 4, "allume": False},
                            x, y, larg / 190)
            legende = f"{comp['nom']} (TM1637)"
        else:
            dessiner_lcd16(c, rec, x, y, larg / 300)
            legende = f"{comp['nom']} (I2C)"
        for k, (sig, b) in enumerate(sorted(comp["signaux"].items())):
            c.create_text(x + larg + 4 if droite else x - 4, y + 16 + k * 16,
                          text=sig, anchor="w" if droite else "e",
                          fill="#374151", font=("Segoe UI", 7))
        c.create_text(x + larg / 2, y + haut + 12, text=legende,
                      fill="#374151", font=("Segoe UI", 8), tags=tag)

    # ─── souris ─────────────────────────────────────────────────

    def _composant_sous(self, x, y):
        for comp in reversed(self.composants):
            cx, cy = self.positions[comp["id"]]
            l, hh = self.TAILLES.get(comp["genre"], (86, 60))
            if cx - 6 <= x <= cx + l and cy - 6 <= y <= cy + hh:
                return comp
        return None

    def _appui(self, ev):
        comp = self._composant_sous(ev.x, ev.y)
        self.prise = None
        if comp is None:
            return
        cx, cy = self.positions[comp["id"]]
        vivant = self.moteur is not None
        # Sans simulation lancée : un composant interactif ne fait rien.
        # On saisit l\'occasion pour rappeler à l\'utilisateur qu\'il
        # faut d\'abord démarrer.
        if not vivant and comp["genre"] in ("bouton", "pot", "capteur"):
            nom_type = {"bouton": "un bouton", "pot": "un potentiomètre",
                        "capteur": "un capteur d\'impulsions"}[comp["genre"]]
            self._ecrire(
                f"↪ C\'est {nom_type}. Clique sur ▶ Simuler pour "
                f"pouvoir l\'utiliser.\n")
            # on le déplace quand même pendant qu\'on y est
            self.prise = ("deplacer", comp, ev.x - cx, ev.y - cy)
            self.dessiner()
            return
        if vivant and comp["genre"] == "bouton":
            code = comp["broche"].index_io
            self.appuyes.add(code)
            self.moteur.appuyer(code, True)
            self.prise = ("bouton", comp)
        elif vivant and comp["genre"] in ("pot", "capteur"):
            self.prise = ("bouton_rotatif", comp, ev.y,
                          self.valeurs.get(comp["id"],
                                           0.5 if comp["genre"] == "pot"
                                           else 0.0))
        else:
            self.prise = ("deplacer", comp, ev.x - cx, ev.y - cy)
        self.dessiner()

    def _glisser(self, ev):
        p = getattr(self, "prise", None)
        if not p:
            return
        if p[0] == "deplacer":
            _, comp, dx, dy = p
            self.positions[comp["id"]] = (max(30, ev.x - dx),
                                          max(70, ev.y - dy))
            self.dessiner()
        elif p[0] == "bouton_rotatif":
            _, comp, y0, v0 = p
            v = max(0.0, min(1.0, v0 + (y0 - ev.y) / 150))
            self.valeurs[comp["id"]] = v
            code = comp["broche"].index_io
            if comp["genre"] == "pot":
                self.moteur.analogique(code, v)
            else:
                self.moteur.impulsions(code, v * 500)
            self.dessiner()

    def _relacher(self, ev):
        p = getattr(self, "prise", None)
        if p and p[0] == "bouton":
            code = p[1]["broche"].index_io
            self.appuyes.discard(code)
            self.moteur.appuyer(code, False)
            self.dessiner()
        self.prise = None

    # ─── simulation ─────────────────────────────────────────────

    def basculer(self):
        if self.moteur:
            self.arreter()
        else:
            self.demarrer()

    def demarrer(self):
        if not hasattr(self, "brochage"):
            self._ecrire("Pas de montage pour cette carte.\n")
            return
        from .noyau.parseur import parser
        from .backends.backend_base import obtenir_backend
        from .backends.pic16_puces import PUCES
        try:
            res = obtenir_backend(self.cible).compiler(parser(self.code))
        except Exception as e:
            self._ecrire(f"✗ {e}\n")
            return
        if res is None or not res.succes:
            self._ecrire("✗ " + "; ".join(res.erreurs if res else
                                         ["pas de compilateur"]) + "\n")
            return
        self._vider_terminal()
        if self.cible.nom in PUCES:
            self.moteur = MoteurPIC(self.cible.nom, res, self._ecrire)
        elif self.cible.nom.startswith("PICAXE"):
            self.moteur = MoteurPICAXE(res, self._ecrire)
        elif self.cible.famille.value == "linux":
            import queue
            self.file_terminal = queue.Queue()
            self.moteur = MoteurLinux(res, self.file_terminal.put)
        else:
            import queue
            self.file_terminal = queue.Queue()     # fil du programme → Tk
            self.moteur = MoteurMicroPython(self.cible, res,
                                            self.file_terminal.put)
        for comp in self.composants:
            v = self.valeurs.get(comp["id"])
            if comp["genre"] == "pot":
                self.moteur.analogique(comp["broche"].index_io,
                                       0.5 if v is None else v)
            elif comp["genre"] == "capteur" and v:
                self.moteur.impulsions(comp["broche"].index_io, v * 500)
        self.btn.configure(text="■ Arrêter", bg="#ef4444")
        self.lbl.configure(text=self.lbl.cget("text").replace(
            "▶ Simuler pour le faire vivre",
            "simulation en cours : clique, glisse"))
        self.bandeau.configure(bg=ACTIF_FOND)
        self.lbl_aide.configure(bg=ACTIF_FOND, fg=ACTIF_TEXTE,
            text="  ▶  Simulation en cours.  Clique sur un bouton pour "
                 "l\'appuyer, glisse le doigt sur un potentiomètre pour "
                 "le tourner. Un halo bleu entoure les composants "
                 "interactifs.")
        self._cache = 0
        self._boucle()

    def arreter(self):
        if self.moteur:
            self.moteur.arreter()
            self.moteur = None
        self.appuyes.clear()
        if hasattr(self, "btn"):
            self.btn.configure(text="▶ Simuler", bg="#10b981")
            self.lbl.configure(text=self.lbl.cget("text").replace(
                "simulation en cours : clique, glisse",
                "▶ Simuler pour le faire vivre"))
            if hasattr(self, "bandeau"):
                self.bandeau.configure(bg=ATTENTE_FOND)
                self.lbl_aide.configure(bg=ATTENTE_FOND, fg=ATTENTE_TEXTE,
                    text="  ●  Clique sur ▶ Simuler pour lancer le "
                         "programme. Les LED s\'allumeront, tu pourras "
                         "appuyer sur les boutons et tourner les "
                         "potentiomètres.")
        if hasattr(self, "brochage"):          # un montage est déjà chargé
            try:
                self.dessiner()
            except tk.TclError:
                pass

    def _boucle(self):
        m = self.moteur
        if m is None:
            return
        try:
            # vue cachée (autre mode) pendant ~0,5 s : on arrête la simulation
            self._cache = 0 if self.canvas.winfo_ismapped() else \
                getattr(self, "_cache", 0) + 1
            if self._cache > 12:
                self.arreter()
                return
            m.avancer()
        except Exception as e:
            self._ecrire(f"✗ Simulation arrêtée : {e}\n")
            self.arreter()
            return
        file = getattr(self, "file_terminal", None)
        while file is not None and not file.empty():
            self._ecrire(file.get_nowait())
        maintenant = time.monotonic()
        if maintenant - getattr(self, "_dernier_dessin", 0) < 0.08:
            self.canvas.after(5, self._boucle)       # ≈ 12 images/s suffisent
            return
        self._dernier_dessin = maintenant
        self._dessiner_vivant()
        lignes = [f"temps   {m.temps():8.2f} s"
                  + ("  (trop lourd)" if m.lent else "")]
        for comp in self.composants:
            if comp["genre"] in ("lcd", "tm1637", "lcdi2c"):
                continue
            b = comp["broche"]
            v = m.sortie(b.index_io)
            if comp["genre"] == "led":
                etat = "—" if v is None else (
                    "1" if v == 1 else "0" if v == 0 else f"{v:.0%}")
            elif comp["genre"] == "bouton":
                etat = "appuyé" if b.index_io in self.appuyes else "relâché"
            elif comp["genre"] == "pot":
                etat = f"{self.valeurs.get(comp['id'], .5) * self.schema.tension:.2f} V"
            else:
                etat = f"{round(self.valeurs.get(comp['id'], 0) * 500)} imp/s"
            lignes.append(f"{b.nom[:12]:12} {etat}")
        self.sondes.configure(text="\n".join(lignes))
        self.canvas.after(5, self._boucle)

    # ─── terminal ───────────────────────────────────────────────

    def _ecrire(self, texte):
        t = self.terminal
        t.configure(state="normal")
        t.insert("end", texte.replace("\r", ""))
        t.see("end")
        t.configure(state="disabled")

    def _vider_terminal(self):
        self.terminal.configure(state="normal")
        self.terminal.delete("1.0", "end")
        self.terminal.configure(state="disabled")

    def _envoyer(self, ev=None):
        if self.moteur:
            self.moteur.envoyer(self.saisie.get())
            self.saisie.delete(0, "end")
