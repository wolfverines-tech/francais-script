"""
Français'Script 10 — Backend PICAXE (BASIC des puces M2)
=========================================================

Traduit un programme Français'Script en BASIC pour les puces PICAXE
08M2, 14M2, 18M2 et 20M2.

Deux pièges du BASIC PICAXE sont gérés ici :

* les calculs se font strictement de gauche à droite, sans priorité
  entre + et *, et sans parenthèses : chaque calcul est donc découpé en
  opérations simples sur des variables temporaires ;
* chaque bloc doit être fermé explicitement (endif, next, loop).

Les variables du programme sont rangées dans des mots de 16 bits
(w0…w13, de 0 à 65535). Les nombres négatifs et décimaux n'existent pas
sur la puce : le validateur le signale.
"""

from __future__ import annotations

import re
import unicodedata

from .backend_base import BackendBase, ResultatCompilation, noms_affectes
from .mots_picaxe import MOTS_RESERVES
from ..noyau.arbre import (
    Programme, Instruction, Expression, Nombre, Chaine, Booleen, Identifiant,
    OpBinaire, OpUnaire, AppelFonction, Assignation, Si, TantQue, Pour,
    ExpressionInstruction, Retour, Liste, AccesIndex,
)


# ─────────────────────────────────────────────────────────────────────
# Caractéristiques des puces
# ─────────────────────────────────────────────────────────────────────

PUCES_PICAXE = {
    "PICAXE-08M2": {
        "directive": "08m2",
        "broches": ["C.0", "C.1", "C.2", "C.3", "C.4"],
        "entree_seule": ["C.3"],
        "sortie_seule": ["C.0"],
        "adc": ["C.1", "C.2", "C.4"],
        "pwm": ["C.2"],
        "par_defaut": "C",
    },
    "PICAXE-14M2": {
        "directive": "14m2",
        "broches": ["B.0", "B.1", "B.2", "B.3", "B.4", "B.5",
                    "C.0", "C.1", "C.2", "C.3", "C.4"],
        "entree_seule": ["C.3"],
        "sortie_seule": ["B.0"],
        "adc": ["B.1", "B.2", "B.3", "B.4", "B.5", "C.0", "C.4"],
        "pwm": ["B.2", "B.4", "C.0", "C.2"],
        "par_defaut": "B",
    },
    "PICAXE-18M2": {
        "directive": "18m2",
        "broches": ["B.0", "B.1", "B.2", "B.3", "B.4", "B.5", "B.6", "B.7",
                    "C.0", "C.1", "C.2", "C.3", "C.4", "C.5", "C.6", "C.7"],
        "entree_seule": ["C.4", "C.5"],
        "sortie_seule": ["C.3"],
        "adc": ["B.2", "B.3", "B.4", "B.5", "B.6", "B.7", "C.0", "C.1", "C.2"],
        "pwm": ["B.3", "B.6"],
        "par_defaut": "B",
    },
    "PICAXE-20M2": {
        "directive": "20m2",
        "broches": ["B.0", "B.1", "B.2", "B.3", "B.4", "B.5", "B.6", "B.7",
                    "C.0", "C.1", "C.2", "C.3", "C.4", "C.5", "C.6", "C.7"],
        "entree_seule": ["C.6"],
        "sortie_seule": ["C.0"],
        "adc": ["B.0", "B.1", "B.2", "B.3", "B.4", "B.5", "B.6", "B.7",
                "C.1", "C.2", "C.3", "C.4", "C.7"],
        "pwm": ["B.1", "C.2", "C.3", "C.5"],
        "par_defaut": "B",
    },
    # 28X2 (PIC18F25K22) : 8 MHz par défaut, 28 variables mot, et readadc10
    # attend le n° de canal ADC (pas le nom de la broche) — manuel 2, readadc10.
    # A.4 (patte 6) et A.5 (patte 7) servent au câble de programmation.
    "PICAXE-28X2": {
        "directive": "28x2",
        "broches": ["A.0", "A.1", "A.2", "A.3",
                    "B.0", "B.1", "B.2", "B.3", "B.4", "B.5", "B.6", "B.7",
                    "C.0", "C.1", "C.2", "C.3", "C.4", "C.5", "C.6", "C.7"],
        "entree_seule": [],
        "sortie_seule": [],
        "adc": ["A.0", "A.1", "A.2", "A.3", "B.0", "B.1", "B.2", "B.3",
                "B.4", "B.5", "C.2", "C.3", "C.4", "C.5", "C.6", "C.7"],
        "canaux_adc": {"A.0": 0, "A.1": 1, "A.2": 2, "A.3": 3,
                       "B.2": 8, "B.3": 9, "B.1": 10, "B.4": 11, "B.0": 12,
                       "B.5": 13, "C.2": 14, "C.3": 15, "C.4": 16, "C.5": 17,
                       "C.6": 18, "C.7": 19},
        "pwm": ["B.0", "B.5", "C.1", "C.2"],
        "pwm_meme_minuterie": ["C.1", "C.2"],
        "horloge_mhz": 8,
        "mots": 28,
        "par_defaut": "B",
    },
}

# Mots réservés du BASIC PICAXE (un nom de variable ne doit pas les reprendre)
RESERVES = set("""
and or not xor nand nor andnot ornot if then else elseif endif for to step next
do loop while until exit goto gosub return end symbol let high low toggle input
output pause pausus sertxd serout serin readadc readadc10 read write eeprom data
random pwmout pwmduty servo servopos sound tune play count pulsin pulsout irin
irout min max on off select case endselect main time setfreq sleep nap wait
debug peek poke get put inc dec rev bintoascii bcdtoascii cr lf call stop
reset restart suspend resume hi2cin hi2cout hi2csetup spiin spiout hserin
hserout hsersetup button touch touch16 readtemp readtemp12 ptr bptr
""".split()) | MOTS_RESERVES | {"a", "b", "c", "d"}   # + liste officielle (pot, sin, …) et noms de ports

TEMPS = ["w13", "w12", "w11", "w10"]        # variables temporaires des calculs
MOTS = [f"w{i}" for i in range(14)]


def _sans_accents(texte: str) -> str:
    t = unicodedata.normalize("NFD", texte)
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _nom_basic(nom: str) -> str:
    n = re.sub(r"[^A-Za-z0-9_]", "_", _sans_accents(nom))
    if not n or n[0].isdigit():
        n = "v_" + n
    if n.lower() in RESERVES or re.fullmatch(r"[bw]\d+|bit\d+|pin[a-z]?\.?\d*|[bc]", n.lower()):
        n = n + "_"
    return n


class ErreurPicaxe(Exception):
    def __init__(self, message: str, ligne: int = 0):
        super().__init__(message)
        self.ligne = ligne


# ─────────────────────────────────────────────────────────────────────
# Backend
# ─────────────────────────────────────────────────────────────────────

class BackendPICAXE(BackendBase):
    nom = "PICAXE BASIC"
    extension_sortie = ".bas"

    def __init__(self, cible):
        super().__init__(cible)
        self.puce = PUCES_PICAXE.get(cible.nom, PUCES_PICAXE["PICAXE-14M2"])

    # ── point d'entrée ───────────────────────────────────────────────
    def compiler(self, programme: Programme) -> ResultatCompilation:
        r = ResultatCompilation(succes=True, extension=".bas")
        self.r = r
        self.prog = programme
        self.lignes: list[str] = []
        self.indent = 0
        self.symboles: dict[str, str] = {}       # nom FS → texte de la puce (registre ou constante)
        self.constantes: dict[str, object] = {}  # nom FS → valeur fixe (nombre, broche ou texte)
        self.mots = [f"w{i}" for i in range(self.puce.get("mots", 14))]
        self.registres_libres = [m for m in self.mots if m not in TEMPS]
        self.canaux_utilises: set[int] = set()
        self.temps_libres = list(TEMPS)
        self.etiquettes = 0
        self.fonctions = {f.nom: f for f in programme.fonctions}
        self.parametres: dict[str, str] = {}     # paramètre → registre, pour la fonction en cours
        self.fonction_courante = None
        self.pwm_periodes: dict[str, int] = {}
        self.pwm_divs: dict[str, int] = {}
        self.retours: dict[str, str] = {}
        self.rnd = None
        self.recus: dict[str, str] = {}     # recevoir_valeur : nom → variable
        self.declarations: list[str] = []
        try:
            self._preparer()
            corps = self._generer()
        except ErreurPicaxe as e:
            r.ajouter_erreur((f"ligne {e.ligne} : " if e.ligne else "") + str(e))
            return r
        entete = [
            "' Généré par Français'Script 10 — BASIC PICAXE",
            f"' Puce : {self.cible.nom}",
            "' Les variables sont des nombres entiers de 0 à 65535.",
            "",
            f"#picaxe {self.puce['directive']}",
            "",
        ]
        if self.declarations:
            entete += ["' ── Noms utilisés ──"] + self.declarations + [""]
        r.code_source = "\n".join(entete + corps) + "\n"
        r.metadonnees = {
            "lignes": len(r.code_source.splitlines()),
            "variables": len([m for m in self.mots if m not in TEMPS]) - len(self.registres_libres),
            "puce": self.cible.nom,
        }
        return r

    # ── préparation : constantes, variables, fonctions ───────────────
    def _preparer(self):
        p = self.prog
        reaffectes = noms_affectes(p.instructions_globales)
        for f in p.fonctions:
            reaffectes |= noms_affectes(f.corps)
        # fonctions récursives : interdites (pile matérielle limitée)
        for f in p.fonctions:
            if self._appelle(f, f.nom, set()):
                raise ErreurPicaxe(f"la fonction « {f.nom} » s'appelle elle-même : impossible sur PICAXE", f.ligne)
        for nom, expr in p.constantes.items():
            if nom not in reaffectes:
                v = self._valeur_fixe(expr)
                if v is not None:
                    self.constantes[nom] = v
                    if isinstance(v, int):
                        self._declarer(f"symbol {_nom_basic(nom)} = {v}")
                        self.symboles[nom] = _nom_basic(nom)
                    elif isinstance(v, str) and self._est_broche(v):
                        self._declarer(f"symbol {_nom_basic(nom)} = {v}")
                        self.symboles[nom] = _nom_basic(nom)
                    continue
            self._variable(nom)
        # valeurs de retour des fonctions
        for f in p.fonctions:
            if self._retourne_valeur(f.corps):
                self.retours[f.nom] = self._allouer(f"r_{f.nom}")
        # paramètres : un registre par paramètre et par fonction
        self.registres_parametres = {}
        for f in p.fonctions:
            self.registres_parametres[f.nom] = {prm: self._allouer(f"{f.nom}_{prm}") for prm in f.parametres}
        for nom in sorted(reaffectes):
            if nom not in self.symboles and nom not in self.constantes:
                self._variable(nom)

    def _appelle(self, f, cible, vus):
        noms = set()
        self._collecter_appels(f.corps, noms)
        if cible in noms:
            return True
        for n in noms:
            if n in self.fonctions and n not in vus:
                vus.add(n)
                if self._appelle(self.fonctions[n], cible, vus):
                    return True
        return False

    def _collecter_appels(self, noeud, acc):
        if isinstance(noeud, list):
            for x in noeud:
                self._collecter_appels(x, acc)
            return
        if isinstance(noeud, AppelFonction):
            acc.add(noeud.nom)
        for attr in ("arguments", "gauche", "droite", "operande", "valeur", "condition",
                     "corps", "corps_si", "corps_sinon", "debut", "fin", "pas", "expression"):
            if hasattr(noeud, attr):
                v = getattr(noeud, attr)
                if isinstance(v, (list, Expression, Instruction)):
                    self._collecter_appels(v, acc)

    def _retourne_valeur(self, instructions) -> bool:
        for i in instructions:
            if isinstance(i, Retour) and i.valeur is not None:
                return True
            for attr in ("corps", "corps_si", "corps_sinon"):
                if hasattr(i, attr) and self._retourne_valeur(getattr(i, attr)):
                    return True
        return False

    def _declarer(self, ligne: str):
        if ligne not in self.declarations:
            self.declarations.append(ligne)

    def _allouer(self, nom_lisible: str) -> str:
        if not self.registres_libres:
            raise ErreurPicaxe(
                f"trop de variables pour la puce ({len(self.mots) - len(TEMPS)} au maximum "
                "en plus des calculs) : regroupez ou supprimez-en")
        reg = self.registres_libres.pop(0)
        nb = _nom_basic(nom_lisible)
        self._declarer(f"symbol {nb} = {reg}")
        return nb

    def _variable(self, nom: str) -> str:
        if nom not in self.symboles:
            self.symboles[nom] = self._allouer(nom)
        return self.symboles[nom]

    def _valeur_fixe(self, e):
        if isinstance(e, Nombre):
            return int(e.valeur) if float(e.valeur).is_integer() else None
        if isinstance(e, Booleen):
            return 1 if e.valeur else 0
        if isinstance(e, Chaine):
            return e.valeur
        if isinstance(e, OpUnaire) and e.operateur == "-" and isinstance(e.operande, Nombre):
            return None
        return None

    # ── broches ──────────────────────────────────────────────────────
    def _est_broche(self, t) -> bool:
        return isinstance(t, str) and re.fullmatch(r"[AaBbCc]\.[0-7]", t.strip()) is not None

    def _broche(self, e: Expression, role: str = "") -> str:
        """Nom de broche (« B.0 ») à partir d'un argument : texte, nombre ou constante."""
        v = None
        if isinstance(e, Chaine):
            v = e.valeur
        elif isinstance(e, Nombre):
            v = int(e.valeur)
        elif isinstance(e, Identifiant) and e.nom in self.constantes:
            v = self.constantes[e.nom]
        if isinstance(v, int):
            port = self.puce["par_defaut"]
            v = f"{port}.{v}"
        if not self._est_broche(v):
            raise ErreurPicaxe(
                "une broche s'écrit comme \"B.0\" ou \"C.3\" (ou une constante qui la contient)",
                getattr(e, "ligne", 0))
        v = v.strip().upper()
        if v not in self.puce["broches"]:
            raise ErreurPicaxe(f"la broche {v} n'existe pas sur la {self.cible.nom} "
                               f"(broches : {', '.join(self.puce['broches'])})", getattr(e, "ligne", 0))
        if role == "sortie" and v in self.puce["entree_seule"]:
            raise ErreurPicaxe(f"la broche {v} est une entrée seulement sur la {self.cible.nom}", getattr(e, "ligne", 0))
        if role == "entree" and v in self.puce["sortie_seule"]:
            self.r.ajouter_avertissement(f"ligne {getattr(e, 'ligne', 0)} : la broche {v} est une sortie seulement sur la {self.cible.nom}")
        if role == "adc" and v not in self.puce["adc"]:
            raise ErreurPicaxe(f"la broche {v} ne sait pas mesurer de tension sur la {self.cible.nom} "
                               f"(possibles : {', '.join(self.puce['adc'])})", getattr(e, "ligne", 0))
        if role == "pwm" and v not in self.puce["pwm"]:
            raise ErreurPicaxe(f"la broche {v} n'a pas de PWM sur la {self.cible.nom} "
                               f"(possibles : {', '.join(self.puce['pwm'])})", getattr(e, "ligne", 0))
        # garder le nom de la constante si l'utilisateur en a déclaré une : plus lisible
        if isinstance(e, Identifiant) and e.nom in self.symboles:
            return self.symboles[e.nom]
        return v

    def _broche_brute(self, e) -> str:
        """Broche sans le nom de constante (pour pinC.3)."""
        if isinstance(e, Identifiant) and e.nom in self.constantes:
            v = self.constantes[e.nom]
            if isinstance(v, int):
                return f"{self.puce['par_defaut']}.{v}"
            return v.strip().upper()
        if isinstance(e, Nombre):
            return f"{self.puce['par_defaut']}.{int(e.valeur)}"
        return e.valeur.strip().upper()

    # ── émission ─────────────────────────────────────────────────────
    def _emettre(self, ligne: str):
        self.lignes.append("    " * self.indent + ligne)

    def _etiquette(self, base: str) -> str:
        self.etiquettes += 1
        return f"{base}_{self.etiquettes}"

    def _temp(self) -> str:
        if not self.temps_libres:
            raise ErreurPicaxe("calcul trop compliqué pour la puce : découpez-le en plusieurs lignes")
        return self.temps_libres.pop(0)

    def _liberer(self, op: str):
        if op in TEMPS and op not in self.temps_libres:
            self.temps_libres.insert(0, op)

    # ── génération du programme ──────────────────────────────────────
    def _generer(self) -> list[str]:
        p = self.prog
        demarrage = p.trouver_fonction("au_demarrage")
        boucle = p.trouver_fonction("en_boucle") or p.trouver_fonction("au_toujours")
        self.lignes = []
        self._emettre("' ── Démarrage (une seule fois) ──")
        for nom, expr in p.constantes.items():
            if nom in self.constantes:
                continue
            reg = self.symboles[nom]
            op = self._valeur(expr)
            self._emettre(f"let {reg} = {op}")
            self._liberer(op)
        for instr in p.instructions_globales:
            self._instruction(instr)
        if demarrage:
            self._bloc(demarrage.corps)
        if boucle:
            self._emettre("")
            self._emettre("' ── Boucle principale (répétée sans fin) ──")
            self._emettre("main:")
            self.indent += 1
            self._bloc(boucle.corps)
            self._emettre("goto main")
            self.indent -= 1
        else:
            self._emettre("end")
        speciales = {"au_demarrage", "en_boucle", "au_toujours", "creer_interface"}
        autres = [f for f in p.fonctions if f.nom not in speciales]
        for f in p.fonctions:
            if f.nom.startswith(("au_minuterie", "au_front")):
                self.r.ajouter_avertissement(f"la fonction « {f.nom} » (interruption) n'est pas encore gérée sur PICAXE : elle est traduite comme une fonction normale")
        for f in autres:
            self._emettre("")
            self._emettre(f"' ── Fonction {f.nom}({', '.join(f.parametres)}) ──")
            self._emettre(f"{_nom_basic(f.nom)}:")
            self.indent += 1
            self.fonction_courante = f.nom
            self.parametres = self.registres_parametres.get(f.nom, {})
            self._bloc(f.corps)
            self._emettre("return")
            self.parametres = {}
            self.fonction_courante = None
            self.indent -= 1
        if self.canaux_utilises:
            # X2 : les entrées analogiques se déclarent (manuel 2, adcsetup)
            bas = sum(1 << c for c in self.canaux_utilises if c < 16)
            haut = sum(1 << (c - 16) for c in self.canaux_utilises if c >= 16)
            ajout = []
            if bas:
                ajout.append(f"let adcsetup = %{bas:016b}")
            if haut:
                ajout.append(f"let adcsetup2 = %{haut:016b}")
            self.lignes[1:1] = ajout
        if self.recus:
            # le câble sert aussi à programmer la puce : « disconnect » le
            # libère pour les messages (reprogrammer : couper l'alimentation,
            # lancer l'envoi, remettre l'alimentation)
            self.lignes.insert(1, "disconnect")
        if self.rnd is not None and "main:" in self.lignes:
            # « random » donne la même suite après chaque mise sous tension :
            # on la fait tourner à chaque passage de la boucle (le temps
            # passé à attendre un bouton rend alors les tirages imprévisibles)
            i = self.lignes.index("main:")
            self.lignes.insert(i + 1, f"    random {self.rnd}")
        return self.lignes

    def _bloc(self, instructions):
        for i in instructions:
            self._instruction(i)

    def _cible_affectation(self, nom: str) -> str:
        if nom in self.parametres:
            return self.parametres[nom]
        if nom in self.constantes:
            raise ErreurPicaxe(f"« {nom} » est une constante")
        return self._variable(nom)

    def _instruction(self, i: Instruction):
        try:
            if isinstance(i, Assignation):
                cible = self._cible_affectation(i.cible)
                op = self._valeur(i.valeur, cible)
                if op != cible:
                    self._emettre(f"let {cible} = {op}")
                self._liberer(op)
            elif isinstance(i, ExpressionInstruction):
                e = i.expression
                if isinstance(e, AppelFonction):
                    op = self._appel(e, instruction=True)
                    self._liberer(op)
                else:
                    self._liberer(self._valeur(e))
            elif isinstance(i, Si):
                self._si(i)
            elif isinstance(i, TantQue):
                self._tantque(i)
            elif isinstance(i, Pour):
                self._pour(i)
            elif isinstance(i, Retour):
                if self.fonction_courante is None:
                    self._emettre("end")
                    return
                if i.valeur is not None:
                    reg = self.retours[self.fonction_courante]
                    op = self._valeur(i.valeur, reg)
                    if op != reg:
                        self._emettre(f"let {reg} = {op}")
                    self._liberer(op)
                self._emettre("return")
            else:
                raise ErreurPicaxe(f"instruction non gérée sur PICAXE : {type(i).__name__}")
        except ErreurPicaxe as e:
            if not e.ligne:
                e.ligne = i.ligne
            raise

    # ── structures ───────────────────────────────────────────────────
    def _si(self, i: Si, sinon_si=False):
        cond, temps = self._condition(i.condition)
        self._emettre(f"if {cond} then")
        for t in temps:
            self._liberer(t)
        self.indent += 1
        self._bloc(i.corps_si)
        self.indent -= 1
        sinon = i.corps_sinon
        while len(sinon) == 1 and isinstance(sinon[0], Si) and self._condition_simple(sinon[0].condition):
            s = sinon[0]
            cond, temps = self._condition(s.condition)
            self._emettre(f"elseif {cond} then")
            for t in temps:
                self._liberer(t)
            self.indent += 1
            self._bloc(s.corps_si)
            self.indent -= 1
            sinon = s.corps_sinon
        if sinon:
            self._emettre("else")
            self.indent += 1
            self._bloc(sinon)
            self.indent -= 1
        self._emettre("endif")

    def _tantque(self, i: TantQue):
        if self._condition_simple(i.condition):
            cond, _ = self._condition(i.condition)
            self._emettre(f"do while {cond}")
            self.indent += 1
            self._bloc(i.corps)
            self.indent -= 1
            self._emettre("loop")
            return
        debut, corps, fin = self._etiquette("tantque"), self._etiquette("faire"), self._etiquette("fin_tantque")
        self._emettre(f"{debut}:")
        self.indent += 1
        cond, temps = self._condition(i.condition)
        self._emettre(f"if {cond} then {corps}")
        for t in temps:
            self._liberer(t)
        self._emettre(f"goto {fin}")
        self._emettre(f"{corps}:")
        self._bloc(i.corps)
        self._emettre(f"goto {debut}")
        self.indent -= 1
        self._emettre(f"{fin}:")

    def _pour(self, i: Pour):
        var = self._cible_affectation(i.variable)
        pas = 1
        if i.pas is not None:
            if isinstance(i.pas, OpUnaire) and i.pas.operateur == "-" and isinstance(i.pas.operande, Nombre):
                pas = -int(i.pas.operande.valeur)
            elif isinstance(i.pas, Nombre):
                pas = int(i.pas.valeur)
            else:
                raise ErreurPicaxe("le « pas » d'une boucle pour doit être un nombre fixe sur PICAXE", i.ligne)
            if pas == 0:
                raise ErreurPicaxe("une boucle « pour » ne peut pas avoir un pas de 0", i.ligne)
        a = self._valeur(i.debut, var)
        if pas > 0:
            b = self._valeur(i.fin)
            self._emettre(f"for {var} = {a} to {b}" + (f" step {pas}" if pas != 1 else ""))
            self._liberer(a)
            self._liberer(b)
            self.indent += 1
            self._bloc(i.corps)
            self.indent -= 1
            self._emettre(f"next {var}")
            return
        # pas négatif : boucle écrite à la main, pour ne jamais passer sous 0
        # (sur la puce, 0 - 1 donne 65535 et la boucle ne s'arrêterait pas)
        if a != var:
            self._emettre(f"let {var} = {a}")
            self._liberer(a)
        debut, fin = self._etiquette("pour"), self._etiquette("fin_pour")
        b = self._valeur(i.fin)
        borne = b
        if b in TEMPS:      # garder la borne dans une variable dédiée pendant la boucle
            borne = self._allouer(f"borne_{i.variable}_{self.etiquettes}")
            self._emettre(f"let {borne} = {b}")
            self._liberer(b)
        self._emettre(f"if {var} < {borne} then {fin}")
        self._emettre(f"{debut}:")
        self.indent += 1
        self._bloc(i.corps)
        t = self._temp()
        self._emettre(f"let {t} = {var} - {borne}")
        self._emettre(f"if {t} < {-pas} then {fin}")
        self._liberer(t)
        self._emettre(f"let {var} = {var} - {-pas}")
        self._emettre(f"goto {debut}")
        self.indent -= 1
        self._emettre(f"{fin}:")

    # ── conditions ───────────────────────────────────────────────────
    COMPARAISONS = {"==": "=", "!=": "<>", "<": "<", ">": ">", "<=": "<=", ">=": ">="}

    def _atome(self, e) -> bool:
        return isinstance(e, (Nombre, Booleen)) or (isinstance(e, Identifiant))

    def _est_fixe(self, e) -> bool:
        """Nombre, vrai/faux ou constante : le BASIC refuse un nombre à gauche d'une comparaison."""
        if isinstance(e, (Nombre, Booleen)):
            return True
        return isinstance(e, Identifiant) and e.nom not in self.parametres and \
            isinstance(self.constantes.get(e.nom), int)

    def _op_fixe(self, op: str) -> bool:
        """Opérande BASIC qui n'est pas une variable (nombre ou symbole de constante)."""
        return op.isdigit() or any(isinstance(v, int) and _nom_basic(n) == op
                                   for n, v in self.constantes.items())

    def _condition_simple(self, e) -> bool:
        """Condition traduisible sans calcul préalable (utile pour do while / elseif)."""
        if isinstance(e, OpBinaire) and e.operateur in self.COMPARAISONS:
            return self._atome(e.gauche) and self._atome(e.droite) and \
                not (self._est_fixe(e.gauche) and self._est_fixe(e.droite))
        if isinstance(e, OpBinaire) and e.operateur in ("et", "ou"):
            return self._condition_simple(e.gauche) and self._condition_simple(e.droite) and \
                not self._melange_et_ou(e)
        if isinstance(e, (Identifiant, Booleen)):
            return not self._est_fixe(e)
        return False

    def _melange_et_ou(self, e) -> bool:
        ops = set()

        def v(x):
            if isinstance(x, OpBinaire) and x.operateur in ("et", "ou"):
                ops.add(x.operateur)
                v(x.gauche)
                v(x.droite)
        v(e)
        return len(ops) > 1

    def _condition(self, e):
        """Renvoie (texte de la condition, temporaires à libérer après le « if »)."""
        temps = []
        if isinstance(e, OpBinaire) and e.operateur in self.COMPARAISONS:
            g = self._valeur(e.gauche)
            d = self._valeur(e.droite)
            op = self.COMPARAISONS[e.operateur]
            if self._op_fixe(g):
                if not self._op_fixe(d):
                    # « 5 > x » s'écrit « x < 5 » : un nombre ne peut pas être à gauche
                    miroir = {"=": "=", "<>": "<>", "<": ">", ">": "<", "<=": ">=", ">=": "<="}
                    g, d, op = d, g, miroir[op]
                else:
                    t = self._temp()
                    self._emettre(f"let {t} = {g}")
                    g = t
            temps += [g, d]
            return f"{g} {op} {d}", temps
        if isinstance(e, OpBinaire) and e.operateur in ("et", "ou") and not self._melange_et_ou(e):
            parties = []
            for cote in (e.gauche, e.droite):
                c, t = self._condition(cote)
                parties.append(c)
                temps += t
            mot = "and" if e.operateur == "et" else "or"
            return f" {mot} ".join(parties), temps
        # cas général : on calcule une valeur 0 / 1
        op = self._valeur(e)
        if self._op_fixe(op):
            t = self._temp()
            self._emettre(f"let {t} = {op}")
            op = t
        return f"{op} <> 0", [op]

    # ── valeurs (expressions) ────────────────────────────────────────
    OPERATEURS = {"+": "+", "-": "-", "*": "*", "/": "/", "%": "//"}

    def _valeur(self, e: Expression, destination: str = None) -> str:
        """Calcule une expression ; renvoie un opérande (nombre, nom, registre)."""
        if isinstance(e, Nombre):
            if not float(e.valeur).is_integer():
                raise ErreurPicaxe(f"le nombre {e.valeur} a une virgule : la puce ne connaît que les entiers", e.ligne)
            v = int(e.valeur)
            if v < 0 or v > 65535:
                raise ErreurPicaxe(f"le nombre {v} sort de la plage 0 à 65535 de la puce", e.ligne)
            return str(v)
        if isinstance(e, Booleen):
            return "1" if e.valeur else "0"
        if isinstance(e, Chaine):
            if self._est_broche(e.valeur):
                return e.valeur.strip().upper()
            raise ErreurPicaxe("un texte ne peut servir qu'à afficher(…) sur PICAXE", e.ligne)
        if isinstance(e, Identifiant):
            if e.nom in self.parametres:
                return self.parametres[e.nom]
            if e.nom in self.symboles:
                return self.symboles[e.nom]
            if e.nom in self.constantes:
                v = self.constantes[e.nom]
                if isinstance(v, int):
                    return str(v)
                raise ErreurPicaxe(f"« {e.nom} » contient du texte : utilisable seulement dans afficher(…)", e.ligne)
            raise ErreurPicaxe(f"« {e.nom} » est utilisé avant d'avoir reçu une valeur", e.ligne)
        if isinstance(e, OpUnaire):
            if e.operateur == "-":
                if isinstance(e.operande, Nombre):
                    raise ErreurPicaxe("les nombres négatifs n'existent pas sur PICAXE (0 à 65535)", e.ligne)
                x = self._valeur(e.operande)
                t = destination if destination and destination != x else self._temp_pour(x)
                self._emettre(f"let {t} = 0 - {x}")
                self.r.ajouter_avertissement(f"ligne {e.ligne} : un résultat négatif devient un très grand nombre sur PICAXE")
                if x != t:
                    self._liberer(x)
                return t
            if e.operateur == "non":
                cond, temps = self._condition(e.operande)
                t = destination or self._temp()
                self._si_valeur(cond, t, "0", "1")
                for x in temps:
                    if x != t:
                        self._liberer(x)
                return t
        if isinstance(e, OpBinaire):
            if e.operateur in self.OPERATEURS:
                g = self._valeur(e.gauche)
                d = self._valeur(e.droite)
                t = self._choisir_temp(destination, g, d)
                if g == t:
                    self._emettre(f"let {t} = {t} {self.OPERATEURS[e.operateur]} {d}")
                elif d == t:
                    if e.operateur in ("+", "*"):
                        self._emettre(f"let {t} = {t} {self.OPERATEURS[e.operateur]} {g}")
                    else:
                        t2 = self._temp()
                        self._emettre(f"let {t2} = {g} {self.OPERATEURS[e.operateur]} {d}")
                        self._liberer(t)
                        t = t2
                else:
                    self._emettre(f"let {t} = {g} {self.OPERATEURS[e.operateur]} {d}")
                for x in (g, d):
                    if x != t:
                        self._liberer(x)
                return t
            if e.operateur in ("et", "ou"):
                # chaque côté devient 0 ou 1 : « et » = produit, « ou » = somme plafonnée à 1
                g = self._booleen(e.gauche)
                d = self._booleen(e.droite)
                t = self._choisir_temp(destination, g, d)
                if t == d and t != g:
                    g, d = d, g
                mot = "*" if e.operateur == "et" else "+"
                self._emettre(f"let {t} = {g} {mot} {d}" + (" max 1" if mot == "+" else ""))
                for x in (g, d):
                    if x != t:
                        self._liberer(x)
                return t
            # comparaison utilisée comme valeur → 0 ou 1
            cond, temps = self._condition(e)
            t = destination or self._temp()
            self._si_valeur(cond, t, "1", "0")
            for x in temps:
                if x != t:
                    self._liberer(x)
            return t
        if isinstance(e, AppelFonction):
            return self._appel(e, destination=destination)
        if isinstance(e, (Liste, AccesIndex)):
            raise ErreurPicaxe("les listes ne sont pas disponibles sur PICAXE", e.ligne)
        raise ErreurPicaxe(f"expression non gérée : {type(e).__name__}", getattr(e, "ligne", 0))

    def _booleen(self, e) -> str:
        """Valeur 0 ou 1 d'une condition quelconque."""
        if isinstance(e, Booleen):
            return "1" if e.valeur else "0"
        if isinstance(e, OpBinaire) and e.operateur in self.COMPARAISONS or \
                (isinstance(e, OpUnaire) and e.operateur == "non") or \
                (isinstance(e, OpBinaire) and e.operateur in ("et", "ou")):
            return self._valeur(e)
        x = self._valeur(e)
        t = self._temp_pour(x)
        self._emettre(f"let {t} = {x} max 1")
        if x != t:
            self._liberer(x)
        return t

    def _si_valeur(self, cond, t, si_vrai, si_faux):
        self._emettre(f"if {cond} then")
        self._emettre(f"    let {t} = {si_vrai}")
        self._emettre("else")
        self._emettre(f"    let {t} = {si_faux}")
        self._emettre("endif")

    def _temp_pour(self, x):
        return x if x in TEMPS else self._temp()

    def _choisir_temp(self, destination, g, d):
        # écrire directement dans la variable de destination si elle n'est pas lue à droite
        if destination and destination != d:
            if g == destination:
                return destination
            return destination
        if g in TEMPS:
            return g
        if d in TEMPS:
            return d
        return self._temp()

    # ── fonctions natives et appels ──────────────────────────────────
    def _appel(self, e: AppelFonction, instruction=False, destination=None) -> str:
        n, a = e.nom, e.arguments

        def args(nb, nom=n):
            if len(a) != nb:
                raise ErreurPicaxe(f"{nom}(…) attend {nb} valeur(s)", e.ligne)

        if n == "configurer_pin":
            args(2)
            mode = a[1]
            entree = isinstance(mode, Identifiant) and mode.nom.upper().startswith("ENTR")
            b = self._broche(a[0], "entree" if entree else "sortie")
            self._emettre(f"{'input' if entree else 'output'} {b}")
            return ""
        if n in ("allumer_pin", "eteindre_pin", "basculer_pin"):
            args(1)
            b = self._broche(a[0], "sortie")
            self._emettre({"allumer_pin": "high", "eteindre_pin": "low", "basculer_pin": "toggle"}[n] + f" {b}")
            return ""
        if n == "attendre":
            args(1)
            if isinstance(a[0], Nombre) and int(a[0].valeur) > 65535:
                reste = int(a[0].valeur)
                while reste > 0:
                    self._emettre(f"pause {min(reste, 65535)}")
                    reste -= 65535
                return ""
            x = self._valeur(a[0])
            self._emettre(f"pause {x}")
            self._liberer(x)
            return ""
        if n == "lire_pin":
            args(1)
            self._broche(a[0], "entree")
            t = destination or self._temp()
            b = self._broche_brute(a[0])
            self._emettre(f"let {t} = pin{b}")
            return t
        if n == "lire_adc":
            args(1)
            b = self._broche(a[0], "adc")
            t = destination or self._temp()
            canaux = self.puce.get("canaux_adc")
            if canaux:          # X2 : n° de canal ADC, déclaré dans adcsetup
                brute = self._broche_brute(a[0])
                c = canaux[brute]
                self.canaux_utilises.add(c)
                self._emettre(f"readadc10 {c}, {t}    ' {brute} = canal ADC{c}")
            else:
                self._emettre(f"readadc10 {b}, {t}")
            return t
        if n == "configurer_pwm":
            args(2)
            b = self._broche(a[0], "pwm")
            if not isinstance(a[1], Nombre):
                raise ErreurPicaxe("la fréquence du PWM doit être un nombre fixe sur PICAXE", e.ligne)
            freq = int(a[1].valeur)
            mhz = self.puce.get("horloge_mhz", 4)
            base = mhz * 250_000            # fréquence = horloge / (4 × div × (période + 1))
            choix = None
            for div, mot in ((1, ""), (4, "pwmdiv4, "), (16, "pwmdiv16, "), (64, "pwmdiv64, ")):
                periode = round(base / (div * freq)) - 1 if freq > 0 else 0
                if 0 < periode <= 255:
                    choix = (mot, periode, div)
                    break
            if not choix:
                raise ErreurPicaxe(f"fréquence PWM {freq} Hz impossible à {mhz} MHz "
                                   f"(de {base // (64 * 256) + 1} Hz à {base // 2 // 1000} kHz environ)", e.ligne)
            mot, periode, div = choix
            brute = self._broche_brute(a[0])
            jumelles = self.puce.get("pwm_meme_minuterie", [])
            if brute in jumelles:
                for autre in jumelles:
                    if autre != brute and autre in self.pwm_periodes and \
                            self.pwm_periodes[autre] != periode:
                        raise ErreurPicaxe(f"{brute} et {autre} partagent la même minuterie "
                                           f"sur la {self.cible.nom} : donnez-leur la même fréquence", e.ligne)
            meme_groupe = brute in jumelles and all(x in jumelles for x in self.pwm_divs)
            if "horloge_mhz" in self.puce and (div > 1 or any(
                    d > 1 for d in self.pwm_divs.values())) and self.pwm_divs and \
                    brute not in self.pwm_divs and not meme_groupe:
                self.r.ajouter_avertissement(
                    f"ligne {e.ligne} : sur la {self.cible.nom}, chaque nouveau pwmout remet les autres "
                    "sorties PWM en « pwmdiv1 » (manuel 2, pwmout) : préférez des fréquences "
                    f"d'au moins {base // 256 + 1} Hz quand plusieurs sorties PWM servent")
            self.pwm_divs[brute] = div
            self.pwm_periodes[brute] = periode
            reelle = base / (div * (periode + 1))
            if abs(reelle - freq) / freq > 0.02:
                self.r.ajouter_avertissement(f"ligne {e.ligne} : PWM réglé à {reelle:.0f} Hz (au plus près de {freq} Hz)")
            self._emettre(f"pwmout {mot}{b}, {periode}, 0")
            return ""
        if n == "regler_pwm":
            args(2)
            b = self._broche(a[0], "pwm")
            brute = self._broche_brute(a[0])
            if brute not in self.pwm_periodes:
                raise ErreurPicaxe(f"appelez d'abord configurer_pwm({brute}, fréquence)", e.ligne)
            periode = self.pwm_periodes[brute]
            if isinstance(a[1], Nombre):
                pct = max(0, min(100, int(a[1].valeur)))
                self._emettre(f"pwmduty {b}, {(periode + 1) * 4 * pct // 100}")
                return ""
            x = self._valeur(a[1])
            t = self._temp_pour(x)
            # rapport = pourcentage × 4 × (période + 1) / 100, sans dépasser 65535 ;
            # « max 100 » plafonne à 100 % (au-delà le manuel annonce un signal erratique)
            self._emettre(f"let {t} = {x} max 100 * {periode + 1} / 25")
            self._emettre(f"pwmduty {b}, {t}")
            self._liberer(t)
            self._liberer(x)
            return ""
        if n in ("afficher", "UART_envoyer"):
            self._afficher(a, nouvelle_ligne=(n == "afficher"))
            return ""
        if n == "EEPROM_ecrire":
            args(2)
            ad, v = self._valeur(a[0]), self._valeur(a[1])
            self._emettre(f"write {ad}, {v}")
            self._liberer(ad)
            self._liberer(v)
            return ""
        if n == "EEPROM_lire":
            args(1)
            ad = self._valeur(a[0])
            t = destination or self._temp()
            self._emettre(f"read {ad}, {t}")
            self._liberer(ad)
            return t
        if n == "recevoir_valeur":
            # ligne « NOM=valeur » reçue par le câble de programmation :
            # serrxd attend « NOM= » au plus 0,1 s, puis lit le nombre
            # (manuel 2, serrxd). Sans message, la valeur précédente reste.
            args(1)
            if not isinstance(a[0], Chaine):
                raise ErreurPicaxe('recevoir_valeur attend un nom entre '
                                   'guillemets, par exemple recevoir_valeur("LED")',
                                   e.ligne)
            nom = re.sub(r"[^A-Za-z0-9_]", "", _sans_accents(a[0].valeur)).upper()
            if not nom:
                raise ErreurPicaxe("recevoir_valeur : nom vide", e.ligne)
            if nom not in self.recus:
                self.recus[nom] = self._allouer("recu_" + nom)
            v = self.recus[nom]
            suite = self._etiquette("recu")
            self._emettre(f'serrxd [100, {suite}], ("{nom}="), #{v}')
            self._emettre(f"{suite}:")
            if destination:
                self._emettre(f"let {destination} = {v}")
                return destination
            return v
        if n == "aleatoire":
            args(2)
            if self.rnd is None:
                self.rnd = self._allouer("hasard")
            lo, hi = self._valeur(a[0]), self._valeur(a[1])
            t = destination or self._temp()
            self._emettre(f"random {self.rnd}")
            if lo.isdigit() and hi.isdigit():
                self._emettre(f"let {t} = {self.rnd} // {int(hi) - int(lo) + 1} + {lo}")
            else:
                t2 = self._temp()
                self._emettre(f"let {t2} = {hi} - {lo} + 1")
                self._emettre(f"let {t} = {self.rnd} // {t2} + {lo}")
                self._liberer(t2)
            self._liberer(lo)
            self._liberer(hi)
            return t
        if n in ("min", "max"):
            args(2)
            g, d = self._valeur(a[0]), self._valeur(a[1])
            t = self._choisir_temp(destination, g, d)
            # sur PICAXE, « a min b » limite a vers le bas : c'est le plus grand des deux
            mot = "min" if n == "max" else "max"
            if d == t:
                g, d = d, g
            self._emettre(f"let {t} = {g} {mot} {d}" if g != t else f"let {t} = {t} {mot} {d}")
            for x in (g, d):
                if x != t:
                    self._liberer(x)
            return t
        if n == "abs":
            args(1)
            self.r.ajouter_avertissement(f"ligne {e.ligne} : abs() est sans effet sur PICAXE (pas de nombres négatifs)")
            return self._valeur(a[0], destination)
        if n == "carre":
            args(1)
            x = self._valeur(a[0])
            t = self._temp_pour(x) if not destination else destination
            self._emettre(f"let {t} = {x} * {x}")
            if x != t:
                self._liberer(x)
            return t
        if n in self.fonctions:
            f = self.fonctions[n]
            if len(a) != len(f.parametres):
                raise ErreurPicaxe(f"{n}(…) attend {len(f.parametres)} valeur(s)", e.ligne)
            regs = self.registres_parametres.get(n, {})
            for prm, arg in zip(f.parametres, a):
                op = self._valeur(arg, regs[prm])
                if op != regs[prm]:
                    self._emettre(f"let {regs[prm]} = {op}")
                self._liberer(op)
            self._emettre(f"gosub {_nom_basic(n)}")
            if n in self.retours:
                if instruction:
                    return ""
                t = destination or self._temp()
                self._emettre(f"let {t} = {self.retours[n]}")
                return t
            if not instruction:
                raise ErreurPicaxe(f"la fonction « {n} » ne renvoie pas de valeur", e.ligne)
            return ""
        raise ErreurPicaxe(f"« {n}(…) » n'existe pas sur PICAXE", e.ligne)

    def _afficher(self, args, nouvelle_ligne=True):
        morceaux = []

        def aplatir(x):
            if isinstance(x, OpBinaire) and x.operateur == "+" and self._contient_texte(x):
                aplatir(x.gauche)
                aplatir(x.droite)
            else:
                morceaux.append(x)
        for x in args:
            aplatir(x)
        parties, temps = [], []
        for m in morceaux:
            if isinstance(m, Chaine) or (isinstance(m, Identifiant) and isinstance(self.constantes.get(m.nom), str)
                                         and not self._est_broche(self.constantes.get(m.nom))):
                texte = m.valeur if isinstance(m, Chaine) else self.constantes[m.nom]
                propre = _sans_accents(texte).replace('"', "'")
                if propre != texte:
                    pass
                for i, bout in enumerate(propre.split("\n")):
                    if i:
                        parties += ["cr", "lf"]
                    if bout:
                        parties.append(f'"{bout}"')
            else:
                op = self._valeur(m)
                temps.append(op)
                parties.append(op if not op.isdigit() else f'"{op}"')
                if not op.isdigit():
                    parties[-1] = "#" + op
        if nouvelle_ligne:
            parties += ["cr", "lf"]
        if parties:
            self._emettre(f"sertxd({', '.join(parties)})")
        for t in temps:
            self._liberer(t)

    def _contient_texte(self, x) -> bool:
        if isinstance(x, Chaine):
            return True
        if isinstance(x, Identifiant) and isinstance(self.constantes.get(x.nom), str):
            return True
        if isinstance(x, OpBinaire) and x.operateur == "+":
            return self._contient_texte(x.gauche) or self._contient_texte(x.droite)
        return False
