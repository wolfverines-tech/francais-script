"""
Français'Script v8 — Backend ESP32 (MicroPython + LVGL)
=========================================================

Compile un programme Français'Script en MicroPython pour ESP32.
Supporte les variantes JC3248W535, DevKit v1, C3.
"""
from __future__ import annotations

from ..noyau.arbre import (
    Programme, DefinitionFonction, Instruction,
    Assignation, Si, TantQue, Pour, Retour, ExpressionInstruction,
    Expression, Nombre, Chaine, Booleen, Identifiant,
    OpBinaire, OpUnaire, AppelFonction, Liste, AccesIndex
)
from .backend_base import (BackendBase, ResultatCompilation,
                           variables_programme, declaration_globale,
                           litteral_texte)



# ═════════════════════════════════════════════════════════════════════
# RUNTIME MICROPYTHON (blocs inclus à la demande)
# ═════════════════════════════════════════════════════════════════════

# Broches par défaut des bus, selon la carte
BROCHES_BUS = {
    "ESP32-DevKit": dict(uart_id=2, uart_tx=17, uart_rx=16,
                         i2c_id=0, i2c_scl=22, i2c_sda=21,
                         spi_id=1, spi_sck=18, spi_mosi=23, spi_miso=19),
    "ESP32-C3": dict(uart_id=1, uart_tx=21, uart_rx=20,
                     i2c_id=0, i2c_scl=9, i2c_sda=8,
                     spi_id=1, spi_sck=4, spi_mosi=6, spi_miso=5),
    "defaut": dict(uart_id=1, uart_tx=17, uart_rx=18,
                   i2c_id=0, i2c_scl=9, i2c_sda=8,
                   spi_id=1, spi_sck=12, spi_mosi=11, spi_miso=13),
}
# Raspberry Pi Pico (toutes versions) : sur RP2, les broches imposent le bus
# UART0 GP0/GP1 · I2C0 SCL GP5 / SDA GP4 · SPI0 GP18/GP19/GP16
_PICO = dict(uart_id=0, uart_tx=0, uart_rx=1,
             i2c_id=0, i2c_scl=5, i2c_sda=4,
             spi_id=0, spi_sck=18, spi_mosi=19, spi_miso=16)
for _n in ("RP2040-Pico", "RP2040-PicoW", "RP2350-Pico2", "RP2350-Pico2W"):
    BROCHES_BUS[_n] = dict(_PICO)

# LED intégrée : GP25 (Pico, Pico 2) ; puce WiFi, nom "LED" (versions W)
LED_CARTE = {"RP2040-Pico": "25", "RP2350-Pico2": "25",
             "RP2040-PicoW": '"LED"', "RP2350-Pico2W": '"LED"',
             "ESP32-DevKit": "2"}
ADC_RP2 = (26, 27, 28)


# ═════════════════════════════════════════════════════════════════════
# VARIANTES RASPBERRY PI PICO (RP2040 / RP2350)
# ═════════════════════════════════════════════════════════════════════
# Même langage, mêmes plages de valeurs que l'ESP32 : un programme
# Français'Script garde ses seuils d'une carte à l'autre.

ADC_ESP32 = """def _fs_lire_adc(num):
    # 0 à 4095, pleine échelle ≈ 3,3 V (atténuation 11 dB)
    if num not in _adcs:
        from machine import ADC
        a = ADC(Pin(num))
        a.atten(ADC.ATTN_11DB)
        _adcs[num] = a
    return _adcs[num].read()
"""
ADC_RP2_CODE = """def _fs_lire_adc(num):
    # GP26, GP27, GP28 : 0 à 4095 (comme sur ESP32), 0 à 3,3 V
    if num not in _adcs:
        from machine import ADC
        _adcs[num] = ADC(Pin(num))
    return _adcs[num].read_u16() >> 4
"""
RUNTIME_RP2 = {
    "pwm": """# ─── PWM (RP2 : duty_u16) ───
_pwms = {{}}

def _fs_configurer_pwm(num, frequence=1000):
    from machine import PWM
    p = PWM(Pin(num))
    p.freq(int(frequence))
    p.duty_u16(0)
    _pwms[num] = p

def _fs_regler_pwm(num, pourcentage):
    # 0 à 100 %
    if num not in _pwms:
        _fs_configurer_pwm(num)
    p = max(0, min(100, pourcentage))
    _pwms[num].duty_u16(int(p * 65535 / 100))

""",
}

BLOCS_RUNTIME = [
    ("pwm", {"configurer_pwm", "regler_pwm"}),
    ("uart", {"UART_envoyer", "UART_lire"}),
    ("i2c", {"I2C_ecrire", "I2C_lire"}),
    ("spi", {"SPI_transfert"}),
    ("wifi", {"WiFi_connecter", "WiFi_deconnecter", "WiFi_adresse_ip"}),
    ("osc", {"OSC_destination", "OSC_envoyer", "OSC_recevoir"}),
    ("cable", {"recevoir_valeur", "lire_message"}),
    ("ble", {"BLE_scan"}),
    ("comptage", {"demarrer_comptage", "lire_comptage", "remettre_comptage",
                  "quand_front"}),
    ("sauvegarde", {"sauvegarder", "charger"}),
    ("ht1621", {"creer_afficheur_ht1621"}),
    ("tm1637", {"creer_afficheur_tm1637"}),
    ("aff_communs", {"afficher_nombre", "effacer_afficheur"}),
    ("lcd_i2c", {"creer_lcd_i2c", "lcd_ecrire", "lcd_effacer"}),
    ("microbit_extras", {"afficher_image", "led_matrice", "matrice_effacer",
                         "bouton_appuye", "accelero_x", "accelero_y",
                         "accelero_z", "geste", "temperature",
                         "jouer_note"}),
    ("ecran", {"creer_ecran", "creer_etiquette", "creer_bouton",
               "creer_bouton_tactile", "creer_slider", "creer_slider_tactile",
               "creer_switch", "creer_jauge", "creer_barre", "creer_voyant",
               "creer_carte", "lire_valeur", "changer_valeur",
               "changer_texte", "changer_couleur"}),
]

RUNTIME_ESP32 = {
"aff_communs": """# ─── Afficheurs à chiffres (HT1621, TM1637) : fonctions communes ───
def _fs_afficher_nombre(afficheur, valeur, decimales=-1):
    afficheur.nombre(valeur, decimales)

def _fs_effacer_afficheur(afficheur):
    afficheur.effacer()

""",
"comptage": """# ─── Impulsions et fronts (interruption sur broche) ───
_fs_compteurs = {{}}
_fs_irq_broches = {{}}

def _fs_demarrer_comptage(num, anti_rebond_ms=0):
    # Compte les fronts descendants (capteur vers GND, tirage interne).
    # anti_rebond_ms : ignore les fronts trop rapprochés (contact reed ≈ 5)
    p = Pin(num, Pin.IN, Pin.PULL_UP)
    _fs_compteurs[num] = 0
    dernier = [time.ticks_ms()]

    def _irq(broche):
        if anti_rebond_ms:
            t = time.ticks_ms()
            if time.ticks_diff(t, dernier[0]) < anti_rebond_ms:
                return
            dernier[0] = t
        _fs_compteurs[num] += 1
    p.irq(trigger=Pin.IRQ_FALLING, handler=_irq)
    _fs_irq_broches[num] = p

def _fs_lire_comptage(num):
    return _fs_compteurs.get(num, 0)

def _fs_remettre_comptage(num):
    _fs_compteurs[num] = 0

def _fs_quand_front(num, fonction, anti_rebond_ms=50):
    # Appelle fonction() à chaque appui (front descendant), anti-rebond 50 ms
    p = Pin(num, Pin.IN, Pin.PULL_UP)
    dernier = [time.ticks_ms()]

    def _irq(broche):
        t = time.ticks_ms()
        if time.ticks_diff(t, dernier[0]) < anti_rebond_ms:
            return
        dernier[0] = t
        try:
            fonction()
        except Exception as e:
            print("Erreur dans", getattr(fonction, "__name__", "?"), ":", e)
    p.irq(trigger=Pin.IRQ_FALLING, handler=_irq)
    _fs_irq_broches[num] = p

""",
"sauvegarde": """# ─── Sauvegarde (survit aux coupures de courant) ───
# Écriture dans un fichier temporaire puis renommage : une coupure pendant
# l'écriture laisse l'ancienne version intacte.
_FS_FICHIER = "fs_donnees.json"

def _fs_tout_charger():
    import json
    try:
        with open(_FS_FICHIER) as f:  # carte MicroPython
            return json.load(f)
    except (OSError, ValueError):
        return {{}}

def _fs_sauvegarder(nom, valeur):
    import json, os
    d = _fs_tout_charger()
    if d.get(nom) == valeur:
        return                      # rien à écrire : ménage la mémoire flash
    d[nom] = valeur
    with open(_FS_FICHIER + ".tmp", "w") as f:  # carte MicroPython
        json.dump(d, f)
    os.rename(_FS_FICHIER + ".tmp", _FS_FICHIER)

def _fs_charger(nom, defaut=0):
    return _fs_tout_charger().get(nom, defaut)

""",
"tm1637": """# ─── Afficheur LED 4 chiffres TM1637 (2 fils : CLK, DIO) ───
_FS_7SEG_TM = {{"0": 0x3F, "1": 0x06, "2": 0x5B, "3": 0x4F, "4": 0x66,
                "5": 0x6D, "6": 0x7D, "7": 0x07, "8": 0x7F, "9": 0x6F,
                "A": 0x77, "b": 0x7C, "C": 0x39, "d": 0x5E, "E": 0x79,
                "F": 0x71, "H": 0x76, "L": 0x38, "P": 0x73, "r": 0x50,
                "-": 0x40, " ": 0x00}}

class _FsTM1637:
    def __init__(self, clk, dio):
        self.clk = Pin(clk, Pin.OUT, value=1)
        self.dio = Pin(dio, Pin.OUT, value=1)
        self.luminosite = 7            # 0 (éteint) à 7 (max)
        self.effacer()

    def _start(self):
        self.dio.value(1); self.clk.value(1)
        self.dio.value(0)

    def _stop(self):
        self.dio.value(0); self.clk.value(0)
        self.clk.value(1); self.dio.value(1)

    def _octet(self, o):
        for _ in range(8):
            self.clk.value(0)
            self.dio.value(o & 1)
            self.clk.value(1)
            o >>= 1
        # ACK (ignoré)
        self.clk.value(0)
        self.dio.value(1)
        self.clk.value(1)

    def _cmd(self, cmd, donnees=()):
        self._start(); self._octet(cmd)
        for d in donnees:
            self._octet(d)
        self._stop()

    def effacer(self):
        self._cmd(0x40)                                     # mode écriture auto
        self._cmd(0xC0, (0, 0, 0, 0))                       # 4 zéros à l'écran
        self._cmd(0x88 | (self.luminosite & 7))             # affichage ON

    def nombre(self, valeur, decimales=-1):
        if decimales < 0:
            decimales = 2 if isinstance(valeur, float) else 0
        decimales = max(0, min(3, int(decimales)))
        if decimales:
            texte = ("%." + str(decimales) + "f") % valeur
            texte = texte.replace(".", "")
        else:
            texte = str(int(round(valeur)))
        if len(texte) > 4:
            texte, decimales = " Err", 0
        texte = " " * (4 - len(texte)) + texte
        octets = [_FS_7SEG_TM.get(c, 0) for c in texte]
        if decimales:
            octets[3 - decimales] |= 0x80                   # point décimal
        self._cmd(0x40)
        self._cmd(0xC0, tuple(octets))
        self._cmd(0x88 | (self.luminosite & 7))

    def texte(self, t):
        t = (str(t) + "    ")[:4]
        octets = [_FS_7SEG_TM.get(c, _FS_7SEG_TM.get(c.upper(), 0))
                  for c in t]
        self._cmd(0x40)
        self._cmd(0xC0, tuple(octets))
        self._cmd(0x88 | (self.luminosite & 7))

def _fs_creer_afficheur_tm1637(clk, dio):
    a = _FsTM1637(clk, dio)
    try:
        _fs_espion_afficheur(a, "tm1637", clk, dio)   # simulateur seulement
    except NameError:
        pass
    return a

def _fs_afficher_texte(afficheur, texte):
    afficheur.texte(texte)

""",

"lcd_i2c": """# ─── LCD alphanumérique via PCF8574 (I2C, HD44780) ───
# Modules « I2C LCD 1602 » (16×2) et « I2C LCD 2004 » (20×4).
# Le PCF8574 pilote les 4 bits de données + RS/EN/RW/BL.

class _FsLcdI2c:
    def __init__(self, adresse, colonnes=16, lignes=2, canal=0):
        from machine import I2C
        self.i2c = I2C(canal)
        self.addr = adresse
        self.cols = int(colonnes)
        self.lignes = int(lignes)
        self.retro = 0x08                       # rétroéclairage allumé
        time.sleep_ms(50)
        # séquence d'initialisation HD44780 en mode 4 bits
        for cmd, dl in ((0x33, 5), (0x32, 1), (0x28, 1),
                        (0x0C, 1), (0x01, 2), (0x06, 1)):
            self._envoyer(cmd, mode=0)
            time.sleep_ms(dl)

    def _pulse(self, octet):
        self.i2c.writeto(self.addr, bytes([octet | 0x04]))  # EN=1
        time.sleep_us(500)
        self.i2c.writeto(self.addr, bytes([octet & ~0x04])) # EN=0
        time.sleep_us(100)

    def _envoyer(self, octet, mode):
        haut = (octet & 0xF0) | mode | self.retro
        bas = ((octet << 4) & 0xF0) | mode | self.retro
        self.i2c.writeto(self.addr, bytes([haut]))
        self._pulse(haut)
        self.i2c.writeto(self.addr, bytes([bas]))
        self._pulse(bas)

    def effacer(self):
        self._envoyer(0x01, 0); time.sleep_ms(2)

    def curseur(self, ligne, colonne):
        offsets = (0x00, 0x40, 0x14, 0x54)
        self._envoyer(0x80 | (offsets[ligne] + colonne), 0)

    def ecrire(self, ligne, colonne, texte):
        self.curseur(int(ligne), int(colonne))
        for c in str(texte):
            self._envoyer(ord(c) & 0xFF, 0x01)

def _fs_creer_lcd_i2c(adresse=0x27, colonnes=16, lignes=2):
    a = _FsLcdI2c(adresse, colonnes, lignes)
    try:
        _fs_espion_afficheur(a, "lcd", adresse, 0)    # simulateur seulement
    except NameError:
        pass
    return a

def _fs_lcd_ecrire(afficheur, ligne, colonne, texte):
    afficheur.ecrire(ligne, colonne, texte)

def _fs_lcd_effacer(afficheur):
    afficheur.effacer()

""",

"ht1621": """# ─── Afficheurs LCD 6 chiffres HT1621 (modules PDC-6X1) ───
# Segments, ordre et protocole recoupés sur deux pilotes publics
# (valerionew/ht1621-7-seg, chicory-ru/PDC-6X1_HT1621).
_FS_7SEG = {{"0": 0x7D, "1": 0x60, "2": 0x3E, "3": 0x7A, "4": 0x63,
            "5": 0x5B, "6": 0x5F, "7": 0x70, "8": 0x7F, "9": 0x7B,
            "-": 0x02, " ": 0x00, "E": 0x1F, "r": 0x06}}

class _FsHT1621:
    def __init__(self, cs, wr, data):
        self.cs = Pin(cs, Pin.OUT, value=1)
        self.wr = Pin(wr, Pin.OUT, value=1)
        self.data = Pin(data, Pin.OUT, value=0)
        try:
            _fs_espion_ht1621(self)     # seulement dans le simulateur (F6)
        except NameError:
            pass
        # BIAS 1/3 4 COM, RC 256 kHz, SYS DIS, WDT DIS, SYS EN, LCD ON
        for c in (0x52, 0x30, 0x00, 0x0A, 0x02, 0x06):
            self._trame((0b1000 << 8) | c, 12)
        self.effacer()

    def _trame(self, valeur, n):
        self.cs.value(0)
        for i in range(n - 1, -1, -1):
            self.wr.value(0)
            self.data.value((valeur >> i) & 1)
            self.wr.value(1)
        self.cs.value(1)

    def _ecrire(self, adresse, octet):
        # 101 + adresse (6 bits) + 8 bits (deux cases de 4 bits)
        self._trame((0b101 << 14) | (adresse << 8) | octet, 17)

    def effacer(self):
        for a in range(0, 12, 2):
            self._ecrire(a, 0)

    def nombre(self, valeur, decimales=-1):
        if decimales < 0:
            decimales = 2 if isinstance(valeur, float) else 0
        decimales = max(0, min(3, int(decimales)))
        if decimales:
            texte = ("%." + str(decimales) + "f") % valeur
            texte = texte.replace(".", "")
        else:
            texte = str(int(round(valeur)))
        if len(texte) > 6:
            texte, decimales = "   Err", 0
        texte = " " * (6 - len(texte)) + texte
        octets = [_FS_7SEG.get(c, 0) for c in texte]
        if decimales and texte[6 - decimales - 1] == " ":
            octets[6 - decimales - 1] = _FS_7SEG["0"]   # 0.50 et non .50
        if decimales:
            octets[6 - decimales] |= 0x80               # point décimal
        for i, o in enumerate(octets):                  # gauche → adresse 10
            self._ecrire((5 - i) * 2, o)

""",

"ecran": """# ─── Écran tactile JC3248W535 (LVGL 9, 320 x 480) ───
# lv_config (dans /lib) initialise l'écran QSPI et le tactile I2C.
import lvgl as lv
import lv_config
import task_handler

_fs_th = task_handler.TaskHandler()
_fs_scr = lv.screen_active()
_fs_scr.remove_flag(lv.obj.FLAG.SCROLLABLE)
_fs_sombre = False
_fs_types = {{}}      # id(widget) → (genre, étiquette interne)

def _fs_hex(c):
    if isinstance(c, str):
        return int(c.replace("#", ""), 16)
    return int(c)

def _fs_couleur(c):
    return lv.color_hex(_fs_hex(c))

def _fs_couleur_texte():
    return lv.color_hex(0xFFFFFF if _fs_sombre else 0x212121)

def _fs_police(taille):
    # Le firmware ne contient que Montserrat 12, 14 et 16
    if taille <= 12:
        return lv.font_montserrat_12
    if taille <= 14:
        return lv.font_montserrat_14
    return lv.font_montserrat_16

def _fs_rappel(action):
    def cb(e):
        try:
            action()
        except Exception as ex:
            print("Erreur dans", getattr(action, "__name__", "action"), ":", ex)
    return cb

def _fs_noter(w, genre, etiquette=None):
    _fs_types[id(w)] = (genre, etiquette)
    return w

def _fs_ecran(couleur="#101018", orientation="portrait"):
    global _fs_sombre
    v = _fs_hex(couleur)
    _fs_sombre = ((v >> 16) & 255) * 299 + ((v >> 8) & 255) * 587 + (v & 255) * 114 < 128000
    _fs_scr.set_style_bg_color(lv.color_hex(v), 0)
    _fs_scr.set_style_bg_opa(255, 0)
    # orientation : "portrait" (défaut) ou "paysage"
    try:
        disp = lv.display_get_default()
        if str(orientation).lower() == "paysage":
            disp.set_rotation(lv.DISPLAY_ROTATION._90)
        else:
            disp.set_rotation(lv.DISPLAY_ROTATION._0)
    except Exception:
        pass

def _fs_etiquette(texte="", x=10, y=10, taille=14):
    l = lv.label(_fs_scr)
    l.set_text(str(texte))
    l.set_pos(int(x), int(y))
    l.set_style_text_color(_fs_couleur_texte(), 0)
    l.set_style_text_font(_fs_police(taille), 0)
    return _fs_noter(l, "etiquette", l)

def _fs_bouton(texte="OK", action=None, x=10, y=10, largeur=0, hauteur=48):
    b = lv.button(_fs_scr)
    b.set_pos(int(x), int(y))
    b.set_size(int(largeur) or max(90, len(str(texte)) * 10 + 36), int(hauteur))
    l = lv.label(b)
    l.set_text(str(texte))
    l.set_style_text_font(lv.font_montserrat_16, 0)
    l.center()
    if action:
        b.add_event_cb(_fs_rappel(action), lv.EVENT.CLICKED, None)
    return _fs_noter(b, "bouton", l)

def _fs_slider(mini=0, maxi=100, valeur=50, x=20, y=20, largeur=200, action=None):
    s = lv.slider(_fs_scr)
    s.set_range(int(mini), int(maxi))
    s.set_value(int(valeur), lv.ANIM.OFF)
    s.set_pos(int(x), int(y))
    s.set_size(int(largeur), 14)
    if action:
        s.add_event_cb(_fs_rappel(action), lv.EVENT.VALUE_CHANGED, None)
    return _fs_noter(s, "slider")

def _fs_switch(etat=False, x=20, y=20, action=None):
    w = lv.switch(_fs_scr)
    w.set_pos(int(x), int(y))
    w.set_size(64, 34)
    if etat:
        w.add_state(lv.STATE.CHECKED)
    if action:
        w.add_event_cb(_fs_rappel(action), lv.EVENT.VALUE_CHANGED, None)
    return _fs_noter(w, "switch")

def _fs_jauge(mini=0, maxi=100, valeur=0, x=20, y=20, taille=140):
    a = lv.arc(_fs_scr)
    a.set_size(int(taille), int(taille))
    a.set_pos(int(x), int(y))
    a.set_rotation(135)
    a.set_bg_angles(0, 270)
    a.set_range(int(mini), int(maxi))
    a.set_value(int(valeur))
    a.remove_flag(lv.obj.FLAG.CLICKABLE)
    a.set_style_bg_opa(0, lv.PART.KNOB)    # jauge : pas de curseur
    l = lv.label(a)
    l.set_text(str(int(valeur)))
    l.set_style_text_color(_fs_couleur_texte(), 0)
    l.set_style_text_font(lv.font_montserrat_16, 0)
    l.center()
    return _fs_noter(a, "jauge", l)

def _fs_barre(mini=0, maxi=100, valeur=0, x=20, y=20, largeur=200):
    b = lv.bar(_fs_scr)
    b.set_size(int(largeur), 16)
    b.set_pos(int(x), int(y))
    b.set_range(int(mini), int(maxi))
    b.set_value(int(valeur), lv.ANIM.OFF)
    return _fs_noter(b, "barre")

def _fs_voyant(couleur="#ff3030", x=20, y=20, allume=True):
    d = lv.led(_fs_scr)
    d.set_size(28, 28)
    d.set_pos(int(x), int(y))
    d.set_color(_fs_couleur(couleur))
    if allume:
        d.on()
    else:
        d.off()
    _fs_noter(d, "voyant")
    _fs_types[id(d)] = ("voyant", bool(allume))
    return d

def _fs_carte(x=10, y=10, largeur=300, hauteur=120, couleur="#24243a"):
    c = lv.obj(_fs_scr)
    c.set_pos(int(x), int(y))
    c.set_size(int(largeur), int(hauteur))
    c.set_style_bg_color(_fs_couleur(couleur), 0)
    c.set_style_border_width(0, 0)
    c.set_style_radius(14, 0)
    c.remove_flag(lv.obj.FLAG.SCROLLABLE)
    c.remove_flag(lv.obj.FLAG.CLICKABLE)
    return _fs_noter(c, "carte")

def _fs_lire_valeur(w):
    genre, info = _fs_types.get(id(w), ("?", None))
    if genre in ("slider", "jauge", "barre"):
        return w.get_value()
    if genre == "switch":
        return w.has_state(lv.STATE.CHECKED)
    if genre in ("etiquette", "bouton"):
        return info.get_text()
    if genre == "voyant":
        return info
    return None

def _fs_changer_valeur(w, v):
    genre, info = _fs_types.get(id(w), ("?", None))
    if genre in ("slider", "barre"):
        w.set_value(int(v), lv.ANIM.OFF)
    elif genre == "jauge":
        w.set_value(int(v))
        info.set_text(str(int(v)))
    elif genre == "switch":
        if v:
            w.add_state(lv.STATE.CHECKED)
        else:
            w.remove_state(lv.STATE.CHECKED)
    elif genre == "voyant":
        if v:
            w.on()
        else:
            w.off()
        _fs_types[id(w)] = ("voyant", bool(v))
    elif genre in ("etiquette", "bouton"):
        info.set_text(str(v))

def _fs_changer_texte(w, texte):
    genre, info = _fs_types.get(id(w), ("?", None))
    if genre in ("etiquette", "bouton", "jauge"):
        info.set_text(str(texte))

def _fs_changer_couleur(w, couleur):
    genre, info = _fs_types.get(id(w), ("?", None))
    if genre == "voyant":
        w.set_color(_fs_couleur(couleur))
    elif genre in ("etiquette",):
        w.set_style_text_color(_fs_couleur(couleur), 0)
    else:
        w.set_style_bg_color(_fs_couleur(couleur), 0)

""",

"microbit_extras": """# ─── micro:bit : matrice LED, boutons, accéléromètre ───
# On enveloppe l\'API microbit (from microbit import *, déjà dans le
# prélude) dans des noms français adaptés à Français\'Script.

# Images pré-fabriquées : nom → attribut de la classe Image
_FS_IMG = {{
    "coeur": Image.HEART, "coeur_petit": Image.HEART_SMALL,
    "content": Image.HAPPY, "sourire": Image.HAPPY,
    "triste": Image.SAD, "surpris": Image.SURPRISED,
    "yeux": Image.SILLY, "confus": Image.CONFUSED,
    "oui": Image.YES, "non": Image.NO,
    "coche": Image.YES, "croix": Image.NO,
    "fleche_haut": Image.ARROW_N, "fleche_bas": Image.ARROW_S,
    "fleche_gauche": Image.ARROW_W, "fleche_droite": Image.ARROW_E,
    "canard": Image.DUCK, "maison": Image.HOUSE,
    "tortue": Image.TORTOISE, "papillon": Image.BUTTERFLY,
    "musique": Image.MUSIC_QUAVER, "cle": Image.MUSIC_QUAVER,
    "diamant": Image.DIAMOND, "carreau": Image.DIAMOND_SMALL,
    "carre": Image.SQUARE, "carre_petit": Image.SQUARE_SMALL,
    "triangle": Image.TRIANGLE, "cible": Image.TARGET,
    "verre": Image.GLASSES, "escargot": Image.SNAKE,
    "silence": Image.SILENT, "endormi": Image.ASLEEP,
    "eveille": Image.AWAKE, "faim": Image.HAPPY,
}}

def _fs_afficher_image(nom):
    im = _FS_IMG.get(str(nom).lower())
    if im is None:
        display.show(str(nom))          # texte de secours
    else:
        display.show(im)

def _fs_led_matrice(x, y, luminosite=9):
    # x, y de 0 à 4 ; luminosité de 0 (éteint) à 9 (max)
    display.set_pixel(int(x), int(y), int(luminosite))

def _fs_matrice_effacer():
    display.clear()

def _fs_bouton_appuye(nom):
    n = str(nom).upper()
    if n == "A":
        return button_a.is_pressed()
    if n == "B":
        return button_b.is_pressed()
    return False

def _fs_accelero_x():
    return accelerometer.get_x()

def _fs_accelero_y():
    return accelerometer.get_y()

def _fs_accelero_z():
    return accelerometer.get_z()

def _fs_geste(nom):
    # gestes possibles : \"up\", \"down\", \"left\", \"right\", \"face up\",
    # \"face down\", \"freefall\", \"3g\", \"6g\", \"8g\", \"shake\"
    return accelerometer.is_gesture(str(nom))

def _fs_temperature():
    # v1/v2 : capteur intégré au CPU
    return temperature()

def _fs_jouer_note(frequence, duree_ms=200):
    # v2 uniquement : haut-parleur intégré ; sur v1 ce sera silencieux
    try:
        import music
        music.pitch(int(frequence), int(duree_ms))
    except Exception:
        pass

""",

"base": """import time
import machine
from machine import Pin

# Constantes système
SORTIE = Pin.OUT
ENTREE = Pin.IN
vrai = True
faux = False

# ─── Helpers Français'Script ───

_pins = {}

def _fs_attendre(ms):
    time.sleep_ms(int(ms))

def _fs_nouvelle_broche(num, mode):
    # Une entrée reçoit son tirage interne vers le +3,3 V : un bouton
    # câblé vers la masse lit 1 relâché, 0 appuyé (jamais « en l'air »).
    if mode == Pin.IN:
        try:
            return Pin(num, Pin.IN, Pin.PULL_UP)
        except Exception:          # broche sans tirage (ESP32 : 34 à 39)
            pass
    return Pin(num, mode)

def _fs_configurer_pin(num, mode):
    _pins[num] = _fs_nouvelle_broche(num, mode)

def _fs_pin(num, mode):
    # Une broche utilisée sans configurer_pin() est configurée
    # automatiquement : sinon la LED resterait éteinte sans explication.
    if num not in _pins:
        _pins[num] = _fs_nouvelle_broche(num, mode)
    return _pins[num]

def _fs_allumer_pin(num):
    _fs_pin(num, Pin.OUT).value(1)

def _fs_eteindre_pin(num):
    _fs_pin(num, Pin.OUT).value(0)

def _fs_basculer_pin(num):
    p = _fs_pin(num, Pin.OUT)
    p.value(0 if p.value() else 1)

def _fs_lire_pin(num):
    return _fs_pin(num, Pin.IN).value()

_adcs = {}

def _fs_plus(a, b):
    # texte + nombre (variables) : le nombre est écrit en texte
    if isinstance(a, str) or isinstance(b, str):
        return str(a) + str(b)
    return a + b

def _fs_carre(x):
    return x * x

def _fs_racine(x):
    import math
    return math.sqrt(x)

def _fs_puissance(x, n):
    return x ** n

def _fs_aleatoire(mini=0, maxi=100):
    import random
    return random.randint(int(mini), int(maxi))

def _fs_lire_adc(num):
    # 0 à 4095, pleine échelle ≈ 3,3 V (atténuation 11 dB)
    if num not in _adcs:
        from machine import ADC
        a = ADC(Pin(num))
        a.atten(ADC.ATTN_11DB)
        _adcs[num] = a
    return _adcs[num].read()

""",

"pwm": """# ─── PWM ───
_pwms = {{}}

def _fs_configurer_pwm(num, frequence=1000):
    from machine import PWM
    _pwms[num] = PWM(Pin(num), freq=int(frequence), duty=0)

def _fs_regler_pwm(num, pourcentage):
    # 0 à 100 %
    if num not in _pwms:
        _fs_configurer_pwm(num)
    p = max(0, min(100, pourcentage))
    _pwms[num].duty(int(p * 1023 / 100))

""",

"uart": """# ─── UART (TX={uart_tx}, RX={uart_rx}, 9600 bauds) ───
_uart = None

def _fs_uart():
    global _uart
    if _uart is None:
        from machine import UART
        _uart = UART({uart_id}, baudrate=9600, tx={uart_tx}, rx={uart_rx})
    return _uart

def _fs_uart_envoyer(texte):
    _fs_uart().write(str(texte))

def _fs_uart_lire():
    d = _fs_uart().read()
    return d.decode() if d else ""

""",

"i2c": """# ─── I2C (SCL={i2c_scl}, SDA={i2c_sda}) ───
_i2c = None

def _fs_i2c():
    global _i2c
    if _i2c is None:
        from machine import I2C
        _i2c = I2C({i2c_id}, scl=Pin({i2c_scl}), sda=Pin({i2c_sda}),
                   freq=100000)
    return _i2c

def _fs_i2c_ecrire(adresse, octets):
    if isinstance(octets, int):
        octets = [octets]
    _fs_i2c().writeto(adresse, bytes(octets))

def _fs_i2c_lire(adresse, nombre=1):
    return list(_fs_i2c().readfrom(adresse, int(nombre)))

""",

"spi": """# ─── SPI (SCK={spi_sck}, MOSI={spi_mosi}, MISO={spi_miso}) ───
_spi = None

def _fs_spi_transfert(octets):
    global _spi
    if _spi is None:
        from machine import SPI
        _spi = SPI({spi_id}, baudrate=1000000, sck=Pin({spi_sck}),
                   mosi=Pin({spi_mosi}), miso=Pin({spi_miso}))
    if isinstance(octets, int):
        octets = [octets]
    tampon = bytearray(octets)
    _spi.write_readinto(bytes(tampon), tampon)
    return list(tampon)

""",

"wifi": """# ─── WiFi ───
_wifi = None

def _fs_wifi_connecter(ssid, mot_de_passe, delai_s=20):
    global _wifi
    import network
    _wifi = network.WLAN(network.STA_IF)
    _wifi.active(True)
    if not _wifi.isconnected():
        _wifi.connect(ssid, mot_de_passe)
        debut = time.ticks_ms()
        while not _wifi.isconnected():
            if time.ticks_diff(time.ticks_ms(), debut) > delai_s * 1000:
                print("WiFi : échec de connexion à", ssid,
                      "(nom ou mot de passe ?)")
                return False
            time.sleep_ms(250)
    print("WiFi connecté :", _wifi.ifconfig()[0])
    return True

def _fs_wifi_deconnecter():
    if _wifi:
        _wifi.disconnect()
        _wifi.active(False)

def _fs_wifi_ip():
    if _wifi and _wifi.isconnected():
        return _wifi.ifconfig()[0]
    return ""

""",

"cable": """# ─── Messages reçus par le câble USB (lignes « NOM=valeur ») ───
try:
    import _fs_entree as _fs_e              # simulateur de l'atelier
    def _fs_dispo():
        return _fs_e.lire()
except ImportError:
    import sys as _fs_sys
    try:
        import select as _fs_select         # ESP32, Pico
        _fs_poll = _fs_select.poll()
        _fs_poll.register(_fs_sys.stdin, _fs_select.POLLIN)
        def _fs_dispo():
            t = ""
            while len(t) < 200 and _fs_poll.poll(0):
                c = _fs_sys.stdin.read(1)
                if not c:
                    break
                t += c
            return t
    except Exception:                        # micro:bit (pas de « select »)
        from microbit import uart as _fs_uart
        def _fs_dispo():
            d = _fs_uart.read() if _fs_uart.any() else None
            return str(d, "utf-8") if d else ""

_fs_valeurs_recues = {{}}
_fs_messages = []
_fs_tampon_cable = ""

def _fs_traiter_cable():
    global _fs_tampon_cable
    t = _fs_dispo()
    if not t:
        return
    _fs_tampon_cable += t.replace("\\r", "\\n")
    while "\\n" in _fs_tampon_cable:
        ligne, _fs_tampon_cable = _fs_tampon_cable.split("\\n", 1)
        ligne = ligne.strip()
        if not ligne:
            continue
        _fs_messages.append(ligne)
        if len(_fs_messages) > 20:
            _fs_messages.pop(0)
        if "=" in ligne:
            nom, v = ligne.split("=", 1)
            v = v.strip()
            try:
                v = int(v)
            except ValueError:
                try:
                    v = float(v.replace(",", "."))
                except ValueError:
                    pass
            _fs_valeurs_recues[nom.strip().upper()] = v

def _fs_recevoir_valeur(nom, defaut=0):
    _fs_traiter_cable()
    return _fs_valeurs_recues.get(str(nom).strip().upper(), defaut)

def _fs_lire_message():
    _fs_traiter_cable()
    return _fs_messages.pop(0) if _fs_messages else ""

""",
"osc": """# ─── OSC (Open Sound Control, UDP) ───
import socket
import struct

_osc_dest = None
_osc_sock = None
_osc_ecoute = None
_osc_averti = False

def _fs_osc_chaine(t):
    b = t.encode() + b"\\x00"
    return b + b"\\x00" * (-len(b) % 4)

def _fs_osc_destination(ip, port=8000):
    global _osc_dest, _osc_sock
    _osc_dest = socket.getaddrinfo(ip, int(port))[0][-1]
    if _osc_sock is None:
        _osc_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

def _fs_osc_envoyer(adresse, *valeurs):
    global _osc_averti
    if _osc_dest is None:
        if not _osc_averti:
            print("OSC : appelle d'abord OSC_destination(ip, port)")
            _osc_averti = True
        return
    types, args = ",", b""
    for v in valeurs:
        if isinstance(v, bool):
            types += "T" if v else "F"
        elif isinstance(v, int):
            types += "i"
            args += struct.pack(">i", v)
        elif isinstance(v, float):
            types += "f"
            args += struct.pack(">f", v)
        else:
            types += "s"
            args += _fs_osc_chaine(str(v))
    paquet = _fs_osc_chaine(adresse) + _fs_osc_chaine(types) + args
    try:
        _osc_sock.sendto(paquet, _osc_dest)
    except OSError as e:
        print("OSC : envoi impossible", e)

def _fs_osc_recevoir(port=9000):
    # Non bloquant : [adresse, valeur1, …] ou [] si rien n'est arrivé
    global _osc_ecoute
    if _osc_ecoute is None:
        _osc_ecoute = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        _osc_ecoute.bind(socket.getaddrinfo("0.0.0.0", int(port))[0][-1])
        _osc_ecoute.setblocking(False)
    try:
        d = _osc_ecoute.recv(1024)
    except OSError:
        return []
    def lire_chaine(i):
        fin = d.index(b"\\x00", i)
        return d[i:fin].decode(), (fin + 4) & ~3
    try:
        adresse, i = lire_chaine(0)
        types, i = lire_chaine(i)
        resultat = [adresse]
        for t in types[1:]:
            if t == "i":
                resultat.append(struct.unpack(">i", d[i:i + 4])[0]); i += 4
            elif t == "f":
                resultat.append(struct.unpack(">f", d[i:i + 4])[0]); i += 4
            elif t == "s":
                v, i = lire_chaine(i); resultat.append(v)
            elif t in "TF":
                resultat.append(t == "T")
        return resultat
    except (ValueError, IndexError):
        return []

""",

"ble": """# ─── Bluetooth LE ───
def _fs_ble_scan(duree_ms=3000):
    # Adresses des appareils BLE visibles (liste de textes)
    import bluetooth
    trouves = []
    def irq(evenement, donnees):
        if evenement == 5:  # _IRQ_SCAN_RESULT
            adr = ":".join("%02X" % b for b in bytes(donnees[1]))
            if adr not in trouves:
                trouves.append(adr)
    ble = bluetooth.BLE()
    ble.active(True)
    ble.irq(irq)
    ble.gap_scan(int(duree_ms), 30000, 30000)
    time.sleep_ms(int(duree_ms) + 200)
    ble.active(False)
    return trouves

""",
}

class BackendESP32(BackendBase):
    """
    Backend qui compile Français'Script → MicroPython (ESP32).

    Support des variantes :
    - ESP32-JC3248W535 : avec écran tactile LVGL
    - ESP32-DevKit : sans écran (headless), WiFi/OSC
    - ESP32-C3 : SuperMini RISC-V
    """

    nom = "ESP32"

    @property
    def nom(self):
        return "MicroPython Pico" if self.cible.famille.value == "rp2" \
            else "ESP32 MicroPython"
    extension_sortie = ".py"

    FONCTIONS_MAP = {
        # Base
        "afficher": "print",
        "attendre": "_fs_attendre",
        "carre": "_fs_carre",
        "racine": "_fs_racine",
        "puissance": "_fs_puissance",
        "aleatoire": "_fs_aleatoire",
        # GPIO
        "configurer_pin": "_fs_configurer_pin",
        "allumer_pin": "_fs_allumer_pin",
        "eteindre_pin": "_fs_eteindre_pin",
        "lire_pin": "_fs_lire_pin",
        "basculer_pin": "_fs_basculer_pin",
        # ADC / PWM
        "lire_adc": "_fs_lire_adc",
        "configurer_pwm": "_fs_configurer_pwm",
        "regler_pwm": "_fs_regler_pwm",
        # Bus
        "UART_envoyer": "_fs_uart_envoyer",
        "UART_lire": "_fs_uart_lire",
        "I2C_ecrire": "_fs_i2c_ecrire",
        "I2C_lire": "_fs_i2c_lire",
        "SPI_transfert": "_fs_spi_transfert",
        # WiFi
        "WiFi_connecter": "_fs_wifi_connecter",
        "WiFi_deconnecter": "_fs_wifi_deconnecter",
        "WiFi_adresse_ip": "_fs_wifi_ip",
        # OSC
        "OSC_destination": "_fs_osc_destination",
        "OSC_envoyer": "_fs_osc_envoyer",
        "OSC_recevoir": "_fs_osc_recevoir",
        # messages reçus par le câble USB
        "recevoir_valeur": "_fs_recevoir_valeur",
        "lire_message": "_fs_lire_message",
        # Bluetooth
        "BLE_scan": "_fs_ble_scan",
        # Comptage d'impulsions, fronts, sauvegarde, afficheurs HT1621
        "demarrer_comptage": "_fs_demarrer_comptage",
        "lire_comptage": "_fs_lire_comptage",
        "remettre_comptage": "_fs_remettre_comptage",
        "quand_front": "_fs_quand_front",
        "sauvegarder": "_fs_sauvegarder",
        "charger": "_fs_charger",
        "creer_afficheur_ht1621": "_FsHT1621",
        "creer_afficheur_tm1637": "_fs_creer_afficheur_tm1637",
        "afficher_nombre": "_fs_afficher_nombre",
        "afficher_texte": "_fs_afficher_texte",
        "creer_lcd_i2c": "_fs_creer_lcd_i2c",
        "lcd_ecrire": "_fs_lcd_ecrire",
        "lcd_effacer": "_fs_lcd_effacer",
        "afficher_image": "_fs_afficher_image",
        "led_matrice": "_fs_led_matrice",
        "matrice_effacer": "_fs_matrice_effacer",
        "bouton_appuye": "_fs_bouton_appuye",
        "accelero_x": "_fs_accelero_x",
        "accelero_y": "_fs_accelero_y",
        "accelero_z": "_fs_accelero_z",
        "geste": "_fs_geste",
        "temperature": "_fs_temperature",
        "jouer_note": "_fs_jouer_note",
        "effacer_afficheur": "_fs_effacer_afficheur",
        # Écran tactile (LVGL 9) — mêmes noms que sur PC
        "creer_ecran": "_fs_ecran",
        "creer_etiquette": "_fs_etiquette",
        "creer_bouton": "_fs_bouton",
        "creer_bouton_tactile": "_fs_bouton",
        "creer_slider": "_fs_slider",
        "creer_slider_tactile": "_fs_slider",
        "creer_switch": "_fs_switch",
        "creer_jauge": "_fs_jauge",
        "creer_barre": "_fs_barre",
        "creer_voyant": "_fs_voyant",
        "creer_carte": "_fs_carte",
        "lire_valeur": "_fs_lire_valeur",
        "changer_valeur": "_fs_changer_valeur",
        "changer_texte": "_fs_changer_texte",
        "changer_couleur": "_fs_changer_couleur",
        # Math
        "abs": "abs",
        "min": "min",
        "max": "max",
    }

    # Déclarées par la cible mais pas encore écrites pour MicroPython :
    # refusées à la compilation (message clair) plutôt qu'à l'exécution.
    PAS_ENCORE = {
        "BLE_connecter": "v11",
    }

    OPERATEURS_MAP = {"et": "and", "ou": "or", "non": "not"}

    def compiler(self, programme: Programme) -> ResultatCompilation:
        """Compile un programme AST en MicroPython."""
        resultat = ResultatCompilation(succes=True, extension=".py")

        try:
            self._appels = set()
            if self.cible.famille.value == "rp2":
                self._verifier_rp2(programme)
            self._variables_programme = variables_programme(programme)
            corps = self._generer_constantes(programme)
            corps += self._generer_fonctions(programme)
            corps += self._generer_main(programme)

            manquantes = sorted(self._appels & set(self.PAS_ENCORE))
            for nom in manquantes:
                resultat.ajouter_erreur(
                    f"{nom}() n'est pas encore disponible sur ESP32 "
                    f"(prévu en {self.PAS_ENCORE[nom]}).")
            if manquantes:
                return resultat

            code = self._generer_prelude(programme) + corps

            resultat.code_source = code
            resultat.metadonnees = {
                "lignes": len(code.splitlines()),
                "cible": self.cible.nom,
                "backend": self.nom,
                "a_ecran": self.cible.capacites.supports_ui_lvgl,
                "a_wifi": self.cible.capacites.supports_wifi,
            }
        except ValueError as e:
            resultat.ajouter_erreur(str(e))
        except Exception as e:
            resultat.ajouter_erreur(f"Erreur de compilation : {e}")

        return resultat

    def flasher(self, resultat: ResultatCompilation) -> bool:
        """
        Flashe l'ESP32 via ampy ou mpremote.
        À intégrer dans v8 avec le flasheur ESP32.
        """
        # TODO : utiliser mpremote pour push le .py sur l'ESP32
        return False

    # ─────────────────────────────────────────────────────────────

    def _verifier_rp2(self, programme: Programme):
        """Pico : lire_adc seulement sur GP26, GP27, GP28."""
        from ..noyau.arbre import AppelFonction, Nombre, Identifiant
        pile = list(programme.fonctions) + list(programme.instructions_globales)
        while pile:
            n = pile.pop()
            if isinstance(n, AppelFonction) and n.nom == "lire_adc" and \
                    n.arguments:
                a = n.arguments[0]
                if isinstance(a, Identifiant):
                    a = programme.constantes.get(a.nom, a)
                if isinstance(a, Nombre) and int(a.valeur) not in ADC_RP2:
                    raise ValueError(
                        f"ligne {n.ligne} : sur Raspberry Pi Pico, lire_adc() "
                        "fonctionne sur GP26, GP27 ou GP28 (pas "
                        f"GP{int(a.valeur)}).")
            pile.extend(x for x in n.enfants() if x is not None)

    def _generer_prelude(self, programme: Programme) -> str:
        """En-tête MicroPython : seuls les blocs utilisés sont inclus."""
        appels = getattr(self, "_appels", set())
        broches = BROCHES_BUS.get(self.cible.nom, BROCHES_BUS["defaut"])

        famille = self.cible.famille.value
        rp2 = famille == "rp2"
        microbit = famille == "microbit"
        base = RUNTIME_ESP32["base"]
        if rp2:
            assert ADC_ESP32 in base
            base = base.replace(ADC_ESP32, ADC_RP2_CODE)
        elif microbit:
            # sur micro:bit MicroPython, from microbit import * expose la
            # matrice LED (display) et les boutons ; machine.Pin marche
            # comme sur ESP32 pour piloter les broches 0..20.
            base = "from microbit import *\n" + base
        etiquette = {"rp2": "Raspberry Pi Pico",
                     "microbit": "BBC micro:bit v2"}.get(famille, "ESP32")
        code = (f"# Généré par Français'Script 11\n"
                f"# Cible : {self.cible.nom}\n"
                f"# Backend : MicroPython ({etiquette})\n\n"
                + base)
        if self.cible.nom in LED_CARTE:
            code += f"LED_CARTE = {LED_CARTE[self.cible.nom]}   " \
                    "# LED soudée sur la carte\n\n"
        for bloc, fonctions in BLOCS_RUNTIME:
            if appels & fonctions:
                modele = RUNTIME_RP2.get(bloc) if rp2 else None
                code += (modele or RUNTIME_ESP32[bloc]).format(**broches)
        code += "\n# ═════════ PROGRAMME COMPILÉ ═════════\n\n"
        return code

    def _generer_constantes(self, programme: Programme) -> str:
        if not programme.constantes:
            return ""
        lignes = ["# Constantes globales"]
        for nom, valeur in programme.constantes.items():
            lignes.append(f"{nom} = {self._generer_expression(valeur)}")
        return "\n".join(lignes) + "\n\n"

    def _generer_fonctions(self, programme: Programme) -> str:
        parts = []
        for f in programme.fonctions:
            parts.append(self._generer_fonction(f))
        return "\n".join(parts)

    def _generer_fonction(self, fonction: DefinitionFonction) -> str:
        params = ", ".join(fonction.parametres)
        code = f"def {fonction.nom}({params}):\n"
        glob = declaration_globale(fonction,
                                   getattr(self, "_variables_programme", set()))
        if glob:
            code += f"    {glob}\n"
        if not fonction.corps:
            code += "    pass\n"
        else:
            for instr in fonction.corps:
                code += self._generer_instruction(instr, indent=1) + "\n"
        return code + "\n"

    def _generer_main(self, programme: Programme) -> str:
        if not (programme.a_demarrage() or programme.a_boucle()):
            return ""

        code = "\n# ─── Point d'entrée ───\n"

        if programme.a_demarrage():
            code += "au_demarrage()\n"

        if programme.a_boucle():
            code += "try:\n    while True:\n        au_toujours()\nexcept KeyboardInterrupt:\n    print('Arrêt.')\n"

        return code

    # ─────────────────────────────────────────────────────────────

    def _indent(self, n: int) -> str:
        return "    " * n

    def _generer_instruction(self, instr: Instruction, indent: int = 0) -> str:
        if isinstance(instr, Assignation):
            v = self._generer_expression(instr.valeur)
            return f"{self._indent(indent)}{instr.cible} = {v}"

        elif isinstance(instr, Si):
            cond = self._generer_expression(instr.condition)
            lignes = [f"{self._indent(indent)}if {cond}:"]
            if not instr.corps_si:
                lignes.append(f"{self._indent(indent+1)}pass")
            for i in instr.corps_si:
                lignes.append(self._generer_instruction(i, indent+1))
            if instr.corps_sinon:
                lignes.append(f"{self._indent(indent)}else:")
                for i in instr.corps_sinon:
                    lignes.append(self._generer_instruction(i, indent+1))
            return "\n".join(lignes)

        elif isinstance(instr, TantQue):
            cond = self._generer_expression(instr.condition)
            lignes = [f"{self._indent(indent)}while {cond}:"]
            if not instr.corps:
                lignes.append(f"{self._indent(indent+1)}pass")
            for i in instr.corps:
                lignes.append(self._generer_instruction(i, indent+1))
            return "\n".join(lignes)

        elif isinstance(instr, Pour):
            debut = self._generer_expression(instr.debut)
            fin = self._generer_expression(instr.fin)
            from .backend_base import borne_pour
            pas = self._generer_expression(instr.pas) if instr.pas else None
            fin_py = borne_pour(fin, instr.pas, pas)
            if instr.pas:
                entete = f"for {instr.variable} in range({debut}, {fin_py}, {pas}):"
            else:
                entete = f"for {instr.variable} in range({debut}, {fin_py}):"
            lignes = [f"{self._indent(indent)}{entete}"]
            if not instr.corps:
                lignes.append(f"{self._indent(indent+1)}pass")
            for i in instr.corps:
                lignes.append(self._generer_instruction(i, indent+1))
            return "\n".join(lignes)

        elif isinstance(instr, Retour):
            if instr.valeur:
                v = self._generer_expression(instr.valeur)
                return f"{self._indent(indent)}return {v}"
            return f"{self._indent(indent)}return"

        elif isinstance(instr, ExpressionInstruction):
            e = self._generer_expression(instr.expression)
            return f"{self._indent(indent)}{e}"

        return f"{self._indent(indent)}# instr inconnue"

    def _generer_expression(self, expr: Expression) -> str:
        if isinstance(expr, Nombre):
            return str(expr.valeur)
        if isinstance(expr, Chaine):
            return litteral_texte(expr.valeur)
        if isinstance(expr, Booleen):
            return "True" if expr.valeur else "False"
        if isinstance(expr, Identifiant):
            return expr.nom
        if isinstance(expr, OpBinaire):
            g = self._generer_expression(expr.gauche)
            d = self._generer_expression(expr.droite)
            op = self.OPERATEURS_MAP.get(expr.operateur, expr.operateur)
            if expr.operateur == "+" and self._contient_chaine(expr):
                return f"(str({g}) + str({d}))"
            if expr.operateur == "+" and not (self._numerique(expr.gauche)
                                              and self._numerique(expr.droite)):
                return f"_fs_plus({g}, {d})"
            return f"({g} {op} {d})"
        if isinstance(expr, OpUnaire):
            o = self._generer_expression(expr.operande)
            if expr.operateur == "non":
                return f"(not {o})"
            return f"(-{o})"
        if isinstance(expr, AppelFonction):
            if hasattr(self, "_appels"):
                self._appels.add(expr.nom)
            nom = self.FONCTIONS_MAP.get(expr.nom, expr.nom)
            args = ", ".join(self._generer_expression(a) for a in expr.arguments)
            return f"{nom}({args})"
        if isinstance(expr, Liste):
            elts = ", ".join(self._generer_expression(e) for e in expr.elements)
            return f"[{elts}]"
        if isinstance(expr, AccesIndex):
            c = self._generer_expression(expr.conteneur)
            i = self._generer_expression(expr.index)
            return f"{c}[{i}]"
        return f"None  # {type(expr).__name__}"


    def _numerique(self, e) -> bool:
        """Expression visiblement numérique (nombre, calcul de nombres)."""
        if isinstance(e, Nombre):
            return True
        if isinstance(e, OpUnaire):
            return e.operateur == "-" and self._numerique(e.operande)
        if isinstance(e, OpBinaire) and e.operateur in ("-", "*", "/", "%"):
            return True
        if isinstance(e, AppelFonction) and e.nom in (
                "lire_adc", "lire_pin", "lire_comptage", "abs", "min", "max",
                "carre", "racine", "puissance", "aleatoire"):
            return True
        return False

    def _contient_chaine(self, expr) -> bool:
        """Un « + » impliquant un texte devient une concaténation str()."""
        def est_chaine(e):
            if isinstance(e, Chaine):
                return True
            if isinstance(e, OpBinaire) and e.operateur == "+":
                return est_chaine(e.gauche) or est_chaine(e.droite)
            return False
        return est_chaine(expr.gauche) or est_chaine(expr.droite)


if __name__ == "__main__":
    from ..noyau.parseur import parser
    from ..noyau.cible import obtenir_cible

    SOURCE = """
#cible ESP32-DevKit

LED = 2
DELAI = 500

fonction au_demarrage()
    afficher("Démarrage ESP32")
    configurer_pin(LED, SORTIE)
    WiFi_connecter("MonWiFi", "motdepasse")
    afficher("IP : " + WiFi_adresse_ip())
fin

fonction au_toujours()
    basculer_pin(LED)
    attendre(DELAI)
fin
"""

    print("═" * 60)
    print("  TEST COMPILATION VERS ESP32")
    print("═" * 60)

    programme = parser(SOURCE)
    cible = obtenir_cible("ESP32-DevKit")
    backend = BackendESP32(cible)
    resultat = backend.compiler(programme)

    if resultat.succes:
        print(f"\n✓ Compilation réussie ({resultat.metadonnees['lignes']} lignes)")
        print(f"  WiFi disponible : {resultat.metadonnees['a_wifi']}")
        print(f"  Écran LVGL : {resultat.metadonnees['a_ecran']}\n")
        print(resultat.code_source)
    else:
        for e in resultat.erreurs:
            print(f"✗ {e}")
