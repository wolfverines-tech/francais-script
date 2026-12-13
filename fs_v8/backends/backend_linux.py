"""
Français'Script 10 — Backend « Carte Linux » (Raspberry Pi, Orange Pi…)
=======================================================================

Ces cartes font tourner Linux : le programme est du Python 3, comme sur PC,
avec en plus le pilotage des broches du connecteur 40 broches.

Broches : on écrit le NUMÉRO PHYSIQUE sur le connecteur (1 à 40), le même
pour toutes les cartes. On peut aussi écrire le nom habituel de la carte
entre guillemets : "GPIO17" (Raspberry Pi), "PA7" (Orange Pi).

Sur la carte, les broches passent par libgpiod (paquet python3-libgpiod),
la méthode standard de Linux, qui marche sur toutes ces cartes (y compris
le Raspberry Pi 5). Les versions 1 et 2 de la bibliothèque sont gérées.

Hors de la carte (sur le PC), le programme tourne en SIMULATION : chaque
changement de broche s'affiche dans la console. Dans le mode Montage de
l'IDE, la simulation est reliée aux LED et boutons dessinés.
"""
from __future__ import annotations

from ..noyau.arbre import AppelFonction, Nombre, Chaine, Identifiant
from .backend_base import ResultatCompilation, variables_programme
from .backend_pc import (BackendPC, WIDGETS_PC, RUNTIME_GUI, RUNTIME_SERIE,
                         FONCTIONS_SERIE, RUNTIME_SAUVEGARDE,
                         FONCTIONS_SAUVEGARDE)

# ─────────────────────────────────────────────────────────────────────
# Brochage des connecteurs 40 broches
# ─────────────────────────────────────────────────────────────────────

ALIMENTATIONS = {1: "3V3", 2: "5V", 4: "5V", 6: "GND", 9: "GND", 14: "GND",
                 17: "3V3", 20: "GND", 25: "GND", 30: "GND", 34: "GND",
                 39: "GND"}

# Raspberry Pi (tous les modèles à 40 broches) : physique → numéro BCM
RASPBERRY_BCM = {3: 2, 5: 3, 7: 4, 8: 14, 10: 15, 11: 17, 12: 18, 13: 27,
                 15: 22, 16: 23, 18: 24, 19: 10, 21: 9, 22: 25, 23: 11,
                 24: 8, 26: 7, 27: 0, 28: 1, 29: 5, 31: 6, 32: 12, 33: 13,
                 35: 19, 36: 16, 37: 26, 38: 20, 40: 21}
RASPBERRY_ROLES = {3: "SDA", 5: "SCL", 8: "TX", 10: "RX", 19: "MOSI",
                   21: "MISO", 23: "SCLK", 24: "CE0", 26: "CE1",
                   27: "ID_SD", 28: "ID_SC", 12: "PWM0", 32: "PWM0",
                   33: "PWM1", 35: "PWM1"}

# Orange Pi One / Orange Pi PC (Allwinner H3) : physique → nom de broche
ORANGE_H3 = {3: "PA12", 5: "PA11", 7: "PA6", 8: "PA13", 10: "PA14",
             11: "PA1", 12: "PD14", 13: "PA0", 15: "PA3", 16: "PC4",
             18: "PC7", 19: "PC0", 21: "PC1", 22: "PA2", 23: "PC2",
             24: "PC3", 26: "PA21", 27: "PA19", 28: "PA18", 29: "PA7",
             31: "PA8", 32: "PG8", 33: "PA9", 35: "PA10", 36: "PG9",
             37: "PA20", 38: "PG6", 40: "PG7"}
ORANGE_ROLES = {3: "SDA", 5: "SCL", 8: "TX3", 10: "RX3", 11: "RX2",
                13: "TX2", 19: "MOSI", 21: "MISO", 23: "SCLK", 24: "CS",
                27: "SDA1", 28: "SCL1", 38: "TX1", 40: "RX1"}
ORANGE_PUCE = "1c20800.pinctrl"        # contrôleur des ports PA à PG du H3


def _decalage_h3(nom: str) -> int:
    """PA12 → 12, PC4 → 2*32+4, PG8 → 6*32+8 (numéro de ligne Linux)."""
    return (ord(nom[1]) - ord("A")) * 32 + int(nom[2:])


def brochage_carte(nom_cible: str) -> dict:
    """{numéro physique: (nom affiché, cherche, valeur)} pour la carte.

    cherche = "nom"   → ligne retrouvée par son nom ("GPIO17")
    cherche = "puce"  → (étiquette de la puce, numéro de ligne)
    """
    if nom_cible.startswith("RaspberryPi"):
        return {p: (f"GPIO{b}", "nom", f"GPIO{b}")
                for p, b in RASPBERRY_BCM.items()}
    if nom_cible.startswith("OrangePi"):
        return {p: (n, "puce", (ORANGE_PUCE, _decalage_h3(n)))
                for p, n in ORANGE_H3.items()}
    return {}


def roles_carte(nom_cible: str) -> dict:
    return RASPBERRY_ROLES if nom_cible.startswith("RaspberryPi") \
        else ORANGE_ROLES


def alias_carte(nom_cible: str) -> dict:
    """"GPIO17" → 11, "PA7" → 29 (noms de la carte → numéro physique)."""
    return {nom.upper(): p for p, (nom, _, _) in
            brochage_carte(nom_cible).items()}


FONCTIONS_GPIO = ("configurer_pin", "allumer_pin", "eteindre_pin",
                  "basculer_pin", "lire_pin", "configurer_pwm", "regler_pwm")

# ─────────────────────────────────────────────────────────────────────
# Code embarqué dans le programme produit
# ─────────────────────────────────────────────────────────────────────

RUNTIME_GPIO = r'''
# ─── Broches du connecteur 40 broches (Français'Script, carte Linux) ───
import glob as _fs_glob
import threading as _fs_threading

_FS_BROCHES = __BROCHES__
_FS_ALIAS = __ALIAS__
_FS_ALIM = __ALIM__

try:                                    # simulation pilotée par l'IDE
    import _fs_sim                      # (mode Montage)
    _fs_mode = "montage"
except ImportError:
    _fs_sim = None
    try:
        import gpiod as _fs_gpiod
        _fs_mode = "gpiod2" if hasattr(_fs_gpiod, "request_lines") \
            else "gpiod1"
        if not _fs_glob.glob("/dev/gpiochip*"):
            _fs_mode = "console"
    except ImportError:
        _fs_mode = "console"

if _fs_mode == "console":
    print("[simulation] Pas de broches réelles ici : les changements "
          "s'affichent dans la console.")

_fs_lignes = {}                          # physique → objet ligne / requête
_fs_etats = {}                           # physique → 0 / 1 (sorties)
_fs_sens = {}                            # physique → "sortie" / "entree"
_fs_pwm = {}                             # physique → [fréquence, %]
_fs_verrou = _fs_threading.Lock()


def _fs_broche(b):
    if isinstance(b, str):
        k = b.strip().upper()
        if k in _FS_ALIAS:
            b = _FS_ALIAS[k]
        elif k.isdigit():
            b = int(k)
        else:
            raise ValueError(f"broche « {b} » inconnue sur {_FS_CARTE}")
    b = int(b)
    if b in _FS_ALIM:
        raise ValueError(f"la broche {b} du connecteur est {_FS_ALIM[b]} "
                         "(alimentation), pas une entrée/sortie")
    if b not in _FS_BROCHES:
        raise ValueError(f"la broche {b} n'existe pas sur le connecteur "
                         "(1 à 40)")
    return b


def _fs_trouver_puce(cherche, valeur):
    """Renvoie (chemin /dev/gpiochipN, numéro de ligne)."""
    for chemin in sorted(_fs_glob.glob("/dev/gpiochip*")):
        try:
            if _fs_mode == "gpiod2":
                with _fs_gpiod.Chip(chemin) as puce:
                    if cherche == "nom":
                        try:
                            return chemin, puce.line_offset_from_id(valeur)
                        except (OSError, ValueError):
                            continue
                    if puce.get_info().label == valeur[0]:
                        return chemin, valeur[1]
            else:
                puce = _fs_gpiod.Chip(chemin)
                try:
                    if cherche == "nom":
                        for i in range(puce.num_lines()):
                            if puce.get_line(i).name() == valeur:
                                return chemin, i
                    elif puce.label() == valeur[0]:
                        return chemin, valeur[1]
                finally:
                    puce.close()
        except (OSError, PermissionError):
            continue
    raise OSError(f"broche introuvable sur cette carte ({valeur}) : "
                  "vérifie le modèle choisi (#cible)")


def _fs_demander(b, sortie, valeur=0):
    """Réserve la ligne de la broche b en entrée ou en sortie."""
    nom, cherche, valeur_cherche = _FS_BROCHES[b]
    ancienne = _fs_lignes.pop(b, None)
    if ancienne is not None:
        try:
            ancienne[0].release()
        except Exception:
            pass
    chemin, decalage = _fs_trouver_puce(cherche, valeur_cherche)
    try:
        if _fs_mode == "gpiod2":
            L = _fs_gpiod.line
            reglage = _fs_gpiod.LineSettings(
                direction=L.Direction.OUTPUT if sortie else L.Direction.INPUT,
                output_value=L.Value.ACTIVE if valeur else L.Value.INACTIVE)
            if not sortie:
                reglage.bias = L.Bias.PULL_UP
            req = _fs_gpiod.request_lines(chemin, consumer="francais_script",
                                          config={decalage: reglage})
            _fs_lignes[b] = (req, decalage)
        else:
            puce = _fs_gpiod.Chip(chemin)
            ligne = puce.get_line(decalage)
            if sortie:
                ligne.request(consumer="francais_script",
                              type=_fs_gpiod.LINE_REQ_DIR_OUT,
                              default_vals=[1 if valeur else 0])
            else:
                drapeaux = getattr(_fs_gpiod, "LINE_REQ_FLAG_BIAS_PULL_UP", 0)
                ligne.request(consumer="francais_script",
                              type=_fs_gpiod.LINE_REQ_DIR_IN, flags=drapeaux)
            _fs_lignes[b] = (ligne, None)
    except PermissionError:
        raise PermissionError(
            "accès aux broches refusé : lance « Préparer la carte » depuis "
            "Français'Script (droits du groupe gpio), puis redémarre la carte")


def _fs_ecrire(b, v):
    v = 1 if v else 0
    avant = _fs_etats.get(b)
    _fs_etats[b] = v
    if _fs_mode == "montage":
        _fs_sim.ecrire(b, v)
    elif _fs_mode == "console":
        if avant == v:
            return                       # seulement les changements
        print(f"[simulation] broche {b} ({_FS_BROCHES[b][0]}) → "
              f"{'allumée' if v else 'éteinte'}")
    else:
        if b not in _fs_lignes or _fs_sens.get(b) != "sortie":
            _fs_sens[b] = "sortie"
            _fs_demander(b, True, v)
            return
        obj, decalage = _fs_lignes[b]
        if _fs_mode == "gpiod2":
            L = _fs_gpiod.line
            obj.set_value(decalage, L.Value.ACTIVE if v else L.Value.INACTIVE)
        else:
            obj.set_value(v)


def configurer_pin(broche, mode="sortie"):
    b = _fs_broche(broche)
    sortie = str(mode).lower().startswith("s")
    _fs_sens[b] = "sortie" if sortie else "entree"
    if _fs_mode in ("gpiod1", "gpiod2"):
        _fs_demander(b, sortie, 0)
    elif _fs_mode == "montage":
        _fs_sim.configurer(b, "sortie" if sortie else "entree")
    if sortie:
        _fs_etats[b] = 0


def allumer_pin(broche):
    _fs_pwm.pop(_fs_broche(broche), None)
    _fs_ecrire(_fs_broche(broche), 1)


def eteindre_pin(broche):
    _fs_pwm.pop(_fs_broche(broche), None)
    _fs_ecrire(_fs_broche(broche), 0)


def basculer_pin(broche):
    b = _fs_broche(broche)
    _fs_ecrire(b, 0 if _fs_etats.get(b, 0) else 1)


def lire_pin(broche):
    b = _fs_broche(broche)
    if _fs_mode == "montage":
        return _fs_sim.lire(b)
    if _fs_mode == "console":
        return _fs_etats.get(b, 1)           # bouton relâché (tirage à 1)
    if b not in _fs_lignes or _fs_sens.get(b) != "entree":
        _fs_sens[b] = "entree"
        _fs_demander(b, False)
    obj, decalage = _fs_lignes[b]
    if _fs_mode == "gpiod2":
        return 1 if obj.get_value(decalage) == _fs_gpiod.line.Value.ACTIVE \
            else 0
    return obj.get_value()


# PWM logiciel : un fil par broche (convient aux LED et aux moteurs lents)
def _fs_boucle_pwm(b):
    import time as _t
    while b in _fs_pwm:
        freq, pc = _fs_pwm.get(b, (100, 0))
        periode = 1.0 / max(1, min(freq, 2000))
        if pc <= 0:
            _fs_ecrire_brut(b, 0); _t.sleep(periode)
        elif pc >= 100:
            _fs_ecrire_brut(b, 1); _t.sleep(periode)
        else:
            _fs_ecrire_brut(b, 1); _t.sleep(periode * pc / 100)
            _fs_ecrire_brut(b, 0); _t.sleep(periode * (100 - pc) / 100)


def _fs_ecrire_brut(b, v):
    if _fs_mode in ("gpiod1", "gpiod2"):
        _fs_ecrire(b, v)


def configurer_pwm(broche, frequence=100):
    b = _fs_broche(broche)
    configurer_pin(b, "sortie")
    deja = b in _fs_pwm
    _fs_pwm[b] = [frequence, _fs_pwm.get(b, [0, 0])[1]]
    if not deja and _fs_mode in ("gpiod1", "gpiod2"):
        _fs_threading.Thread(target=_fs_boucle_pwm, args=(b,),
                             daemon=True).start()


def regler_pwm(broche, pourcentage):
    b = _fs_broche(broche)
    if b not in _fs_pwm:
        configurer_pwm(b)
    pc = max(0, min(100, pourcentage))
    avant = _fs_pwm[b][1]
    _fs_pwm[b][1] = pc
    if _fs_mode == "montage":
        _fs_sim.pwm(b, pc)
    elif _fs_mode == "console" and avant != pc:
        print(f"[simulation] broche {b} ({_FS_BROCHES[b][0]}) → PWM {pc} %")
'''

RUNTIME_ATTENDRE_MONTAGE = r'''
if _fs_mode == "montage":                # l'IDE peut arrêter la simulation
    def _fs_attendre(ms):
        _fs_sim.attendre(ms)
'''


class BackendLinux(BackendPC):
    """Français'Script → Python 3 pour cartes Linux à connecteur 40 broches."""

    nom = "Carte Linux"
    extension_sortie = ".py"

    def compiler(self, programme):
        resultat = ResultatCompilation(succes=True, extension=".py")
        erreurs = self._verifier_broches(programme)
        if erreurs:
            for e in erreurs:
                resultat.ajouter_erreur(e)
            return resultat
        try:
            self._variables_programme = variables_programme(programme)
            fonctions = self._generer_fonctions(programme)
            self.utilise_gui = any(f"{w}(" in fonctions for w in WIDGETS_PC)
            code = self._generer_prelude(programme)
            code = code.replace("Backend : PC (Python 3)",
                                "Backend : carte Linux (Python 3 + libgpiod)")
            code += f"_FS_CARTE = {self.cible.modele!r}\n"
            if any(f"{f}(" in fonctions for f in FONCTIONS_GPIO):
                code += self._runtime_gpio() + RUNTIME_ATTENDRE_MONTAGE
            if self.utilise_gui:
                code += RUNTIME_GUI
            if any(f"{f}(" in fonctions for f in FONCTIONS_SERIE):
                code += RUNTIME_SERIE
            if any(f"{f}(" in fonctions for f in FONCTIONS_SAUVEGARDE):
                code += RUNTIME_SAUVEGARDE
            code += self._generer_constantes(programme)
            code += fonctions
            code += self._generer_main(programme)
            resultat.code_source = code
            resultat.metadonnees = {
                "lignes": len(code.splitlines()),
                "cible": self.cible.nom,
                "backend": self.nom,
                "fenetre": self.utilise_gui,
            }
        except Exception as e:
            resultat.ajouter_erreur(f"Erreur de compilation : {e}")
        return resultat

    def _runtime_gpio(self) -> str:
        broches = brochage_carte(self.cible.nom)
        return (RUNTIME_GPIO
                .replace("__BROCHES__", repr(broches))
                .replace("__ALIAS__", repr(alias_carte(self.cible.nom)))
                .replace("__ALIM__", repr(ALIMENTATIONS)))

    # ── vérification des broches à la compilation ──────────────────
    def _verifier_broches(self, programme) -> list:
        broches = brochage_carte(self.cible.nom)
        alias = alias_carte(self.cible.nom)
        constantes = {}
        for nom, v in (programme.constantes or {}).items():
            if isinstance(v, (Nombre, Chaine)):
                constantes[nom] = v.valeur
        erreurs = []

        def valeur(arg):
            if isinstance(arg, (Nombre, Chaine)):
                return arg.valeur
            if isinstance(arg, Identifiant) and arg.nom in constantes:
                return constantes[arg.nom]
            return None

        def controler(appel):
            if appel.nom not in FONCTIONS_GPIO or not appel.arguments:
                return
            v = valeur(appel.arguments[0])
            if v is None:
                return
            ligne = getattr(appel, "ligne", None)
            ou = f" (ligne {ligne})" if ligne else ""
            if isinstance(v, str):
                k = v.strip().upper()
                if k.isdigit():
                    v = int(k)
                elif k in alias:
                    return
                else:
                    exemple = "\"GPIO17\"" if self.cible.nom.startswith(
                        "RaspberryPi") else "\"PA7\""
                    erreurs.append(
                        f"Broche « {v} » inconnue sur {self.cible.modele}{ou}"
                        f" : écris le numéro sur le connecteur (1 à 40) ou "
                        f"le nom de la carte, par exemple {exemple}")
                    return
            if isinstance(v, float) and v.is_integer():
                v = int(v)
            if v in ALIMENTATIONS:
                erreurs.append(
                    f"La broche {v} du connecteur est {ALIMENTATIONS[v]} "
                    f"(alimentation){ou} : choisis une broche d'entrée/sortie")
            elif v not in broches:
                erreurs.append(f"La broche {v} n'existe pas sur le "
                               f"connecteur 40 broches{ou}")

        def parcourir(noeud):
            if isinstance(noeud, AppelFonction):
                controler(noeud)
            if isinstance(noeud, list):
                for x in noeud:
                    parcourir(x)
            elif hasattr(noeud, "__dict__"):
                for x in vars(noeud).values():
                    if isinstance(x, (list,)) or hasattr(x, "__dict__"):
                        parcourir(x)

        parcourir(programme.fonctions)
        return erreurs
