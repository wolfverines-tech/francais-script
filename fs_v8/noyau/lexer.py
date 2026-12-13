"""
Français'Script v8 — Analyseur lexical (Lexer)
================================================

Transforme du texte source .fsp en une séquence de jetons (tokens).

Nouveautés v8 :
- Directive #cible reconnue
- Directive #horloge reconnue
- Meilleure gestion des erreurs avec ligne/colonne
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import Optional


class TypeJeton(Enum):
    """Types de jetons du langage Français'Script."""

    # Littéraux
    NOMBRE = auto()        # 42, 3.14, -5
    CHAINE = auto()        # "Bonjour"
    IDENTIFIANT = auto()   # x, LED, mon_var

    # Mots-clés du langage
    FONCTION = auto()      # fonction
    FIN = auto()           # fin
    SI = auto()            # si
    ALORS = auto()         # alors
    SINON = auto()         # sinon
    TANTQUE = auto()       # tantque
    FAIRE = auto()         # faire
    POUR = auto()          # pour
    DE = auto()            # de
    A = auto()             # à (ou "a" en ASCII)
    PAS = auto()           # pas (increment)
    RETOURNER = auto()     # retourner
    VRAI = auto()          # vrai
    FAUX = auto()          # faux
    ET = auto()            # et
    OU = auto()            # ou
    NON = auto()           # non

    # Directives
    DIRECTIVE_CIBLE = auto()    # #cible
    DIRECTIVE_HORLOGE = auto()  # #horloge

    # Opérateurs
    PLUS = auto()          # +
    MOINS = auto()         # -
    FOIS = auto()          # *
    DIVISE = auto()        # /
    MODULO = auto()        # %
    EGAL = auto()          # = (assignation)
    EGAL_EGAL = auto()     # == (comparaison)
    DIFF = auto()          # != ou <>
    INF = auto()           # <
    SUP = auto()           # >
    INF_EGAL = auto()      # <=
    SUP_EGAL = auto()      # >=

    # Ponctuation
    PAR_OUVR = auto()      # (
    PAR_FERM = auto()      # )
    CROCHET_OUVR = auto()  # [
    CROCHET_FERM = auto()  # ]
    VIRGULE = auto()       # ,
    POINT = auto()         # .

    # Structurel
    NOUVELLE_LIGNE = auto()  # fin de ligne
    FIN_FICHIER = auto()     # fin du fichier


# ─────────────────────────────────────────────────────────────────────
# Table des mots-clés (français)
# ─────────────────────────────────────────────────────────────────────

MOTS_CLES = {
    "fonction": TypeJeton.FONCTION,
    "fin": TypeJeton.FIN,
    "si": TypeJeton.SI,
    "alors": TypeJeton.ALORS,
    "sinon": TypeJeton.SINON,
    "tantque": TypeJeton.TANTQUE,
    "tant_que": TypeJeton.TANTQUE,
    "faire": TypeJeton.FAIRE,
    "pour": TypeJeton.POUR,
    "de": TypeJeton.DE,
    "à": TypeJeton.A,
    # Note: "a" seul n'est PAS un mot-clé (pour éviter conflit avec variable "a")
    #        Utiliser "à" avec accent, ou dans "jusqua" en compat
    "pas": TypeJeton.PAS,
    "retourner": TypeJeton.RETOURNER,
    "vrai": TypeJeton.VRAI,
    "faux": TypeJeton.FAUX,
    "et": TypeJeton.ET,
    "ou": TypeJeton.OU,
    "non": TypeJeton.NON,
}

DIRECTIVES = {
    "#cible": TypeJeton.DIRECTIVE_CIBLE,
    "#horloge": TypeJeton.DIRECTIVE_HORLOGE,
}


@dataclass
class Jeton:
    """Un jeton produit par le lexer."""
    type: TypeJeton
    valeur: str
    ligne: int
    colonne: int

    def __repr__(self):
        return f"Jeton({self.type.name}, '{self.valeur}', L{self.ligne}:C{self.colonne})"


class ErreurLexicale(Exception):
    """Erreur de lecture du source."""

    def __init__(self, message: str, ligne: int, colonne: int):
        self.ligne = ligne
        self.colonne = colonne
        super().__init__(f"Erreur ligne {ligne}, colonne {colonne} : {message}")


class Lexer:
    """
    Analyseur lexical Français'Script.

    Usage :
        lexer = Lexer(source_text)
        jetons = lexer.tokeniser()
    """

    def __init__(self, source: str):
        self.source = source
        self.position = 0
        self.ligne = 1
        self.colonne = 1
        self.jetons: list[Jeton] = []

    # ─────────────────────────────────────────────────────────────
    # Utilitaires de lecture
    # ─────────────────────────────────────────────────────────────

    def _fin(self) -> bool:
        return self.position >= len(self.source)

    def _actuel(self) -> str:
        return self.source[self.position] if not self._fin() else "\0"

    def _regarder(self, offset: int = 1) -> str:
        pos = self.position + offset
        return self.source[pos] if pos < len(self.source) else "\0"

    def _avancer(self) -> str:
        c = self._actuel()
        self.position += 1
        if c == "\n":
            self.ligne += 1
            self.colonne = 1
        else:
            self.colonne += 1
        return c

    def _correspond(self, attendu: str) -> bool:
        """Consomme le caractère s'il correspond."""
        if self._actuel() == attendu:
            self._avancer()
            return True
        return False

    # ─────────────────────────────────────────────────────────────
    # Tokenisation principale
    # ─────────────────────────────────────────────────────────────

    def tokeniser(self) -> list[Jeton]:
        """Point d'entrée : produit la liste de jetons du source."""
        while not self._fin():
            self._sauter_espaces_commentaires()
            if self._fin():
                break

            ligne_debut = self.ligne
            colonne_debut = self.colonne
            c = self._actuel()

            # Nouvelle ligne
            if c == "\n":
                self._avancer()
                # Éviter les doublons de NOUVELLE_LIGNE
                if self.jetons and self.jetons[-1].type != TypeJeton.NOUVELLE_LIGNE:
                    self.jetons.append(Jeton(
                        TypeJeton.NOUVELLE_LIGNE, "\\n",
                        ligne_debut, colonne_debut
                    ))
                continue

            # Directives (#cible, #horloge)
            if c == "#":
                self._lire_directive(ligne_debut, colonne_debut)
                continue

            # Chaînes de caractères
            if c == '"':
                self._lire_chaine(ligne_debut, colonne_debut)
                continue

            # Nombres
            if c.isdigit():
                self._lire_nombre(ligne_debut, colonne_debut)
                continue

            # Identifiants et mots-clés
            if c.isalpha() or c == "_" or ord(c) > 127:  # unicode accents
                self._lire_identifiant(ligne_debut, colonne_debut)
                continue

            # Opérateurs et ponctuation
            self._lire_operateur(ligne_debut, colonne_debut)

        # Marqueur de fin
        self.jetons.append(Jeton(
            TypeJeton.FIN_FICHIER, "", self.ligne, self.colonne
        ))
        return self.jetons

    # ─────────────────────────────────────────────────────────────
    # Sous-fonctions de tokenisation
    # ─────────────────────────────────────────────────────────────

    def _sauter_espaces_commentaires(self):
        """Ignore les espaces, tabs et commentaires (# ... jusqu'à la fin)."""
        while not self._fin():
            c = self._actuel()
            if c in " \t\r":
                self._avancer()
            elif c == "#":
                # Vérifier si c'est une directive (à conserver) ou un commentaire
                if self._est_directive():
                    return  # laisser le tokeniseur principal la lire
                # Sinon, c'est un commentaire jusqu'à la fin de la ligne
                while not self._fin() and self._actuel() != "\n":
                    self._avancer()
            else:
                return

    def _est_directive(self) -> bool:
        """Regarde si le # à la position courante commence une directive."""
        # Doit être en début de ligne (précédé de \n ou début de fichier)
        if self.position > 0 and self.source[self.position - 1] not in "\n":
            # Sauf s'il n'y a que des espaces avant
            i = self.position - 1
            while i >= 0 and self.source[i] in " \t":
                i -= 1
            if i >= 0 and self.source[i] != "\n":
                return False

        # Regarder les caractères qui suivent
        reste = self.source[self.position:self.position + 10]
        for directive in DIRECTIVES:
            if reste.startswith(directive):
                # Doit être suivi d'un espace ou fin
                idx = len(directive)
                if idx >= len(reste) or reste[idx] in " \t\n":
                    return True
        return False

    def _lire_directive(self, ligne: int, colonne: int):
        """Lit une directive : #cible NOM ou #horloge NOMBRE"""
        debut = self.position
        # Lire le nom de la directive (jusqu'à espace)
        while not self._fin() and self._actuel() not in " \t\n":
            self._avancer()
        nom_directive = self.source[debut:self.position]

        if nom_directive not in DIRECTIVES:
            raise ErreurLexicale(
                f"Directive inconnue '{nom_directive}'. "
                f"Directives connues : {', '.join(DIRECTIVES.keys())}",
                ligne, colonne
            )

        # Ajouter le jeton de la directive
        self.jetons.append(Jeton(
            DIRECTIVES[nom_directive], nom_directive, ligne, colonne
        ))

        # Sauter les espaces
        while not self._fin() and self._actuel() in " \t":
            self._avancer()

        # Lire l'argument (identifiant pour #cible, nombre pour #horloge)
        if self._fin() or self._actuel() == "\n":
            raise ErreurLexicale(
                f"Directive {nom_directive} attend un argument",
                self.ligne, self.colonne
            )

        arg_ligne, arg_colonne = self.ligne, self.colonne
        arg_debut = self.position

        if self._actuel().isdigit():
            # Argument numérique (pour #horloge)
            while not self._fin() and (self._actuel().isdigit()
                                       or self._actuel() == "_"):
                self._avancer()
            valeur = self.source[arg_debut:self.position].replace("_", "")
            self.jetons.append(Jeton(
                TypeJeton.NOMBRE, valeur, arg_ligne, arg_colonne
            ))
        else:
            # Argument identifiant (pour #cible)
            while not self._fin() and (self._actuel().isalnum()
                                       or self._actuel() in "_-"):
                self._avancer()
            valeur = self.source[arg_debut:self.position]
            self.jetons.append(Jeton(
                TypeJeton.IDENTIFIANT, valeur, arg_ligne, arg_colonne
            ))

    def _lire_chaine(self, ligne: int, colonne: int):
        """Lit une chaîne "..." avec support des échappements."""
        self._avancer()  # skip "
        debut = self.position
        valeur = ""

        while not self._fin() and self._actuel() != '"':
            c = self._actuel()
            if c == "\\":
                self._avancer()
                c_suivant = self._actuel()
                echappements = {
                    "n": "\n", "t": "\t", "r": "\r",
                    "\\": "\\", '"': '"', "0": "\0"
                }
                if c_suivant in echappements:
                    valeur += echappements[c_suivant]
                    self._avancer()
                else:
                    valeur += c_suivant
                    self._avancer()
            elif c == "\n":
                raise ErreurLexicale(
                    "Saut de ligne dans une chaîne (non fermée)",
                    ligne, colonne
                )
            else:
                valeur += c
                self._avancer()

        if self._fin():
            raise ErreurLexicale(
                "Chaîne non terminée (guillemet fermant manquant)",
                ligne, colonne
            )

        self._avancer()  # skip "
        self.jetons.append(Jeton(TypeJeton.CHAINE, valeur, ligne, colonne))

    def _lire_nombre(self, ligne: int, colonne: int):
        """Lit un entier ou décimal : 42, 3.14, 1_000, 0xFF, 0b1010"""
        debut = self.position
        # bases 16 et 2
        if self._actuel() == "0" and not self._fin() and \
                self._regarder() in ("x", "X", "b", "B"):
            self._avancer(); base = self._avancer().lower()
            valides = "0123456789abcdefABCDEF_" if base == "x" else "01_"
            while not self._fin() and self._actuel() in valides:
                self._avancer()
            brut = self.source[debut + 2:self.position].replace("_", "")
            valeur = str(int(brut, 16 if base == "x" else 2))
            self.jetons.append(Jeton(TypeJeton.NOMBRE, valeur, ligne, colonne))
            return
        while not self._fin() and (self._actuel().isdigit()
                                    or self._actuel() == "_"):
            self._avancer()

        # Partie décimale ?
        if (not self._fin() and self._actuel() == "."
                and self._regarder().isdigit()):
            self._avancer()
            while not self._fin() and self._actuel().isdigit():
                self._avancer()

        valeur = self.source[debut:self.position].replace("_", "")
        self.jetons.append(Jeton(TypeJeton.NOMBRE, valeur, ligne, colonne))

    def _lire_identifiant(self, ligne: int, colonne: int):
        """Lit un identifiant ou mot-clé."""
        debut = self.position
        while not self._fin() and (self._actuel().isalnum()
                                    or self._actuel() == "_"
                                    or ord(self._actuel()) > 127):
            self._avancer()

        valeur = self.source[debut:self.position]

        # Est-ce un mot-clé ?
        if valeur.lower() in MOTS_CLES:
            self.jetons.append(Jeton(
                MOTS_CLES[valeur.lower()], valeur, ligne, colonne
            ))
        else:
            self.jetons.append(Jeton(
                TypeJeton.IDENTIFIANT, valeur, ligne, colonne
            ))

    def _lire_operateur(self, ligne: int, colonne: int):
        """Lit un opérateur ou une ponctuation."""
        c = self._avancer()

        # Opérateurs à 2 caractères
        if c == "=":
            if self._correspond("="):
                self._ajouter(TypeJeton.EGAL_EGAL, "==", ligne, colonne)
            else:
                self._ajouter(TypeJeton.EGAL, "=", ligne, colonne)
        elif c == "!":
            if self._correspond("="):
                self._ajouter(TypeJeton.DIFF, "!=", ligne, colonne)
            else:
                raise ErreurLexicale(f"Caractère inattendu '!'", ligne, colonne)
        elif c == "<":
            if self._correspond("="):
                self._ajouter(TypeJeton.INF_EGAL, "<=", ligne, colonne)
            elif self._correspond(">"):
                self._ajouter(TypeJeton.DIFF, "<>", ligne, colonne)
            else:
                self._ajouter(TypeJeton.INF, "<", ligne, colonne)
        elif c == ">":
            if self._correspond("="):
                self._ajouter(TypeJeton.SUP_EGAL, ">=", ligne, colonne)
            else:
                self._ajouter(TypeJeton.SUP, ">", ligne, colonne)
        elif c == "+":
            self._ajouter(TypeJeton.PLUS, "+", ligne, colonne)
        elif c == "-":
            self._ajouter(TypeJeton.MOINS, "-", ligne, colonne)
        elif c == "*":
            self._ajouter(TypeJeton.FOIS, "*", ligne, colonne)
        elif c == "/":
            self._ajouter(TypeJeton.DIVISE, "/", ligne, colonne)
        elif c == "%":
            self._ajouter(TypeJeton.MODULO, "%", ligne, colonne)
        elif c == "(":
            self._ajouter(TypeJeton.PAR_OUVR, "(", ligne, colonne)
        elif c == ")":
            self._ajouter(TypeJeton.PAR_FERM, ")", ligne, colonne)
        elif c == "[":
            self._ajouter(TypeJeton.CROCHET_OUVR, "[", ligne, colonne)
        elif c == "]":
            self._ajouter(TypeJeton.CROCHET_FERM, "]", ligne, colonne)
        elif c == ",":
            self._ajouter(TypeJeton.VIRGULE, ",", ligne, colonne)
        elif c == ".":
            self._ajouter(TypeJeton.POINT, ".", ligne, colonne)
        else:
            raise ErreurLexicale(f"Caractère inattendu '{c}'", ligne, colonne)

    def _ajouter(self, type: TypeJeton, valeur: str,
                 ligne: int, colonne: int):
        """Raccourci pour ajouter un jeton."""
        self.jetons.append(Jeton(type, valeur, ligne, colonne))


def tokeniser(source: str) -> list[Jeton]:
    """API simple : tokenise une chaîne source."""
    lexer = Lexer(source)
    return lexer.tokeniser()


if __name__ == "__main__":
    # Démonstration
    SOURCE_TEST = """
# Programme clignotant PIC
#cible PIC16F84A
#horloge 4000000

LED = 0
DELAI = 500  # millisecondes

fonction au_demarrage()
    configurer_pin(LED, SORTIE)
    eteindre_pin(LED)
fin

fonction au_toujours()
    si lire_pin(1) == vrai alors
        basculer_pin(LED)
        attendre(DELAI)
    fin
fin
"""

    print("═" * 60)
    print("  TEST DU LEXER v8")
    print("═" * 60)
    print(f"\nSource ({len(SOURCE_TEST)} caractères):")
    print("-" * 60)
    print(SOURCE_TEST)
    print("-" * 60)

    try:
        jetons = tokeniser(SOURCE_TEST)
        print(f"\n✓ Tokenisation réussie : {len(jetons)} jetons\n")

        # Afficher jetons non-triviaux
        for j in jetons:
            if j.type not in (TypeJeton.NOUVELLE_LIGNE, TypeJeton.FIN_FICHIER):
                print(f"  {j}")

    except ErreurLexicale as e:
        print(f"\n✗ Erreur : {e}")
