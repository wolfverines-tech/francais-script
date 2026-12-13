"""
Français'Script v9.1 — Backend PIC16 (mid-range) complet
========================================================

Compile Français'Script en assembleur PIC16 (syntaxe MPASM / gpasm).

Modèle :
- nombres sur 8 bits (0 à 255, calculs modulo 256) ; attendre() accepte
  jusqu'à 65535 ms ;
- variables en RAM statique ; variables du programme (niveau racine et
  au_demarrage) partagées ; fonctions avec paramètres, sans récursion ;
- le code reste en banque 0 et n'en sort que le temps d'un accès registre ;
- sorties via registres fantômes (évite le piège lire-modifier-écrire) ;
- pile matérielle de 8 niveaux vérifiée à la compilation.

Fonctions natives : broches (configurer/allumer/eteindre/basculer/lire),
attendre, afficher et UART (628A/648A/877A), lire_adc (877A),
EEPROM_ecrire/lire, configurer_pwm/regler_pwm (CCP1), interruptions
au_front_rb0() (front montant sur RB0) et au_minuterie() (toutes les 10 ms).
"""
from __future__ import annotations

import unicodedata

from ..noyau.arbre import (
    Programme, DefinitionFonction, Instruction, Expression, Assignation,
    Si, TantQue, Pour, ExpressionInstruction, Retour, Nombre, Chaine,
    Booleen, Identifiant, OpBinaire, OpUnaire, AppelFonction,
)
from .backend_base import BackendBase, ResultatCompilation, noms_affectes
from .pic16_puces import PUCES, noms_broches_predefinis


class ErreurPIC(Exception):
    """Erreur de compilation avec message lisible."""


EVENEMENTS_IT = {"au_front_rb0": "INTF", "au_front_gp2": "INTF",
                 "au_minuterie": "T0IF"}

# Profondeur de pile utilisée par chaque routine d'exécution
PROFONDEUR_ROUTINE = {
    "_fs_mul": 1, "_fs_div": 1, "_fs_attendre": 2, "_fs_tx": 1,
    "_fs_tx_dec": 3, "_fs_rx": 1, "_fs_adc": 1, "_fs_ee_lire": 1,
    "_fs_ee_ecrire": 1, "_fs_pwm": 1,
    "_fs_i2c_ecrire": 2, "_fs_i2c_lire": 2, "_fs_i2c_octet": 1,
    "_fs_i2c_lit_octet": 1, "_fs_i2c_start": 0, "_fs_i2c_stop": 0,
    "_fs_spi_transfert": 0,
}

INTERDIT_EN_IT = {
    "_fs_mul": "les multiplications et divisions",
    "_fs_div": "les multiplications et divisions",
    "_fs_attendre": "attendre()",
    "_fs_tx": "l'envoi série (afficher, UART_envoyer)",
    "_fs_tx_dec": "l'envoi série (afficher, UART_envoyer)",
    "_fs_rx": "UART_lire()",
    "_fs_adc": "lire_adc()",
    "_fs_ee_lire": "l'EEPROM", "_fs_ee_ecrire": "l'EEPROM",
    "_fs_i2c_ecrire": "les envois I2C",
    "_fs_i2c_lire": "les lectures I2C",
    "_fs_spi_transfert": "les envois SPI",
    "_fs_pwm": "regler_pwm()",
}


def ident(nom: str) -> str:
    """Nom Français'Script → identifiant ASCII accepté par l'assembleur."""
    s = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode()
    return "".join(c if c.isalnum() or c == "_" else "_" for c in s)


class BackendPIC16(BackendBase):
    nom = "PIC16"
    extension_sortie = ".asm"

    def __init__(self, cible):
        super().__init__(cible)
        if cible.nom not in PUCES:
            raise ValueError(f"PIC non décrit : {cible.nom}")
        self.puce = PUCES[cible.nom]

    # ═════════════════════════════════════════════════════════════
    # POINT D'ENTRÉE
    # ═════════════════════════════════════════════════════════════

    def compiler(self, programme: Programme) -> ResultatCompilation:
        res = ResultatCompilation(succes=True, extension=".asm")
        self.res = res
        try:
            code = self._compiler(programme)
            res.code_source = code
            from .assembleur_pic16 import assembler, ErreurAssemblage
            try:
                texte_hex = assembler(code, self.puce.nom)
            except ErreurAssemblage as e:
                raise ErreurPIC(f"Erreur interne d'assemblage : {e}") from e
            res.metadonnees = {
                "lignes": len(code.splitlines()),
                "cible": self.cible.nom, "backend": self.nom,
                "instructions": self.nb_instructions,
                "ram_octets": self.ram_utilisee,
                "ram_totale": self.ram_totale,
                "pile": self.pile_max,
                "horloge": self.fosc,
                "hex": texte_hex,
                # pour le simulateur : ce que le programme utilise
                "sorties": sorted(self.sorties),
                "entrees": sorted(self.entrees | (
                    {self.puce.broche_int} if self.evt_int else set())),
                "adc": sorted(c for c in self.canaux_adc if c != "?"),
                "uart": self.uart_utilisee,
                "pwm": self.pwm,
            }
        except ErreurPIC as e:
            res.ajouter_erreur(str(e))
        return res

    # ═════════════════════════════════════════════════════════════
    # ANALYSE
    # ═════════════════════════════════════════════════════════════

    def _preparer(self, prog: Programme):
        self.prog = prog
        self.fosc = prog.horloge or self.cible.ressources.frequence_hz
        self.fonctions = {f.nom: f for f in prog.fonctions}
        affectes = set()
        for f in prog.fonctions:
            affectes |= noms_affectes(f.corps)
        # Constantes = noms racine jamais réaffectés
        self.constantes = {n: v for n, v in prog.constantes.items()
                           if n not in affectes}
        self.var_programme = {n for n in prog.constantes if n in affectes}
        dem = self.fonctions.get("au_demarrage")
        if dem:
            self.var_programme |= noms_affectes(dem.corps)
        self.broches_nom = noms_broches_predefinis(self.puce)
        # interruption sur front : RB0/INT (16F) ou GP2/INT (12F)
        bon = "au_front_gp2" if self.puce.famille == "12F" else "au_front_rb0"
        mauvais = "au_front_rb0" if bon == "au_front_gp2" else "au_front_gp2"
        if mauvais in self.fonctions:
            raise ErreurPIC(f"{mauvais}() n'existe pas sur {self.puce.nom} : "
                            f"utilise {bon}().")
        self.evt_int = bon if bon in self.fonctions else None
        self.predefinis = {"SORTIE": 0, "ENTREE": 1, "vrai": 1, "faux": 0,
                           **self.broches_nom}
        self.a_interruptions = any(n in self.fonctions
                                   for n in EVENEMENTS_IT)

    def _verifier_recursion(self):
        visite, pile = set(), []

        def dfs(nom):
            if nom in pile:
                cycle = " → ".join(pile[pile.index(nom):] + [nom])
                raise ErreurPIC(
                    f"Récursion interdite sur PIC (pile de 8 niveaux) : "
                    f"{cycle}")
            if nom in visite:
                return
            pile.append(nom)
            for c in self.appels.get(nom, ()):
                dfs(c)
            pile.pop()
            visite.add(nom)
        for n in self.appels:
            dfs(n)

    def _profondeur(self, nom, memo=None) -> int:
        memo = {} if memo is None else memo
        if nom in memo:
            return memo[nom]
        p = max([0] + [self._profondeur(c, memo) for c in self.appels[nom]]
                + [PROFONDEUR_ROUTINE[r] for r in self.routines[nom]])
        memo[nom] = 1 + p
        return memo[nom]

    # ═════════════════════════════════════════════════════════════
    # ÉMISSION
    # ═════════════════════════════════════════════════════════════

    def e(self, op, args="", com=""):
        ligne = f"        {op:<8}{args}"
        if com:
            ligne = f"{ligne:<40}; {com}"
        self.lignes.append(ligne)

    def label(self, nom):
        self.lignes.append(f"{nom}")

    def nouveau_label(self, base="L"):
        self.n_label += 1
        return f"{base}{self.n_label}"

    def commentaire(self, texte):
        self.lignes.append(f"        ; {texte}")

    def banque(self, n):
        """Sélectionne la banque n (0 à 3)."""
        if self.puce.banques == 4:
            self.e("BSF" if n & 2 else "BCF", "STATUS,RP1")
        self.e("BSF" if n & 1 else "BCF", "STATUS,RP0")

    def banque_de(self, reg):
        return (self.puce.sfr[reg] >> 7) & 3

    def sfr_ecrire_w(self, reg):
        """W → registre (quelle que soit sa banque), retour en banque 0."""
        b = self.banque_de(reg)
        if b:
            self.banque(b)
        self.e("MOVWF", reg)
        if b:
            self.banque(0)

    def sfr_bit(self, instr, reg, bit):
        b = self.banque_de(reg)
        if b:
            self.banque(b)
        self.e(instr, f"{reg},{bit}")
        if b:
            self.banque(0)

    # ─── mémoire ────────────────────────────────────────────────

    def var(self, nom, commune=False):
        """Réserve (une fois) un octet de RAM ; renvoie son symbole."""
        if nom not in self.memoire:
            self.memoire[nom] = commune
        return nom

    def _allouer(self):
        """Place les symboles en RAM (commune d'abord pour le système)."""
        p = self.puce
        communs = [n for n, c in self.memoire.items() if c]
        normaux = [n for n, c in self.memoire.items() if not c]
        if p.ram_commune and p.ram_commune != p.ram[0]:
            libres_c = list(range(p.ram_commune[0], p.ram_commune[1] + 1))
        else:
            libres_c = []
        libres = [a for d, f in p.ram for a in range(d, f + 1)]
        if not libres_c:              # 16F84A : toute la RAM est commune
            libres_c = libres
        adresses = {}
        for n in communs:
            if not libres_c:
                raise ErreurPIC("RAM commune épuisée.")
            a = libres_c.pop(0)
            if a in libres:
                libres.remove(a)
            adresses[n] = a
        reste = libres + [a for a in libres_c if a not in libres]
        for n in normaux:
            if not reste:
                raise ErreurPIC(
                    f"RAM insuffisante : {len(self.memoire)} octets "
                    f"demandés, {self.ram_totale} disponibles sur "
                    f"{p.nom}. Réduis le nombre de variables.")
            adresses[n] = reste.pop(0)
        self.ram_utilisee = len(adresses)
        return adresses

    # ─── résolution des noms ────────────────────────────────────

    def nom_ram(self, nom):
        """Symbole RAM d'une variable dans la fonction courante."""
        f = self.fonction
        if nom in f.parametres:
            return self.var(f"{self.pref}_p_{ident(nom)}")
        if nom in self.locales:
            return self.var(f"{self.pref}_{ident(nom)}")
        if nom in self.var_programme:
            return self.var(f"v_{ident(nom)}")
        return None

    def valeur_constante(self, e):
        """Valeur entière connue à la compilation, sinon None."""
        if isinstance(e, Nombre):
            if isinstance(e.valeur, float) and not e.valeur.is_integer():
                raise ErreurPIC(f"Ligne {e.ligne} : pas de nombres à virgule "
                                "sur PIC (entiers de 0 à 255).")
            return int(e.valeur)
        if isinstance(e, Booleen):
            return 1 if e.valeur else 0
        if isinstance(e, Identifiant):
            if self.nom_ram(e.nom):
                return None
            if e.nom in self.constantes:
                return self.valeur_constante(self.constantes[e.nom])
            if e.nom in self.predefinis:
                return self.predefinis[e.nom]
            return None
        if isinstance(e, OpUnaire) and e.operateur == "-":
            v = self.valeur_constante(e.operande)
            return None if v is None else -v
        if isinstance(e, OpBinaire) and e.operateur in "+-*":
            a, b = (self.valeur_constante(e.gauche),
                    self.valeur_constante(e.droite))
            if a is None or b is None:
                return None
            return {"+": a + b, "-": a - b, "*": a * b}[e.operateur]
        return None

    def octet(self, v, e):
        if not 0 <= v <= 255:
            raise ErreurPIC(
                f"Ligne {getattr(e, 'ligne', 0) or self.ligne} : {v} ne tient pas sur un "
                "octet. Sur PIC, les nombres vont de 0 à 255 (sauf dans "
                "attendre(), jusqu'à 65535).")
        return v

    # ═════════════════════════════════════════════════════════════
    # EXPRESSIONS → résultat dans W
    # ═════════════════════════════════════════════════════════════

    def temp(self, k):
        return self.var(f"{self.pref}_t{k}")

    def expr(self, e):
        c = self.valeur_constante(e)
        if c is not None:
            if -255 <= c < 0:
                self.res.ajouter_avertissement(
                    f"Ligne {getattr(e, 'ligne', 0) or self.ligne} : {c} devient "
                    f"{c + 256} (sur PIC, les nombres vont de 0 à 255, "
                    "calculs modulo 256).")
                c += 256
            self.e("MOVLW", f"D'{self.octet(c, e)}'")
            return
        if isinstance(e, Identifiant):
            ram = self.nom_ram(e.nom)
            if ram is None:
                if e.nom in self.constantes:
                    raise ErreurPIC(f"Ligne {e.ligne} : « {e.nom} » est un "
                                    "texte, utilisable seulement dans "
                                    "afficher().")
                raise ErreurPIC(f"Ligne {e.ligne} : variable « {e.nom} » "
                                "inconnue (utilisée avant d'être définie ?)")
            self.e("MOVF", f"{ram},W")
        elif isinstance(e, Chaine):
            raise ErreurPIC(f"Ligne {e.ligne} : un texte ne peut servir que "
                            "dans afficher() ou UART_envoyer() sur PIC.")
        elif isinstance(e, OpUnaire):
            self.expr(e.operande)
            if e.operateur == "non":
                self.booleen()
                self.e("XORLW", "1")
            else:
                self.e("SUBLW", "0", "0 - W")
        elif isinstance(e, OpBinaire):
            self.binaire(e)
        elif isinstance(e, AppelFonction):
            self.appel(e)
        else:
            raise ErreurPIC(f"Expression non gérée sur PIC : "
                            f"{type(e).__name__}")

    def booleen(self):
        """W → 0 ou 1 (C = 1 si W ≠ 0 après W + 255)."""
        self.e("ADDLW", "D'255'")
        self.e("MOVLW", "0")
        self.e("BTFSC", "STATUS,C")
        self.e("MOVLW", "1")

    def deux(self, a, b):
        """a → temporaire, b → W. Renvoie le temporaire."""
        t = self.temp(self.prof)
        self.prof += 1
        self.prof_max = max(self.prof_max, self.prof)
        self.expr(a)
        if self.prof_bool:
            pass
        self.e("MOVWF", t)
        self.expr(b)
        self.prof -= 1
        return t

    def binaire(self, e):
        op = e.operateur
        if op in ("et", "ou"):
            t = self.temp(self.prof)
            self.prof += 1
            self.prof_max = max(self.prof_max, self.prof)
            self.expr(e.gauche)
            self.booleen()
            self.e("MOVWF", t)
            self.expr(e.droite)
            self.booleen()
            self.prof -= 1
            self.e("ANDWF" if op == "et" else "IORWF", f"{t},W")
            return
        if op in (">", "<="):                 # b - a : on inverse l'ordre
            t = self.deux(e.droite, e.gauche)
        else:
            t = self.deux(e.gauche, e.droite)
        if op == "+":
            self.e("ADDWF", f"{t},W")
        elif op == "-":
            self.e("SUBWF", f"{t},W", "gauche - droite")
        elif op == "&":
            self.e("ANDWF", f"{t},W")
        elif op == "|":
            self.e("IORWF", f"{t},W")
        elif op in ("*", "/", "%"):
            self.e("MOVWF", self.var("_MB", True))
            self.e("MOVF", f"{t},W")
            self.e("MOVWF", self.var("_MA", True))
            routine = "_fs_mul" if op == "*" else "_fs_div"
            self.appeler_routine(routine)
            if op == "%":
                self.e("MOVF", "_MA,W", "reste")
        elif op in ("==", "!="):
            self.e("XORWF", f"{t},W")
            self.e("MOVLW", "1" if op == "==" else "0")
            self.e("BTFSS", "STATUS,Z")
            self.e("MOVLW", "0" if op == "==" else "1")
        elif op in ("<", ">", "<=", ">="):
            # t - W : C = 1 si t >= W
            self.e("SUBWF", f"{t},W")
            vrai_si_c = op in (">=", "<=")
            self.e("MOVLW", "0" if vrai_si_c else "1")
            self.e("BTFSC", "STATUS,C")
            self.e("MOVLW", "1" if vrai_si_c else "0")
        else:
            raise ErreurPIC(f"Ligne {e.ligne} : opérateur « {op} » non "
                            "disponible sur PIC.")

    def appeler_routine(self, nom):
        self.routines[self.fonction.nom].add(nom)
        self.e("CALL", nom)

    # ═════════════════════════════════════════════════════════════
    # APPELS : fonctions natives et fonctions du programme
    # ═════════════════════════════════════════════════════════════

    def broche(self, e, role):
        code = self.valeur_constante(e)
        if code is None:
            import re
            if isinstance(e, Identifiant) and \
                    re.fullmatch(r"R[A-E][0-7]|GP[0-7]", e.nom):
                p = self.puce
                dispo = ("GP0 à GP5" if "GP" in p.ports else "ports " +
                         ", ".join(sorted(p.ports)))
                raise ErreurPIC(f"Ligne {e.ligne} : la broche {e.nom} n'existe "
                                f"pas sur {p.nom} ({dispo}).")
            raise ErreurPIC(f"Ligne {e.ligne} : sur PIC, le numéro de broche "
                            "doit être une constante (ex. LED = 0 ou RA2).")
        pb = self.puce.broche(code)
        if pb is None:
            noms = {v: k for k, v in self.broches_nom.items()}
            raise ErreurPIC(f"Ligne {e.ligne} : la broche "
                            f"{noms.get(code, code)} n'existe pas sur "
                            f"{self.puce.nom} (ports : "
                            f"{', '.join(sorted(self.puce.ports))}).")
        if role == "sortie":
            if code in self.puce.entree_seule:
                raise ErreurPIC(f"Ligne {e.ligne} : {self.puce.nom_broche(code)}"
                                " est une entrée seule sur "
                                f"{self.puce.nom}.")
            if self.puce.uart and code in self.puce.uart.values() and \
                    self.uart_utilisee:
                raise ErreurPIC(f"Ligne {e.ligne} : "
                                f"{self.puce.nom_broche(code)} est utilisée "
                                "par la liaison série (UART).")
            self.sorties.add(code)
        return pb

    def sortie(self, e, op):
        port, bit = self.broche(e.arguments[0], "sortie")
        ombre = self.var(f"_SH_{port}", True)
        garde = self.a_interruptions and self.fonction.nom not in EVENEMENTS_IT
        if garde:
            self.e("BCF", "INTCON,GIE")
        if op == "allumer":
            self.e("BSF", f"{ombre},{bit}")
        elif op == "eteindre":
            self.e("BCF", f"{ombre},{bit}")
        else:
            self.e("MOVLW", f"B'{1 << bit:08b}'")
            self.e("XORWF", f"{ombre},F")
        self.e("MOVF", f"{ombre},W")
        self.e("MOVWF", self.puce.reg_port(port))
        if garde:
            self.e("BTFSC", f"{self.var('_FL', True)},0")
            self.e("BSF", "INTCON,GIE")

    def morceaux(self, e):
        """Découpe "texte" + x + "texte" en morceaux."""
        def contient_texte(x):
            if isinstance(x, Chaine):
                return True
            if isinstance(x, Identifiant) and \
                    isinstance(self.constantes.get(x.nom), Chaine):
                return True
            return isinstance(x, OpBinaire) and x.operateur == "+" and \
                (contient_texte(x.gauche) or contient_texte(x.droite))
        if isinstance(e, OpBinaire) and e.operateur == "+" and \
                contient_texte(e):
            return self.morceaux(e.gauche) + self.morceaux(e.droite)
        if isinstance(e, Identifiant) and \
                isinstance(self.constantes.get(e.nom), Chaine):
            return [self.constantes[e.nom]]
        return [e]

    def envoyer(self, e, decimal):
        for m in self.morceaux(e):
            if isinstance(m, Chaine):
                for octet in m.valeur.encode("utf-8"):
                    self.e("MOVLW", f"H'{octet:02X}'",
                           repr(chr(octet)) if 32 <= octet < 127 else "")
                    self.appeler_routine("_fs_tx")
            else:
                self.expr(m)
                self.appeler_routine("_fs_tx_dec" if decimal else "_fs_tx")

    def appel(self, e: AppelFonction):
        n, a = e.nom, e.arguments
        p = self.puce
        if n in ("allumer_pin", "eteindre_pin", "basculer_pin"):
            self.sortie(e, n.split("_")[0])
        elif n == "configurer_pin":
            port, bit = self.broche(a[0], "?")
            mode = self.valeur_constante(a[1]) if len(a) > 1 else 0
            if mode is None:
                raise ErreurPIC(f"Ligne {e.ligne} : le mode doit être SORTIE "
                                "ou ENTREE.")
            if mode == 0:
                self.broche(a[0], "sortie")
            self.sfr_bit("BSF" if mode else "BCF", self.puce.reg_tris(port),
                         bit)
        elif n == "lire_pin":
            port, bit = self.broche(a[0], "entree")
            self.entrees.add(self.valeur_constante(a[0]))
            self.e("MOVLW", "0")
            self.e("BTFSC", f"{self.puce.reg_port(port)},{bit}")
            self.e("MOVLW", "1")
        elif n == "attendre":
            c = self.valeur_constante(a[0])
            if c is not None:
                if not 0 <= c <= 65535:
                    raise ErreurPIC(f"Ligne {e.ligne} : attendre() accepte de "
                                    "0 à 65535 ms.")
                if c == 0:
                    return
                self.e("MOVLW", f"D'{c & 255}'")
                self.e("MOVWF", self.var("_DLY_L"))
                self.e("MOVLW", f"D'{c >> 8}'")
                self.e("MOVWF", self.var("_DLY_H"))
            else:
                self.expr(a[0])
                self.e("MOVWF", self.var("_DLY_L"))
                self.e("CLRF", self.var("_DLY_H"))
            self.appeler_routine("_fs_attendre")
        elif n == "afficher":
            if not p.uart:
                self.res.ajouter_avertissement(
                    f"Ligne {e.ligne} : afficher() ignoré — {p.nom} n'a pas "
                    "de liaison série.")
                return
            self.uart_utilisee = True
            self.envoyer(a[0], decimal=True)
            self.e("MOVLW", "H'0D'")
            self.appeler_routine("_fs_tx")
            self.e("MOVLW", "H'0A'")
            self.appeler_routine("_fs_tx")
        elif n == "UART_envoyer":
            self.uart_utilisee = True
            self.envoyer(a[0], decimal=False)
        elif n == "UART_lire":
            self.uart_utilisee = True
            self.appeler_routine("_fs_rx")
        elif n == "lire_adc":
            if not p.adc:
                raise ErreurPIC(f"Ligne {e.ligne} : {p.nom} n'a pas de "
                                "convertisseur analogique.")
            c = self.valeur_constante(a[0])
            if c is None:
                self.canaux_adc.add("?")
            elif c not in p.adc_canaux:
                n = len(p.adc_canaux) - 1
                raise ErreurPIC(f"Ligne {e.ligne} : lire_adc() attend un canal "
                                f"de 0 à {n} (AN0 à AN{n}), pas un n° de "
                                "broche.")
            else:
                self.canaux_adc.add(c)
            self.expr(a[0])
            self.appeler_routine("_fs_adc")
        elif n == "EEPROM_ecrire":
            t = self.deux(a[0], a[1])
            self.e("MOVWF", self.var("_EV", True))
            self.e("MOVF", f"{t},W")
            self.e("MOVWF", self.var("_EA", True))
            self.appeler_routine("_fs_ee_ecrire")
        elif n == "EEPROM_lire":
            self.expr(a[0])
            self.appeler_routine("_fs_ee_lire")
        elif n == "configurer_pwm":
            self.configurer_pwm(e)
        elif n == "regler_pwm":
            code = self.valeur_constante(a[0])
            if code != p.ccp1:
                raise ErreurPIC(f"Ligne {e.ligne} : le PWM matériel est sur "
                                f"{p.nom_broche(p.ccp1)} (CCP1).")
            self.expr(a[1])
            self.appeler_routine("_fs_pwm")
        elif n == "I2C_init":
            self.i2c_init(e)
        elif n == "I2C_ecrire":
            self.i2c_ecrire(e)
        elif n == "I2C_lire":
            self.i2c_lire(e)
        elif n == "SPI_init":
            self.spi_init(e)
        elif n == "SPI_transfert":
            self.spi_transfert(e)
        elif n in self.fonctions:
            self.appel_utilisateur(e)
        elif n in EVENEMENTS_IT:
            raise ErreurPIC(f"Ligne {e.ligne} : {n}() est appelée par le "
                            "matériel, pas par le programme.")
        else:
            raise ErreurPIC(f"Ligne {e.ligne} : {n}() n'est pas disponible "
                            f"sur {p.nom}.")

    def configurer_pwm(self, e):
        p = self.puce
        if p.ccp1 is None:
            raise ErreurPIC(f"Ligne {e.ligne} : {p.nom} n'a pas de PWM "
                            "matériel.")
        a = e.arguments
        if self.valeur_constante(a[0]) != p.ccp1:
            raise ErreurPIC(f"Ligne {e.ligne} : le PWM matériel est sur "
                            f"{p.nom_broche(p.ccp1)} (CCP1).")
        voulu = self.valeur_constante(a[1]) if len(a) > 1 else 1000
        if voulu is None:
            raise ErreurPIC(f"Ligne {e.ligne} : la fréquence PWM doit être "
                            "une constante.")
        choix = min(((code, self.fosc / (4 * 256 * pres))
                     for code, pres in ((0, 1), (1, 4), (2, 16))),
                    key=lambda c: abs(c[1] - voulu))
        self.res.ajouter_avertissement(
            f"Ligne {e.ligne} : PWM à {choix[1]:.0f} Hz (demandé : {voulu} Hz"
            f" ; fréquences possibles à {self.fosc / 1e6:g} MHz : "
            + ", ".join(f"{self.fosc / (1024 * q):.0f}" for q in (1, 4, 16))
            + " Hz).")
        port, bit = self.broche(a[0], "sortie")
        self.sorties.discard(p.ccp1)
        self.pwm = p.ccp1
        self.banque(1)
        self.e("MOVLW", "D'255'")
        self.e("MOVWF", "PR2")
        self.e("BCF", f"{p.reg_tris(port)},{bit}")
        self.banque(0)
        self.e("CLRF", "CCPR1L")
        self.e("MOVLW", "B'00001100'", "CCP1 en mode PWM")
        self.e("MOVWF", "CCP1CON")
        self.e("MOVLW", f"B'{0b100 | choix[0]:08b}'", "Timer2 en marche")
        self.e("MOVWF", "T2CON")


    # ═════════════════════════════════════════════════════════════
    # I2C et SPI logiciels (bit-banging) : deux broches quelconques
    # ═════════════════════════════════════════════════════════════

    def _mem_i2c(self):
        """Réserve les octets de travail I2C (une fois)."""
        return (self.var("_I2C_OCT"), self.var("_I2C_BIT"),
                self.var("_I2C_ADR"))

    def _mem_spi(self):
        return self.var("_SPI_OCT"), self.var("_SPI_BIT")

    def i2c_init(self, e):
        """I2C_init(sda, scl) : mémorise les broches et les prépare en
        sortie au niveau haut (bus au repos)."""
        p = self.puce
        if len(e.arguments) != 2:
            raise ErreurPIC(f"Ligne {e.ligne} : I2C_init(sda, scl) attend "
                            "2 broches.")
        sda_port, sda_bit = self.broche(e.arguments[0], "sortie")
        scl_port, scl_bit = self.broche(e.arguments[1], "sortie")
        sda_code = self.valeur_constante(e.arguments[0])
        scl_code = self.valeur_constante(e.arguments[1])
        if sda_code == scl_code:
            raise ErreurPIC(f"Ligne {e.ligne} : SDA et SCL doivent être "
                            "sur des broches différentes.")
        self.i2c = (sda_code, scl_code)
        # SDA et SCL au repos = haut
        for port, bit in ((sda_port, sda_bit), (scl_port, scl_bit)):
            ombre = self.var(f"_SH_{port}", True)
            self.e("BSF", f"{ombre},{bit}")
            self.e("MOVF", f"{ombre},W")
            self.e("MOVWF", p.reg_port(port))

    def _verifier_i2c(self, e):
        if self.i2c is None:
            raise ErreurPIC(f"Ligne {e.ligne} : appelle d'abord "
                            "I2C_init(sda, scl).")

    def i2c_ecrire(self, e):
        """I2C_ecrire(adresse, octet) : START, adresse<<1, octet, STOP."""
        self._verifier_i2c(e)
        if len(e.arguments) != 2:
            raise ErreurPIC(f"Ligne {e.ligne} : I2C_ecrire(adresse, "
                            "octet) attend 2 arguments (un octet à la "
                            "fois sur PIC).")
        oct_, _, adr = self._mem_i2c()
        # 1. octet à envoyer, en RAM
        self.expr(e.arguments[1])
        self.e("MOVWF", oct_)
        # 2. adresse × 2 (R/W = 0)
        self.expr(e.arguments[0])
        self.e("MOVWF", adr)
        self.e("BCF", "STATUS,C")
        self.e("RLF", f"{adr},F", "adresse<<1, R/W=0 (écriture)")
        self.appeler_routine("_fs_i2c_ecrire")

    def i2c_lire(self, e):
        """I2C_lire(adresse) : START, adresse<<1|1, lire un octet, NACK,
        STOP. Renvoie l'octet dans W."""
        self._verifier_i2c(e)
        if len(e.arguments) != 1:
            raise ErreurPIC(f"Ligne {e.ligne} : I2C_lire(adresse) renvoie "
                            "un octet à la fois sur PIC.")
        oct_, bit_, adr = self._mem_i2c()
        self.expr(e.arguments[0])
        self.e("MOVWF", adr)
        self.e("BCF", "STATUS,C")
        self.e("RLF", f"{adr},F")
        self.e("BSF", f"{adr},0", "R/W = 1 (lecture)")
        self.appeler_routine("_fs_i2c_lire")
        # le résultat est dans oct_ ; on le remonte dans W
        self.e("MOVF", f"{oct_},W")

    def spi_init(self, e):
        """SPI_init(mosi, sck, cs) : trois sorties, CS haut au repos."""
        p = self.puce
        if len(e.arguments) != 3:
            raise ErreurPIC(f"Ligne {e.ligne} : SPI_init(mosi, sck, cs) "
                            "attend 3 broches.")
        codes = [self.valeur_constante(a) for a in e.arguments]
        if len(set(codes)) != 3:
            raise ErreurPIC(f"Ligne {e.ligne} : MOSI, SCK et CS doivent "
                            "être sur trois broches différentes.")
        mosi = self.broche(e.arguments[0], "sortie")
        sck = self.broche(e.arguments[1], "sortie")
        cs = self.broche(e.arguments[2], "sortie")
        self.spi = tuple(codes)
        # CS au repos = haut ; MOSI et SCK à 0
        for (port, bit), niveau in ((cs, 1), (mosi, 0), (sck, 0)):
            ombre = self.var(f"_SH_{port}", True)
            self.e("BSF" if niveau else "BCF", f"{ombre},{bit}")
            self.e("MOVF", f"{ombre},W")
            self.e("MOVWF", p.reg_port(port))

    def spi_transfert(self, e):
        """SPI_transfert(octet) : baisse CS, envoie l'octet MSB en premier,
        remonte CS."""
        if self.spi is None:
            raise ErreurPIC(f"Ligne {e.ligne} : appelle d'abord "
                            "SPI_init(mosi, sck, cs).")
        if len(e.arguments) != 1:
            raise ErreurPIC(f"Ligne {e.ligne} : SPI_transfert(octet) "
                            "envoie un octet à la fois sur PIC.")
        oct_, _ = self._mem_spi()
        self.expr(e.arguments[0])
        self.e("MOVWF", oct_)
        self.appeler_routine("_fs_spi_transfert")

    def appel_utilisateur(self, e):
        f = self.fonctions[e.nom]
        if len(e.arguments) != len(f.parametres):
            raise ErreurPIC(f"Ligne {e.ligne} : {e.nom}() attend "
                            f"{len(f.parametres)} paramètre(s), "
                            f"{len(e.arguments)} donné(s).")
        if e.nom in EVENEMENTS_IT or e.nom == "au_demarrage":
            pass
        self.appels[self.fonction.nom].add(e.nom)
        pref = "f_" + ident(e.nom)
        # Tous les arguments d'abord en temporaires (f(1, f(2, 3)) reste juste)
        temps = []
        for arg in e.arguments:
            t = self.temp(self.prof)
            self.prof += 1
            self.prof_max = max(self.prof_max, self.prof)
            self.expr(arg)
            self.e("MOVWF", t)
            temps.append(t)
        for t, param in zip(temps, f.parametres):
            self.e("MOVF", f"{t},W")
            self.e("MOVWF", self.var(f"{pref}_p_{ident(param)}"))
        self.prof -= len(temps)
        self.e("CALL", pref)

    # ═════════════════════════════════════════════════════════════
    # INSTRUCTIONS
    # ═════════════════════════════════════════════════════════════

    def condition(self, e, si_faux):
        self.expr(e)
        self.e("IORLW", "0")
        self.e("BTFSC", "STATUS,Z")
        self.e("GOTO", si_faux)

    def bloc(self, instructions):
        for i in instructions:
            self.instruction(i)

    def instruction(self, i: Instruction):
        self.ligne = getattr(i, "ligne", 0) or self.ligne
        if isinstance(i, Assignation):
            self.expr(i.valeur)
            self.e("MOVWF", self.nom_ram(i.cible))
        elif isinstance(i, ExpressionInstruction):
            if isinstance(i.expression, AppelFonction):
                self.appel(i.expression)
            else:
                self.expr(i.expression)
        elif isinstance(i, Si):
            sinon, fin = self.nouveau_label("sinon"), self.nouveau_label("fsi")
            self.condition(i.condition, sinon if i.corps_sinon else fin)
            self.bloc(i.corps_si)
            if i.corps_sinon:
                self.e("GOTO", fin)
                self.label(sinon)
                self.bloc(i.corps_sinon)
            self.label(fin)
        elif isinstance(i, TantQue):
            debut, fin = self.nouveau_label("tq"), self.nouveau_label("ftq")
            self.label(debut)
            self.condition(i.condition, fin)
            self.bloc(i.corps)
            self.e("GOTO", debut)
            self.label(fin)
        elif isinstance(i, Pour):
            self.pour(i)
        elif isinstance(i, Retour):
            if i.valeur is not None:
                self.expr(i.valeur)
            self.e("RETURN")
        else:
            raise ErreurPIC(f"Instruction non gérée sur PIC : "
                            f"{type(i).__name__}")

    def pour(self, i: Pour):
        pas = 1
        if i.pas is not None:
            pas = self.valeur_constante(i.pas)
            if pas is None or pas <= 0:
                raise ErreurPIC(f"Ligne {i.ligne} : sur PIC, le pas d'une "
                                "boucle pour doit être une constante positive.")
            self.octet(pas, i)
        var = self.nom_ram(i.variable)
        borne = self.var(f"{self.pref}_b{self.n_label + 1}")
        test, fin = self.nouveau_label("pour"), self.nouveau_label("fpour")
        self.expr(i.fin)
        self.e("MOVWF", borne)
        self.expr(i.debut)
        self.e("MOVWF", var)
        self.label(test)
        self.e("MOVF", f"{var},W")
        self.e("SUBWF", f"{borne},W", "borne - i")
        self.e("BTFSS", "STATUS,C")
        self.e("GOTO", fin, "i > borne")
        self.bloc(i.corps)
        self.e("MOVF", f"{var},W")
        self.e("ADDLW", f"D'{pas}'")
        self.e("BTFSC", "STATUS,C")
        self.e("GOTO", fin, "dépassement de 255 : fin")
        self.e("MOVWF", var)
        self.e("GOTO", test)
        self.label(fin)

    # ═════════════════════════════════════════════════════════════
    # FONCTIONS
    # ═════════════════════════════════════════════════════════════

    def generer_fonction(self, f: DefinitionFonction):
        self.fonction = f
        self.pref = "f_" + ident(f.nom)
        self.prof = self.prof_max = 0
        self.prof_bool = False
        self.ligne = 0
        tout = noms_affectes(f.corps)
        if f.nom == "au_demarrage":
            self.locales = set()
        else:
            self.locales = tout - self.var_programme - set(f.parametres)
        self.appels.setdefault(f.nom, set())
        self.routines.setdefault(f.nom, set())
        self.lignes.append("")
        self.lignes.append(f";--- fonction {f.nom}"
                           f"({', '.join(f.parametres)})")
        self.label(self.pref)
        self.bloc(f.corps)
        self.e("RETURN")

    # ═════════════════════════════════════════════════════════════
    # PROGRAMME COMPLET
    # ═════════════════════════════════════════════════════════════

    def _compiler(self, prog: Programme) -> str:
        self._preparer(prog)
        p = self.puce
        self.lignes, self.memoire = [], {}
        self.n_label = 0
        self.appels, self.routines = {}, {}
        self.sorties, self.canaux_adc = set(), set()
        self.entrees, self.pwm = set(), None
        self.i2c = None            # (sda_code, scl_code)
        self.spi = None            # (mosi_code, sck_code, cs_code)
        self.uart_utilisee = any(
            isinstance(x, AppelFonction) and x.nom in
            ("UART_envoyer", "UART_lire") for f in prog.fonctions
            for x in self._appels_du_corps(f.corps))
        self.ram_totale = sum(f - d + 1 for d, f in p.ram) + (
            p.ram_commune[1] - p.ram_commune[0] + 1
            if p.ram_commune and p.ram_commune != p.ram[0] else 0)

        # 1. Corps des fonctions
        for f in prog.fonctions:
            self.generer_fonction(f)
        corps = self.lignes
        self._verifier_recursion()
        self._verifier_interruptions()

        # 2. Pile matérielle
        principal = max([self._profondeur(n) for n in
                         ("au_demarrage", "au_toujours")
                         if n in self.fonctions] + [0])
        it = max([self._profondeur(n) for n in EVENEMENTS_IT
                  if n in self.fonctions] + [0])
        self.pile_max = principal + (1 + it if it else 0)
        if self.pile_max > 8:
            raise ErreurPIC(
                f"La pile matérielle du PIC ne compte que 8 niveaux, ce "
                f"programme en demande {self.pile_max}. Réduis les appels "
                "de fonctions imbriqués.")

        # 3. Initialisation, vecteurs, routines
        self.lignes = []
        self.generer_demarrage()
        init = self.lignes
        self.lignes = []
        self.generer_interruption()
        isr = self.lignes
        self.lignes = []
        self.generer_routines()
        routines = self.lignes

        adresses = self._allouer()
        entete = self.generer_entete(adresses)
        tout = entete + isr + init + corps + routines + ["", "        END"]
        self.nb_instructions = sum(
            1 for l in tout if l.startswith("        ") and
            l.split()[0].isupper() and l.split()[0] not in
            ("LIST", "ORG", "END", "ERRORLEVEL", "__CONFIG", "#INCLUDE"))
        limite = min(p.flash_mots, 2048)
        if self.nb_instructions > limite:
            raise ErreurPIC(
                f"Programme trop gros : {self.nb_instructions} instructions "
                f"pour {limite} disponibles"
                + (" (au-delà de 2048 : prévu en v10)."
                   if p.flash_mots > 2048 else "."))
        return "\n".join(tout) + "\n"

    def _appels_du_corps(self, instructions):
        """Tous les AppelFonction d'un bloc (récursivement)."""
        pile = list(instructions)
        while pile:
            n = pile.pop()
            if isinstance(n, AppelFonction):
                yield n
            if hasattr(n, "enfants"):
                pile.extend(x for x in n.enfants() if x is not None)

    def _verifier_interruptions(self):
        for nom in EVENEMENTS_IT:
            if nom not in self.fonctions:
                continue
            if self.appels[nom]:
                raise ErreurPIC(
                    f"{nom}() ne peut pas appeler d'autres fonctions : dans "
                    "une interruption, garde un code court (change des "
                    "variables et des broches).")
            for r in self.routines[nom]:
                raise ErreurPIC(f"{nom}() ne peut pas utiliser "
                                f"{INTERDIT_EN_IT[r]} (interruption).")
            if self.fonctions[nom].parametres:
                raise ErreurPIC(f"{nom}() ne prend pas de paramètre.")
        if self.evt_int and self.puce.broche_int in self.sorties:
            raise ErreurPIC(f"{self.puce.nom_broche(self.puce.broche_int)} "
                            f"sert d'entrée à {self.evt_int}() : elle ne "
                            "peut pas être une sortie.")

    # ─── en-tête : processeur, configuration, symboles RAM ─────

    FREQ_683 = {8_000_000: 0b111, 4_000_000: 0b110, 2_000_000: 0b101,
                1_000_000: 0b100, 500_000: 0b011, 250_000: 0b010,
                125_000: 0b001}

    def config_oscillateur(self):
        p = self.puce
        if p.famille == "12F":
            if p.nom != "PIC12F683" and self.fosc != 4_000_000:
                raise ErreurPIC(f"Le {p.nom} tourne sur son oscillateur "
                                "interne à 4 MHz : #horloge 4000000.")
            if p.nom == "PIC12F683" and self.fosc not in self.FREQ_683:
                raise ErreurPIC("PIC12F683 : #horloge parmi 8, 4, 2, 1 MHz, "
                                "500, 250 ou 125 kHz (oscillateur interne).")
            osc = "_INTOSCIO" if p.nom == "PIC12F683" \
                else "_INTRC_OSC_NOCLKOUT"
            # GP3 lue comme entrée → MCLR désactivé (sinon c'est le reset)
            mclr = "_MCLRE_OFF" if 3 in self.entrees else "_MCLRE_ON"
            return f"{osc} & {mclr}"
        if p.osc_interne and self.fosc == 4_000_000:
            return "_INTOSC_OSC_NOCLKOUT"
        return "_HS_OSC" if self.fosc > 4_000_000 else "_XT_OSC"

    def generer_entete(self, adresses):
        p = self.puce
        l = [f"; Généré par Français'Script v9.1 — {p.nom} à "
             f"{self.fosc / 1e6:g} MHz",
             f"; {self.nb_estime()} ",
             f"        LIST    p={p.nom[3:]}",
             f"        #include <{p.inc}>",
             "        ERRORLEVEL -302",
             f"        __CONFIG {p.config_base} & "
             f"{self.config_oscillateur()}",
             "", "; ─── variables en RAM"]
        for nom, adr in sorted(adresses.items(), key=lambda x: x[1]):
            l.append(f"{nom:<22} EQU H'{adr:02X}'")
        l += ["", "        ORG     0", "        GOTO    _debut", "",
              "        ORG     4"]
        return l

    def nb_estime(self):
        return "Code d'assemblage PIC16 (MPASM / gpasm)"

    # ─── démarrage ──────────────────────────────────────────────

    def generer_demarrage(self):
        p = self.puce
        self.lignes.append("")
        self.label("_debut")
        if p.osccal:
            self.banque(1)
            self.e("CALL", "H'3FF'", "calibration d'usine (RETLW en 0x3FF)")
            self.e("MOVWF", "OSCCAL")
            self.banque(0)
        if p.nom == "PIC12F683":
            self.e("MOVLW", f"B'{self.FREQ_683[self.fosc] << 4:08b}'",
                   f"OSCCON : {self.fosc / 1e6:g} MHz interne")
            self.sfr_ecrire_w("OSCCON")
        if p.comparateurs:
            self.e("MOVLW", "H'07'", "comparateurs coupés : broches "
                                     "numériques")
            self.sfr_ecrire_w(p.registre_cmcon)
        if p.famille == "12F" and "ANSEL" in p.sfr:
            self.e("MOVLW", f"B'{self.ansel():08b}'", "ANSEL")
            self.sfr_ecrire_w("ANSEL")
        elif p.adc:
            self.e("MOVLW", f"B'{self.adcon1():08b}'", "ADCON1")
            self.sfr_ecrire_w("ADCON1")
        ports = sorted({p.broche(c)[0] for c in self.sorties})
        for port in ports:
            self.e("CLRF", self.var(f"_SH_{port}", True))
            self.e("CLRF", p.reg_port(port))
        if self.sorties or self.uart_utilisee:
            self.banque(1)
            for c in sorted(self.sorties):
                port, bit = p.broche(c)
                self.e("BCF", f"{p.reg_tris(port)},{bit}",
                       f"{p.nom_broche(c)} en sortie")
            if self.uart_utilisee:
                spbrg = round(self.fosc / (16 * 9600) - 1)
                reel = self.fosc / (16 * (spbrg + 1))
                if abs(reel - 9600) / 9600 > 0.03:
                    raise ErreurPIC(f"À {self.fosc / 1e6:g} MHz, 9600 bauds "
                                    "ne sont pas atteignables (écart > 3 %).")
                for c in p.uart.values():
                    port, bit = p.broche(c)
                    self.e("BSF", f"{p.reg_tris(port)},{bit}",
                           "broche UART")
                self.e("MOVLW", f"D'{spbrg}'", "9600 bauds")
                self.e("MOVWF", "SPBRG")
                self.e("MOVLW", "B'00100100'", "TXEN, BRGH")
                self.e("MOVWF", "TXSTA")
            self.banque(0)
            if self.uart_utilisee:
                self.e("MOVLW", "B'10010000'", "SPEN, CREN")
                self.e("MOVWF", "RCSTA")
        # OPTION_REG : pull-ups PORTB, front montant, Timer0
        option = 0b01000000
        intcon = 0
        if "au_minuterie" in self.fonctions:
            ps, recharge = self.minuterie_10ms()
            option |= ps
            intcon |= 1 << 5
        else:
            option |= 0b00001000
        if self.evt_int:
            intcon |= 1 << 4
        self.e("MOVLW", f"B'{option:08b}'", "pull-ups PORTB, front montant")
        self.sfr_ecrire_w("OPTION_REG")
        # variables du programme : valeur initiale
        for nom in sorted(self.var_programme):
            v = self.prog.constantes.get(nom)
            ram = self.var(f"v_{ident(nom)}")
            c = None if v is None else self.valeur_constante(v)
            if c:
                self.e("MOVLW", f"D'{self.octet(c, v)}'")
                self.e("MOVWF", ram)
            else:
                self.e("CLRF", ram)
        if intcon:
            if "au_minuterie" in self.fonctions:
                self.e("MOVLW", f"D'{recharge}'")
                self.e("MOVWF", "TMR0")
            self.e("MOVLW", f"B'{intcon:08b}'")
            self.e("MOVWF", "INTCON")
            self.e("CLRF", self.var("_FL", True))
        if "au_demarrage" in self.fonctions:
            self.e("CALL", "f_au_demarrage")
        if intcon:
            self.e("BSF", "_FL,0", "interruptions actives")
            self.e("BSF", "INTCON,GIE")
        self.label("_boucle")
        if "au_toujours" in self.fonctions:
            self.e("CALL", "f_au_toujours")
        self.e("GOTO", "_boucle")

    def ansel(self):
        """12F : horloge ADC (bits 6:4) + entrées analogiques (bits 3:0).

        Sans ADC : 0, toutes les broches numériques (au reset, GP0-2 et
        GP4 sont analogiques et se liraient toujours 0)."""
        c = self.canaux_adc
        if not c:
            return 0
        if "?" in c:
            self.res.ajouter_avertissement(
                "lire_adc() avec un canal variable : AN0 à AN3 sont tous "
                "analogiques.")
            c = {0, 1, 2, 3}
        adcs = 0b001 if self.fosc <= 5_000_000 else 0b010
        return (adcs << 4) | sum(1 << k for k in c)

    def adcon1(self):
        """ADFM = 0 (8 bits dans ADRESH) et entrées analogiques minimales."""
        c = self.canaux_adc
        if not c:
            return 0b00000110                     # tout numérique
        if "?" in c:
            self.res.ajouter_avertissement(
                "lire_adc() avec un canal variable : PORTA et PORTE sont "
                "tous analogiques.")
            return 0b00000000
        for pcfg, analogiques in ((0b1110, {0}), (0b0100, {0, 1, 3}),
                                  (0b0010, {0, 1, 2, 3, 4})):
            if c <= analogiques:
                return pcfg
        return 0b00000000

    def minuterie_10ms(self):
        cycles = self.fosc / 4 * 0.010
        for ps in range(8):
            pres = 2 ** (ps + 1)
            if cycles / pres <= 256:
                ticks = round(cycles / pres)
                return ps, 256 - ticks
        raise ErreurPIC("Horloge trop rapide pour au_minuterie().")

    # ─── interruptions ──────────────────────────────────────────

    def generer_interruption(self):
        if not self.a_interruptions:
            self.e("RETFIE", "", "pas d'interruption")
            return
        w = self.var("_W_SV", True)
        st = self.var("_ST_SV", True)
        pc = self.var("_PC_SV", True)
        self.e("MOVWF", w, "sauvegarde du contexte")
        self.e("SWAPF", "STATUS,W")
        self.e("CLRF", "STATUS", "banque 0")
        self.e("MOVWF", st)
        self.e("MOVF", "PCLATH,W")
        self.e("MOVWF", pc)
        self.e("CLRF", "PCLATH")
        if self.evt_int:
            suite = self.nouveau_label("it")
            self.e("BTFSS", "INTCON,INTF")
            self.e("GOTO", suite)
            self.e("BCF", "INTCON,INTF")
            self.e("CALL", f"f_{self.evt_int}")
            self.label(suite)
        if "au_minuterie" in self.fonctions:
            _, recharge = self.minuterie_10ms()
            suite = self.nouveau_label("it")
            self.e("BTFSS", "INTCON,T0IF")
            self.e("GOTO", suite)
            self.e("MOVLW", f"D'{recharge}'", "10 ms")
            self.e("MOVWF", "TMR0")
            self.e("BCF", "INTCON,T0IF")
            self.e("CALL", "f_au_minuterie")
            self.label(suite)
        self.e("MOVF", f"{pc},W", "restauration du contexte")
        self.e("MOVWF", "PCLATH")
        self.e("SWAPF", f"{st},W")
        self.e("MOVWF", "STATUS")
        self.e("SWAPF", f"{w},F")
        self.e("SWAPF", f"{w},W")
        self.e("RETFIE")

    # ─── routines d'exécution (seulement celles utilisées) ─────

    def generer_routines(self):
        utilisees = set().union(*self.routines.values()) \
            if self.routines else set()
        if "_fs_tx_dec" in utilisees:
            utilisees.add("_fs_tx")
        # I2C : ecrire et lire s'appuient sur start/octet/(lit_octet)/stop
        if "_fs_i2c_ecrire" in utilisees:
            utilisees.update({"_fs_i2c_start", "_fs_i2c_octet",
                              "_fs_i2c_stop"})
        if "_fs_i2c_lire" in utilisees:
            utilisees.update({"_fs_i2c_start", "_fs_i2c_octet",
                              "_fs_i2c_lit_octet", "_fs_i2c_stop"})
        for nom in sorted(utilisees):
            self.lignes.append("")
            getattr(self, "routine" + nom[3:])()

    def routine_mul(self):
        self.label("_fs_mul")
        r = self.var("_MR", True)
        self.e("CLRF", r, "W = _MA × _MB (modulo 256)")
        self.label("_mul_b")
        self.e("MOVF", "_MB,F")
        self.e("BTFSC", "STATUS,Z")
        self.e("GOTO", "_mul_f")
        self.e("BCF", "STATUS,C")
        self.e("RRF", "_MB,F")
        self.e("MOVF", "_MA,W")
        self.e("BTFSC", "STATUS,C")
        self.e("ADDWF", f"{r},F")
        self.e("BCF", "STATUS,C")
        self.e("RLF", "_MA,F")
        self.e("GOTO", "_mul_b")
        self.label("_mul_f")
        self.e("MOVF", f"{r},W")
        self.e("RETURN")

    def routine_div(self):
        self.label("_fs_div")
        r = self.var("_MR", True)
        self.e("CLRF", r, "W = _MA / _MB, reste dans _MA")
        self.e("MOVF", "_MB,F")
        self.e("BTFSC", "STATUS,Z")
        self.e("GOTO", "_div_z", "division par zéro → 255")
        self.label("_div_b")
        self.e("MOVF", "_MB,W")
        self.e("SUBWF", "_MA,W")
        self.e("BTFSS", "STATUS,C")
        self.e("GOTO", "_div_f")
        self.e("MOVWF", "_MA")
        self.e("INCF", f"{r},F")
        self.e("GOTO", "_div_b")
        self.label("_div_z")
        self.e("MOVLW", "D'255'")
        self.e("MOVWF", r)
        self.label("_div_f")
        self.e("MOVF", f"{r},W")
        self.e("RETURN")

    def boucle_1ms(self):
        """(A, B, NOP) pour que _fs_1ms + la boucle d'attente = 1 ms."""
        cycles = round(self.fosc / 4000)
        cible = cycles - 12                      # surcoût de _fs_attendre
        if cible < 20:
            raise ErreurPIC(f"Horloge trop lente ({self.fosc} Hz) pour "
                            "attendre() en millisecondes.")
        meilleur = None
        for a in range(1, 257):
            for b in range(1, 257):
                reste = cible - 3 - a * (3 * b + 4)
                if 0 <= reste < 40 and (meilleur is None or
                                        reste < meilleur[2]):
                    meilleur = (a, b, reste)
            if meilleur and meilleur[2] == 0:
                break
        if meilleur is None:
            raise ErreurPIC(f"Horloge non gérée par attendre() : {self.fosc}")
        return meilleur

    def routine_attendre(self):
        a, b, nops = self.boucle_1ms()
        d1, d2 = self.var("_D1"), self.var("_D2")
        self.label("_fs_attendre")
        self.label("_att_b")
        self.e("MOVF", "_DLY_L,W", "_DLY_H:_DLY_L millisecondes")
        self.e("IORWF", "_DLY_H,W")
        self.e("BTFSC", "STATUS,Z")
        self.e("RETURN")
        self.e("CALL", "_fs_1ms")
        self.e("MOVLW", "1")
        self.e("SUBWF", "_DLY_L,F")
        self.e("BTFSS", "STATUS,C")
        self.e("DECF", "_DLY_H,F")
        self.e("GOTO", "_att_b")
        self.label("_fs_1ms")
        self.e("MOVLW", f"D'{a}'", f"{round(self.fosc / 4000)} cycles au total")
        self.e("MOVWF", d1)
        self.label("_1ms_a")
        self.e("MOVLW", f"D'{b % 256}'")
        self.e("MOVWF", d2)
        self.label("_1ms_b")
        self.e("DECFSZ", f"{d2},F")
        self.e("GOTO", "_1ms_b")
        self.e("DECFSZ", f"{d1},F")
        self.e("GOTO", "_1ms_a")
        for _ in range(nops):
            self.e("NOP")
        self.e("RETURN")

    def routine_tx(self):
        self.label("_fs_tx")
        self.e("BTFSS", "PIR1,TXIF", "attend que l'émetteur soit libre")
        self.e("GOTO", "_fs_tx")
        self.e("MOVWF", "TXREG")
        self.e("RETURN")

    def routine_tx_dec(self):
        v, q, d, s = (self.var("_DV"), self.var("_DQ"), self.var("_DD"),
                      self.var("_DS"))
        self.label("_fs_tx_dec")
        self.e("MOVWF", v, "W en décimal, sans zéros inutiles")
        self.e("CLRF", s)
        self.e("MOVLW", "D'100'")
        self.e("CALL", "_dec_chiffre")
        self.e("MOVLW", "D'10'")
        self.e("CALL", "_dec_chiffre")
        self.e("MOVF", f"{v},W")
        self.e("ADDLW", "H'30'")
        self.e("GOTO", "_fs_tx")
        self.label("_dec_chiffre")
        self.e("MOVWF", d)
        self.e("CLRF", q)
        self.label("_dec_b")
        self.e("MOVF", f"{d},W")
        self.e("SUBWF", f"{v},W")
        self.e("BTFSS", "STATUS,C")
        self.e("GOTO", "_dec_f")
        self.e("MOVWF", v)
        self.e("INCF", f"{q},F")
        self.e("GOTO", "_dec_b")
        self.label("_dec_f")
        self.e("MOVF", f"{q},W")
        self.e("IORWF", f"{s},F", "déjà un chiffre écrit ?")
        self.e("BTFSC", "STATUS,Z")
        self.e("RETURN", "", "zéro de tête : rien")
        self.e("MOVF", f"{q},W")
        self.e("ADDLW", "H'30'")
        self.e("GOTO", "_fs_tx")

    def routine_rx(self):
        self.label("_fs_rx")
        self.e("BTFSS", "RCSTA,OERR", "débordement ?")
        self.e("GOTO", "_rx_ok")
        self.e("BCF", "RCSTA,CREN")
        self.e("BSF", "RCSTA,CREN")
        self.label("_rx_ok")
        self.e("BTFSS", "PIR1,RCIF")
        self.e("RETLW", "0", "rien reçu : 0")
        self.e("MOVF", "RCREG,W")
        self.e("RETURN")

    def routine_adc(self):
        if self.puce.famille == "12F":
            return self.routine_adc_12f()
        t = self.var("_AT")
        adcs = 0b01000000 if self.fosc <= 5_000_000 else 0b10000000
        attente = int(self.fosc / 4 * 20e-6 / 3) + 2
        self.label("_fs_adc")
        self.e("ANDLW", "H'07'", "canal AN0..AN7 → ADCON0")
        self.e("MOVWF", t)
        self.e("BCF", "STATUS,C")
        self.e("RLF", f"{t},F")
        self.e("RLF", f"{t},F")
        self.e("RLF", f"{t},F")
        self.e("MOVF", f"{t},W")
        self.e("IORLW", f"B'{adcs | 1:08b}'")
        self.e("MOVWF", "ADCON0")
        self.e("MOVLW", f"D'{attente}'", "acquisition ≥ 20 µs")
        self.e("MOVWF", t)
        self.label("_adc_d")
        self.e("DECFSZ", f"{t},F")
        self.e("GOTO", "_adc_d")
        self.e("BSF", "ADCON0,GO")
        self.label("_adc_c")
        self.e("BTFSC", "ADCON0,GO")
        self.e("GOTO", "_adc_c")
        self.e("MOVF", "ADRESH,W", "8 bits de poids fort")
        self.e("RETURN")

    def routine_adc_12f(self):
        """12F675/683 : canal dans ADCON0<3:2>, GO = bit 1, ADFM = 0."""
        t = self.var("_AT")
        attente = int(self.fosc / 4 * 20e-6 / 3) + 2
        self.label("_fs_adc")
        self.e("ANDLW", "H'03'", "canal AN0..AN3 → ADCON0<3:2>")
        self.e("MOVWF", t)
        self.e("BCF", "STATUS,C")
        self.e("RLF", f"{t},F")
        self.e("RLF", f"{t},F")
        self.e("MOVF", f"{t},W")
        self.e("IORLW", "B'00000001'", "ADON, justifié à gauche, VDD")
        self.e("MOVWF", "ADCON0")
        self.e("MOVLW", f"D'{attente}'", "acquisition ≥ 20 µs")
        self.e("MOVWF", t)
        self.label("_adc_d")
        self.e("DECFSZ", f"{t},F")
        self.e("GOTO", "_adc_d")
        self.e("BSF", "ADCON0,GO")
        self.label("_adc_c")
        self.e("BTFSC", "ADCON0,GO")
        self.e("GOTO", "_adc_c")
        self.e("MOVF", "ADRESH,W", "8 bits de poids fort")
        self.e("RETURN")

    def _ee_banque(self, reg):
        self.banque(self.banque_de(reg))


    # ═════════════════════════════════════════════════════════════
    # Routines I2C / SPI logicielles (bit-banging)
    # ═════════════════════════════════════════════════════════════

    def _pin_registres(self, code):
        """Renvoie (ombre, PORT, TRIS, bit) pour la broche code."""
        port, bit = self.puce.broche(code)
        return (self.var(f"_SH_{port}", True),
                self.puce.reg_port(port),
                self.puce.reg_tris(port), bit)

    def _asm_haut(self, code):
        om, reg, _, bit = self._pin_registres(code)
        self.e("BSF", f"{om},{bit}")
        self.e("MOVF", f"{om},W"); self.e("MOVWF", reg)

    def _asm_bas(self, code):
        om, reg, _, bit = self._pin_registres(code)
        self.e("BCF", f"{om},{bit}")
        self.e("MOVF", f"{om},W"); self.e("MOVWF", reg)

    # ─── I2C ───────────────────────────────────────────────────

    def routine_i2c_start(self):
        if self.i2c is None:
            return
        sda, scl = self.i2c
        self.label("_fs_i2c_start")
        self._asm_haut(sda); self._asm_haut(scl)
        self.e("NOP"); self.e("NOP")
        self._asm_bas(sda)
        self.e("NOP"); self.e("NOP")
        self._asm_bas(scl)
        self.e("RETURN")

    def routine_i2c_stop(self):
        if self.i2c is None:
            return
        sda, scl = self.i2c
        self.label("_fs_i2c_stop")
        self._asm_bas(sda)
        self._asm_haut(scl)
        self.e("NOP"); self.e("NOP")
        self._asm_haut(sda)
        self.e("RETURN")

    def routine_i2c_octet(self):
        """Envoie l'octet en _I2C_OCT (MSB en tête). Ignore l'ACK."""
        if self.i2c is None:
            return
        sda, scl = self.i2c
        oct_, bit_, _ = self._mem_i2c()
        _, _, sda_tris, sda_bit = self._pin_registres(sda)
        sda_om, sda_reg, _, _ = self._pin_registres(sda)
        self.label("_fs_i2c_octet")
        self.e("MOVLW", "D'8'", "8 bits, MSB en premier")
        self.e("MOVWF", bit_)
        self.label("_i2c_o_b")
        self.e("BCF", "STATUS,C")
        self.e("RLF", f"{oct_},F", "MSB → C")
        self.e("BTFSS", "STATUS,C")
        self.e("GOTO", "_i2c_o_0")
        self.e("BSF", f"{sda_om},{sda_bit}")
        self.e("GOTO", "_i2c_o_x")
        self.label("_i2c_o_0")
        self.e("BCF", f"{sda_om},{sda_bit}")
        self.label("_i2c_o_x")
        self.e("MOVF", f"{sda_om},W")
        self.e("MOVWF", sda_reg)
        self._asm_haut(scl)
        self.e("NOP"); self.e("NOP")
        self._asm_bas(scl)
        self.e("DECFSZ", f"{bit_},F")
        self.e("GOTO", "_i2c_o_b")
        # 9e coup : relâche SDA pour laisser l'esclave envoyer un ACK
        self._asm_haut(sda)
        self._asm_haut(scl)
        self.e("NOP"); self.e("NOP")
        self._asm_bas(scl)
        self.e("RETURN")

    def routine_i2c_lit_octet(self):
        """Lit 8 bits dans _I2C_OCT. Envoie NACK à la fin."""
        if self.i2c is None:
            return
        sda, scl = self.i2c
        oct_, bit_, _ = self._mem_i2c()
        sda_om, sda_reg, sda_tris, sda_bit = self._pin_registres(sda)
        self.label("_fs_i2c_lit_octet")
        self.banque(1)
        self.e("BSF", f"{sda_tris},{sda_bit}", "SDA en entrée")
        self.banque(0)
        self.e("CLRF", oct_)
        self.e("MOVLW", "D'8'")
        self.e("MOVWF", bit_)
        self.label("_i2c_l_b")
        self._asm_haut(scl)
        self.e("NOP")
        self.e("BCF", "STATUS,C")
        self.e("RLF", f"{oct_},F")
        self.e("BTFSC", f"{sda_reg},{sda_bit}")
        self.e("BSF", f"{oct_},0")
        self._asm_bas(scl)
        self.e("DECFSZ", f"{bit_},F")
        self.e("GOTO", "_i2c_l_b")
        self.banque(1)
        self.e("BCF", f"{sda_tris},{sda_bit}", "SDA en sortie")
        self.banque(0)
        # NACK (SDA haut pendant SCL haut)
        self._asm_haut(sda)
        self._asm_haut(scl)
        self.e("NOP"); self.e("NOP")
        self._asm_bas(scl)
        self.e("RETURN")

    def routine_i2c_ecrire(self):
        """START, adresse (dans adr), octet (dans oct_), STOP."""
        if self.i2c is None:
            return
        oct_, _, adr = self._mem_i2c()
        temp = self.var("_I2C_TEMP")
        self.label("_fs_i2c_ecrire")
        self.e("MOVF", f"{oct_},W", "sauvegarde de l'octet")
        self.e("MOVWF", temp)
        self.e("CALL", "_fs_i2c_start")
        self.e("MOVF", f"{adr},W")
        self.e("MOVWF", oct_)
        self.e("CALL", "_fs_i2c_octet")
        self.e("MOVF", f"{temp},W")
        self.e("MOVWF", oct_)
        self.e("CALL", "_fs_i2c_octet")
        self.e("GOTO", "_fs_i2c_stop")       # STOP + RETURN

    def routine_i2c_lire(self):
        """START, adresse (R/W=1) en adr, lit un octet dans oct_, STOP."""
        if self.i2c is None:
            return
        oct_, _, adr = self._mem_i2c()
        self.label("_fs_i2c_lire")
        self.e("CALL", "_fs_i2c_start")
        self.e("MOVF", f"{adr},W")
        self.e("MOVWF", oct_)
        self.e("CALL", "_fs_i2c_octet")
        self.e("CALL", "_fs_i2c_lit_octet")
        self.e("GOTO", "_fs_i2c_stop")

    # ─── SPI ───────────────────────────────────────────────────

    def routine_spi_transfert(self):
        """CS bas, envoie _SPI_OCT MSB en tête (mode 0), CS haut."""
        if self.spi is None:
            return
        mosi, sck, cs = self.spi
        oct_, bit_ = self._mem_spi()
        mosi_om, mosi_reg, _, mosi_bit = self._pin_registres(mosi)
        self.label("_fs_spi_transfert")
        self._asm_bas(cs)
        self.e("MOVLW", "D'8'")
        self.e("MOVWF", bit_)
        self.label("_spi_b")
        self._asm_bas(sck)
        self.e("BCF", "STATUS,C")
        self.e("RLF", f"{oct_},F")
        self.e("BTFSS", "STATUS,C")
        self.e("GOTO", "_spi_0")
        self.e("BSF", f"{mosi_om},{mosi_bit}")
        self.e("GOTO", "_spi_x")
        self.label("_spi_0")
        self.e("BCF", f"{mosi_om},{mosi_bit}")
        self.label("_spi_x")
        self.e("MOVF", f"{mosi_om},W")
        self.e("MOVWF", mosi_reg)
        self._asm_haut(sck)
        self.e("NOP")
        self.e("DECFSZ", f"{bit_},F")
        self.e("GOTO", "_spi_b")
        self._asm_bas(sck)
        self._asm_haut(cs)
        self.e("RETURN")

    def routine_ee_lire(self):
        self.label("_fs_ee_lire")
        self._ee_banque("EEADR")
        self.e("MOVWF", "EEADR")
        self._ee_banque("EECON1")
        if self.puce.nom == "PIC16F877A":
            self.e("BCF", "EECON1,EEPGD", "EEPROM de données")
        self.e("BSF", "EECON1,RD")
        self._ee_banque("EEDATA")
        self.e("MOVF", "EEDATA,W")
        self.banque(0)
        self.e("RETURN")

    def routine_ee_ecrire(self):
        fl = self.var("_FL", True)
        self.label("_fs_ee_ecrire")
        self._ee_banque("EEADR")
        self.e("MOVF", "_EA,W")
        self.e("MOVWF", "EEADR")
        self.e("MOVF", "_EV,W")
        self.e("MOVWF", "EEDATA")
        self._ee_banque("EECON1")
        if self.puce.nom == "PIC16F877A":
            self.e("BCF", "EECON1,EEPGD")
        self.e("BSF", "EECON1,WREN")
        self.e("BCF", "INTCON,GIE", "séquence protégée")
        self.e("MOVLW", "H'55'")
        self.e("MOVWF", "EECON2")
        self.e("MOVLW", "H'AA'")
        self.e("MOVWF", "EECON2")
        self.e("BSF", "EECON1,WR")
        if self.a_interruptions:
            self.e("BTFSC", f"{fl},0")
            self.e("BSF", "INTCON,GIE")
        self.label("_ee_att")
        self.e("BTFSC", "EECON1,WR", "≈ 4 ms d'écriture")
        self.e("GOTO", "_ee_att")
        self.e("BCF", "EECON1,WREN")
        self.banque(0)
        self.e("RETURN")

    def routine_pwm(self):
        pp, pa = self.var("_PP"), self.var("_PA")
        self.label("_fs_pwm")
        self.e("MOVWF", pp, "W % → CCPR1L ≈ W × 2,5625")
        self.e("SUBLW", "D'99'")
        self.e("BTFSS", "STATUS,C")
        self.e("GOTO", "_pwm_max")
        self.e("MOVF", f"{pp},W")
        self.e("MOVWF", pa)
        self.e("BCF", "STATUS,C")
        self.e("RLF", f"{pa},F", "× 2")
        self.e("BCF", "STATUS,C")
        self.e("RRF", f"{pp},W", "÷ 2")
        self.e("ADDWF", f"{pa},F")
        self.e("SWAPF", f"{pp},W", "÷ 16")
        self.e("ANDLW", "H'0F'")
        self.e("ADDWF", f"{pa},W")
        self.e("MOVWF", "CCPR1L")
        self.e("RETURN")
        self.label("_pwm_max")
        self.e("MOVLW", "D'255'")
        self.e("MOVWF", "CCPR1L")
        self.e("RETURN")
