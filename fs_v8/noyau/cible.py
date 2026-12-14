"""
Français'Script v8 — Catalogue des cibles
==========================================

Définit toutes les cibles supportées (PC, ESP32, PIC) avec leurs
capacités (ressources, fonctions natives disponibles, widgets).

C'est LA source unique de vérité sur "qu'est-ce qui marche où".
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Famille(Enum):
    """Famille technologique d'une cible."""
    PC = "pc"
    ESP32 = "esp32"
    RP2 = "rp2"           # Raspberry Pi Pico (RP2040 / RP2350), MicroPython
    PIC16 = "pic16"
    PIC12 = "pic12"
    MICROBIT = "microbit"  # BBC micro:bit v2 (nRF52833), MicroPython
    PICAXE = "picaxe"      # puces PICAXE M2 (BASIC)
    LINUX = "linux"        # cartes Linux à connecteur 40 broches (Python)


@dataclass
class Ressources:
    """Ressources matérielles d'une cible."""
    flash_octets: int  # taille programme
    ram_octets: int  # mémoire vive
    pins_io: int  # broches utilisables
    frequence_hz: int  # horloge par défaut

    def flash_ko(self) -> float:
        return self.flash_octets / 1024

    def ram_ko(self) -> float:
        return self.ram_octets / 1024


@dataclass
class Capacites:
    """Fonctionnalités logicielles supportées par la cible."""

    # Types de base
    entiers_bits: int = 8  # taille max des entiers (8, 16, 32, 64)
    supports_decimaux: bool = False
    supports_texte: bool = False
    supports_listes: bool = False
    supports_dictionnaires: bool = False

    # Structures de contrôle
    supports_recursion: bool = False
    profondeur_pile_max: int = 8  # pour PIC

    # Interactions matérielles
    supports_gpio: bool = False
    supports_adc: bool = False
    supports_pwm: bool = False
    supports_uart: bool = False
    supports_i2c: bool = False
    supports_spi: bool = False
    supports_interruptions: bool = False
    supports_eeprom_interne: bool = False

    # Sans-fil
    supports_wifi: bool = False
    supports_bluetooth: bool = False
    supports_osc: bool = False

    # Interface utilisateur
    supports_ui_tkinter: bool = False  # PC
    supports_ui_lvgl: bool = False  # ESP32+écran
    supports_console: bool = True  # tout le monde

    # Widgets disponibles (pour designer)
    widgets_disponibles: list[str] = field(default_factory=list)


@dataclass
class Cible:
    """Une cible de compilation Français'Script."""
    nom: str  # identifiant unique
    famille: Famille
    modele: str  # nom du modèle physique
    description: str
    ressources: Ressources
    capacites: Capacites
    backend: str  # nom du module backend Python

    def peut_faire(self, fonction_native: str) -> bool:
        """Vérifie si la cible peut utiliser une fonction native donnée."""
        return fonction_native in self.fonctions_natives()

    def fonctions_natives(self) -> list[str]:
        """Liste toutes les fonctions natives disponibles pour cette cible."""
        fns = ["afficher", "attendre"]

        if self.capacites.supports_gpio:
            fns += ["configurer_pin", "allumer_pin", "eteindre_pin",
                    "lire_pin", "basculer_pin"]

        if self.capacites.supports_adc:
            fns += ["lire_adc"]

        if self.capacites.supports_pwm:
            fns += ["configurer_pwm", "regler_pwm"]

        if self.capacites.supports_uart:
            fns += ["UART_envoyer", "UART_lire"]

        if self.capacites.supports_i2c:
            fns += ["I2C_init", "I2C_ecrire", "I2C_lire"]

        if self.capacites.supports_spi:
            fns += ["SPI_init", "SPI_transfert"]

        if self.capacites.supports_eeprom_interne:
            fns += ["EEPROM_ecrire", "EEPROM_lire"]

        if self.capacites.supports_wifi:
            fns += ["WiFi_connecter", "WiFi_deconnecter", "WiFi_adresse_ip"]

        if self.capacites.supports_bluetooth:
            fns += ["BLE_scan"]                 # BLE_connecter : pas encore

        if self.famille.value == "microbit":
            # matrice LED, boutons A/B, accéléromètre, capteur de
            # température, haut-parleur (v2 uniquement pour le son).
            fns += ["afficher_image", "led_matrice", "matrice_effacer",
                    "bouton_appuye", "accelero_x", "accelero_y", "accelero_z",
                    "geste", "temperature", "jouer_note"]

        if self.capacites.supports_osc:
            fns += ["OSC_destination", "OSC_envoyer", "OSC_recevoir"]

        if self.famille.value == "picaxe":
            fns += ["aleatoire", "min", "max", "abs", "carre",
                    "recevoir_valeur"]          # message reçu par le câble
        micropython = self.famille.value in ("esp32", "rp2", "microbit")
        type_pc = self.famille.value in ("pc", "linux")
        if micropython or type_pc:
            fns += ["abs", "min", "max", "carre", "racine", "puissance",
                    "aleatoire"]
        if type_pc:
            fns += ["demander"]                 # saisie au clavier (console)
        if micropython:
            # messages « NOM=valeur » reçus par le câble USB (appli du PC)
            fns += ["recevoir_valeur", "lire_message"]
        if micropython or type_pc:
            # valeurs qui survivent à une coupure (fichier sur la carte / PC)
            fns += ["sauvegarder", "charger"]
        if micropython:
            # impulsions (capteur de roue…) et afficheurs à segments
            fns += ["demarrer_comptage", "lire_comptage", "remettre_comptage",
                    "quand_front",
                    # afficheur LCD 6 chiffres HT1621 (PDC-6X1)
                    "creer_afficheur_ht1621",
                    # afficheur LED 4 chiffres TM1637
                    "creer_afficheur_tm1637", "afficher_texte",
                    "afficher_nombre", "effacer_afficheur",
                    # écran LCD alphanumérique 16×2 ou 20×4 (I2C via PCF8574)
                    "creer_lcd_i2c", "lcd_ecrire", "lcd_effacer"]
        if type_pc:
            # port série du PC (adaptateur USB-RS232…) ou de la carte
            fns += ["port_ouvrir", "port_lire", "port_lire_ligne",
                    "port_lire_hexa", "port_ecrire", "port_fermer",
                    "ports_disponibles"]

        # Lire / modifier un widget : mêmes noms sur PC et sur écran
        widgets_communs = ["creer_etiquette", "creer_bouton", "creer_slider",
                           "lire_valeur", "changer_valeur", "changer_texte"]

        if self.capacites.supports_ui_tkinter:
            fns += widgets_communs + [
                "creer_fenetre", "creer_champ_texte", "creer_case_a_cocher",
                "creer_liste_deroulante",
                # façon Visual Basic (v9.4)
                "creer_zone_texte",
                "lire_texte",
                "creer_bouton_radio",
                "lire_choix",
                "creer_liste",
                "creer_compteur",
                "creer_barre_progression",
                "creer_image",
                "creer_cadre",
                "creer_separateur",
                "creer_tableau",
                "ajouter_ligne",
                "creer_toile",
                "dessiner_ligne",
                "dessiner_rectangle",
                "dessiner_cercle",
                "dessiner_texte",
                "effacer_toile",
                "creer_menu",
                "creer_minuterie",
                "demarrer_minuterie",
                "arreter_minuterie",
                "afficher_message",
                "poser_question",
                "demander_texte",
                "choisir_fichier",
                "choisir_fichier_a_enregistrer",
                "ajouter_element",
                "vider",
                "changer_police",
                "changer_couleurs",
                "changer_taille",
                "deplacer",
                "cacher",
                "montrer",
                "activer",
                "fermer_fenetre",
            ]

        if self.capacites.supports_ui_lvgl:
            fns += widgets_communs + [
                "creer_ecran", "creer_switch", "creer_jauge", "creer_barre",
                "creer_voyant", "creer_carte", "changer_couleur",
                # anciens noms (v5), gardés pour compatibilité
                "creer_bouton_tactile", "creer_slider_tactile"]

        return sorted(set(fns))

    def resume(self) -> str:
        """Un résumé lisible de la cible."""
        r = self.ressources
        return (f"{self.nom} — {self.description}\n"
                f"  Flash: {r.flash_ko():.1f} Ko, RAM: {r.ram_octets} o, "
                f"Pins I/O: {r.pins_io}, {r.frequence_hz/1_000_000:.1f} MHz")


# ═════════════════════════════════════════════════════════════════════
# CATALOGUE DES CIBLES SUPPORTÉES
# ═════════════════════════════════════════════════════════════════════

CIBLES = {}


def _enregistrer(cible: Cible) -> None:
    CIBLES[cible.nom] = cible


# ─────────────────────────────────────────────────────────────────────
# PC — Python + Tkinter
# ─────────────────────────────────────────────────────────────────────

_enregistrer(Cible(
    nom="PC",
    famille=Famille.PC,
    modele="Python 3.x + Tkinter",
    description="Application desktop Python avec interface graphique",
    ressources=Ressources(
        flash_octets=1_000_000_000,  # pratiquement illimité
        ram_octets=1_000_000_000,
        pins_io=0,  # pas de GPIO
        frequence_hz=3_000_000_000,
    ),
    capacites=Capacites(
        entiers_bits=64,
        supports_decimaux=True,
        supports_texte=True,
        supports_listes=True,
        supports_dictionnaires=True,
        supports_recursion=True,
        supports_ui_tkinter=True,
        widgets_disponibles=[
            "etiquette", "champ_texte", "zone_texte", "bouton",
            "case_a_cocher", "bouton_radio", "slider", "liste_deroulante",
            "barre_progression", "cadre", "onglets", "image"
        ]
    ),
    backend="backend_pc"
))


# ─────────────────────────────────────────────────────────────────────
# Cartes Linux à connecteur 40 broches — Python 3 + libgpiod
# ─────────────────────────────────────────────────────────────────────

def _carte_linux(nom, modele, description, ram_mo, mhz, wifi):
    _enregistrer(Cible(
        nom=nom,
        famille=Famille.LINUX,
        modele=modele,
        description=description,
        ressources=Ressources(
            flash_octets=8 * 1024 * 1024 * 1024,   # carte micro-SD
            ram_octets=ram_mo * 1024 * 1024,
            pins_io=28,
            frequence_hz=mhz * 1_000_000,
        ),
        capacites=Capacites(
            entiers_bits=64,
            supports_decimaux=True,
            supports_texte=True,
            supports_listes=True,
            supports_dictionnaires=True,
            supports_recursion=True,
            supports_gpio=True,
            supports_pwm=True,             # PWM logiciel
            supports_wifi=False,           # le réseau est réglé par Linux
            supports_ui_tkinter=True,      # fenêtres sur le bureau de la carte
            widgets_disponibles=[
                "etiquette", "champ_texte", "zone_texte", "bouton",
                "case_a_cocher", "bouton_radio", "slider", "liste_deroulante",
                "barre_progression", "cadre", "onglets", "image"
            ]
        ),
        backend="backend_linux"
    ))


_carte_linux("RaspberryPi-400", "Raspberry Pi 400",
             "Raspberry Pi intégré au clavier — 4 Go, WiFi", 4096, 1800, True)
_carte_linux("RaspberryPi-5", "Raspberry Pi 5",
             "Raspberry Pi 5 — 4 à 8 Go, WiFi", 4096, 2400, True)
_carte_linux("RaspberryPi-4B", "Raspberry Pi 4 modèle B",
             "Raspberry Pi 4 — 1 à 8 Go, WiFi", 2048, 1500, True)
_carte_linux("RaspberryPi-3B", "Raspberry Pi 3 modèle B / B+",
             "Raspberry Pi 3 — 1 Go, WiFi", 1024, 1200, True)
_carte_linux("RaspberryPi-Zero2W", "Raspberry Pi Zero 2 W",
             "Raspberry Pi Zero 2 W — 512 Mo, WiFi, format réduit", 512, 1000,
             True)
_carte_linux("OrangePi-One", "Orange Pi One (Allwinner H3)",
             "Orange Pi One — 512 Mo, Ethernet (pas de WiFi), sous Armbian",
             512, 1200, False)
_carte_linux("OrangePi-PC", "Orange Pi PC (Allwinner H3)",
             "Orange Pi PC — 1 Go, Ethernet, même connecteur que la One",
             1024, 1300, False)

# ─────────────────────────────────────────────────────────────────────
# ESP32 — variantes
# ─────────────────────────────────────────────────────────────────────

_enregistrer(Cible(
    nom="ESP32-JC3248W535",
    famille=Famille.ESP32,
    modele="ESP32-S3 + écran tactile 3,5'' 320x480 (JC3248W535)",
    description="ESP32 avec écran tactile intégré, cible originale FS v5",
    ressources=Ressources(
        flash_octets=16 * 1024 * 1024,   # + 8 Mo de PSRAM
        ram_octets=512 * 1024,
        pins_io=25,
        frequence_hz=240_000_000,
    ),
    capacites=Capacites(
        entiers_bits=32,
        supports_decimaux=True,
        supports_texte=True,
        supports_listes=True,
        supports_dictionnaires=True,
        supports_recursion=True,
        supports_gpio=True,
        supports_adc=True,
        supports_pwm=True,
        supports_uart=True,
        supports_i2c=True,
        supports_spi=True,
        supports_interruptions=True,
        supports_wifi=True,
        supports_bluetooth=True,
        supports_osc=True,
        supports_ui_lvgl=True,
        widgets_disponibles=[
            "etiquette", "carte", "arc", "barre_progression", "image",
            "bouton_tactile", "slider_tactile", "switch", "zone_texte",
            "page", "onglets"
        ]
    ),
    backend="backend_esp32"
))

_enregistrer(Cible(
    nom="ESP32-DevKit",
    famille=Famille.ESP32,
    modele="ESP32-WROOM-32 DevKit v1 (30 pins)",
    description="ESP32 générique sans écran, mode headless + WiFi",
    ressources=Ressources(
        flash_octets=4 * 1024 * 1024,
        ram_octets=520 * 1024,
        pins_io=25,
        frequence_hz=240_000_000,
    ),
    capacites=Capacites(
        entiers_bits=32,
        supports_decimaux=True,
        supports_texte=True,
        supports_listes=True,
        supports_dictionnaires=True,
        supports_recursion=True,
        supports_gpio=True,
        supports_adc=True,
        supports_pwm=True,
        supports_uart=True,
        supports_i2c=True,
        supports_spi=True,
        supports_interruptions=True,
        supports_wifi=True,
        supports_bluetooth=True,
        supports_osc=True,
    ),
    backend="backend_esp32"
))

_enregistrer(Cible(
    nom="ESP32-C3",
    famille=Famille.ESP32,
    modele="ESP32-C3 SuperMini (RISC-V, 16 pins)",
    description="ESP32-C3 RISC-V, ultra-compact, USB natif",
    ressources=Ressources(
        flash_octets=4 * 1024 * 1024,
        ram_octets=400 * 1024,
        pins_io=13,
        frequence_hz=160_000_000,
    ),
    capacites=Capacites(
        entiers_bits=32,
        supports_decimaux=True,
        supports_texte=True,
        supports_listes=True,
        supports_dictionnaires=True,
        supports_recursion=True,
        supports_gpio=True,
        supports_adc=True,
        supports_pwm=True,
        supports_uart=True,
        supports_i2c=True,
        supports_spi=True,
        supports_interruptions=True,
        supports_wifi=True,
        supports_bluetooth=True,  # BLE only
        supports_osc=True,
    ),
    backend="backend_esp32"
))

# ─────────────────────────────────────────────────────────────────────
# PIC 16F — famille mid-range (v9)
# ─────────────────────────────────────────────────────────────────────

_enregistrer(Cible(
    nom="PIC16F84A",
    famille=Famille.PIC16,
    modele="PIC16F84A (18 pins, DIP-18)",
    description="Le grand classique de la formation électronique",
    ressources=Ressources(
        flash_octets=1024,  # 1 Kmot
        ram_octets=68,
        pins_io=13,
        frequence_hz=4_000_000,
    ),
    capacites=Capacites(
        entiers_bits=8,
        supports_texte=False,  # trop limité
        supports_gpio=True,
        supports_interruptions=True,
        supports_eeprom_interne=True,
        profondeur_pile_max=8,
    ),
    backend="backend_pic16"
))

_enregistrer(Cible(
    nom="PIC16F628A",
    famille=Famille.PIC16,
    modele="PIC16F628A (18 pins, DIP-18)",
    description="Mid-range avec UART, comparateur analogique, PWM",
    ressources=Ressources(
        flash_octets=2048,
        ram_octets=224,
        pins_io=16,
        frequence_hz=4_000_000,
    ),
    capacites=Capacites(
        entiers_bits=8,
        supports_texte=True,  # UART permet du texte simple
        supports_gpio=True,
        supports_pwm=True,
        supports_uart=True,
        supports_interruptions=True,
        supports_eeprom_interne=True,
        profondeur_pile_max=8,
    ),
    backend="backend_pic16"
))

_enregistrer(Cible(
    nom="PIC16F648A",
    famille=Famille.PIC16,
    modele="PIC16F648A (18 pins, DIP-18)",
    description="Comme 16F628A mais avec plus de flash (4 Ko)",
    ressources=Ressources(
        flash_octets=4096,
        ram_octets=256,
        pins_io=16,
        frequence_hz=4_000_000,
    ),
    capacites=Capacites(
        entiers_bits=8,
        supports_texte=True,
        supports_gpio=True,
        supports_pwm=True,
        supports_uart=True,
        supports_interruptions=True,
        supports_eeprom_interne=True,
        profondeur_pile_max=8,
    ),
    backend="backend_pic16"
))

_enregistrer(Cible(
    nom="PIC16F877A",
    famille=Famille.PIC16,
    modele="PIC16F877A (40 pins, DIP-40)",
    description="Le PIC 'complet' — ADC 10-bit, I²C, SPI, UART, PWM",
    ressources=Ressources(
        flash_octets=8 * 1024,
        ram_octets=368,
        pins_io=33,
        frequence_hz=4_000_000,
    ),
    capacites=Capacites(
        entiers_bits=8,
        supports_texte=True,
        supports_gpio=True,
        supports_adc=True,
        supports_pwm=True,
        supports_uart=True,
        supports_i2c=True,
        supports_spi=True,
        supports_interruptions=True,
        supports_eeprom_interne=True,
        profondeur_pile_max=8,
    ),
    backend="backend_pic16"
))

# ─────────────────────────────────────────────────────────────────────
# PIC 12F — famille baseline (v10)
# ─────────────────────────────────────────────────────────────────────

_enregistrer(Cible(
    nom="PIC12F508",
    famille=Famille.PIC12,
    modele="PIC12F508 (8 pins, DIP-8)",
    description="Baseline — le plus petit PIC, gadgets ultra-simples",
    ressources=Ressources(
        flash_octets=512,
        ram_octets=25,
        pins_io=6,
        frequence_hz=4_000_000,
    ),
    capacites=Capacites(
        entiers_bits=8,
        supports_gpio=True,
        profondeur_pile_max=2,  # ATTENTION: pile très limitée !
    ),
    backend="backend_pic12"
))

_enregistrer(Cible(
    nom="PIC12F629",
    famille=Famille.PIC12,
    modele="PIC12F629 (DIP-8)",
    description="PIC 8 broches, oscillateur interne, EEPROM, sans ADC",
    ressources=Ressources(
        flash_octets=1024,
        ram_octets=64,
        pins_io=6,
        frequence_hz=4_000_000,
    ),
    capacites=Capacites(
        entiers_bits=8,
        supports_gpio=True,
        supports_adc=False,
        supports_eeprom_interne=True,
        supports_interruptions=True,
        profondeur_pile_max=8,
    ),
    backend="backend_pic12"
))

_enregistrer(Cible(
    nom="PIC12F675",
    famille=Famille.PIC12,
    modele="PIC12F675 (8 pins, DIP-8)",
    description="Baseline avec ADC pour capteurs simples",
    ressources=Ressources(
        flash_octets=1024,
        ram_octets=64,
        pins_io=6,
        frequence_hz=4_000_000,
    ),
    capacites=Capacites(
        entiers_bits=8,
        supports_gpio=True,
        supports_adc=True,
        supports_eeprom_interne=True,
        supports_interruptions=True,
        profondeur_pile_max=8,
    ),
    backend="backend_pic12"
))

_enregistrer(Cible(
    nom="PIC12F683",
    famille=Famille.PIC12,
    modele="PIC12F683 (8 pins, DIP-8)",
    description="Baseline avec ADC, PWM et EEPROM",
    ressources=Ressources(
        flash_octets=2048,
        ram_octets=128,
        pins_io=6,
        frequence_hz=4_000_000,
    ),
    capacites=Capacites(
        entiers_bits=8,
        supports_gpio=True,
        supports_adc=True,
        supports_pwm=True,
        supports_eeprom_interne=True,
        supports_interruptions=True,
        profondeur_pile_max=8,
    ),
    backend="backend_pic12"
))


# ═════════════════════════════════════════════════════════════════════
# API PUBLIQUE
# ═════════════════════════════════════════════════════════════════════

# ═══ Raspberry Pi Pico (MicroPython) ═══

_enregistrer(Cible(
    nom="RP2040-Pico",
    famille=Famille.RP2,
    modele="Raspberry Pi Pico / Pico H (RP2040)",
    description="Pico sans WiFi : 26 GPIO, 3 entrées analogiques (GP26-28)",
    ressources=Ressources(
        flash_octets=2 * 1024 * 1024,
        ram_octets=264 * 1024,
        pins_io=26,
        frequence_hz=125000000,
    ),
    capacites=Capacites(
        entiers_bits=32,
        supports_decimaux=True,
        supports_texte=True,
        supports_listes=True,
        supports_dictionnaires=True,
        supports_recursion=True,
        supports_gpio=True,
        supports_adc=True,
        supports_pwm=True,
        supports_uart=True,
        supports_i2c=True,
        supports_spi=True,
        supports_interruptions=True,
        supports_wifi=False,
        supports_bluetooth=False,
        supports_osc=False,
    ),
    backend="backend_esp32"      # même générateur MicroPython, variante RP2
))

_enregistrer(Cible(
    nom="RP2040-PicoW",
    famille=Famille.RP2,
    modele="Raspberry Pi Pico W / WH (RP2040 + CYW43)",
    description="Pico avec WiFi et Bluetooth (WH : connecteurs soudés)",
    ressources=Ressources(
        flash_octets=2 * 1024 * 1024,
        ram_octets=264 * 1024,
        pins_io=26,
        frequence_hz=125000000,
    ),
    capacites=Capacites(
        entiers_bits=32,
        supports_decimaux=True,
        supports_texte=True,
        supports_listes=True,
        supports_dictionnaires=True,
        supports_recursion=True,
        supports_gpio=True,
        supports_adc=True,
        supports_pwm=True,
        supports_uart=True,
        supports_i2c=True,
        supports_spi=True,
        supports_interruptions=True,
        supports_wifi=True,
        supports_bluetooth=True,
        supports_osc=True,
    ),
    backend="backend_esp32"      # même générateur MicroPython, variante RP2
))

_enregistrer(Cible(
    nom="RP2350-Pico2",
    famille=Famille.RP2,
    modele="Raspberry Pi Pico 2 (RP2350)",
    description="Pico 2 : plus rapide, 520 Ko de RAM, sans WiFi",
    ressources=Ressources(
        flash_octets=4 * 1024 * 1024,
        ram_octets=520 * 1024,
        pins_io=26,
        frequence_hz=150000000,
    ),
    capacites=Capacites(
        entiers_bits=32,
        supports_decimaux=True,
        supports_texte=True,
        supports_listes=True,
        supports_dictionnaires=True,
        supports_recursion=True,
        supports_gpio=True,
        supports_adc=True,
        supports_pwm=True,
        supports_uart=True,
        supports_i2c=True,
        supports_spi=True,
        supports_interruptions=True,
        supports_wifi=False,
        supports_bluetooth=False,
        supports_osc=False,
    ),
    backend="backend_esp32"      # même générateur MicroPython, variante RP2
))

_enregistrer(Cible(
    nom="RP2350-Pico2W",
    famille=Famille.RP2,
    modele="Raspberry Pi Pico 2 W (RP2350 + CYW43)",
    description="Pico 2 avec WiFi et Bluetooth",
    ressources=Ressources(
        flash_octets=4 * 1024 * 1024,
        ram_octets=520 * 1024,
        pins_io=26,
        frequence_hz=150000000,
    ),
    capacites=Capacites(
        entiers_bits=32,
        supports_decimaux=True,
        supports_texte=True,
        supports_listes=True,
        supports_dictionnaires=True,
        supports_recursion=True,
        supports_gpio=True,
        supports_adc=True,
        supports_pwm=True,
        supports_uart=True,
        supports_i2c=True,
        supports_spi=True,
        supports_interruptions=True,
        supports_wifi=True,
        supports_bluetooth=True,
        supports_osc=True,
    ),
    backend="backend_esp32"      # même générateur MicroPython, variante RP2
))


# ═══ BBC micro:bit v1 et v2 (MicroPython) ═══

_enregistrer(Cible(
    nom="microbit-v1",
    famille=Famille.MICROBIT,
    modele="BBC micro:bit v1 (nRF51822)",
    description="Version originale : matrice LED 5×5, boutons A/B, "
                "accéléromètre, magnétomètre (pas de micro ni de "
                "haut-parleur intégré)",
    ressources=Ressources(
        flash_octets=256 * 1024,
        ram_octets=16 * 1024,        # 8x moins que la v2
        pins_io=25,
        frequence_hz=16_000_000,
    ),
    capacites=Capacites(
        entiers_bits=32,
        supports_decimaux=True,
        supports_texte=True,
        supports_listes=True,
        supports_dictionnaires=True,
        supports_recursion=True,
        supports_gpio=True,
        supports_adc=True,
        supports_pwm=True,
        supports_uart=True,
        supports_i2c=True,
        supports_spi=True,
        supports_interruptions=True,
        supports_bluetooth=True,      # BLE 4.x (pas 5.0 comme v2)
        supports_wifi=False,
        supports_osc=False,
    ),
    backend="backend_esp32"
))

_enregistrer(Cible(
    nom="microbit-v2",
    famille=Famille.MICROBIT,
    modele="BBC micro:bit v2 (nRF52833)",
    description="Micro-ordinateur pédagogique : matrice LED 5×5, "
                "boutons A/B, accéléromètre, micro, haut-parleur",
    ressources=Ressources(
        flash_octets=512 * 1024,
        ram_octets=128 * 1024,
        pins_io=25,           # 25 broches numérotées 0..20 + rail
        frequence_hz=64_000_000,
    ),
    capacites=Capacites(
        entiers_bits=32,
        supports_decimaux=True,
        supports_texte=True,
        supports_listes=True,
        supports_dictionnaires=True,
        supports_recursion=True,
        supports_gpio=True,
        supports_adc=True,
        supports_pwm=True,
        supports_uart=True,
        supports_i2c=True,
        supports_spi=True,
        supports_interruptions=True,
        supports_bluetooth=True,   # BLE
        supports_wifi=False,
        supports_osc=False,
    ),
    backend="backend_esp32"    # générateur MicroPython, variante microbit
))



# ─────────────────────────────────────────────────────────────────────
# PICAXE — puces M2 programmées en BASIC (Français'Script 10)
# ─────────────────────────────────────────────────────────────────────

for _nom, _broches, _desc, _flash, _ram, _hz in (
        ("PICAXE-08M2", 5, "8 broches — la plus petite, idéale pour débuter", 2048, 28, 4_000_000),
        ("PICAXE-14M2", 11, "14 broches — ports B et C, 7 entrées analogiques", 2048, 28, 4_000_000),
        ("PICAXE-18M2", 16, "18 broches — la plus courante des cartes d'expérimentation", 2048, 28, 4_000_000),
        ("PICAXE-20M2", 18, "20 broches — le plus de broches de la gamme M2", 2048, 28, 4_000_000),
        ("PICAXE-28X2", 20, "28 broches — ports A, B et C, 16 entrées analogiques, 8 MHz", 4096, 56, 8_000_000)):
    _enregistrer(Cible(
        nom=_nom,
        famille=Famille.PICAXE,
        modele=_nom.replace("-", " "),
        description=_desc,
        ressources=Ressources(flash_octets=_flash, ram_octets=_ram, pins_io=_broches, frequence_hz=_hz),
        capacites=Capacites(
            entiers_bits=16,
            supports_texte=True,        # pour afficher(…) vers le terminal série
            supports_gpio=True,
            supports_adc=True,
            supports_pwm=True,
            supports_uart=True,
            supports_eeprom_interne=True,
            profondeur_pile_max=8,
        ),
        backend="backend_picaxe",
    ))


def obtenir_cible(nom: str) -> Optional[Cible]:
    """Retourne une cible par son nom, ou None si inconnue."""
    return CIBLES.get(nom)


def lister_cibles() -> list[Cible]:
    """Liste toutes les cibles enregistrées."""
    return list(CIBLES.values())


def cibles_par_famille(famille: Famille) -> list[Cible]:
    """Retourne toutes les cibles d'une famille donnée."""
    return [c for c in CIBLES.values() if c.famille == famille]


def cible_existe(nom: str) -> bool:
    """Vérifie si une cible existe dans le catalogue."""
    return nom in CIBLES


def suggerer_cible_similaire(nom: str) -> Optional[str]:
    """Suggère une cible similaire en cas de faute de frappe."""
    from difflib import get_close_matches
    matches = get_close_matches(nom, list(CIBLES.keys()), n=1, cutoff=0.6)
    return matches[0] if matches else None


if __name__ == "__main__":
    # Démonstration : liste toutes les cibles
    print("═" * 60)
    print("  CATALOGUE DES CIBLES FRANÇAIS'SCRIPT v8")
    print("═" * 60)
    for famille in Famille:
        cibles = cibles_par_famille(famille)
        if cibles:
            print(f"\n📁 Famille {famille.name}")
            for c in cibles:
                print(f"  • {c.resume()}")
                fns = c.fonctions_natives()
                print(f"    Fonctions ({len(fns)}): {', '.join(fns[:6])}...")
    print(f"\n📊 Total: {len(CIBLES)} cibles enregistrées")
