"""
Français'Script — transcription d'un programme en blocs
=========================================================

Le programme est analysé par le vrai parseur ; chaque instruction devient
un bloc, chaque expression est réécrite en texte avec les priorités exactes
du langage (parenthèses seulement quand elles changent le sens).

Ce qui n'a pas de bloc dédié devient un bloc « Code » : rien n'est perdu.
Seuls les commentaires ne sont pas repris (ils ne sont pas dans l'arbre du
programme).

Garantie vérifiée par les tests : programme → blocs → programme se compile
exactement comme l'original (même .hex pour un PIC).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .noyau.parseur import parser
from .noyau.arbre import (Nombre, Chaine, Booleen, Identifiant, OpBinaire,
                          OpUnaire, AppelFonction, Liste, AccesIndex,
                          Assignation, Si, TantQue, Pour,
                          ExpressionInstruction, Retour)

# priorités du parseur : ou < et < comparaison < + - < * / % < unaire
PRIORITE = {"ou": 1, "et": 2, "==": 3, "!=": 3, "<": 3, ">": 3, "<=": 3,
            ">=": 3, "+": 4, "-": 4, "*": 5, "/": 5, "%": 5}
UNAIRE = 6


def texte_chaine(v: str) -> str:
    for a, b in (("\\", "\\\\"), ('"', '\\"'), ("\n", "\\n"), ("\t", "\\t"),
                 ("\r", "\\r"), ("\0", "\\0")):
        v = v.replace(a, b)
    return f'"{v}"'


def texte_nombre(v) -> str:
    if isinstance(v, float) and v.is_integer() and abs(v) < 1e15:
        return repr(v)                       # 3.0 reste un nombre décimal
    return repr(v)


def expr(n, parent=0, droite=False) -> str:
    """Expression → texte Français'Script (priorités exactes)."""
    if isinstance(n, Nombre):
        return texte_nombre(n.valeur)
    if isinstance(n, Chaine):
        return texte_chaine(n.valeur)
    if isinstance(n, Booleen):
        return "vrai" if n.valeur else "faux"
    if isinstance(n, Identifiant):
        return n.nom
    if isinstance(n, AppelFonction):
        return f"{n.nom}({', '.join(expr(a) for a in n.arguments)})"
    if isinstance(n, Liste):
        return f"[{', '.join(expr(e) for e in n.elements)}]"
    if isinstance(n, AccesIndex):
        return f"{expr(n.conteneur, 7)}[{expr(n.index)}]"
    if isinstance(n, OpUnaire):
        interne = expr(n.operande, UNAIRE)
        t = f"-{interne}" if n.operateur == "-" else f"non {interne}"
        return f"({t})" if parent > UNAIRE else t
    if isinstance(n, OpBinaire):
        p = PRIORITE[n.operateur]
        t = (f"{expr(n.gauche, p)} {n.operateur} "
             f"{expr(n.droite, p, droite=True)}")
        # parenthèses : priorité plus faible, même priorité à droite
        # (a - (b - c)), ou deux comparaisons imbriquées
        if p < parent or (p == parent and (droite or p == 3)):
            return f"({t})"
        return t
    raise ValueError(f"expression non prise en charge : {type(n).__name__}")


@dataclass
class BlocT:
    """Bloc transcrit : identifiant du catalogue, valeurs, niveau."""
    ident: str
    valeurs: list = field(default_factory=list)
    niveau: int = 0            # profondeur d'imbrication sous le chapeau


@dataclass
class Groupe:
    chapeau: BlocT
    blocs: list = field(default_factory=list)


@dataclass
class Transcription:
    cible: str
    groupes: list
    avertissements: list = field(default_factory=list)


APPELS_SIMPLES = {"allumer_pin": "allumer", "eteindre_pin": "eteindre",
                  "basculer_pin": "basculer", "attendre": "attendre_ms"}


def _instructions(liste, niveau, sortie, lignes):
    for i in liste:
        if isinstance(i, Assignation):
            sortie.append(BlocT("definir_variable",
                                [i.cible, expr(i.valeur)], niveau))
        elif isinstance(i, Si):
            sortie.append(BlocT("si", [expr(i.condition)], niveau))
            _instructions(i.corps_si, niveau + 1, sortie, lignes)
            if i.corps_sinon:
                sortie.append(BlocT("sinon", [], niveau))
                _instructions(i.corps_sinon, niveau + 1, sortie, lignes)
        elif isinstance(i, TantQue):
            sortie.append(BlocT("tantque", [expr(i.condition)], niveau))
            _instructions(i.corps, niveau + 1, sortie, lignes)
        elif isinstance(i, Pour):
            if i.pas is not None:
                sortie.append(BlocT("pour_pas", [i.variable, expr(i.debut),
                                                 expr(i.fin), expr(i.pas)],
                                    niveau))
            else:
                sortie.append(BlocT("pour", [i.variable, expr(i.debut),
                                             expr(i.fin)], niveau))
            _instructions(i.corps, niveau + 1, sortie, lignes)
        elif isinstance(i, Retour):
            sortie.append(BlocT("retourner", [expr(i.valeur)
                                              if i.valeur is not None else ""],
                                niveau))
        elif isinstance(i, ExpressionInstruction) and \
                isinstance(i.expression, AppelFonction):
            a = i.expression
            args = [expr(x) for x in a.arguments]
            if a.nom in APPELS_SIMPLES and len(args) == 1:
                sortie.append(BlocT(APPELS_SIMPLES[a.nom], args, niveau))
            elif a.nom == "afficher" and len(args) == 1:
                sortie.append(BlocT("afficher", args, niveau))
            elif a.nom == "configurer_pin" and len(args) == 2 and \
                    args[1] in ("SORTIE", "ENTREE"):
                sortie.append(BlocT("configurer_sortie" if args[1] == "SORTIE"
                                    else "configurer_entree", [args[0]],
                                    niveau))
            elif a.nom == "quand_front" and len(args) == 2:
                sortie.append(BlocT("quand_front", args, niveau))
            else:
                sortie.append(BlocT("appeler", [expr(a)], niveau))
        else:
            # instruction sans bloc dédié : sa ligne telle quelle
            n = getattr(i, "ligne", 0)
            texte = lignes[n - 1].strip() if 0 < n <= len(lignes) else ""
            sortie.append(BlocT("code", [texte], niveau))


def transcrire(code: str) -> Transcription:
    """Programme Français'Script → groupes de blocs (un par chapeau)."""
    prog = parser(code)
    lignes = code.splitlines()
    groupes = []
    debut = []
    if prog.horloge:
        debut.append(BlocT("code", [f"#horloge {prog.horloge}"], 0))
    for nom, valeur in prog.constantes.items():
        debut.append(BlocT("definir_variable", [nom, expr(valeur)], 0))
    _instructions(prog.instructions_globales, 0, debut, lignes)
    if debut:
        groupes.append(Groupe(BlocT("programme"), debut))
    for f in prog.fonctions:
        if f.nom == "au_demarrage" and not f.parametres:
            chapeau = BlocT("quand_demarrage")
        elif f.nom == "au_toujours" and not f.parametres:
            chapeau = BlocT("quand_toujours")
        else:
            chapeau = BlocT("fonction", [f.nom, ", ".join(f.parametres)])
        blocs = []
        _instructions(f.corps, 0, blocs, lignes)
        groupes.append(Groupe(chapeau, blocs))
    avert = []
    if any(l.strip().startswith("#") and not l.strip().startswith(
            ("#cible", "#horloge")) for l in lignes) or \
            any(" #" in l for l in lignes):
        avert.append("Les commentaires ne sont pas repris dans les blocs.")
    return Transcription(prog.cible, groupes, avert)
