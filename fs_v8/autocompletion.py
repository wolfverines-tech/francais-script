"""
Français'Script — autocomplétion et préemption
==============================================

Trois niveaux, tous hors ligne :

1. Complétion des noms  : ce que tu tapes → fonctions natives de la cible,
                          tes constantes, tes variables, tes fonctions et
                          les noms de broches disponibles.
2. Structures toutes    : si/tantque/pour/fonction/#cible → le squelette
   faites                 avec le « fin » qui va bien.
3. Préemption           : selon la dernière ligne écrite, la ligne suivante
                          probable, en gris (Tab pour l'accepter).

Aide aux paramètres     : après « nom( », la signature s'affiche.

Aucune suggestion ne peut mener à un programme qui ne compile pas : ce
qui n'existe pas sur la cible choisie n'est pas proposé.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .noyau.parseur import parser as parser_fs, ErreurSyntaxique

# ═════════════════════════════════════════════════════════════════════
# CATALOGUE : signatures et rôle de chaque fonction native
# ═════════════════════════════════════════════════════════════════════

@dataclass
class Signature:
    nom: str
    parametres: list             # [(nom, type, defaut ou None)]
    role: str                    # une ligne, aide-mémoire
    exemple: str = ""

    def texte(self) -> str:
        parts = []
        for nom, _, defaut in self.parametres:
            parts.append(f"{nom}={defaut}" if defaut is not None else nom)
        return f"{self.nom}({', '.join(parts)})"


P = lambda *a: [(n, t, d) for n, t, d in a]      # noqa: E731

SIGNATURES = {
    # base
    "afficher": Signature("afficher", P(("valeur", "texte ou nombre", None)),
                          "Écrit dans la console / le terminal série",
                          'afficher("Bonjour")'),
    "attendre": Signature("attendre", P(("ms", "millisecondes", None)),
                          "Pause en millisecondes",
                          "attendre(500)"),
    "demander": Signature("demander", P(("question", "texte", None)),
                          "PC : pose une question et renvoie la réponse tapée",
                          'nom = demander("Ton nom ?")'),
    "abs": Signature("abs", P(("x", "nombre", None)), "Valeur absolue",
                     "y = abs(-7)"),
    "min": Signature("min", P(("a", "nombre", None), ("b", "nombre", None)),
                     "Le plus petit des deux"),
    "max": Signature("max", P(("a", "nombre", None), ("b", "nombre", None)),
                     "Le plus grand des deux"),
    "carre": Signature("carre", P(("x", "nombre", None)), "x × x"),
    "racine": Signature("racine", P(("x", "nombre", None)), "Racine carrée"),
    "puissance": Signature("puissance", P(("x", "nombre", None),
                                          ("n", "nombre", None)),
                           "x à la puissance n"),
    "aleatoire": Signature("aleatoire", P(("mini", "entier", None),
                                          ("maxi", "entier", None)),
                           "Entier au hasard entre mini et maxi (compris)",
                           "d = aleatoire(1, 6)"),
    # broches
    "configurer_pin": Signature("configurer_pin", P(("broche", "broche", None),
                                                    ("mode", "SORTIE ou ENTREE",
                                                     None)),
                                "Règle une broche en sortie ou en entrée",
                                "configurer_pin(LED, SORTIE)"),
    "allumer_pin": Signature("allumer_pin", P(("broche", "broche", None)),
                             "Met la broche à 1"),
    "eteindre_pin": Signature("eteindre_pin", P(("broche", "broche", None)),
                              "Met la broche à 0"),
    "basculer_pin": Signature("basculer_pin", P(("broche", "broche", None)),
                              "Inverse l'état de la broche"),
    "lire_pin": Signature("lire_pin", P(("broche", "broche", None)),
                          "Renvoie 1 (haut) ou 0 (bas)",
                          "si lire_pin(BOUTON) == 0 alors"),
    "lire_adc": Signature("lire_adc", P(("broche_ou_canal", "broche ou canal",
                                         None)),
                          "Mesure une tension (ESP32/Pico : 0..4095 ; "
                          "PIC : 0..255)",
                          "niveau = lire_adc(AN0)"),
    "configurer_pwm": Signature("configurer_pwm",
                                P(("broche", "broche PWM", None),
                                  ("frequence", "Hz", "1000")),
                                "Prépare une sortie PWM",
                                "configurer_pwm(LED_PWM, 1000)"),
    "regler_pwm": Signature("regler_pwm",
                            P(("broche", "broche PWM", None),
                              ("pourcentage", "0..100", None)),
                            "Rapport cyclique (luminosité, vitesse)",
                            "regler_pwm(LED_PWM, 75)"),
    "quand_front": Signature("quand_front",
                             P(("broche", "broche", None),
                               ("fonction", "nom de fonction", None)),
                             "Appelle la fonction à chaque appui",
                             "quand_front(BOUTON, au_appui)"),
    "demarrer_comptage": Signature("demarrer_comptage",
                                   P(("broche", "broche", None),
                                     ("anti_rebond_ms", "ms", "0")),
                                   "Compte les impulsions (capteur de roue)",
                                   "demarrer_comptage(CAPTEUR)"),
    "lire_comptage": Signature("lire_comptage", P(("broche", "broche", None)),
                               "Nombre d'impulsions comptées"),
    "remettre_comptage": Signature("remettre_comptage",
                                   P(("broche", "broche", None)),
                                   "Remet le compteur à zéro"),
    # liaisons
    "UART_envoyer": Signature("UART_envoyer",
                              P(("donnee", "texte ou octet", None)),
                              "Envoie sur la liaison série"),
    "UART_lire": Signature("UART_lire", P(),
                           "Octet reçu, ou 0 si rien (ne bloque pas)",
                           "octet = UART_lire()"),
    "I2C_init": Signature("I2C_init",
                          P(("sda", "broche", None), ("scl", "broche", None)),
                          "Prépare le bus I2C (à appeler une fois)",
                          "I2C_init(RC4, RC3)"),
    "I2C_ecrire": Signature("I2C_ecrire",
                            P(("adresse", "0..127", None),
                              ("octet", "0..255", None)),
                            "Écrit un octet sur le bus I2C",
                            "I2C_ecrire(0x40, 0x00)"),
    "I2C_lire": Signature("I2C_lire",
                          P(("adresse", "0..127", None)),
                          "Lit un octet sur le bus I2C",
                          "temp = I2C_lire(0x40)"),
    "SPI_init": Signature("SPI_init",
                          P(("mosi", "broche", None), ("sck", "broche", None),
                            ("cs", "broche", None)),
                          "Prépare le bus SPI (à appeler une fois)",
                          "SPI_init(RC5, RC3, RA5)"),
    "SPI_transfert": Signature("SPI_transfert",
                               P(("octet", "0..255", None)),
                               "Envoie un octet sur le bus SPI",
                               "SPI_transfert(0xAB)"),
    "EEPROM_ecrire": Signature("EEPROM_ecrire",
                               P(("adresse", "entier", None),
                                 ("valeur", "0..255", None)),
                               "Écrit un octet en EEPROM"),
    "EEPROM_lire": Signature("EEPROM_lire", P(("adresse", "entier", None)),
                             "Relit un octet de l'EEPROM"),
    "sauvegarder": Signature("sauvegarder", P(("nom", "texte", None),
                                              ("valeur", "nombre ou texte",
                                               None)),
                             "Garde une valeur après coupure"),
    "charger": Signature("charger", P(("nom", "texte", None),
                                      ("defaut", "nombre ou texte", "0")),
                         "Relit une valeur sauvegardée"),
    # réseau
    "WiFi_connecter": Signature("WiFi_connecter",
                                P(("reseau", "texte", None),
                                  ("mot_de_passe", "texte", None)),
                                "Connexion au WiFi (20 s au plus)"),
    "WiFi_deconnecter": Signature("WiFi_deconnecter", P(), "Coupe le WiFi"),
    "WiFi_adresse_ip": Signature("WiFi_adresse_ip", P(),
                                 "Adresse IP obtenue"),
    "OSC_destination": Signature("OSC_destination",
                                 P(("ip", "texte", None),
                                   ("port", "entier", "8000")),
                                 "Choisit le destinataire OSC"),
    "OSC_envoyer": Signature("OSC_envoyer",
                             P(("adresse", "texte", None),
                               ("valeur", "nombre ou texte", None)),
                             "Envoie un message OSC (régie son / lumière)"),
    "OSC_recevoir": Signature("OSC_recevoir",
                              P(("port", "entier", "9000")),
                              "Message OSC reçu, sans bloquer"),
    "recevoir_valeur": Signature("recevoir_valeur",
                                 P(("nom", "texte", '"LED"')),
                                 "Dernière valeur reçue par le câble pour ce nom "
                                 "(ligne « LED=1 »), 0 si rien reçu"),
    "lire_message": Signature("lire_message", P(),
                              "Prochaine ligne reçue par le câble, \"\" si "
                              "rien, sans bloquer"),
    "BLE_scan": Signature("BLE_scan", P(),
                          "Liste les appareils Bluetooth à proximité"),
    # afficheurs HT1621
    "creer_afficheur_ht1621": Signature("creer_afficheur_ht1621",
                                        P(("cs", "broche", None),
                                          ("wr", "broche", None),
                                          ("data", "broche", None)),
                                        "Afficheur LCD 6 chiffres (PDC-6X1)"),
    "afficher_nombre": Signature("afficher_nombre",
                                 P(("afficheur", "afficheur", None),
                                   ("valeur", "nombre", None),
                                   ("decimales", "0..3", "-1")),
                                 "Affiche un nombre"),
    "effacer_afficheur": Signature("effacer_afficheur",
                                   P(("afficheur", "afficheur", None)),
                                   "Éteint tous les segments"),
    "creer_afficheur_tm1637": Signature("creer_afficheur_tm1637",
                                        P(("clk", "broche", None),
                                          ("dio", "broche", None)),
                                        "Afficheur LED 4 chiffres (TM1637)",
                                        "a = creer_afficheur_tm1637(18, 19)"),
    "afficher_texte": Signature("afficher_texte",
                                P(("afficheur", "afficheur", None),
                                  ("texte", "texte 4 lettres", None)),
                                "Affiche un texte court sur un 7-segments",
                                'afficher_texte(a, "HELP")'),
    "creer_lcd_i2c": Signature("creer_lcd_i2c",
                               P(("adresse", "0x27 en général", "0x27"),
                                 ("colonnes", "16 ou 20", "16"),
                                 ("lignes", "2 ou 4", "2")),
                               "Écran LCD alphanumérique via I2C",
                               "ecran = creer_lcd_i2c(0x27, 16, 2)"),
    "lcd_ecrire": Signature("lcd_ecrire",
                            P(("ecran", "ecran", None),
                              ("ligne", "0..3", None),
                              ("colonne", "0..19", None),
                              ("texte", "texte", None)),
                            "Écrit sur l\'écran à partir de (ligne, colonne)",
                            'lcd_ecrire(ecran, 0, 0, "Bonjour")'),
    "lcd_effacer": Signature("lcd_effacer",
                             P(("ecran", "ecran", None)),
                             "Efface l\'écran"),
    # ─── micro:bit ────────────────────────────────────────────
    "afficher_image": Signature("afficher_image",
                                P(("nom", "coeur, content, oui…", None)),
                                "Affiche une image sur la matrice LED",
                                'afficher_image("coeur")'),
    "led_matrice": Signature("led_matrice",
                             P(("x", "0..4", None), ("y", "0..4", None),
                               ("luminosite", "0..9", "9")),
                             "Allume un pixel de la matrice 5×5",
                             "led_matrice(2, 2, 9)"),
    "matrice_effacer": Signature("matrice_effacer",
                                 P(),
                                 "Éteint tous les pixels de la matrice"),
    "bouton_appuye": Signature("bouton_appuye",
                               P(("bouton", '"A" ou "B"', None)),
                               "Vrai si le bouton est appuyé",
                               'si bouton_appuye("A") alors'),
    "accelero_x": Signature("accelero_x", P(),
                            "Accélération sur X en milli-g (-1024..1024)"),
    "accelero_y": Signature("accelero_y", P(),
                            "Accélération sur Y en milli-g"),
    "accelero_z": Signature("accelero_z", P(),
                            "Accélération sur Z en milli-g"),
    "geste": Signature("geste",
                       P(("nom", '"shake", "up", "down", "face up"…', None)),
                       "Vrai si le geste est en cours",
                       'si geste("shake") alors'),
    "temperature": Signature("temperature", P(),
                             "Température du CPU en °C (≈ température ambiante)"),
    "jouer_note": Signature("jouer_note",
                            P(("frequence", "Hz (440 = la)", None),
                              ("duree_ms", "ms", "200")),
                            "Joue une note (v2 uniquement)",
                            "jouer_note(440, 200)"),
    # port série du PC
    "ports_disponibles": Signature("ports_disponibles", P(),
                                   "Liste des ports série du PC"),
    "port_ouvrir": Signature("port_ouvrir",
                             P(("port", "texte", None),
                               ("vitesse", "bauds", "9600")),
                             "Ouvre un port série (vrai si réussi)"),
    "port_lire": Signature("port_lire", P(),
                           "Tout ce qui est arrivé, en texte"),
    "port_lire_ligne": Signature("port_lire_ligne", P(),
                                 "Une ligne complète (bloque)"),
    "port_lire_hexa": Signature("port_lire_hexa", P(),
                                "Octets reçus en hexadécimal"),
    "port_ecrire": Signature("port_ecrire", P(("donnee", "texte", None)),
                             "Envoie sur le port série"),
    "port_fermer": Signature("port_fermer", P(), "Ferme le port"),
}

# Fenêtres PC et écran tactile : signatures gardées courtes
def _sig(nom, params, role, exemple=""):
    SIGNATURES.setdefault(nom, Signature(nom, params, role, exemple))


_sig("creer_fenetre", P(("titre", "texte", None), ("largeur", "px", None),
                         ("hauteur", "px", None)),
     "Crée la fenêtre de l'application PC")
_sig("fermer_fenetre", P(), "Ferme l'application")
_sig("creer_etiquette", P(("texte", "texte", None), ("x", "px", None),
                          ("y", "px", None), ("taille", "px", "14")),
     "Texte affiché")
_sig("creer_bouton", P(("texte", "texte", None), ("action", "fonction", None),
                       ("x", "px", None), ("y", "px", None),
                       ("largeur", "px", None), ("hauteur", "px", None)),
     "Bouton ; action(clic)")
_sig("creer_champ_texte", P(("texte", "texte", '""'), ("x", "px", None),
                            ("y", "px", None), ("largeur", "px", None),
                            ("action", "fonction", "rien")),
     "Saisie sur une ligne")
_sig("creer_zone_texte", P(("texte", "texte", '""'), ("x", "px", None),
                           ("y", "px", None), ("largeur", "px", None),
                           ("hauteur", "px", None)),
     "Texte sur plusieurs lignes")
_sig("creer_case_a_cocher", P(("texte", "texte", None),
                              ("cochee", "vrai ou faux", "faux"),
                              ("x", "px", None), ("y", "px", None),
                              ("action", "fonction", "rien")),
     "Case oui / non")
_sig("creer_bouton_radio", P(("texte", "texte", None),
                             ("groupe", "texte", None),
                             ("x", "px", None), ("y", "px", None),
                             ("choisi", "vrai ou faux", "faux"),
                             ("action", "fonction", "rien")),
     "Un seul choix par groupe")
_sig("lire_choix", P(("groupe", "texte", None)),
     "Texte du bouton radio choisi")
_sig("creer_liste_deroulante", P(("elements", "\"a;b;c\"", None),
                                 ("x", "px", None), ("y", "px", None),
                                 ("largeur", "px", None),
                                 ("action", "fonction", "rien")),
     "Choix dans une liste")
_sig("creer_liste", P(("elements", "\"a;b;c\"", None), ("x", "px", None),
                      ("y", "px", None), ("largeur", "px", None),
                      ("hauteur", "px", None),
                      ("action", "fonction", "rien")),
     "Liste d'éléments")
_sig("creer_tableau", P(("colonnes", "\"Nom;Age\"", None), ("x", "px", None),
                        ("y", "px", None), ("largeur", "px", None),
                        ("hauteur", "px", None),
                        ("action", "fonction", "rien")),
     "Lignes et colonnes")
_sig("ajouter_ligne", P(("tableau", "widget", None), ("ligne", "\"a;b\"",
                                                       None)),
     "Ajoute une ligne au tableau")
_sig("ajouter_element", P(("widget", "widget", None), ("texte", "texte", None)),
     "Ajoute à une liste, zone de texte…")
_sig("vider", P(("widget", "widget", None)),
     "Vide une liste, un champ, une toile…")
_sig("creer_compteur", P(("mini", "entier", None), ("maxi", "entier", None),
                         ("valeur", "entier", None), ("x", "px", None),
                         ("y", "px", None), ("largeur", "px", None),
                         ("action", "fonction", "rien")),
     "Nombre avec flèches")
_sig("creer_slider", P(("mini", "entier", None), ("maxi", "entier", None),
                       ("valeur", "entier", None), ("x", "px", None),
                       ("y", "px", None), ("largeur", "px", None),
                       ("action", "fonction", "rien")),
     "Curseur")
_sig("creer_barre_progression", P(("maxi", "entier", None), ("x", "px", None),
                                  ("y", "px", None), ("largeur", "px", None),
                                  ("valeur", "entier", "0")),
     "Barre d'avancement")
_sig("creer_image", P(("fichier", "texte", None), ("x", "px", None),
                      ("y", "px", None)), "Image PNG ou GIF")
_sig("creer_cadre", P(("titre", "texte", None), ("x", "px", None),
                      ("y", "px", None), ("largeur", "px", None),
                      ("hauteur", "px", None)), "Cadre de regroupement")
_sig("creer_separateur", P(("x", "px", None), ("y", "px", None),
                           ("largeur", "px", None)),
     "Ligne horizontale")
_sig("creer_toile", P(("x", "px", None), ("y", "px", None),
                      ("largeur", "px", None), ("hauteur", "px", None),
                      ("couleur", "#RRGGBB", '"#ffffff"')),
     "Surface de dessin")
_sig("dessiner_ligne", P(("toile", "widget", None), ("x1", "px", None),
                         ("y1", "px", None), ("x2", "px", None),
                         ("y2", "px", None), ("couleur", "#RRGGBB", None),
                         ("epaisseur", "px", "1")),
     "Trace une ligne")
_sig("dessiner_rectangle", P(("toile", "widget", None), ("x", "px", None),
                             ("y", "px", None), ("largeur", "px", None),
                             ("hauteur", "px", None),
                             ("couleur", "#RRGGBB", None),
                             ("rempli", "vrai ou faux", "vrai")),
     "Trace un rectangle")
_sig("dessiner_cercle", P(("toile", "widget", None), ("x", "px", None),
                          ("y", "px", None), ("rayon", "px", None),
                          ("couleur", "#RRGGBB", None),
                          ("rempli", "vrai ou faux", "vrai")),
     "Trace un cercle")
_sig("dessiner_texte", P(("toile", "widget", None), ("x", "px", None),
                         ("y", "px", None), ("texte", "texte", None),
                         ("couleur", "#RRGGBB", '"#000000"'),
                         ("taille", "px", "12")),
     "Écrit sur la toile")
_sig("effacer_toile", P(("toile", "widget", None)), "Efface la toile")
_sig("creer_menu", P(("titre", "texte", None), ("elements", "\"a;-;b\"", None),
                     ("action", "fonction", None)), "Menu de la fenêtre")
_sig("creer_minuterie", P(("periode_ms", "ms", None), ("action", "fonction",
                                                        None),
                          ("active", "vrai ou faux", "vrai")),
     "Timer : appelle action à intervalle régulier")
_sig("demarrer_minuterie", P(("minuterie", "minuterie", None)),
     "Relance une minuterie")
_sig("arreter_minuterie", P(("minuterie", "minuterie", None)),
     "Arrête une minuterie")
_sig("afficher_message", P(("texte", "texte", None), ("titre", "texte",
                                                       '"Info"')),
     "Boîte de message")
_sig("poser_question", P(("texte", "texte", None)),
     "Question oui / non ; renvoie vrai ou faux")
_sig("demander_texte", P(("question", "texte", None),
                         ("defaut", "texte", '""')),
     "Boîte de saisie ; renvoie le texte")
_sig("choisir_fichier", P(("titre", "texte", '"Ouvrir"')),
     'Boîte « Ouvrir » ; chemin choisi ou ""')
_sig("choisir_fichier_a_enregistrer", P(("titre", "texte", '"Enregistrer"')),
     "Boîte « Enregistrer sous »")
_sig("lire_valeur", P(("widget", "widget", None)),
     "Valeur d'un widget (nombre si c'est un nombre)")
_sig("lire_texte", P(("widget", "widget", None)),
     "Texte brut tel qu'affiché")
_sig("changer_valeur", P(("widget", "widget", None),
                         ("valeur", "nombre ou texte", None)),
     "Règle la valeur")
_sig("changer_texte", P(("widget", "widget", None), ("texte", "texte", None)),
     "Change le texte affiché")
_sig("changer_police", P(("widget", "widget", None), ("taille", "px", None),
                         ("gras", "vrai ou faux", "faux")),
     "Taille et graisse du texte")
_sig("changer_couleurs", P(("widget", "widget", None),
                           ("fond", "#RRGGBB", None),
                           ("texte", "#RRGGBB", None)),
     "Couleurs")
_sig("changer_taille", P(("widget", "widget", None), ("largeur", "px", None),
                         ("hauteur", "px", None)), "Redimensionne")
_sig("deplacer", P(("widget", "widget", None), ("x", "px", None),
                   ("y", "px", None)), "Déplace")
_sig("cacher", P(("widget", "widget", None)), "Rend invisible")
_sig("montrer", P(("widget", "widget", None)), "Rend visible à nouveau")
_sig("activer", P(("widget", "widget", None),
                  ("actif", "vrai ou faux", "vrai")),
     "Active ou grise un widget")

# écran tactile
_sig("creer_ecran", P(("couleur", "#RRGGBB", '"#101018"'),
                      ("orientation", '"portrait" ou "paysage"',
                       '"portrait"')),
     "Couleur de fond et orientation de l'écran tactile")
_sig("creer_switch", P(("etat", "vrai ou faux", "faux"), ("x", "px", None),
                       ("y", "px", None), ("action", "fonction", "rien")),
     "Interrupteur tactile")
_sig("creer_jauge", P(("mini", "entier", "0"), ("maxi", "entier", "100"),
                      ("valeur", "entier", "0"), ("x", "px", None),
                      ("y", "px", None), ("taille", "px", "140")),
     "Jauge circulaire")
_sig("creer_barre", P(("mini", "entier", "0"), ("maxi", "entier", "100"),
                      ("valeur", "entier", "0"), ("x", "px", None),
                      ("y", "px", None), ("largeur", "px", "200")),
     "Barre de niveau")
_sig("creer_voyant", P(("couleur", "#RRGGBB", '"#ff3030"'), ("x", "px", None),
                       ("y", "px", None),
                       ("allume", "vrai ou faux", "vrai")),
     "Voyant lumineux")
_sig("creer_carte", P(("x", "px", None), ("y", "px", None),
                      ("largeur", "px", None), ("hauteur", "px", None),
                      ("couleur", "#RRGGBB", '"#24243a"')),
     "Panneau de fond")
_sig("changer_couleur", P(("widget", "widget", None),
                          ("couleur", "#RRGGBB", None)),
     "Couleur d'un voyant, d'une carte, d'une étiquette")
_sig("creer_bouton_tactile",
     SIGNATURES["creer_bouton"].parametres,
     "Ancien nom de creer_bouton (écran)")
_sig("creer_slider_tactile",
     SIGNATURES["creer_slider"].parametres,
     "Ancien nom de creer_slider (écran)")


MOTS_CLES = ["si", "sinon", "alors", "tantque", "faire", "pour", "de", "à",
             "pas", "fin", "fonction", "retourner", "et", "ou", "non",
             "vrai", "faux"]

DIRECTIVES = ["#cible", "#horloge"]

STRUCTURES = {
    "si":       "si {curseur} alors\n\nfin",
    "sinon":    "sinon\n",
    "tantque":  "tantque {curseur} faire\n\nfin",
    "pour":     "pour i de {curseur} à  faire\n\nfin",
    "pour_pas": "pour i de {curseur} à  pas  faire\n\nfin",
    "fonction": "fonction {curseur}()\n\nfin",
    "au_demarrage": "fonction au_demarrage()\n{curseur}\nfin",
    "au_toujours":  "fonction au_toujours()\n{curseur}\nfin",
    "au_minuterie": "fonction au_minuterie()\n{curseur}\nfin",
}


# ═════════════════════════════════════════════════════════════════════
# CONTEXTE : ce que le programme actuel offre
# ═════════════════════════════════════════════════════════════════════

@dataclass
class Contexte:
    cible_nom: str = "PC"
    fonctions: list = field(default_factory=list)   # définies dans le code
    constantes: list = field(default_factory=list)
    variables: list = field(default_factory=list)
    broches: list = field(default_factory=list)     # LED_CARTE, RA0…
    natives: set = field(default_factory=set)       # dispo sur la cible


def _broches_de(cible_nom):
    try:
        from .noyau.cible import obtenir_cible
        cible = obtenir_cible(cible_nom)
    except Exception:
        return []
    famille = cible.famille.value
    if famille == "pc":
        return []
    if famille.startswith("pic"):
        from .backends.pic16_puces import PUCES, noms_broches_predefinis
        try:
            return list(noms_broches_predefinis(PUCES[cible.nom]))
        except KeyError:
            return []
    if famille == "esp32":
        return ["LED_CARTE"] + [f"GPIO{n}" for n in range(0, 22)]
    if famille == "rp2":
        return ["LED_CARTE"] + [f"GP{n}" for n in range(0, 29)]
    return []


def analyser_contexte(code: str, cible_nom: str) -> Contexte:
    """Fonctions, constantes, variables et broches du programme actuel.
    Tolère un code incomplet : on parse ce qu'on peut."""
    ctx = Contexte(cible_nom=cible_nom, broches=_broches_de(cible_nom))
    try:
        from .noyau.cible import obtenir_cible
        ctx.natives = set(obtenir_cible(cible_nom).fonctions_natives())
    except Exception:
        pass
    try:
        prog = parser_fs(code)
    except ErreurSyntaxique:
        # code en cours d'écriture : lecture ligne par ligne (au moins les
        # constantes et les têtes de fonctions)
        import re
        for l in code.splitlines():
            m = re.match(r"^([A-Za-z_]\w*)\s*=", l)
            if m and m.group(1).isupper():
                ctx.constantes.append(m.group(1))
            elif m:
                ctx.variables.append(m.group(1))
            m = re.match(r"^fonction\s+([A-Za-z_]\w*)", l)
            if m:
                ctx.fonctions.append(m.group(1))
        return ctx
    ctx.constantes = list(prog.constantes)
    ctx.fonctions = [f.nom for f in prog.fonctions]
    vues = set(ctx.constantes)
    for f in prog.fonctions:
        for i in f.corps:
            from .noyau.arbre import Assignation
            if isinstance(i, Assignation) and i.cible not in vues:
                ctx.variables.append(i.cible)
                vues.add(i.cible)
    return ctx


# ═════════════════════════════════════════════════════════════════════
# COMPLÉTION
# ═════════════════════════════════════════════════════════════════════

def suggerer(prefixe: str, contexte: Contexte, max_lignes=8) -> list:
    """Propositions pour ce que la personne est en train de taper.

    Renvoie une liste de dictionnaires {texte, categorie, description},
    triée par pertinence (les correspondances au début du mot d'abord)."""
    if not prefixe:
        return []
    p = prefixe.lower()
    # ce qui existe : natives seulement de la cible, plus ce qui vient du
    # programme lui-même, plus les mots-clés et directives
    dispo = []
    for nom in contexte.natives:
        if nom in SIGNATURES:
            dispo.append((nom, "fonction", SIGNATURES[nom].role))
        else:
            dispo.append((nom, "fonction", ""))
    for nom in contexte.fonctions:
        if nom not in ("au_demarrage", "au_toujours", "au_minuterie") \
                and nom not in contexte.natives:
            dispo.append((nom, "fonction ↳", "définie plus haut"))
    dispo += [(m, "mot-clé", "") for m in MOTS_CLES]
    dispo += [(d, "directive", "") for d in DIRECTIVES]
    dispo += [(n, "constante", "") for n in contexte.constantes]
    dispo += [(n, "variable", "") for n in contexte.variables]
    dispo += [(b, "broche", "") for b in contexte.broches]
    dispo += [(cle, "structure",
               "squelette avec « fin »" if "fin" in val else "structure")
              for cle, val in STRUCTURES.items()]
    resultats, vus = [], set()
    for nom, cat, desc in dispo:
        n = nom.lower()
        if nom in vus:
            continue
        if n.startswith(p):
            score = 0
        elif p in n:
            score = 1
        else:
            continue
        vus.add(nom)
        resultats.append((score, nom, cat, desc))
    def cle(t):
        # broches : GP2 avant GP15 (tri numérique en fin de nom)
        import re
        m = re.match(r"^(.*?)(\d+)$", t[1])
        if m:
            return (t[0], m.group(1).lower(), int(m.group(2)))
        return (t[0], t[1].lower(), 0)
    resultats.sort(key=cle)
    return [{"texte": n, "categorie": c, "description": d}
            for _, n, c, d in resultats[:max_lignes]]


def developper(cle: str, indent: str = "") -> tuple:
    """Un identifiant → son insertion et l'emplacement du curseur.

    Renvoie (texte, decalage_curseur) : le curseur se place à decalage
    dans le texte inséré. Pour une fonction (`si`, `pour`…), le corps est
    indenté correctement."""
    if cle in SIGNATURES:
        sig = SIGNATURES[cle]
        texte = f"{sig.nom}("
        return texte, len(texte)
    if cle in STRUCTURES:
        modele = STRUCTURES[cle]
        # place le curseur en {curseur}, indente les lignes suivantes
        avant, _, apres = modele.partition("{curseur}")
        apres = apres.replace("\n", "\n" + indent)
        avant = avant.replace("\n", "\n" + indent)
        return avant + apres, len(avant)
    return cle, len(cle)


# ═════════════════════════════════════════════════════════════════════
# AIDE AUX PARAMÈTRES
# ═════════════════════════════════════════════════════════════════════

def aide_appel(ligne: str, colonne: int) -> Optional[tuple]:
    """Si le curseur est dans un appel « nom(… », renvoie (signature,
    parametre_actuel) — sinon None."""
    if colonne > len(ligne):
        colonne = len(ligne)
    profondeur = 0
    virgules = 0
    i = colonne - 1
    dans_texte = None
    while i >= 0:
        c = ligne[i]
        if dans_texte:
            if c == dans_texte and (i == 0 or ligne[i - 1] != "\\"):
                dans_texte = None
        elif c in '"\'':
            dans_texte = c
        elif c == ")":
            profondeur += 1
        elif c == "(":
            if profondeur == 0:
                # début de l'appel : le nom précède
                j = i - 1
                while j >= 0 and (ligne[j].isalnum() or ligne[j] == "_"):
                    j -= 1
                nom = ligne[j + 1:i]
                sig = SIGNATURES.get(nom)
                if sig is None:
                    return None
                return sig, virgules
            profondeur -= 1
        elif c == "," and profondeur == 0:
            virgules += 1
        i -= 1
    return None


# ═════════════════════════════════════════════════════════════════════
# PRÉEMPTION : la ligne suivante probable
# ═════════════════════════════════════════════════════════════════════

REGLES_SUITE = [
    # (regex de reconnaissance, gabarit avec {groupes})
    (r"^configurer_pwm\((\w+),\s*(\d+)\)$",
     "regler_pwm({0}, 50)"),
    (r"^(\w+)\s*=\s*creer_afficheur_ht1621\(",
     "afficher_nombre({0}, 0, 1)"),
    (r"^demarrer_comptage\((\w+)",
     "n = lire_comptage({0})"),
    (r"^port_ouvrir\(",
     'texte = port_lire_ligne()'),
    (r"^WiFi_connecter\(",
     "afficher(WiFi_adresse_ip())"),
    (r"^quand_front\((\w+),\s*(\w+)\)$",
     "# la fonction « {1} » sera créée plus bas"),
    (r"^configurer_pin\((\w+),\s*SORTIE\)$",
     "allumer_pin({0})"),
    (r"^configurer_pin\((\w+),\s*ENTREE\)$",
     "etat = lire_pin({0})"),
    (r"^allumer_pin\((\w+)\)$",
     "attendre(500)"),
    (r"^attendre\(\d+\)$",
     "basculer_pin(LED)"),
    (r"^OSC_destination\(",
     'OSC_envoyer("/fader/1", 0.5)'),
    (r"^creer_fenetre\(",
     "# ajoute ici tes widgets (boutons, curseurs, étiquettes…)"),
    (r"^si\s+.+alors$",
     "    "),
    (r"^tantque\s+.+faire$",
     "    "),
    (r"^pour\s+\w+\s+de\s.+faire$",
     "    "),
]


def preemption(code_avant_curseur: str, contexte: Contexte) -> Optional[str]:
    """Selon la dernière ligne écrite, propose la ligne suivante probable.
    Renvoie le texte à afficher en gris (Tab pour l'accepter) ou None.

    Ne propose que ce qui est disponible sur la cible : par exemple
    creer_afficheur_ht1621 ne sera pas suggéré sur un PC."""
    import re
    lignes = code_avant_curseur.rstrip().splitlines()
    if not lignes:
        return None
    derniere = lignes[-1].strip()
    if not derniere or derniere.startswith("#"):
        return None
    for motif, gabarit in REGLES_SUITE:
        m = re.match(motif, derniere)
        if not m:
            continue
        # ce qui est proposé doit exister sur la cible
        # Cherche l'appel de fonction principal dans le gabarit : après
        # l'éventuel « x = », sinon le tout premier identifiant.
        if not gabarit.startswith(("#", "    ")):
            appel = re.search(r"([A-Za-z_]\w*)\s*\(", gabarit)
            if appel and appel.group(1) in SIGNATURES \
                    and appel.group(1) not in contexte.natives:
                continue
        # utilise l'indentation de la ligne précédente
        indent = re.match(r"[ \t]*", lignes[-1]).group(0)
        try:
            return indent + gabarit.format(*m.groups())
        except (IndexError, KeyError):
            continue
    return None
