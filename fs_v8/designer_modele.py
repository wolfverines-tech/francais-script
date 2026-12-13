"""
Français'Script — Designer de fenêtres : modèle et aller-retour avec le code
============================================================================

Le Designer ne gère qu'un bloc de ton programme :

    # ═══ Interface (Designer) ═══
    fonction creer_interface()
        creer_fenetre("Calculatrice", 300, 400)
        ecran = creer_champ_texte("0", 16, 16, 268)
        ...
    fin
    # ═══ Fin de l'interface ═══

- lire   : le code est analysé par le vrai parseur ; chaque creer_…() à
           arguments littéraux devient un widget ; changer_police(),
           changer_couleurs(), activer() deviennent ses propriétés ;
           tout ce qui ne se représente pas est CONSERVÉ tel quel ;
- écrire : seul ce bloc est remplacé ; les fonctions d'action ne sont
           jamais réécrites (celles qui manquent sont ajoutées).

Ancien programme (widgets créés dans au_demarrage) : les lignes de widgets
sont déplacées dans le bloc, le reste de au_demarrage est conservé.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from .noyau.parseur import parser
from .noyau.arbre import (Assignation, ExpressionInstruction, AppelFonction,
                          Nombre, Chaine, Booleen, Identifiant, OpUnaire)

DEBUT = "# ═══ Interface (Designer) ═══"
FIN = "# ═══ Fin de l'interface ═══"


# ═════════════════════════════════════════════════════════════════════
# CATALOGUE : une table unique pour la palette, les propriétés,
# la génération du code et sa relecture
# ═════════════════════════════════════════════════════════════════════
# Sortes d'arguments : texte, entier, bool, action, x, y, largeur, hauteur

@dataclass
class TypeWidget:
    genre: str
    fonction: str
    libelle: str
    icone: str
    section: str
    args: list                    # [(clé, sorte, défaut DU RUNTIME)]
    initial: dict = field(default_factory=dict)   # valeurs à la création
    evenement: Optional[tuple] = None   # (préfixe, paramètre ou "")
    redim: str = ""               # "lh", "l" ou ""
    visuel: bool = True
    description: str = ""


# Les défauts ci-dessous sont EXACTEMENT ceux des fonctions du runtime
# (backend_pc.RUNTIME_GUI) : un argument omis relu puis réécrit ne change
# jamais l'apparence (vérifié par un test).
X, Y = ("x", "x", 10), ("y", "y", 10)
ACT = ("action", "action", None)


def _l(d):
    return ("largeur", "largeur", d)


def _h(d):
    return ("hauteur", "hauteur", d)


CATALOGUE = {t.genre: t for t in [
    TypeWidget("etiquette", "creer_etiquette", "Étiquette", "A",
               "Contrôles courants",
               [("texte", "texte", ""), X, Y, _l(None), _h(None)],
               {"texte": "Étiquette"}, redim="lh",
               description="Texte affiché"),
    TypeWidget("bouton", "creer_bouton", "Bouton", "▭", "Contrôles courants",
               [("texte", "texte", "OK"), ACT, X, Y, _l(None), _h(None)],
               {"texte": "Bouton", "largeur": 90, "hauteur": 30},
               evenement=("au_clic_", ""), redim="lh",
               description="Déclenche une action"),
    TypeWidget("champ", "creer_champ_texte", "Champ texte", "▤",
               "Contrôles courants",
               [("texte", "texte", ""), X, Y, _l(180), ACT],
               {"largeur": 160}, evenement=("au_valider_", ""), redim="l",
               description="Saisie sur une ligne (Entrée = action)"),
    TypeWidget("zone", "creer_zone_texte", "Zone de texte", "☰",
               "Contrôles courants",
               [("texte", "texte", ""), X, Y, _l(240), _h(100)], {},
               redim="lh", description="Texte sur plusieurs lignes"),
    TypeWidget("case", "creer_case_a_cocher", "Case à cocher", "☑",
               "Contrôles courants",
               [("texte", "texte", ""), ("coche", "bool", False), X, Y, ACT],
               {"texte": "Option"}, evenement=("au_changement_", ""),
               description="Oui / non"),
    TypeWidget("radio", "creer_bouton_radio", "Bouton radio", "◉",
               "Contrôles courants",
               [("texte", "texte", ""), ("groupe", "texte", "choix"), X, Y,
                ("choisi", "bool", False), ACT],
               {"texte": "Choix"}, evenement=("au_choix_", "choix"),
               description="Un seul choix par groupe"),
    TypeWidget("liste_deroulante", "creer_liste_deroulante",
               "Liste déroulante", "▾", "Listes",
               [("options", "texte", ""), X, Y, _l(150), ACT],
               {"options": "Un;Deux;Trois"}, evenement=("au_choix_", "choix"),
               redim="l", description="Choix dans une liste (ComboBox)"),
    TypeWidget("liste", "creer_liste", "Liste", "▥", "Listes",
               [("options", "texte", ""), X, Y, _l(150), _h(100), ACT],
               {"options": "Un;Deux;Trois"}, evenement=("au_choix_", "choix"),
               redim="lh", description="Liste d'éléments (ListBox)"),
    TypeWidget("tableau", "creer_tableau", "Tableau", "▦", "Listes",
               [("colonnes", "texte", "Colonne"), X, Y, _l(300), _h(150),
                ACT],
               {"colonnes": "Nom;Valeur"}, evenement=("au_choix_", "ligne"),
               redim="lh", description="Lignes et colonnes"),
    TypeWidget("compteur", "creer_compteur", "Compteur", "⇕", "Réglages",
               [("mini", "entier", 0), ("maxi", "entier", 100),
                ("valeur", "entier", 0), X, Y, _l(80), ACT], {},
               evenement=("au_changement_", ""), redim="l",
               description="Nombre avec flèches"),
    TypeWidget("slider", "creer_slider", "Curseur", "↔", "Réglages",
               [("mini", "entier", 0), ("maxi", "entier", 100),
                ("valeur", "entier", 50), X, Y, _l(180), ACT], {},
               evenement=("au_changement_", ""), redim="l",
               description="Choisir une valeur"),
    TypeWidget("barre", "creer_barre_progression", "Barre de progression",
               "▰", "Affichage",
               [("maxi", "entier", 100), X, Y, _l(200),
                ("valeur", "entier", 0)], {"valeur": 40}, redim="l",
               description="Avancement"),
    TypeWidget("image", "creer_image", "Image", "▣", "Affichage",
               [("fichier", "texte", ""), X, Y], {"fichier": "image.png"},
               description="Fichier PNG ou GIF"),
    TypeWidget("toile", "creer_toile", "Toile de dessin", "✎", "Affichage",
               [X, Y, _l(240), _h(160), ("couleur", "texte", "white")], {},
               redim="lh", description="Lignes, cercles, textes…"),
    TypeWidget("cadre", "creer_cadre", "Cadre", "▢", "Organisation",
               [("titre", "texte", ""), X, Y, _l(200), _h(120)],
               {"titre": "Groupe", "largeur": 220}, redim="lh",
               description="Regroupe visuellement"),
    TypeWidget("separateur", "creer_separateur", "Séparateur", "—",
               "Organisation", [X, Y, _l(200)], {}, redim="l",
               description="Ligne horizontale"),
    TypeWidget("menu", "creer_menu", "Menu", "≡", "Application",
               [("titre", "texte", "Fichier"),
                ("elements", "texte", "Quitter"), ACT],
               {"elements": "Ouvrir;Enregistrer;-;Quitter"},
               evenement=("au_menu_", "choix"), visuel=False,
               description="Barre de menus de la fenêtre"),
    TypeWidget("minuterie", "creer_minuterie", "Minuterie", "◷",
               "Application",
               [("periode", "entier", 1000), ACT, ("active", "bool", True)],
               {}, evenement=("au_tic_", ""), visuel=False,
               description="Action répétée (Timer)"),
]}
PAR_FONCTION = {t.fonction: t for t in CATALOGUE.values()}
SETTERS = {"changer_police", "changer_couleurs", "activer"}
BASE_NOM = {"etiquette": "etiquette", "bouton": "bouton", "champ": "champ",
            "zone": "zone", "case": "case", "radio": "radio",
            "liste_deroulante": "choix", "liste": "liste",
            "tableau": "tableau", "compteur": "compteur", "slider": "curseur",
            "barre": "barre", "image": "image", "toile": "toile",
            "cadre": "cadre", "separateur": "separateur", "menu": "menu",
            "minuterie": "minuterie"}


@dataclass
class Element:
    genre: str
    nom: str
    props: dict = field(default_factory=dict)   # args du catalogue
    police: Optional[tuple] = None               # (taille, gras)
    fond: Optional[str] = None
    couleur_texte: Optional[str] = None
    actif: bool = True

    @property
    def type(self) -> TypeWidget:
        return CATALOGUE[self.genre]

    def geo(self):
        p = self.props
        return p.get("x", 0), p.get("y", 0), p.get("largeur"), \
            p.get("hauteur")


@dataclass
class Fenetre:
    titre: str = "Ma fenêtre"
    largeur: int = 420
    hauteur: int = 300
    couleur: Optional[str] = None


@dataclass
class Interface:
    fenetre: Fenetre = field(default_factory=Fenetre)
    elements: list = field(default_factory=list)
    conservees: list = field(default_factory=list)   # lignes non modélisées

    def nom_libre(self, genre: str) -> str:
        base = BASE_NOM[genre]
        pris = {e.nom for e in self.elements}
        k = 1
        while f"{base}_{k}" in pris:
            k += 1
        return f"{base}_{k}"

    def nouvel_element(self, genre, x=None, y=None) -> Element:
        t = CATALOGUE[genre]
        props = {cle: defaut for cle, sorte, defaut in t.args}
        props.update(t.initial)
        if x is not None:
            props["x"], props["y"] = x, y
        e = Element(genre, self.nom_libre(genre), props)
        if t.evenement:
            e.props["action"] = t.evenement[0] + e.nom
        if genre == "cadre":
            self.elements.insert(0, e)            # les cadres au fond
        else:
            self.elements.append(e)
        return e


# ═════════════════════════════════════════════════════════════════════
# ÉCRITURE : modèle → code Français'Script
# ═════════════════════════════════════════════════════════════════════

def litteral(v) -> str:
    if isinstance(v, bool):
        return "vrai" if v else "faux"
    if isinstance(v, (int, float)):
        return str(int(v)) if float(v).is_integer() else str(v)
    t = str(v)
    for a, b in (("\\", "\\\\"), ('"', '\\"'), ("\n", "\\n"), ("\t", "\\t"),
                 ("\r", "\\r")):
        t = t.replace(a, b)
    return f'"{t}"'


def appel(e: Element) -> str:
    """creer_…(…) ; seuls les derniers arguments absents sont omis."""
    t = e.type
    valeurs = []
    for cle, sorte, defaut in t.args:
        v = e.props.get(cle, defaut)
        if sorte == "action":
            valeurs.append(v if v else None)
        else:
            valeurs.append(None if v is None else litteral(v))
    while valeurs and valeurs[-1] is None:
        valeurs.pop()
    remplacement = {"action": "rien", "largeur": "0", "hauteur": "0"}
    sortie = [v if v is not None else remplacement.get(t.args[i][1], "0")
              for i, v in enumerate(valeurs)]
    return f"{t.fonction}({', '.join(sortie)})"


def generer_bloc(ui: Interface) -> str:
    f = ui.fenetre
    lignes = [DEBUT, "# (réécrit par le Designer ; le reste du programme "
                     "n'est jamais modifié)",
              "fonction creer_interface()"]
    args = [litteral(f.titre), str(int(f.largeur)), str(int(f.hauteur))]
    if f.couleur:
        args.append(litteral(f.couleur))
    lignes.append(f"    creer_fenetre({', '.join(args)})")
    for e in ui.elements:
        lignes.append(f"    {e.nom} = {appel(e)}")
        if e.police:
            taille, gras = e.police
            lignes.append(f"    changer_police({e.nom}, {int(taille)}, "
                          f"{litteral(bool(gras))})")
        if e.fond or e.couleur_texte:
            lignes.append(f"    changer_couleurs({e.nom}, "
                          f"{litteral(e.fond or '')}, "
                          f"{litteral(e.couleur_texte or '')})")
        if not e.actif:
            lignes.append(f"    activer({e.nom}, faux)")
    for l in ui.conservees:
        lignes.append("    " + l.strip())
    lignes += ["fin", FIN]
    return "\n".join(lignes)


# ═════════════════════════════════════════════════════════════════════
# LECTURE : code → modèle
# ═════════════════════════════════════════════════════════════════════

class NonLitteral(Exception):
    pass


def valeur_litterale(n):
    if isinstance(n, (Nombre, Chaine, Booleen)):
        return n.valeur
    if isinstance(n, OpUnaire) and n.operateur == "-" and \
            isinstance(n.operande, Nombre):
        return -n.operande.valeur
    if isinstance(n, Identifiant) and n.nom in ("vrai", "faux"):
        return n.nom == "vrai"
    raise NonLitteral()


def _element_depuis_appel(nom, a: AppelFonction) -> Optional[Element]:
    t = PAR_FONCTION.get(a.nom)
    if t is None or len(a.arguments) > len(t.args):
        return None
    props = {cle: defaut for cle, sorte, defaut in t.args}
    try:
        for (cle, sorte, defaut), arg in zip(t.args, a.arguments):
            if sorte == "action":
                if not isinstance(arg, Identifiant):
                    return None
                props[cle] = None if arg.nom == "rien" else arg.nom
            else:
                props[cle] = valeur_litterale(arg)
    except NonLitteral:
        return None
    return Element(t.genre, nom, props)


@dataclass
class Lecture:
    ui: Interface
    mode: str                  # "bloc", "fonction", "ancien", "vide"
    lignes_a_retirer: list = field(default_factory=list)   # (1-indexées)
    avertissements: list = field(default_factory=list)


def lire_interface(code: str) -> Lecture:
    """Analyse le programme et en extrait l'interface."""
    try:
        prog = parser(code)
    except Exception as ex:
        raise ValueError(f"Le programme contient une erreur : {ex}") from ex
    ui = Interface()
    lignes_source = code.splitlines()
    f = prog.trouver_fonction("creer_interface")
    mode = "bloc" if DEBUT in code else ("fonction" if f else "ancien")
    if f is None:
        f = prog.trouver_fonction("au_demarrage")
        if f is None:
            return Lecture(ui, "vide")
    lecture = Lecture(ui, mode)
    par_nom = {}
    anonymes = 0
    for instr in f.corps:
        ligne = getattr(instr, "ligne", 0)
        nom, a = None, None
        if isinstance(instr, Assignation) and \
                isinstance(instr.valeur, AppelFonction):
            nom, a = instr.cible, instr.valeur
        elif isinstance(instr, ExpressionInstruction) and \
                isinstance(instr.expression, AppelFonction):
            a = instr.expression
        pris = False
        if a is not None and a.nom == "creer_fenetre" and nom is None:
            try:
                vals = [valeur_litterale(x) for x in a.arguments]
                ui.fenetre = Fenetre(*vals[:4]) if vals else Fenetre()
                pris = True
            except (NonLitteral, TypeError):
                pass
        elif a is not None and a.nom in PAR_FONCTION:
            if nom is None:
                anonymes += 1
                nom = f"{BASE_NOM[PAR_FONCTION[a.nom].genre]}_s{anonymes}"
            e = _element_depuis_appel(nom, a)
            if e is not None:
                ui.elements.append(e)
                par_nom[nom] = e
                pris = True
        elif a is not None and a.nom in SETTERS and a.arguments and \
                isinstance(a.arguments[0], Identifiant) and \
                a.arguments[0].nom in par_nom:
            e = par_nom[a.arguments[0].nom]
            try:
                vals = [valeur_litterale(x) for x in a.arguments[1:]]
                if a.nom == "changer_police":
                    e.police = (vals[0] if vals else 10,
                                bool(vals[1]) if len(vals) > 1 else False)
                elif a.nom == "changer_couleurs":
                    e.fond = vals[0] or None if vals else None
                    e.couleur_texte = vals[1] or None if len(vals) > 1 \
                        else None
                else:
                    e.actif = bool(vals[0]) if vals else True
                pris = True
            except NonLitteral:
                pass
        if pris:
            lecture.lignes_a_retirer.append(ligne)
        elif mode != "ancien":
            # instruction du bloc que le Designer ne représente pas
            texte = lignes_source[ligne - 1] if 0 < ligne <= len(
                lignes_source) else ""
            if texte.strip():
                ui.conservees.append(texte)
                lecture.avertissements.append(
                    f"ligne {ligne} conservée telle quelle : {texte.strip()}")
    if mode == "ancien" and not ui.elements and \
            not any(isinstance(i, ExpressionInstruction) and
                    isinstance(i.expression, AppelFonction) and
                    i.expression.nom == "creer_fenetre" for i in f.corps):
        lecture.mode = "vide"
        lecture.lignes_a_retirer = []
    return lecture


# ═════════════════════════════════════════════════════════════════════
# INTÉGRATION : remplacer le bloc dans le programme, sans toucher au reste
# ═════════════════════════════════════════════════════════════════════

def _fin_de_fonction(lignes, debut):
    """Indice (0) de la ligne « fin » qui ferme la fonction commencée à
    l'indice debut (fonction au niveau 0 : son « fin » est en colonne 0)."""
    for i in range(debut + 1, len(lignes)):
        if lignes[i].rstrip() == "fin":
            return i
    return len(lignes) - 1


def integrer(code: str, ui: Interface, lecture: Lecture) -> str:
    code = integrer_bloc(code, generer_bloc(ui), lecture)
    return ajouter_fonctions_manquantes(code, ui)


def integrer_bloc(code: str, bloc_texte: str, lecture) -> str:
    """Remplace le bloc Interface du programme par bloc_texte (ou l'insère),
    sans toucher au reste ; au_demarrage appelle creer_interface()."""
    bloc = bloc_texte.split("\n")
    lignes = code.split("\n")
    if lecture.mode == "bloc":
        d = next(i for i, l in enumerate(lignes) if l.strip() == DEBUT)
        f = next((i for i, l in enumerate(lignes) if l.strip() == FIN
                  and i > d), None)
        if f is None:
            debut_f = next(i for i, l in enumerate(lignes)
                           if l.startswith("fonction creer_interface"))
            f = _fin_de_fonction(lignes, debut_f)
        lignes[d:f + 1] = bloc
    elif lecture.mode == "fonction":
        d = next(i for i, l in enumerate(lignes)
                 if l.startswith("fonction creer_interface"))
        f = _fin_de_fonction(lignes, d)
        lignes[d:f + 1] = bloc
    else:
        # ancien programme ou programme sans interface
        retirees = set(lecture.lignes_a_retirer)
        for n in sorted(retirees, reverse=True):
            del lignes[n - 1]
        # lignes vides laissées par les lignes retirées : une ligne vide
        # qui suivait une ligne retirée disparaît si elle ne sépare plus rien
        if retirees:
            nettoyees, avant_vide = [], True
            origine = [l for i, l in enumerate(code.split("\n"), 1)
                       if i not in retirees]
            index_orig = [i for i in range(1, len(code.split("\n")) + 1)
                          if i not in retirees]
            for texte, i in zip(origine, index_orig):
                apres_retrait = (i - 1) in retirees
                if not texte.strip() and apres_retrait and (
                        avant_vide or not nettoyees or
                        re.match(r"fonction\s+au_demarrage", nettoyees[-1])):
                    continue
                nettoyees.append(texte)
                avant_vide = not texte.strip()
            lignes = nettoyees
        i_dem = next((i for i, l in enumerate(lignes)
                      if re.match(r"fonction\s+au_demarrage\s*\(", l)), None)
        if i_dem is None:
            if not any(l.strip().startswith("#cible") for l in lignes):
                lignes[:0] = ["#cible PC", ""]
            lignes += ["", "fonction au_demarrage()", "    creer_interface()",
                       "fin"]
            i_dem = len(lignes) - 3
        else:
            lignes.insert(i_dem + 1, "    creer_interface()")
        lignes[i_dem:i_dem] = bloc + [""]
    code = "\n".join(lignes)
    # au_demarrage doit appeler creer_interface
    if "creer_interface()" not in re.sub(r"fonction\s+creer_interface\s*\(",
                                         "", code):
        m = re.search(r"^fonction\s+au_demarrage\s*\(\)\s*$", code, re.M)
        if m:
            code = code[:m.end()] + "\n    creer_interface()" + code[m.end():]
        else:
            code += "\nfonction au_demarrage()\n    creer_interface()\nfin\n"
    return code


def fonctions_du_code(code: str) -> set:
    return set(re.findall(r"^fonction\s+(\w+)\s*\(", code, re.M))


def ajouter_fonctions_manquantes(code: str, ui: Interface) -> str:
    existantes = fonctions_du_code(code)
    ajouts = []
    if any(e.props.get("action") is None and e.type.evenement and
           e.genre == "bouton" for e in ui.elements) and \
            "rien" not in existantes:
        ajouts.append("fonction rien()\nfin")
        existantes.add("rien")
    for e in ui.elements:
        nom = e.props.get("action")
        if not nom or nom in existantes or not e.type.evenement:
            continue
        param = e.type.evenement[1]
        corps = {"au_clic_": f'afficher("{e.nom} : clic")',
                 "au_menu_": 'si choix == "Quitter" alors\n'
                             '        fermer_fenetre()\n    fin',
                 "au_tic_": f'# toutes les {e.props.get("periode", 1000)} ms'}
        prefixe = e.type.evenement[0]
        c = corps.get(prefixe, f'afficher("{e.nom} : " + '
                               f'{param or "lire_valeur(" + e.nom + ")"})')
        ajouts.append(f"fonction {nom}({param})\n    {c}\nfin")
        existantes.add(nom)
    if ajouts:
        code = code.rstrip("\n") + "\n\n" + "\n\n".join(ajouts) + "\n"
    return code


def ligne_de_fonction(code: str, nom: str) -> Optional[int]:
    for i, l in enumerate(code.splitlines(), 1):
        if re.match(rf"fonction\s+{re.escape(nom)}\s*\(", l):
            return i
    return None


def analyser_bloc(code: str, traiter, fonction_fond: str) -> Lecture:
    """Lecture générique d'un bloc Interface (sert au Designer d'écran).

    traiter(nom, appel) reçoit chaque creer_…() / réglage (nom = variable
    affectée ou None) et renvoie vrai s'il l'a pris en compte ; le reste du
    bloc est conservé tel quel. fonction_fond : l'appel qui ouvre le bloc
    (creer_ecran)."""
    try:
        prog = parser(code)
    except Exception as ex:
        raise ValueError(f"Le programme contient une erreur : {ex}") from ex
    lignes_source = code.splitlines()
    f = prog.trouver_fonction("creer_interface")
    mode = "bloc" if DEBUT in code else ("fonction" if f else "ancien")
    if f is None:
        f = prog.trouver_fonction("au_demarrage")
        if f is None:
            return Lecture(None, "vide")
    lecture = Lecture(None, mode)
    lecture.conservees = []
    pris_un = False
    for instr in f.corps:
        ligne = getattr(instr, "ligne", 0)
        nom, a = None, None
        if isinstance(instr, Assignation) and \
                isinstance(instr.valeur, AppelFonction):
            nom, a = instr.cible, instr.valeur
        elif isinstance(instr, ExpressionInstruction) and \
                isinstance(instr.expression, AppelFonction):
            a = instr.expression
        pris = False
        if a is not None:
            try:
                pris = bool(traiter(nom, a))
            except NonLitteral:
                pris = False
        if pris:
            pris_un = True
            lecture.lignes_a_retirer.append(ligne)
        elif mode != "ancien":
            texte = lignes_source[ligne - 1] if 0 < ligne <= len(
                lignes_source) else ""
            if texte.strip():
                lecture.conservees.append(texte)
                lecture.avertissements.append(
                    f"ligne {ligne} conservée telle quelle : {texte.strip()}")
    if mode == "ancien" and not pris_un:
        lecture.mode = "vide"
        lecture.lignes_a_retirer = []
    return lecture
