"""
Français'Script v8 — Arbre Syntaxique Abstrait (AST)
=====================================================

Représentation de la structure d'un programme après parsing.
Chaque backend (PC, ESP32, PIC) transforme cet AST en code natif.

L'AST est une structure INDÉPENDANTE de la cible : peu importe qu'on
compile vers Python, MicroPython ou MPASM, c'est le même AST.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Union


# ═════════════════════════════════════════════════════════════════════
# NŒUDS DE BASE
# ═════════════════════════════════════════════════════════════════════

@dataclass
class Noeud:
    """Racine de tous les nœuds AST."""
    ligne: int = 0  # ligne source pour messages d'erreur

    def enfants(self) -> list['Noeud']:
        """Retourne les nœuds enfants (pour parcours de l'arbre)."""
        return []


# ═════════════════════════════════════════════════════════════════════
# EXPRESSIONS
# ═════════════════════════════════════════════════════════════════════

@dataclass
class Expression(Noeud):
    """Racine de toutes les expressions."""
    pass


@dataclass
class Nombre(Expression):
    """Un nombre littéral : 42, 3.14, -5"""
    valeur: Union[int, float] = 0

    def __repr__(self):
        return f"Nombre({self.valeur})"


@dataclass
class Chaine(Expression):
    """Un texte littéral : "Bonjour" """
    valeur: str = ""

    def __repr__(self):
        return f'Chaine("{self.valeur}")'


@dataclass
class Booleen(Expression):
    """Une valeur booléenne : vrai / faux"""
    valeur: bool = False

    def __repr__(self):
        return f"Booleen({self.valeur})"


@dataclass
class Identifiant(Expression):
    """Le nom d'une variable ou constante : x, LED, vitesse"""
    nom: str = ""

    def __repr__(self):
        return f"Id({self.nom})"


@dataclass
class OpBinaire(Expression):
    """Opération binaire : a + b, x == y, i < 10"""
    gauche: Expression = None
    operateur: str = ""  # +, -, *, /, ==, !=, <, >, <=, >=, et, ou
    droite: Expression = None

    def enfants(self):
        return [self.gauche, self.droite]

    def __repr__(self):
        return f"({self.gauche} {self.operateur} {self.droite})"


@dataclass
class OpUnaire(Expression):
    """Opération unaire : -x, non vrai"""
    operateur: str = ""  # -, non
    operande: Expression = None

    def enfants(self):
        return [self.operande]

    def __repr__(self):
        return f"({self.operateur}{self.operande})"


@dataclass
class AppelFonction(Expression):
    """Appel de fonction : allumer_pin(0), calculer(a, b)"""
    nom: str = ""
    arguments: list[Expression] = field(default_factory=list)

    def enfants(self):
        return list(self.arguments)

    def __repr__(self):
        args = ", ".join(repr(a) for a in self.arguments)
        return f"{self.nom}({args})"


@dataclass
class Liste(Expression):
    """Liste littérale : [1, 2, 3]"""
    elements: list[Expression] = field(default_factory=list)

    def enfants(self):
        return list(self.elements)


@dataclass
class AccesIndex(Expression):
    """Accès par index : ma_liste[0]"""
    conteneur: Expression = None
    index: Expression = None

    def enfants(self):
        return [self.conteneur, self.index]


# ═════════════════════════════════════════════════════════════════════
# INSTRUCTIONS
# ═════════════════════════════════════════════════════════════════════

@dataclass
class Instruction(Noeud):
    """Racine de toutes les instructions."""
    pass


@dataclass
class Assignation(Instruction):
    """Affectation : x = 5, LED = 0"""
    cible: str = ""
    valeur: Expression = None

    def enfants(self):
        return [self.valeur] if self.valeur else []

    def __repr__(self):
        return f"{self.cible} = {self.valeur}"


@dataclass
class Si(Instruction):
    """Structure conditionnelle : si ... alors ... [sinon ...] fin"""
    condition: Expression = None
    corps_si: list[Instruction] = field(default_factory=list)
    corps_sinon: list[Instruction] = field(default_factory=list)

    def enfants(self):
        return [self.condition] + list(self.corps_si) + list(self.corps_sinon)


@dataclass
class TantQue(Instruction):
    """Boucle : tantque condition faire ... fin"""
    condition: Expression = None
    corps: list[Instruction] = field(default_factory=list)

    def enfants(self):
        return [self.condition] + list(self.corps)


@dataclass
class Pour(Instruction):
    """Boucle numérique : pour i de 0 à 10 faire ... fin"""
    variable: str = ""
    debut: Expression = None
    fin: Expression = None
    pas: Expression = None  # optionnel
    corps: list[Instruction] = field(default_factory=list)

    def enfants(self):
        e = [self.debut, self.fin]
        if self.pas:
            e.append(self.pas)
        e += list(self.corps)
        return e


@dataclass
class ExpressionInstruction(Instruction):
    """Une expression utilisée comme instruction (ex: appel de fonction)."""
    expression: Expression = None

    def enfants(self):
        return [self.expression]


@dataclass
class Retour(Instruction):
    """Retour d'une fonction : retourner 42"""
    valeur: Optional[Expression] = None

    def enfants(self):
        return [self.valeur] if self.valeur else []


# ═════════════════════════════════════════════════════════════════════
# DÉFINITIONS
# ═════════════════════════════════════════════════════════════════════

@dataclass
class DefinitionFonction(Noeud):
    """Définition de fonction : fonction nom(param1, param2) ... fin"""
    nom: str = ""
    parametres: list[str] = field(default_factory=list)
    corps: list[Instruction] = field(default_factory=list)

    def enfants(self):
        return list(self.corps)

    def est_evenement(self) -> bool:
        """Une fonction spéciale comme au_demarrage() ou au_toujours()."""
        evts = {"au_demarrage", "au_toujours", "au_clic",
                "au_message_OSC", "au_interruption"}
        return self.nom in evts or self.nom.startswith("au_")


@dataclass
class Programme(Noeud):
    """Racine d'un programme Français'Script complet."""
    cible: str = "PC"  # cible de compilation (directive #cible)
    horloge: Optional[int] = None  # fréquence (directive #horloge)
    constantes: dict[str, Expression] = field(default_factory=dict)
    fonctions: list[DefinitionFonction] = field(default_factory=list)
    instructions_globales: list[Instruction] = field(default_factory=list)

    def enfants(self):
        return list(self.fonctions) + list(self.instructions_globales)

    def trouver_fonction(self, nom: str) -> Optional[DefinitionFonction]:
        """Cherche une fonction par nom."""
        for f in self.fonctions:
            if f.nom == nom:
                return f
        return None

    def a_demarrage(self) -> bool:
        return self.trouver_fonction("au_demarrage") is not None

    def a_boucle(self) -> bool:
        return self.trouver_fonction("au_toujours") is not None


# ═════════════════════════════════════════════════════════════════════
# UTILITAIRES DE PARCOURS
# ═════════════════════════════════════════════════════════════════════

def parcourir(noeud: Noeud, visiteur):
    """
    Parcourt récursivement l'AST en appelant visiteur(noeud) sur chaque nœud.
    Utile pour la validation et l'analyse.
    """
    if noeud is None:
        return
    visiteur(noeud)
    for enfant in noeud.enfants():
        if enfant is not None:
            parcourir(enfant, visiteur)


def collecter_appels_fonctions(noeud: Noeud) -> list[AppelFonction]:
    """Retourne tous les appels de fonctions dans un sous-arbre."""
    appels = []

    def visiter(n):
        if isinstance(n, AppelFonction):
            appels.append(n)

    parcourir(noeud, visiter)
    return appels


def collecter_variables_utilisees(noeud: Noeud) -> set[str]:
    """Retourne l'ensemble des noms de variables utilisés."""
    noms = set()

    def visiter(n):
        if isinstance(n, Identifiant):
            noms.add(n.nom)
        elif isinstance(n, Assignation):
            noms.add(n.cible)

    parcourir(noeud, visiter)
    return noms


if __name__ == "__main__":
    # Test rapide : construction manuelle d'un AST
    prog = Programme(
        cible="PIC16F84A",
        horloge=4_000_000,
        constantes={"LED": Nombre(valeur=0), "DELAI": Nombre(valeur=500)},
        fonctions=[
            DefinitionFonction(
                nom="au_demarrage",
                corps=[
                    ExpressionInstruction(
                        expression=AppelFonction(
                            nom="configurer_pin",
                            arguments=[Identifiant(nom="LED"),
                                       Identifiant(nom="SORTIE")]
                        )
                    )
                ]
            ),
            DefinitionFonction(
                nom="au_toujours",
                corps=[
                    ExpressionInstruction(
                        expression=AppelFonction(
                            nom="basculer_pin",
                            arguments=[Identifiant(nom="LED")]
                        )
                    ),
                    ExpressionInstruction(
                        expression=AppelFonction(
                            nom="attendre",
                            arguments=[Identifiant(nom="DELAI")]
                        )
                    )
                ]
            )
        ]
    )

    print(f"Programme cible: {prog.cible}")
    print(f"Horloge: {prog.horloge} Hz")
    print(f"Constantes: {list(prog.constantes.keys())}")
    print(f"Fonctions: {[f.nom for f in prog.fonctions]}")

    appels = collecter_appels_fonctions(prog)
    print(f"\nAppels de fonctions ({len(appels)}):")
    for a in appels:
        print(f"  • {a}")

    vars_util = collecter_variables_utilisees(prog)
    print(f"\nVariables utilisées: {vars_util}")
