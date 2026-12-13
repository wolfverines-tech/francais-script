"""
Français'Script — description des microcontrôleurs PIC16 (mid-range)
=====================================================================

Une seule source de vérité, partagée par le générateur de code,
l'assembleur intégré et le simulateur : adresses des registres, zones
de RAM, broches, périphériques présents.

Les adresses viennent des fiches techniques Microchip ; un test les
compare aux fichiers .inc de gputils quand ils sont disponibles.

Codage des broches dans Français'Script (compatible v8) :
    0 à 7   = RB0 à RB7   (« pin N » = RBN, comme avant)
    8 à 15  = RA0 à RA7   (noms prédéfinis RA0…RA7)
    16 à 23 = RC0 à RC7   · 24 à 31 = RD0 à RD7 · 32 à 34 = RE0 à RE2
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

PORTS_BASE = {"B": 0, "A": 8, "C": 16, "D": 24, "E": 32,
              "GP": 0}          # PIC12F : GP0-GP5 = 0-5 (« pin N » = GPN)

SFR_COMMUNS = {
    "INDF": 0x00, "TMR0": 0x01, "PCL": 0x02, "STATUS": 0x03, "FSR": 0x04,
    "PORTA": 0x05, "PORTB": 0x06, "PCLATH": 0x0A, "INTCON": 0x0B,
    "OPTION_REG": 0x81, "TRISA": 0x85, "TRISB": 0x86,
}

SFR_628A = {
    "PIR1": 0x0C, "TMR1L": 0x0E, "TMR1H": 0x0F, "T1CON": 0x10,
    "TMR2": 0x11, "T2CON": 0x12, "CCPR1L": 0x15, "CCPR1H": 0x16,
    "CCP1CON": 0x17, "RCSTA": 0x18, "TXREG": 0x19, "RCREG": 0x1A,
    "CMCON": 0x1F, "PIE1": 0x8C, "PCON": 0x8E, "PR2": 0x92, "TXSTA": 0x98,
    "SPBRG": 0x99, "EEDATA": 0x9A, "EEADR": 0x9B, "EECON1": 0x9C,
    "EECON2": 0x9D, "VRCON": 0x9F,
}

SFR_877A = {
    "PORTC": 0x07, "PORTD": 0x08, "PORTE": 0x09, "PIR1": 0x0C,
    "TMR1L": 0x0E, "TMR1H": 0x0F, "T1CON": 0x10, "TMR2": 0x11,
    "T2CON": 0x12, "CCPR1L": 0x15, "CCPR1H": 0x16, "CCP1CON": 0x17,
    "RCSTA": 0x18, "TXREG": 0x19, "RCREG": 0x1A, "ADRESH": 0x1E,
    "ADCON0": 0x1F, "TRISC": 0x87, "TRISD": 0x88, "TRISE": 0x89,
    "PIE1": 0x8C, "PCON": 0x8E, "PR2": 0x92, "TXSTA": 0x98, "SPBRG": 0x99,
    "CMCON": 0x9C, "CVRCON": 0x9D, "ADRESL": 0x9E, "ADCON1": 0x9F,
    "EEDATA": 0x10C, "EEADR": 0x10D, "EEDATH": 0x10E, "EEADRH": 0x10F,
    "EECON1": 0x18C, "EECON2": 0x18D,
}

BITS = {
    "STATUS": {"C": 0, "DC": 1, "Z": 2, "RP0": 5, "RP1": 6, "IRP": 7},
    "INTCON": {"RBIF": 0, "INTF": 1, "T0IF": 2, "RBIE": 3, "INTE": 4,
               "T0IE": 5, "PEIE": 6, "GIE": 7},
    "EECON1": {"RD": 0, "WR": 1, "WREN": 2, "WRERR": 3, "EEPGD": 7},
    "PIR1": {"TXIF": 4, "RCIF": 5},
    "RCSTA": {"OERR": 1, "CREN": 4, "SPEN": 7},
    "ADCON0": {"ADON": 0, "GO": 2},
}

# PIC12F675 / 683 (fiches DS41190 / DS41211, vérifiées dans les .inc)
SFR_12F = {
    "INDF": 0x00, "TMR0": 0x01, "PCL": 0x02, "STATUS": 0x03, "FSR": 0x04,
    "GPIO": 0x05, "PCLATH": 0x0A, "INTCON": 0x0B, "PIR1": 0x0C,
    "TMR1L": 0x0E, "TMR1H": 0x0F, "T1CON": 0x10, "ADRESH": 0x1E,
    "ADCON0": 0x1F, "OPTION_REG": 0x81, "TRISIO": 0x85, "PIE1": 0x8C,
    "PCON": 0x8E, "WPU": 0x95, "IOC": 0x96, "VRCON": 0x99,
    "EEDATA": 0x9A, "EEDAT": 0x9A, "EEADR": 0x9B, "EECON1": 0x9C,
    "EECON2": 0x9D, "ADRESL": 0x9E, "ANSEL": 0x9F,
}
SFR_675 = {**SFR_12F, "CMCON": 0x19, "OSCCAL": 0x90}
SFR_683 = {**SFR_12F, "TMR2": 0x11, "T2CON": 0x12, "CCPR1L": 0x13,
           "CCPR1H": 0x14, "CCP1CON": 0x15, "WDTCON": 0x18,
           "CMCON0": 0x19, "CMCON1": 0x1A, "OSCCON": 0x8F,
           "OSCTUNE": 0x90, "PR2": 0x92}
BITS_12F = {"ADCON0": {"ADON": 0, "GO": 1, "ADFM": 7}}


@dataclass
class Puce:
    nom: str                    # PIC16F84A
    inc: str                    # p16f84a.inc
    gpsim: str                  # nom du processeur dans gpsim
    flash_mots: int
    ram: list                   # [(début, fin)] en banque 0 (+ commune)
    ram_commune: Optional[tuple]  # zone vue de toutes les banques
    banques: int                # 2 ou 4
    ports: dict                 # {"A": [bits], "B": [...]}
    entree_seule: list = field(default_factory=list)   # codes de broches
    sfr: dict = field(default_factory=dict)
    uart: Optional[dict] = None     # {"rx": code, "tx": code}
    adc: bool = False
    ccp1: Optional[int] = None      # code de la broche PWM
    osc_interne: bool = False
    comparateurs: bool = False
    config_base: str = ""
    famille: str = "16F"            # "16F" ou "12F"
    bits: dict = field(default_factory=dict)    # bits propres à la puce
    registre_cmcon: str = "CMCON"
    broche_int: int = 0             # RB0/INT (16F) ou GP2/INT (12F)
    adc_canaux: dict = field(default_factory=dict)   # canal → code broche
    eeprom_octets: int = 128
    osccal: bool = False            # 12F675 : calibration en 0x3FF

    def reg_port(self, port: str) -> str:
        return "GPIO" if port == "GP" else f"PORT{port}"

    def reg_tris(self, port: str) -> str:
        return "TRISIO" if port == "GP" else f"TRIS{port}"

    def bit(self, registre: str, nom: str) -> int:
        return self.bits.get(registre, {}).get(nom, BITS[registre][nom])

    def code_broche(self, port: str, bit: int) -> int:
        return PORTS_BASE[port] + bit

    def broche(self, code: int) -> Optional[tuple]:
        """code → (port, bit) si la broche existe sur cette puce."""
        for port, base in PORTS_BASE.items():
            if base <= code < base + 8 and port in self.ports \
                    and (code - base) in self.ports[port]:
                return port, code - base
        return None

    def nom_broche(self, code: int) -> str:
        pb = self.broche(code)
        if not pb:
            return f"broche {code}"
        return f"GP{pb[1]}" if pb[0] == "GP" else f"R{pb[0]}{pb[1]}"


PUCES = {
    "PIC16F84A": Puce(
        nom="PIC16F84A", inc="p16f84a.inc", gpsim="pic16f84",
        flash_mots=1024, ram=[(0x0C, 0x4F)], ram_commune=(0x0C, 0x4F),
        banques=2,
        ports={"A": [0, 1, 2, 3, 4], "B": list(range(8))},
        sfr={**SFR_COMMUNS, "EEDATA": 0x08, "EEADR": 0x09,
             "EECON1": 0x88, "EECON2": 0x89},
        config_base="_CP_OFF & _WDT_OFF & _PWRTE_ON"),
    "PIC16F628A": Puce(
        nom="PIC16F628A", inc="p16f628a.inc", gpsim="pic16f628a",
        flash_mots=2048, ram=[(0x20, 0x6F)], ram_commune=(0x70, 0x7F),
        banques=4,
        ports={"A": list(range(8)), "B": list(range(8))},
        entree_seule=[8 + 5],                      # RA5 = MCLR
        sfr={**SFR_COMMUNS, **SFR_628A},
        uart={"rx": 1, "tx": 2}, ccp1=3, osc_interne=True, comparateurs=True,
        config_base="_CP_OFF & _CPD_OFF & _WDT_OFF & _PWRTE_ON & "
                    "_BOREN_ON & _LVP_OFF & _MCLRE_ON"),
    "PIC16F648A": Puce(
        nom="PIC16F648A", inc="p16f648a.inc", gpsim="pic16f648a",
        flash_mots=4096, ram=[(0x20, 0x6F)], ram_commune=(0x70, 0x7F),
        banques=4,
        ports={"A": list(range(8)), "B": list(range(8))},
        entree_seule=[8 + 5],
        sfr={**SFR_COMMUNS, **SFR_628A},
        uart={"rx": 1, "tx": 2}, ccp1=3, osc_interne=True, comparateurs=True,
        config_base="_CP_OFF & _CPD_OFF & _WDT_OFF & _PWRTE_ON & "
                    "_BOREN_ON & _LVP_OFF & _MCLRE_ON"),
    "PIC16F877A": Puce(
        nom="PIC16F877A", inc="p16f877a.inc", gpsim="pic16f877a",
        flash_mots=8192, ram=[(0x20, 0x6F)], ram_commune=(0x70, 0x7F),
        banques=4,
        ports={"A": list(range(6)), "B": list(range(8)), "C": list(range(8)),
               "D": list(range(8)), "E": [0, 1, 2]},
        sfr={**SFR_COMMUNS, **SFR_877A},
        uart={"rx": 16 + 7, "tx": 16 + 6}, adc=True, ccp1=16 + 2,
        comparateurs=True, eeprom_octets=256,
        adc_canaux={0: 8, 1: 9, 2: 10, 3: 11, 4: 13, 5: 32, 6: 33, 7: 34},
        config_base="_CP_OFF & _CPD_OFF & _WDT_OFF & _PWRTE_ON & "
                    "_BOREN_ON & _LVP_OFF & _WRT_OFF & _DEBUG_OFF"),
}


PUCES["PIC12F675"] = Puce(
    nom="PIC12F675", inc="p12f675.inc", gpsim="pic12f675", famille="12F",
    flash_mots=1024, ram=[(0x20, 0x5F)], ram_commune=(0x20, 0x5F),
    banques=2, ports={"GP": [0, 1, 2, 3, 4, 5]}, entree_seule=[3],
    sfr=SFR_675, bits=BITS_12F, adc=True, osc_interne=True,
    comparateurs=True, broche_int=2, osccal=True,
    adc_canaux={0: 0, 1: 1, 2: 2, 3: 4},
    config_base="_CP_OFF & _CPD_OFF & _BODEN_ON & _PWRTE_ON & _WDT_OFF")
SFR_629 = {k: v for k, v in SFR_675.items()
           if k not in ("ADRESH", "ADCON0", "ADRESL", "ANSEL")}
PUCES["PIC12F629"] = Puce(
    nom="PIC12F629", inc="p12f629.inc", gpsim="pic12f629", famille="12F",
    flash_mots=1024, ram=[(0x20, 0x5F)], ram_commune=(0x20, 0x5F),
    banques=2, ports={"GP": [0, 1, 2, 3, 4, 5]}, entree_seule=[3],
    sfr=SFR_629, bits=BITS_12F, adc=False, osc_interne=True,
    comparateurs=True, broche_int=2, osccal=True,
    config_base="_CP_OFF & _CPD_OFF & _BODEN_ON & _PWRTE_ON & _WDT_OFF")
PUCES["PIC12F683"] = Puce(
    nom="PIC12F683", inc="p12f683.inc", gpsim="pic12f683", famille="12F",
    flash_mots=2048, ram=[(0x20, 0x6F)], ram_commune=(0x70, 0x7F),
    banques=2, ports={"GP": [0, 1, 2, 3, 4, 5]}, entree_seule=[3],
    sfr=SFR_683, bits=BITS_12F, adc=True, ccp1=2, osc_interne=True,
    comparateurs=True, registre_cmcon="CMCON0", broche_int=2,
    eeprom_octets=256, adc_canaux={0: 0, 1: 1, 2: 2, 3: 4},
    config_base="_FCMEN_OFF & _IESO_OFF & _CP_OFF & _CPD_OFF & "
                "_BOREN_ON & _PWRTE_ON & _WDT_OFF")


def noms_broches_predefinis(puce: "Puce" = None) -> dict:
    """Noms de broches → code. Avec une puce : seulement les siennes."""
    noms = {f"R{p}{b}": base + b for p, base in PORTS_BASE.items()
            if p != "GP" for b in range(8)}
    noms.update({f"GP{b}": b for b in range(6)})
    if puce is None:
        return noms
    return {n: c for n, c in noms.items()
            if (n.startswith("GP") == ("GP" in puce.ports))
            and puce.broche(c) is not None}
