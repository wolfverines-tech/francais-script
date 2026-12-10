"""
Génère le mode d'emploi PDF de Français'Script.
La table des fonctions est croisée avec le catalogue réel du logiciel :
la génération s'arrête si une description manque ou décrit une fonction
qui n'existe pas.
"""
import sys
sys.path.insert(0, "/home/claude/fs10")
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame,
                                Paragraph, Spacer, Image, Table, TableStyle,
                                PageBreak, KeepTogether, NextPageTemplate)
from reportlab.platypus.tableofcontents import TableOfContents
from PIL import Image as PILImage

from fs_v8.noyau.cible import obtenir_cible

VERSION = "10.1"
IMG = "/tmp/manuel/img/"
SORTIE = "/tmp/manuel/Francais_Script_mode_emploi.pdf"

D = "/usr/share/fonts/truetype/dejavu/"
pdfmetrics.registerFont(TTFont("DV", D + "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DV-B", D + "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("DV-I", D + "DejaVuSans-Oblique.ttf"))
pdfmetrics.registerFont(TTFont("DVM", D + "DejaVuSansMono.ttf"))
from reportlab.pdfbase.pdfmetrics import registerFontFamily
registerFontFamily("DV", normal="DV", bold="DV-B", italic="DV-I",
                   boldItalic="DV-B")

VIOLET = colors.HexColor("#6d28d9")
VIOLET_CLAIR = colors.HexColor("#ede9fe")
GRIS = colors.HexColor("#4b5563")
CODE_FOND = colors.HexColor("#f3f0ff")

S = {
    "titre": ParagraphStyle("titre", fontName="DV-B", fontSize=30,
                            leading=36, textColor=VIOLET, alignment=TA_CENTER),
    "sous": ParagraphStyle("sous", fontName="DV", fontSize=13, leading=18,
                           textColor=GRIS, alignment=TA_CENTER),
    "h1": ParagraphStyle("h1", fontName="DV-B", fontSize=18, leading=23,
                         textColor=VIOLET, spaceBefore=6, spaceAfter=8),
    "h2": ParagraphStyle("h2", fontName="DV-B", fontSize=12.5, leading=16,
                         textColor=colors.HexColor("#4c1d95"),
                         spaceBefore=10, spaceAfter=4, keepWithNext=1),
    "h3": ParagraphStyle("h3", fontName="DV-B", fontSize=10.5, leading=14,
                         textColor=colors.HexColor("#6b21a8"),
                         spaceBefore=6, spaceAfter=2, keepWithNext=1),
    "p": ParagraphStyle("p", fontName="DV", fontSize=9.5, leading=13.5,
                        spaceAfter=5),
    "puce": ParagraphStyle("puce", fontName="DV", fontSize=9.5, leading=13.5,
                           leftIndent=12, bulletIndent=2, spaceAfter=2),
    "code": ParagraphStyle("code", fontName="DVM", fontSize=8.3, leading=11,
                           backColor=CODE_FOND, borderPadding=6,
                           leftIndent=6, rightIndent=6, spaceBefore=4,
                           spaceAfter=8),
    "legende": ParagraphStyle("legende", fontName="DV-I", fontSize=8,
                              leading=10, textColor=GRIS,
                              alignment=TA_CENTER, spaceAfter=8),
    "cell": ParagraphStyle("cell", fontName="DV", fontSize=7.8, leading=10),
    "cellc": ParagraphStyle("cellc", fontName="DVM", fontSize=7.3,
                            leading=9.5),
    "cellt": ParagraphStyle("cellt", fontName="DV-B", fontSize=7.8,
                            leading=10, textColor=colors.white),
    "note": ParagraphStyle("note", fontName="DV", fontSize=9, leading=12.5,
                           backColor=colors.HexColor("#fef3c7"),
                           borderPadding=6, leftIndent=6, rightIndent=6,
                           spaceBefore=4, spaceAfter=8),
    "toc1": ParagraphStyle("toc1", fontName="DV-B", fontSize=10.5,
                           leading=15, leftIndent=0),
    "toc2": ParagraphStyle("toc2", fontName="DV", fontSize=9, leading=12,
                           leftIndent=14),
}


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Doc(BaseDocTemplate):
    def __init__(self, fichier):
        super().__init__(fichier, pagesize=A4, leftMargin=2 * cm,
                         rightMargin=2 * cm, topMargin=2 * cm,
                         bottomMargin=2 * cm,
                         title="Français'Script — mode d'emploi",
                         author="Français'Script",
                         keywords=f"version={VERSION}")
        cadre = Frame(self.leftMargin, self.bottomMargin, self.width,
                      self.height, id="c")
        self.addPageTemplates([
            PageTemplate("couverture", [cadre]),
            PageTemplate("normal", [cadre], onPage=self._pied)])

    def _pied(self, c, doc):
        c.saveState()
        c.setFont("DV", 7.5)
        c.setFillColor(GRIS)
        c.drawString(2 * cm, 1.2 * cm,
                     f"Français'Script {VERSION} — mode d'emploi")
        c.drawRightString(A4[0] - 2 * cm, 1.2 * cm, str(doc.page))
        c.setStrokeColor(VIOLET_CLAIR)
        c.line(2 * cm, 1.5 * cm, A4[0] - 2 * cm, 1.5 * cm)
        c.restoreState()

    def afterFlowable(self, f):
        if isinstance(f, Paragraph) and f.style.name in ("h1", "h2"):
            niveau = 0 if f.style.name == "h1" else 1
            texte = f.getPlainText()
            cle = f"s{self.seq.nextf('titres')}"
            self.canv.bookmarkPage(cle)
            self.canv.addOutlineEntry(texte, cle, niveau, closed=niveau > 0)
            if niveau == 0:                 # sous-parties : signets seuls
                self.notify("TOCEntry", (niveau, texte, self.page, cle))


H = []                    # le contenu


def h1(t):
    H.append(PageBreak())
    H.append(Paragraph(t, S["h1"]))


def h2(t):
    H.append(Paragraph(t, S["h2"]))


def h3(t):
    H.append(Paragraph(t, S["h3"]))


def p(t):
    H.append(Paragraph(t, S["p"]))


def puces(*items):
    for it in items:
        H.append(Paragraph(it, S["puce"], bulletText="•"))
    H.append(Spacer(1, 3))


def code(t):
    H.append(Paragraph(esc(t).replace("\n", "<br/>").replace(" ", "&nbsp;"),
                       S["code"]))


def note(t):
    H.append(Paragraph("⚠ " + t, S["note"]))


def image(nom, legende, largeur=16.5 * cm):
    im = PILImage.open(IMG + nom)
    l, h = im.size
    hauteur = largeur * h / l
    if hauteur > 11.5 * cm:
        largeur, hauteur = largeur * 11.5 * cm / hauteur, 11.5 * cm
    H.append(KeepTogether([Image(IMG + nom, width=largeur, height=hauteur),
                           Spacer(1, 3), Paragraph(legende, S["legende"])]))


def tableau(entetes, lignes, largeurs, mono_col0=False, centre_depuis=None):
    donnees = [[Paragraph(e, S["cellt"]) for e in entetes]]
    for ligne in lignes:
        donnees.append([Paragraph(str(c), S["cellc"] if (i == 0 and mono_col0)
                                  else S["cell"])
                        for i, c in enumerate(ligne)])
    if centre_depuis is not None:          # colonnes ● centrées, en-tête court
        petit = ParagraphStyle("pt", parent=S["cellt"], fontSize=6.8,
                               alignment=TA_CENTER)
        centre = ParagraphStyle("pc", parent=S["cell"], alignment=TA_CENTER)
        donnees[0][centre_depuis:] = [Paragraph(e, petit)
                                      for e in entetes[centre_depuis:]]
        for ligne in donnees[1:]:
            ligne[centre_depuis:] = [Paragraph(c.text, centre)
                                     for c in ligne[centre_depuis:]]
    t = Table(donnees, colWidths=largeurs, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), VIOLET),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, VIOLET_CLAIR]),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#c4b5fd")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    if centre_depuis is not None:
        t.setStyle(TableStyle([
            ("LEFTPADDING", (centre_depuis, 0), (-1, -1), 1),
            ("RIGHTPADDING", (centre_depuis, 0), (-1, -1), 1)]))
    H.append(t)
    H.append(Spacer(1, 8))


# ═════════════════════════════════════════════════════════════════════
# RÉFÉRENCE DES FONCTIONS (signature, rôle) — croisée avec le catalogue
# ═════════════════════════════════════════════════════════════════════

FONCTIONS = {
    # base
    "afficher": ("afficher(valeur)", "Écrit un texte ou un nombre : console (PC), terminal série USB (ESP32, Pico), liaison série 9600 bauds (PIC 628A, 648A, 877A). Sur 16F84A et 12F : ignoré, avec un avertissement."),
    "attendre": ("attendre(ms)", "Pause en millisecondes (PIC : jusqu'à 65 535 ms, exacte au cycle près)."),
    "demander": ("demander(question)", "Pose une question dans la console et renvoie la réponse tapée (PC, programme sans fenêtre)."),
    "abs": ("abs(x)", "Valeur absolue."),
    "min": ("min(a, b)", "Le plus petit des deux."),
    "max": ("max(a, b)", "Le plus grand des deux."),
    "carre": ("carre(x)", "x × x."),
    "racine": ("racine(x)", "Racine carrée."),
    "puissance": ("puissance(x, n)", "x à la puissance n."),
    "aleatoire": ("aleatoire(mini, maxi)", "Nombre entier au hasard entre mini et maxi (compris)."),
    # broches
    "configurer_pin": ("configurer_pin(broche, SORTIE|ENTREE)", "Règle une broche en sortie ou en entrée (facultatif : une broche allumée devient sortie d'office)."),
    "allumer_pin": ("allumer_pin(broche)", "Met la broche à 1 (LED allumée)."),
    "eteindre_pin": ("eteindre_pin(broche)", "Met la broche à 0."),
    "basculer_pin": ("basculer_pin(broche)", "Inverse l'état de la broche."),
    "lire_pin": ("lire_pin(broche)", "Lit une entrée : 1 (haut) ou 0 (bas ; bouton appuyé vers la masse)."),
    "lire_adc": ("lire_adc(broche ou canal)", "Mesure une tension. ESP32/Pico : 0 à 4095 (Pico : GP26, 27, 28). PIC : canal AN0…AN7, résultat 0 à 255."),
    "configurer_pwm": ("configurer_pwm(broche, fréquence)", "Prépare une sortie PWM (PIC : broche CCP1, fréquence la plus proche possible, annoncée à la compilation)."),
    "regler_pwm": ("regler_pwm(broche, pourcentage)", "Rapport cyclique de 0 à 100 % (luminosité d'une LED, vitesse d'un moteur)."),
    "quand_front": ("quand_front(broche, fonction)", "Appelle la fonction à chaque appui (front descendant), avec anti-rebond de 50 ms."),
    "demarrer_comptage": ("demarrer_comptage(broche[, anti_rebond_ms])", "Compte les impulsions reçues (capteur de roue, anémomètre…), par interruption."),
    "lire_comptage": ("lire_comptage(broche)", "Nombre d'impulsions comptées."),
    "remettre_comptage": ("remettre_comptage(broche)", "Remet le compteur à zéro."),
    # liaisons
    "UART_envoyer": ("UART_envoyer(texte ou octet)", "Envoie sur la liaison série de la carte (PIC : 9600 bauds)."),
    "UART_lire": ("UART_lire()", "Octet reçu, ou 0 si rien n'est arrivé (ne bloque pas)."),
    "I2C_init": ("I2C_init(sda, scl)", "Prépare le bus I2C (à appeler une fois au démarrage)."),
    "I2C_ecrire": ("I2C_ecrire(adresse, octet)", "Écrit un octet sur le bus I2C."),
    "I2C_lire": ("I2C_lire(adresse, nombre)", "Lit des octets sur le bus I2C."),
    "SPI_init": ("SPI_init(mosi, sck, cs)", "Prépare le bus SPI (à appeler une fois au démarrage)."),
    "SPI_transfert": ("SPI_transfert(octet)", "Envoie un octet sur le bus SPI."),
    "EEPROM_ecrire": ("EEPROM_ecrire(adresse, valeur)", "Mémoire gardée hors tension (PIC ; écriture ≈ 4 ms)."),
    "EEPROM_lire": ("EEPROM_lire(adresse)", "Relit un octet de l'EEPROM."),
    "sauvegarder": ("sauvegarder(nom, valeur)", "Garde une valeur après coupure (fichier sur la carte ou le PC ; réécrit seulement si elle change)."),
    "charger": ("charger(nom, défaut)", "Relit une valeur sauvegardée (défaut si elle n'existe pas encore)."),
    # réseau
    "WiFi_connecter": ("WiFi_connecter(réseau, mot_de_passe)", "Connexion au WiFi (20 s au plus, message clair si échec)."),
    "WiFi_deconnecter": ("WiFi_deconnecter()", "Coupe le WiFi."),
    "WiFi_adresse_ip": ("WiFi_adresse_ip()", "Adresse IP obtenue."),
    "OSC_destination": ("OSC_destination(ip, port)", "Choisit le destinataire des messages OSC (à appeler avant OSC_envoyer)."),
    "OSC_envoyer": ("OSC_envoyer(adresse, valeur…)", "Envoie un message OSC (ex. \"/fader/1\", 0.5) : régie son / lumière."),
    "OSC_recevoir": ("OSC_recevoir(port)", "Message OSC reçu, sans bloquer."),
    "BLE_scan": ("BLE_scan()", "Liste les appareils Bluetooth à proximité."),
    # afficheurs
    "creer_afficheur_ht1621": ("creer_afficheur_ht1621(cs, wr, data)", "Afficheur LCD 6 chiffres HT1621 (modules PDC-6X1). CS et DATA peuvent être partagés."),
    "afficher_nombre": ("afficher_nombre(afficheur, valeur, décimales)", "Affiche un nombre (négatif, virgule, « Err » s'il ne tient pas)."),
    "effacer_afficheur": ("effacer_afficheur(afficheur)", "Éteint tous les segments."),
    "creer_afficheur_tm1637": ("creer_afficheur_tm1637(clk, dio)", "Afficheur LED 4 chiffres TM1637 (2 fils seulement)."),
    "afficher_texte": ("afficher_texte(afficheur, texte)", "Affiche 4 caractères sur un 7-segments (HELP, GO…)."),
    "creer_lcd_i2c": ("creer_lcd_i2c(adresse, colonnes, lignes)", "Écran LCD alphanumérique via I2C (16x2 ou 20x4, PCF8574)."),
    "lcd_ecrire": ("lcd_ecrire(ecran, ligne, colonne, texte)", "Écrit un texte à la position donnée."),
    "lcd_effacer": ("lcd_effacer(ecran)", "Efface tout l'écran."),
    "afficher_image": ("afficher_image(nom)", "Affiche une image sur la matrice LED 5×5 du micro:bit (coeur, content, oui, non, fleche_haut…)."),
    "led_matrice": ("led_matrice(x, y, luminosite)", "Allume un pixel de la matrice LED du micro:bit (x, y de 0 à 4, luminosité 0 à 9)."),
    "matrice_effacer": ("matrice_effacer()", "Éteint tous les pixels de la matrice LED du micro:bit."),
    "bouton_appuye": ("bouton_appuye(nom)", "Vrai si le bouton A ou B du micro:bit est appuyé."),
    "accelero_x": ("accelero_x()", "Accélération sur X en milli-g (micro:bit)."),
    "accelero_y": ("accelero_y()", "Accélération sur Y en milli-g (micro:bit)."),
    "accelero_z": ("accelero_z()", "Accélération sur Z en milli-g (micro:bit)."),
    "geste": ("geste(nom)", "Vrai si le geste est en cours (shake, up, down, face up…)."),
    "temperature": ("temperature()", "Température du CPU en °C (micro:bit)."),
    "jouer_note": ("jouer_note(frequence, duree)", "Joue une note en Hz sur le haut-parleur du micro:bit v2."),
    # port série du PC
    "ports_disponibles": ("ports_disponibles()", "Liste des ports série du PC (COM3…)."),
    "port_ouvrir": ("port_ouvrir(port, vitesse)", "Ouvre un port série ; renvoie vrai si c'est réussi."),
    "port_lire": ("port_lire()", "Tout ce qui est arrivé, en texte (ne bloque pas)."),
    "port_lire_ligne": ("port_lire_ligne()", "Une ligne complète (attend la fin de ligne)."),
    "port_lire_hexa": ("port_lire_hexa()", "Octets reçus en hexadécimal (« 41 42 0D ») : idéal pour décoder un protocole."),
    "port_ecrire": ("port_ecrire(texte)", "Envoie sur le port série."),
    "port_fermer": ("port_fermer()", "Ferme le port."),
    # fenêtres PC
    "creer_fenetre": ("creer_fenetre(titre, largeur, hauteur[, couleur])", "Crée la fenêtre de l'application."),
    "fermer_fenetre": ("fermer_fenetre()", "Ferme l'application."),
    "creer_etiquette": ("creer_etiquette(texte, x, y, …)", "PC : texte affiché (largeur, hauteur facultatives). Écran : texte, taille 12, 14 ou 16."),
    "creer_bouton": ("creer_bouton(texte, action, x, y, largeur, hauteur)", "Bouton ; la fonction action est appelée au clic (ou au toucher)."),
    "creer_champ_texte": ("creer_champ_texte(texte, x, y, largeur, action)", "Saisie sur une ligne ; action appelée à la touche Entrée."),
    "creer_zone_texte": ("creer_zone_texte(texte, x, y, largeur, hauteur)", "Texte sur plusieurs lignes."),
    "creer_case_a_cocher": ("creer_case_a_cocher(texte, cochée, x, y, action)", "Case oui / non."),
    "creer_bouton_radio": ("creer_bouton_radio(texte, groupe, x, y, choisi, action)", "Un seul choix par groupe ; action(choix)."),
    "lire_choix": ("lire_choix(groupe)", "Texte du bouton radio choisi dans le groupe."),
    "creer_liste_deroulante": ("creer_liste_deroulante(\"a;b;c\", x, y, largeur, action)", "Choix dans une liste ; action(choix)."),
    "creer_liste": ("creer_liste(\"a;b;c\", x, y, largeur, hauteur, action)", "Liste d'éléments ; action(choix)."),
    "creer_tableau": ("creer_tableau(\"Nom;Âge\", x, y, largeur, hauteur, action)", "Lignes et colonnes ; action(ligne)."),
    "ajouter_ligne": ("ajouter_ligne(tableau, \"a;b\")", "Ajoute une ligne au tableau."),
    "ajouter_element": ("ajouter_element(widget, texte)", "Ajoute à une liste, une liste déroulante, un tableau ou une zone de texte."),
    "vider": ("vider(widget)", "Vide une liste, un tableau, une zone de texte, une toile ou un champ."),
    "creer_compteur": ("creer_compteur(mini, maxi, valeur, x, y, largeur, action)", "Nombre avec flèches."),
    "creer_slider": ("creer_slider(mini, maxi, valeur, x, y, largeur, action)", "Curseur (PC et écran tactile)."),
    "creer_barre_progression": ("creer_barre_progression(maxi, x, y, largeur, valeur)", "Barre d'avancement."),
    "creer_image": ("creer_image(fichier, x, y)", "Image PNG ou GIF."),
    "creer_cadre": ("creer_cadre(titre, x, y, largeur, hauteur)", "Cadre de regroupement."),
    "creer_separateur": ("creer_separateur(x, y, largeur)", "Ligne horizontale."),
    "creer_toile": ("creer_toile(x, y, largeur, hauteur, couleur)", "Surface de dessin."),
    "dessiner_ligne": ("dessiner_ligne(toile, x1, y1, x2, y2, couleur, épaisseur)", "Trace une ligne."),
    "dessiner_rectangle": ("dessiner_rectangle(toile, x, y, largeur, hauteur, couleur, rempli)", "Trace un rectangle."),
    "dessiner_cercle": ("dessiner_cercle(toile, x, y, rayon, couleur, rempli)", "Trace un cercle."),
    "dessiner_texte": ("dessiner_texte(toile, x, y, texte, couleur, taille)", "Écrit sur la toile."),
    "effacer_toile": ("effacer_toile(toile)", "Efface la toile."),
    "creer_menu": ("creer_menu(\"Fichier\", \"Ouvrir;-;Quitter\", action)", "Menu de la fenêtre ; action(choix)."),
    "creer_minuterie": ("creer_minuterie(période_ms, action, active)", "Appelle action à intervalle régulier (Timer)."),
    "demarrer_minuterie": ("demarrer_minuterie(minuterie)", "Relance une minuterie."),
    "arreter_minuterie": ("arreter_minuterie(minuterie)", "Arrête une minuterie."),
    "afficher_message": ("afficher_message(texte, titre)", "Boîte de message."),
    "poser_question": ("poser_question(texte)", "Question oui / non : renvoie vrai ou faux."),
    "demander_texte": ("demander_texte(question, défaut)", "Petite boîte de saisie ; renvoie le texte."),
    "choisir_fichier": ("choisir_fichier(titre)", "Boîte « Ouvrir » ; renvoie le chemin choisi (ou \"\")."),
    "choisir_fichier_a_enregistrer": ("choisir_fichier_a_enregistrer(titre)", "Boîte « Enregistrer sous »."),
    "lire_valeur": ("lire_valeur(widget)", "Valeur d'un widget : nombre si le texte est un nombre (« 3,5 » → 3.5)."),
    "lire_texte": ("lire_texte(widget)", "Texte brut tel qu'il est affiché."),
    "changer_valeur": ("changer_valeur(widget, valeur)", "Règle la valeur (curseur, case, jauge, voyant, champ…)."),
    "changer_texte": ("changer_texte(widget, texte)", "Change le texte affiché."),
    "changer_police": ("changer_police(widget, taille, gras)", "Taille et graisse du texte."),
    "changer_couleurs": ("changer_couleurs(widget, fond, texte)", "Couleurs « #RRGGBB »."),
    "changer_taille": ("changer_taille(widget, largeur, hauteur)", "Redimensionne."),
    "deplacer": ("deplacer(widget, x, y)", "Déplace."),
    "cacher": ("cacher(widget)", "Rend invisible."),
    "montrer": ("montrer(widget)", "Rend visible à nouveau."),
    "activer": ("activer(widget, vrai|faux)", "Active ou grise un widget."),
    # écran tactile
    "creer_ecran": ("creer_ecran(couleur, orientation)", "Couleur de fond et orientation (\"portrait\" par défaut ou \"paysage\") de l'écran tactile."),
    "creer_switch": ("creer_switch(état, x, y, action)", "Interrupteur tactile."),
    "creer_jauge": ("creer_jauge(mini, maxi, valeur, x, y, taille)", "Jauge circulaire."),
    "creer_barre": ("creer_barre(mini, maxi, valeur, x, y, largeur)", "Barre de niveau."),
    "creer_voyant": ("creer_voyant(couleur, x, y, allumé)", "Voyant lumineux."),
    "creer_carte": ("creer_carte(x, y, largeur, hauteur, couleur)", "Panneau de fond."),
    "changer_couleur": ("changer_couleur(widget, couleur)", "Couleur d'un voyant, d'une carte, d'une étiquette."),
    "creer_bouton_tactile": ("creer_bouton_tactile(…)", "Ancien nom de creer_bouton (écran), gardé pour compatibilité."),
    "creer_slider_tactile": ("creer_slider_tactile(…)", "Ancien nom de creer_slider (écran), gardé pour compatibilité."),
}

CIBLES_REF = [("PC", "PC"), ("ESP", "ESP32-DevKit"), ("Pico", "RP2040-PicoW"),
              ("Écr.", "ESP32-JC3248W535"),
              ("µbit", "microbit-v2"),
              ("P16", "PIC16F877A"),
              ("P12", "PIC12F675"),
              ("PXE", "PICAXE-18M2"),
              ("Lnx", "RaspberryPi-400")]
DISPO = {nom: set(obtenir_cible(c).fonctions_natives())
         for nom, c in CIBLES_REF}
TOUTES = set().union(*DISPO.values())
manquantes = TOUTES - set(FONCTIONS)
inconnues = set(FONCTIONS) - TOUTES
assert not manquantes, f"fonctions non décrites : {sorted(manquantes)}"
assert not inconnues, f"fonctions décrites mais inexistantes : {sorted(inconnues)}"

GROUPES = [
    ("Base (toutes les cibles)", ["afficher", "attendre", "demander", "abs",
                                  "min", "max", "carre", "racine",
                                  "puissance", "aleatoire"]),
    ("Broches, mesures et impulsions", ["configurer_pin", "allumer_pin",
                                        "eteindre_pin", "basculer_pin",
                                        "lire_pin", "lire_adc",
                                        "configurer_pwm", "regler_pwm",
                                        "quand_front", "demarrer_comptage",
                                        "lire_comptage", "remettre_comptage"]),
    ("Liaisons et mémoire", ["UART_envoyer", "UART_lire", "I2C_init",
                             "I2C_ecrire", "I2C_lire", "SPI_init",
                             "SPI_transfert", "EEPROM_ecrire",
                             "EEPROM_lire", "sauvegarder", "charger"]),
    ("Réseau (ESP32, Pico W)", ["WiFi_connecter", "WiFi_deconnecter",
                                "WiFi_adresse_ip", "OSC_destination",
                                "OSC_envoyer", "OSC_recevoir", "BLE_scan"]),
    ("Afficheurs à 7-segments", ["creer_afficheur_ht1621",
                                 "creer_afficheur_tm1637",
                                 "afficher_nombre", "afficher_texte",
                                 "effacer_afficheur"]),
    ("Écrans LCD alphanumériques (I2C)", ["creer_lcd_i2c",
                                          "lcd_ecrire", "lcd_effacer"]),
    ("micro:bit : matrice LED, boutons, accéléromètre",
     ["afficher_image", "led_matrice", "matrice_effacer",
      "bouton_appuye", "accelero_x", "accelero_y", "accelero_z",
      "geste", "temperature", "jouer_note"]),
    ("Port série du PC", ["ports_disponibles", "port_ouvrir", "port_lire",
                          "port_lire_ligne", "port_lire_hexa", "port_ecrire",
                          "port_fermer"]),
    ("Fenêtres PC (Designer de fenêtres)",
     ["creer_fenetre", "fermer_fenetre", "creer_etiquette", "creer_bouton",
      "creer_champ_texte", "creer_zone_texte", "creer_case_a_cocher",
      "creer_bouton_radio", "lire_choix", "creer_liste_deroulante",
      "creer_liste", "creer_tableau", "ajouter_ligne", "ajouter_element",
      "vider", "creer_compteur", "creer_slider", "creer_barre_progression",
      "creer_image", "creer_cadre", "creer_separateur", "creer_toile",
      "dessiner_ligne", "dessiner_rectangle", "dessiner_cercle",
      "dessiner_texte", "effacer_toile", "creer_menu", "creer_minuterie",
      "demarrer_minuterie", "arreter_minuterie", "afficher_message",
      "poser_question", "demander_texte", "choisir_fichier",
      "choisir_fichier_a_enregistrer", "lire_valeur", "lire_texte",
      "changer_valeur", "changer_texte", "changer_police",
      "changer_couleurs", "changer_taille", "deplacer", "cacher", "montrer",
      "activer"]),
    ("Écran tactile JC3248W535", ["creer_ecran", "creer_switch",
                                  "creer_jauge", "creer_barre",
                                  "creer_voyant", "creer_carte",
                                  "changer_couleur", "creer_bouton_tactile",
                                  "creer_slider_tactile"]),
]
groupees = {f for _, l in GROUPES for f in l}
assert groupees == set(FONCTIONS), sorted(set(FONCTIONS) ^ groupees)


# ═════════════════════════════════════════════════════════════════════
# CONTENU
# ═════════════════════════════════════════════════════════════════════

H.append(Spacer(1, 5 * cm))
H.append(Paragraph("Français'Script", S["titre"]))
H.append(Spacer(1, 0.4 * cm))
H.append(Paragraph("Mode d'emploi", ParagraphStyle(
    "x", parent=S["titre"], fontSize=20, textColor=GRIS)))
H.append(Spacer(1, 1 * cm))
H.append(Paragraph(f"Version {VERSION} — septembre 2026", S["sous"]))
H.append(Spacer(1, 0.4 * cm))
H.append(Paragraph("Programmer en français un PC, un ESP32, un Raspberry Pi "
                   "Pico ou un PIC :<br/>écrire, assembler des blocs, "
                   "dessiner, simuler, compiler et flasher.", S["sous"]))
H.append(NextPageTemplate("normal"))
H.append(PageBreak())
H.append(Paragraph("Sommaire", ParagraphStyle("sommaire", parent=S["h1"])))
toc = TableOfContents()
toc.levelStyles = [S["toc1"], S["toc2"]]
H.append(toc)

# ─── 1
h1("1. Bienvenue")
p("Français'Script est un langage de programmation en français, avec un "
  "environnement complet (l'IDE) pour l'écrire, le simuler et l'envoyer sur "
  "une carte. Un même langage sert pour :")
puces("<b>le PC</b> : programmes en console, ou vraies applications "
      "fenêtrées dessinées à la souris ;",
      "<b>l'ESP32</b> (DevKit, C3 SuperMini, JC3248W535 à écran tactile) et le "
      "<b>Raspberry Pi Pico</b> (Pico, Pico W / WH, Pico 2, Pico 2 W), en "
      "MicroPython ;",
      "<b>les PIC</b> 16F84A, 16F628A, 16F648A, 16F877A, 12F629, 12F675, "
      "12F683, compilés en assembleur puis en fichier .hex ;",
      "<b>les PICAXE</b> 08M2, 14M2, 18M2 et 20M2 (nouveau en version 10) : "
      "le programme est traduit en BASIC PICAXE, prêt à transférer dans la "
      "puce ;",
      "<b>les cartes Linux</b> à connecteur 40 broches (nouveau en version 10) : "
      "Raspberry Pi 400, 5, 4, 3, Zero 2 W, Orange Pi One et PC. Le programme "
      "est en Python et pilote les broches ; il est envoyé à la carte par le "
      "réseau.")
h2("Installation")
puces("Décompresse <b>FrancaisScript_9.8.1_Windows.zip</b> où tu veux : "
      "tu obtiens un dossier <b>FrancaisScript</b>. Lance "
      "<b>FrancaisScript.exe</b> ; garde le sous-dossier _internal à côté.",
      "Au premier lancement, Windows peut afficher « Windows a protégé votre "
      "ordinateur » : <i>Informations complémentaires → Exécuter quand "
      "même</i>.",
      "Si Windows annonce un <b>virus</b> : c'est un faux positif connu des "
      "programmes Python empaquetés. Vérifie l'empreinte de l'exe comme "
      "l'explique le guide (GUIDE_WINDOWS.md) avant de l'autoriser.",
      "Tes projets et les exemples sont dans <b>Documents\\FrancaisScript</b>.",
      "En cas de souci : <font face='DVM'>FrancaisScript.exe --diagnostic</font> "
      "dans une invite de commandes vérifie tout et écrit diagnostic.txt.",
      "L'interface s'adapte aux écrans à 150 % ou 200 %.")
h2("Les cinq façons de travailler")
p("Les cinq modes sont les gros boutons de la <b>colonne de gauche</b> "
  "(ou le menu <b>Affichage</b>). Les raccourcis clavier restent possibles "
  "en bonus.")
tableau(["Bouton", "Raccourci", "Pour quoi faire"],
        [["✎ Code", "Ctrl+1", "Écrire le programme en texte, en français."],
         ["▤ Blocs", "Ctrl+2", "Assembler des blocs à emboîter, à la "
          "souris."],
         ["⊶ Nœuds", "Ctrl+5", "Relier des nœuds par des fils, comme un "
          "schéma : le programme s'écrit tout seul. Toutes les cartes."],
         ["Fenêtre / Écran / Montage", "Ctrl+3", "Le nom du bouton suit la "
          "carte. PC : dessiner une fenêtre. Écran tactile : placer les "
          "widgets. PIC, PICAXE, ESP32, Pico : montage sur platine d'essai, "
          "simulé."],
         ["⚡ Câblage", "Ctrl+4", "Schéma de branchement et liste des "
          "composants, déduits du programme."]],
        [3.6 * cm, 2.2 * cm, 11.2 * cm])

# ─── 2
h1("2. Découvrir l'IDE")
image("editeur.png", "L'interface de la version 10 : menus, barre "
      "d'outils en trois groupes, modes à gauche, exemples rangés par carte, "
      "fiche de la carte à droite, messages sous le code.")
p("La version 10 a été réorganisée pour que tout se fasse <b>à la "
  "souris</b>, de gauche à droite, dans l'ordre où on travaille :")
puces("<b>Menus</b> (tout en haut) : Fichier, Édition, Carte, Programme, "
      "Affichage, Outils, Aide. Chaque commande y est rangée, avec son "
      "raccourci clavier noté à côté.",
      "<b>Barre d'outils</b>, en trois groupes : <b>fichier</b> (Nouveau, "
      "Ouvrir, Enregistrer) ; <b>programme</b> (✔ Vérifier, ▶ Simuler, "
      "⬆ Envoyer, ■ Arrêter) ; <b>carte</b> à droite (le bouton qui "
      "affiche la carte choisie et l'Assistant). Le bouton vert change de "
      "nom selon la carte : « Lancer » sur PC, « Envoyer à la carte », "
      "« Programmer le PIC », « Préparer pour la puce » sur PICAXE.",
      "<b>Colonne de gauche</b> : les cinq modes (Code, Blocs, Nœuds, "
      "Montage, Câblage).",
      "<b>Panneau des exemples</b> : rangés par carte (Ordinateur, ESP32, "
      "Pico, micro:bit, PIC, PICAXE). Double-clic pour en ouvrir un.",
      "<b>Panneau « Ma carte »</b> à droite : mémoire, variables, broches, "
      "horloge, ce que la carte « sait faire », et pour les puces la liste "
      "des broches utilisables. Le bouton <b>Changer de carte…</b> ouvre le "
      "choix de la carte.",
      "<b>Sous le code</b> : l'onglet <b>Messages</b> (vérification, "
      "erreurs, sortie du programme) et l'onglet <b>Code produit</b> qui "
      "montre ce que Français'Script a fabriqué (Python, BASIC, "
      "assembleur), avec un bouton Copier.")
h2("Choisir sa carte")
image("carte.png", "Le choix de la carte : la famille à gauche, le modèle "
      "à droite.", 12 * cm)
p("Clique sur le bouton de carte (en haut à droite) ou sur <b>Changer de "
  "carte…</b> : à gauche la famille, à droite les modèles avec une phrase "
  "d'explication. Le choix écrit la ligne <font face='DVM'>#cible</font> "
  "en tête du programme. L'inverse marche aussi : taper ou modifier la "
  "ligne <font face='DVM'>#cible</font> met à jour la carte affichée.")
h2("Créer un projet : Ctrl+N")
image("wizard.png", "L'assistant de nouveau projet : famille, puis modèle "
      "de départ, puis nom et dossier.", 9.5 * cm)
p("L\'assistant propose des modèles adaptés à la carte choisie avec les "
  "bonnes broches par défaut :")
puces("<b>Toutes cartes</b> : programme vide, Bonjour (afficher texte).",
      "<b>PC</b> : fenêtre interactive avec bouton et étiquette.",
      "<b>ESP32 / Pico / PIC</b> : LED clignotante, bouton + LED, lecteur "
      "de potentiomètre.",
      "<b>ESP32</b> : écran tactile (bouton, curseur, jauge), afficheur "
      "LED TM1637 (4 chiffres), écran LCD 16×2 via I2C.",
      "<b>micro:bit</b> : cœur qui bat, boutons A et B, dé électronique "
      "(secoue la carte), niveau à bulle (avec l\'accéléromètre).")

# ─── 3
h1("3. Le langage Français'Script")
h2("Structure d'un programme")
code("""#cible PIC16F628A          # la carte visée
#horloge 4000000           # (facultatif) fréquence en Hz

LED = RB0                  # une constante : nom de broche
compteur = 0               # une variable du programme

fonction au_demarrage()    # exécutée une fois au démarrage
    afficher("Bonjour")
fin

fonction au_toujours()     # répétée sans fin
    basculer_pin(LED)
    attendre(500)
fin""")
puces("Un commentaire commence par <font face='DVM'>#</font>.",
      "Les blocs se ferment par <b>fin</b> ; l'indentation (4 espaces) "
      "rend le code lisible.",
      "Les variables créées au niveau du programme ou dans "
      "<b>au_demarrage</b> sont <b>partagées</b> par toutes les fonctions. "
      "Les autres sont locales à leur fonction.")
h2("Valeurs et opérations")
tableau(["Écriture", "Sens"],
        [["42, 3.14", "nombres entiers et décimaux (point, pas virgule)"],
         ["0xF3, 0b10110001", "hexadécimal, binaire ; "
                              "<font face='DVM'>0b1010_1010</font> avec soulignés"],
         ["\"texte\"", "texte entre <b>guillemets doubles</b>"],
         ["vrai, faux", "booléens (deux valeurs seulement)"],
         ["+ − * / %", "calcul (% = reste de la division ; "
                       "* = multiplication)"],
         ["== != &lt; &gt; &lt;= &gt;=", "comparaisons (== teste l\'égalité, "
                                        "= est l\'affectation)"],
         ["et, ou, non", "logique"],
         ["\"Temp : \" + t", "texte + nombre : le nombre est écrit en texte"]],
        [6 * cm, 11 * cm])

h2("Écrire du texte, ponctuation et pièges classiques")
p("Français'Script est <b>strict</b> sur la ponctuation. Les erreurs les "
  "plus fréquentes sont toujours les mêmes : voici de quoi les éviter.")
puces("Le texte se met entre <b>guillemets doubles droits</b> "
      "<font face='DVM'>\"...\"</font>. Les apostrophes typographiques "
      "(’) copiées depuis Word ou un site web ne comptent pas comme "
      "guillemets. Les <b>guillemets simples</b> <font face='DVM'>\'</font> "
      "ne sont pas non plus reconnus : n\'utilise que les doubles.",
      "Une <b>parenthèse ouverte se ferme</b> : "
      "<font face='DVM'>afficher(\"salut\")</font>. Les arguments se "
      "séparent par des <b>virgules</b> : "
      "<font face='DVM'>attendre(500)</font>, "
      "<font face='DVM'>regler_pwm(LED, 50)</font>.",
      "Les parenthèses servent aussi à <b>grouper</b> un calcul : "
      "<font face='DVM'>(a + b) * c</font> n\'est pas la même chose que "
      "<font face='DVM'>a + b * c</font>.",
      "L\'<b>indentation</b> à 4 espaces (touche Tab) définit ce qui est "
      "<i>dans</i> un <font face='DVM'>si</font>, un "
      "<font face='DVM'>tantque</font> ou une <font face='DVM'>fonction</font>. "
      "Chaque bloc se ferme par <font face='DVM'>fin</font>.",
      "Français'Script fait la <b>différence entre majuscules et "
      "minuscules</b> : <font face='DVM'>LED</font> et <font face='DVM'>led</font> "
      "sont deux variables différentes ; <font face='DVM'>Afficher</font> "
      "ne marche pas, seule <font face='DVM'>afficher</font> existe.",
      "Un <b>commentaire</b> commence par <font face='DVM'>#</font> et "
      "va jusqu\'à la fin de la ligne ; il ne change rien à l\'exécution.")
h3("Caractères spéciaux dans un texte")
tableau(["Écriture", "Sens"],
        [["<font face='DVM'>\\n</font>", "passage à la ligne"],
         ["<font face='DVM'>\\t</font>", "tabulation"],
         ["<font face='DVM'>\\\"</font>",
          "un guillemet double à l\'intérieur du texte"],
         ["<font face='DVM'>\\\\</font>",
          "une contre-oblique"]],
        [4 * cm, 13 * cm])
code('''afficher("Bonjour\\nà tous")
afficher("Il a dit \\"OK\\"")
afficher("C:\\\\Utilisateurs\\\\Fabrice")''')

h3("Erreurs classiques et comment les lire")
tableau(["Message", "Cause", "Correction"],
        [["Attendu \')\' (trouvé …)",
          "parenthèse oubliée à la fin d\'un appel",
          "compter les ( et les ) sur la ligne"],
         ["Chaîne non terminée",
          "guillemet fermant oublié, ou apostrophe typographique",
          "remettre un \" droit à la fin du texte"],
         ["Variable inconnue « x »",
          "faute de frappe, ou majuscule différente",
          "vérifier l\'orthographe exacte (LED ≠ led)"],
         ["Attendu « fin »",
          "un si/tantque/fonction n\'est pas fermé",
          "ajouter un <font face='DVM'>fin</font> au bon niveau "
          "d\'indentation"],
         ["Indentation inattendue",
          "mélange d\'espaces et de tabulations",
          "reformater en 4 espaces (l\'IDE le fait avec Tab)"],
         ["Fonction inconnue « Afficher »",
          "majuscule mise par erreur",
          "les noms de fonctions sont en minuscules : afficher"]],
        [5.5 * cm, 5.5 * cm, 6 * cm])
h2("Conditions et boucles")
code("""si temperature > 30 alors
    allumer_pin(VENTILO)
sinon
    eteindre_pin(VENTILO)
fin

tantque lire_pin(BOUTON) == 0 faire
    attendre(10)
fin

pour i de 1 à 10 faire          # « pas 2 » pour sauter de 2 en 2
    afficher(i)
fin

pour i de 10 à 0 pas -2 faire   # à rebours : 10, 8, 6, 4, 2, 0
    afficher(i)
fin""")
h2("Fonctions")
code("""fonction moyenne(a, b)
    retourner (a + b) / 2
fin

fonction au_demarrage()
    afficher(moyenne(12, 17))
fin""")
h2("Particularités des PIC")
puces("Nombres <b>entiers de 0 à 255</b> ; les calculs se font modulo 256 "
      "(200 + 100 donne 44). Garde tes calculs sous 256.",
      "Broches par leur nom : <font face='DVM'>RA0…RE2</font>, "
      "<font face='DVM'>RB0…RB7</font> (« pin N » = RBN) ; 12F : "
      "<font face='DVM'>GP0…GP5</font>.",
      "Pas de récursion (la pile matérielle a 8 niveaux, vérifiés à la "
      "compilation). Le pas d'une boucle « pour » est une constante "
      "positive.",
      "Interruptions : <font face='DVM'>fonction au_minuterie()</font> "
      "(toutes les 10 ms) et <font face='DVM'>fonction au_front_rb0()</font> "
      "(12F : <font face='DVM'>au_front_gp2()</font>). Garde-les courtes : "
      "ni attente, ni multiplication, ni envoi série.")
h2("Particularités des PICAXE")
puces("Nombres <b>entiers de 0 à 65 535</b>, et <b>10 variables</b> au "
      "plus (paramètres de fonctions compris). Pas de nombres à virgule ni "
      "négatifs : la vérification le signale en français.",
      "Les calculs suivent les <b>règles habituelles</b> (multiplication "
      "avant addition, parenthèses) : Français'Script les découpe pour "
      "toi, car le BASIC des PICAXE calcule strictement de gauche à droite.",
      "Broches écrites entre guillemets : <font face='DVM'>\"B.0\"</font>, "
      "<font face='DVM'>\"C.3\"</font>. Le panneau « Ma carte » liste "
      "celles qui acceptent une tension (lire_adc), le PWM, et celles qui "
      "sont en entrée seule.",
      "Les boutons se câblent avec une résistance de 10 kΩ vers 0V : "
      "<font face='DVM'>lire_pin</font> donne 1 quand on appuie.",
      "<font face='DVM'>afficher</font> envoie le texte sur le câble de "
      "programmation (terminal série à 4800 bauds). Accents retirés "
      "automatiquement.",
      "Pas de récursion (une fonction ne peut pas s'appeler elle-même).")
code("""#cible PICAXE-18M2

LED = "B.1"
BOUTON = "C.1"

fonction au_demarrage()
    configurer_pin(LED, SORTIE)
fin

fonction au_toujours()
    si lire_pin(BOUTON) == 1 alors
        allumer_pin(LED)
    sinon
        eteindre_pin(LED)
    fin
fin""")
h2("Particularités des cartes Linux")
puces("La carte fait tourner Linux : nombres à virgule, textes, listes et "
      "<b>fenêtres</b> (sur l'écran branché à la carte) marchent comme sur PC.",
      "Broches : le <b>numéro sur le connecteur 40 broches</b> (1 à 40), le même "
      "pour toutes les cartes : <font face='DVM'>LED = 11</font>. Le nom de la "
      "carte marche aussi, entre guillemets : <font face='DVM'>\"GPIO17\"</font> "
      "(Raspberry Pi), <font face='DVM'>\"PA7\"</font> (Orange Pi).",
      "Les broches d'alimentation (3V3, 5V, GND) sont refusées à la "
      "vérification, avec leur nom.",
      "Logique <b>3,3 V</b> : jamais de 5 V sur une entrée. Les entrées ont un "
      "tirage interne à 1 : un bouton se câble entre la broche et la masse "
      "(appui = 0).",
      "<b>Pas d'entrée analogique</b> : <font face='DVM'>lire_adc</font> "
      "n'existe pas sur ces cartes.",
      "PWM <b>logiciel</b> (<font face='DVM'>configurer_pwm</font>, "
      "<font face='DVM'>regler_pwm</font>) : bien pour une LED ou un petit "
      "moteur, pas assez précis pour un servomoteur.",
      "Le panneau « Ma carte » liste les broches libres et celles qui ont "
      "aussi un autre rôle (I2C, série, SPI).")
code("""#cible RaspberryPi-400

LED = 11          # GPIO17, avec une résistance de 330 ohms
BOUTON = 13       # GPIO27, bouton vers la masse

fonction au_demarrage()
    configurer_pin(LED, SORTIE)
    configurer_pin(BOUTON, ENTREE)
fin

fonction au_toujours()
    si lire_pin(BOUTON) == 0 alors
        allumer_pin(LED)
    sinon
        eteindre_pin(LED)
    fin
    attendre(20)
fin""")
h2("Particularités du micro:bit")
puces("Deux versions : <b>micro:bit v1</b> (nRF51822, 16 Ko RAM) et "
      "<b>micro:bit v2</b> (nRF52833, 128 Ko RAM, micro et haut-parleur "
      "en plus). Le langage est le même ; ne change que la ligne "
      "<font face='DVM'>#cible</font>.",
      "Broches numérotées de <b>0 à 20</b> sur le rail latéral ; "
      "<font face='DVM'>allumer_pin(0)</font> allume ce qui est câblé sur "
      "la broche 0 (LED + résistance vers GND, par exemple).",
      "La <b>matrice LED 5×5</b>, les <b>boutons A/B</b>, "
      "l\'<b>accéléromètre</b> et le <b>haut-parleur</b> (v2) sont "
      "pilotés par les fonctions dédiées ci-dessous.",
      "Le micro:bit apparaît en USB comme un lecteur \"MICROBIT\". "
      "<b>F9 flashe la v2</b> automatiquement : Français'Script copie "
      "ton programme sur ce lecteur et la carte redémarre pour "
      "l\'exécuter. Pour la v1, il faut encore passer par Mu Editor "
      "(https://codewith.mu) en attendant.")

h2("Programmer le micro:bit")
p("Le micro:bit a plein de capacités qu\'aucune autre carte n\'a en "
  "standard : la matrice 5×5 de LED, deux boutons A/B, un "
  "accéléromètre, un capteur de température, et sur la v2 un "
  "haut-parleur intégré. Français\'Script fournit une fonction "
  "française pour chacune.")
h3("Matrice LED 5×5")
code('''afficher_image("coeur")           # affiche une image toute prête
led_matrice(2, 2, 9)               # allume un pixel (x, y de 0 à 4)
matrice_effacer()                  # tout éteindre''')
p("<b>Images pré-nommées</b> reconnues par "
  "<font face='DVM'>afficher_image</font> :")
puces("<b>Émotions</b> : coeur, coeur_petit, content, sourire, triste, "
      "surpris, yeux, confus, endormi, eveille",
      "<b>Réponses</b> : oui, non, coche, croix",
      "<b>Flèches</b> : fleche_haut, fleche_bas, fleche_gauche, "
      "fleche_droite",
      "<b>Animaux</b> : canard, tortue, papillon, escargot",
      "<b>Formes</b> : diamant, carreau, carre, carre_petit, triangle, "
      "cible",
      "<b>Autres</b> : maison, musique, verre, silence, faim")
p("Un nom inconnu affiche le nom en texte défilant.")
h3("Boutons A et B")
code('''si bouton_appuye("A") alors
    afficher_image("content")
fin''')
h3("Accéléromètre et gestes")
p("Chaque axe renvoie une valeur en <b>milli-g</b> : 1000 = 1 g "
  "(gravité). À plat, x ≈ 0, y ≈ 0, z ≈ -1000.")
code('''x = accelero_x()
y = accelero_y()
z = accelero_z()
si geste("shake") alors             # secouer
    afficher_image("surpris")
fin''')
p("Gestes reconnus : <font face='DVM'>shake</font>, "
  "<font face='DVM'>up</font>, <font face='DVM'>down</font>, "
  "<font face='DVM'>left</font>, <font face='DVM'>right</font>, "
  "<font face='DVM'>face up</font>, <font face='DVM'>face down</font>, "
  "<font face='DVM'>freefall</font>, <font face='DVM'>3g</font>, "
  "<font face='DVM'>6g</font>, <font face='DVM'>8g</font>.")
h3("Haut-parleur (v2 uniquement)")
code('''jouer_note(440, 300)              # la à 440 Hz pendant 300 ms
jouer_note(660, 200)              # mi''')
p("Sur la v1, l\'appel ne fait rien (pas de haut-parleur).")
h3("Autres")
code("t = temperature()                # °C (capteur CPU)")

h2("Particularités de l'ESP32 et du Pico")
puces("<font face='DVM'>LED_CARTE</font> désigne la LED soudée sur la carte "
      "(GPIO2 sur ESP32 DevKit, GP25 ou « LED » sur Pico).",
      "<font face='DVM'>lire_adc</font> renvoie 0 à 4095 sur les deux, pour "
      "qu'un programme garde ses seuils d'une carte à l'autre.")

# ─── 4 référence
h1("Autocomplétion et préemption dans l'éditeur")
p("Dans l'éditeur, dès que tu as tapé deux lettres, une liste montre ce "
  "qui existe <b>sur ta carte</b> : fonctions du langage, tes constantes "
  "et variables, tes fonctions, et les noms de broches. <b>Ctrl+Espace</b> "
  "l'ouvre à la demande. <b>↑ ↓</b> pour choisir, <b>Entrée</b> ou "
  "<b>Tab</b> pour accepter, <b>Échap</b> pour fermer.")
puces("<b>Structures toutes faites</b> : <font face='DVM'>si</font>, "
      "<font face='DVM'>pour</font>, <font face='DVM'>tantque</font>, "
      "<font face='DVM'>fonction</font>, "
      "<font face='DVM'>au_demarrage</font>, "
      "<font face='DVM'>au_toujours</font>, "
      "<font face='DVM'>au_minuterie</font> posent le squelette avec le "
      "<b>fin</b> qui va bien.",
      "<b>Aide aux paramètres</b> : après <font face='DVM'>nom(</font>, "
      "une bulle rappelle l'ordre et le type (broche, 0..100, texte, …), "
      "avec un repère sur celui que tu es en train de saisir.",
      "<b>Préemption</b> : après une ligne complète, la ligne suivante "
      "probable s'affiche en gris ; <b>Tab</b> l'accepte, <b>Échap</b> ou "
      "frappe l'efface. Quelques suites reconnues : "
      "<font face='DVM'>configurer_pwm</font> → "
      "<font face='DVM'>regler_pwm</font>, "
      "<font face='DVM'>creer_afficheur_ht1621</font> → "
      "<font face='DVM'>afficher_nombre</font>, "
      "<font face='DVM'>demarrer_comptage</font> → "
      "<font face='DVM'>lire_comptage</font>, "
      "<font face='DVM'>WiFi_connecter</font> → "
      "<font face='DVM'>afficher(WiFi_adresse_ip())</font>.",
      "<b>Rien</b> qui n'existe pas sur ta carte n'est proposé (pas de "
      "creer_fenetre sur PIC, pas de WiFi sur un Pico sans WiFi…).")
image("saisie_liste.png", "La liste des propositions filtrée par « rem » "
      "sur ESP32, avec la description du choix.", 15 * cm)
image("saisie_aide.png", "L'aide aux paramètres pendant la saisie d'un "
      "appel : le repère ◆…◆ pointe le paramètre en cours.", 15 * cm)
image("saisie_preemption.png", "Ligne suivante proposée en gris : Tab "
      "l'accepte.", 15 * cm)

h1("4. Les fonctions, cible par cible")
p("Table tirée du catalogue du logiciel lui-même. ● = disponible. "
  "Colonnes : <b>PC</b> ; <b>ESP</b> = ESP32 DevKit / C3 ; <b>Pico</b> = "
  "Pico W (le Pico sans WiFi n'a pas les fonctions réseau) ; <b>Écr.</b> = "
  "ESP32 JC3248W535 à écran tactile ; <b>µbit</b> = BBC micro:bit v2 "
  "(la v1 a les mêmes fonctions natives) ; <b>P16</b> = PIC16F877A "
  "(le 16F84A n'a ni ADC, ni PWM, ni liaison série ; le 628A n'a pas "
  "d'ADC) ; <b>P12</b> = PIC12F675 ; <b>PXE</b> = PICAXE 18M2 ; "
  "<b>Lnx</b> = carte Linux (Raspberry Pi, Orange Pi).")
noms = [n for n, _ in CIBLES_REF]
for titre, liste in GROUPES:
    h2(titre)
    lignes = []
    for f in liste:
        sig, role = FONCTIONS[f]
        lignes.append([esc(sig), esc(role)] +
                      ["●" if f in DISPO[n] else "" for n in noms])
    tableau(["Fonction", "Rôle"] + noms, lignes,
            [5.0 * cm, 6.6 * cm] + [0.9 * cm] * len(noms), mono_col0=True,
            centre_depuis=2)

# ─── 5 blocs
h1("5. Le mode Blocs (Ctrl+2)")
image("blocs.png", "Le variateur Pico transcrit en blocs en entrant dans le "
      "mode Blocs ; le code correspondant s'écrit à droite.")
h2("Voir un programme en blocs")
p("En entrant dans le mode Blocs, le programme de l'éditeur est "
  "<b>transcrit automatiquement</b> (le bouton <b>⇥ Transcrire le code de "
  "l'éditeur</b> le refait à la demande). Chaque fonction devient un "
  "chapeau (« Quand ça démarre », « Fonction nom() »), les constantes vont "
  "dans « Début du programme », les « si », « sinon », « tant que », "
  "« pour » deviennent des blocs en C qui englobent leur contenu. Ce qui "
  "n'a pas de bloc dédié devient un bloc « Code » : rien n'est perdu.")
note("La transcription est vérifiée : pour chaque exemple, le programme "
     "retranscrit se compile exactement comme l'original (même .hex sur "
     "PIC). Seuls les commentaires ne sont pas repris.")
h2("Construire avec les blocs")
puces("À gauche, les <b>catégories</b> (Événements, Broches, Entrées, "
      "Contrôle, Temps, Maths, Variables, Fonctions) ; au milieu, la "
      "palette : <b>clique</b> un bloc pour le poser.",
      "<b>Glisse</b> les blocs sous un événement (« Quand ça démarre », "
      "« Quand ça tourne ») : ils s'aimantent. Les blocs « si », « tant "
      "que », « pour » peuvent en contenir d'autres.",
      "<b>Clic droit</b> sur un bloc : modifier ses valeurs, ou le "
      "supprimer.",
      "<b>⇤ Envoyer vers l'éditeur</b> copie le programme dans l'éditeur "
      "(nouveau fichier, non enregistré).")


# ─── 6 nœuds
h1("6. Le mode Nœuds (Ctrl+5)")
image("noeuds.png", "L'exemple « compteur » sur ESP32 : deux boutons, un "
      "compteur, un voyant qui clignote à l'objectif, un potentiomètre qui "
      "règle une LED. À droite, le réglage du nœud choisi.")
p("Le mode Nœuds construit un programme <b>comme un schéma</b> : chaque "
  "nœud est une petite boîte (une entrée, une porte ET, un compteur, une "
  "sortie…), et des <b>fils</b> transportent les valeurs d'une boîte à "
  "l'autre. Il n'y a rien à écrire : le programme Français'Script "
  "correspondant s'écrit tout seul dans l'onglet <b>Code</b>. Vérifier, "
  "Simuler, Montage, Câblage et l'envoi à la carte marchent donc comme "
  "d'habitude, <b>sur toutes les cartes</b> (PC excepté).")
h2("Construire")
puces("À gauche, la <b>palette</b> rangée par couleur : Entrées (bleu), "
      "Logique (violet), Calcul (vert d'eau), Mémoire et temps (orange), "
      "Sorties (rouge). <b>Clique</b> un nœud pour le poser.",
      "Un nœud <b>grisé</b> n'existe pas sur la carte choisie (par exemple "
      "« Afficher » sur une puce sans liaison texte, ou « Entrée "
      "analogique » sur un PIC sans convertisseur).",
      "<b>Glisse</b> un nœud par son en-tête pour le déplacer ; glisse le "
      "fond pour te promener dans le schéma.",
      "Pour relier : <b>pars d'une pastille de droite</b> (une sortie) et "
      "lâche sur une <b>pastille de gauche</b> (une entrée). Une entrée ne "
      "reçoit qu'un seul fil ; une sortie peut en alimenter plusieurs.",
      "Pour défaire un fil : attrape-le par son bout d'arrivée et lâche-le "
      "dans le vide, ou clique-le puis <b>Supprimer</b>.",
      "<b>Clic droit</b> sur un nœud : Dupliquer ou Supprimer.",
      "En bas : <b>Annuler</b>, <b>Rétablir</b>, le zoom (−, +, ou la "
      "molette) et <b>Tout voir</b> qui recadre le schéma.")
h2("Régler un nœud")
p("Clique un nœud : ses réglages s'affichent à droite (broche, durée, "
  "seuil, objectif…). Valide une case avec Entrée ou en cliquant ailleurs. "
  "Le réglage principal est rappelé en jaune en bas du nœud. Sans nœud "
  "choisi, le panneau donne la <b>cadence</b> : le schéma est recalculé "
  "toutes les 20 ms par défaut.")
h2("Les nœuds")
tableau(["Nœud", "Ce qu'il fait"],
        [["Entrée", "Lit un bouton ou un capteur tout-ou-rien. Réglage "
          "« Appuyé quand la broche vaut » : 0 si le bouton relie à la "
          "masse (tirage interne)."],
         ["Entrée analogique", "Lit un potentiomètre ou une LDR (0–4095 "
          "sur ESP32, 0–1023 ailleurs). Sur PIC, indique AN0, AN1…"],
         ["Valeur fixe", "Un nombre constant (seuil, consigne)."],
         ["Clignotant", "Passe de 0 à 1 et de 1 à 0 à la période réglée."],
         ["ET / OU / NON", "Les portes logiques classiques."],
         ["Comparer", "Vaut 1 si A est plus grand, plus petit, égal… à B ou "
          "au seuil réglé."],
         ["Opération", "+, −, ×, ÷, le plus petit, le plus grand."],
         ["Mise à l'échelle", "Change de gamme : 0–4095 devient 0–100, par "
          "exemple. Les valeurs hors gamme sont bornées."],
         ["Front montant", "Une impulsion d'un tour quand l'entrée passe de "
          "0 à 1 (un appui = un seul comptage)."],
         ["Compteur", "Compte, décompte, remise à 0 ; « Atteint » vaut 1 à "
          "partir de l'objectif."],
         ["Minuterie", "Démarre sur un front, reste à 1 pendant la durée ; "
          "« Reste » donne le temps restant en ms."],
         ["Retard", "Recopie l'entrée après un délai."],
         ["Télérupteur", "Chaque appui inverse la sortie."],
         ["Mémoire", "Mise à 1 par « Mettre à 1 », à 0 par « Remettre à 0 » "
          "(la remise à 0 est prioritaire)."],
         ["Sortie", "Allume ou éteint une LED, un relais."],
         ["Sortie variable (PWM)", "Règle une LED ou un moteur de 0 à "
          "100 %."],
         ["Afficher", "Écrit la valeur dans les messages quand elle "
          "change."]],
        [4.2 * cm, 12.8 * cm])
h2("Le programme produit")
p("Le bouton <b>Voir le programme produit</b> ouvre l'onglet Code : chaque "
  "nœud y est un petit paragraphe commenté, calculé dans l'ordre des fils, "
  "des entrées vers les sorties. Le schéma est rangé dans la dernière ligne "
  "du fichier (<font face='DVM'># @noeuds …</font>) : en rouvrant le "
  "fichier, le mode Nœuds le retrouve tel quel.")
note("Le texte du programme est <b>réécrit à chaque changement</b> du "
     "schéma. Si tu ouvres le mode Nœuds sur un programme écrit à la main, "
     "FS te demande la permission avant de le remplacer. Les durées sont "
     "comptées en tours de boucle : sur PIC et PICAXE, les nombres restent "
     "ainsi petits.")
note("Un fil qui ferait une boucle (la sortie d'un nœud qui revient sur "
     "lui-même) est refusé : pour mémoriser un état, utilise les nœuds "
     "Mémoire, Télérupteur ou Compteur.")
h2("Trois exemples pour démarrer")
puces("<b>noeuds_compteur_esp32</b> : le schéma de l'image ci-dessus.",
      "<b>noeuds_veilleuse_picaxe</b> (14M2) : un bouton allume et éteint "
      "une lampe ; dans le noir, la LDR l'allume 5 secondes.",
      "<b>noeuds_minuterie_escalier_raspberry</b> (Pi 400) : minuterie "
      "d'escalier de 30 secondes, un voyant clignote les 5 dernières.")


# ─── 6 designer VB
h1("7. Le Designer de fenêtres (PC, Ctrl+3)")
image("designer_vb.png", "La calculatrice d'exemple ouverte dans le "
      "Designer : boîte à outils, fenêtre, propriétés du bouton « = ».")
h2("Dessiner")
puces("Clique un <b>outil</b> (18 éléments : étiquette, bouton, champ et "
      "zone de texte, case, radio, listes, tableau, compteur, curseur, "
      "barre, image, toile, cadre, séparateur, menu, minuterie), puis "
      "<b>clique dans la fenêtre</b>. Double-clic sur un outil = le poser "
      "directement.",
      "<b>Glisser</b> déplace ; les <b>poignées violettes</b> "
      "redimensionnent ; les <b>flèches</b> ajustent au pixel près (Maj = "
      "8 px) ; <b>Suppr</b> efface. Devant / Derrière règlent l'empilement.",
      "À droite : les <b>propriétés</b> (texte, position, taille, police, "
      "couleurs, actif) ; sans sélection, celles de la fenêtre.",
      "Menus et minuteries, invisibles, apparaissent sous la fenêtre.")
h2("Programmer les événements")
p("<b>Double-clic sur un bouton</b> (ou « Écrire le code de l'événement ») : "
  "l'éditeur s'ouvre dans sa fonction, prête à remplir, comme en Visual "
  "Basic.")
code("""fonction au_clic_bouton_ok()
    n = lire_valeur(champ_age)          # nombre si c'est un nombre
    changer_texte(resultat, "Dans 10 ans : " + (n + 10))
fin""")
h2("L'aller-retour avec le code")
puces("Le Designer et l'éditeur sont <b>synchronisés</b> : chaque "
      "modification se voit aussitôt dans le code.",
      "Il ne réécrit que le bloc « Interface » du programme ; tes fonctions "
      "ne sont <b>jamais</b> modifiées.",
      "Un programme existant, même écrit à la main, s'ouvre dans le "
      "Designer ; ce qu'il ne sait pas représenter est gardé tel quel. Un "
      "programme qui contient une erreur n'est pas modifié.",
      "La vue est construite avec le code qui s'exécute au lancement : "
      "F9 montre exactement ce que tu as dessiné.")

# ─── 7 écran
h1("8. Le Designer d'écran tactile (JC3248W535)")
image("designer_ecran.png", "L'exemple de régie lumière ouvert dans le "
      "Designer d'écran : rendu par le même moteur que l'aperçu F6.")
puces("Avec la cible <b>ESP32-JC3248W535</b>, Ctrl+3 ouvre ce Designer : "
      "étiquette, bouton, curseur, interrupteur, jauge, barre, voyant, carte.",
      "Clique un widget de la palette, glisse-le sur l'écran 320 × 480, "
      "règle ses propriétés à droite.",
      "Comme le Designer de fenêtres, il est <b>synchronisé</b> avec "
      "l'éditeur : il relit l'écran de ton programme (même écrit à la "
      "main) et ne réécrit que son bloc « Interface ». Tes fonctions, et "
      "tout ce qu'il ne sait pas représenter, sont conservés.",
      "Bouton, curseur, interrupteur : la propriété <b>Fonction "
      "d'action</b> donne le nom de la fonction appelée ; <b>✎ Écrire le "
      "code de l'action</b> ouvre l'éditeur dedans.",
      "F6 pour l'essayer, F9 pour la carte.")

# ─── 8 montage
h1("9. Le mode Montage : simuler sans matériel")
image("montage.png", "Le variateur PIC16F877A en simulation : potentiomètre "
      "tourné, LED PWM allumée, sondes et terminal à droite.")
p("Avec une cible <b>PIC, ESP32 ou Pico</b>, Ctrl+3 ouvre une platine "
  "d'essai : la puce ou la carte avec son vrai brochage et, "
  "pour chaque broche utilisée, son composant câblé (LED + résistance, "
  "bouton, potentiomètre, capteur de roue, afficheurs HT1621). Rien à "
  "dessiner : le montage est déduit du programme.")
puces("<b>▶ Simuler</b> : le vrai programme tourne (PIC : le .hex "
      "instruction par instruction ; ESP32 / Pico : le MicroPython).",
      "Les <b>LED</b> s'allument (en PWM, leur luminosité suit le %).",
      "<b>Clic</b> sur un bouton : appuyé tant que tu tiens la souris.",
      "<b>Glisser</b> vers le haut ou le bas : tourner un potentiomètre, "
      "régler le capteur d'impulsions.",
      "À droite, les <b>sondes</b> (valeurs en direct) et le "
      "<b>terminal</b>.",
      "Hors simulation, glisser un composant le déplace. <b>↻ Relire le "
      "code</b> reprend le programme de l'éditeur.")

# ─── 9 câblage
h1("10. Le schéma de câblage (Ctrl+4)")
image("cablage.png", "Le trip ESP32 : capteur, bouton, deux afficheurs "
      "HT1621, nomenclature et vérifications.")
puces("Le schéma est <b>déduit du programme</b> : broches utilisées, "
      "composants (résistance de LED, résistance de tirage du bouton, "
      "potentiomètre, découplage…) avec leurs valeurs et codes couleur.",
      "La <b>nomenclature</b> (BOM) et les <b>vérifications</b> (broche "
      "d'entrée seule utilisée en sortie, ADC impossible sur une broche, "
      "tension…) sont à droite.",
      "Exports : schéma PostScript, nomenclature CSV, liste des connexions.")

# ─── 10 simulation F6
h1("11. L'aperçu F6")
p("<b>F6</b> ouvre une fenêtre de simulation rapide, sans quitter "
  "l'éditeur.")
image("f6_pic.png", "F6 sur PIC : la puce avec ses LED et boutons, les "
      "curseurs analogiques, le terminal série, l'EEPROM.", 13 * cm)
image("f6_picaxe.png", "Simuler sur PICAXE : sorties, entrées, "
      "terminal série.", 13 * cm)
image("f6_ecran.png", "F6 sur l'écran tactile : on touche l'écran à la "
      "souris.", 9 * cm)
puces("PIC : simulation au cycle près, en temps réel ; si le programme est "
      "trop lourd, la fenêtre le signale.",
      "ESP32 / Pico sans écran : broches, potentiomètre, impulsions, "
      "afficheurs HT1621 ; écran tactile : widgets à toucher.",
      "<b>micro:bit</b> : la carte est dessinée avec sa matrice LED 5×5, "
      "les boutons A et B cliquables (ils deviennent rouges quand pressés), "
      "et l\'affichage en temps réel de l\'accéléromètre.",
      "<b>PICAXE</b> : la puce simulée exécute le vrai BASIC produit : "
      "LED de sortie, boutons d'entrée (appui ou « maintenu »), curseurs "
      "pour les tensions, barres PWM, terminal ; vitesse ×1 à ×10.",
      "Les simulateurs sont <b>stricts</b> : une erreur dans l\'aperçu serait "
      "une erreur sur la carte.")
h2("Piloter le micro:bit simulé")
p("Dans la fenêtre F6 sur cible micro:bit, quatre gestes sont possibles :")
puces("<b>Clic gauche</b> sur le bouton A ou B : appuie sur le bouton.",
      "<b>Clic droit</b> sur la carte : déclenche un geste "
      "<font face='DVM'>shake</font> (secousse) pendant 500 ms.",
      "<b>Flèches ← → ↑ ↓</b> : inclinent la carte (500 milli-g sur "
      "l\'axe correspondant). Utile pour tester le niveau à bulle.",
      "La <b>matrice LED</b> réagit en direct : chaque LED s\'allume "
      "en rouge selon sa luminosité 0-9, comme sur la vraie carte.")

# ─── 11 compiler / flasher
h1("12. Compiler et flasher")
tableau(["Touche", "Action"],
        [["F5", "✔ Vérifier : vérifie le programme et écrit le fichier "
          "produit (.py pour PC / ESP32 / Pico, .asm + .hex pour PIC, "
          ".bas pour PICAXE). Le résultat est dans l'onglet Code produit."],
         ["F9", "Compiler + exécuter (PC) ou envoyer / flasher sur la "
          "carte."],
         ["Ctrl+F2", "Arrêter le programme en cours (PC, ESP32, Pico)."],
         ["F6", "Aperçu sans matériel."]],
        [2.2 * cm, 14.8 * cm])
h2("PC")
p("F9 lance le programme (console ou fenêtre). Ce qu'il affiche arrive "
  "dans la console de l'IDE.")
h2("ESP32 et JC3248W535")
puces("<b>Une seule fois</b> : Compilation → <b>ESP32 / Pico : installer "
      "MicroPython…</b> avec le fichier .bin de micropython.org (ESP32). "
      "Pour la JC3248W535, le firmware avec LVGL est téléchargé et vérifié "
      "automatiquement, puis gardé pour un usage hors ligne.",
      "Pilote USB selon la puce de la carte : CP210x (Silicon Labs) ou "
      "CH340 / CH9102 (WCH).",
      "<b>F9</b> : envoie le programme (main.py vérifié), redémarre la "
      "carte et affiche sa sortie en direct. Le port est choisi "
      "automatiquement s'il n'y a qu'une carte ; sinon une fenêtre le "
      "demande (« Autre port » pour taper COM5…).",
      "« Port déjà utilisé » : ferme Thonny, Arduino IDE ou tout moniteur "
      "série.")
h2("Raspberry Pi Pico")
puces("<b>Une seule fois</b> : télécharge le .uf2 de ta carte sur "
      "micropython.org (RPI_PICO, RPI_PICO_W, RPI_PICO2, RPI_PICO2_W). "
      "Débranche le Pico, <b>maintiens BOOTSEL</b> et rebranche-le : un "
      "lecteur « RPI-RP2 » (ou « RP2350 ») apparaît. Compilation → "
      "<b>installer MicroPython…</b> copie le fichier ; le Pico redémarre.",
      "Aucun pilote à installer. Ensuite, <b>F9</b> comme pour l'ESP32.")
h2("Carte Linux (Raspberry Pi, Orange Pi)")
image("linux_envoi.png", "Envoyer à la carte : l'adresse, l'utilisateur, "
      "les deux réglages à faire une seule fois, puis l'envoi.", 12 * cm)
p("La carte et le PC sont sur le même réseau. L'envoi passe par SSH, déjà "
  "intégré à Windows 10 et 11 : rien à installer sur le PC.")
puces("<b>Sur la carte, une seule fois</b> : installer le système (Raspberry "
      "Pi OS ; Armbian pour l'Orange Pi), activer SSH (Raspberry Pi : "
      "<font face='DVM'>sudo raspi-config</font> › Interface › SSH) et noter "
      "son adresse (ex. 192.168.1.42, ou <font face='DVM'>raspberrypi.local</font>).",
      "Bouton vert <b>Envoyer à la carte (réseau)</b> : indique l'adresse et "
      "l'utilisateur.",
      "<b>① Associer ce PC à la carte</b> (une seule fois) : une fenêtre noire "
      "demande le mot de passe de la carte ; ensuite il n'est plus demandé.",
      "<b>② Préparer la carte</b> (une seule fois) : installe la bibliothèque "
      "des broches et donne les droits d'accès. Redémarre ensuite la carte.",
      "<b>Envoyer et lancer</b> : le programme est copié dans "
      "<font face='DVM'>~/francais_script/</font> et lancé ; ce qu'il affiche "
      "arrive dans les Messages. <b>■ Arrêter</b> l'arrête sur la carte.",
      "Un programme avec fenêtre s'affiche sur l'écran branché à la carte.",
      "<b>▶ Simuler</b> lance le programme sur le PC : chaque changement de "
      "broche s'affiche dans les Messages. Le mode <b>Montage</b> dessine le "
      "connecteur et rend LED et boutons vivants.")
h2("PICAXE")
image("picaxe_preparer.png", "Préparer pour la puce : le programme BASIC "
      "à copier ou enregistrer.", 13 * cm)
puces("Le bouton vert devient <b>Préparer pour la puce</b>. Il ouvre une "
      "fenêtre avec le programme BASIC et deux boutons : <b>Copier le "
      "programme</b> et <b>Enregistrer le .bas</b>.",
      "Ouvre ton logiciel de programmation PICAXE, colle le programme ou "
      "ouvre le fichier .bas, branche le câble (jack 3,5 mm vers USB) et "
      "lance le transfert. La ligne <font face='DVM'>#picaxe 18m2</font> "
      "en tête choisit la bonne puce.",
      "Le circuit de programmation (jack, résistances 22 kΩ et 10 kΩ) reste "
      "câblé en permanence sur la broche d'entrée de programmation.")
h2("PIC avec le PICkit 3")
puces("Il faut <b>MPLAB X v6.20</b> avec l'IPE (page d'archives de "
      "Microchip). Les versions 6.25 et suivantes ne gèrent plus le "
      "PICkit 3 ; les deux peuvent cohabiter, Français'Script choisit la "
      "bonne. Vérification : Compilation → <b>PIC : vérifier MPLAB X / "
      "PICkit 3</b>.",
      "Ferme MPLAB X IDE et IPE avant F9.",
      "<b>F9</b> compile, programme, vérifie, puis relâche le reset : le "
      "programme démarre aussitôt.",
      "Montage sans alimentation propre : coche <b>PIC : alimenter le "
      "montage par le PICkit (5 V)</b> (30 mA au plus).",
      "L'assemblage est intégré : ni MPASM ni gputils à installer.")
tableau(["PICkit 3", "1", "2", "3", "4", "5"],
        [["Signal", "MCLR/VPP", "VDD", "VSS", "PGD", "PGC"],
         ["16F84A, 628A, 648A", "4", "14", "5", "13 (RB7)", "12 (RB6)"],
         ["16F877A", "1", "11 ou 32", "12 ou 31", "40 (RB7)", "39 (RB6)"],
         ["12F629, 675, 683", "4", "1", "8", "7 (GP0)", "6 (GP1)"]],
        [4 * cm] + [2.6 * cm] * 5)
p("La flèche du connecteur du PICkit indique la broche 1. En cas d'échec, "
  "la console donne la cause et la solution (PICkit non détecté, montage "
  "non alimenté, PIC non vu, mauvais PIC, vérification échouée).")

# ─── 12 dépannage
h1("13. L'Assistant IA (Ctrl+I)")
p("Français'Script embarque un assistant qui peut te générer du "
  "code à partir d'une description en français. C'est utile quand "
  "tu sais ce que tu veux faire mais pas encore quelles fonctions "
  "combiner.")
p("Ouvre-le avec le raccourci <b>Ctrl+I</b> ou en cliquant sur le "
  "bouton violet <font face='DVM'>✨ Assistant</font> en haut à "
  "droite (ou menu Outils). Une boîte s'ouvre : décris ce que tu veux, "
  "clique sur <font face='DVM'>▶ Demander</font>, et l'IA te "
  "renvoie du code Français'Script prêt à insérer avec le bouton "
  "<font face='DVM'>↓ Insérer dans l'éditeur</font>.")
h2("Choisir un fournisseur d'IA")
p("Français'Script parle à six fournisseurs différents ; tu choisis "
  "celui qui te convient dans <b>Préférences → Assistant IA</b> "
  "(bouton ⚙ en haut du dialogue) :")
tableau(["Fournisseur", "Prix", "Ce qu'il faut faire"],
        [["Google Gemini", "gratuit, 1 500 requêtes/jour",
          "Compte Google ; clé sur aistudio.google.com/apikey."],
         ["Groq (Llama, Qwen)", "gratuit, palier généreux",
          "Compte Groq ; clé sur console.groq.com/keys."],
         ["Mistral", "gratuit puis payant",
          "Français natif, données en Europe ; console.mistral.ai."],
         ["Anthropic (Claude)", "5 $ offerts puis payant",
          "Excellente qualité de code ; console.anthropic.com."],
         ["OpenAI (GPT)", "payant (5 $ mini)",
          "platform.openai.com/api-keys."],
         ["Ollama (local)", "gratuit, hors ligne",
          "Installe Ollama et un modèle (qwen2.5-coder:7b) ; "
          "demande 8 Go de RAM libre."]],
        [4 * cm, 4.5 * cm, 8.5 * cm])
p("Le fournisseur proposé par défaut est <b>Gemini</b> parce que "
  "son palier gratuit est le plus large et n'exige pas de carte "
  "bancaire. Pour tester en 3 minutes : va sur "
  "aistudio.google.com/apikey, connecte-toi, clique sur "
  "« Create API key », copie la clé, colle-la dans les préférences "
  "de Français'Script.")
p("Les clés sont stockées <b>obscurcies</b> dans "
  "%APPDATA%/FrancaisScript/preferences.json, pas en clair.")
h2("Deux modes de réponse")
p("Dans la boîte, une liste déroulante <b>Mode</b> propose :")
puces("<b>expliquer</b> : l'IA écrit d'abord 2-4 phrases en français "
      "expliquant à quoi sert le programme, puis donne le code avec "
      "des commentaires. C'est le meilleur mode pour apprendre.",
      "<b>coder</b> : l'IA renvoie seulement le code, sans explication. "
      "Utile quand tu sais déjà ce que tu fais et veux du texte à "
      "coller directement.")
h2("La vérification automatique")
p("Chaque fois que l'IA propose du code, Français'Script le "
  "<b>compile silencieusement</b> pour vérifier qu'il tient debout. "
  "Si ça ne compile pas, FS renvoie l'erreur à l'IA en lui demandant "
  "de corriger, jusqu'à 2 fois. Ce qui apparaît dans la boîte est "
  "donc du code qui compile pour la cible en cours — ou, si l'IA "
  "n'y arrive pas après 3 essais, tu as un bandeau jaune qui te "
  "prévient.")
h2("Ce que l'IA sait de ton projet")
p("À chaque requête, Français'Script envoie au modèle un préambule "
  "invisible qui donne :")
puces("la <b>syntaxe</b> de Français'Script (structures, mots-clés, "
      "règles particulières comme l'absence de « sinon si ») ;",
      "la <b>cible en cours</b> (ESP32, PIC16F877A, micro:bit v2…) ;",
      "la <b>liste des fonctions natives</b> disponibles pour cette "
      "cible spécifiquement (pas WiFi si tu es sur un PIC, pas "
      "afficher_image si tu es sur un ESP32) ;",
      "les <b>contraintes</b> matérielles (0..255 sur PIC, pas de "
      "récursion sur PIC, jouer_note silencieux sur micro:bit v1).")
p("Ça évite au modèle de te proposer <font face='DVM'>printf</font> "
  "(qui n'existe pas dans FS) ou <font face='DVM'>creer_lcd_i2c</font> "
  "sur un PIC (qui ne le supporte pas).")
h2("Conseils d'utilisation")
puces("Sois précis dans le prompt : « fais clignoter la LED sur "
      "GPIO 2 toutes les 500 ms » vaut mieux que « fais un truc "
      "avec la LED ».",
      "Change la cible dans la barre du haut <b>avant</b> d'ouvrir "
      "la boîte, pour que l'IA sache pour quelle carte elle génère.",
      "Si le code proposé ne t'aide pas exactement, relance avec une "
      "précision : « tu peux ajouter un bouton pour arrêter le "
      "clignotant ? » — l'IA repart de ton nouveau prompt (chaque "
      "requête est indépendante des précédentes).",
      "L'IA se trompe parfois : relis toujours le code avant de le "
      "flasher sur du vrai matériel.")

h1("14. Dépannage")
tableau(["Symptôme", "Cause probable", "Que faire"],
        [["« Aucune carte détectée »", "câble USB de charge seule, ou "
          "pilote manquant", "Autre câble ; pilote CP210x ou CH340 ; ou "
          "taper le port dans « Autre port »."],
         ["ESP32 : rien ne se passe après F9", "MicroPython absent",
          "Compilation → installer MicroPython."],
         ["Pico : pas de lecteur RPI-RP2", "BOOTSEL non maintenu",
          "Débrancher, maintenir BOOTSEL, rebrancher."],
         ["PIC : « PICkit 3 non détecté »", "MPLAB X ≥ 6.25, ou IPE ouvert",
          "Installer la 6.20 ; fermer MPLAB X."],
         ["PIC : « montage non alimenté »", "pas de 5 V sur le PIC",
          "Alimenter, ou cocher l'alimentation par le PICkit."],
         ["PIC : valeurs bizarres", "calcul au-delà de 255",
          "Découper le calcul (ex. diviser avant de multiplier)."],
         ["Bouton sans effet", "entrée « en l'air »",
          "Résistance de tirage 10 kΩ vers +V (voir Câblage)."],
         ["Afficheur HT1621 incohérent", "module alimenté en 5 V avec une "
          "carte 3,3 V", "Alimenter le module en 3,3 V."],
         ["Texte coupé dans l'IDE", "ancienne version",
          "Utiliser la dernière FrancaisScript.exe."],
         ["« Virus détecté » au téléchargement", "faux positif des "
          "programmes Python empaquetés", "Vérifier l'empreinte SHA-256 "
          "(guide), puis Autoriser dans Sécurité Windows."],
         ["PICAXE : « trop de variables »", "plus de 10 variables "
          "(paramètres compris)", "Regrouper les calculs, réutiliser une "
          "variable."],
         ["Carte Linux : « la carte refuse la connexion »", "PC pas encore "
          "associé", "Envoyer à la carte › ① Associer ce PC à la carte."],
         ["Carte Linux : « accès aux broches refusé »", "droits gpio absents",
          "② Préparer la carte, puis redémarrer la carte."],
         ["Carte Linux : « la carte ne répond pas »", "adresse fausse, carte "
          "éteinte ou autre réseau", "Vérifier l'adresse (box internet, "
          "commande hostname -I sur la carte)."],
         ["PICAXE : valeur bizarre", "calcul au-delà de 65 535",
          "Diviser avant de multiplier (ex. valeur * 49 / 500)."],
         ["Doute général", "", "FrancaisScript.exe --diagnostic"]],
        [4.3 * cm, 5 * cm, 7.7 * cm])

# ─── 13 annexe
h1("15. Aide-mémoire")
tableau(["Raccourci", "Action"],
        [["Ctrl+N / Ctrl+O / Ctrl+S", "Nouveau projet / Ouvrir / "
          "Sauvegarder"],
         ["Ctrl+1 … Ctrl+5", "Éditeur, Blocs, Designer, Câblage, Nœuds"],
         ["F5 / F9 / F6", "Compiler / Compiler + Flasher / Aperçu"],
         ["Ctrl+F2", "Arrêter le programme"],
         ["Designer : flèches, Maj+flèches, Suppr", "Déplacer (1 ou 8 px), "
          "effacer"],
         ["Designer : double-clic", "Écrire le code de l'événement"],
         ["Montage : clic, clic tenu, glisser", "Bouton, appui maintenu, "
          "potentiomètre"]],
        [6 * cm, 11 * cm])
h2("Limites connues")
puces("PIC : nombres de 0 à 255 ; I2C et SPI logiciels (un octet à la fois) ; sur "
      "le 877A, 96 octets de RAM utilisés sur 368 ; programmes de 2048 "
      "instructions au plus. Le PIC12F508 n'est pas encore compilé.",
      "Bluetooth : recherche d'appareils seulement (pas encore de "
      "connexion).",
      "Écran JC3248W535 : portrait uniquement.",
      "Blocs : les commentaires du programme ne sont pas repris.",
      "Nœuds : le programme produit est réécrit à chaque changement ; "
      "garde tes retouches à la main dans un autre fichier.",
      "PICAXE : 10 variables, entiers de 0 à 65 535 ; le transfert dans la "
      "puce se fait avec le logiciel de programmation PICAXE.")

doc = Doc(SORTIE)
doc.multiBuild(H)
print("✓", SORTIE)
