"""
Français'Script v8 — Analyseur syntaxique (Parseur)
=====================================================

Transforme la liste de jetons produite par le lexer en un AST.

Grammaire simplifiée :
    programme    ::= directives* (constante | fonction)*
    directives   ::= #cible ID | #horloge NOMBRE
    constante    ::= ID = expression
    fonction     ::= "fonction" ID "(" params? ")" corps "fin"
    params       ::= ID ("," ID)*
    corps        ::= instruction*
    instruction  ::= assignation | si | tantque | pour | retour | appel
    assignation  ::= ID "=" expression
    si           ::= "si" expression "alors" corps ("sinon" corps)? "fin"
    tantque      ::= "tantque" expression "faire" corps "fin"
    pour         ::= "pour" ID "de" expr "à" expr ("pas" expr)? "faire" corps "fin"
    expression   ::= comparaison (("et"|"ou") comparaison)*
    comparaison  ::= addition (("=="|"!="|"<"|">"|"<="|">=") addition)?
    addition     ::= multiplication (("+"|"-") multiplication)*
    multiplication ::= unaire (("*"|"/"|"%") unaire)*
    unaire       ::= ("-"|"non") unaire | primaire
    primaire     ::= NOMBRE | CHAINE | ID | "vrai" | "faux"
                   | "(" expression ")"
                   | ID "(" args? ")"     (appel)
                   | "[" args? "]"        (liste)
"""
from __future__ import annotations

from typing import Optional
from .lexer import Jeton, TypeJeton, tokeniser, ErreurLexicale
from .arbre import (
    Programme, DefinitionFonction, Instruction, Expression,
    Assignation, Si, TantQue, Pour, Retour, ExpressionInstruction,
    Nombre, Chaine, Booleen, Identifiant, OpBinaire, OpUnaire,
    AppelFonction, Liste, AccesIndex
)


class ErreurSyntaxique(Exception):
    """Erreur de syntaxe pendant le parsing."""

    def __init__(self, message: str, jeton: Optional[Jeton] = None):
        if jeton:
            self.ligne = jeton.ligne
            self.colonne = jeton.colonne
            super().__init__(
                f"Erreur syntaxique ligne {jeton.ligne}, "
                f"colonne {jeton.colonne} : {message} "
                f"(près de '{jeton.valeur}')"
            )
        else:
            self.ligne = 0
            self.colonne = 0
            super().__init__(f"Erreur syntaxique : {message}")


class Parseur:
    """
    Analyseur syntaxique Français'Script.

    Usage :
        jetons = tokeniser(source)
        parseur = Parseur(jetons)
        programme = parseur.parser()
    """

    def __init__(self, jetons: list[Jeton]):
        # Filtrer les NOUVELLE_LIGNE (on n'en a plus besoin après le lexer)
        self.jetons = [j for j in jetons if j.type != TypeJeton.NOUVELLE_LIGNE]
        self.position = 0

    # ─────────────────────────────────────────────────────────────
    # Utilitaires de navigation
    # ─────────────────────────────────────────────────────────────

    def _actuel(self) -> Jeton:
        return self.jetons[self.position]

    def _regarder(self, offset: int = 1) -> Jeton:
        pos = self.position + offset
        if pos < len(self.jetons):
            return self.jetons[pos]
        return self.jetons[-1]  # FIN_FICHIER

    def _fin(self) -> bool:
        return self._actuel().type == TypeJeton.FIN_FICHIER

    def _est(self, *types: TypeJeton) -> bool:
        return self._actuel().type in types

    def _avancer(self) -> Jeton:
        j = self._actuel()
        if not self._fin():
            self.position += 1
        return j

    def _consommer(self, type: TypeJeton, message: str) -> Jeton:
        """Consomme un jeton du type attendu ou lève une erreur."""
        if self._est(type):
            return self._avancer()
        raise ErreurSyntaxique(
            f"{message} (attendu: {type.name}, trouvé: {self._actuel().type.name})",
            self._actuel()
        )

    # ─────────────────────────────────────────────────────────────
    # Point d'entrée
    # ─────────────────────────────────────────────────────────────

    def parser(self) -> Programme:
        """Parse la liste de jetons en un programme complet."""
        programme = Programme(cible="PC")  # cible par défaut

        # 1. Directives (en haut du fichier)
        while self._est(TypeJeton.DIRECTIVE_CIBLE, TypeJeton.DIRECTIVE_HORLOGE):
            self._parser_directive(programme)

        # 2. Constantes et fonctions
        while not self._fin():
            if self._est(TypeJeton.FONCTION):
                fonction = self._parser_fonction()
                programme.fonctions.append(fonction)
            elif self._est(TypeJeton.IDENTIFIANT):
                # « variable X = … » (écriture v9.6+) : le mot variable est facultatif
                if self._actuel().valeur == "variable" and self._regarder().type == TypeJeton.IDENTIFIANT:
                    self._avancer()
                    if self._regarder().type != TypeJeton.EGAL:
                        nom = self._avancer().valeur
                        programme.constantes[nom] = Nombre(valeur=0, ligne=self._actuel().ligne)
                        continue
                # Constante globale : ID = expression
                nom = self._avancer().valeur
                if self._est(TypeJeton.EGAL):
                    self._avancer()
                    valeur = self._parser_expression()
                    programme.constantes[nom] = valeur
                else:
                    raise ErreurSyntaxique(
                        f"Attendu '=' après l'identifiant global '{nom}'",
                        self._actuel()
                    )
            else:
                raise ErreurSyntaxique(
                    f"Attendu une constante ou une fonction",
                    self._actuel()
                )

        return programme

    def _parser_directive(self, programme: Programme):
        """Parse une directive #cible ou #horloge."""
        directive = self._avancer()

        if directive.type == TypeJeton.DIRECTIVE_CIBLE:
            id_jeton = self._consommer(
                TypeJeton.IDENTIFIANT,
                "Attendu le nom de la cible après #cible"
            )
            programme.cible = id_jeton.valeur
        elif directive.type == TypeJeton.DIRECTIVE_HORLOGE:
            nb_jeton = self._consommer(
                TypeJeton.NOMBRE,
                "Attendu la fréquence après #horloge"
            )
            programme.horloge = int(nb_jeton.valeur)

    # ─────────────────────────────────────────────────────────────
    # Fonctions
    # ─────────────────────────────────────────────────────────────

    def _parser_fonction(self) -> DefinitionFonction:
        """Parse une définition de fonction."""
        jeton_fonction = self._avancer()  # 'fonction'
        nom = self._consommer(
            TypeJeton.IDENTIFIANT,
            "Attendu le nom de la fonction"
        ).valeur

        self._consommer(TypeJeton.PAR_OUVR, "Attendu '(' après le nom")

        parametres = []
        if not self._est(TypeJeton.PAR_FERM):
            parametres.append(self._consommer(
                TypeJeton.IDENTIFIANT,
                "Attendu un nom de paramètre"
            ).valeur)
            while self._est(TypeJeton.VIRGULE):
                self._avancer()
                parametres.append(self._consommer(
                    TypeJeton.IDENTIFIANT,
                    "Attendu un nom de paramètre"
                ).valeur)

        self._consommer(TypeJeton.PAR_FERM, "Attendu ')'")

        corps = self._parser_corps({TypeJeton.FIN})
        self._consommer_fin("Attendu 'fin' après le corps")

        return DefinitionFonction(
            nom=nom,
            parametres=parametres,
            corps=corps,
            ligne=jeton_fonction.ligne
        )

    def _consommer_fin(self, message: str) -> Jeton:
        """Consomme « fin », et le mot qui le précise éventuellement sur la même
        ligne : fin si, fin fonction, fin tantque, fin pour, fin selon."""
        j = self._consommer(TypeJeton.FIN, message)
        suivant = self._actuel()
        if suivant.ligne == j.ligne and (
                suivant.type in (TypeJeton.SI, TypeJeton.TANTQUE, TypeJeton.POUR, TypeJeton.FONCTION)
                or (suivant.type == TypeJeton.IDENTIFIANT and suivant.valeur in ("selon", "tant_que"))):
            self._avancer()
        return j

    def _parser_corps(self, terminateurs: set[TypeJeton]) -> list[Instruction]:
        """Parse un corps d'instructions jusqu'à un terminateur."""
        instructions = []
        while not self._fin() and self._actuel().type not in terminateurs:
            instr = self._parser_instruction()
            if instr:
                instructions.append(instr)
        return instructions

    # ─────────────────────────────────────────────────────────────
    # Instructions
    # ─────────────────────────────────────────────────────────────

    def _parser_instruction(self) -> Optional[Instruction]:
        """Parse une instruction."""
        j = self._actuel()

        if j.type == TypeJeton.SI:
            return self._parser_si()
        elif j.type == TypeJeton.TANTQUE:
            return self._parser_tantque()
        elif j.type == TypeJeton.POUR:
            return self._parser_pour()
        elif j.type == TypeJeton.RETOURNER:
            return self._parser_retourner()
        elif j.type == TypeJeton.IDENTIFIANT and j.valeur == "selon" and \
                self._regarder().type not in (TypeJeton.EGAL, TypeJeton.PAR_OUVR):
            return self._parser_selon()
        elif j.type == TypeJeton.IDENTIFIANT and j.valeur == "variable" and \
                self._regarder().type == TypeJeton.IDENTIFIANT:
            self._avancer()
            if self._regarder().type == TypeJeton.EGAL:
                return self._parser_assignation()
            nom = self._avancer()
            return Assignation(cible=nom.valeur, valeur=Nombre(valeur=0, ligne=nom.ligne), ligne=nom.ligne)
        elif j.type == TypeJeton.IDENTIFIANT:
            # Assignation OU appel de fonction
            if self._regarder().type == TypeJeton.EGAL:
                return self._parser_assignation()
            else:
                # C'est une expression (probablement un appel)
                expr = self._parser_expression()
                return ExpressionInstruction(
                    expression=expr,
                    ligne=j.ligne
                )
        else:
            raise ErreurSyntaxique(
                f"Instruction inattendue",
                self._actuel()
            )

    def _parser_assignation(self) -> Assignation:
        """Parse : x = expression"""
        j = self._avancer()  # ID
        self._avancer()  # =
        valeur = self._parser_expression()
        return Assignation(cible=j.valeur, valeur=valeur, ligne=j.ligne)

    def _parser_si(self, fermer: bool = True) -> Si:
        """Parse : si expr alors corps [sinon si expr alors corps]… [sinon corps] fin"""
        j = self._avancer()  # 'si'
        condition = self._parser_expression()
        self._consommer(TypeJeton.ALORS, "Attendu 'alors' après la condition")

        corps_si = self._parser_corps({TypeJeton.SINON, TypeJeton.FIN})

        corps_sinon = []
        if self._est(TypeJeton.SINON):
            s = self._avancer()
            if self._est(TypeJeton.SI) and self._actuel().ligne == s.ligne:
                # « sinon si … alors » : un seul « fin » ferme toute la chaîne
                corps_sinon = [self._parser_si(fermer=False)]
            else:
                corps_sinon = self._parser_corps({TypeJeton.FIN})

        if fermer:
            self._consommer_fin("Attendu 'fin' après 'si'")
        return Si(
            condition=condition,
            corps_si=corps_si,
            corps_sinon=corps_sinon,
            ligne=j.ligne
        )

    def _parser_selon(self) -> Instruction:
        """Parse : selon expr faire / cas v1, v2 / … / sinon (ou autrement) / fin
        Traduit en une chaîne de « si … sinon si … » : tous les backends la comprennent."""
        j = self._avancer()  # 'selon'
        sujet = self._parser_expression()
        self._consommer(TypeJeton.FAIRE, "Attendu 'faire' après 'selon …'")
        branches, defaut = [], []

        def est_cas():
            a = self._actuel()
            return a.type == TypeJeton.IDENTIFIANT and a.valeur in ("cas", "autrement")

        def corps_branche():
            instructions = []
            while not self._fin() and not self._est(TypeJeton.FIN, TypeJeton.SINON) and not est_cas():
                instr = self._parser_instruction()
                if instr:
                    instructions.append(instr)
            return instructions

        while not self._fin() and not self._est(TypeJeton.FIN):
            a = self._actuel()
            if a.type == TypeJeton.IDENTIFIANT and a.valeur == "cas":
                self._avancer()
                valeurs = [self._parser_expression()]
                while self._est(TypeJeton.VIRGULE):
                    self._avancer()
                    valeurs.append(self._parser_expression())
                branches.append((valeurs, corps_branche(), a.ligne))
            elif self._est(TypeJeton.SINON) or (a.type == TypeJeton.IDENTIFIANT and a.valeur == "autrement"):
                self._avancer()
                defaut = corps_branche()
            else:
                raise ErreurSyntaxique("Attendu « cas … » dans un « selon »", a)
        self._consommer_fin("Attendu 'fin' après 'selon'")

        resultat = defaut
        for valeurs, corps, ligne in reversed(branches):
            condition = None
            for v in valeurs:
                test = OpBinaire(gauche=sujet, operateur="==", droite=v, ligne=ligne)
                condition = test if condition is None else OpBinaire(gauche=condition, operateur="ou", droite=test, ligne=ligne)
            resultat = [Si(condition=condition, corps_si=corps, corps_sinon=resultat, ligne=ligne)]
        return resultat[0] if resultat else ExpressionInstruction(expression=sujet, ligne=j.ligne)

    def _parser_tantque(self) -> TantQue:
        """Parse : tantque expr faire corps fin"""
        j = self._avancer()  # 'tantque'
        condition = self._parser_expression()
        self._consommer(TypeJeton.FAIRE, "Attendu 'faire' après la condition")
        corps = self._parser_corps({TypeJeton.FIN})
        self._consommer_fin("Attendu 'fin' après 'tantque'")
        return TantQue(condition=condition, corps=corps, ligne=j.ligne)

    def _parser_pour(self) -> Pour:
        """Parse : pour ID de expr à expr [pas expr] faire corps fin"""
        j = self._avancer()  # 'pour'
        variable = self._consommer(
            TypeJeton.IDENTIFIANT, "Attendu un nom de variable"
        ).valeur
        self._consommer(TypeJeton.DE, "Attendu 'de'")
        debut = self._parser_expression()
        self._consommer(TypeJeton.A, "Attendu 'à' (ou 'a')")
        fin = self._parser_expression()

        pas = None
        if self._est(TypeJeton.PAS):
            self._avancer()
            pas = self._parser_expression()

        self._consommer(TypeJeton.FAIRE, "Attendu 'faire'")
        corps = self._parser_corps({TypeJeton.FIN})
        self._consommer_fin("Attendu 'fin' après 'pour'")

        return Pour(
            variable=variable,
            debut=debut,
            fin=fin,
            pas=pas,
            corps=corps,
            ligne=j.ligne
        )

    def _parser_retourner(self) -> Retour:
        """Parse : retourner [expr]"""
        j = self._avancer()  # 'retourner'
        valeur = None
        # Si le prochain jeton n'est pas un fin/etc, il y a une expression
        if not self._est(TypeJeton.FIN, TypeJeton.FIN_FICHIER):
            valeur = self._parser_expression()
        return Retour(valeur=valeur, ligne=j.ligne)

    # ─────────────────────────────────────────────────────────────
    # Expressions (precedence climbing)
    # ─────────────────────────────────────────────────────────────

    def _parser_expression(self) -> Expression:
        """Parse une expression (niveau : ou logique)."""
        return self._parser_ou()

    def _parser_ou(self) -> Expression:
        """expr ::= et (OU et)*"""
        gauche = self._parser_et()
        while self._est(TypeJeton.OU):
            op = self._avancer().valeur
            droite = self._parser_et()
            gauche = OpBinaire(gauche=gauche, operateur=op, droite=droite)
        return gauche

    def _parser_et(self) -> Expression:
        """et ::= comparaison (ET comparaison)*"""
        gauche = self._parser_comparaison()
        while self._est(TypeJeton.ET):
            op = self._avancer().valeur
            droite = self._parser_comparaison()
            gauche = OpBinaire(gauche=gauche, operateur=op, droite=droite)
        return gauche

    def _parser_comparaison(self) -> Expression:
        """comparaison ::= addition ((== != < > <= >=) addition)?"""
        gauche = self._parser_addition()
        if self._est(TypeJeton.EGAL_EGAL, TypeJeton.DIFF,
                     TypeJeton.INF, TypeJeton.SUP,
                     TypeJeton.INF_EGAL, TypeJeton.SUP_EGAL):
            op = self._avancer().valeur
            droite = self._parser_addition()
            return OpBinaire(gauche=gauche, operateur=op, droite=droite)
        return gauche

    def _parser_addition(self) -> Expression:
        """addition ::= multiplication ((+ | -) multiplication)*"""
        gauche = self._parser_multiplication()
        while self._est(TypeJeton.PLUS, TypeJeton.MOINS):
            op = self._avancer().valeur
            droite = self._parser_multiplication()
            gauche = OpBinaire(gauche=gauche, operateur=op, droite=droite)
        return gauche

    def _parser_multiplication(self) -> Expression:
        """multiplication ::= unaire ((* | / | %) unaire)*"""
        gauche = self._parser_unaire()
        while self._est(TypeJeton.FOIS, TypeJeton.DIVISE, TypeJeton.MODULO):
            op = self._avancer().valeur
            droite = self._parser_unaire()
            gauche = OpBinaire(gauche=gauche, operateur=op, droite=droite)
        return gauche

    def _parser_unaire(self) -> Expression:
        """unaire ::= (- | non) unaire | primaire"""
        if self._est(TypeJeton.MOINS, TypeJeton.NON):
            op = self._avancer().valeur
            operande = self._parser_unaire()
            return OpUnaire(operateur=op, operande=operande)
        return self._parser_primaire()

    def _parser_primaire(self) -> Expression:
        """primaire ::= NOMBRE | CHAINE | ID | vrai | faux | (expr) | ID(...) | [...] """
        j = self._actuel()

        if j.type == TypeJeton.NOMBRE:
            self._avancer()
            valeur = j.valeur
            if "." in valeur:
                return Nombre(valeur=float(valeur), ligne=j.ligne)
            return Nombre(valeur=int(valeur), ligne=j.ligne)

        if j.type == TypeJeton.CHAINE:
            self._avancer()
            return Chaine(valeur=j.valeur, ligne=j.ligne)

        if j.type == TypeJeton.VRAI:
            self._avancer()
            return Booleen(valeur=True, ligne=j.ligne)

        if j.type == TypeJeton.FAUX:
            self._avancer()
            return Booleen(valeur=False, ligne=j.ligne)

        if j.type == TypeJeton.PAR_OUVR:
            self._avancer()
            expr = self._parser_expression()
            self._consommer(TypeJeton.PAR_FERM, "Attendu ')'")
            return expr

        if j.type == TypeJeton.CROCHET_OUVR:
            self._avancer()
            elements = []
            if not self._est(TypeJeton.CROCHET_FERM):
                elements.append(self._parser_expression())
                while self._est(TypeJeton.VIRGULE):
                    self._avancer()
                    elements.append(self._parser_expression())
            self._consommer(TypeJeton.CROCHET_FERM, "Attendu ']'")
            return Liste(elements=elements, ligne=j.ligne)

        if j.type == TypeJeton.IDENTIFIANT:
            nom = self._avancer().valeur

            # Appel de fonction ?
            if self._est(TypeJeton.PAR_OUVR):
                self._avancer()
                arguments = []
                if not self._est(TypeJeton.PAR_FERM):
                    arguments.append(self._parser_expression())
                    while self._est(TypeJeton.VIRGULE):
                        self._avancer()
                        arguments.append(self._parser_expression())
                self._consommer(TypeJeton.PAR_FERM, "Attendu ')'")
                return AppelFonction(
                    nom=nom, arguments=arguments, ligne=j.ligne
                )

            # Accès index : ID[expr]
            if self._est(TypeJeton.CROCHET_OUVR):
                self._avancer()
                index = self._parser_expression()
                self._consommer(TypeJeton.CROCHET_FERM, "Attendu ']'")
                return AccesIndex(
                    conteneur=Identifiant(nom=nom, ligne=j.ligne),
                    index=index,
                    ligne=j.ligne
                )

            # Simple identifiant
            return Identifiant(nom=nom, ligne=j.ligne)

        raise ErreurSyntaxique(f"Expression attendue", j)


def parser(source: str) -> Programme:
    """API simple : source → programme."""
    jetons = tokeniser(source)
    parseur = Parseur(jetons)
    return parseur.parser()


if __name__ == "__main__":
    SOURCE_TEST = """
#cible PIC16F84A
#horloge 4000000

LED = 0
BOUTON = 1
DELAI = 500

fonction au_demarrage()
    configurer_pin(LED, SORTIE)
    configurer_pin(BOUTON, ENTREE)
    eteindre_pin(LED)
fin

fonction au_toujours()
    si lire_pin(BOUTON) == vrai alors
        allumer_pin(LED)
        attendre(DELAI)
        eteindre_pin(LED)
        attendre(DELAI)
    sinon
        eteindre_pin(LED)
    fin
fin
"""

    print("═" * 60)
    print("  TEST DU PARSEUR v8")
    print("═" * 60)

    try:
        programme = parser(SOURCE_TEST)
        print(f"\n✓ Parsing réussi")
        print(f"\n📄 Programme parsé :")
        print(f"  • Cible      : {programme.cible}")
        print(f"  • Horloge    : {programme.horloge} Hz")
        print(f"  • Constantes : {list(programme.constantes.keys())}")
        print(f"  • Fonctions  : {[f.nom for f in programme.fonctions]}")

        for f in programme.fonctions:
            print(f"\n  🔧 fonction {f.nom}({', '.join(f.parametres)})")
            print(f"     {len(f.corps)} instruction(s)")

    except (ErreurLexicale, ErreurSyntaxique) as e:
        print(f"\n✗ Erreur : {e}")
