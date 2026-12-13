"""
Français'Script — assembleur PIC16 intégré (.asm → .hex)
==========================================================

Assemble le code produit par le backend PIC16 (syntaxe MPASM / gpasm)
en fichier Intel HEX (INHX32) flashable par un PICkit 3, sans MPASM
(retiré de MPLAB X en 2020) ni gputils.

Couvre ce que génère Français'Script : les 35 instructions mid-range,
étiquettes, EQU, ORG, __CONFIG, END, nombres D'…' H'…' B'…' (base par
défaut : hexadécimale, comme MPASM). Les directives LIST, #include et
ERRORLEVEL sont acceptées et ignorées : registres, bits et valeurs de
configuration viennent de tables internes (pic16_puces.py et ci-dessous).

Validé en comparant l'image mémoire produite à celle de gpasm.
"""
from __future__ import annotations

import re
from .pic16_puces import PUCES, BITS

# Valeurs des symboles de configuration (fichiers .inc Microchip / gputils)
_CONFIG_628 = {
    "_CP_OFF": 0x3FFF, "_CPD_OFF": 0x3FFF, "_WDT_OFF": 0x3FFB,
    "_PWRTE_ON": 0x3FF7, "_BOREN_ON": 0x3FFF, "_LVP_OFF": 0x3F7F,
    "_MCLRE_ON": 0x3FFF, "_XT_OSC": 0x3FED, "_HS_OSC": 0x3FEE,
    "_INTOSC_OSC_NOCLKOUT": 0x3FFC,
}
CONFIG = {
    "PIC16F84A": {"_CP_OFF": 0x3FFF, "_WDT_OFF": 0x3FFB,
                  "_PWRTE_ON": 0x3FF7, "_XT_OSC": 0x3FFD,
                  "_HS_OSC": 0x3FFE},
    "PIC16F628A": _CONFIG_628,
    "PIC16F648A": _CONFIG_628,
    "PIC16F877A": {"_CP_OFF": 0x3FFF, "_CPD_OFF": 0x3FFF,
                   "_WDT_OFF": 0x3FFB, "_PWRTE_ON": 0x3FF7,
                   "_BOREN_ON": 0x3FFF, "_LVP_OFF": 0x3F7F,
                   "_WRT_OFF": 0x3FFF, "_DEBUG_OFF": 0x3FFF,
                   "_XT_OSC": 0x3FFD, "_HS_OSC": 0x3FFE},
}
_CONFIG_12F = {
    "_CP_OFF": 0x3FFF, "_CPD_OFF": 0x3FFF, "_WDT_OFF": 0x3FF7,
    "_PWRTE_ON": 0x3FEF, "_BODEN_ON": 0x3FFF, "_BOREN_ON": 0x3FFF,
    "_MCLRE_ON": 0x3FFF, "_MCLRE_OFF": 0x3FDF,
    "_INTRC_OSC_NOCLKOUT": 0x3FFC, "_XT_OSC": 0x3FF9, "_HS_OSC": 0x3FFA,
}
CONFIG["PIC12F675"] = _CONFIG_12F
CONFIG["PIC12F629"] = _CONFIG_12F           # 12F675 sans ADC
CONFIG["PIC12F683"] = {**_CONFIG_12F, "_INTOSCIO": 0x3FFC,
                       "_FCMEN_OFF": 0x37FF, "_IESO_OFF": 0x3BFF}
ADRESSE_CONFIG = 0x2007

# Instructions orientées octet : (code 6 bits, avec destination ?)
OCTET = {
    "ADDWF": (0b000111, True), "ANDWF": (0b000101, True),
    "COMF": (0b001001, True), "DECF": (0b000011, True),
    "DECFSZ": (0b001011, True), "INCF": (0b001010, True),
    "INCFSZ": (0b001111, True), "IORWF": (0b000100, True),
    "MOVF": (0b001000, True), "RLF": (0b001101, True),
    "RRF": (0b001100, True), "SUBWF": (0b000010, True),
    "SWAPF": (0b001110, True), "XORWF": (0b000110, True),
}
BIT = {"BCF": 0x1000, "BSF": 0x1400, "BTFSC": 0x1800, "BTFSS": 0x1C00}
LITTERAL = {"ADDLW": 0x3E00, "ANDLW": 0x3900, "IORLW": 0x3800,
            "MOVLW": 0x3000, "RETLW": 0x3400, "SUBLW": 0x3C00,
            "XORLW": 0x3A00}
SEUL = {"NOP": 0x0000, "RETURN": 0x0008, "RETFIE": 0x0009,
        "CLRW": 0x0100, "SLEEP": 0x0063, "CLRWDT": 0x0064}
IGNOREES = {"LIST", "#INCLUDE", "ERRORLEVEL", "PROCESSOR", "RADIX"}


class ErreurAssemblage(Exception):
    pass


def _nombre(texte: str) -> int:
    t = texte.strip()
    m = re.fullmatch(r"([DHBO])'([0-9A-Fa-f]+)'", t, re.I)
    if m:
        base = {"D": 10, "H": 16, "B": 2, "O": 8}[m.group(1).upper()]
        return int(m.group(2), base)
    if re.fullmatch(r"0[xX][0-9A-Fa-f]+", t):
        return int(t, 16)
    if re.fullmatch(r"[0-9A-Fa-f]+[hH]", t):
        return int(t[:-1], 16)
    if re.fullmatch(r"[0-9][0-9A-Fa-f]*", t):
        return int(t, 16)                  # base par défaut : hexadécimale
    raise ValueError(t)


class Assembleur:
    def __init__(self, nom_puce: str):
        if nom_puce not in PUCES:
            raise ErreurAssemblage(f"PIC non pris en charge : {nom_puce}")
        self.puce = PUCES[nom_puce]
        self.config_symboles = CONFIG[nom_puce]
        self.symboles = {"W": 0, "F": 1, **self.puce.sfr}
        for bits in BITS.values():
            self.symboles.update(bits)
        for bits in self.puce.bits.values():     # ex. GO = 1 sur les 12F
            self.symboles.update(bits)
        self.symboles.update(self.config_symboles)

    # ─── évaluation d'un opérande ───────────────────────────────

    def valeur(self, texte: str, ligne: int) -> int:
        t = texte.strip()
        if "&" in t:
            v = 0x3FFF
            for morceau in t.split("&"):
                v &= self.valeur(morceau, ligne)
            return v
        if t.startswith("(") and t.endswith(")"):
            return self.valeur(t[1:-1], ligne)
        if t in self.symboles:
            return self.symboles[t]
        try:
            return _nombre(t)
        except ValueError:
            raise ErreurAssemblage(
                f"ligne {ligne} : symbole inconnu « {t} »") from None

    # ─── lecture ────────────────────────────────────────────────

    @staticmethod
    def decouper(source: str):
        """(n° de ligne, étiquette, mnémonique, [opérandes])."""
        for n, brut in enumerate(source.splitlines(), 1):
            ligne = brut.split(";", 1)[0].rstrip()
            if not ligne.strip():
                continue
            etiquette = None
            if not ligne[0].isspace():
                morceaux = ligne.split(None, 1)
                etiquette = morceaux[0].rstrip(":")
                ligne = morceaux[1] if len(morceaux) > 1 else ""
            ligne = ligne.strip()
            if not ligne:
                yield n, etiquette, None, []
                continue
            morceaux = ligne.split(None, 1)
            mnemo = morceaux[0].upper()
            ops = [o.strip() for o in morceaux[1].split(",")] \
                if len(morceaux) > 1 else []
            yield n, etiquette, mnemo, ops

    # ─── assemblage ─────────────────────────────────────────────

    def assembler(self, source: str) -> dict:
        """Renvoie l'image mémoire {adresse_mot: valeur 14 bits}."""
        lignes = list(self.decouper(source))
        # Passe 1 : adresses des étiquettes et EQU
        pc = 0
        for n, etiq, mnemo, ops in lignes:
            if mnemo == "EQU":
                self.symboles[etiq] = self.valeur(ops[0], n)
                continue
            if etiq and mnemo not in ("EQU",):
                self.symboles[etiq] = pc
            if mnemo == "ORG":
                pc = self.valeur(ops[0], n)
            elif mnemo == "END":
                break
            elif mnemo and self._est_instruction(mnemo):
                pc += 1
        # Passe 2 : codage
        memoire = {}
        self.listing = []                  # [(adresse, texte de la ligne)]
        textes = source.splitlines()
        pc = 0
        for n, etiq, mnemo, ops in lignes:
            if mnemo is None or mnemo in IGNOREES or mnemo == "EQU":
                continue
            if mnemo == "ORG":
                pc = self.valeur(ops[0], n)
            elif mnemo == "END":
                break
            elif mnemo == "__CONFIG":
                memoire[ADRESSE_CONFIG] = self.valeur(",".join(ops), n)
            elif self._est_instruction(mnemo):
                if pc in memoire:
                    raise ErreurAssemblage(f"ligne {n} : adresse {pc:#06x} "
                                           "déjà occupée")
                memoire[pc] = self.coder(mnemo, ops, n)
                self.listing.append((pc, textes[n - 1].split(";")[0].strip()))
                pc += 1
            else:
                raise ErreurAssemblage(f"ligne {n} : instruction inconnue "
                                       f"« {mnemo} »")
        taille = sum(1 for a in memoire if a < ADRESSE_CONFIG)
        if taille > self.puce.flash_mots:
            raise ErreurAssemblage(f"programme de {taille} mots : dépasse la "
                                   f"flash du {self.puce.nom} "
                                   f"({self.puce.flash_mots} mots)")
        return memoire

    @staticmethod
    def _est_instruction(m):
        return m in OCTET or m in BIT or m in LITTERAL or m in SEUL or \
            m in ("CLRF", "MOVWF", "CALL", "GOTO")

    def coder(self, mnemo, ops, n) -> int:
        def attendus(k):
            if len(ops) != k:
                raise ErreurAssemblage(f"ligne {n} : {mnemo} attend {k} "
                                       f"opérande(s), {len(ops)} donné(s)")

        def registre(texte):
            return self.valeur(texte, n) & 0x7F

        if mnemo in SEUL:
            attendus(0)
            return SEUL[mnemo]
        if mnemo in OCTET:
            code, _ = OCTET[mnemo]
            if len(ops) not in (1, 2):
                attendus(2)
            d = self.valeur(ops[1], n) if len(ops) == 2 else 1
            if d not in (0, 1):
                raise ErreurAssemblage(f"ligne {n} : destination W ou F")
            return (code << 8) | (d << 7) | registre(ops[0])
        if mnemo in ("CLRF", "MOVWF"):
            attendus(1)
            return (0x0180 if mnemo == "CLRF" else 0x0080) | registre(ops[0])
        if mnemo in BIT:
            attendus(2)
            b = self.valeur(ops[1], n)
            if not 0 <= b <= 7:
                raise ErreurAssemblage(f"ligne {n} : bit {b} hors de 0-7")
            return BIT[mnemo] | (b << 7) | registre(ops[0])
        if mnemo in LITTERAL:
            attendus(1)
            k = self.valeur(ops[0], n)
            if not 0 <= k <= 255:
                raise ErreurAssemblage(f"ligne {n} : littéral {k} hors de "
                                       "0-255")
            return LITTERAL[mnemo] | k
        if mnemo in ("CALL", "GOTO"):
            attendus(1)
            k = self.valeur(ops[0], n)
            if k > 0x7FF:
                raise ErreurAssemblage(f"ligne {n} : saut au-delà de 2048 "
                                       "mots (pages mémoire : prévu en v10)")
            return (0x2000 if mnemo == "CALL" else 0x2800) | k
        raise ErreurAssemblage(f"ligne {n} : « {mnemo} » inconnue")


# ═════════════════════════════════════════════════════════════════════
# INTEL HEX (INHX32)
# ═════════════════════════════════════════════════════════════════════

def _enregistrement(adresse, genre, donnees: bytes) -> str:
    octets = bytes([len(donnees), (adresse >> 8) & 0xFF, adresse & 0xFF,
                    genre]) + donnees
    somme = (-sum(octets)) & 0xFF
    return ":" + octets.hex().upper() + f"{somme:02X}"


def vers_hex(memoire: dict) -> str:
    """Image mémoire (mots de 14 bits) → texte Intel HEX INHX32."""
    lignes = [_enregistrement(0, 4, b"\x00\x00")]
    adresses = sorted(memoire)
    i = 0
    while i < len(adresses):
        debut = adresses[i]
        mots = [memoire[debut]]
        while i + 1 < len(adresses) and adresses[i + 1] == debut + len(mots) \
                and len(mots) < 8:
            i += 1
            mots.append(memoire[adresses[i]])
        donnees = b"".join(m.to_bytes(2, "little") for m in mots)
        lignes.append(_enregistrement((debut * 2) & 0xFFFF, 0, donnees))
        i += 1
    lignes.append(":00000001FF")
    return "\n".join(lignes) + "\n"


def lire_hex(texte: str) -> dict:
    """Intel HEX → image mémoire en mots (pour les comparaisons)."""
    memoire, haut = {}, 0
    for ligne in texte.split():
        if not ligne.startswith(":"):
            continue
        b = bytes.fromhex(ligne[1:])
        if sum(b) & 0xFF:
            raise ValueError(f"somme de contrôle fausse : {ligne}")
        n, adr, genre, d = b[0], (b[1] << 8) | b[2], b[3], b[4:4 + b[0]]
        if genre == 4:
            haut = int.from_bytes(d, "big") << 16
        elif genre == 0:
            base = haut + adr
            for k in range(0, n, 2):
                memoire[(base + k) // 2] = int.from_bytes(d[k:k + 2],
                                                          "little")
    return memoire


def adresse_de(source: str, nom_puce: str, motif: str) -> int:
    """Adresse de la première instruction contenant `motif`."""
    a = Assembleur(nom_puce)
    a.assembler(source)
    for adresse, texte in a.listing:
        if motif in texte:
            return adresse
    raise KeyError(motif)


def assembler(source: str, nom_puce: str) -> str:
    """Code assembleur → texte .hex."""
    return vers_hex(Assembleur(nom_puce).assembler(source))
