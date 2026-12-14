"""
Français'Script 10 — Simulateur PICAXE
=======================================

Exécute le BASIC produit par backend_picaxe (le sous-ensemble utilisé),
sans matériel : états des broches, temps écoulé (pause), terminal série
(sertxd), entrées et tensions réglables.

    sim = SimulateurPICAXE(code_basic)
    sim.entrees["C.3"] = 1          # bouton appuyé
    sim.adc["C.1"] = 512            # tension mesurée (0 à 1023)
    sim.executer(duree_ms=5000)     # ou pas_max=…
    sim.sorties, sim.terminal, sim.temps_ms, sim.journal
"""

from __future__ import annotations

import re


class ErreurSimulation(Exception):
    pass


class SimulateurPICAXE:
    def __init__(self, code: str, graine: int = 12345):
        self.code = code
        self.variables = {f"w{i}": 0 for i in range(28)}    # 28X2 : w0 à w27
        self.symboles: dict[str, str] = {}
        self.sorties: dict[str, int] = {}
        self.directions: dict[str, str] = {}
        self.entrees: dict[str, int] = {}
        self.adc: dict[str, int] = {}
        self.pwm: dict[str, tuple] = {}
        self.eeprom = [0] * 256
        self.terminal = ""
        self.temps_ms = 0
        self.journal: list[tuple[int, str, int]] = []   # (temps, broche, état)
        self.graine = graine
        self.puce = None
        self.pc = 0
        self.pile_appels: list[int] = []
        self.termine = False
        self.entree_serie = ""      # ce que le PC envoie par le câble
        self._compiler()

    # ── analyse ──────────────────────────────────────────────────────
    def _compiler(self):
        self.instr = []
        self.etiquettes = {}
        for brute in self.code.splitlines():
            ligne = self._sans_commentaire(brute).strip()
            if not ligne:
                continue
            if ligne.startswith("#picaxe"):
                self.puce = ligne.split()[1].upper()
                continue
            m = re.fullmatch(r"symbol\s+(\w+)\s*=\s*(\S+)", ligne, re.I)
            if m:
                self.symboles[m.group(1)] = m.group(2)
                continue
            m = re.fullmatch(r"(\w+):", ligne)
            if m:
                self.etiquettes[m.group(1)] = len(self.instr)
                continue
            self.instr.append(ligne)
        # appariement des blocs
        self.saut = {}
        pile = []
        for i, l in enumerate(self.instr):
            mot = re.match(r"\w+", l).group(0).lower()
            if mot == "if" and not re.search(r"\bthen\s+\w+\s*$", l, re.I):
                pile.append(("if", i, []))
            elif mot in ("elseif", "else"):
                if not pile or pile[-1][0] != "if":
                    raise ErreurSimulation(f"« {mot} » sans « if » : {l}")
                pile[-1][2].append(i)
            elif mot == "endif":
                if not pile or pile[-1][0] != "if":
                    raise ErreurSimulation("« endif » sans « if »")
                _, debut, branches = pile.pop()
                chaine = [debut] + branches + [i]
                for k in range(len(chaine) - 1):
                    self.saut[chaine[k]] = chaine[k + 1]     # condition fausse → branche suivante
                for b in branches:
                    self.saut[("fin", b)] = i                # fin d'une branche exécutée
                self.saut[("fin", debut)] = i
            elif mot == "do":
                pile.append(("do", i, []))
            elif mot == "loop":
                if not pile or pile[-1][0] != "do":
                    raise ErreurSimulation("« loop » sans « do »")
                _, debut, _ = pile.pop()
                self.saut[i] = debut
                self.saut[debut] = i
            elif mot == "for":
                pile.append(("for", i, []))
            elif mot == "next":
                if not pile or pile[-1][0] != "for":
                    raise ErreurSimulation("« next » sans « for »")
                _, debut, _ = pile.pop()
                self.saut[i] = debut
                self.saut[debut] = i
        if pile:
            raise ErreurSimulation(f"bloc « {pile[-1][0]} » jamais fermé")

    @staticmethod
    def _sans_commentaire(l):
        dans = False
        for k, c in enumerate(l):
            if c == '"':
                dans = not dans
            elif c == "'" and not dans:
                return l[:k]
        return l

    # ── valeurs ──────────────────────────────────────────────────────
    def _resoudre(self, nom: str) -> str:
        vus = 0
        while nom in self.symboles and vus < 10:
            nom = self.symboles[nom]
            vus += 1
        return nom

    def _lire(self, op: str) -> int:
        op = op.strip()
        if re.fullmatch(r"\d+", op):
            return int(op)
        r = self._resoudre(op)
        if re.fullmatch(r"\d+", r):
            return int(r)
        if r in self.variables:
            return self.variables[r]
        m = re.fullmatch(r"pin([ABC]\.\d)", r, re.I)
        if m:
            return 1 if self.entrees.get(m.group(1).upper(), 0) else 0
        raise ErreurSimulation(f"valeur inconnue : {op}")

    def _canal_vers_broche(self, canal: int) -> str:
        from .backend_picaxe import PUCES_PICAXE
        for p in PUCES_PICAXE.values():
            if p["directive"].upper() == (self.puce or "") and "canaux_adc" in p:
                for broche, c in p["canaux_adc"].items():
                    if c == canal:
                        return broche
        raise ErreurSimulation(f"canal ADC{canal} inconnu sur cette puce")

    def _ecrire(self, op: str, v: int):
        r = self._resoudre(op.strip())
        if r not in self.variables:
            raise ErreurSimulation(f"« {op} » n'est pas une variable")
        self.variables[r] = v & 0xFFFF

    def _broche(self, op: str) -> str:
        r = self._resoudre(op.strip()).upper()
        if not re.fullmatch(r"[ABC]\.\d", r):
            raise ErreurSimulation(f"broche inconnue : {op}")
        return r

    def _calcul(self, texte: str) -> int:
        jetons = re.findall(r"//|<=|>=|<>|\w+\.\d|\w+|[-+*/=<>]", texte)
        v = self._lire(jetons[0])
        k = 1
        while k < len(jetons):
            op, x = jetons[k].lower(), self._lire(jetons[k + 1])
            if op == "+": v = (v + x) & 0xFFFF
            elif op == "-": v = (v - x) & 0xFFFF
            elif op == "*": v = (v * x) & 0xFFFF
            elif op == "/": v = v // x if x else 0xFFFF
            elif op == "//": v = v % x if x else 0
            elif op == "min": v = max(v, x)
            elif op == "max": v = min(v, x)
            else: raise ErreurSimulation(f"opérateur inconnu : {op}")
            k += 2
        return v

    def _condition(self, texte: str) -> bool:
        morceaux = re.split(r"\s+(and|or)\s+", texte.strip(), flags=re.I)
        resultat = self._comparaison(morceaux[0])
        for k in range(1, len(morceaux), 2):
            v = self._comparaison(morceaux[k + 1])
            resultat = (resultat and v) if morceaux[k].lower() == "and" else (resultat or v)
        return resultat

    def _comparaison(self, t: str) -> bool:
        m = re.fullmatch(r"\s*(\S+)\s*(<=|>=|<>|=|<|>)\s*(\S+)\s*", t)
        if not m:
            raise ErreurSimulation(f"condition illisible : {t}")
        a, op, b = self._lire(m.group(1)), m.group(2), self._lire(m.group(3))
        return {"=": a == b, "<>": a != b, "<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}[op]

    def _sortie(self, b: str, v: int):
        if self.sorties.get(b) != v:
            self.journal.append((self.temps_ms, b, v))
        self.sorties[b] = v

    # ── exécution ────────────────────────────────────────────────────
    def executer(self, duree_ms: int = 10_000, pas_max: int = 200_000):
        """Exécute jusqu'à ce que le temps simulé atteigne duree_ms (ou pas_max
        instructions). Peut être rappelée : l'exécution reprend où elle s'était arrêtée."""
        if self.termine:
            return "fin"
        pc, pile_appels, pas = self.pc, self.pile_appels, 0
        n = len(self.instr)
        while pc < n:
            pas += 1
            if pas > pas_max or self.temps_ms >= duree_ms:
                self.pc = pc
                return "pause"
            l = self.instr[pc]
            mot = re.match(r"\w+", l).group(0).lower()
            reste = l[len(mot):].strip()
            pc_suivant = pc + 1
            if mot == "let":
                cible, expr = reste.split("=", 1)
                if cible.strip().lower() in ("adcsetup", "adcsetup2"):
                    pass            # X2 : déclaration des entrées analogiques
                else:
                    self._ecrire(cible, self._calcul(expr))
            elif mot in ("high", "low", "toggle"):
                b = self._broche(reste)
                self._sortie(b, 1 if mot == "high" else 0 if mot == "low" else 1 - self.sorties.get(b, 0))
            elif mot in ("output", "input"):
                self.directions[self._broche(reste)] = mot
            elif mot == "pause":
                self.temps_ms += self._lire(reste)
            elif mot == "sertxd":
                parties = re.findall(r'"[^"]*"|#?\w+(?:\.\d)?', reste.strip()[1:-1])
                for p in parties:
                    if p.startswith('"'):
                        self.terminal += p[1:-1]
                    elif p == "cr":
                        pass
                    elif p == "lf":
                        self.terminal += "\n"
                    elif p.startswith("#"):
                        self.terminal += str(self._lire(p[1:]))
                self.temps_ms += 1
            elif mot == "disconnect":
                pass                # le câble sert aux messages
            elif mot == "serrxd":
                # serrxd [délai, étiquette], ("NOM="), #variable
                m = re.fullmatch(r'\[\s*(\w+)\s*,\s*(\w+)\s*\]\s*,\s*\("([^"]*)"\)'
                                 r'\s*,\s*#(\w+)', reste)
                if not m:
                    raise ErreurSimulation(f"serrxd non pris en charge : {l}")
                delai, etiq, qualif, var = m.groups()
                t = self.entree_serie
                i = t.find(qualif)
                mn = re.match(r"(\d+)\D", t[i + len(qualif):]) if i >= 0 else None
                if mn:
                    self._ecrire(var, int(mn.group(1)) & 0xFFFF)
                    self.entree_serie = t[i + len(qualif) + len(mn.group(1)):]
                    self.temps_ms += 1
                else:
                    # rien d'utile : la puce jette ce qu'elle a lu et attend
                    garde = t[i:] if i >= 0 else t[-(len(qualif) - 1):] if len(qualif) > 1 else ""
                    self.entree_serie = garde
                    self.temps_ms += self._lire(delai)
                    pc_suivant = self.etiquettes[etiq]
            elif mot == "readadc10":
                b, var = [x.strip() for x in reste.split(",")]
                if re.fullmatch(r"\d+", b):       # X2 : n° de canal ADC
                    b = self._canal_vers_broche(int(b))
                else:
                    b = self._broche(b)
                self._ecrire(var, self.adc.get(b, 0))
            elif mot == "random":
                self.graine = (self.graine * 1103515245 + 12345) & 0x7FFFFFFF
                self._ecrire(reste, (self.graine >> 8) & 0xFFFF)
            elif mot == "read":
                ad, var = [x.strip() for x in reste.split(",")]
                self._ecrire(var, self.eeprom[self._lire(ad) & 0xFF])
            elif mot == "write":
                ad, v = [x.strip() for x in reste.split(",")]
                self.eeprom[self._lire(ad) & 0xFF] = self._lire(v) & 0xFF
            elif mot == "pwmout":
                p = [x.strip() for x in reste.split(",")]
                if p[0].lower().startswith("pwmdiv"):
                    p = p[1:]
                self.pwm[self._broche(p[0])] = (self._lire(p[1]), self._lire(p[2]))
            elif mot == "pwmduty":
                b, v = [x.strip() for x in reste.split(",")]
                b = self._broche(b)
                self.pwm[b] = (self.pwm.get(b, (0, 0))[0], self._lire(v))
            elif mot == "if":
                m = re.fullmatch(r"(.*)\s+then(?:\s+(\w+))?", reste, re.I)
                cond, etiquette = m.group(1), m.group(2)
                if etiquette:
                    if self._condition(cond):
                        pc_suivant = self.etiquettes[etiquette]
                elif not self._condition(cond):
                    pc_suivant = self._branche_suivante(pc)
            elif mot in ("elseif", "else"):
                # on arrive ici à la fin d'une branche exécutée : sauter au endif
                pc_suivant = self.saut[("fin", pc)] + 1 if ("fin", pc) in self.saut else pc + 1
            elif mot == "endif":
                pass
            elif mot == "do":
                m = re.fullmatch(r"while\s+(.*)", reste, re.I)
                if m and not self._condition(m.group(1)):
                    pc_suivant = self.saut[pc] + 1
            elif mot == "loop":
                pc_suivant = self.saut[pc]
            elif mot == "for":
                m = re.fullmatch(r"(\w+)\s*=\s*(\S+)\s+to\s+(\S+)(?:\s+step\s+(-?\d+))?", reste, re.I)
                var, a = m.group(1), self._lire(m.group(2))
                self._ecrire(var, a)
                if not self._boucle_continue(m, self._lire(var)):
                    pc_suivant = self.saut[pc] + 1
            elif mot == "next":
                debut = self.saut[pc]
                m = re.fullmatch(r"for\s+(\w+)\s*=\s*(\S+)\s+to\s+(\S+)(?:\s+step\s+(-?\d+))?", self.instr[debut], re.I)
                var = m.group(1)
                pas_ = int(m.group(4) or 1)
                ancien = self._lire(var)
                nouveau = ancien + pas_
                if nouveau < 0 or nouveau > 0xFFFF or not self._boucle_continue(m, nouveau):
                    self._ecrire(var, nouveau & 0xFFFF)
                else:
                    self._ecrire(var, nouveau)
                    pc_suivant = debut + 1
            elif mot == "gosub":
                pile_appels.append(pc + 1)
                if len(pile_appels) > 8:
                    raise ErreurSimulation("plus de 8 appels imbriqués : la pile de la puce déborde")
                pc_suivant = self.etiquettes[reste]
            elif mot == "return":
                if not pile_appels:
                    raise ErreurSimulation("return sans gosub")
                pc_suivant = pile_appels.pop()
            elif mot == "goto":
                pc_suivant = self.etiquettes[reste]
            elif mot == "end":
                self.termine = True
                self.pc = pc
                return "fin"
            else:
                raise ErreurSimulation(f"instruction inconnue : {l}")
            pc = pc_suivant
        self.termine = True
        self.pc = pc
        return "fin"

    def _boucle_continue(self, m, valeur) -> bool:
        fin = self._lire(m.group(3))
        pas_ = int(m.group(4) or 1)
        return valeur <= fin if pas_ > 0 else valeur >= fin

    def _branche_suivante(self, pc: int) -> int:
        cible = self.saut[pc]
        l = self.instr[cible]
        mot = l.split()[0].lower()
        if mot == "elseif":
            cond = re.fullmatch(r"elseif\s+(.*)\s+then", l, re.I).group(1)
            if self._condition(cond):
                return cible + 1
            return self._branche_suivante(cible)
        if mot == "else":
            return cible + 1
        return cible + 1   # endif
