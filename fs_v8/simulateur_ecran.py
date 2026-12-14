"""
Français'Script v8.1 — Simulateur d'écran ESP32 (LVGL 9) sur PC
=================================================================

Exécute le MicroPython généré pour l'ESP32 SANS carte : les modules
lvgl, lv_config, task_handler, machine et network sont remplacés par
des imitations, et l'écran 320 x 480 est dessiné dans une fenêtre
Tkinter où l'on peut toucher (cliquer, glisser).

Principes :
- même code que sur la carte, à l'octet près ;
- aussi STRICT que la carte : seules les fonctions LVGL réellement
  utilisables existent, avec leurs vraies signatures (slider.set_value
  exige l'animation, arc.set_value non ; seules les polices Montserrat
  12/14/16 existent, comme dans le firmware) ;
- les événements tactiles sont mis en file et exécutés dans le fil du
  programme, comme micropython.schedule() sur la carte ;
- les modules sont injectés par un __import__ privé : l'IDE n'est pas
  touchée.
"""
from __future__ import annotations

import builtins
import math
import queue
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
from typing import Callable, Optional
from .echelle import Canevas, px, police_px

LARGEUR, HAUTEUR = 320, 480
BLEU = "#2196F3"
GRIS_FOND = "#e0e0e0"


class ArretSimulation(BaseException):
    """Levée dans le fil du programme pour l'arrêter."""


# ═════════════════════════════════════════════════════════════════════
# IMITATION DU MODULE lvgl (sous-ensemble utilisé par le runtime)
# ═════════════════════════════════════════════════════════════════════

class _Espace:
    def __init__(self, **k):
        self.__dict__.update(k)


class _Police:
    def __init__(self, taille):
        self.taille = taille


class _Couleur:
    def __init__(self, valeur):
        self.hex = f"#{valeur & 0xFFFFFF:06x}"


def _selecteur(sel):
    """0 / lv.PART.MAIN → "main", lv.PART.KNOB → "knob"…"""
    return {0: "main", 0x010000: "scrollbar", 0x020000: "indicator",
            0x030000: "knob"}.get(sel & 0xFF0000, "main")


class _Objet:
    """Base commune : lv.obj et tous les widgets."""
    genre = "obj"
    FLAG = _Espace(CLICKABLE=1, SCROLLABLE=2, HIDDEN=4)

    def __init__(self, parent=None):
        sim = _Objet._simulateur
        with sim.verrou:
            self.parent = parent if parent is not None else None
            self.enfants = []
            if parent is not None:
                parent.enfants.append(self)
            self.x = self.y = 0
            self.l, self.h = self._taille_defaut()
            self.centre = False
            self.styles = {}
            self.flags = {_Objet.FLAG.CLICKABLE, _Objet.FLAG.SCROLLABLE}
            self.etats = set()
            self.rappels = []
            sim.modifie = True

    def _taille_defaut(self):
        return (100, 100)

    # ─── position / taille
    def set_pos(self, x, y):
        self.x, self.y, self.centre = int(x), int(y), False
        _Objet._simulateur.modifie = True

    def set_size(self, l, h):
        self.l, self.h = int(l), int(h)
        _Objet._simulateur.modifie = True

    def center(self):
        self.centre = True
        _Objet._simulateur.modifie = True

    # ─── styles (valeur, sélecteur) : le sélecteur est obligatoire
    def _style(self, nom, valeur, selecteur):
        self.styles[(nom, _selecteur(selecteur))] = valeur
        _Objet._simulateur.modifie = True

    def set_style_bg_color(self, c, sel):
        self._style("bg", c.hex, sel)

    def set_style_bg_opa(self, o, sel):
        self._style("opa", int(o), sel)

    def set_style_text_color(self, c, sel):
        self._style("texte", c.hex, sel)

    def set_style_text_font(self, f, sel):
        self._style("police", f.taille, sel)

    def set_style_radius(self, r, sel):
        self._style("rayon", int(r), sel)

    def set_style_border_width(self, w, sel):
        self._style("bordure", int(w), sel)

    # ─── drapeaux, états, événements
    def add_flag(self, f):
        self.flags.add(f)

    def remove_flag(self, f):
        self.flags.discard(f)

    def add_state(self, e):
        self.etats.add(e)
        _Objet._simulateur.modifie = True

    def remove_state(self, e):
        self.etats.discard(e)
        _Objet._simulateur.modifie = True

    def has_state(self, e):
        return e in self.etats

    def add_event_cb(self, rappel, code, donnees):
        self.rappels.append((rappel, code))

    def style(self, nom, partie="main", defaut=None):
        return self.styles.get((nom, partie), defaut)


class _Etiquette(_Objet):
    genre = "label"

    def __init__(self, parent=None):
        self.texte = "Text"
        super().__init__(parent)
        self.flags.discard(_Objet.FLAG.CLICKABLE)

    def _taille_defaut(self):
        return (0, 0)          # calculée d'après le texte

    def set_text(self, t):
        if not isinstance(t, str):
            raise TypeError("set_text attend un texte (str)")
        self.texte = t
        _Objet._simulateur.modifie = True

    def get_text(self):
        return self.texte


class _Bouton(_Objet):
    genre = "button"

    def _taille_defaut(self):
        return (100, 40)


class _AvecValeur(_Objet):
    """slider / bar / arc : plage et valeur."""
    mini, maxi, valeur = 0, 100, 0

    def set_range(self, a, b):
        self.mini, self.maxi = int(a), int(b)
        self.valeur = max(self.mini, min(self.maxi, self.valeur))
        _Objet._simulateur.modifie = True

    def get_value(self):
        return self.valeur

    def _poser(self, v):
        self.valeur = max(self.mini, min(self.maxi, int(v)))
        _Objet._simulateur.modifie = True


class _Slider(_AvecValeur):
    genre = "slider"

    def set_value(self, v, anim):          # anim obligatoire (LVGL 9)
        self._poser(v)


class _Barre(_AvecValeur):
    genre = "bar"

    def set_value(self, v, anim):
        self._poser(v)


class _Arc(_AvecValeur):
    genre = "arc"
    rotation, debut, fin = 135, 0, 270

    def set_value(self, v):                # pas d'animation pour l'arc
        self._poser(v)

    def set_rotation(self, r):
        self.rotation = int(r)

    def set_bg_angles(self, a, b):
        self.debut, self.fin = a, b


class _Switch(_Objet):
    genre = "switch"

    def _taille_defaut(self):
        return (50, 25)


class _Led(_Objet):
    genre = "led"
    couleur, allumee = "#ff0000", True

    def _taille_defaut(self):
        return (20, 20)

    def set_color(self, c):
        self.couleur = c.hex
        _Objet._simulateur.modifie = True

    def on(self):
        self.allumee = True
        _Objet._simulateur.modifie = True

    def off(self):
        self.allumee = False
        _Objet._simulateur.modifie = True


def fabriquer_lvgl(sim):
    """Module « lvgl » imité, lié à un simulateur."""
    _Objet._simulateur = sim
    import types
    lv = types.ModuleType("lvgl")      # « module 'lvgl' has no attribute … »
    for cls, nom in ((_Objet, "obj"), (_Etiquette, "label"),
                     (_Bouton, "button"), (_Slider, "slider"),
                     (_Barre, "bar"), (_Arc, "arc"), (_Switch, "switch"),
                     (_Led, "led")):
        cls.__name__ = cls.__qualname__ = nom
        for attr, val in vars(cls).items():
            if callable(val) and hasattr(val, "__qualname__"):
                val.__qualname__ = f"{nom}.{attr}"
    lv.obj = _Objet
    lv.label, lv.button, lv.slider = _Etiquette, _Bouton, _Slider
    lv.bar, lv.arc, lv.switch, lv.led = _Barre, _Arc, _Switch, _Led
    lv.EVENT = _Espace(CLICKED=10, VALUE_CHANGED=35, ALL=0)
    lv.STATE = _Espace(DEFAULT=0, CHECKED=1, DISABLED=0x80)
    lv.PART = _Espace(MAIN=0, SCROLLBAR=0x010000, INDICATOR=0x020000,
                      KNOB=0x030000)
    lv.ANIM = _Espace(OFF=0, ON=1)
    # Seules les polices compilées dans le firmware JC3248W535
    lv.font_montserrat_12 = _Police(12)
    lv.font_montserrat_14 = _Police(14)
    lv.font_montserrat_16 = _Police(16)
    lv.color_hex = lambda v: _Couleur(int(v))
    lv.screen_active = lambda: sim.ecran
    lv.DISPLAY_ROTATION = _Espace(_0=0, _90=90, _180=180, _270=270)

    class _Display:
        def set_rotation(self, r):
            # Le simulateur bascule en paysage à 90 ou 270°
            sim.paysage = int(r) in (90, 270)
            sim.modifie = True

    _display = _Display()
    lv.display_get_default = lambda: _display
    return lv


# ═════════════════════════════════════════════════════════════════════
# IMITATION DU MATÉRIEL (machine, network, time)
# ═════════════════════════════════════════════════════════════════════

def fabriquer_machine(sim):
    m = _Espace()

    class Pin:
        OUT, IN, PULL_UP, PULL_DOWN = 1, 0, 2, 3
        IRQ_FALLING, IRQ_RISING = 2, 1

        def __init__(self, n, mode=None, pull=None, value=None):
            self.n = n
            if mode == Pin.OUT:
                sim.broches.setdefault(n, 0)
            if value is not None:
                self.value(value)

        def value(self, v=None):
            if v is None:
                return sim.broches.get(self.n, 1)
            v = 1 if v else 0
            ancien = sim.broches.get(self.n)
            sim.broches[self.n] = v
            for espion in sim.espions.get(self.n, ()):
                espion(self.n, ancien, v)
            sim.modifie = True

        def irq(self, trigger=None, handler=None, **k):
            sim.interruptions[self.n] = handler
            sim.broches.setdefault(self.n, 1)
            sim.modifie = True

        def on(self):
            self.value(1)

        def off(self):
            self.value(0)

    if getattr(sim, "plateforme", "esp32") == "rp2":
        # Raspberry Pi Pico : API machine du port rp2 (read_u16, duty_u16)
        class ADC:
            def __init__(self, pin):
                if getattr(pin, "n", None) not in (26, 27, 28, 29):
                    raise ValueError("Pin doesn't have ADC capabilities")
                self.n = pin.n

            def read_u16(self):
                return int(sim.valeurs_adc.get(self.n, sim.valeur_adc)) << 4

        class PWM:
            def __init__(self, pin, freq=None, duty_u16=None):
                self.n = pin.n

            def freq(self, f=None):
                return 1000 if f is None else None

            def duty_u16(self, d=None):
                if d is not None:
                    sim.broches[self.n] = round(d / 65535, 2)
                    sim.modifie = True
    else:
        class ADC:
            ATTN_11DB = 3

            def __init__(self, pin):
                self.n = getattr(pin, "n", None)

            def atten(self, a):
                pass

            def read(self):
                return sim.valeurs_adc.get(self.n, sim.valeur_adc)

        class PWM:
            def __init__(self, pin, freq=1000, duty=0):
                self.n = pin.n

            def duty(self, d):
                sim.broches[self.n] = round(d / 1023, 2)
                sim.modifie = True

    class Inerte:
        def __init__(self, *a, **k):
            pass

        def __getattr__(self, nom):
            return lambda *a, **k: None

    class Timer(Inerte):
        pass

    m.Pin, m.ADC, m.PWM = Pin, ADC, PWM
    m.UART = m.I2C = m.SPI = Inerte
    m.Timer = Timer
    m.reset = lambda: None
    return m


def fabriquer_microbit(sim):
    """Imite le module « microbit » pour la simulation d\'un micro:bit.

    Le simulateur suit :
    - display : matrice 5×5 (sim.matrice[y][x] entre 0 et 9)
    - button_a, button_b : état des boutons (sim.mb_bouton_a/b)
    - accelerometer : dernière valeur x/y/z (sim.mb_ax, ay, az)
    - Image.HEART etc. : chaînes qu\'on identifie au dessin
    """

    class _Image:
        def __init__(self, motif):
            self.motif = motif  # chaîne 5x5 (0-9 par colonne, séparé par :)

    # Images pré-fabriquées : chaque motif est une grille 5x5 (0-9)
    _MOTIFS = {
        "HEART": "09090:99999:99999:09990:00900",
        "HEART_SMALL": "00000:09090:09990:00900:00000",
        "HAPPY": "00000:09090:00000:90009:09990",
        "SAD": "00000:09090:00000:09990:90009",
        "SURPRISED": "09090:00000:00900:09090:00900",
        "SILLY": "90009:00000:99999:00909:09990",
        "CONFUSED": "00000:09090:00000:09090:90909",
        "YES": "00000:00009:00090:90900:09000",
        "NO": "90009:09090:00900:09090:90009",
        "ARROW_N": "00900:09990:90909:00900:00900",
        "ARROW_S": "00900:00900:90909:09990:00900",
        "ARROW_E": "00900:00090:99999:00090:00900",
        "ARROW_W": "00900:09000:99999:09000:00900",
        "SILENT": "09990:90009:90009:90009:09990",
        "ASLEEP": "00000:09090:00000:09990:00000",
        "AWAKE": "09090:00000:00900:00000:09990",
        "DIAMOND": "00900:09090:90009:09090:00900",
        "DIAMOND_SMALL": "00000:00900:09090:00900:00000",
        "SQUARE": "99999:90009:90009:90009:99999",
        "SQUARE_SMALL": "00000:09990:09090:09990:00000",
        "TRIANGLE": "00900:09090:99999:00000:00000",
        "TARGET": "00900:09990:99099:09990:00900",
        "DUCK": "09900:99900:09999:09990:00000",
        "HOUSE": "00900:09990:99999:09990:09090",
        "TORTOISE": "00000:09990:99999:09090:00000",
        "BUTTERFLY": "90909:99999:00900:99999:90909",
        "MUSIC_QUAVER": "00900:00990:00900:99900:99900",
        "GLASSES": "00000:99099:90909:99099:00000",
        "SNAKE": "99000:99099:09090:09990:00000",
    }
    for nom, motif in _MOTIFS.items():
        setattr(_Image, nom, _Image(motif))

    class _Display:
        def show(self, x, delay=400, wait=True, loop=False, clear=False):
            if isinstance(x, _Image):
                sim._matrice_afficher(x.motif)
            else:
                # texte : défile
                texte = str(x)
                for c in texte:
                    m = _lettre_a_motif(c)
                    sim._matrice_afficher(m)
                    if wait:
                        sim._sleep_ms(delay)
                if clear:
                    sim._matrice_afficher("00000:00000:00000:00000:00000")

        def scroll(self, texte, delay=150, wait=True, loop=False,
                    monospace=False):
            for c in str(texte):
                sim._matrice_afficher(_lettre_a_motif(c))
                sim._sleep_ms(delay * 6)

        def set_pixel(self, x, y, valeur):
            sim._matrice_pixel(int(x), int(y), int(valeur))

        def get_pixel(self, x, y):
            return sim.matrice[int(y)][int(x)]

        def clear(self):
            sim._matrice_afficher("00000:00000:00000:00000:00000")

        def on(self):
            pass

        def off(self):
            pass

    def _lettre_a_motif(c):
        # motif générique très simplifié
        return "09090:00000:09990:00000:09090"

    class _Bouton:
        def __init__(self, code):
            self.code = code

        def is_pressed(self):
            return getattr(sim, f"mb_bouton_{self.code}", False)

        def was_pressed(self):
            attr = f"mb_bouton_{self.code}_was"
            was = getattr(sim, attr, False)
            setattr(sim, attr, False)
            return was

        def get_presses(self):
            attr = f"mb_bouton_{self.code}_count"
            n = getattr(sim, attr, 0)
            setattr(sim, attr, 0)
            return n

    class _Accelerometre:
        def get_x(self):
            return getattr(sim, "mb_ax", 0)

        def get_y(self):
            return getattr(sim, "mb_ay", 0)

        def get_z(self):
            return getattr(sim, "mb_az", -1000)

        def get_values(self):
            return (self.get_x(), self.get_y(), self.get_z())

        def is_gesture(self, geste):
            return getattr(sim, "mb_geste", "") == geste

        def current_gesture(self):
            return getattr(sim, "mb_geste", "")

    module = _Espace(
        Image=_Image,
        display=_Display(),
        button_a=_Bouton("a"),
        button_b=_Bouton("b"),
        accelerometer=_Accelerometre(),
        temperature=lambda: 22,
        sleep=lambda ms: sim._sleep_ms(ms),
        running_time=lambda: int(time.monotonic() * 1000),
    )
    return module


def fabriquer_music(sim):
    """Imite le module « music » (v2 : haut-parleur)."""
    def pitch(freq, duration=-1, pin=None, wait=True):
        sim.journal(f"♪ {freq} Hz ({duration} ms)")
        if duration > 0 and wait:
            sim._sleep_ms(duration)
    return _Espace(pitch=pitch,
                    play=lambda *a, **k: None,
                    stop=lambda *a, **k: None,
                    set_tempo=lambda **k: None)


def fabriquer_network(sim):
    n = _Espace(STA_IF=0)

    class WLAN:
        def __init__(self, i):
            self.ok = False

        def active(self, a=None):
            return True

        def connect(self, s, p):
            sim.journal(f"[simulation] WiFi « {s} » simulé")
            self.ok = True

        def disconnect(self):
            self.ok = False

        def isconnected(self):
            return self.ok

        def ifconfig(self):
            return ("192.168.4.2", "255.255.255.0", "192.168.4.1", "")

    n.WLAN = WLAN
    return n


# ═════════════════════════════════════════════════════════════════════
# SIMULATEUR
# ═════════════════════════════════════════════════════════════════════

class DecodeurHT1621:
    """Décode les trames HT1621 comme la puce : bit lu sur le front montant
    de WR tant que CS est bas ; trame traitée au front montant de CS."""
    SEGMENTS = {"a": 0x10, "b": 0x20, "c": 0x40, "d": 0x08, "e": 0x04,
                "f": 0x01, "g": 0x02}

    def __init__(self, cs, wr, data, sim):
        self.cs, self.wr, self.data, self.sim = cs, wr, data, sim
        self.bits, self.ram, self.allume = [], {}, False

    def front(self, n, ancien, nouveau):
        b = self.sim.broches
        if n == self.wr and ancien == 0 and nouveau == 1 and \
                b.get(self.cs) == 0:
            self.bits.append(b.get(self.data, 0))
        elif n == self.cs and nouveau == 1 and ancien == 0:
            t, self.bits = self.bits, []
            if len(t) == 12 and t[:4] == [1, 0, 0, 0]:
                code = int("".join(map(str, t[4:])), 2)
                if code == 0x06:
                    self.allume = True
                elif code in (0x04, 0x00):
                    self.allume = False
            elif len(t) >= 17 and t[:3] == [1, 0, 1]:
                adr = int("".join(map(str, t[3:9])), 2)
                self.ram[adr] = int("".join(map(str, t[9:17])), 2)
            self.sim.modifie = True

    def chiffres(self):
        """6 octets de segments, de gauche à droite."""
        return [self.ram.get((5 - i) * 2, 0) for i in range(6)]


def dessiner_lcd_ht1621(c, dec, x, y, titre="", echelle=1.0):
    """LCD 6 chiffres façon PDC-6X1 (fond vert, segments noirs), dessiné
    d'après la RAM décodée des vraies trames. Taille : 280 × 110 × échelle."""
    k = echelle
    allume = dec.allume
    c.create_rectangle(x, y, x + 280 * k, y + 110 * k, fill="#1f2937",
                       outline="")
    c.create_rectangle(x + 8 * k, y + 8 * k, x + 272 * k, y + 94 * k,
                       fill="#a3c585" if allume else "#556b4a",
                       outline="#374151", width=2)
    if titre:
        c.create_text(x, y - 12, anchor="w", fill="#a8a3c8", text=titre,
                      font=("Segoe UI", 8))
    eteint, noir = ("#95b57a" if allume else "#556b4a"), "#10180c"
    S = DecodeurHT1621.SEGMENTS
    for i, octet in enumerate(dec.chiffres()):
        cx, cy, l, h = x + (20 + i * 42) * k, y + 20 * k, 26 * k, 60 * k
        e = 5 * k
        segs = {"a": (cx + 3 * k, cy, cx + l - 3 * k, cy + e),
                "b": (cx + l - e, cy + 3 * k, cx + l, cy + h / 2 - 2 * k),
                "c": (cx + l - e, cy + h / 2 + 2 * k, cx + l, cy + h - 3 * k),
                "d": (cx + 3 * k, cy + h - e, cx + l - 3 * k, cy + h),
                "e": (cx, cy + h / 2 + 2 * k, cx + e, cy + h - 3 * k),
                "f": (cx, cy + 3 * k, cx + e, cy + h / 2 - 2 * k),
                "g": (cx + 3 * k, cy + h / 2 - 2 * k, cx + l - 3 * k,
                      cy + h / 2 + 3 * k)}
        for nom, (x1, y1, x2, y2) in segs.items():
            on = allume and octet & S[nom]
            c.create_rectangle(x1, y1, x2, y2, outline="",
                               fill=noir if on else eteint)
        if i >= 3:              # point décimal avant ce chiffre (bit 0x80)
            on = allume and octet & 0x80
            c.create_oval(cx - 10 * k, cy + h - e, cx - e, cy + h,
                          outline="", fill=noir if on else eteint)


# ─── afficheurs pilotés par fonctions : TM1637 et LCD I2C 16×2 ───

TM_SEGMENTS = {"a": 0x01, "b": 0x02, "c": 0x04, "d": 0x08, "e": 0x10,
               "f": 0x20, "g": 0x40}


def dessiner_tm1637(c, rec, x, y, k=1.0, titre=""):
    """Afficheur 4 chiffres TM1637 (segments rouges). 190 × 80 × k."""
    allume = rec.get("allume", True)
    c.create_rectangle(x, y, x + 190 * k, y + 80 * k, fill="#1e3a8a",
                       outline="#172554", width=2)
    c.create_rectangle(x + 8 * k, y + 8 * k, x + 182 * k, y + 72 * k,
                       fill="#111111", outline="#000000")
    if titre:
        c.create_text(x, y - 10, anchor="w", fill="#6b7280", text=titre,
                      font=("Segoe UI", 8))
    rouge, eteint = "#ff3b30", "#2a1414"
    for i, octet in enumerate((rec.get("segs") or [0, 0, 0, 0])[:4]):
        cx, cy, l, h = x + (22 + i * 40) * k, y + 16 * k, 24 * k, 48 * k
        e = 5 * k
        segs = {"a": (cx + 3 * k, cy, cx + l - 3 * k, cy + e),
                "b": (cx + l - e, cy + 3 * k, cx + l, cy + h / 2 - 2 * k),
                "c": (cx + l - e, cy + h / 2 + 2 * k, cx + l, cy + h - 3 * k),
                "d": (cx + 3 * k, cy + h - e, cx + l - 3 * k, cy + h),
                "e": (cx, cy + h / 2 + 2 * k, cx + e, cy + h - 3 * k),
                "f": (cx, cy + 3 * k, cx + e, cy + h / 2 - 2 * k),
                "g": (cx + 3 * k, cy + h / 2 - 2 * k, cx + l - 3 * k,
                      cy + h / 2 + 3 * k)}
        for nom, (x1, y1, x2, y2) in segs.items():
            on = allume and octet & TM_SEGMENTS[nom]
            c.create_rectangle(x1, y1, x2, y2, outline="",
                               fill=rouge if on else eteint)
        if i == 1:                       # deux-points (bit 0x80 du 2e)
            on = allume and octet & 0x80
            for dy in (14, 32):
                c.create_oval(cx + l + 6 * k, cy + dy * k, cx + l + 11 * k,
                              cy + (dy + 5) * k, outline="",
                              fill=rouge if on else eteint)


def dessiner_lcd16(c, rec, x, y, k=1.0, titre=""):
    """Écran LCD I2C 16×2 (fond vert-jaune). 300 × 90 × k."""
    lignes = rec.get("lignes") or [" " * 16, " " * 16]
    c.create_rectangle(x, y, x + 300 * k, y + 90 * k, fill="#166534",
                       outline="#14532d", width=2)
    c.create_rectangle(x + 10 * k, y + 12 * k, x + 290 * k, y + 78 * k,
                       fill="#9acd32", outline="#3f6212", width=2)
    if titre:
        c.create_text(x, y - 10, anchor="w", fill="#6b7280", text=titre,
                      font=("Segoe UI", 8))
    taille = max(6, round(13 * k))
    for i, t in enumerate(lignes[:2]):
        c.create_text(x + 20 * k, y + (30 + i * 28) * k, anchor="w",
                      text=str(t)[:16], fill="#10220a",
                      font=("Consolas", taille, "bold"))


class Simulateur:
    """Fenêtre de simulation + exécution du programme dans un fil."""

    def __init__(self, parent=None, sortie: Optional[Callable] = None,
                 avec_ecran=True, titre="JC3248W535", plateforme="esp32"):
        self.plateforme = plateforme
        self.espions = {}            # broche → [fonctions(n, ancien, nouveau)]
        self.interruptions = {}      # broche → gestionnaire irq
        self.impulsions_par_s = 0.0
        self.afficheurs = []         # décodeurs HT1621
        self.afficheurs_ext = []     # TM1637, LCD I2C (relevés des fonctions)
        self.fichiers = {}           # mémoire flash simulée (sauvegarde)
        self._t_impulsion = None
        self.parent = parent
        self.sortie = sortie or print
        self.avec_ecran = avec_ecran
        self.verrou = threading.RLock()
        self.evenements = queue.Queue()
        self.arret = threading.Event()
        self.broches = {}
        self.valeur_adc = 2048
        # texte « envoyé à la carte » (câble USB) : lu par recevoir_valeur
        self.entree_cable = ""
        self.verrou_cable = threading.Lock()
        self.valeurs_adc = {}        # broche → 0..4095 (banc d'essai)
        self.modifie = True
        self.fil = None
        self.presse = None           # objet touché
        self.paysage = False         # orientation par défaut (portrait)
        # micro:bit : matrice 5x5, boutons A/B, accéléromètre
        self.matrice = [[0] * 5 for _ in range(5)]
        self.mb_bouton_a = False
        self.mb_bouton_b = False
        self.mb_ax = 0
        self.mb_ay = 0
        self.mb_az = -1000
        self.mb_geste = ""
        self.lv = fabriquer_lvgl(self)
        self.ecran = _Objet()
        self.ecran.set_size(LARGEUR, HAUTEUR)
        self.ecran.flags.discard(_Objet.FLAG.CLICKABLE)
        self.titre = titre
        self.fen = None

    def journal(self, texte):
        self.sortie(texte)

    # ─── fil du programme ────────────────────────────────────────

    def _sleep_ms(self, ms):
        """time.sleep_ms : exécute les événements tactiles en attente."""
        fin = time.monotonic() + ms / 1000
        precedent = time.monotonic()
        while True:
            maintenant = time.monotonic()
            self._generer_impulsions(maintenant - precedent)
            precedent = maintenant
            self._traiter_evenements()
            if self.arret.is_set():
                raise ArretSimulation
            reste = fin - time.monotonic()
            if reste <= 0:
                return
            time.sleep(min(reste, 0.01))

    # ─── mémoire flash simulée ───────────────────────────────────

    def _ouvrir(self, nom, mode="r", *a, **k):
        import io
        sim = self
        if "w" in mode:
            class F(io.StringIO):
                def close(s):
                    sim.fichiers[nom] = s.getvalue()
                    super().close()

                def __exit__(s, *e):
                    s.close()
            return F()
        if nom not in self.fichiers:
            raise OSError(2, "ENOENT")
        return io.StringIO(self.fichiers[nom])

    def _renommer(self, a, b):
        self.fichiers[b] = self.fichiers.pop(a)

    def _supprimer(self, nom):
        self.fichiers.pop(nom, None)

    # ─── afficheurs HT1621 : décodage des vraies trames ─────────

    def _matrice_afficher(self, motif):
        """motif: chaîne "09090:...:00900" (5 lignes de 5 chiffres 0-9)."""
        try:
            for y, ligne in enumerate(str(motif).split(":")):
                for x, c in enumerate(ligne):
                    if y < 5 and x < 5 and c.isdigit():
                        self.matrice[y][x] = int(c)
        except Exception:
            pass
        self.modifie = True

    def _matrice_pixel(self, x, y, valeur):
        if 0 <= x < 5 and 0 <= y < 5:
            self.matrice[y][x] = max(0, min(9, valeur))
            self.modifie = True

    def _espion_ht1621(self, afficheur):
        dec = DecodeurHT1621(afficheur.cs.n, afficheur.wr.n,
                             afficheur.data.n, self)
        self.afficheurs.append(dec)
        for n in (dec.cs, dec.wr):
            self.espions.setdefault(n, []).append(dec.front)

    def _espion_afficheur(self, objet, genre, a=0, b=0):
        """TM1637 et LCD I2C : on relève ce que le programme affiche."""
        sim = self
        if genre == "tm1637":
            rec = {"genre": "tm1637", "broches": (a, b), "segs": [0] * 4,
                   "allume": True}

            def cmd(code, donnees=()):
                if code == 0xC0:
                    rec["segs"] = list(donnees)[:4] + [0] * (4 - len(donnees))
                elif code & 0xF0 == 0x80:
                    rec["allume"] = bool(code & 0x08)
                sim.modifie = True
            objet._cmd = cmd
        else:
            cols = int(getattr(objet, "cols", 16))
            n = int(getattr(objet, "lignes", 2))
            rec = {"genre": "lcd", "adresse": a,
                   "lignes": [" " * cols for _ in range(n)]}

            def ecrire(ligne, colonne, texte):
                ligne, colonne = int(ligne), int(colonne)
                if 0 <= ligne < len(rec["lignes"]):
                    t = rec["lignes"][ligne]
                    texte = str(texte)
                    t = (t[:colonne] + texte + t[colonne + len(texte):])[:cols]
                    rec["lignes"][ligne] = t.ljust(cols)
                sim.modifie = True

            def effacer():
                rec["lignes"] = [" " * cols for _ in rec["lignes"]]
                sim.modifie = True
            objet.ecrire, objet.effacer = ecrire, effacer
        self.afficheurs_ext.append(rec)
        self.modifie = True

    # ─── impulsions simulées (capteur de roue…) ─────────────────

    def _generer_impulsions(self, duree_s):
        if not self.interruptions or self.impulsions_par_s <= 0:
            return
        self._reste_impulsions = getattr(self, "_reste_impulsions", 0.0) + \
            duree_s * self.impulsions_par_s
        n = int(self._reste_impulsions)
        self._reste_impulsions -= n
        if not n:
            return
        pas = 1000.0 / self.impulsions_par_s          # ms entre deux fronts
        t0 = getattr(self, "_t_derniere", time.monotonic() * 1000)
        t0 = max(t0, time.monotonic() * 1000 - duree_s * 1000)
        try:
            for k in range(1, min(n, 5000) + 1):
                self._t_impulsion = t0 + k * pas
                for broche, gestion in list(self.interruptions.items()):
                    if broche in self.broches_comptage():
                        gestion(broche)
            self._t_derniere = self._t_impulsion
        finally:
            self._t_impulsion = None

    def broches_comptage(self):
        """Broches alimentées par le curseur : celles de demarrer_comptage
        (quand_front est déclenché par le bouton « front unique »)."""
        return set(getattr(self, "espace", {}).get("_fs_compteurs", {}))

    def _traiter_evenements(self):
        while True:
            try:
                rappel = self.evenements.get_nowait()
            except queue.Empty:
                return
            with self.verrou:
                rappel(_Espace(get_code=lambda: 0))

    def _executer(self, code, statique=False):
        _Objet._simulateur = self
        modules = {
            "lvgl": self.lv,
            "lv_config": _Espace(WIDTH=LARGEUR, HEIGHT=HAUTEUR),
            "task_handler": _Espace(TaskHandler=lambda *a, **k: None),
            "machine": fabriquer_machine(self),
            "network": fabriquer_network(self),
            "microbit": fabriquer_microbit(self),
            "music": fabriquer_music(self),
            "os": _Espace(rename=self._renommer, remove=self._supprimer,
                          listdir=lambda *a: sorted(self.fichiers)),
            "_fs_entree": _Espace(lire=self._lire_cable),
        }
        vrai_import = builtins.__import__

        def importer(nom, *args, **kwargs):
            if nom in modules:
                return modules[nom]
            if nom == "time":
                return self.module_time
            return vrai_import(nom, *args, **kwargs)

        import types
        self.module_time = types.SimpleNamespace(
            sleep_ms=self._sleep_ms, sleep=lambda s: self._sleep_ms(s * 1000),
            sleep_us=lambda us: self._sleep_ms(max(1, us // 1000)),
            ticks_ms=lambda: int(self._t_impulsion if self._t_impulsion
                                 is not None else time.monotonic() * 1000),
            ticks_us=lambda: int(time.monotonic() * 1e6),
            ticks_diff=lambda a, b: a - b, time=time.time)
        mes_builtins = dict(vars(builtins))
        mes_builtins["__import__"] = importer
        mes_builtins["open"] = self._ouvrir
        mes_builtins["_fs_espion_ht1621"] = self._espion_ht1621
        mes_builtins["_fs_espion_afficheur"] = self._espion_afficheur
        # micro:bit : from microbit import * met display/button_a/... dans
        # les globals ; mais avec exec+builtins, on doit les rendre dispos
        # via les builtins pour que le corps du programme les trouve.
        _mb = modules["microbit"]
        for nom in ("Image", "display", "button_a", "button_b",
                    "accelerometer", "temperature", "sleep",
                    "running_time"):
            mes_builtins[nom] = getattr(_mb, nom, None)
        mes_builtins["print"] = lambda *a, sep=" ", end="\n", **k: \
            self.journal(sep.join(str(x) for x in a))
        espace = {"__name__": "__main__", "__builtins__": mes_builtins}
        self.espace = espace

        def trace(frame, evt, arg):
            # permet d'arrêter même une boucle sans attendre()
            if self.arret.is_set():
                raise ArretSimulation
            return trace if evt == "call" else None

        if not statique:
            sys.settrace(trace)
        try:
            exec(compile(code, "main.py", "exec"), espace)
            # programme terminé : l'écran reste vivant (comme la carte)
            while not statique and not self.arret.is_set():
                self._sleep_ms(20)
        except ArretSimulation:
            pass
        except Exception as e:
            import traceback
            tb = traceback.extract_tb(e.__traceback__)
            ligne = next((f.lineno for f in reversed(tb)
                          if f.filename == "main.py"), "?")
            self.journal(f"✗ Erreur (main.py ligne {ligne}) : "
                         f"{type(e).__name__} : {e}")
            self.derniere_erreur = f"{type(e).__name__} : {e}"
        finally:
            if not statique:
                sys.settrace(None)

    # ─── mode statique (Designer d'écran) ───────────────────────

    def construire(self, code: str):
        """Exécute le programme jusqu'à la fin de au_demarrage, sans boucle
        ni fil : l'écran est construit, puis la main revient. Renvoie le
        message d'erreur, ou None."""
        self.derniere_erreur = None
        with self.verrou:
            self.ecran.enfants.clear()
            self.ecran.styles.clear()
        code = code.split("# ─── Point d'entrée ───")[0] + \
            "\nau_demarrage()\n" if "def au_demarrage" in code else code
        self._executer(code, statique=True)
        return self.derniere_erreur

    def dessiner_sur(self, canvas, polices):
        """Dessine l'écran courant sur un canevas fourni (320 × 480)."""
        self.canvas, self.polices = canvas, polices
        with self.verrou:
            self._dessiner()

    def boite(self, objet):
        """(x, y, largeur, hauteur) absolus d'un widget."""
        return self._position(objet)

    def envoyer_cable(self, texte: str):
        """Ce que l'appli du PC enverrait par le câble (une ligne)."""
        with self.verrou_cable:
            self.entree_cable += texte.rstrip("\n") + "\n"

    def _lire_cable(self):
        with self.verrou_cable:
            t, self.entree_cable = self.entree_cable, ""
        return t

    def lancer(self, code: str):
        self.arreter()
        self.arret.clear()
        with self.verrou:
            self.ecran.enfants.clear()
            self.ecran.styles.clear()
            self.broches.clear()
            self.espions.clear()
            self.interruptions.clear()
            self.afficheurs.clear()
            self.afficheurs_ext.clear()
        self.modifie = True
        self.fil = threading.Thread(target=self._executer, args=(code,),
                                    daemon=True)
        self.fil.start()

    def arreter(self):
        self.arret.set()
        if self.fil and self.fil.is_alive():
            self.fil.join(1.5)

    # ─── fenêtre ─────────────────────────────────────────────────

    def ouvrir_fenetre(self):
        if self.fen and self.fen.winfo_exists():
            self.fen.lift()
            return
        self.fen = tk.Toplevel(self.parent) if self.parent else tk.Tk()
        self.fen.title(f"Aperçu — {self.titre} (simulation)")
        self.fen.configure(bg="#1a1830")
        self.fen.resizable(False, False)
        self.fen.protocol("WM_DELETE_WINDOW", self.fermer)
        cadre = tk.Frame(self.fen, bg="#0b0b10", padx=14, pady=18)
        cadre.pack(side="left", padx=12, pady=12)
        self.canvas = Canevas(cadre, width=LARGEUR, height=HAUTEUR,
                                highlightthickness=0, bg="#ffffff")
        self.canvas.pack()
        self.canvas.bind("<ButtonPress-1>", self._toucher)
        self.canvas.bind("<B1-Motion>", self._glisser)
        self.canvas.bind("<ButtonRelease-1>", self._relacher)
        # Clic droit sur la carte micro:bit = geste "shake"
        self.canvas.bind("<ButtonPress-3>", self._clic_droit_microbit)
        # Flèches pour incliner (sur la fenêtre uniquement, pas globales)
        self.fen.bind("<Left>", lambda e: self._incliner(-500, 0))
        self.fen.bind("<Right>", lambda e: self._incliner(500, 0))
        self.fen.bind("<Up>", lambda e: self._incliner(0, -500))
        self.fen.bind("<Down>", lambda e: self._incliner(0, 500))
        self.fen.focus_set()
        tk.Label(cadre, text=self.titre, bg="#0b0b10", fg="#6d6890",
                 font=("Segoe UI", 8)).pack(pady=(8, 0))

        panneau = tk.Frame(self.fen, bg="#232041", width=px(210))
        panneau.pack(side="left", fill="y", pady=12, padx=(0, 12))
        tk.Label(panneau, text="SIMULATION", bg="#232041", fg="#f472b6",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=12,
                                                    pady=(12, 2))
        tk.Label(panneau, text=("Clique et glisse sur l'écran\ncomme avec "
                 "le doigt." if self.avec_ecran else "Règle le potentiomètre,\n"
                 "regarde les broches."), bg="#232041", fg="#a8a3c8", justify="left",
                 font=("Segoe UI", 8)).pack(anchor="w", padx=12)
        tk.Label(panneau, text="Potentiomètre (lire_adc)", bg="#232041",
                 fg="#e8e5f5", font=("Segoe UI", 9)).pack(anchor="w",
                                                         padx=12, pady=(14, 0))
        self.adc = tk.Scale(panneau, from_=0, to=4095, orient="horizontal",
                            bg="#232041", fg="#e8e5f5", highlightthickness=0,
                            troughcolor="#1e1b35", length=180,
                            command=lambda v: setattr(self, "valeur_adc",
                                                      int(float(v))))
        self.adc.set(self.valeur_adc)
        self.adc.pack(padx=12)
        tk.Label(panneau, text="Impulsions / s (comptage)", bg="#232041",
                 fg="#e8e5f5", font=("Segoe UI", 9)).pack(anchor="w",
                                                         padx=12, pady=(10, 0))
        self.curseur_impulsions = tk.Scale(
            panneau, from_=0, to=1000, orient="horizontal", bg="#232041",
            fg="#e8e5f5", highlightthickness=0, troughcolor="#1e1b35",
            length=180, command=lambda v: setattr(self, "impulsions_par_s",
                                                   float(v)))
        self.curseur_impulsions.pack(padx=12)
        tk.Button(panneau, text="⤓ Un front (bouton)", relief="flat",
                  bg="#2a2649", fg="#e8e5f5", pady=2,
                  command=self._un_front).pack(fill="x", padx=12, pady=(2, 0))
        tk.Label(panneau, text="Broches de sortie", bg="#232041",
                 fg="#e8e5f5", font=("Segoe UI", 9)).pack(anchor="w",
                                                         padx=12, pady=(12, 2))
        self.canvas_broches = Canevas(panneau, width=186, height=150,
                                        bg="#1e1b35", highlightthickness=0)
        self.canvas_broches.pack(padx=12)
        tk.Label(panneau, text="Envoyer par le câble", bg="#232041",
                 fg="#e8e5f5", font=("Segoe UI", 9)).pack(anchor="w",
                                                         padx=12, pady=(12, 2))
        ligne_cable = tk.Frame(panneau, bg="#232041")
        ligne_cable.pack(fill="x", padx=12)
        saisie_cable = tk.Entry(ligne_cable, width=12, bg="#1e1b35",
                                fg="#e8e5f5", insertbackground="#e8e5f5",
                                relief="flat")
        saisie_cable.insert(0, "LED=1")
        saisie_cable.pack(side="left", fill="x", expand=True, ipady=2)

        def envoyer_cable(_e=None):
            if saisie_cable.get().strip():
                self.envoyer_cable(saisie_cable.get().strip())
                self.journal("→ " + saisie_cable.get().strip())
        saisie_cable.bind("<Return>", envoyer_cable)
        tk.Button(ligne_cable, text="Envoyer", relief="flat", bg="#2a2649",
                  fg="#e8e5f5", command=envoyer_cable).pack(side="left",
                                                           padx=(4, 0))
        tk.Button(panneau, text="↻ Relancer", command=self._relancer,
                  bg="#8b5cf6", fg="white", relief="flat", pady=4
                  ).pack(fill="x", padx=12, pady=(14, 4))
        tk.Button(panneau, text="■ Arrêter", command=self.arreter,
                  bg="#2a2649", fg="#e8e5f5", relief="flat", pady=4
                  ).pack(fill="x", padx=12)
        self.polices = {t: tkfont.Font(family="Segoe UI", size=police_px(t))
                        for t in (12, 14, 16)}
        self._rafraichir()

    def _un_front(self):
        """Déclenche une fois chaque interruption (appui sur un bouton)."""
        for broche, gestion in list(self.interruptions.items()):
            self.evenements.put(lambda e, g=gestion, b=broche: g(b))

    def _relancer(self):
        if getattr(self, "dernier_code", None):
            self.lancer(self.dernier_code)

    def demarrer(self, code: str):
        """Ouvre la fenêtre et lance le programme."""
        self.dernier_code = code
        self.ouvrir_fenetre()
        self.lancer(code)

    def fermer(self):
        self.arreter()
        if self.fen:
            self.fen.destroy()
            self.fen = None

    # ─── rendu ───────────────────────────────────────────────────

    def _rafraichir(self):
        if not self.fen or not self.fen.winfo_exists():
            return
        if self.modifie:
            self.modifie = False
            with self.verrou:
                self._dessiner()
        self.fen.after(33, self._rafraichir)

    def _police(self, o, defaut=14):
        return self.polices.get(o.style("police", defaut=defaut),
                                self.polices[14])

    def _taille(self, o):
        if o.genre == "label":
            f = self._police(o)
            lignes = o.texte.split("\n")
            from .echelle import ECHELLE     # mesure en pixels réels
            return (max(f.measure(l) for l in lignes) / ECHELLE,
                    f.metrics("linespace") * len(lignes) / ECHELLE)
        return o.l, o.h

    def _position(self, o):
        """Coordonnées absolues (x, y, l, h)."""
        l, h = self._taille(o)
        if o.parent is None:
            return 0, 0, l, h
        px, py, pl, ph = self._position(o.parent)
        if o.centre:
            return px + (pl - l) // 2, py + (ph - h) // 2, l, h
        return px + o.x, py + o.y, l, h

    def _dessiner(self):
        c = self.canvas
        c.delete("all")
        fond = self.ecran.style("bg", defaut="#ffffff")
        c.configure(bg=fond)
        if not self.avec_ecran and self.plateforme == "microbit":
            self._dessiner_microbit()
        elif not self.avec_ecran and (self.afficheurs or
                                      self.afficheurs_ext):
            y = 30
            for k, dec in enumerate(self.afficheurs[:3]):
                self._dessiner_ht1621(dec, 20, y, k + 1)
                y += 150
            for k, rec in enumerate(self.afficheurs_ext[:4]):
                if rec["genre"] == "tm1637":
                    dessiner_tm1637(c, rec, 20, y, 1.0,
                                    "Afficheur 4 chiffres (CLK %s, DIO %s)"
                                    % rec["broches"])
                    y += 115
                else:
                    dessiner_lcd16(c, rec, 10, y, 1.0,
                                   "Écran LCD 16×2 (I2C %s)"
                                   % hex(int(rec["adresse"])))
                    y += 125
        elif not self.avec_ecran:
            c.create_text(LARGEUR // 2, HAUTEUR // 2, fill="#6d6890",
                          text="Carte sans écran\n\nregarde les broches\n"
                               "et la console", justify="center",
                          font=("Segoe UI", 11))
        for o in self.ecran.enfants:
            self._dessiner_objet(o)
        if hasattr(self, "canvas_broches"):
            self._dessiner_broches()

    def _dessiner_ht1621(self, dec, x, y, numero):
        dessiner_lcd_ht1621(self.canvas, dec, x, y,
                            f"Afficheur HT1621 n°{numero} (CS {dec.cs}, "
                            f"WR {dec.wr}, DATA {dec.data})")

    def _dessiner_microbit(self):
        """Rendu visuel de la carte BBC micro:bit : matrice LED 5×5,
        boutons A/B cliquables, indicateur d\'accélération."""
        c = self.canvas
        # Fond carte (silhouette rectangulaire arrondie)
        cx, cy = LARGEUR // 2, HAUTEUR // 2 - 20
        L, H = 320, 260
        x0, y0 = cx - L // 2, cy - H // 2
        # Couleur PCB du micro:bit : noir avec une pointe de vert
        self._rect_arrondi(x0, y0, L, H, 20,
                            fill="#1a1a1e", outline="#4b4b52", width=2)
        # Nom de la carte
        c.create_text(cx, y0 + 20, text="BBC micro:bit",
                      fill="#e8e5f5", font=("Segoe UI", 11, "bold"))
        # Matrice 5×5
        taille_led = 22
        espace = 10
        mat_l = 5 * taille_led + 4 * espace
        mat_x = cx - mat_l // 2
        mat_y = y0 + 50
        for y in range(5):
            for x in range(5):
                px = mat_x + x * (taille_led + espace)
                py = mat_y + y * (taille_led + espace)
                lum = self.matrice[y][x]
                # LED éteinte : gris foncé ; allumée : rouge selon luminosité
                if lum == 0:
                    coul = "#2a2a2e"
                else:
                    intensite = int(80 + lum * 175 / 9)
                    coul = f"#{intensite:02x}0000"
                c.create_rectangle(px, py, px + taille_led, py + taille_led,
                                    fill=coul, outline="#3a3a3e", width=1)
        # Boutons A et B — cliquables
        by = y0 + H - 60
        # Bouton A à gauche
        ax = x0 + 40
        etat_a = "#ef4444" if self.mb_bouton_a else "#e8e5f5"
        c.create_oval(ax, by, ax + 40, by + 40,
                       fill=etat_a, outline="#4b4b52", width=2,
                       tags=("btn_a",))
        c.create_text(ax + 20, by + 20, text="A",
                       fill="#1a1a1e", font=("Segoe UI", 14, "bold"),
                       tags=("btn_a",))
        # Bouton B à droite
        bx = x0 + L - 80
        etat_b = "#ef4444" if self.mb_bouton_b else "#e8e5f5"
        c.create_oval(bx, by, bx + 40, by + 40,
                       fill=etat_b, outline="#4b4b52", width=2,
                       tags=("btn_b",))
        c.create_text(bx + 20, by + 20, text="B",
                       fill="#1a1a1e", font=("Segoe UI", 14, "bold"),
                       tags=("btn_b",))
        # Aide sous la carte
        c.create_text(cx, y0 + H + 25,
                       text=f"Boutons cliquables · Accéléro x={self.mb_ax} "
                            f"y={self.mb_ay}",
                       fill="#a8a3c8", font=("Segoe UI", 9))
        c.create_text(cx, y0 + H + 45,
                       text="Clic droit sur la carte : secouer   ·   "
                            "Flèches : incliner",
                       fill="#6d6890", font=("Segoe UI", 8, "italic"))

    def _rect_arrondi(self, x, y, l, h, r, **k):
        r = max(0, min(r, l // 2, h // 2))
        pts = [x + r, y, x + l - r, y, x + l, y, x + l, y + r,
               x + l, y + h - r, x + l, y + h, x + l - r, y + h,
               x + r, y + h, x, y + h, x, y + h - r, x, y + r, x, y]
        return self.canvas.create_polygon(pts, smooth=True, **k)

    def _dessiner_objet(self, o):
        c = self.canvas
        x, y, l, h = self._position(o)
        g = o.genre
        if g == "obj":
            self._rect_arrondi(x, y, l, h, o.style("rayon", defaut=8),
                               fill=o.style("bg", defaut="#ffffff"),
                               outline="" if o.style("bordure", defaut=2) == 0
                               else GRIS_FOND)
        elif g == "button":
            self._rect_arrondi(x, y, l, h, 8, fill=o.style("bg", defaut=BLEU),
                               outline="")
            if self.presse is o:
                self._rect_arrondi(x, y, l, h, 8, fill="#000000",
                                   stipple="gray25", outline="")
        elif g == "label":
            c.create_text(x, y, anchor="nw", text=o.texte,
                          font=self._police(o),
                          fill=o.style("texte", defaut=(
                              "#ffffff" if o.parent and o.parent.genre ==
                              "button" else "#212121")))
        elif g in ("slider", "bar"):
            r = h // 2
            self._rect_arrondi(x, y, l, h, r, fill=GRIS_FOND, outline="")
            ratio = (o.valeur - o.mini) / max(1, o.maxi - o.mini)
            if ratio > 0:
                self._rect_arrondi(x, y, max(h, int(l * ratio)), h, r,
                                   fill=BLEU, outline="")
            if g == "slider":
                kx = x + int(l * ratio)
                c.create_oval(kx - 11, y + r - 11, kx + 11, y + r + 11,
                              fill=BLEU, outline="#ffffff", width=2)
        elif g == "switch":
            actif = 1 in o.etats
            self._rect_arrondi(x, y, l, h, h // 2,
                               fill=BLEU if actif else "#bdbdbd", outline="")
            kx = x + l - h // 2 if actif else x + h // 2
            c.create_oval(kx - h // 2 + 4, y + 4, kx + h // 2 - 4, y + h - 4,
                          fill="#ffffff", outline="")
        elif g == "arc":
            ep = max(8, l // 12)
            boite = (x + ep, y + ep, x + l - ep, y + h - ep)
            # angles LVGL (horaire depuis 3 h) → Tk (antihoraire)
            debut = o.rotation + o.debut
            etendue = o.fin - o.debut
            c.create_arc(*boite, start=-debut, extent=-etendue, style="arc",
                         outline=GRIS_FOND, width=ep)
            ratio = (o.valeur - o.mini) / max(1, o.maxi - o.mini)
            if ratio > 0:
                c.create_arc(*boite, start=-debut, extent=-etendue * ratio,
                             style="arc", outline=BLEU, width=ep)
        elif g == "led":
            coul = o.couleur if o.allumee else self._assombrir(o.couleur)
            if o.allumee:
                c.create_oval(x - 5, y - 5, x + l + 5, y + h + 5,
                              fill=self._assombrir(o.couleur, 0.55),
                              outline="")
            c.create_oval(x, y, x + l, y + h, fill=coul, outline="")
        for e in o.enfants:
            self._dessiner_objet(e)

    @staticmethod
    def _assombrir(couleur, facteur=0.3):
        v = int(couleur.lstrip("#"), 16)
        r, g, b = (v >> 16) & 255, (v >> 8) & 255, v & 255
        return "#%02x%02x%02x" % (int(r * facteur), int(g * facteur),
                                  int(b * facteur))

    def _dessiner_broches(self):
        c = self.canvas_broches
        c.delete("all")
        if not self.broches:
            c.create_text(93, 75, text="(aucune)", fill="#6d6890",
                          font=("Segoe UI", 8))
            return
        sorties = [(n, v) for n, v in self.broches.items()
                   if n not in self.interruptions]      # entrées à interruption
        for i, (n, v) in enumerate(sorted(sorties,
                                          key=lambda kv: str(kv[0]))[:12]):
            cx, cy = 20 + (i % 2) * 90, 18 + (i // 2) * 24
            allumee = v not in (0, 0.0)
            c.create_oval(cx - 7, cy - 7, cx + 7, cy + 7,
                          fill="#22c55e" if allumee else "#3d3760",
                          outline="")
            nom = n if isinstance(n, str) else (
                f"GP{n}" if self.plateforme == "rp2" else f"GPIO{n}")
            c.create_text(cx + 12, cy, anchor="w", fill="#e8e5f5",
                          text=f"{nom} = {v}", font=("Consolas", 8))

    # ─── toucher ─────────────────────────────────────────────────

    def _cible(self, x, y):
        """Widget cliquable le plus au-dessus sous le doigt."""
        trouve = None

        def parcourir(o):
            nonlocal trouve
            ox, oy, l, h = self._position(o)
            if _Objet.FLAG.CLICKABLE in o.flags and \
                    ox <= x <= ox + l and oy <= y <= oy + h:
                trouve = o
            for e in o.enfants:
                parcourir(e)
        with self.verrou:
            for o in self.ecran.enfants:
                parcourir(o)
        return trouve

    def _emettre(self, o, code):
        for rappel, filtre in o.rappels:
            if filtre in (code, 0):
                self.evenements.put(rappel)

    def _toucher(self, ev):
        # Boutons A/B du micro:bit
        if self.plateforme == "microbit":
            if self._touche_bouton_microbit(ev.x, ev.y, "a"):
                self.mb_bouton_a = True
                self.mb_bouton_a_was = True
                self.mb_bouton_a_count = getattr(
                    self, "mb_bouton_a_count", 0) + 1
                self.presse = "mb_a"
                self.modifie = True
                return
            if self._touche_bouton_microbit(ev.x, ev.y, "b"):
                self.mb_bouton_b = True
                self.mb_bouton_b_was = True
                self.mb_bouton_b_count = getattr(
                    self, "mb_bouton_b_count", 0) + 1
                self.presse = "mb_b"
                self.modifie = True
                return
        o = self._cible(ev.x, ev.y)
        self.presse = o
        if o is not None and o.genre == "slider":
            self._glisser(ev)
        self.modifie = True

    def _touche_bouton_microbit(self, mx, my, code):
        """Renvoie vrai si (mx, my) tombe dans le bouton A ou B."""
        cx, cy = LARGEUR // 2, HAUTEUR // 2 - 20
        L, H = 320, 260
        x0, y0 = cx - L // 2, cy - H // 2
        by = y0 + H - 60
        if code == "a":
            ax = x0 + 40
        else:
            ax = x0 + L - 80
        return ax <= mx <= ax + 40 and by <= my <= by + 40

    def _glisser(self, ev):
        o = self.presse
        if o is None or o.genre != "slider":
            return
        with self.verrou:
            x, y, l, h = self._position(o)
            ratio = max(0.0, min(1.0, (ev.x - x) / max(1, l)))
            v = round(o.mini + ratio * (o.maxi - o.mini))
            if v != o.valeur:
                o.valeur = v
                self._emettre(o, 35)
        self.modifie = True

    def _clic_droit_microbit(self, ev):
        """Déclenche un geste 'shake' quand on clique droit."""
        if self.plateforme == "microbit":
            self.mb_geste = "shake"
            def annuler():
                self.mb_geste = ""
            self.fen.after(500, annuler)

    def _incliner(self, dx, dy):
        """Incline la carte simulée (flèches clavier)."""
        if self.plateforme == "microbit":
            self.mb_ax = dx
            self.mb_ay = dy
            self.modifie = True

    def _relacher(self, ev):
        # Relâcher les boutons micro:bit
        if self.presse == "mb_a":
            self.mb_bouton_a = False
            self.presse = None
            self.modifie = True
            return
        if self.presse == "mb_b":
            self.mb_bouton_b = False
            self.presse = None
            self.modifie = True
            return
        o, self.presse = self.presse, None
        if o is not None and o is self._cible(ev.x, ev.y):
            if o.genre == "switch":
                with self.verrou:
                    o.etats ^= {1}
                self._emettre(o, 35)
            elif o.genre == "button":
                self._emettre(o, 10)
        self.modifie = True
