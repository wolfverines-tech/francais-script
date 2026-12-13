"""
Français'Script v8.1 — Schéma de câblage auto-généré
======================================================

Lit un programme Français'Script, repère les broches utilisées
(configurer_pin, allumer_pin, lire_pin, lire_adc…) et dessine le
schéma électrique correspondant :

- sortie  → résistance série + LED vers la masse
- entrée  → bouton-poussoir vers la masse + pull-up 10 kΩ
- ADC     → potentiomètre 10 kΩ entre alimentation et masse
- alimentation : découplage 100 nF, reset MCLR, quartz (PIC)

Deux couches :
- analyser_cablage(code) → SchemaCablage   (pur Python, testable)
- VueCablage                               (rendu Tkinter + export)

Convention identique au backend PIC16 : pin N = RBN (PORTB bit N).
Sur PIC12 : pin N = GPN.  Sur ESP32 : pin N = GPIO N.
"""
from __future__ import annotations

import re
import tkinter as tk
from tkinter import filedialog, messagebox
from dataclasses import dataclass, field
from typing import Optional
from .echelle import Canevas, px, police_px


# ═════════════════════════════════════════════════════════════════════
# THÈME
# ═════════════════════════════════════════════════════════════════════

class Couleurs:
    BG_APP = "#1a1830"
    BG_PANEL = "#232041"
    BG_PANEL_2 = "#2a2649"
    BG_EDITOR = "#1e1b35"
    BORDER = "#3d3760"
    TEXT_MAIN = "#e8e5f5"
    TEXT_DIM = "#a8a3c8"
    TEXT_MUTED = "#6d6890"
    PRIMARY = "#a78bfa"
    ACCENT = "#f59e0b"
    SUCCESS = "#10b981"
    DANGER = "#ef4444"
    INFO = "#3b82f6"

    # Feuille de schéma (fond clair, style papier)
    PAPIER = "#fbfaf7"
    GRILLE = "#ecebe4"
    TRAIT = "#1f2937"
    PUCE = "#312e81"
    FIL_SORTIE = "#dc2626"
    FIL_ENTREE = "#2563eb"
    FIL_ADC = "#059669"
    FIL_ALIM = "#b45309"


# Code couleur des résistances (chiffre → (nom, couleur))
BANDES = [
    ("noir", "#111111"), ("marron", "#7c3f12"), ("rouge", "#dc2626"),
    ("orange", "#f97316"), ("jaune", "#facc15"), ("vert", "#16a34a"),
    ("bleu", "#2563eb"), ("violet", "#7c3aed"), ("gris", "#9ca3af"),
    ("blanc", "#f5f5f5"),
]
OR = ("or", "#d4a017")


def bandes_resistance(ohms: int) -> list[tuple[str, str]]:
    """Code 4 bandes : 2 chiffres, multiplicateur, tolérance 5 % (or)."""
    s = str(int(ohms))
    if len(s) == 1:
        s += "0"
        mult = -1
    else:
        mult = len(s) - 2
    if mult < 0:
        return [BANDES[int(s[0])], BANDES[0], OR, OR]
    return [BANDES[int(s[0])], BANDES[int(s[1])], BANDES[mult], OR]


def formater_ohms(ohms: int) -> str:
    if ohms >= 1_000_000:
        return f"{ohms / 1_000_000:g} MΩ"
    if ohms >= 1000:
        return f"{ohms / 1000:g} kΩ"
    return f"{ohms} Ω"


# ═════════════════════════════════════════════════════════════════════
# BROCHAGES PHYSIQUES
# ═════════════════════════════════════════════════════════════════════
# Chaque broche : (numéro physique ou "", étiquette, rôle, index_io)
#   rôle ∈ io | vdd | vss | mclr | osc1 | osc2 | autre
#   index_io = numéro utilisé dans le code FS (bit PORTB, GPn, GPIO n)

# Codage des broches PIC (identique au compilateur, pic16_puces.py) :
# RB0-7 = 0-7, RA0-7 = 8-15, RC = 16-23, RD = 24-31, RE = 32-34
def _dip18(avec_ra5_mclr: bool):
    mclr = "RA5/MCLR" if avec_ra5_mclr else "MCLR"
    b = [(1, "RA2", "io", 10), (2, "RA3", "io", 11),
         (3, "RA4", "io", 12), (4, mclr, "mclr", None),
         (5, "VSS", "vss", None)]
    b += [(6 + n, f"RB{n}", "io", n) for n in range(8)]
    if avec_ra5_mclr:         # 628A/648A : oscillateur interne → RA6/RA7
        b += [(14, "VDD", "vdd", None), (15, "RA6/OSC2", "io", 14),
              (16, "RA7/OSC1", "io", 15)]
    else:
        b += [(14, "VDD", "vdd", None), (15, "OSC2", "osc2", None),
              (16, "OSC1", "osc1", None)]
    b += [(17, "RA0", "io", 8), (18, "RA1", "io", 9)]
    return b


def _dip40():
    noms = {1: ("MCLR", "mclr"), 11: ("VDD", "vdd"), 12: ("VSS", "vss"),
            13: ("OSC1", "osc1"), 14: ("OSC2", "osc2"),
            31: ("VSS", "vss"), 32: ("VDD", "vdd")}
    autres = (["RA0", "RA1", "RA2", "RA3", "RA4", "RA5", "RE0", "RE1", "RE2"]
              + [None] * 4 + ["RC0", "RC1", "RC2", "RC3", "RD0", "RD1",
                              "RD2", "RD3", "RC4", "RC5", "RC6", "RC7",
                              "RD4", "RD5", "RD6", "RD7"])
    b = []
    for num in range(1, 41):
        if num in noms:
            b.append((num, noms[num][0], noms[num][1], None))
        elif num >= 33:
            b.append((num, f"RB{num - 33}", "io", num - 33))
        else:
            nom = autres[num - 2] or "?"
            base = {"A": 8, "C": 16, "D": 24, "E": 32}.get(nom[1:2])
            code = base + int(nom[2]) if base is not None else None
            b.append((num, nom, "io" if code is not None else "autre",
                      code))
    return b


def _dip8():
    return [(1, "VDD", "vdd", None), (2, "GP5", "io", 5),
            (3, "GP4", "io", 4), (4, "GP3/MCLR", "io", 3),
            (5, "GP2", "io", 2), (6, "GP1", "io", 1),
            (7, "GP0", "io", 0), (8, "VSS", "vss", None)]


def _gpio(n):
    return ("", f"GPIO{n}", "io", n)


def _devkit30():
    # DOIT ESP32 DevKit v1 30 broches — côté gauche puis côté droit,
    # chacun de haut (antenne) en bas (USB).
    gauche = [("", "EN", "autre", None), _gpio(36), _gpio(39),
              _gpio(34), _gpio(35), _gpio(32), _gpio(33), _gpio(25),
              _gpio(26), _gpio(27), _gpio(14), _gpio(12), _gpio(13),
              ("", "GND", "vss", None), ("", "VIN", "autre", None)]
    droite = [_gpio(23), _gpio(22), _gpio(1), _gpio(3), _gpio(21),
              _gpio(19), _gpio(18), _gpio(5), _gpio(17), _gpio(16),
              _gpio(4), _gpio(2), _gpio(15), ("", "GND", "vss", None),
              ("", "3V3", "vdd", None)]
    return gauche, droite


def _c3_supermini():
    gauche = [("", "5V", "autre", None), ("", "GND", "vss", None),
              ("", "3V3", "vdd", None), _gpio(4), _gpio(3), _gpio(2),
              _gpio(1), _gpio(0)]
    droite = [_gpio(5), _gpio(6), _gpio(7), _gpio(8), _gpio(9),
              _gpio(10), _gpio(20), _gpio(21)]
    return gauche, droite


def _pico40():
    """Raspberry Pi Pico, Pico W/WH, Pico 2, Pico 2 W : même brochage.
    USB en haut ; broches 1-20 à gauche, 40-21 à droite (vue de dessus)."""
    gauche_noms = ["GP0", "GP1", "GND", "GP2", "GP3", "GP4", "GP5", "GND",
                   "GP6", "GP7", "GP8", "GP9", "GND", "GP10", "GP11", "GP12",
                   "GP13", "GND", "GP14", "GP15"]
    droite_noms = ["VBUS", "VSYS", "GND", "3V3_EN", "3V3", "ADC_VREF",
                   "GP28", "AGND", "GP27", "GP26", "RUN", "GP22", "GND",
                   "GP21", "GP20", "GP19", "GP18", "GND", "GP17", "GP16"]

    def broche(num, nom):
        if nom.startswith("GP"):
            return (num, nom, "io", int(nom[2:]))
        if nom in ("GND", "AGND"):
            return (num, nom, "vss", None)
        if nom == "3V3":
            return (num, "3V3", "vdd", None)
        return (num, nom, "autre", None)
    g = [broche(i + 1, n) for i, n in enumerate(gauche_noms)]
    d = [broche(40 - i, n) for i, n in enumerate(droite_noms)]
    return g, d


PICO = {"RP2040-Pico": "Raspberry Pi Pico", "RP2040-PicoW": "Pico W / WH",
        "RP2350-Pico2": "Raspberry Pi Pico 2", "RP2350-Pico2W": "Pico 2 W"}


# PICAXE : broches nommées « A.n », « B.n » / « C.n ».
# Numéro interne : B.n → n, C.n → 8 + n, A.n → 16 + n (28X2).
def picaxe_index(nom: str):
    m = re.fullmatch(r"([ABC])\.([0-7])", nom.strip().upper())
    if not m:
        return None
    return int(m.group(2)) + {"B": 0, "C": 8, "A": 16}[m.group(1)]


def picaxe_nom(index: int) -> str:
    return f"{'BCA'[index // 8]}.{index % 8}"


# Brochage vu de dessus, broche 1 en haut à gauche
_PICAXE_DIP = {
    "PICAXE-08M2": ["+V", "C.5 (prog.)", "C.4", "C.3", "C.2", "C.1",
                    "C.0 (prog.)", "0V"],
    "PICAXE-14M2": ["+V", "C.5 (prog.)", "C.4", "C.3", "C.2", "C.1", "C.0",
                    "B.5", "B.4", "B.3", "B.2", "B.1", "B.0 (prog.)", "0V"],
    "PICAXE-18M2": ["C.2", "C.3 (prog.)", "C.4", "C.5 (prog.)", "0V", "B.0",
                    "B.1", "B.2", "B.3", "B.4", "B.5", "B.6", "B.7", "+V",
                    "C.6", "C.7", "C.0", "C.1"],
    "PICAXE-20M2": ["+V", "Entrée prog.", "C.7", "C.6", "C.5", "C.4", "C.3",
                    "C.2", "C.1", "C.0", "B.7", "B.6", "B.5", "B.4", "B.3",
                    "B.2", "B.1", "B.0", "Sortie prog.", "0V"],
    "PICAXE-28X2": ["Reset", "A.0", "A.1", "A.2", "A.3", "Entrée prog.",
                    "Sortie prog. (A.4)", "0V", "Résonateur", "Résonateur",
                    "C.0", "C.1", "C.2", "C.3", "C.4", "C.5", "C.6", "C.7",
                    "0V", "+V", "B.0", "B.1", "B.2", "B.3", "B.4", "B.5",
                    "B.6", "B.7"],
}


def _picaxe_dip(cible: str):
    b = []
    for num, etiquette in enumerate(_PICAXE_DIP[cible], 1):
        if etiquette == "+V":
            b.append((num, "+V", "vdd", None))
        elif etiquette == "0V":
            b.append((num, "0V", "vss", None))
        else:
            idx = picaxe_index(etiquette.split()[0])
            # la broche de programmation série reste câblée au jack
            if idx is None or "prog." in etiquette and \
                    cible in ("PICAXE-08M2", "PICAXE-14M2") and \
                    etiquette.startswith("C.5"):
                b.append((num, etiquette, "autre", None))
            else:
                b.append((num, etiquette.split()[0], "io", idx))
    n = len(b) // 2
    return b[:n], list(reversed(b[n:]))


def _connecteur_40(cible: str):
    """Connecteur 40 broches des cartes Linux : impaires à gauche, paires à
    droite ; le numéro d'entrée/sortie est le numéro physique."""
    from .backends.backend_linux import (brochage_carte, roles_carte,
                                         ALIMENTATIONS)
    b, roles = brochage_carte(cible), roles_carte(cible)

    def broche(num):
        if num in ALIMENTATIONS:
            a = ALIMENTATIONS[num]
            return (num, a, "vss" if a == "GND" else
                    "vdd" if a == "3V3" else "autre", None)
        if num in b:
            return (num, f"{b[num][0]}" + (f" {roles[num]}" if num in roles
                                           else ""), "io", num)
        return (num, "?", "autre", None)
    return [broche(n) for n in range(1, 41, 2)], \
        [broche(n) for n in range(2, 41, 2)]


def brochage(cible: str):
    """Retourne (gauche, droite, type_boitier, tension, titre)."""
    if cible in ("PIC16F84A", "PIC16F628A", "PIC16F648A"):
        b = _dip18(cible != "PIC16F84A")
        return b[:9], list(reversed(b[9:])), "dip", 5.0, f"{cible} — DIP-18"
    if cible == "PIC16F877A":
        b = _dip40()
        return b[:20], list(reversed(b[20:])), "dip", 5.0, "PIC16F877A — DIP-40"
    if cible in ("PIC12F508", "PIC12F629", "PIC12F675", "PIC12F683"):
        b = _dip8()
        return b[:4], list(reversed(b[4:])), "dip", 5.0, f"{cible} — DIP-8"
    if cible.startswith(("RaspberryPi", "OrangePi")):
        g, d = _connecteur_40(cible)
        return g, d, "module", 3.3, f"{cible} — connecteur 40 broches"
    if cible in _PICAXE_DIP:
        g, d = _picaxe_dip(cible)
        n = len(_PICAXE_DIP[cible])
        return g, d, "dip", 5.0, f"{cible} — DIP-{n}"
    if cible == "ESP32-DevKit":
        g, d = _devkit30()
        return g, d, "module", 3.3, "ESP32 DevKit v1 — 30 broches"
    if cible in PICO:
        g, d = _pico40()
        return g, d, "module", 3.3, f"{PICO[cible]} — 40 broches"
    if cible == "ESP32-C3":
        g, d = _c3_supermini()
        return g, d, "module", 3.3, "ESP32-C3 SuperMini — 16 broches"
    return None  # brochage inconnu → module générique


# Oscillateur interne disponible ?
OSC_INTERNE = {"PIC16F628A", "PIC16F648A", "PIC12F508", "PIC12F629",
               "PIC12F675",
               "PIC12F683"}
AVEC_ADC = {"PIC16F877A", "PIC12F675", "PIC12F683"}


# ═════════════════════════════════════════════════════════════════════
# MODÈLE DU SCHÉMA
# ═════════════════════════════════════════════════════════════════════

@dataclass
class BrocheUtilisee:
    index_io: int
    nom: str                 # nom de constante FS ou "pin 3"
    role: str                # sortie | entree | adc
    physique: object = None  # tuple de brochage (num, label, role, io)
    composants: list = field(default_factory=list)  # refs R1, D1…


@dataclass
class Composant:
    ref: str
    type: str       # resistance | led | bouton | condensateur | quartz | pot
    valeur: str
    ohms: int = 0   # pour les résistances
    note: str = ""


@dataclass
class SchemaCablage:
    cible: str = "?"
    titre: str = ""
    tension: float = 5.0
    broches: list = field(default_factory=list)
    composants: list = field(default_factory=list)
    avertissements: list = field(default_factory=list)  # (niveau, texte)
    horloge_hz: int = 0
    quartz: bool = False
    mclr: bool = False
    gauche: list = field(default_factory=list)
    droite: list = field(default_factory=list)
    boitier: str = "module"

    def nomenclature(self) -> list[tuple[str, str, int, list[str]]]:
        """Regroupe les composants identiques : (type, valeur, qté, refs)."""
        groupes = {}
        for c in self.composants:
            cle = (c.type, c.valeur)
            groupes.setdefault(cle, []).append(c.ref)
        return [(t, v, len(refs), refs) for (t, v), refs in groupes.items()]


# ═════════════════════════════════════════════════════════════════════
# ANALYSE DU CODE
# ═════════════════════════════════════════════════════════════════════

RE_CONSTANTE = re.compile(
    r"^\s*([A-Za-z_]\w*)\s*=\s*(\d+|R[A-E][0-7]|GP[0-7]|LED_CARTE)\s*(#.*)?$")
RE_APPEL = re.compile(
    r"\b(configurer_pin|allumer_pin|eteindre_pin|basculer_pin|"
    r"lire_pin|lire_adc|configurer_pwm|regler_pwm|demarrer_comptage|"
    r"quand_front)"
    r"\s*\(\s*([A-Za-z_]\w*|\d+)\s*(?=(?:,\s*(\w+))?)")   # lookahead : un appel imbriqué reste visible


RE_AFFICHEUR = re.compile(
    r"(\w+)\s*=\s*creer_afficheur_ht1621\s*\(\s*(\w+)\s*,\s*(\w+)\s*,"
    r"\s*(\w+)")


def analyser_cablage(code: str) -> SchemaCablage:
    """Construit le schéma de câblage à partir du code Français'Script."""
    sch = SchemaCablage()

    # ─── Directives
    m = re.search(r"^\s*#cible\s+(\S+)", code, re.M)
    sch.cible = m.group(1) if m else "?"
    m = re.search(r"^\s*#horloge\s+(\d+)", code, re.M)
    sch.horloge_hz = int(m.group(1)) if m else 0

    # ─── Constantes (niveau racine uniquement : pas d'indentation)
    constantes = {}
    from .backends.pic16_puces import PUCES, noms_broches_predefinis
    puce = PUCES.get(sch.cible)
    if puce:
        constantes.update(noms_broches_predefinis(puce))
    est_picaxe = sch.cible.startswith("PICAXE")
    est_linux = sch.cible.startswith(("RaspberryPi", "OrangePi"))
    if est_linux:
        # « GPIO17 », « PA7 » entre guillemets → numéro sur le connecteur
        from .backends.backend_linux import alias_carte
        alias = alias_carte(sch.cible)
        code = re.sub(r"[\"']([A-Za-z]+\d+)[\"']",
                      lambda m: str(alias.get(m.group(1).upper(), m.group(0))),
                      code)
    if est_picaxe:
        # « B.3 » écrit en toutes lettres → constante interne B_3
        def remplacer(m):
            return f"{m.group(1).upper()}_{m.group(2)}"
        code = re.sub(r"[\"']([AaBbCc])\.([0-7])[\"']", remplacer, code)
        for i in range(24):
            constantes[picaxe_nom(i).replace(".", "_")] = i
    for ligne in code.splitlines():
        if ligne[:1] in (" ", "\t"):
            continue
        mc = RE_CONSTANTE.match(ligne)
        if mc:
            v = mc.group(2)
            if v == "LED_CARTE":
                constantes[mc.group(1)] = "LED_CARTE"
            elif v.isdigit():
                constantes[mc.group(1)] = int(v)
            elif v in constantes:
                constantes[mc.group(1)] = constantes[v]
        elif est_picaxe:
            mp = re.match(r"^\s*([A-Za-z_]\w*)\s*=\s*([ABC]_[0-7])\s*(#.*)?$",
                          ligne)
            if mp:
                constantes[mp.group(1)] = constantes[mp.group(2)]

    # ─── Usages des broches
    usages = {}  # index → {"roles": set, "nom": str}
    for ligne in code.splitlines():
        ligne = ligne.split("#")[0]
        for fn, arg, mode in RE_APPEL.findall(ligne):
            if arg == "LED_CARTE" or constantes.get(arg) == "LED_CARTE":
                info = ("info", "LED_CARTE : LED soudée sur la carte, rien "
                                "à câbler.")
                if info not in sch.avertissements:
                    sch.avertissements.append(info)
                continue
            if est_picaxe and re.fullmatch(r"[ABC]_[0-7]", arg):
                idx, nom = constantes[arg], arg.replace("_", ".")
            elif arg.isdigit():
                idx, nom = int(arg), f"pin {arg}"
            elif arg in constantes:
                idx, nom = constantes[arg], arg
            else:
                sch.avertissements.append(
                    ("err", f"Broche « {arg} » : constante introuvable"))
                continue
            if fn == "lire_adc" and puce and idx in puce.adc_canaux:
                # sur PIC, lire_adc(n) désigne le canal ANn : sa broche
                if nom.startswith("pin "):
                    nom = f"AN{idx}"
                idx = puce.adc_canaux[idx]
            u = usages.setdefault(idx, {"roles": set(), "nom": nom})
            if nom != f"pin {idx}":
                u["nom"] = nom
            if fn == "configurer_pin":
                u["roles"].add("sortie" if mode == "SORTIE" else "entree")
            elif fn in ("allumer_pin", "eteindre_pin", "basculer_pin",
                        "configurer_pwm", "regler_pwm"):
                u["roles"].add("sortie")
            elif fn == "lire_pin":
                u["roles"].add("entree")
            elif fn == "lire_adc":
                u["roles"].add("adc")
            elif fn == "demarrer_comptage":
                u["roles"].add("entree")
                u["capteur"] = True
            elif fn == "quand_front":
                u["roles"].add("entree")
    # afficheurs HT1621 : trois fils par module (CS / DATA souvent partagés)
    afficheurs = []
    for ligne in code.splitlines():
        m = RE_AFFICHEUR.search(ligne.split("#")[0])
        if not m:
            continue
        variable, args = m.group(1), m.group(2, 3, 4)
        afficheurs.append(variable)
        for signal, arg in zip(("CS", "WR", "DATA"), args):
            idx = int(arg) if arg.isdigit() else constantes.get(arg)
            if not isinstance(idx, int):
                sch.avertissements.append(
                    ("err", f"Afficheur {variable} : broche « {arg} » "
                            "introuvable"))
                continue
            u = usages.setdefault(idx, {"roles": set(), "nom": signal})
            u["roles"].add("afficheur")
            u.setdefault("afficheurs", []).append((len(afficheurs), signal))

    # ─── Brochage de la cible
    sch.afficheurs = afficheurs
    info = brochage(sch.cible)
    if info:
        sch.gauche, sch.droite, sch.boitier, sch.tension, sch.titre = info
    else:
        sch.boitier = "module"
        sch.tension = 3.3 if sch.cible.startswith("ESP32") else 5.0
        sch.titre = ("PC" if sch.cible == "PC"
                     else f"{sch.cible} — brochage générique")
        io = [_gpio(i) for i in sorted(usages)]
        sch.gauche = [("", "3V3" if sch.tension < 4 else "VDD", "vdd", None),
                      ("", "GND", "vss", None)]
        sch.droite = io
        if sch.cible == "PC":
            sch.avertissements.append(
                ("info", "Cible PC : pas de broches physiques à câbler."))
        elif sch.cible.startswith("ESP32"):
            sch.avertissements.append(
                ("warn", "Brochage exact inconnu pour cette carte : "
                         "vérifie la sérigraphie."))
    toutes = sch.gauche + sch.droite

    est_pic = sch.cible.startswith("PIC") and not est_picaxe
    est_esp = sch.cible.startswith("ESP32")
    est_pico = sch.cible in PICO
    wifi = "wifi" in code.lower()

    # ─── Composants par broche
    compteurs = {"R": 0, "D": 0, "SW": 0, "C": 0, "RV": 0, "X": 0,
                 "AFF": 0, "CAP": 0}

    def ref(prefixe):
        compteurs[prefixe] += 1
        return f"{prefixe}{compteurs[prefixe]}"

    r_led = 330 if sch.tension > 4 else 220
    i_led = (sch.tension - 2.0) / r_led * 1000

    for idx in sorted(usages):
        u = usages[idx]
        roles = u["roles"]
        role = ("afficheur" if "afficheur" in roles else
                "adc" if "adc" in roles else
                "sortie" if "sortie" in roles else "entree")
        if "sortie" in roles and "entree" in roles:
            sch.avertissements.append(
                ("warn", f"{u['nom']} est utilisée en sortie ET en entrée : "
                         "câblée comme sortie."))

        phys = next((p for p in toutes if p[2] == "io" and p[3] == idx), None)
        b = BrocheUtilisee(idx, u["nom"], role, phys)

        # Vérifications de compatibilité
        if phys is None:
            sch.avertissements.append(
                ("err", (u['nom'] if u['nom'].startswith("pin ")
                         else f"{u['nom']} (pin {idx})")
                 + f" n'existe pas sur {sch.cible}."))
            continue
        if est_pic and sch.cible.startswith("PIC12") and idx == 3 \
                and role == "sortie":
            sch.avertissements.append(
                ("err", "GP3 est une entrée seule sur PIC12F : "
                        "impossible en sortie."))
        if role == "adc" and est_pic and sch.cible not in AVEC_ADC:
            sch.avertissements.append(
                ("err", f"{sch.cible} n'a pas de convertisseur ADC."))
        if est_esp:
            if 34 <= idx <= 39 and role == "sortie":
                sch.avertissements.append(
                    ("err", f"GPIO{idx} est en entrée seule : "
                            "impossible d'y brancher une LED."))
            if 34 <= idx <= 39 and role == "entree":
                sch.avertissements.append(
                    ("info", f"GPIO{idx} n'a pas de pull-up interne : "
                             "la 10 kΩ externe est indispensable."))
            if idx in (6, 7, 8, 9, 10, 11) and sch.cible == "ESP32-DevKit":
                sch.avertissements.append(
                    ("err", f"GPIO{idx} est réservé à la mémoire flash."))
            if idx in (0, 2, 12, 15) and sch.cible == "ESP32-DevKit":
                sch.avertissements.append(
                    ("info", f"GPIO{idx} est une broche de démarrage "
                             "(strapping) : éviter de la forcer au boot."))
            if role == "adc" and wifi and idx in (0, 2, 4, 12, 13, 14, 15,
                                                  25, 26, 27):
                sch.avertissements.append(
                    ("warn", f"GPIO{idx} est sur l'ADC2, inutilisable "
                             "quand le WiFi est actif (préférer 32-39)."))

        # Composants associés
        if role == "afficheur":
            liens = u["afficheurs"]
            signaux = sorted({sig for _, sig in liens})
            b.nom = "/".join(signaux) + " afficheur" + \
                ("s" if len(liens) > 1 else "")
            b.composants = [f"AFF{k}.{sig}" for k, sig in liens]
        elif role == "entree" and u.get("capteur"):
            cp = ref("CAP")
            r = ref("R")
            sch.composants.append(Composant(
                r, "resistance", "10 kΩ", 10_000, f"pull-up {u['nom']}"))
            sch.composants.append(Composant(
                cp, "bouton", "Capteur de roue (Hall/reed)"))
            b.composants = [r, cp]
        elif role == "sortie":
            r, d = ref("R"), ref("D")
            sch.composants.append(Composant(
                r, "resistance", formater_ohms(r_led), r_led,
                f"série LED {u['nom']} ≈ {i_led:.0f} mA"))
            sch.composants.append(Composant(d, "led", "LED 3 mm rouge"))
            b.composants = [r, d]
        elif role == "entree":
            r, sw = ref("R"), ref("SW")
            sch.composants.append(Composant(
                r, "resistance", "10 kΩ", 10_000,
                (f"vers 0V {u['nom']} (appui = 1)" if est_picaxe
                 else f"pull-up {u['nom']}")))
            sch.composants.append(Composant(sw, "bouton",
                                            "Bouton-poussoir"))
            b.composants = [r, sw]
        else:
            rv = ref("RV")
            sch.composants.append(Composant(rv, "pot",
                                            "Potentiomètre 10 kΩ"))
            b.composants = [rv]
        sch.broches.append(b)

    # ─── Alimentation, reset, horloge
    if sch.cible != "PC":
        c = ref("C")
        sch.composants.append(Composant(
            c, "condensateur", "100 nF", note="découplage au plus près de VDD"))
        if est_esp:
            sch.avertissements.append(
                ("info", "La carte ESP32 intègre déjà régulateur et "
                         "découplage : le 100 nF est optionnel."))
    broche_mclr = next((p for p in toutes if p[2] == "mclr" or
                        "MCLR" in p[1]), None)
    # 12F : si GP3 sert d'entrée, le compilateur coupe MCLR → pas de reset
    if est_pic and broche_mclr and not any(b.physique == broche_mclr
                                           for b in sch.broches):
        sch.mclr = True
        r = ref("R")
        sch.composants.append(Composant(
            r, "resistance", "10 kΩ", 10_000, "pull-up MCLR (reset)"))
    if est_pic and sch.cible not in OSC_INTERNE:
        sch.quartz = True
        freq = sch.horloge_hz or 4_000_000
        x = ref("X")
        sch.composants.append(Composant(
            x, "quartz", f"Quartz {freq / 1e6:g} MHz"))
        for _ in range(2):
            sch.composants.append(Composant(ref("C"), "condensateur",
                                            "22 pF", note="charge quartz"))

    if sch.cible != "PC" and not sch.broches:
        sch.avertissements.append(
            ("info", "Aucune broche utilisée dans le code."))
    if est_linux:
        sch.avertissements.append(
            ("info", "Carte Linux : broches en 3,3 V, jamais de 5 V sur une "
                     "entrée. Les boutons utilisent le tirage interne : "
                     "câblés entre la broche et la masse (GND)."))
    if est_picaxe:
        sch.avertissements.append(
            ("info", "PICAXE : alimentation 3 à 5 V. Le circuit de "
                     "programmation (prise jack, 22 kΩ et 10 kΩ) reste "
                     "câblé en permanence sur la broche d'entrée prog."))
        if sch.cible == "PICAXE-28X2":
            sch.avertissements.append(
                ("info", "28X2 : la patte 1 (Reset) se relie au +V par une "
                         "résistance de 4,7 kΩ (manuel 1). Le résonateur "
                         "(pattes 9 et 10) est facultatif : 8 MHz interne. "
                         "Terminal série à 9600 bauds."))
    if est_pico:
        for b in sch.broches:
            if b.index_io in (23, 24, 25, 29):
                sch.avertissements.append(
                    ("err", f"GP{b.index_io} n'est pas sur les connecteurs du "
                            "Pico (usage interne : alimentation, VBUS, LED)."))
            if b.role == "adc" and b.index_io not in (26, 27, 28):
                sch.avertissements.append(
                    ("err", f"GP{b.index_io} : sur Pico, l'ADC n'existe que "
                            "sur GP26, GP27 et GP28."))
        sch.avertissements.append(
            ("info", "Pico : logique 3,3 V ; alimentation par l'USB (ou VSYS "
                     "1,8-5,5 V). Pas de pilote USB à installer."))
    for k, nom in enumerate(getattr(sch, "afficheurs", []), 1):
        sch.composants.append(Composant(
            f"AFF{k}", "afficheur", "LCD HT1621 (PDC-6X1)",
            0, nom))
    return sch


# ═════════════════════════════════════════════════════════════════════
# RENDU TKINTER
# ═════════════════════════════════════════════════════════════════════

PAS_BROCHE = 26          # espacement des broches sur la puce
ECART_LIGNE = 120        # espacement vertical des lignes de composants
LARGEUR_PUCE = 170


class VueCablage:
    """Affiche le schéma de câblage, la nomenclature et les exports."""

    def __init__(self, parent=None, code: str = ""):
        if parent is None:
            self.racine = tk.Tk()
            self.racine.title("Français'Script v8.1 — Schéma de câblage")
            self.racine.geometry("1400x850")
            self.racine.configure(bg=Couleurs.BG_APP)
            self.autonome = True
        else:
            self.racine = parent
            self.autonome = False

        self.code = code
        self.schema: Optional[SchemaCablage] = None
        self._creer_ui()
        self.charger_code(code)

    # ─────────────────────────────────────────────────────────────
    # UI
    # ─────────────────────────────────────────────────────────────

    def _creer_ui(self):
        conteneur = tk.Frame(self.racine, bg=Couleurs.BG_APP)
        conteneur.pack(fill="both", expand=True)

        # Panneau droit (d'abord, pour qu'il garde sa largeur)
        panel = tk.Frame(conteneur, bg=Couleurs.BG_PANEL, width=px(340))
        panel.pack(side="right", fill="y")
        panel.pack_propagate(False)
        self._creer_panneau(panel)

        # Zone schéma
        zone = tk.Frame(conteneur, bg=Couleurs.BG_EDITOR)
        zone.pack(side="left", fill="both", expand=True)

        header = tk.Frame(zone, bg=Couleurs.BG_EDITOR, height=px(36))
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(header, text="⚡ Schéma de câblage",
                 bg=Couleurs.BG_EDITOR, fg=Couleurs.TEXT_MAIN,
                 font=("Segoe UI", 10, "bold")
                 ).pack(side="left", padx=12, pady=8)
        self.label_titre = tk.Label(header, text="",
                                    bg=Couleurs.BG_EDITOR,
                                    fg=Couleurs.ACCENT,
                                    font=("Consolas", 9))
        self.label_titre.pack(side="right", padx=12)
        tk.Frame(zone, bg=Couleurs.BORDER, height=1).pack(fill="x")

        cadre = tk.Frame(zone, bg=Couleurs.BG_EDITOR)
        cadre.pack(fill="both", expand=True)
        self.canvas = Canevas(cadre, bg=Couleurs.PAPIER,
                                highlightthickness=0)
        sb_y = tk.Scrollbar(cadre, orient="vertical",
                            command=self.canvas.yview)
        sb_x = tk.Scrollbar(cadre, orient="horizontal",
                            command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=sb_y.set,
                              xscrollcommand=sb_x.set)
        sb_y.pack(side="right", fill="y")
        sb_x.pack(side="bottom", fill="x")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(
            -1 if e.delta > 0 else 1, "units"))
        self.canvas.bind("<Button-4>",
                         lambda e: self.canvas.yview_scroll(-1, "units"))
        self.canvas.bind("<Button-5>",
                         lambda e: self.canvas.yview_scroll(1, "units"))

    def _creer_panneau(self, panel):
        tk.Label(panel, text="☷ Nomenclature (BOM)",
                 bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MAIN,
                 font=("Segoe UI", 10, "bold"), anchor="w"
                 ).pack(fill="x", padx=14, pady=(12, 6))
        tk.Frame(panel, bg=Couleurs.BORDER, height=1).pack(fill="x")

        self.canvas_bom = Canevas(panel, bg=Couleurs.BG_PANEL,
                                    highlightthickness=0, height=300)
        self.canvas_bom.pack(fill="x", padx=6, pady=6)

        tk.Label(panel, text="⚠ VÉRIFICATIONS",
                 bg=Couleurs.BG_PANEL, fg="#f472b6",
                 font=("Segoe UI", 8, "bold"), anchor="w"
                 ).pack(fill="x", padx=14, pady=(8, 4))
        self.txt_avert = tk.Text(panel, bd=0, padx=10, pady=6, height=10,
                                 bg=Couleurs.BG_EDITOR,
                                 fg=Couleurs.TEXT_MAIN, wrap="word",
                                 font=("Segoe UI", 9))
        self.txt_avert.pack(fill="both", expand=True, padx=8)
        self.txt_avert.tag_config("err", foreground=Couleurs.DANGER)
        self.txt_avert.tag_config("warn", foreground=Couleurs.ACCENT)
        self.txt_avert.tag_config("info", foreground=Couleurs.INFO)
        self.txt_avert.tag_config("ok", foreground=Couleurs.SUCCESS)

        actions = tk.Frame(panel, bg=Couleurs.BG_PANEL)
        actions.pack(fill="x", padx=8, pady=8)
        for texte, cmd, fond in [
            ("⇩ Exporter le schéma (PostScript)", self.exporter_ps,
             Couleurs.PRIMARY),
            ("✎ Exporter la nomenclature (CSV)", self.exporter_bom,
             Couleurs.BG_PANEL_2),
            ("▦ Exporter la liste des connexions", self.exporter_netlist,
             Couleurs.BG_PANEL_2),
        ]:
            tk.Button(actions, text=texte, command=cmd, bg=fond,
                      fg="white", relief="flat", bd=0, pady=6,
                      font=("Segoe UI", 9), cursor="hand2"
                      ).pack(fill="x", pady=2)

    # ─────────────────────────────────────────────────────────────
    # API publique (utilisée par l'IDE)
    # ─────────────────────────────────────────────────────────────

    def charger_code(self, code: str):
        """Analyse le code et redessine tout."""
        self.code = code
        self.schema = analyser_cablage(code or "#cible PC\n")
        self.label_titre.config(
            text=f"{self.schema.titre} · {self.schema.tension:g} V")
        self._dessiner_schema()
        self._dessiner_bom()
        self._afficher_avertissements()

    # ─────────────────────────────────────────────────────────────
    # Primitives de dessin
    # ─────────────────────────────────────────────────────────────

    def _fil(self, x1, y1, x2, y2, couleur=None, largeur=2):
        self.canvas.create_line(x1, y1, x2, y2, width=largeur,
                                fill=couleur or Couleurs.TRAIT,
                                capstyle="round")

    def _point(self, x, y, couleur=None):
        self.canvas.create_oval(x - 3, y - 3, x + 3, y + 3,
                                fill=couleur or Couleurs.TRAIT, outline="")

    def _texte(self, x, y, t, couleur=None, taille=8, gras=False,
               ancre="center"):
        self.canvas.create_text(
            x, y, text=t, fill=couleur or Couleurs.TRAIT, anchor=ancre,
            font=("Segoe UI", taille, "bold" if gras else "normal"))

    def _masse(self, x, y):
        """Symbole masse : descente puis 3 traits dégressifs."""
        self._fil(x, y, x, y + 10)
        for i, demi in enumerate((9, 6, 3)):
            self._fil(x - demi, y + 10 + i * 4, x + demi, y + 10 + i * 4)

    def _alim(self, x, y, libelle):
        """Symbole alimentation : montée puis barre en T + libellé."""
        self._fil(x, y, x, y - 10, Couleurs.FIL_ALIM)
        self._fil(x - 9, y - 10, x + 9, y - 10, Couleurs.FIL_ALIM, 3)
        self._texte(x, y - 20, libelle, Couleurs.FIL_ALIM, 8, True)

    def _resistance_h(self, x, y, d, ohms, ref, couleur):
        """Résistance horizontale (sens d = ±1). Retourne l'extrémité x."""
        self._fil(x, y, x + d * 10, y, couleur)
        x1, x2 = sorted((x + d * 10, x + d * 54))
        self.canvas.create_rectangle(x1, y - 7, x2, y + 7,
                                     fill="#e9dcb8", outline=Couleurs.TRAIT)
        for i, (_, coul) in enumerate(bandes_resistance(ohms)):
            bx = x1 + 7 + i * 7 + (6 if i == 3 else 0)
            self.canvas.create_rectangle(bx, y - 7, bx + 4, y + 7,
                                         fill=coul, outline="")
        self._texte((x1 + x2) / 2, y - 15,
                    f"{ref} {formater_ohms(ohms)}", taille=7)
        self._fil(x + d * 54, y, x + d * 64, y, couleur)
        return x + d * 64

    def _resistance_v(self, x, y_bas, ohms, ref):
        """Résistance verticale montant depuis y_bas. Retourne y haut."""
        self._fil(x, y_bas, x, y_bas - 8, Couleurs.FIL_ALIM)
        self.canvas.create_rectangle(x - 7, y_bas - 50, x + 7, y_bas - 8,
                                     fill="#e9dcb8", outline=Couleurs.TRAIT)
        for i, (_, coul) in enumerate(bandes_resistance(ohms)):
            by = y_bas - 15 - i * 7 - (6 if i == 3 else 0)
            self.canvas.create_rectangle(x - 7, by - 4, x + 7, by,
                                         fill=coul, outline="")
        self._texte(x + 12, y_bas - 29, f"{ref}\n{formater_ohms(ohms)}",
                    taille=7, ancre="w")
        self._fil(x, y_bas - 50, x, y_bas - 58, Couleurs.FIL_ALIM)
        return y_bas - 58

    def _led_h(self, x, y, d, ref, couleur):
        """LED dans le sens du courant (anode côté puce)."""
        self._fil(x, y, x + d * 8, y, couleur)
        self.canvas.create_polygon(x + d * 8, y - 9, x + d * 8, y + 9,
                                   x + d * 24, y, fill="#fca5a5",
                                   outline=Couleurs.TRAIT)
        self._fil(x + d * 24, y - 9, x + d * 24, y + 9)
        for k in (0, 6):  # flèches d'émission
            self.canvas.create_line(
                x + d * (14 + k), y - 11, x + d * (20 + k), y - 19,
                arrow="last", arrowshape=(4, 5, 2), fill=Couleurs.FIL_SORTIE)
        self._texte(x + d * 16, y + 17, ref, taille=7)
        self._fil(x + d * 24, y, x + d * 34, y)
        return x + d * 34

    def _bouton_h(self, x, y, d, ref, couleur):
        """Bouton-poussoir normalement ouvert."""
        self._fil(x, y, x + d * 8, y, couleur)
        for cx in (x + d * 10, x + d * 36):
            self.canvas.create_oval(cx - 2, y - 2, cx + 2, y + 2,
                                    outline=Couleurs.TRAIT, width=2)
        self._fil(x + d * 8, y - 10, x + d * 38, y - 10)
        self._fil(x + d * 23, y - 10, x + d * 23, y - 18)
        self._fil(x + d * 17, y - 18, x + d * 29, y - 18)
        self._texte(x + d * 23, y + 12, ref, taille=7)
        self._fil(x + d * 38, y, x + d * 48, y)
        return x + d * 48

    def _condensateur_v(self, x, y_haut, ref, valeur):
        """Condensateur vertical entre y_haut et masse."""
        self._fil(x, y_haut, x, y_haut + 12)
        self._fil(x - 10, y_haut + 12, x + 10, y_haut + 12, largeur=3)
        self._fil(x - 10, y_haut + 18, x + 10, y_haut + 18, largeur=3)
        self._fil(x, y_haut + 18, x, y_haut + 28)
        self._texte(x + 14, y_haut + 15, f"{ref} {valeur}", taille=7,
                    ancre="w")
        self._masse(x, y_haut + 28)

    def _pot(self, x, y, d, ref, couleur):
        """Potentiomètre : curseur relié à la broche, extrémités alim/masse."""
        self._fil(x, y, x + d * 36, y, couleur)
        px = x + d * 50
        self.canvas.create_rectangle(px - 7, y - 25, px + 7, y + 25,
                                     fill="#e9dcb8", outline=Couleurs.TRAIT)
        self.canvas.create_line(x + d * 36, y, px - d * 8, y, arrow="last",
                                width=2, fill=couleur)
        self._fil(px, y - 25, px, y - 35, Couleurs.FIL_ALIM)
        self._alim(px, y - 35, f"{self._vlib()}")
        self._fil(px, y + 25, px, y + 32)
        self._masse(px, y + 32)
        self._texte(px + d * 14, y + 6, f"{ref}\n10 kΩ", taille=7,
                    ancre="w" if d > 0 else "e")

    def _etiquette_reseau(self, x, y, d, libelle, couleur):
        """Drapeau de réseau (relie sans fil deux points de même nom)."""
        x2 = x + d * 8
        w = 7 * len(libelle) + 10
        pts = [x2, y, x2 + d * 6, y - 8, x2 + d * w, y - 8,
               x2 + d * w, y + 8, x2 + d * 6, y + 8]
        self._fil(x, y, x2, y, couleur)
        self.canvas.create_polygon(pts, fill="white", outline=couleur,
                                   width=1.5)
        self._texte(x2 + d * (w / 2 + 3), y, libelle, couleur, 7, True)

    def _vlib(self):
        return "+5V" if self.schema.tension > 4 else "+3V3"

    # ─────────────────────────────────────────────────────────────
    # Schéma complet
    # ─────────────────────────────────────────────────────────────

    def _dessiner_schema(self):
        c = self.canvas
        c.delete("all")
        sch = self.schema

        if sch.cible == "PC":
            c.create_text(400, 200, text="⌨  Cible PC\n\nAucun câblage "
                          "physique : le programme s'exécute sur "
                          "l'ordinateur.", fill=Couleurs.TEXT_MUTED,
                          font=("Segoe UI", 12), justify="center")
            c.configure(scrollregion=(0, 0, 800, 400))
            return

        cx = 620
        y_puce = 230
        n = max(len(sch.gauche), len(sch.droite))
        hauteur_puce = n * PAS_BROCHE + 20
        largeur = LARGEUR_PUCE if sch.boitier == "dip" else 270
        x_g, x_d = cx - largeur / 2, cx + largeur / 2

        # ─── Circuits auxiliaires (bandeau du haut)
        self._dessiner_auxiliaires(40, 40)

        # ─── Puce
        c.create_rectangle(x_g, y_puce, x_d, y_puce + hauteur_puce,
                           fill="#eef2ff", outline=Couleurs.PUCE, width=2)
        if sch.boitier == "dip":
            c.create_arc(cx - 12, y_puce - 12, cx + 12, y_puce + 12,
                         start=180, extent=180, style="arc",
                         outline=Couleurs.PUCE, width=2)
        else:
            c.create_rectangle(cx - 40, y_puce + 6, cx + 40, y_puce + 30,
                               fill="#c7d2fe", outline="")
            self._texte(cx, y_puce + 18,
                        "USB" if self.schema.cible in PICO else "antenne",
                        Couleurs.PUCE, 7)
        self._texte(cx, y_puce + hauteur_puce / 2, sch.cible,
                    Couleurs.PUCE, 11, True)
        self._texte(cx, y_puce + hauteur_puce / 2 + 16,
                    f"{sch.tension:g} V", Couleurs.PUCE, 8)

        # ─── Broches (côté gauche puis droit)
        couleurs_role = {"afficheur": "#7c3aed",
                         "sortie": Couleurs.FIL_SORTIE,
                         "entree": Couleurs.FIL_ENTREE,
                         "adc": Couleurs.FIL_ADC}
        y_max = y_puce + hauteur_puce
        for cote, broches, d, x_bord in (("g", sch.gauche, -1, x_g),
                                         ("d", sch.droite, 1, x_d)):
            lignes = []
            for i, p in enumerate(broches):
                y = y_puce + 20 + i * PAS_BROCHE
                num, lib, role, io = p
                utilisee = next((b for b in sch.broches if b.physique == p),
                                None)
                coul = couleurs_role.get(utilisee.role) if utilisee else None
                # Plot de broche
                self._fil(x_bord, y, x_bord + d * 14, y,
                          coul or Couleurs.TEXT_MUTED, 2)
                if num != "":
                    self._texte(x_bord + d * 7, y - 7, str(num),
                                Couleurs.TEXT_MUTED, 6)
                self._texte(x_bord - d * 6, y, lib, coul or Couleurs.PUCE,
                            7, bool(utilisee),
                            "e" if d > 0 else "w")
                if utilisee:
                    lignes.append((y, utilisee))
                elif role in ("vdd", "vss", "mclr", "osc1", "osc2"):
                    libelle = {"vdd": self._vlib(), "vss": "GND",
                               "mclr": "MCLR", "osc1": "OSC1",
                               "osc2": "OSC2"}[role]
                    if role in ("osc1", "osc2") and not sch.quartz:
                        continue
                    self._etiquette_reseau(x_bord + d * 14, y, d, libelle,
                                           Couleurs.FIL_ALIM)

            # Répartition en lignes (« lanes ») sans croisement :
            # les broches hautes bifurquent plus loin de la puce.
            m = len(lignes)
            x_col = x_bord + d * (110 + m * 12)
            y_prec = -1e9
            for k, (y, b) in enumerate(lignes):
                y_ligne = max(y, y_prec + ECART_LIGNE)
                y_prec = y_ligne
                coul = couleurs_role[b.role]
                x_bif = x_bord + d * (24 + (m - 1 - k) * 12)
                self._fil(x_bord + d * 14, y, x_bif, y, coul)
                self._fil(x_bif, y, x_bif, y_ligne, coul)
                self._fil(x_bif, y_ligne, x_col, y_ligne, coul)
                self._texte((x_bif + x_col) / 2, y_ligne - 10, b.nom,
                            coul, 8, True)
                self._dessiner_ligne(x_col, y_ligne, d, b, coul)
                y_max = max(y_max, y_ligne + 60)

        # Légende
        y_leg = y_max + 30
        for i, (lib, coul) in enumerate((("sortie", Couleurs.FIL_SORTIE),
                                         ("entrée", Couleurs.FIL_ENTREE),
                                         ("analogique", Couleurs.FIL_ADC),
                                         ("alimentation",
                                          Couleurs.FIL_ALIM))):
            x = 60 + i * 130
            self._fil(x, y_leg, x + 26, y_leg, coul, 3)
            self._texte(x + 32, y_leg, lib, coul, 8, ancre="w")
        c.configure(scrollregion=(0, 0, 1240, y_leg + 40))

    def _dessiner_ligne(self, x, y, d, b: BrocheUtilisee, coul):
        """Composants d'une ligne selon le rôle de la broche."""
        sch = self.schema
        comp = {c.ref: c for c in sch.composants}
        if b.role == "afficheur":
            fin = x + d * 70
            self._fil(x, y, fin, y, coul)
            texte = " · ".join(b.composants)
            self._texte(fin + d * 4, y, texte, coul, 8, ancre="w" if d > 0
                        else "e")
            return
        if b.role == "sortie":
            r, led = b.composants
            x = self._resistance_h(x, y, d, comp[r].ohms, r, coul)
            x = self._led_h(x, y, d, led, coul)
            self._masse(x, y)
        elif b.role == "entree":
            r, sw = b.composants
            jx = x + d * 14                      # nœud pull-up
            self._fil(x, y, jx, y, coul)
            self._point(jx, y, coul)
            y_haut = self._resistance_v(jx, y, comp[r].ohms, r)
            self._alim(jx, y_haut, self._vlib())
            self._fil(jx, y, jx + d * 26, y, coul)
            x = self._bouton_h(jx + d * 26, y, d, sw, coul)
            self._masse(x, y)
        else:
            self._pot(x, y, d, b.composants[0], coul)

    def _dessiner_auxiliaires(self, x, y):
        """Découplage, reset MCLR et quartz dans des encadrés."""
        sch = self.schema
        comp_c = [c for c in sch.composants if c.type == "condensateur"]
        boites = []
        if comp_c:
            boites.append("decouplage")
        if sch.mclr:
            boites.append("mclr")
        if sch.quartz:
            boites.append("quartz")

        for boite in boites:
            larg = 250 if boite == "quartz" else 170
            self.canvas.create_rectangle(x, y, x + larg, y + 150,
                                         outline="#c4b5fd", dash=(4, 3))
            titre = {"decouplage": "Découplage", "mclr": "Reset (MCLR)",
                     "quartz": "Horloge"}[boite]
            self._texte(x + 8, y + 10, titre, Couleurs.PUCE, 8, True, "w")

            if boite == "decouplage":
                c = comp_c[0]
                self._alim(x + 60, y + 55, self._vlib())
                self._fil(x + 60, y + 55, x + 60, y + 70, Couleurs.FIL_ALIM)
                self._condensateur_v(x + 60, y + 70, c.ref, c.valeur)
                self._texte(x + 85, y + 135, c.note, Couleurs.TEXT_MUTED,
                            6, ancre="center")
            elif boite == "mclr":
                r = next(c for c in sch.composants
                         if "MCLR" in c.note)
                y_haut = self._resistance_v(x + 50, y + 125, r.ohms, r.ref)
                self._alim(x + 50, y_haut, self._vlib())
                self._fil(x + 50, y + 125, x + 90, y + 125, Couleurs.FIL_ALIM)
                self._etiquette_reseau(x + 90, y + 125, 1, "MCLR",
                                       Couleurs.FIL_ALIM)
            else:
                xq = next(c for c in sch.composants if c.type == "quartz")
                caps = [c for c in sch.composants if c.valeur == "22 pF"]
                ya = y + 60
                self._etiquette_reseau(x + 60, ya, -1, "OSC1",
                                       Couleurs.FIL_ALIM)
                self._etiquette_reseau(x + 190, ya, 1, "OSC2",
                                       Couleurs.FIL_ALIM)
                self._fil(x + 60, ya, x + 110, ya)
                self._fil(x + 140, ya, x + 190, ya)
                # symbole quartz : 2 plaques + boîtier
                self._fil(x + 110, ya - 10, x + 110, ya + 10, largeur=2)
                self._fil(x + 140, ya - 10, x + 140, ya + 10, largeur=2)
                self.canvas.create_rectangle(x + 115, ya - 12, x + 135,
                                             ya + 12, outline=Couleurs.TRAIT,
                                             width=2)
                self._texte(x + 125, ya - 22, f"{xq.ref} {xq.valeur[7:]}",
                            taille=7)
                for cx, cap in ((x + 80, caps[0]), (x + 170, caps[1])):
                    self._point(cx, ya)
                    self._condensateur_v(cx, ya, cap.ref, "")
                    self._texte(cx, ya + 58, "22 pF", taille=7)
            x += larg + 20

    # ─────────────────────────────────────────────────────────────
    # Nomenclature + avertissements
    # ─────────────────────────────────────────────────────────────

    def _dessiner_bom(self):
        cb = self.canvas_bom
        cb.delete("all")
        icones = {"resistance": "▭", "led": "✦", "bouton": "●",
                  "condensateur": "⊣⊢", "quartz": "◈", "pot": "◐"}
        y = 12
        cb.create_text(10, y, text="Qté  Composant", anchor="w",
                       fill=Couleurs.TEXT_MUTED, font=("Segoe UI", 8, "bold"))
        cb.create_text(320, y, text="Réf.", anchor="e",
                       fill=Couleurs.TEXT_MUTED, font=("Segoe UI", 8, "bold"))
        y += 20
        comps = {c.ref: c for c in self.schema.composants}
        for type_, valeur, qte, refs in self.schema.nomenclature():
            cb.create_text(14, y, text=f"{qte}×", anchor="w",
                           fill=Couleurs.ACCENT, font=("Consolas", 9, "bold"))
            cb.create_text(44, y, text=f"{icones.get(type_, '•')} {valeur}",
                           anchor="w", fill=Couleurs.TEXT_MAIN,
                           font=("Segoe UI", 9))
            cb.create_text(320, y, text=", ".join(refs), anchor="e",
                           fill=Couleurs.TEXT_DIM, font=("Consolas", 8))
            if type_ == "resistance":
                ohms = comps[refs[0]].ohms
                y += 17
                bx = 60
                cb.create_rectangle(bx, y - 6, bx + 60, y + 6,
                                    fill="#e9dcb8", outline="")
                noms = []
                for i, (nom, coul) in enumerate(bandes_resistance(ohms)):
                    xb = bx + 8 + i * 10 + (8 if i == 3 else 0)
                    cb.create_rectangle(xb, y - 6, xb + 5, y + 6,
                                        fill=coul, outline="")
                    noms.append(nom)
                cb.create_text(bx + 70, y, text=" · ".join(noms), anchor="w",
                               fill=Couleurs.TEXT_MUTED,
                               font=("Segoe UI", 7))
            y += 22
        cb.configure(height=max(60, y))

    def _afficher_avertissements(self):
        t = self.txt_avert
        t.config(state="normal")
        t.delete("1.0", "end")
        sch = self.schema
        if not sch.avertissements:
            t.insert("end", "✓ Aucun problème de câblage détecté.\n", "ok")
        icones = {"err": "✗", "warn": "⚠", "info": "ℹ"}
        for niveau, texte in sch.avertissements:
            t.insert("end", f"{icones[niveau]} {texte}\n\n", niveau)
        t.config(state="disabled")

    # ─────────────────────────────────────────────────────────────
    # Exports
    # ─────────────────────────────────────────────────────────────

    def exporter_ps(self):
        chemin = filedialog.asksaveasfilename(
            defaultextension=".ps", filetypes=[("PostScript", "*.ps")],
            title="Exporter le schéma")
        if not chemin:
            return
        x1, y1, x2, y2 = self.canvas.bbox("all") or (0, 0, 800, 600)
        self.canvas.postscript(file=chemin, colormode="color", x=x1, y=y1,
                               width=x2 - x1, height=y2 - y1,
                               pagewidth="27.7c")
        messagebox.showinfo("Export", f"Schéma exporté :\n{chemin}\n\n"
                            "(Ouvrable avec GSview, ou convertible en PDF "
                            "avec « ps2pdf ».)")

    def texte_bom_csv(self) -> str:
        lignes = ["Quantite;Composant;Valeur;References;Note"]
        notes = {c.ref: c.note for c in self.schema.composants}
        for type_, valeur, qte, refs in self.schema.nomenclature():
            lignes.append(f"{qte};{type_};{valeur};{' '.join(refs)};"
                          f"{notes[refs[0]]}")
        return "\n".join(lignes) + "\n"

    def texte_netlist(self) -> str:
        """Liste de connexions lisible (à suivre fil par fil)."""
        sch = self.schema
        v = self._vlib()
        out = [f"# Connexions — {sch.titre}", ""]
        for b in sch.broches:
            num, lib = b.physique[0], b.physique[1]
            broche = f"{lib}" + (f" (broche {num})" if num != "" else "")
            if b.role == "afficheur":
                out.append(f"{b.nom}: {broche} → " + ", ".join(b.composants))
                continue
            if b.role == "sortie":
                r, d = b.composants
                out.append(f"{b.nom}: {broche} → {r} → {d} anode, "
                           f"{d} cathode → GND")
            elif b.role == "entree":
                r, sw = b.composants
                out.append(f"{b.nom}: {broche} → {sw} → GND ; "
                           f"{broche} → {r} → {v}")
            else:
                out.append(f"{b.nom}: {broche} → curseur {b.composants[0]}"
                           f" ; extrémités → {v} et GND")
        for p in sch.gauche + sch.droite:
            if p[2] in ("vdd", "vss", "mclr") or \
                    (p[2] in ("osc1", "osc2") and sch.quartz):
                num = f" (broche {p[0]})" if p[0] != "" else ""
                cible = {"vdd": v, "vss": "GND", "mclr": "R pull-up → " + v,
                         "osc1": "quartz + 22 pF → GND",
                         "osc2": "quartz + 22 pF → GND"}[p[2]]
                out.append(f"{p[1]}{num} → {cible}")
        return "\n".join(out) + "\n"

    def _sauver_texte(self, contenu, ext, titre):
        chemin = filedialog.asksaveasfilename(
            defaultextension=ext, filetypes=[(titre, f"*{ext}")],
            title=titre)
        if chemin:
            with open(chemin, "w", encoding="utf-8") as f:
                f.write(contenu)
            messagebox.showinfo("Export", f"Fichier enregistré :\n{chemin}")

    def exporter_bom(self):
        self._sauver_texte(self.texte_bom_csv(), ".csv", "Nomenclature CSV")

    def exporter_netlist(self):
        self._sauver_texte(self.texte_netlist(), ".txt",
                           "Liste des connexions")

    def lancer(self):
        if self.autonome:
            self.racine.mainloop()


def main():
    import sys
    from pathlib import Path
    if len(sys.argv) > 1:
        code = Path(sys.argv[1]).read_text(encoding="utf-8")
    else:
        exemple = Path(__file__).parent / "exemples" / "clignotant_pic.fsp"
        code = exemple.read_text(encoding="utf-8") if exemple.exists() \
            else "#cible PIC16F84A\n"
    VueCablage(code=code).lancer()


if __name__ == "__main__":
    main()
