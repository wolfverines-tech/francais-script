"""
Français'Script v8 — Interface Backend
========================================

Tous les backends de compilation dérivent de cette classe.
Un backend transforme un AST en code natif d'une plateforme
(Python, MicroPython, MPASM...).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional
from ..noyau.arbre import Programme
from ..noyau.cible import Cible


@dataclass
class ResultatCompilation:
    """Résultat produit par un backend."""
    succes: bool
    code_source: str = ""  # code généré (Python, MPASM, etc.)
    fichier_sortie: str = ""  # chemin du fichier final
    extension: str = ".txt"  # extension du fichier
    metadonnees: dict = field(default_factory=dict)
    erreurs: list[str] = field(default_factory=list)
    avertissements: list[str] = field(default_factory=list)

    def ajouter_erreur(self, msg: str):
        self.erreurs.append(msg)
        self.succes = False

    def ajouter_avertissement(self, msg: str):
        self.avertissements.append(msg)


class BackendBase(ABC):
    """
    Interface de base pour tous les backends.

    Un backend implémente :
    - compiler() : AST → code natif
    - fonctions_natives() : liste des fonctions dispos
    - flasher() : envoie le code sur le hardware (si applicable)
    """

    nom: str = "base"
    cibles_supportees: list[str] = []
    extension_sortie: str = ".txt"

    def __init__(self, cible: Cible):
        self.cible = cible

    @abstractmethod
    def compiler(self, programme: Programme) -> ResultatCompilation:
        """
        Compile un programme AST en code natif.
        Doit être implémenté par chaque backend.
        """
        pass

    def flasher(self, resultat: ResultatCompilation) -> bool:
        """
        Envoie le code compilé sur le hardware.
        Par défaut : rien à flasher (comme le backend PC).
        """
        return True

    def fonctions_natives(self) -> list[str]:
        """
        Retourne la liste des fonctions natives disponibles.
        Par défaut, utilise le catalogue de la cible.
        """
        return self.cible.fonctions_natives()

    def widgets_disponibles(self) -> list[str]:
        """Widgets disponibles pour le designer."""
        return self.cible.capacites.widgets_disponibles


# ─────────────────────────────────────────────────────────────
# Registre des backends
# ─────────────────────────────────────────────────────────────

_BACKENDS = {}


def enregistrer_backend(nom: str, classe: type):
    """Enregistre un backend dans le registre."""
    _BACKENDS[nom] = classe


def obtenir_backend(cible: Cible) -> Optional[BackendBase]:
    """
    Instancie le backend approprié pour une cible.
    Import différé pour éviter les imports circulaires.
    """
    # Imports différés
    if cible.backend == "backend_pc":
        from .backend_pc import BackendPC
        return BackendPC(cible)
    elif cible.backend == "backend_esp32":
        from .backend_esp32 import BackendESP32
        return BackendESP32(cible)
    elif cible.backend == "backend_pic16":
        from .backend_pic16 import BackendPIC16
        return BackendPIC16(cible)
    elif cible.backend == "backend_picaxe":
        from .backend_picaxe import BackendPICAXE
        return BackendPICAXE(cible)
    elif cible.backend == "backend_linux":
        from .backend_linux import BackendLinux
        return BackendLinux(cible)
    elif cible.backend == "backend_pic12":
        # 12F675 / 12F683 : cœur mid-range 14 bits → même backend que les
        # 16F. 12F508 : cœur baseline 12 bits, pas encore géré.
        from .pic16_puces import PUCES
        if cible.nom in PUCES:
            from .backend_pic16 import BackendPIC16
            return BackendPIC16(cible)
        return None
    else:
        return None


# ═════════════════════════════════════════════════════════════════════
# PORTÉE DES VARIABLES (commun aux backends Python / MicroPython)
# ═════════════════════════════════════════════════════════════════════
# Règle Français'Script : les variables définies au niveau du programme
# ou dans au_demarrage() sont les « variables du programme », partagées
# par toutes les fonctions. Les autres sont locales ; les paramètres
# d'une fonction restent toujours locaux.

def noms_affectes(instructions) -> set:
    """Noms affectés dans un bloc (y compris dans si / tantque / pour)."""
    from ..noyau.arbre import Assignation, Si, TantQue, Pour
    noms = set()
    for instr in instructions:
        if isinstance(instr, Assignation):
            noms.add(instr.cible)
        elif isinstance(instr, Si):
            noms |= noms_affectes(instr.corps_si)
            noms |= noms_affectes(instr.corps_sinon)
        elif isinstance(instr, TantQue):
            noms |= noms_affectes(instr.corps)
        elif isinstance(instr, Pour):
            noms.add(instr.variable)
            noms |= noms_affectes(instr.corps)
    return noms


def variables_programme(programme) -> set:
    noms = set(programme.constantes) | noms_affectes(
        programme.instructions_globales)
    # au_demarrage et le bloc « Interface » du Designer (creer_interface)
    # préparent le programme : leurs variables sont partagées
    for nom in ("au_demarrage", "creer_interface"):
        f = programme.trouver_fonction(nom)
        if f:
            noms |= noms_affectes(f.corps)
    return noms


def declaration_globale(fonction, variables: set) -> str:
    """Ligne « global … » à placer en tête de la fonction (ou "")."""
    noms = noms_affectes(fonction.corps)
    if fonction.nom not in ("au_demarrage", "creer_interface"):
        noms &= variables
    noms -= set(fonction.parametres)
    return f"global {', '.join(sorted(noms))}" if noms else ""


def litteral_texte(valeur: str) -> str:
    """Texte Français'Script → littéral Python/MicroPython valide.

    Échappe \\, les guillemets, les sauts de ligne et les caractères de
    contrôle (ex. "OK\\r\\n" pour un port série) ; garde les accents."""
    speciaux = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\r": "\\r",
                "\t": "\\t"}
    sortie = []
    for c in valeur:
        if c in speciaux:
            sortie.append(speciaux[c])
        elif ord(c) < 32 or ord(c) == 127:
            sortie.append(f"\\x{ord(c):02x}")
        else:
            sortie.append(c)
    return '"' + "".join(sortie) + '"'


def borne_pour(fin: str, pas_noeud, pas: str) -> str:
    """Borne exclusive de range() pour « pour … de a à b [pas p] » (b inclus).
    Pas positif : b + 1 ; négatif : b − 1 ; inconnu : décidé à l'exécution."""
    from ..noyau.arbre import Nombre, OpUnaire
    if pas_noeud is None:
        return f"({fin}) + 1"
    signe = None
    if isinstance(pas_noeud, Nombre):
        signe = 1 if pas_noeud.valeur > 0 else -1
    elif isinstance(pas_noeud, OpUnaire) and pas_noeud.operateur == "-" and \
            isinstance(pas_noeud.operande, Nombre):
        signe = -1 if pas_noeud.operande.valeur > 0 else 1
    if signe is not None:
        return f"({fin}) {'+' if signe > 0 else '-'} 1"
    return f"({fin}) + (1 if ({pas}) > 0 else -1)"
