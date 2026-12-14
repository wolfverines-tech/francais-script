"""
Français'Script v8 — Validation
================================

Vérifie qu'un programme est cohérent avec sa cible :
- La cible existe-t-elle ?
- Les fonctions natives utilisées sont-elles disponibles ?
- Les types de données sont-ils supportés ?
- La récursion est-elle possible ?
- Les ressources estimées tiennent-elles ?
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
from .arbre import (
    Programme, AppelFonction, collecter_appels_fonctions,
    Nombre, Chaine, Liste, parcourir
)
from .cible import Cible, obtenir_cible, suggerer_cible_similaire


@dataclass
class ProblemeValidation:
    """Un problème détecté à la validation."""
    niveau: str  # "erreur" | "avertissement" | "info"
    message: str
    ligne: int = 0
    suggestion: Optional[str] = None

    def __str__(self):
        prefixe = {"erreur": "❌", "avertissement": "⚠️", "info": "💡"}
        icone = prefixe.get(self.niveau, "•")
        lieu = f"ligne {self.ligne} : " if self.ligne else ""
        msg = f"{icone} {lieu}{self.message}"
        if self.suggestion:
            msg += f"\n     → {self.suggestion}"
        return msg


@dataclass
class RapportValidation:
    """Rapport complet de validation."""
    programme: Programme
    cible: Optional[Cible] = None
    problemes: list[ProblemeValidation] = field(default_factory=list)

    def erreurs(self) -> list[ProblemeValidation]:
        return [p for p in self.problemes if p.niveau == "erreur"]

    def avertissements(self) -> list[ProblemeValidation]:
        return [p for p in self.problemes if p.niveau == "avertissement"]

    def infos(self) -> list[ProblemeValidation]:
        return [p for p in self.problemes if p.niveau == "info"]

    def valide(self) -> bool:
        """True si aucune erreur (les avertissements sont OK)."""
        return len(self.erreurs()) == 0

    def afficher(self):
        """Affiche le rapport de validation dans la console."""
        print(f"\n📋 Rapport de validation")
        print(f"   Cible : {self.cible.nom if self.cible else 'INCONNUE'}")

        if not self.problemes:
            print("   ✅ Aucun problème détecté !")
            return

        errs = self.erreurs()
        avs = self.avertissements()
        infs = self.infos()

        if errs:
            print(f"\n   ❌ {len(errs)} erreur(s) :")
            for e in errs:
                print(f"      {e}")

        if avs:
            print(f"\n   ⚠️  {len(avs)} avertissement(s) :")
            for a in avs:
                print(f"      {a}")

        if infs:
            print(f"\n   💡 {len(infs)} info(s) :")
            for i in infs:
                print(f"      {i}")


class Validateur:
    """
    Valide un programme Français'Script contre sa cible.

    Usage :
        rapport = valider(programme)
        if rapport.valide():
            # OK on peut compiler
            ...
    """

    # Fonctions "spéciales" toujours acceptées (compilateur les gère)
    FONCTIONS_SPECIALES = {
        "afficher", "attendre",  # de base
    }

    # Fonctions natives connues (attention : subset de celles de chaque cible)
    FONCTIONS_NATIVES_CONNUES = {
        # Base
        "afficher", "attendre", "demander",
        # GPIO
        "configurer_pin", "allumer_pin", "eteindre_pin",
        "lire_pin", "basculer_pin",
        # ADC / PWM
        "lire_adc", "configurer_pwm", "regler_pwm",
        # Communication
        "UART_envoyer", "UART_lire",
        "I2C_init", "I2C_ecrire", "I2C_lire", "SPI_init", "SPI_transfert",
        # Mémoire
        "EEPROM_ecrire", "EEPROM_lire",
        # Sans-fil (ESP32)
        "WiFi_connecter", "WiFi_deconnecter", "WiFi_adresse_ip",
        "BLE_scan", "BLE_connecter",
        "OSC_envoyer", "OSC_recevoir",
        # Messages reçus par le câble USB
        "recevoir_valeur", "lire_message",
        # UI Tkinter (PC)
        "creer_fenetre", "creer_bouton", "creer_etiquette",
        "creer_champ_texte", "creer_case_a_cocher",
        "creer_slider", "creer_liste_deroulante",
        # UI LVGL (ESP32+écran)
        "creer_ecran", "creer_bouton_tactile", "creer_slider_tactile",
        "creer_switch", "creer_carte", "creer_jauge",
        # Math (toujours dispo)
        "abs", "min", "max", "carre", "racine", "puissance",
        "aleatoire",
    }

    # Constantes spéciales toujours acceptées
    CONSTANTES_SPECIALES = {"SORTIE", "ENTREE", "vrai", "faux"}

    def __init__(self, programme: Programme):
        self.programme = programme
        self.cible: Optional[Cible] = None
        self.rapport = RapportValidation(programme=programme)

    # ─────────────────────────────────────────────────────────────
    # Validation principale
    # ─────────────────────────────────────────────────────────────

    def valider(self) -> RapportValidation:
        """Valide le programme et retourne un rapport."""
        # 1. La cible existe-t-elle ?
        if not self._valider_cible():
            return self.rapport

        self.rapport.cible = self.cible

        # 2. Le programme a-t-il au moins une fonction ?
        self._valider_structure()

        # 3. Les fonctions natives sont-elles supportées ?
        self._valider_fonctions_natives()

        # 4. Les types de données sont-ils supportés ?
        self._valider_types()

        # 5. Estimation des ressources
        self._estimer_ressources()

        return self.rapport

    # ─────────────────────────────────────────────────────────────
    # Sous-validations
    # ─────────────────────────────────────────────────────────────

    def _valider_cible(self) -> bool:
        """Vérifie que la cible est connue."""
        self.cible = obtenir_cible(self.programme.cible)
        if self.cible is None:
            suggestion = suggerer_cible_similaire(self.programme.cible)
            sugg_txt = None
            if suggestion:
                sugg_txt = f"Voulais-tu dire '{suggestion}' ?"
            self._ajouter_erreur(
                f"Cible inconnue : '{self.programme.cible}'",
                suggestion=sugg_txt
            )
            return False
        return True

    def _valider_structure(self):
        """Vérifie que le programme a une structure minimale."""
        if not self.programme.fonctions:
            self._ajouter_erreur(
                "Le programme ne contient aucune fonction"
            )
            return

        # Pour PIC et ESP32, on attend au_demarrage et/ou au_toujours
        if self.cible.famille.value.startswith(("pic", "esp32")):
            if not self.programme.a_demarrage() and not self.programme.a_boucle():
                self._ajouter_avertissement(
                    "Pas de fonction 'au_demarrage()' ni 'au_toujours()' — "
                    "le programme ne fera rien sur le microcontrôleur",
                    suggestion="Ajoute au moins une de ces deux fonctions"
                )

    def _valider_fonctions_natives(self):
        """Vérifie que toutes les fonctions natives utilisées sont dispos."""
        fonctions_definies = {f.nom for f in self.programme.fonctions}
        fonctions_natives_cible = set(self.cible.fonctions_natives())

        appels = collecter_appels_fonctions(self.programme)
        for appel in appels:
            nom = appel.nom

            # Fonction définie par l'utilisateur ? OK
            if nom in fonctions_definies:
                continue

            # Fonction native de la cible ? OK
            if nom in fonctions_natives_cible:
                continue

            # Fonction native connue mais pas sur cette cible ?
            if nom in self.FONCTIONS_NATIVES_CONNUES:
                self._ajouter_erreur(
                    f"La fonction '{nom}' n'est pas disponible "
                    f"sur {self.cible.nom}",
                    ligne=appel.ligne,
                    suggestion=self._suggerer_alternative(nom)
                )
            else:
                self._ajouter_erreur(
                    f"Fonction inconnue : '{nom}'",
                    ligne=appel.ligne,
                    suggestion=self._suggerer_fonction_similaire(nom)
                )

    def _valider_types(self):
        """Vérifie que les types utilisés sont supportés."""
        cap = self.cible.capacites

        def visiter(noeud):
            if isinstance(noeud, Nombre) and isinstance(noeud.valeur, float):
                if not cap.supports_decimaux:
                    self._ajouter_erreur(
                        f"Les nombres décimaux ne sont pas supportés "
                        f"sur {self.cible.nom} (valeur : {noeud.valeur})",
                        ligne=noeud.ligne,
                        suggestion="Utilise des entiers uniquement"
                    )
            elif isinstance(noeud, Chaine):
                if not cap.supports_texte:
                    self._ajouter_erreur(
                        f"Les chaînes de texte ne sont pas supportées "
                        f"sur {self.cible.nom} (chaîne : \"{noeud.valeur[:20]}...\")",
                        ligne=noeud.ligne,
                        suggestion="Utilise des nombres ou change de cible"
                    )
            elif isinstance(noeud, Liste):
                if not cap.supports_listes:
                    self._ajouter_erreur(
                        f"Les listes ne sont pas supportées sur {self.cible.nom}",
                        ligne=noeud.ligne,
                        suggestion="Utilise des variables individuelles"
                    )

        parcourir(self.programme, visiter)

    def _estimer_ressources(self):
        """Estime grossièrement l'utilisation des ressources."""
        if self.cible.famille.value in ("pc", "linux"):
            return                     # mémoire en Mo/Go : sans objet
        # Nb de variables/constantes ≈ RAM
        nb_vars = len(self.programme.constantes)
        for f in self.programme.fonctions:
            # +1 par paramètre, +approximation par instruction
            nb_vars += len(f.parametres)

        ram_estimee = nb_vars * (self.cible.capacites.entiers_bits // 8)
        ram_dispo = self.cible.ressources.ram_octets

        if ram_estimee > ram_dispo:
            self._ajouter_erreur(
                f"RAM insuffisante : {ram_estimee} octets estimés "
                f"(dispo : {ram_dispo} octets)",
                suggestion="Réduis le nombre de variables ou change de cible"
            )
        elif ram_estimee > ram_dispo * 0.8:
            self._ajouter_avertissement(
                f"RAM presque saturée : {ram_estimee}/{ram_dispo} octets estimés"
            )
        else:
            self._ajouter_info(
                f"Estimation RAM : {ram_estimee}/{ram_dispo} octets "
                f"({100*ram_estimee//max(ram_dispo,1)}%)"
            )

    # ─────────────────────────────────────────────────────────────
    # Suggestions d'alternatives
    # ─────────────────────────────────────────────────────────────

    def _suggerer_alternative(self, fonction: str) -> Optional[str]:
        """Suggère une alternative si la fonction n'est pas dispo."""
        alternatives = {
            "WiFi_connecter": "WiFi n'existe pas sur PIC. Utilise UART_envoyer() "
                              "vers un ESP32 qui gère le WiFi",
            "OSC_envoyer": "OSC n'existe pas sur PIC. Change #cible pour ESP32-D",
            "creer_bouton": "Les widgets graphiques n'existent pas sur PIC. "
                            "Utilise configurer_pin() + lire_pin() pour un bouton physique",
            "creer_ecran": "Le PIC n'a pas d'écran graphique. "
                           "Utilise LCD 16×2 (I²C) ou change de cible",
        }
        return alternatives.get(fonction)

    def _suggerer_fonction_similaire(self, nom: str) -> Optional[str]:
        """Suggère un nom similaire en cas de faute de frappe."""
        from difflib import get_close_matches
        matches = get_close_matches(
            nom, list(self.FONCTIONS_NATIVES_CONNUES), n=1, cutoff=0.7
        )
        if matches:
            return f"Voulais-tu dire '{matches[0]}' ?"
        return None

    # ─────────────────────────────────────────────────────────────
    # Ajout de problèmes
    # ─────────────────────────────────────────────────────────────

    def _ajouter_erreur(self, message: str, ligne: int = 0,
                        suggestion: Optional[str] = None):
        self.rapport.problemes.append(
            ProblemeValidation("erreur", message, ligne, suggestion)
        )

    def _ajouter_avertissement(self, message: str, ligne: int = 0,
                                suggestion: Optional[str] = None):
        self.rapport.problemes.append(
            ProblemeValidation("avertissement", message, ligne, suggestion)
        )

    def _ajouter_info(self, message: str, ligne: int = 0,
                       suggestion: Optional[str] = None):
        self.rapport.problemes.append(
            ProblemeValidation("info", message, ligne, suggestion)
        )


def valider(programme: Programme) -> RapportValidation:
    """API simple : valide un programme et retourne le rapport."""
    validateur = Validateur(programme)
    return validateur.valider()


if __name__ == "__main__":
    from .parseur import parser

    # Test 1 : programme valide pour PIC
    print("═" * 60)
    print("  TEST 1 : Programme PIC valide")
    print("═" * 60)
    prog = parser("""
#cible PIC16F84A
LED = 0
fonction au_demarrage()
    configurer_pin(LED, SORTIE)
    eteindre_pin(LED)
fin
fonction au_toujours()
    basculer_pin(LED)
    attendre(500)
fin
""")
    rapport = valider(prog)
    rapport.afficher()

    # Test 2 : programme qui utilise WiFi sur PIC (erreur !)
    print("\n" + "═" * 60)
    print("  TEST 2 : WiFi sur PIC (erreur attendue)")
    print("═" * 60)
    prog2 = parser("""
#cible PIC16F84A
fonction au_demarrage()
    WiFi_connecter("MonWiFi", "motdepasse")
fin
""")
    rapport2 = valider(prog2)
    rapport2.afficher()

    # Test 3 : cible mal orthographiée
    print("\n" + "═" * 60)
    print("  TEST 3 : Cible mal orthographiée")
    print("═" * 60)
    prog3 = parser("""
#cible PIC16F84
fonction au_demarrage()
fin
""")
    rapport3 = valider(prog3)
    rapport3.afficher()
