"""
Fabrique le prompt système que Français'Script envoie à l'IA à chaque
requête. Ce prompt est décisif : c'est lui qui dit au modèle
- quelle est la syntaxe du langage,
- pour quelle cible il génère du code,
- quelles fonctions natives il a le droit d'utiliser,
- quelles contraintes doit respecter le code.

Un prompt bien construit transforme un modèle moyen en assistant
crédible pour Français'Script.
"""

from __future__ import annotations
from typing import Optional


PREAMBULE = """Tu es un assistant qui écrit des programmes en \
Français'Script, un langage de programmation où tout est en français.
Voici la syntaxe essentielle :

    fonction nom(param1, param2)
        instructions
    fin

    fonction au_demarrage()          # appelée une fois au début
        ...
    fin

    fonction au_toujours()           # appelée en boucle indéfiniment
        ...
    fin

    si condition alors
        ...
    sinon
        ...
    fin

    tantque condition faire
        ...
    fin

    pour i de 1 a 10 faire
        ...
    fin

    x = 10                           # affectation, sans "let" ni "var"
    x = x + 1
    booleens : vrai, faux
    et, ou, non : opérateurs logiques
    = != < > <= >=

    #cible NOM_DE_LA_CIBLE           # première ligne obligatoire

Les commentaires commencent par « # » et vont jusqu'à la fin de la ligne.
Il n'y a PAS de « elif » ni « sinon si » — il faut imbriquer si/sinon.
Il n'y a PAS de virgule dans les nombres : écris 3.14 pas 3,14.
"""

EXEMPLES = """Exemples de programmes valides :

    # Clignotant sur ESP32
    #cible ESP32-DevKit
    LED = 2
    fonction au_toujours()
        allumer_pin(LED)
        attendre(500)
        eteindre_pin(LED)
        attendre(500)
    fin

    # Bouton qui allume une LED sur PIC
    #cible PIC16F877A
    BOUTON = 0
    LED = 1
    fonction au_toujours()
        si lire_pin(BOUTON) alors
            allumer_pin(LED)
        sinon
            eteindre_pin(LED)
        fin
    fin

    # micro:bit qui affiche un cœur puis un sourire
    #cible microbit-v2
    fonction au_demarrage()
        afficher_image("coeur")
        attendre(1000)
        afficher_image("content")
    fin
"""


def _fonctions_par_groupe(cible) -> str:
    """Regroupe les fonctions natives de la cible par thème pour l'IA."""
    natives = set(cible.fonctions_natives())
    groupes = [
        ("Broches d'entrée-sortie",
         ["allumer_pin", "eteindre_pin", "basculer_pin",
          "lire_pin", "regler_pwm", "lire_adc"]),
        ("Temps et boucle",
         ["attendre", "attendre_us", "temps_ms"]),
        ("Impulsions et interruptions",
         ["demarrer_comptage", "lire_comptage", "remettre_comptage",
          "quand_front"]),
        ("Liaison série",
         ["afficher", "lire_ligne", "envoyer_serie"]),
        ("I2C et SPI",
         ["I2C_init", "I2C_ecrire_octet", "I2C_lire_octet",
          "SPI_init", "SPI_transferer"]),
        ("EEPROM et sauvegarde",
         ["EEPROM_lire", "EEPROM_ecrire", "sauvegarder", "charger"]),
        ("WiFi (ESP32 / Pico W)",
         ["WiFi_connecter", "WiFi_deconnecter", "WiFi_adresse_ip"]),
        ("OSC (contrôle audio-lumière)",
         ["OSC_destination", "OSC_envoyer", "OSC_recevoir"]),
        ("Messages reçus par le câble USB (lignes NOM=valeur)",
         ["recevoir_valeur", "lire_message"]),
        ("Afficheurs 7-segments",
         ["creer_afficheur_ht1621", "creer_afficheur_tm1637",
          "afficher_nombre", "afficher_texte", "effacer_afficheur"]),
        ("Écran LCD alphanumérique",
         ["creer_lcd_i2c", "lcd_ecrire", "lcd_effacer"]),
        ("micro:bit — matrice, boutons, accéléromètre",
         ["afficher_image", "led_matrice", "matrice_effacer",
          "bouton_appuye", "accelero_x", "accelero_y", "accelero_z",
          "geste", "temperature", "jouer_note"]),
        ("Écran tactile JC3248W535 (ESP32)",
         ["creer_ecran", "creer_etiquette", "creer_bouton",
          "creer_slider", "creer_switch", "creer_barre", "creer_arc",
          "creer_voyant", "changer_texte", "changer_couleur",
          "lire_widget"]),
        ("Fenêtre PC",
         ["creer_fenetre", "creer_bouton", "creer_champ_texte",
          "creer_etiquette", "creer_case", "creer_liste_deroulante",
          "creer_curseur"]),
        ("Port série PC",
         ["port_ouvrir", "port_lire", "port_ecrire", "port_fermer",
          "ports_disponibles"]),
        ("Maths",
         ["abs", "min", "max", "carre", "racine", "puissance"]),
    ]
    lignes = []
    for titre, noms in groupes:
        dispos = [n for n in noms if n in natives]
        if dispos:
            lignes.append(f"- {titre} : {', '.join(dispos)}")
    return "\n".join(lignes)


def _contraintes(cible) -> str:
    """Décrit les particularités matérielles à respecter."""
    contraintes = []
    fam = cible.famille.value
    if fam == "pic16":
        contraintes += [
            "Les entiers sont limités à 0..255 (octets).",
            "Pas de récursion (les fonctions ne peuvent pas s'appeler "
            "elles-mêmes).",
            "I2C et SPI se font un octet à la fois.",
        ]
        if cible.nom.endswith("16F84A"):
            contraintes.append("Cette puce n'a PAS d'I2C matériel : "
                                "n'utilise pas I2C_init.")
    if fam == "microbit":
        contraintes.append("Les broches sont numérotées 0 à 20 sur le rail.")
        if cible.nom.endswith("v1"):
            contraintes.append("jouer_note ne fait rien sur la v1 "
                                "(pas de haut-parleur intégré).")
    if fam == "pc":
        contraintes.append("Pas de broches physiques : utilise "
                            "creer_fenetre pour l'interface graphique.")
    return "\n".join(f"- {c}" for c in contraintes) if contraintes else \
           "- (aucune particularité restrictive)"


def systeme_pour(cible, mode: str = "expliquer") -> str:
    """Compose le prompt système pour la cible donnée."""
    fonctions = _fonctions_par_groupe(cible)
    contraintes = _contraintes(cible)
    if mode == "expliquer":
        directive_sortie = """
FORMAT DE TA RÉPONSE :

1. Une explication en français de 2-4 phrases : à quoi sert le programme,
   quelles fonctions il utilise, ce qu'il faut câbler si nécessaire.
2. Le code Français'Script, dans un bloc ```
3. Éventuellement, une phrase pour dire à quoi il faut faire attention.

Utilise des noms de variables en français (LED, BOUTON, CAPTEUR, seuil,
duree_ms…) et ajoute des commentaires en français dans le code pour
expliquer les passages non évidents."""
    else:
        directive_sortie = """
FORMAT DE TA RÉPONSE :

Uniquement le code Français'Script, dans un bloc ```. Pas d'explication
avant ou après. Utilise des noms de variables en français."""
    return f"""{PREAMBULE}

{EXEMPLES}

CIBLE ACTUELLE : {cible.nom}
FAMILLE : {cible.famille.value}

FONCTIONS NATIVES DISPONIBLES POUR CETTE CIBLE :
{fonctions}

N'UTILISE AUCUNE autre fonction native que celles listées ci-dessus.
Tu peux définir tes propres fonctions avec « fonction nom(…) … fin ».

CONTRAINTES :
{contraintes}

{directive_sortie}"""
