"""
Français'Script — simulateur PIC16 (mid-range) en Python
==========================================================

Exécute un .hex instruction par instruction : 35 instructions, drapeaux
C / DC / Z, banques et miroirs de la RAM, pile de 8 niveaux, PCLATH,
et les périphériques utilisés par Français'Script : ports, Timer0,
interruptions (Timer0, RB0/INT), EEPROM (séquence 55/AA, ≈ 4 ms), UART
(débit réel), convertisseur analogique (877A), PWM (CCP1, lecture).

Accélération : les boucles d'attente reconnues (DECFSZ + GOTO, attente
d'un drapeau matériel) avancent le temps d'un bloc, sauf si une
interruption doit survenir entre-temps — le résultat reste identique au
pas-à-pas.

Validé contre gpsim : mêmes variables, mêmes durées au cycle près, et
chaque interruption entre au même cycle ; le point exact où le programme
principal est interrompu peut différer d'une instruction (les deux
modèles répartissent différemment le coût d'entrée et de RETFIE), sans
effet sur le programme puisque W et STATUS sont restaurés.
"""
from __future__ import annotations

from typing import Callable, Optional

from .pic16_puces import PUCES, BITS

# Bits utiles
C, DC, Z, RP0, RP1 = 0, 1, 2, 5, 6
GIE, PEIE, T0IE, INTE, T0IF, INTF = 7, 6, 5, 4, 2, 1


class ErreurSimulation(Exception):
    pass


class _Niveaux(dict):
    """Niveaux imposés de l'extérieur ; signale chaque changement."""

    def __init__(self, cpu):
        super().__init__()
        self._cpu = cpu

    def __setitem__(self, cle, valeur):
        super().__setitem__(cle, valeur)
        self._cpu._broches_changees = True


class PIC16:
    """Processeur PIC16 simulé."""

    def __init__(self, nom_puce: str, memoire: dict, fosc: int = 4_000_000):
        self.puce = PUCES[nom_puce]
        self.nom = nom_puce
        self.fosc = fosc
        self.flash = [0x3FFF] * self.puce.flash_mots
        for adr, mot in memoire.items():
            if adr < self.puce.flash_mots:
                self.flash[adr] = mot
        self.config = memoire.get(0x2007, 0x3FFF)
        if self.puce.osccal and 0x3FF not in memoire:
            self.flash[0x3FF] = 0x3480     # RETLW 0x80 : calibration d'usine
        self.sfr = {v: k for k, v in self.puce.sfr.items()}   # adresse → nom
        self.adr = self.puce.sfr                               # nom → adresse
        self.eeprom = [0xFF] * self.puce.eeprom_octets
        # entrées vues de l'extérieur : {code broche: 0/1}
        self.niveaux_externes = _Niveaux(self)
        self.analogiques = [0] * 8        # 0 à 1023 par canal
        self.sortie_serie: Callable[[int], None] = lambda o: None
        self.entree_serie = []            # octets en attente de réception
        # tables précalculées (vitesse) : adresse banquée → canonique,
        # adresses à lecture / écriture particulière
        self._canon = [self.canonique(a) for a in range(512)]
        self._lecture_speciale = {a for a, n in self.sfr.items()
                                  if n.startswith("PORT") or
                                  n in ("RCREG", "GPIO")}
        self._ecriture_speciale = {a for a, n in self.sfr.items() if n in (
            "STATUS", "TMR0", "EECON2", "EECON1", "TXREG", "ADCON0",
            "TXSTA", "OPTION_REG")} | {2}
        self.reinitialiser()

    # ═════════════════════════════════════════════════════════════
    # ÉTAT
    # ═════════════════════════════════════════════════════════════

    def reinitialiser(self):
        self.ram = [0] * 512
        self.w = 0
        self.pc = 0
        self.pile = []
        self.cycles = 0
        a = self.adr
        self.ram[a["STATUS"]] = 0x18
        self.ram[a["OPTION_REG"]] = 0xFF
        for port in self.puce.ports:
            self.ram[a[self.puce.reg_tris(port)]] = 0xFF
        if "CMCON" in a and self.puce.famille == "16F":
            self.ram[a["CMCON"]] = 0x00          # comparateurs actifs
        if "CMCON" in a and self.puce.famille == "12F":
            self.ram[a["CMCON"]] = 0x00
        if "CMCON0" in a:
            self.ram[a["CMCON0"]] = 0x00
        if "WPU" in a:
            self.ram[a["WPU"]] = 0x37           # pull-ups GP0-2, GP4-5
        if "ANSEL" in a:
            self.ram[a["ANSEL"]] = 0x0F          # GP0-2, GP4 analogiques
        if "TXSTA" in a:
            self.ram[a["TXSTA"]] = 0x02            # TRMT
        if "PR2" in a:
            self.ram[a["PR2"]] = 0xFF
        self.prescaler = 0
        self.inhibe_tmr0 = 0
        self.ee_seq = []                   # écritures récentes dans EECON2
        self.ee_fin = None                 # cycle de fin d'écriture EEPROM
        self.tx_fin = None                 # cycle de fin d'émission série
        self.adc_fin = None
        self.rb0_precedent = self.lire_broche_externe(self.puce.broche_int)
        self.sommeil = False
        self.cycle_t0if = self.cycle_intf = 0
        self._txif_a_lever = False
        self._broches_changees = True
        self.limite = float("inf")

    # ─── résolution d'adresse (banques et miroirs) ─────────────

    def canonique(self, adresse: int) -> int:
        bas = adresse & 0x7F
        banque = (adresse >> 7) & 3
        if bas in (0x00, 0x02, 0x03, 0x04, 0x0A, 0x0B):
            return bas                        # vus de toutes les banques
        if self.puce.banques == 2:
            banque &= 1
            debut, fin = self.puce.ram_commune    # RAM vue des 2 banques
            if debut <= bas <= fin:
                return bas
            return (banque << 7) | bas
        if bas >= 0x70:                       # RAM commune
            return bas
        if banque == 2 and bas in (0x01, 0x06):
            return bas                        # TMR0, PORTB
        if banque == 3 and bas in (0x01, 0x06):
            return 0x80 | bas                 # OPTION_REG, TRISB
        return (banque << 7) | bas

    def adresse_f(self, f: int) -> int:
        st = self.ram[3]
        if f == 0:                            # INDF : adressage indirect
            irp = (st >> 7) & 1
            return self.canonique((irp << 8) | self.ram[4])
        return self._canon[((st >> RP0) & 3) << 7 | f]

    # ─── ports ──────────────────────────────────────────────────

    def lire_broche_externe(self, code: int) -> int:
        if code in self.niveaux_externes:
            return self.niveaux_externes[code]
        # pull-ups internes si RBPU/GPPU = 0 (OPTION_REG bit 7)
        if self.ram[self.adr["OPTION_REG"]] & 0x80:
            return 0
        if self.puce.famille == "12F":
            return (self.ram[self.adr["WPU"]] >> code) & 1   # pas sur GP3
        return 1 if code < 8 else 0

    # 877A : ADCON1<3:0> → canaux analogiques (fiche DS39582, tableau 11-1)
    PCFG_877A = {0b0000: {0, 1, 2, 3, 4, 5, 6, 7}, 0b0010: {0, 1, 2, 3, 4},
                 0b0100: {0, 1, 3}, 0b1110: {0}}

    def broche_analogique(self, code: int) -> bool:
        """Une broche analogique se lit toujours 0 en numérique."""
        p, a = self.puce, self.adr
        if p.famille == "12F":
            if "ANSEL" not in a:
                return False                      # 12F629 : aucun ADC
            ans = self.ram[a["ANSEL"]] & 0x0F
            return any(ans >> k & 1 and p.adc_canaux[k] == code
                       for k in p.adc_canaux)
        if p.adc:
            pcfg = self.ram[a["ADCON1"]] & 0x0F
            canaux = self.PCFG_877A.get(pcfg, set() if pcfg in (6, 7)
                                        else {0, 1, 2, 3, 4})
            return any(p.adc_canaux[k] == code for k in canaux)
        if p.comparateurs and "CMCON" in a:
            # 628A/648A : comparateurs actifs (CMCON<2:0> ≠ 111) → RA0-3
            return (self.ram[a["CMCON"]] & 7) != 7 and 8 <= code <= 11
        return False

    def lire_port(self, port: str) -> int:
        a = self.adr
        tris = self.ram[a[self.puce.reg_tris(port)]]
        verrou = self.ram[a[self.puce.reg_port(port)]]
        from .pic16_puces import PORTS_BASE
        base = PORTS_BASE[port]
        v = 0
        for bit in range(8):
            if tris >> bit & 1:
                if not self.broche_analogique(base + bit):
                    v |= self.lire_broche_externe(base + bit) << bit
            else:
                v |= (verrou >> bit & 1) << bit
        return v

    def niveau_sortie(self, code: int) -> Optional[int]:
        """Niveau d'une broche vue de l'extérieur (None si entrée)."""
        pb = self.puce.broche(code)
        if pb is None:
            return None
        port, bit = pb
        if self.ram[self.adr[self.puce.reg_tris(port)]] >> bit & 1:
            return None
        return self.ram[self.adr[self.puce.reg_port(port)]] >> bit & 1

    # ─── lecture / écriture de registres ────────────────────────

    def lire(self, adresse: int) -> int:
        if adresse not in self._lecture_speciale:
            return self.ram[adresse]
        nom = self.sfr.get(adresse)
        if nom and nom.startswith("PORT"):
            return self.lire_port(nom[4])
        if nom == "GPIO":
            return self.lire_port("GP")
        if nom == "RCREG":
            v = self.entree_serie.pop(0) if self.entree_serie else 0
            self._maj_rcif()
            return v
        return self.ram[adresse]

    def ecrire(self, adresse: int, valeur: int):
        valeur &= 0xFF
        if adresse not in self._ecriture_speciale:
            self.ram[adresse] = valeur
            return
        nom = self.sfr.get(adresse)
        if adresse == 2:                                   # PCL
            self.pc = (self.ram[0x0A] << 8) | valeur
            self.ram[2] = valeur
            return
        if nom == "STATUS":
            valeur = (self.ram[3] & 0x18) | (valeur & 0xE7)
        elif nom == "TMR0":
            self.prescaler = 0
            self.inhibe_tmr0 = 2
        elif nom == "EECON2":
            self.ee_seq = (self.ee_seq + [valeur])[-2:]
            return
        elif nom == "EECON1":
            self._eecon1(valeur)
            return
        elif nom == "TXREG":
            self._emettre(valeur)
            return
        elif nom == "ADCON0":
            ancien = self.ram[adresse]
            self.ram[adresse] = valeur
            go = 1 << self.puce.bit("ADCON0", "GO")
            if valeur & go and not ancien & go and valeur & 0x01:
                self.adc_fin = self.cycles + 20
            return
        elif nom == "TXSTA":
            self._txif_a_lever = True
        elif nom == "OPTION_REG":
            # pull-ups et front de RB0 : le niveau de RB0 peut changer
            self._broches_changees = True
        self.ram[adresse] = valeur

    # ─── périphériques ──────────────────────────────────────────

    def _eecon1(self, valeur):
        a = self.adr["EECON1"]
        ancien = self.ram[a]
        nouveau = (ancien & 0x03) | (valeur & ~0x03 & 0xFF)
        if valeur & 0x01:                                  # RD
            adr = self.ram[self.adr["EEADR"]] % len(self.eeprom)
            self.ram[self.adr["EEDATA"]] = self.eeprom[adr]
        if valeur & 0x02 and not ancien & 0x02:            # WR
            if valeur & 0x04 and self.ee_seq == [0x55, 0xAA]:
                nouveau |= 0x02
                self.ee_fin = self.cycles + int(self.fosc / 4 * 0.004)
            self.ee_seq = []
        self.ram[a] = nouveau & 0xFF

    def _debit_serie(self):
        spbrg = self.ram[self.adr["SPBRG"]]
        brgh = self.ram[self.adr["TXSTA"]] >> 2 & 1
        return self.fosc / ((16 if brgh else 64) * (spbrg + 1))

    def _emettre(self, octet):
        pir = self.adr["PIR1"]
        self.ram[pir] &= ~(1 << 4) & 0xFF                  # TXIF = 0
        self.tx_fin = self.cycles + max(1, int(10 * self.fosc / 4 /
                                               self._debit_serie()))
        self.sortie_serie(octet)

    def _maj_rcif(self):
        if "PIR1" in self.adr:
            pir = self.adr["PIR1"]
            if self.entree_serie:
                self.ram[pir] |= 1 << 5
            else:
                self.ram[pir] &= ~(1 << 5) & 0xFF

    def recevoir(self, donnees: bytes):
        """Octets tapés dans le terminal → RCREG."""
        self.entree_serie.extend(donnees)
        self._maj_rcif()

    def _periph(self, n):
        """Fait avancer les périphériques de n cycles."""
        a = self.adr
        debut = self.cycles
        self.cycles += n
        # Timer0 (horloge interne si T0CS = 0)
        opt = self.ram[a["OPTION_REG"]]
        if not opt & 0x20:
            d = 0
            if self.inhibe_tmr0:
                d = min(n, self.inhibe_tmr0)
                self.inhibe_tmr0 -= d
            n_t = n - d
            if n_t:
                div = 1 if opt & 0x08 else 2 << (opt & 7)
                avant = self.ram[1]
                ticks, self.prescaler = divmod(self.prescaler + n_t, div)
                if ticks:
                    total = avant + ticks
                    if total > 0xFF:
                        # cycle exact du débordement (pour la latence)
                        besoin = (256 - avant) * div - \
                            (self.prescaler + ticks * div - n_t)
                        self.cycle_t0if = debut + d + besoin
                        self.ram[0x0B] |= 1 << T0IF
                    self.ram[1] = total & 0xFF
        # événements en attente (EEPROM, UART, ADC) : rien d'autre à faire ?
        if self.ee_fin is None and self.tx_fin is None and \
                self.adc_fin is None and not self._txif_a_lever and \
                not self._broches_changees:
            return
        self._broches_changees = False
        if self.ee_fin is not None and self.cycles >= self.ee_fin:
            adr = self.ram[a["EEADR"]] % len(self.eeprom)
            self.eeprom[adr] = self.ram[a["EEDATA"]]
            self.ram[a["EECON1"]] &= ~0x02 & 0xFF
            self.ee_fin = None
        if self.tx_fin is not None and self.cycles >= self.tx_fin:
            self.ram[a["PIR1"]] |= 1 << 4
            self.tx_fin = None
        if self.adc_fin is not None and self.cycles >= self.adc_fin:
            adcon0 = self.ram[a["ADCON0"]]
            if self.puce.famille == "12F":
                canal = adcon0 >> 2 & 3
                droite = adcon0 & 0x80
            else:
                canal = adcon0 >> 3 & 7
                droite = self.ram[a["ADCON1"]] & 0x80
            v = max(0, min(1023, int(self.analogiques[canal])))
            if droite:                                     # justifié à droite
                self.ram[a["ADRESH"]], self.ram[a["ADRESL"]] = v >> 8, v & 255
            else:
                self.ram[a["ADRESH"]], self.ram[a["ADRESL"]] = \
                    v >> 2, (v & 3) << 6
            self.ram[a["ADCON0"]] &= ~(1 << self.puce.bit("ADCON0", "GO")) \
                & 0xFF
            self.adc_fin = None
        self._txif_a_lever = False
        if "TXSTA" in a and self.ram[a["TXSTA"]] & 0x20 and \
                self.tx_fin is None and not self.ram[a["PIR1"]] & 0x10:
            self.ram[a["PIR1"]] |= 1 << 4
        # RB0/INT ou GP2/INT : front selon INTEDG
        rb0 = self.lire_broche_externe(self.puce.broche_int)
        if rb0 != self.rb0_precedent:
            montant = bool(opt & 0x40)
            if rb0 == (1 if montant else 0):
                self.ram[0x0B] |= 1 << INTF
                self.cycle_intf = self.cycles
            self.rb0_precedent = rb0

    def _interruption(self) -> bool:
        ic = self.ram[0x0B]
        if not ic & (1 << GIE):
            return False
        demande = (ic & (1 << T0IE) and ic & (1 << T0IF)) or \
                  (ic & (1 << INTE) and ic & (1 << INTF))
        if not demande:
            return False
        leve = self.cycles
        if ic & (1 << T0IE) and ic & (1 << T0IF):
            leve = min(leve, self.cycle_t0if)
        if ic & (1 << INTE) and ic & (1 << INTF):
            leve = min(leve, self.cycle_intf)
        entree = max(self.cycles + 1, leve + 2)
        self._empiler(self.pc)
        self.pc = 4
        self.ram[0x0B] = ic & ~(1 << GIE)
        self._periph(entree - self.cycles)
        return True

    # ─── pile ───────────────────────────────────────────────────

    def _empiler(self, adresse):
        self.pile.append(adresse)
        if len(self.pile) > 8:
            self.pile.pop(0)                # pile circulaire du PIC
            self.debordement_pile = True

    def _depiler(self):
        if not self.pile:
            raise ErreurSimulation(f"RETURN sans CALL (PC={self.pc:#05x})")
        return self.pile.pop()

    # ═════════════════════════════════════════════════════════════
    # EXÉCUTION
    # ═════════════════════════════════════════════════════════════

    def _drapeaux(self, z=None, c=None, dc=None):
        st = self.ram[3]
        if z is not None:
            st = st | 4 if z else st & ~4
        if c is not None:
            st = st | 1 if c else st & ~1
        if dc is not None:
            st = st | 2 if dc else st & ~2
        self.ram[3] = st & 0xFF

    def pas(self) -> int:
        """Exécute une instruction ; renvoie le nombre de cycles."""
        if self._interruption():
            return 2
        mot = self.flash[self.pc % len(self.flash)]
        pc = self.pc
        self.pc = (self.pc + 1) & 0x1FFF
        cycles = 1
        haut = mot >> 12

        if haut == 0:                                      # octet / divers
            op, d, f = (mot >> 8) & 0x3F, (mot >> 7) & 1, mot & 0x7F
            if op == 0:
                if d:                                      # MOVWF
                    self.ecrire(self.adresse_f(f), self.w)
                    if f == 2:
                        cycles = 2
                elif mot == 0x0008:                        # RETURN
                    self.pc, cycles = self._depiler(), 2
                elif mot == 0x0009:                        # RETFIE
                    self.pc, cycles = self._depiler(), 2
                    self.ram[0x0B] |= 1 << GIE
                elif mot == 0x0063:                        # SLEEP
                    self.sommeil = True
                # NOP, CLRWDT : rien
            elif op == 1:                                  # CLRF / CLRW
                if d:
                    self.ecrire(self.adresse_f(f), 0)
                else:
                    self.w = 0
                self._drapeaux(z=True)
            else:
                cycles = self._octet(op, d, f)
        elif haut == 1:                                    # bits
            op, b, f = (mot >> 10) & 3, (mot >> 7) & 7, mot & 0x7F
            a = self.adresse_f(f)
            if op == 0:
                self.ecrire(a, self.lire(a) & ~(1 << b))
            elif op == 1:
                self.ecrire(a, self.lire(a) | (1 << b))
            else:
                bit = self.lire(a) >> b & 1
                if (op == 2 and not bit) or (op == 3 and bit):
                    self.pc = (self.pc + 1) & 0x1FFF
                    cycles = 2
        elif haut == 2:                                    # CALL / GOTO
            k = mot & 0x7FF
            cible = ((self.ram[0x0A] & 0x18) << 8) | k
            if mot & 0x0800:
                cycles = self._goto(pc, cible)
            else:
                self._empiler(self.pc)
                self.pc, cycles = cible, 2
        else:                                              # littéraux
            k = mot & 0xFF
            op = (mot >> 8) & 0x3F
            if op >> 2 == 0b1100:                          # MOVLW
                self.w = k
            elif op >> 2 == 0b1101:                        # RETLW
                self.w = k
                self.pc, cycles = self._depiler(), 2
            elif op == 0b111000:                           # IORLW
                self.w |= k
                self._drapeaux(z=self.w == 0)
            elif op == 0b111001:                           # ANDLW
                self.w &= k
                self._drapeaux(z=self.w == 0)
            elif op == 0b111010:                           # XORLW
                self.w ^= k
                self._drapeaux(z=self.w == 0)
            elif op >> 1 == 0b11110:                       # SUBLW : k - W
                r = k - self.w
                self._drapeaux(z=(r & 0xFF) == 0, c=r >= 0,
                               dc=(k & 0xF) >= (self.w & 0xF))
                self.w = r & 0xFF
            elif op >> 1 == 0b11111:                       # ADDLW
                r = k + self.w
                self._drapeaux(z=(r & 0xFF) == 0, c=r > 0xFF,
                               dc=(k & 0xF) + (self.w & 0xF) > 0xF)
                self.w = r & 0xFF
        self._periph(cycles)
        return cycles

    def _octet(self, op, d, f) -> int:
        a = self.adresse_f(f)
        v = self.lire(a)
        w = self.w
        cycles = 1
        z = c = dc = None
        if op == 0b000111:                                 # ADDWF
            r = v + w
            c, dc = r > 0xFF, (v & 0xF) + (w & 0xF) > 0xF
        elif op == 0b000010:                               # SUBWF : f - W
            r = v - w
            c, dc = r >= 0, (v & 0xF) >= (w & 0xF)
        elif op == 0b000101:
            r = v & w                                      # ANDWF
        elif op == 0b000100:
            r = v | w                                      # IORWF
        elif op == 0b000110:
            r = v ^ w                                      # XORWF
        elif op == 0b001000:
            r = v                                          # MOVF
        elif op == 0b001001:
            r = ~v                                         # COMF
        elif op == 0b000011:
            r = v - 1                                      # DECF
        elif op == 0b001010:
            r = v + 1                                      # INCF
        elif op in (0b001011, 0b001111):                   # DECFSZ, INCFSZ
            r = (v + (1 if op == 0b001111 else -1)) & 0xFF
            if r == 0:
                self.pc = (self.pc + 1) & 0x1FFF
                cycles = 2
            self._ranger(d, a, r)
            return cycles
        elif op == 0b001101:                               # RLF
            r = (v << 1) | (self.ram[3] & 1)
            c = v >> 7 & 1
            self._ranger(d, a, r & 0xFF)
            self._drapeaux(c=c)
            return cycles
        elif op == 0b001100:                               # RRF
            r = (v >> 1) | ((self.ram[3] & 1) << 7)
            c = v & 1
            self._ranger(d, a, r & 0xFF)
            self._drapeaux(c=c)
            return cycles
        elif op == 0b001110:                               # SWAPF
            self._ranger(d, a, ((v << 4) | (v >> 4)) & 0xFF)
            return cycles
        else:
            raise ErreurSimulation(f"instruction inconnue {op:#08b}")
        r &= 0xFF
        z = r == 0
        self._ranger(d, a, r)
        self._drapeaux(z=z, c=c, dc=dc)
        return cycles

    def _ranger(self, d, adresse, valeur):
        if d:
            self.ecrire(adresse, valeur)
        else:
            self.w = valeur

    # ─── accélération des boucles d'attente ────────────────────

    def _goto(self, pc, cible) -> int:
        """GOTO ; si c'est une boucle d'attente reconnue, avance le temps
        d'un bloc (jamais au-delà d'une interruption possible)."""
        self.pc = cible
        if cible == pc - 1:
            precedente = self.flash[cible]
            # DECFSZ f,F ; GOTO $-1  → 3 cycles par tour
            if (precedente >> 8) == 0b001011 and (precedente >> 7) & 1:
                self._accelerer_decfsz(precedente & 0x7F)
            # BTFSS/BTFSC reg,bit ; GOTO $-1 → attente d'un drapeau
            elif precedente >> 12 == 1 and (precedente >> 10) & 3 >= 2:
                self._accelerer_attente()
        return 2

    def _cycles_avant_interruption(self) -> float:
        """Cycles avant qu'une interruption ne puisse survenir."""
        ic = self.ram[0x0B]
        if not ic & (1 << GIE):
            return float("inf")
        limite = float("inf")
        if ic & (1 << T0IE):
            opt = self.ram[self.adr["OPTION_REG"]]
            if not opt & 0x20:
                div = 1 if opt & 0x08 else (2 << (opt & 7))
                reste = (256 - self.ram[1]) * div - self.prescaler
                limite = min(limite, max(0, reste - 4))
        if ic & (1 << INTE):
            limite = min(limite, 200)          # les boutons peuvent changer
        return limite

    def _accelerer_decfsz(self, f):
        a = self.adresse_f(f)
        v = self.ram[a]
        if v <= 1:
            return
        tours = v - 1                         # tours complets restants
        tours = int(min(tours, self._cycles_avant_interruption() // 3,
                        (self.limite - self.cycles) // 3))
        if tours <= 0:
            return
        self.ram[a] = v - tours
        self._periph(3 * tours)

    def _accelerer_attente(self):
        prochains = [x for x in (self.ee_fin, self.tx_fin, self.adc_fin)
                     if x is not None]
        if not prochains:
            return
        saut = min(prochains) - self.cycles - 3
        saut = min(saut, self._cycles_avant_interruption(),
                   self.limite - self.cycles)
        if saut > 3:
            self._periph(int(saut // 3) * 3)

    # ─── boucle ─────────────────────────────────────────────────

    def executer(self, cycles_max: int):
        """Exécute jusqu'à atteindre cycles_max (compteur absolu)."""
        self.limite = cycles_max
        while self.cycles < cycles_max:
            if self.sommeil:
                self._periph(cycles_max - self.cycles)
                break
            self.pas()

    # ─── lecture pratique pour les tests / l'interface ─────────

    def executer_jusqua(self, adresse: int, cycles_max: int = 10_000_000):
        """Exécute jusqu'à atteindre l'adresse (avant de l'exécuter)."""
        self.limite = cycles_max
        while self.pc != adresse and self.cycles < cycles_max:
            self.pas()
        return self.cycles

    def variable(self, symbole_adresse: int) -> int:
        return self.ram[self.canonique(symbole_adresse)]


def depuis_hex(nom_puce: str, texte_hex: str, fosc: int) -> PIC16:
    from .assembleur_pic16 import lire_hex
    return PIC16(nom_puce, lire_hex(texte_hex), fosc)
