"""
Français'Script v8.1 — Assistant « Nouveau projet »
=====================================================

Fenêtre modale en 3 étapes :
  1. Famille     : PC / ESP32 / PIC (grandes cartes cliquables)
  2. Modèle      : carte précise + modèle de départ compatible
  3. Projet      : nom, dossier, aperçu du code, récapitulatif

Le bouton « Créer » écrit <dossier>/<nom>/<nom>.fsp (UTF-8) puis
appelle le callback on_cree(chemin) — l'IDE ouvre alors le fichier.

Les modèles de départ sont filtrés par les capacités réelles de la
cible (Cible.peut_faire) : on ne propose jamais un programme que le
compilateur refuserait.
"""
from __future__ import annotations

import re
import tkinter as tk
from tkinter import filedialog, messagebox
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from .noyau.cible import Famille, lister_cibles, obtenir_cible
from .echelle import Canevas, px, police_px


# ═════════════════════════════════════════════════════════════════════
# THÈME
# ═════════════════════════════════════════════════════════════════════

class Couleurs:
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
    SUCCESS = "#10b981"
    DANGER = "#ef4444"

    SYN_KW = "#c084fc"
    SYN_STR = "#fbbf24"
    SYN_NUM = "#34d399"
    SYN_COM = "#6b7280"
    SYN_DIR = "#f472b6"
    SYN_NATIVE = "#22d3ee"


FAMILLES_UI = [
    # code, icône, titre, description, exemples, couleur
    ("PC", "⌨", "PC", "Programmes et fenêtres sur ton ordinateur",
     "Python 3 · Tkinter · Designer", "#3b82f6"),
    ("ESP32", "≋", "ESP32", "Microcontrôleur WiFi / Bluetooth 3,3 V",
     "DevKit · C3 SuperMini · écran JC3248", "#10b981"),
    ("RP2", "◈", "Pico", "Raspberry Pi Pico : RP2040 / RP2350, 3,3 V", "Pico · Pico W / WH · Pico 2 · Pico 2 W", "#e11d48"),
    ("MICROBIT", "◉", "micro:bit",
     "BBC micro:bit : matrice LED, boutons, accéléromètre intégrés",
     "v1 · v2 (haut-parleur, micro)", "#7c3aed"),
    ("PIC", "▦", "PIC", "Microcontrôleurs Microchip 5 V en DIP",
     "16F84A · 16F628A · 16F877A · 12F629 / 675", "#f59e0b"),
    ("PICAXE", "▣", "PICAXE", "Puces M2 programmées en BASIC, 3 à 5 V",
     "08M2 · 14M2 · 18M2 · 20M2", "#0ea5e9"),
    ("LINUX", "▣", "Carte Linux", "Raspberry Pi, Orange Pi : Python et "
     "connecteur 40 broches", "Pi 400 · Pi 5 · Pi 4 · Orange Pi One", "#e879f9"),
]


def compilateur_disponible(cible) -> bool:
    """Vrai si un backend sait déjà compiler pour cette cible."""
    from .backends.backend_base import obtenir_backend
    try:
        return obtenir_backend(cible) is not None
    except Exception:
        return False


def cibles_de_famille(code: str):
    """Cibles réelles derrière une famille de l'interface."""
    if code == "PIC":
        return [c for c in lister_cibles()
                if c.famille in (Famille.PIC16, Famille.PIC12)]
    return [c for c in lister_cibles() if c.famille.name == code]


# broches par défaut pour le micro:bit : on n\'utilise pas de LED
# externe ici (la matrice interne fait le travail)


# ═════════════════════════════════════════════════════════════════════
# BROCHES PAR DÉFAUT (cohérentes avec vue_cablage)
# ═════════════════════════════════════════════════════════════════════

def broches_defaut(nom_cible: str) -> dict:
    """LED, bouton et entrée analogique par défaut selon la carte."""
    if nom_cible == "ESP32-DevKit":
        return {"led": 2, "bouton": 4, "adc": 34,
                "note": "GPIO2 = LED bleue intégrée"}
    if nom_cible == "ESP32-C3":
        return {"led": 8, "bouton": 9, "adc": 3,
                "note": "GPIO8 = LED intégrée, GPIO9 = bouton BOOT"}
    if nom_cible.startswith("ESP32"):
        return {"led": 5, "bouton": 6, "adc": 4,
                "note": "broches à adapter aux connecteurs de ta carte"}
    if nom_cible.startswith(("RP2040", "RP2350")):
        return {"led": "LED_CARTE", "bouton": 14, "adc": 26,
                "note": "LED_CARTE = LED soudée sur le Pico ; bouton sur "
                        "GP14 ; potentiomètre sur GP26 (ADC0)"}
    if nom_cible.startswith(("RaspberryPi", "OrangePi")):
        return {"led": 11, "bouton": 13, "adc": 0,
                "note": "numéros sur le connecteur 40 broches : LED (+ 330 "
                        "ohms) entre 11 et la masse (9), bouton entre 13 et "
                        "la masse (14)"}
    if nom_cible.startswith("PICAXE"):
        if nom_cible == "PICAXE-08M2":
            return {"led": '"C.1"', "bouton": '"C.3"', "adc": '"C.4"',
                    "note": "LED sur C.1, bouton sur C.3 (10 kΩ vers 0V), "
                            "potentiomètre sur C.4"}
        return {"led": '"B.1"', "bouton": '"C.1"' if nom_cible !=
                "PICAXE-14M2" else '"C.3"', "adc": '"B.2"',
                "note": "LED sur B.1, bouton avec 10 kΩ vers 0V, "
                        "potentiomètre sur B.2"}
    if nom_cible.startswith("PIC12"):
        return {"led": 2, "bouton": 3, "adc": 1,
                "note": "LED sur GP2, bouton sur GP3 (entrée seule, MCLR "
                        "alors désactivé)"}
    if nom_cible.startswith("microbit"):
        return {"led": 0, "bouton": 0, "adc": 0,
                "note": "matrice LED 5×5 et boutons A/B intégrés à la carte"}
    return {"led": 0, "bouton": 1, "adc": 0,
            "note": "LED sur RB0, bouton sur RB1"}


# ═════════════════════════════════════════════════════════════════════
# MODÈLES DE DÉPART
# ═════════════════════════════════════════════════════════════════════

@dataclass
class ModeleDepart:
    id: str
    icone: str
    titre: str
    description: str
    familles: tuple          # familles UI concernées
    natives: tuple = ()      # fonctions natives requises

    def compatible(self, cible) -> bool:
        if cible.famille in (Famille.PIC16, Famille.PIC12):
            fam = "PIC"
        elif cible.famille == Famille.MICROBIT:
            fam = "MICROBIT"
        else:
            fam = cible.famille.name
        return fam in self.familles and all(cible.peut_faire(n)
                                            for n in self.natives)


MODELES = [
    ModeleDepart("vide", "✎", "Programme vide",
                 "Juste la structure : au_demarrage()",
                 ("PC", "ESP32", "RP2", "PIC", "PICAXE", "LINUX")),
    ModeleDepart("bonjour", "✋", "Bonjour",
                 "Affiche un message au démarrage",
                 ("PC", "ESP32", "RP2", "PICAXE", "LINUX"), ("afficher",)),
    ModeleDepart("fenetre", "▢", "Fenêtre interactive",
                 "Une fenêtre avec un texte et un bouton",
                 ("PC", "LINUX"), ("creer_fenetre", "creer_bouton")),
    ModeleDepart("clignotant", "✦", "LED clignotante",
                 "Le « Hello world » de l'électronique",
                 ("ESP32", "RP2", "PIC", "PICAXE", "LINUX"),
                 ("configurer_pin", "basculer_pin")),
    ModeleDepart("bouton_led", "●", "Bouton + LED",
                 "La LED s'allume tant que le bouton est appuyé",
                 ("ESP32", "RP2", "PIC", "PICAXE", "LINUX"),
                 ("lire_pin", "allumer_pin")),
    ModeleDepart("ecran", "▣", "Écran tactile",
                 "Un bouton, un curseur et une jauge qui réagissent",
                 ("ESP32",), ("creer_ecran", "creer_jauge")),
    ModeleDepart("lecteur_adc", "◐", "Lecteur analogique",
                 "Lit un potentiomètre et affiche la valeur",
                 ("ESP32", "RP2", "PICAXE"), ("lire_adc", "afficher")),
    # ─── micro:bit ───────────────────────────────────────────
    ModeleDepart("mb_coeur", "♥", "Cœur qui bat",
                 "Un cœur s\'affiche puis clignote sur la matrice 5×5",
                 ("MICROBIT",), ("afficher_image", "matrice_effacer")),
    ModeleDepart("mb_boutons", "⊙", "Boutons A et B",
                 "A affiche un sourire, B affiche un triste",
                 ("MICROBIT",), ("bouton_appuye", "afficher_image")),
    ModeleDepart("mb_de", "⚀", "Dé électronique",
                 "Secoue la carte : elle affiche 1 à 6",
                 ("MICROBIT",), ("geste", "afficher_image")),
    ModeleDepart("mb_niveau", "↔", "Niveau à bulle",
                 "Une flèche pointe vers le bas selon l\'inclinaison",
                 ("MICROBIT",),
                 ("accelero_x", "accelero_y", "afficher_image")),
    # ─── afficheurs 7-segments et LCD ────────────────────────
    ModeleDepart("aff_tm1637", "❼", "Afficheur LED 4 chiffres",
                 "TM1637 : compteur qui monte de 0 à 9999",
                 ("ESP32", "RP2"),
                 ("creer_afficheur_tm1637", "afficher_nombre")),
    ModeleDepart("aff_lcd_i2c", "▤", "Écran LCD 16×2 (I2C)",
                 "Affiche du texte sur les deux lignes",
                 ("ESP32", "RP2"),
                 ("creer_lcd_i2c", "lcd_ecrire")),
]


def generer_code(modele_id: str, nom_cible: str, nom_projet: str) -> str:
    """Code Français'Script initial du projet."""
    cible = obtenir_cible(nom_cible)
    b = broches_defaut(nom_cible)
    entete = (f"# ═══════════════════════════════════════════\n"
              f"# {nom_projet}\n"
              f"# Cible : {cible.modele}\n"
              f"# ═══════════════════════════════════════════\n\n"
              f"#cible {nom_cible}\n")
    if cible.famille in (Famille.PIC16, Famille.PIC12):
        entete += f"#horloge {cible.ressources.frequence_hz}\n"
    entete += "\n"

    if modele_id == "vide":
        return entete + ("fonction au_demarrage()\n"
                         "    # Ton code ici\n"
                         "fin\n")

    if modele_id == "bonjour":
        return entete + ("fonction au_demarrage()\n"
                         f'    afficher("Bonjour depuis {nom_projet} !")\n'
                         "fin\n")

    if modele_id == "fenetre":
        return entete + (
            "fonction au_demarrage()\n"
            f'    creer_fenetre("{nom_projet}", 360, 180)\n'
            '    creer_etiquette("Clique sur le bouton :", 30, 30)\n'
            '    creer_bouton("Bonjour", au_clic_bonjour, 30, 70)\n'
            "fin\n\n"
            "fonction au_clic_bonjour()\n"
            '    afficher("Bouton cliqué !")\n'
            "fin\n")

    commentaire = f"# {b['note']}\n"
    if modele_id == "clignotant":
        return entete + commentaire + (
            f"LED = {b['led']}\n"
            "DELAI = 250\n\n"
            "fonction au_demarrage()\n"
            "    configurer_pin(LED, SORTIE)\n"
            "fin\n\n"
            "fonction au_toujours()\n"
            "    basculer_pin(LED)\n"
            "    attendre(DELAI)\n"
            "fin\n")

    if modele_id == "bouton_led":
        return entete + commentaire + (
            f"LED = {b['led']}\n"
            f"BOUTON = {b['bouton']}\n\n"
            "fonction au_demarrage()\n"
            "    configurer_pin(LED, SORTIE)\n"
            "    configurer_pin(BOUTON, ENTREE)\n"
            "fin\n\n"
            "fonction au_toujours()\n"
            + ("    # Bouton câblé vers +V, 10 kΩ vers 0V :\n"
               "    # appuyé = 1, relâché = 0\n"
               "    si lire_pin(BOUTON) == 1 alors\n"
               if cible.famille == Famille.PICAXE else
               "    # Bouton câblé vers la masse avec pull-up :\n"
               "    # appuyé = 0, relâché = 1\n"
               "    si lire_pin(BOUTON) == 0 alors\n") +
            "        allumer_pin(LED)\n"
            "    sinon\n"
            "        eteindre_pin(LED)\n"
            "    fin\n"
            "fin\n")

    if modele_id == "ecran":
        return entete + (
            "# F6 : aperçu sur le PC  ·  F9 : envoi sur la carte\n\n"
            "fonction au_demarrage()\n"
            '    creer_ecran("#101018")\n'
            f'    creer_etiquette("{nom_projet}", 20, 20, 16)\n'
            "    jauge = creer_jauge(0, 100, 50, 90, 70, 140)\n"
            "    curseur = creer_slider(0, 100, 50, 30, 250, 260, "
            "au_curseur)\n"
            "    appuis = 0\n"
            '    info = creer_etiquette("Appuis : 0", 30, 310)\n'
            '    creer_bouton("Appuie", au_bouton, 30, 350, 260, 56)\n'
            "fin\n\n"
            "fonction au_curseur()\n"
            "    changer_valeur(jauge, lire_valeur(curseur))\n"
            "fin\n\n"
            "fonction au_bouton()\n"
            "    appuis = appuis + 1\n"
            '    changer_texte(info, "Appuis : " + appuis)\n'
            "fin\n")

    if modele_id == "lecteur_adc":
        return entete + (
            (f"# Potentiomètre 10 kΩ, curseur sur {b['adc']}\n"
             if cible.famille == Famille.PICAXE else
             f"# Potentiomètre 10 kΩ, curseur sur GPIO{b['adc']}\n") +
            f"POT = {b['adc']}\n\n"
            "fonction au_demarrage()\n"
            '    afficher("Lecture du potentiomètre…")\n'
            "fin\n\n"
            "fonction au_toujours()\n"
            "    valeur = lire_adc(POT)\n"
            '    afficher("Valeur : " + valeur)\n'
            "    attendre(500)\n"
            "fin\n")

    # ─── micro:bit ───────────────────────────────────────────
    if modele_id == "mb_coeur":
        return entete + (
            "# La matrice LED 5×5 du micro:bit\n\n"
            "fonction au_demarrage()\n"
            '    afficher_image("coeur")\n'
            "    attendre(500)\n"
            "fin\n\n"
            "fonction au_toujours()\n"
            '    afficher_image("coeur")\n'
            "    attendre(500)\n"
            '    afficher_image("coeur_petit")\n'
            "    attendre(500)\n"
            "fin\n")

    if modele_id == "mb_boutons":
        return entete + (
            "# Boutons A et B intégrés au micro:bit\n\n"
            "fonction au_toujours()\n"
            '    si bouton_appuye("A") alors\n'
            '        afficher_image("content")\n'
            "    sinon\n"
            '        si bouton_appuye("B") alors\n'
            '            afficher_image("triste")\n'
            "        sinon\n"
            "            matrice_effacer()\n"
            "        fin\n"
            "    fin\n"
            "    attendre(50)\n"
            "fin\n")

    if modele_id == "mb_de":
        return entete + (
            "# Secoue la carte, elle affiche un chiffre au hasard\n\n"
            "fonction au_toujours()\n"
            '    si geste("shake") alors\n'
            "        n = aleatoire(1, 6)\n"
            '        si n == 1 alors afficher_texte("1") fin\n'
            '        si n == 2 alors afficher_texte("2") fin\n'
            '        si n == 3 alors afficher_texte("3") fin\n'
            '        si n == 4 alors afficher_texte("4") fin\n'
            '        si n == 5 alors afficher_texte("5") fin\n'
            '        si n == 6 alors afficher_texte("6") fin\n'
            "        attendre(1000)\n"
            "    fin\n"
            "    attendre(50)\n"
            "fin\n")

    if modele_id == "mb_niveau":
        return entete + (
            "# Niveau à bulle : une flèche pointe vers le bas\n"
            "SEUIL = 200\n\n"
            "fonction au_toujours()\n"
            "    x = accelero_x()\n"
            "    y = accelero_y()\n"
            "    si x > SEUIL alors\n"
            '        afficher_image("fleche_droite")\n'
            "    sinon\n"
            "        si x < 0 - SEUIL alors\n"
            '            afficher_image("fleche_gauche")\n'
            "        sinon\n"
            "            si y > SEUIL alors\n"
            '                afficher_image("fleche_bas")\n'
            "            sinon\n"
            "                si y < 0 - SEUIL alors\n"
            '                    afficher_image("fleche_haut")\n'
            "                sinon\n"
            '                    afficher_image("content")\n'
            "                fin\n"
            "            fin\n"
            "        fin\n"
            "    fin\n"
            "    attendre(100)\n"
            "fin\n")

    # ─── Afficheurs LED et LCD ───────────────────────────────
    if modele_id == "aff_tm1637":
        return entete + (
            "# Afficheur LED 4 chiffres TM1637 (2 fils)\n"
            "# Câblage : CLK → GPIO 18, DIO → GPIO 19,\n"
            "#           VCC → 3,3 V, GND → GND\n"
            "CLK = 18\n"
            "DIO = 19\n\n"
            "fonction au_demarrage()\n"
            "    afficheur = creer_afficheur_tm1637(CLK, DIO)\n"
            '    afficher_texte(afficheur, "GO")\n'
            "    attendre(1000)\n"
            "    n = 0\n"
            "    tantque vrai faire\n"
            "        afficher_nombre(afficheur, n)\n"
            "        n = n + 1\n"
            "        si n > 9999 alors n = 0 fin\n"
            "        attendre(100)\n"
            "    fin\n"
            "fin\n")

    if modele_id == "aff_lcd_i2c":
        return entete + (
            "# Écran LCD 16×2 via adaptateur I2C PCF8574\n"
            "# Câblage : SDA → GPIO 21, SCL → GPIO 22,\n"
            "#           VCC → 5 V, GND → GND\n"
            "# Adresse habituelle : 0x27 (parfois 0x3F)\n\n"
            "fonction au_demarrage()\n"
            "    ecran = creer_lcd_i2c(0x27, 16, 2)\n"
            '    lcd_ecrire(ecran, 0, 0, "Français Script")\n'
            '    lcd_ecrire(ecran, 1, 0, "Bonjour !")\n'
            "fin\n")

    raise ValueError(f"Modèle de départ inconnu : {modele_id}")


def _dossier_projets() -> Path:
    from .chemins import dossier_utilisateur
    return dossier_utilisateur()


def nom_valide(nom: str) -> Optional[str]:
    """None si le nom convient, sinon le message d'erreur."""
    if not nom.strip():
        return "Donne un nom à ton projet."
    if not re.fullmatch(r"[\w\-]+", nom, re.UNICODE):
        return "Lettres, chiffres, « - » et « _ » uniquement (pas d'espace)."
    if len(nom) > 40:
        return "40 caractères maximum."
    return None


# ═════════════════════════════════════════════════════════════════════
# FENÊTRE ASSISTANT
# ═════════════════════════════════════════════════════════════════════

class WizardNouveauProjet:
    """Assistant modal en 3 étapes."""

    ETAPES = ["Famille", "Modèle", "Projet"]

    def __init__(self, parent=None,
                 on_cree: Optional[Callable[[Path], None]] = None,
                 dossier_defaut: Optional[Path] = None):
        if parent is None:
            self.fen = tk.Tk()
            self.autonome = True
        else:
            self.fen = tk.Toplevel(parent)
            self.fen.transient(parent)
            self.autonome = False
        self.fen.title("Nouveau projet — Français'Script")
        larg = min(px(1000), self.fen.winfo_screenwidth() - 40)
        haut = min(px(660), self.fen.winfo_screenheight() - 80)
        self.fen.geometry(f"{larg}x{haut}")
        self.fen.configure(bg=Couleurs.BG_APP)
        self.fen.resizable(False, False)

        self.on_cree = on_cree
        self.chemin_cree: Optional[Path] = None

        # Choix de l'utilisateur
        self.etape = 0
        self.famille = "PC"
        self.cible = "PC"
        self.modele = "bonjour"
        self.var_nom = tk.StringVar(value="mon_projet")
        self.var_dossier = tk.StringVar(
            value=str(dossier_defaut or _dossier_projets()))
        self.var_sous_dossier = tk.BooleanVar(value=True)
        self._nom_modifie = False

        self._creer_squelette()
        self._afficher_etape()

        if not self.autonome:
            self.fen.grab_set()
        self.fen.bind("<Escape>", lambda e: self.annuler())
        self.fen.bind("<Return>", lambda e: self.suivant())

    # ─────────────────────────────────────────────────────────────
    # Squelette : en-tête + stepper, corps, pied
    # ─────────────────────────────────────────────────────────────

    def _creer_squelette(self):
        entete = tk.Frame(self.fen, bg=Couleurs.BG_PANEL, height=px(110))
        entete.pack(fill="x")
        entete.pack_propagate(False)
        tk.Label(entete, text="➤  Nouveau projet",
                 bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MAIN,
                 font=("Segoe UI", 15, "bold")
                 ).pack(anchor="w", padx=24, pady=(14, 4))
        self.stepper = Canevas(entete, bg=Couleurs.BG_PANEL, height=46,
                                 highlightthickness=0)
        self.stepper.pack(fill="x", padx=24)

        self.corps = tk.Frame(self.fen, bg=Couleurs.BG_APP)
        self.corps.pack(fill="both", expand=True, padx=24, pady=16)

        pied = tk.Frame(self.fen, bg=Couleurs.BG_PANEL, height=px(60))
        pied.pack(fill="x", side="bottom")
        pied.pack_propagate(False)
        style = dict(relief="flat", bd=0, padx=18, pady=7,
                     font=("Segoe UI", 10), cursor="hand2")
        tk.Button(pied, text="Annuler", command=self.annuler,
                  bg=Couleurs.BG_PANEL_2, fg=Couleurs.TEXT_DIM, **style
                  ).pack(side="left", padx=24, pady=12)
        self.btn_suivant = tk.Button(pied, text="Suivant  →",
                                     command=self.suivant,
                                     bg=Couleurs.PRIMARY_DARK, fg="white",
                                     **style)
        self.btn_suivant.pack(side="right", padx=24, pady=12)
        self.btn_retour = tk.Button(pied, text="←  Retour",
                                    command=self.retour,
                                    bg=Couleurs.BG_PANEL_2,
                                    fg=Couleurs.TEXT_MAIN, **style)
        self.btn_retour.pack(side="right", pady=12)

    def _dessiner_stepper(self):
        c = self.stepper
        c.delete("all")
        c.update_idletasks()
        largeur = max(c.largeur_logique(), 850)
        pas = (largeur - 120) / (len(self.ETAPES) - 1)
        for i, nom in enumerate(self.ETAPES):
            x = 60 + i * pas
            if i < len(self.ETAPES) - 1:
                c.create_line(x + 16, 16, x + pas - 16, 16, width=3,
                              fill=Couleurs.PRIMARY if i < self.etape
                              else Couleurs.BORDER)
            fait, actif = i < self.etape, i == self.etape
            fond = (Couleurs.SUCCESS if fait else
                    Couleurs.PRIMARY_DARK if actif else Couleurs.BG_PANEL_2)
            c.create_oval(x - 14, 2, x + 14, 30, fill=fond,
                          outline=Couleurs.PRIMARY if actif else "")
            c.create_text(x, 16, text="✓" if fait else str(i + 1),
                          fill="white", font=("Segoe UI", 10, "bold"))
            c.create_text(x, 40, text=nom,
                          fill=Couleurs.TEXT_MAIN if actif or fait
                          else Couleurs.TEXT_MUTED,
                          font=("Segoe UI", 9, "bold" if actif else "normal"))

    def _afficher_etape(self):
        for w in self.corps.winfo_children():
            w.destroy()
        [self._etape_famille, self._etape_modele,
         self._etape_projet][self.etape]()
        self._dessiner_stepper()
        self.btn_retour.config(state="normal" if self.etape else "disabled")
        dernier = self.etape == len(self.ETAPES) - 1
        self.btn_suivant.config(
            text="✓  Créer le projet" if dernier else "Suivant  →",
            bg=Couleurs.SUCCESS if dernier else Couleurs.PRIMARY_DARK)

    # ─────────────────────────────────────────────────────────────
    # Étape 1 : famille
    # ─────────────────────────────────────────────────────────────

    def _etape_famille(self):
        tk.Label(self.corps, text="Sur quoi va tourner ton programme ?",
                 bg=Couleurs.BG_APP, fg=Couleurs.TEXT_MAIN,
                 font=("Segoe UI", 12, "bold")).pack(anchor="w",
                                                    pady=(0, 14))
        rangee = tk.Frame(self.corps, bg=Couleurs.BG_APP)
        rangee.pack(fill="both", expand=True)
        for i, (code, icone, titre, desc, ex, coul) in enumerate(FAMILLES_UI):
            choisie = code == self.famille
            carte = tk.Frame(rangee, bg=Couleurs.BG_PANEL, cursor="hand2",
                             highlightthickness=3,
                             highlightbackground=coul if choisie
                             else Couleurs.BORDER)
            carte.grid(row=i // 4, column=i % 4, sticky="nsew", padx=6,
                       pady=6)
            rangee.columnconfigure(i % 4, weight=1, uniform="familles")
            elements = [
                tk.Label(carte, text=icone, font=("Segoe UI", 38),
                         bg=Couleurs.BG_PANEL, fg=coul),
                tk.Label(carte, text=titre, font=("Segoe UI", 16, "bold"),
                         bg=Couleurs.BG_PANEL, fg=coul),
                tk.Label(carte, text=desc, font=("Segoe UI", 9),
                         bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MAIN,
                         wraplength=px(170), justify="center"),
                tk.Label(carte, text=ex, font=("Segoe UI", 8),
                         bg=Couleurs.BG_PANEL, fg=Couleurs.TEXT_MUTED,
                         wraplength=px(170), justify="center"),
                tk.Label(carte, text=f"{len(cibles_de_famille(code))} "
                         "modèle(s)", font=("Consolas", 8),
                         bg=Couleurs.BG_PANEL_2, fg=coul, padx=8, pady=2),
            ]
            pads = [(18, 2), (0, 6), (0, 4), (0, 8), (0, 16)]
            for el, pad in zip(elements, pads):
                el.pack(pady=pad)
            for w in [carte] + elements:
                w.bind("<Button-1>", lambda e, c=code: self._choisir_famille(c))
                w.bind("<Double-Button-1>",
                       lambda e, c=code: (self._choisir_famille(c),
                                          self.suivant()))

    def _choisir_famille(self, code):
        if code != self.famille:
            self.famille = code
            self.cible = cibles_de_famille(code)[0].nom
            compatibles = self._modeles_compatibles()
            self.modele = compatibles[1].id if len(compatibles) > 1 \
                else compatibles[0].id
        self._afficher_etape()

    # ─────────────────────────────────────────────────────────────
    # Étape 2 : modèle de carte + modèle de départ
    # ─────────────────────────────────────────────────────────────

    def _modeles_compatibles(self):
        cible = obtenir_cible(self.cible)
        return [m for m in MODELES if m.compatible(cible)]

    def _etape_modele(self):
        coul = next(f[5] for f in FAMILLES_UI if f[0] == self.famille)
        grille = tk.Frame(self.corps, bg=Couleurs.BG_APP)
        grille.pack(fill="both", expand=True)
        grille.columnconfigure(0, weight=1, uniform="c")
        grille.columnconfigure(1, weight=1, uniform="c")

        # Colonne gauche : cartes
        gauche = tk.Frame(grille, bg=Couleurs.BG_APP)
        gauche.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        tk.Label(gauche, text="Quelle carte exactement ?",
                 bg=Couleurs.BG_APP, fg=Couleurs.TEXT_MAIN,
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 8))
        for c in cibles_de_famille(self.famille):
            r = c.ressources
            actif = c.nom == self.cible
            ligne = tk.Frame(gauche, cursor="hand2",
                             bg=Couleurs.BG_HOVER if actif
                             else Couleurs.BG_PANEL)
            ligne.pack(fill="x", pady=2)
            fond = ligne["bg"]
            puce = tk.Label(ligne, text="●" if actif else "○", bg=fond,
                            fg=coul, font=("Segoe UI", 12))
            puce.pack(side="left", padx=(10, 6), pady=6)
            txt = tk.Frame(ligne, bg=fond)
            txt.pack(side="left", fill="x", expand=True, pady=4)
            tk.Label(txt, text=c.nom, bg=fond, fg=Couleurs.TEXT_MAIN,
                     font=("Segoe UI", 10, "bold"), anchor="w").pack(fill="x")
            flash = (f"{r.flash_ko():g} Ko" if r.flash_ko() < 1024
                     else f"{r.flash_ko() / 1024:g} Mo")
            specs = (f"{r.frequence_hz / 1e6:g} MHz · {flash} flash · "
                     f"{r.pins_io} E/S") if c.famille != Famille.PC \
                else c.modele
            tk.Label(txt, text=specs, bg=fond, fg=Couleurs.TEXT_MUTED,
                     font=("Segoe UI", 8), anchor="w").pack(fill="x")
            if not compilateur_disponible(c):
                tk.Label(txt, text="⏳ cœur baseline : compilation pas "
                         "encore gérée — écriture et schéma possibles", bg=fond,
                         fg="#f59e0b", font=("Segoe UI", 8),
                         anchor="w").pack(fill="x")
            for w in (ligne, puce, txt, *txt.winfo_children()):
                w.bind("<Button-1>", lambda e, n=c.nom: self._choisir_cible(n))

        # Colonne droite : modèles de départ
        droite = tk.Frame(grille, bg=Couleurs.BG_APP)
        droite.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        tk.Label(droite, text="Pour commencer…",
                 bg=Couleurs.BG_APP, fg=Couleurs.TEXT_MAIN,
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 8))
        for m in self._modeles_compatibles():
            actif = m.id == self.modele
            carte = tk.Frame(droite, cursor="hand2", bg=Couleurs.BG_PANEL,
                             highlightthickness=2,
                             highlightbackground=Couleurs.PRIMARY if actif
                             else Couleurs.BG_PANEL)
            carte.pack(fill="x", pady=3)
            ic = tk.Label(carte, text=m.icone, bg=Couleurs.BG_PANEL,
                          font=("Segoe UI", 18))
            ic.pack(side="left", padx=10, pady=6)
            txt = tk.Frame(carte, bg=Couleurs.BG_PANEL)
            txt.pack(side="left", fill="x", expand=True)
            tk.Label(txt, text=m.titre, bg=Couleurs.BG_PANEL,
                     fg=Couleurs.PRIMARY if actif else Couleurs.TEXT_MAIN,
                     font=("Segoe UI", 10, "bold"), anchor="w").pack(fill="x")
            tk.Label(txt, text=m.description, bg=Couleurs.BG_PANEL,
                     fg=Couleurs.TEXT_MUTED, font=("Segoe UI", 8),
                     anchor="w").pack(fill="x")
            for w in (carte, ic, txt, *txt.winfo_children()):
                w.bind("<Button-1>", lambda e, i=m.id: self._choisir_modele(i))

        note = broches_defaut(self.cible)["note"] \
            if self.famille != "PC" else ""
        if note:
            tk.Label(droite, text=f"▸ {note}", bg=Couleurs.BG_APP,
                     fg=Couleurs.TEXT_DIM, font=("Segoe UI", 8),
                     wraplength=px(380), justify="left"
                     ).pack(anchor="w", pady=(10, 0))

    def _choisir_cible(self, nom):
        self.cible = nom
        if self.modele not in [m.id for m in self._modeles_compatibles()]:
            self.modele = "vide"
        self._afficher_etape()

    def _choisir_modele(self, modele_id):
        self.modele = modele_id
        if not self._nom_modifie:
            self.var_nom.set(modele_id if modele_id != "vide"
                             else "mon_projet")
        self._afficher_etape()

    # ─────────────────────────────────────────────────────────────
    # Étape 3 : nom, dossier, aperçu
    # ─────────────────────────────────────────────────────────────

    def _etape_projet(self):
        haut = tk.Frame(self.corps, bg=Couleurs.BG_APP)
        haut.pack(fill="x")
        haut.columnconfigure(1, weight=1)
        champ = dict(bg=Couleurs.BG_EDITOR, fg=Couleurs.TEXT_MAIN,
                     insertbackground=Couleurs.PRIMARY, relief="flat",
                     font=("Consolas", 10), highlightthickness=1,
                     highlightbackground=Couleurs.BORDER,
                     highlightcolor=Couleurs.PRIMARY)
        etiq = dict(bg=Couleurs.BG_APP, fg=Couleurs.TEXT_DIM,
                    font=("Segoe UI", 9), anchor="w")

        tk.Label(haut, text="Nom du projet", **etiq).grid(
            row=0, column=0, sticky="w", pady=4)
        e_nom = tk.Entry(haut, textvariable=self.var_nom, **champ)
        e_nom.grid(row=0, column=1, columnspan=2, sticky="ew", pady=4,
                   ipady=4)
        e_nom.bind("<KeyRelease>", lambda e: self._maj_apercu(True))
        e_nom.focus_set()
        e_nom.icursor("end")

        tk.Label(haut, text="Dossier", **etiq).grid(row=1, column=0,
                                                    sticky="w", pady=4)
        e_dos = tk.Entry(haut, textvariable=self.var_dossier, **champ)
        e_dos.grid(row=1, column=1, sticky="ew", pady=4, ipady=4)
        e_dos.bind("<KeyRelease>", lambda e: self._maj_apercu())
        tk.Button(haut, text="☰ Parcourir…", command=self._parcourir,
                  bg=Couleurs.BG_PANEL_2, fg=Couleurs.TEXT_MAIN,
                  relief="flat", bd=0, padx=10, cursor="hand2"
                  ).grid(row=1, column=2, padx=(6, 0), sticky="ns", pady=4)

        tk.Checkbutton(haut, text="Créer un sous-dossier au nom du projet "
                       "(recommandé : les .asm/.hex compilés y seront rangés)",
                       variable=self.var_sous_dossier,
                       command=self._maj_apercu, bg=Couleurs.BG_APP,
                       fg=Couleurs.TEXT_DIM, selectcolor=Couleurs.BG_EDITOR,
                       activebackground=Couleurs.BG_APP,
                       activeforeground=Couleurs.TEXT_MAIN,
                       font=("Segoe UI", 8)
                       ).grid(row=2, column=1, columnspan=2, sticky="w")

        self.lbl_erreur = tk.Label(haut, text="", bg=Couleurs.BG_APP,
                                   fg=Couleurs.DANGER, font=("Segoe UI", 9))
        self.lbl_erreur.grid(row=3, column=1, columnspan=2, sticky="w")

        self.lbl_recap = tk.Label(self.corps, text="", bg=Couleurs.BG_PANEL,
                                  fg=Couleurs.TEXT_MAIN, anchor="w",
                                  justify="left", font=("Segoe UI", 9),
                                  padx=12, pady=8)
        self.lbl_recap.pack(fill="x", pady=(6, 8))

        self.apercu = tk.Text(self.corps, height=12, bd=0, padx=12, pady=8,
                              bg=Couleurs.BG_EDITOR, fg=Couleurs.TEXT_MAIN,
                              font=("Consolas", 9))
        self.apercu.pack(fill="both", expand=True)
        for tag, coul in (("kw", Couleurs.SYN_KW), ("str", Couleurs.SYN_STR),
                          ("num", Couleurs.SYN_NUM), ("com", Couleurs.SYN_COM),
                          ("dir", Couleurs.SYN_DIR),
                          ("nat", Couleurs.SYN_NATIVE)):
            self.apercu.tag_config(tag, foreground=coul)
        self._maj_apercu()

    def _chemin_final(self) -> Path:
        nom = self.var_nom.get().strip()
        base = Path(self.var_dossier.get().strip() or ".").expanduser()
        if self.var_sous_dossier.get():
            base = base / nom
        return base / f"{nom}.fsp"

    def _maj_apercu(self, nom_tape=False):
        if nom_tape:
            self._nom_modifie = True
        nom = self.var_nom.get().strip()
        err = nom_valide(nom)
        self.lbl_erreur.config(text=f"✗ {err}" if err else "")
        code = generer_code(self.modele, self.cible, nom or "mon_projet")
        m = next(x for x in MODELES if x.id == self.modele)
        self.lbl_recap.config(text=(
            f"◎ {obtenir_cible(self.cible).modele}\n"
            f"{m.icone} {m.titre}   ·   {len(code.splitlines())} lignes\n"
            f"⬇ {self._chemin_final() if not err else '—'}"))

        a = self.apercu
        a.config(state="normal")
        a.delete("1.0", "end")
        a.insert("1.0", code)
        motifs = [("com", r"#(?!cible|horloge).*$"),
                  ("dir", r"#(cible|horloge)\b"),
                  ("str", r'"[^"]*"'), ("num", r"\b\d+\b"),
                  ("kw", r"\b(fonction|fin|si|alors|sinon|tantque|faire|"
                         r"pour|de|à|vrai|faux)\b"),
                  ("nat", r"\b(afficher|attendre|configurer_pin|allumer_pin|"
                          r"eteindre_pin|basculer_pin|lire_pin|lire_adc|"
                          r"creer_\w+)\b")]
        for num, ligne in enumerate(code.splitlines(), 1):
            for tag, motif in motifs:
                for mm in re.finditer(motif, ligne):
                    a.tag_add(tag, f"{num}.{mm.start()}", f"{num}.{mm.end()}")
        a.config(state="disabled")

    def _parcourir(self):
        d = filedialog.askdirectory(parent=self.fen,
                                    initialdir=self.var_dossier.get(),
                                    title="Dossier des projets")
        if d:
            self.var_dossier.set(d)
            self._maj_apercu()

    # ─────────────────────────────────────────────────────────────
    # Navigation
    # ─────────────────────────────────────────────────────────────

    def suivant(self):
        if self.etape < len(self.ETAPES) - 1:
            self.etape += 1
            self._afficher_etape()
        else:
            self.creer()

    def retour(self):
        if self.etape > 0:
            self.etape -= 1
            self._afficher_etape()

    def annuler(self):
        self.fen.destroy()

    def creer(self) -> Optional[Path]:
        nom = self.var_nom.get().strip()
        err = nom_valide(nom)
        if err:
            self.lbl_erreur.config(text=f"✗ {err}")
            return None
        chemin = self._chemin_final()
        if chemin.exists() and not messagebox.askyesno(
                "Fichier existant",
                f"{chemin.name} existe déjà dans ce dossier.\n"
                "Le remplacer ?", parent=self.fen):
            return None
        try:
            chemin.parent.mkdir(parents=True, exist_ok=True)
            chemin.write_text(generer_code(self.modele, self.cible, nom),
                              encoding="utf-8")
        except OSError as e:
            messagebox.showerror("Création impossible", str(e),
                                 parent=self.fen)
            return None
        self.chemin_cree = chemin
        self.fen.destroy()
        if self.on_cree:
            self.on_cree(chemin)
        return chemin

    def lancer(self) -> Optional[Path]:
        """Mode autonome : bloque jusqu'à la fermeture."""
        if self.autonome:
            self.fen.mainloop()
        else:
            self.fen.wait_window()
        return self.chemin_cree


def main():
    chemin = WizardNouveauProjet(
        on_cree=lambda p: print(f"✓ Projet créé : {p}")).lancer()
    if chemin is None:
        print("Création annulée.")


if __name__ == "__main__":
    main()
