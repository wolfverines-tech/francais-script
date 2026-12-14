# Partie 2 du livre d'apprentissage — lue par generer_livre.py (exec)

partie("Partie 2<br/>Les cartes électroniques",
       "LED, boutons, potentiomètres, afficheurs : on fait bouger le monde "
       "réel. Tout s'essaie d'abord en simulation.")

# ─── chapitre 12 ──────────────────────────────────────────────────────
h1("12. De l'ordinateur à la carte")
p("Tout ce que tu as appris en partie 1 marche aussi sur les cartes : "
  "variables, calculs, " + m("si") + ", boucles, fonctions. Trois choses "
  "changent.")
h2("1. Le programme ne s'arrête jamais")
p("Une carte électronique n'a pas de « fin de programme » : tant qu'elle "
  "est alimentée, elle travaille. D'où une deuxième fonction spéciale, " +
  m("au_toujours") + ", répétée sans fin :")
code_brut('''
    fonction au_demarrage()
        # une seule fois, à la mise sous tension :
        # on prépare les broches, on affiche un message d'accueil
    fin

    fonction au_toujours()
        # répété sans fin, des milliers de fois par seconde :
        # on lit les capteurs, on décide, on commande les sorties
    fin
''', etiquette="Le squelette de tout programme de carte")
p("C'est le fonctionnement d'un automate : lire les entrées, calculer, "
  "écrire les sorties, et recommencer.")
h2("2. Les broches")
p("Une carte communique avec le monde par ses <b>broches</b> (les pattes "
  "du composant, ou les trous du connecteur). Chacune a un numéro ou un "
  "nom, qui dépend de la carte :")
tableau(["Carte", "Exemple de broche", "Écriture"],
        [["ESP32", "GPIO 2", m("LED = 2")],
         ["Raspberry Pi Pico", "GP15", m("LED = 15")],
         ["micro:bit", "broche 0 du connecteur", m("LED = 0")],
         ["PIC", "patte RB0", m("LED = RB0")],
         ["PICAXE", "patte B.1", m('LED = "B.1"')],
         ["Raspberry Pi, Orange Pi", "patte 11 du connecteur 40 broches",
          m("LED = 11")]],
        [4.2 * cm, 5.5 * cm, 7.3 * cm])
p("On donne toujours un <b>nom</b> à la broche en haut du programme. "
  "Ainsi, si on change le câblage, on ne modifie qu'une ligne. Le panneau "
  "<b>Ma carte</b> (menu Affichage) montre le dessin de la carte et ce "
  "que chaque broche sait faire.")
image("carte.png", "Le choix de la carte : elle décide des fonctions et "
      "des broches disponibles.", 12 * cm)
h2("3. Le temps compte")
p(m("attendre(ms)") + " met le programme en pause, en millisecondes : " +
  m("attendre(500)") + " = une demi-seconde. Sans pause, " +
  m("au_toujours") + " tourne des milliers de fois par seconde.")
h2("Les trois façons d'essayer un programme")
tableau(["Moyen", "Où", "Pour quoi faire"],
        [["◉ Simuler", "bouton de la barre", "Une fenêtre rapide : "
          "potentiomètre, compteur d'impulsions, état des broches, "
          "afficheurs."],
         ["Montage simulé", "menu Affichage", "La carte sur une platine "
          "d'essai, avec les LED, boutons et afficheurs déduits du "
          "programme. On clique sur les boutons, on tourne les "
          "potentiomètres."],
         ["Envoyer", "bouton de la barre", "Le programme part dans la "
          "vraie carte, branchée en USB."]],
        [3.2 * cm, 3.6 * cm, 10.2 * cm])
astuce("Prends l'habitude : <b>Vérifier</b>, puis <b>simuler</b>, puis "
       "seulement <b>Envoyer</b>. On trouve en simulation la plupart des "
       "erreurs, sans risquer de griller un composant.")
h2("Un peu d'électricité, juste ce qu'il faut")
puces("Une <b>sortie</b> à 1 fournit la tension de la carte (3,3 V sur "
      "ESP32, Pico, micro:bit, Raspberry ; 5 V sur PIC et PICAXE). À 0, "
      "elle est reliée à la masse (0 V, GND).",
      "Une <b>LED</b> se branche <b>toujours avec une résistance</b> en "
      "série (220 à 330 ohms), sinon elle grille… et peut abîmer la carte. "
      "La patte longue de la LED va côté broche, la courte côté masse.",
      "Une <b>entrée</b> lit une tension : 1 si elle est haute, 0 si elle "
      "est basse.",
      "Une broche de carte ne fournit que quelques milliampères : assez "
      "pour une LED, <b>jamais</b> pour un moteur ou un relais en direct "
      "(il faut un transistor ou un module relais).")
note("Sur les cartes en 3,3 V (ESP32, Pico, micro:bit, Raspberry Pi), ne "
     "mets jamais 5 V sur une entrée : la broche n'y survivrait pas.")

# ─── chapitre 13 ──────────────────────────────────────────────────────
h1("13. Tutoriel : faire clignoter une LED")
p("C'est le « Bonjour » de l'électronique. On le fait sur un ESP32, mais "
  "le principe est le même partout.")
h2("Étape 1 : la LED de la carte")
p("L'ESP32 DevKit a une petite LED bleue soudée, reliée à la broche 2. "
  "Français'Script la nomme " + m("LED_CARTE") + ". Pas besoin de câbler "
  "quoi que ce soit.")
etapes("Choisis la carte <b>ESP32-DevKit</b> (bouton Carte, en haut à "
       "droite).",
       "Tape le programme.",
       "Clique sur <b>Vérifier</b>, puis sur <b>Simuler</b>.")
programme('''
    #cible ESP32-DevKit

    fonction au_toujours()
        allumer_pin(LED_CARTE)
        attendre(500)
        eteindre_pin(LED_CARTE)
        attendre(500)
    fin
''')
p("Lis le programme comme une recette : allumer, attendre une "
  "demi-seconde, éteindre, attendre une demi-seconde… et " +
  m("au_toujours") + " recommence. Une période dure donc 1 seconde.")
h2("Étape 2 : une LED externe")
p("On branche une LED sur la broche 5 :")
puces("broche <b>GPIO5</b> → résistance de <b>330 ohms</b> → patte "
      "longue de la LED ;",
      "patte courte de la LED → <b>GND</b>.")
programme('''
    #cible ESP32-DevKit

    LED = 5             # LED + résistance 330 ohms sur GPIO5

    fonction au_demarrage()
        configurer_pin(LED, SORTIE)
        afficher("Clignotant prêt")
    fin

    fonction au_toujours()
        basculer_pin(LED)
        attendre(250)
    fin
''')
puces(m("configurer_pin(LED, SORTIE)") + " déclare que la broche commande "
      "quelque chose. C'est facultatif (une broche qu'on allume devient "
      "sortie d'office), mais ça rend le programme clair.",
      m("basculer_pin") + " inverse l'état : allumée → éteinte → "
      "allumée… Deux lignes suffisent alors pour clignoter.",
      m("afficher") + " écrit sur le terminal série : le message apparaît "
      "dans la console de l'atelier quand la carte est branchée.")
h2("Étape 3 : voir le montage")
p("Ouvre <b>Affichage › Montage simulé</b> puis clique sur "
  "<b>Simuler</b> : la LED et sa résistance sont dessinées sur la "
  "platine, câblées sur la bonne broche, et la LED clignote. Si une "
  "broche n'existe pas sur la carte, le montage le signale.")
image("montage.png", "Le montage simulé : la carte, ses composants câblés, "
      "les sondes et le terminal à droite.")
h2("Étape 4 : envoyer dans la carte")
etapes("Branche l'ESP32 en USB.",
       "Clique sur <b>Envoyer</b>. La première fois, l'atelier propose "
       "d'installer MicroPython sur la carte : accepte.",
       "Quelques secondes plus tard, la LED clignote pour de vrai.")
h2("Exercices")
exercice("Fais clignoter la LED « en battement de cœur » : deux éclats "
         "courts (100 ms allumée, 100 ms éteinte), puis une pause d'une "
         "seconde.",
         '''
    #cible ESP32-DevKit

    LED = 5

    fonction eclat()
        allumer_pin(LED)
        attendre(100)
        eteindre_pin(LED)
        attendre(100)
    fin

    fonction au_toujours()
        eclat()
        eclat()
        attendre(1000)
    fin
''')
exercice("Fais clignoter « SOS » en morse : trois éclats courts (200 ms), "
         "trois longs (600 ms), trois courts, puis 2 secondes de pause. "
         "Utilise une fonction " + m("eclat(duree)") + " et des boucles.",
         '''
    #cible ESP32-DevKit

    LED = 5

    fonction eclat(duree)
        allumer_pin(LED)
        attendre(duree)
        eteindre_pin(LED)
        attendre(200)
    fin

    fonction au_toujours()
        pour i de 1 à 3 faire
            eclat(200)
        fin
        pour i de 1 à 3 faire
            eclat(600)
        fin
        pour i de 1 à 3 faire
            eclat(200)
        fin
        attendre(2000)
    fin
''')
exercice("Fais un chenillard avec 4 LED sur les broches 5, 18, 19 et 21 : "
         "elles s'allument l'une après l'autre (utilise une liste).",
         '''
    #cible ESP32-DevKit

    LEDS = [5, 18, 19, 21]

    fonction au_toujours()
        pour i de 0 à 3 faire
            allumer_pin(LEDS[i])
            attendre(150)
            eteindre_pin(LEDS[i])
        fin
    fin
''')

# ─── chapitre 14 ──────────────────────────────────────────────────────
h1("14. Tutoriel : un bouton")
p("Après les sorties, les entrées. On branche un bouton poussoir et on "
  "fait réagir la LED.")
h2("Le câblage")
p("Le bouton se branche <b>entre la broche et la masse (GND)</b>. À "
  "l'intérieur de la carte, une résistance de tirage maintient l'entrée à "
  "1 quand le bouton est relâché. Quand on appuie, l'entrée est reliée à "
  "la masse : elle lit <b>0</b>.")
tableau(["Bouton", "Ce que lit " + m("lire_pin")],
        [["relâché", "1"], ["appuyé", "0"]],
        [8.5 * cm, 8.5 * cm])
note("Ça peut paraître à l'envers, mais c'est le câblage le plus courant "
     "et le plus sûr. Sur les PIC et les PICAXE, on câble souvent "
     "l'inverse (bouton vers le +5 V et résistance de 10 kohms vers la "
     "masse) : appuyé = 1. Le chapitre de chaque carte le précise.")
h2("Étape 1 : la LED suit le bouton")
programme('''
    #cible ESP32-DevKit

    LED = 5
    BOUTON = 4          # bouton entre GPIO4 et GND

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
    fin
''')
p("Dans le <b>Montage simulé</b>, clique sur le bouton et garde la "
  "souris enfoncée : la LED s'allume tant que tu tiens.")
h2("Étape 2 : un appui = allumer, un autre = éteindre")
p("C'est le <b>télérupteur</b>. La difficulté : " + m("au_toujours") +
  " tourne très vite, et pendant un seul appui (un dixième de seconde), "
  "il voit le bouton enfoncé des dizaines de fois. Il ne faut réagir "
  "qu'au <b>moment où il s'enfonce</b> : le passage de 1 à 0. On appelle "
  "ça un <b>front</b>.")
p("La méthode : on garde en mémoire l'état du tour précédent, et on "
  "compare.")
programme('''
    #cible ESP32-DevKit

    LED = 5
    BOUTON = 4

    avant = 1           # état du bouton au tour précédent
    allumee = 0         # état voulu pour la LED

    fonction au_toujours()
        etat = lire_pin(BOUTON)
        si etat == 0 et avant == 1 alors      # il vient d'être enfoncé
            allumee = 1 - allumee             # 0 devient 1, 1 devient 0
            si allumee == 1 alors
                allumer_pin(LED)
            sinon
                eteindre_pin(LED)
            fin
        fin
        avant = etat
        attendre(20)
    fin
''')
puces(m("allumee = 1 - allumee") + " est une astuce pour inverser une "
      "valeur 0/1.",
      "Le " + m("attendre(20)") + " sert aussi d'<b>anti-rebond</b> : un "
      "bouton mécanique « rebondit » quelques millisecondes en se fermant. "
      "En ne lisant que toutes les 20 ms, on ne voit pas ces rebonds.")
h2("Étape 3 : la manière courte")
p("Sur ESP32 et Pico, " + m("quand_front(broche, fonction)") + " fait tout "
  "ce travail pour toi : la fonction est appelée à chaque appui, "
  "anti-rebond compris.")
programme('''
    #cible ESP32-DevKit

    LED = 5
    BOUTON = 4

    fonction appui()
        basculer_pin(LED)
    fin

    fonction au_demarrage()
        configurer_pin(LED, SORTIE)
        quand_front(BOUTON, appui)
    fin

    fonction au_toujours()
        attendre(100)
    fin
''')
h2("Exercices")
exercice("Compte les appuis sur le bouton et affiche le total à chaque "
         "appui. Au 10<super>e</super> appui, affiche « Objectif atteint » "
         "et repars de zéro.",
         '''
    #cible ESP32-DevKit

    BOUTON = 4
    appuis = 0

    fonction appui()
        appuis = appuis + 1
        afficher("Appuis : " + appuis)
        si appuis == 10 alors
            afficher("Objectif atteint")
            appuis = 0
        fin
    fin

    fonction au_demarrage()
        quand_front(BOUTON, appui)
    fin

    fonction au_toujours()
        attendre(100)
    fin
''')
exercice("Minuterie d'escalier : un appui allume la LED pendant 10 "
         "secondes. Un nouvel appui pendant ce temps relance les 10 "
         "secondes. (Indice : compte le temps restant par pas de 100 ms.)",
         '''
    #cible ESP32-DevKit

    LED = 5
    BOUTON = 4
    reste = 0           # temps restant, en dixièmes de seconde

    fonction appui()
        reste = 100
    fin

    fonction au_demarrage()
        quand_front(BOUTON, appui)
    fin

    fonction au_toujours()
        si reste > 0 alors
            allumer_pin(LED)
            reste = reste - 1
        sinon
            eteindre_pin(LED)
        fin
        attendre(100)
    fin
''', explication="On n'utilise pas " + m("attendre(10000)") + " : pendant "
     "une longue attente, le programme serait sourd au bouton. On découpe "
     "le temps en petites tranches et on compte : c'est la clé de tous les "
     "programmes qui doivent surveiller plusieurs choses à la fois "
     "(chapitre 22).")

# ─── chapitre 15 ──────────────────────────────────────────────────────
h1("15. Tutoriel : mesurer une tension")
p("Un bouton ne dit que oui ou non. Un <b>potentiomètre</b>, une "
  "photorésistance ou une sonde de température donnent une <b>valeur</b> "
  "continue. La carte la mesure avec son convertisseur analogique, par " +
  m("lire_adc") + ".")
h2("Le câblage du potentiomètre")
puces("Une patte extrême au <b>3,3 V</b>, l'autre à la <b>masse</b>.",
      "La patte du milieu (le curseur) sur une broche analogique : "
      "<b>GPIO34</b> sur ESP32, <b>GP26</b> sur Pico.")
programme('''
    #cible ESP32-DevKit

    POT = 34

    fonction au_toujours()
        valeur = lire_adc(POT)
        afficher("Mesure : " + valeur)
        attendre(500)
    fin
''')
p("Sur ESP32 et Pico, " + m("lire_adc") + " renvoie un nombre de "
  "<b>0</b> (0 V) à <b>4095</b> (3,3 V). Dans <b>Simuler</b>, un curseur "
  "remplace le potentiomètre : bouge-le et regarde la mesure changer.")
h2("Convertir : la règle de trois")
p("4095 ne parle à personne. On veut des pourcents, des volts, des "
  "degrés. C'est une règle de trois :")
code_brut('''
    pourcent = valeur * 100 / 4095
    volts    = valeur * 3.3 / 4095
''', etiquette="De 0…4095 vers ce qu'on veut")
p("Plus généralement, pour passer d'une plage [a, b] à une plage [c, d] :")
code_brut('''
    resultat = c + (valeur - a) * (d - c) / (b - a)
''')
programme('''
    #cible ESP32-DevKit

    POT = 34

    fonction echelle(v, a, b, c, d)
        retourner c + (v - a) * (d - c) / (b - a)
    fin

    fonction au_toujours()
        v = lire_adc(POT)
        afficher("Volume : " + echelle(v, 0, 4095, 0, 100) + " %")
        afficher("Angle : " + echelle(v, 0, 4095, -90, 90) + " degrés")
        attendre(500)
    fin
''')
h2("Un seuil… et son piège")
p("Une veilleuse : une photorésistance (avec une résistance de 10 kohms) "
  "donne une valeur basse dans le noir. On allume la LED sous un seuil.")
programme('''
    #cible ESP32-DevKit

    CAPTEUR = 34
    LED = 5

    fonction au_toujours()
        si lire_adc(CAPTEUR) < 1000 alors
            allumer_pin(LED)
        sinon
            eteindre_pin(LED)
        fin
        attendre(100)
    fin
''', etiquette="Version simple")
p("Au crépuscule, la mesure hésite autour de 1000 : 998, 1003, 997… La "
  "LED clignote nerveusement. La solution des automaticiens : "
  "l'<b>hystérésis</b>. On allume sous 900, on éteint au-dessus de 1100, "
  "et entre les deux on ne change rien.")
programme('''
    #cible ESP32-DevKit

    CAPTEUR = 34
    LED = 5

    fonction au_toujours()
        lumiere = lire_adc(CAPTEUR)
        si lumiere < 900 alors
            allumer_pin(LED)
        sinon si lumiere > 1100 alors
            eteindre_pin(LED)
        fin
        attendre(100)
    fin
''', etiquette="Version avec hystérésis")
astuce("Un thermostat fait exactement pareil : il chauffe sous 19 °C et "
       "s'arrête à 21 °C, sinon la chaudière démarrerait toutes les "
       "minutes.")
exercice("Un potentiomètre règle une alarme : affiche « ALERTE » quand il "
         "dépasse 80 %, et « normal » quand il redescend sous 70 % "
         "(hystérésis). N'affiche que quand l'état change.",
         '''
    #cible ESP32-DevKit

    POT = 34
    alerte = 0

    fonction au_toujours()
        pourcent = lire_adc(POT) * 100 / 4095
        si alerte == 0 et pourcent > 80 alors
            alerte = 1
            afficher("ALERTE")
        sinon si alerte == 1 et pourcent < 70 alors
            alerte = 0
            afficher("normal")
        fin
        attendre(100)
    fin
''')

# ─── chapitre 16 ──────────────────────────────────────────────────────
h1("16. Tutoriel : varier une puissance (PWM)")
p("Une broche ne sait faire que 0 ou 1. Pour qu'une LED brille à moitié, "
  "on l'allume et on l'éteint très vite, des centaines de fois par "
  "seconde : l'œil voit la moyenne. C'est la <b>modulation de largeur "
  "d'impulsion</b>, ou PWM. Le pourcentage du temps passé allumé s'appelle "
  "le <b>rapport cyclique</b>.")
code_brut('''
     25 %  ▇▇______▇▇______▇▇______   faible
     50 %  ▇▇▇▇____▇▇▇▇____▇▇▇▇____   moyen
     90 %  ▇▇▇▇▇▇▇_▇▇▇▇▇▇▇_▇▇▇▇▇▇▇_   fort
''', etiquette="Le rapport cyclique")
h2("Le variateur")
programme('''
    #cible ESP32-DevKit

    POT = 34
    LED = 5

    fonction au_demarrage()
        configurer_pwm(LED, 1000)        # 1000 impulsions par seconde
    fin

    fonction au_toujours()
        pourcent = lire_adc(POT) * 100 / 4095
        regler_pwm(LED, pourcent)
        attendre(20)
    fin
''')
puces(m("configurer_pwm(broche, fréquence)") + " prépare la broche, une "
      "seule fois.",
      m("regler_pwm(broche, pourcentage)") + " règle de 0 à 100 %.",
      "La même technique règle la vitesse d'un moteur à courant continu "
      "(à travers un transistor ou un module de puissance).")
h2("La LED qui respire")
programme('''
    #cible ESP32-DevKit

    LED = 5

    fonction au_demarrage()
        configurer_pwm(LED, 1000)
    fin

    fonction au_toujours()
        pour p de 0 à 100 pas 2 faire
            regler_pwm(LED, p)
            attendre(15)
        fin
        pour p de 100 à 0 pas -2 faire
            regler_pwm(LED, p)
            attendre(15)
        fin
    fin
''')
h2("Le servomoteur")
p("Un servomoteur de modélisme se commande aussi en PWM, à 50 Hz : une "
  "impulsion de 0,5 ms le met à 0°, de 2,5 ms à 180°. À 50 Hz, une "
  "période dure 20 ms ; 0,5 ms en représente 2,5 % et 2,5 ms, 12,5 %.")
programme('''
    #cible ESP32-DevKit

    SERVO = 13          # fil de commande (orange ou jaune)
    POT = 34

    fonction regler_angle(angle)
        regler_pwm(SERVO, 2.5 + angle * 10 / 180)
    fin

    fonction au_demarrage()
        configurer_pwm(SERVO, 50)
    fin

    fonction au_toujours()
        regler_angle(lire_adc(POT) * 180 / 4095)
        attendre(20)
    fin
''')
note("Alimente le servo en 5 V par un câble à part (masse commune avec la "
     "carte) : il consomme trop pour la broche 3,3 V.")
exercice("Fais varier automatiquement un servo de 0° à 180° puis de 180° à "
         "0°, par pas de 5°, toutes les 30 ms : un essuie-glace.",
         '''
    #cible ESP32-DevKit

    SERVO = 13

    fonction regler_angle(angle)
        regler_pwm(SERVO, 2.5 + angle * 10 / 180)
    fin

    fonction au_demarrage()
        configurer_pwm(SERVO, 50)
    fin

    fonction au_toujours()
        pour a de 0 à 180 pas 5 faire
            regler_angle(a)
            attendre(30)
        fin
        pour a de 180 à 0 pas -5 faire
            regler_angle(a)
            attendre(30)
        fin
    fin
''')

# ─── chapitre 17 ──────────────────────────────────────────────────────
h1("17. Tutoriel : afficher des nombres et du texte")
p("La console, c'est bien sur l'établi. Mais un montage autonome a "
  "besoin de son propre affichage.")
h2("L'afficheur 4 chiffres (TM1637)")
p("Petit module à 4 fils : <b>VCC</b> (3,3 ou 5 V), <b>GND</b>, "
  "<b>CLK</b> et <b>DIO</b> sur deux broches au choix.")
programme('''
    #cible ESP32-DevKit

    CLK = 18
    DIO = 19

    fonction au_demarrage()
        afficheur = creer_afficheur_tm1637(CLK, DIO)
        afficher_texte(afficheur, "GO")
        attendre(1000)
    fin

    fonction au_toujours()
        pour n de 0 à 9999 faire
            afficher_nombre(afficheur, n)
            attendre(100)
        fin
    fin
''')
p("Dans le <b>Montage simulé</b>, l'afficheur est dessiné sous la carte "
  "et compte en direct.")
h2("L'écran LCD 16 × 2")
p("Deux lignes de 16 caractères. Avec un petit adaptateur I2C au dos, il "
  "ne demande que 4 fils : VCC (5 V), GND, <b>SDA</b> (GPIO19 sur ESP32) "
  "et <b>SCL</b> (GPIO18). Son adresse est "
  "presque toujours <b>0x27</b> (parfois 0x3F).")
programme('''
    #cible ESP32-DevKit

    POT = 34

    fonction au_demarrage()
        ecran = creer_lcd_i2c(0x27, 16, 2)
        lcd_ecrire(ecran, 0, 0, "Mesure du pot :")
    fin

    fonction au_toujours()
        pourcent = lire_adc(POT) * 100 / 4095
        lcd_ecrire(ecran, 1, 0, "            ")     # efface la ligne
        lcd_ecrire(ecran, 1, 0, pourcent + " %")
        attendre(250)
    fin
''')
puces(m("lcd_ecrire(ecran, ligne, colonne, texte)") + " : les lignes et "
      "les colonnes se comptent à partir de <b>0</b>.",
      "Écrire des espaces avant la nouvelle valeur évite qu'il reste des "
      "chiffres de l'ancienne (« 100 % » puis « 9 % % » !).")
exercice("Chronomètre : un afficheur 4 chiffres montre les secondes "
         "écoulées depuis le démarrage, et un bouton (GPIO4) le remet à "
         "zéro.",
         '''
    #cible ESP32-DevKit

    CLK = 18
    DIO = 19
    BOUTON = 4
    dixiemes = 0

    fonction remise_a_zero()
        dixiemes = 0
    fin

    fonction au_demarrage()
        afficheur = creer_afficheur_tm1637(CLK, DIO)
        quand_front(BOUTON, remise_a_zero)
    fin

    fonction au_toujours()
        dixiemes = dixiemes + 1
        si dixiemes % 10 == 0 alors
            afficher_nombre(afficheur, dixiemes / 10)
        fin
        attendre(100)
    fin
''')

# ─── chapitre 18 ──────────────────────────────────────────────────────
h1("18. La carte micro:bit")
p("Le micro:bit est une petite carte pédagogique très complète : 25 LED "
  "en matrice, deux boutons A et B, un accéléromètre, un capteur de "
  "température et, sur la v2, un haut-parleur. Rien à câbler pour "
  "commencer.")
h2("Images et boutons")
programme('''
    #cible microbit-v2

    fonction au_demarrage()
        afficher_image("coeur")
        attendre(1000)
    fin

    fonction au_toujours()
        si bouton_appuye("A") alors
            afficher_image("content")
        sinon si bouton_appuye("B") alors
            afficher_image("triste")
        sinon
            matrice_effacer()
        fin
        attendre(50)
    fin
''')
p("Images disponibles : coeur, content, triste, surpris, endormi, oui, "
  "non, fleche_haut, fleche_bas, fleche_gauche, fleche_droite, canard, "
  "maison, musique… (liste complète dans le mode d'emploi).")
h2("Dessiner pixel par pixel")
p(m("led_matrice(x, y, luminosité)") + " allume un pixel : x de 0 (gauche) "
  "à 4 (droite), y de 0 (haut) à 4 (bas), luminosité de 0 à 9.")
programme('''
    #cible microbit-v2

    fonction au_toujours()
        pour x de 0 à 4 faire
            matrice_effacer()
            led_matrice(x, 2, 9)
            attendre(150)
        fin
    fin
''')
h2("Tutoriel : le dé électronique")
etapes("On attend que la carte soit secouée : " + m('geste("shake")') + ".",
       "On tire un nombre de 1 à 6.",
       "On l'affiche avec des points, comme un vrai dé.")
programme('''
    #cible microbit-v2

    fonction point(x, y)
        led_matrice(x, y, 9)
    fin

    fonction dessiner_de(n)
        matrice_effacer()
        si n % 2 == 1 alors
            point(2, 2)                  # le point du milieu : 1, 3, 5
        fin
        si n >= 2 alors
            point(0, 0)
            point(4, 4)
        fin
        si n >= 4 alors
            point(4, 0)
            point(0, 4)
        fin
        si n == 6 alors
            point(0, 2)
            point(4, 2)
        fin
    fin

    fonction au_toujours()
        si geste("shake") alors
            dessiner_de(aleatoire(1, 6))
            jouer_note(660, 80)
            attendre(500)
        fin
        attendre(50)
    fin
''')
p("Regarde comment " + m("dessiner_de") + " évite d'écrire six cas : on "
  "remarque que le point central sert aux nombres impairs, les deux "
  "coins à partir de 2, les quatre coins à partir de 4. Chercher ce genre "
  "de régularité rend un programme court et sûr.")
h2("L'accéléromètre : un niveau à bulle")
p(m("accelero_x()") + " et " + m("accelero_y()") + " mesurent "
  "l'inclinaison en milli-g : 0 à plat, environ ±1000 quand la carte est "
  "sur la tranche.")
programme('''
    #cible microbit-v2

    fonction au_toujours()
        x = accelero_x()
        y = accelero_y()
        si x > 200 alors
            afficher_image("fleche_droite")
        sinon si x < -200 alors
            afficher_image("fleche_gauche")
        sinon si y > 200 alors
            afficher_image("fleche_bas")
        sinon si y < -200 alors
            afficher_image("fleche_haut")
        sinon
            afficher_image("content")
        fin
        attendre(100)
    fin
''')
exercice("Thermomètre : à l'appui sur A, affiche la température en "
         "défilant ; si elle dépasse 30 °C, joue une alarme de trois "
         "notes.",
         '''
    #cible microbit-v2

    fonction au_toujours()
        si bouton_appuye("A") alors
            t = temperature()
            afficher(t + " C")
            si t > 30 alors
                pour i de 1 à 3 faire
                    jouer_note(880, 150)
                    attendre(100)
                fin
            fin
        fin
        attendre(100)
    fin
''')

# ─── chapitre 19 ──────────────────────────────────────────────────────
h1("19. Les PIC")
p("Les PIC sont des microcontrôleurs « nus » : une puce, quelques "
  "composants autour, et un programmateur pour y écrire le programme. "
  "Français'Script les programme directement, sans autre logiciel.")
h2("Ce qui change sur un PIC")
puces("Les nombres sont des <b>entiers de 0 à 255</b>. Un calcul qui "
      "dépasse repart de zéro : 200 + 100 donne 44. Il faut garder ses "
      "calculs petits, et diviser <b>avant</b> de multiplier quand c'est "
      "possible.",
      "Les broches s'appellent par leur nom de patte : " + m("RB0") + ", " +
      m("RA2") + ", " + m("RC2") + "…",
      "Pas de nombres à virgule, pas de listes, pas de textes à "
      "manipuler.",
      "En échange : un démarrage instantané, une consommation minuscule, "
      "et des timings exacts au millionième de seconde.")
h2("Tutoriel : clignotant commandé (PIC16F84A)")
p("LED + 330 ohms sur <b>RB0</b> (patte 6). Bouton entre <b>RB1</b> "
  "(patte 7) et la masse, avec une résistance de 10 kohms de RB1 vers "
  "le +5 V.")
programme('''
    #cible PIC16F84A
    #horloge 4000000

    LED = RB0
    BOUTON = RB1

    fonction au_demarrage()
        configurer_pin(LED, SORTIE)
        configurer_pin(BOUTON, ENTREE)
    fin

    fonction au_toujours()
        si lire_pin(BOUTON) == 0 alors      # appuyé
            basculer_pin(LED)
            attendre(250)
        sinon
            eteindre_pin(LED)
        fin
    fin
''')
p(m("#horloge 4000000") + " indique la fréquence du quartz (4 MHz) : "
  "Français'Script en a besoin pour que " + m("attendre") + " dure "
  "exactement le bon temps.")
h2("Le temps qui passe : au_minuterie")
p("Sur PIC, une fonction spéciale " + m("au_minuterie") + " est appelée "
  "<b>toutes les 10 ms</b>, quoi que fasse le reste du programme. "
  "Idéale pour compter le temps sans bloquer.")
programme('''
    #cible PIC16F877A
    #horloge 4000000

    LED = RD0
    centiemes = 0
    secondes = 0

    fonction au_minuterie()
        centiemes = centiemes + 1
        si centiemes == 100 alors
            centiemes = 0
            secondes = secondes + 1
        fin
    fin

    fonction au_toujours()
        si secondes >= 5 alors
            basculer_pin(LED)
            secondes = 0
        fin
    fin
''')
note("Garde " + m("au_minuterie") + " très courte : pas d'" +
     m("attendre") + ", pas d'" + m("afficher") + ", pas de "
     "multiplication. Elle interrompt le programme principal ; plus elle "
     "est courte, moins elle le dérange.")
h2("Mesurer et varier sur un PIC16F877A")
p("Le 877A a un convertisseur analogique (" + m("lire_adc(0)") + " pour "
  "AN0, résultat de 0 à 255) et une sortie PWM sur RC2.")
programme('''
    #cible PIC16F877A
    #horloge 4000000

    LED_PWM = RC2

    fonction au_demarrage()
        configurer_pwm(LED_PWM, 1000)
    fin

    fonction au_toujours()
        niveau = lire_adc(0)            # 0 à 255
        pourcent = niveau / 5 * 2       # 0 à 102, sans dépasser 255
        si pourcent > 100 alors
            pourcent = 100
        fin
        regler_pwm(LED_PWM, pourcent)
    fin
''')
p("Pourquoi " + m("niveau / 5 * 2") + " et pas " + m("niveau * 100 / 255") +
  " ? Parce que " + m("niveau * 100") + " dépasserait 255 dès que niveau "
  "vaut 3 ! On réorganise le calcul pour rester sous 255 à chaque étape.")
exercice("Sur PIC16F84A : un bouton sur RB1 (appuyé = 0) compte les "
         "appuis ; au 5<super>e</super>, la LED RB0 s'allume pour de bon.",
         '''
    #cible PIC16F84A
    #horloge 4000000

    LED = RB0
    BOUTON = RB1
    appuis = 0
    avant = 1

    fonction au_toujours()
        etat = lire_pin(BOUTON)
        si etat == 0 et avant == 1 alors
            si appuis < 5 alors
                appuis = appuis + 1
            fin
        fin
        avant = etat
        si appuis >= 5 alors
            allumer_pin(LED)
        fin
        attendre(20)
    fin
''')

# ─── chapitre 20 ──────────────────────────────────────────────────────
h1("20. Les PICAXE")
p("Les PICAXE sont des PIC qui contiennent déjà un petit interpréteur : "
  "on les programme avec un simple câble série-USB, sans programmateur. "
  "Français'Script traduit ton programme dans leur langage et l'envoie.")
h2("Ce qui change sur un PICAXE")
puces("Entiers de <b>0 à 65 535</b> ; pas de virgule ni de négatifs.",
      "Au plus <b>10 variables</b>, paramètres de fonctions compris : la "
      "vérification te prévient si tu en utilises trop.",
      "Les broches s'écrivent <b>entre guillemets</b> : " + m('"B.1"') +
      ", " + m('"C.3"') + ".",
      "Les boutons se câblent vers le +5 V, avec 10 kohms vers la masse : "
      "<b>appuyé = 1</b>.",
      m("lire_adc") + " donne <b>0 à 1023</b>. Attention au calcul du "
      "pourcentage : " + m("lire_adc(POT) * 100") + " atteint 102 300, bien "
      "au-delà de 65 535 ! On écrit " + m("lire_adc(POT) * 10 / 102") +
      " : au plus 10 230 en chemin, et 100 au bout de la course.",
      "Sur la <b>28X2</b> : trois ports (A, B, C), 24 variables, une "
      "horloge de 8 MHz et un terminal série à 9600 bauds. Français'Script "
      "s'occupe des différences (numéros de canaux analogiques, réglages "
      "PWM).")
h2("Tutoriel : le feu tricolore (PICAXE-18M2)")
p("Rouge sur B.0, orange sur B.1, vert sur B.2, chacun avec sa "
  "résistance de 330 ohms. Le feu passe par trois <b>étapes</b> : on les "
  "numérote 0, 1 et 2, et une variable " + m("etape") + " retient où on "
  "en est.")
programme('''
    #cible PICAXE-18M2

    ROUGE = "B.0"
    ORANGE = "B.1"
    VERT = "B.2"
    etape = 0

    fonction tout_eteindre()
        eteindre_pin(ROUGE)
        eteindre_pin(ORANGE)
        eteindre_pin(VERT)
    fin

    fonction au_toujours()
        tout_eteindre()
        si etape == 0 alors
            allumer_pin(ROUGE)
            attendre(3000)
        sinon si etape == 1 alors
            allumer_pin(VERT)
            attendre(3000)
        sinon
            allumer_pin(ORANGE)
            attendre(1000)
        fin
        etape = etape + 1
        si etape > 2 alors
            etape = 0
        fin
    fin
''')
p("Cette idée d'<b>étapes numérotées</b> est exactement celle d'un "
  "grafcet. On la développera au chapitre 22, car elle permet de "
  "construire des automatismes bien plus riches.")
exercice("PICAXE-08M2 : veilleuse. Une photorésistance (avec 10 kohms) "
         "sur C.4, une LED sur C.1. La LED s'allume quand " +
         m('lire_adc("C.4")') + " passe sous 300 et s'éteint au-dessus "
         "de 400.",
         '''
    #cible PICAXE-08M2

    CAPTEUR = "C.4"
    LED = "C.1"

    fonction au_toujours()
        lumiere = lire_adc(CAPTEUR)
        si lumiere < 300 alors
            allumer_pin(LED)
        sinon si lumiere > 400 alors
            eteindre_pin(LED)
        fin
        attendre(100)
    fin
''')

# ─── chapitre 21 bis : linux / réseau ─────────────────────────────────
h1("21. Raspberry Pi et réseau")
h2("Les cartes Linux")
p("Un Raspberry Pi ou un Orange Pi est un vrai petit ordinateur. "
  "Français'Script y fonctionne comme sur PC (textes, listes, nombres à "
  "virgule, fenêtres), avec en plus les broches du connecteur 40 "
  "broches, numérotées de 1 à 40.")
programme('''
    #cible RaspberryPi-400

    LED = 11            # GPIO17 (+ 330 ohms vers la LED)
    BOUTON = 13         # GPIO27, bouton vers la masse (broche 14)

    fonction au_toujours()
        si lire_pin(BOUTON) == 0 alors
            allumer_pin(LED)
        sinon
            eteindre_pin(LED)
        fin
        attendre(20)
    fin
''')
note("Les cartes Linux n'ont pas d'entrée analogique : " + m("lire_adc") +
     " n'y existe pas. Leur PWM est logiciel : parfait pour une LED, trop "
     "imprécis pour un servomoteur.")
h2("Dialoguer avec une appli du PC par le câble")
p("Le câble USB qui sert à programmer la carte peut aussi transporter des "
  "messages pendant que le programme tourne. Une appli du PC (faite avec "
  "VisualCraft, par exemple) reçoit les mesures et renvoie des ordres.")
p("Les messages sont des lignes de texte " + m("NOM=valeur") + ". La carte "
  "envoie avec " + m("afficher") + " ; elle lit ce qui arrive avec :")
puces(m('recevoir_valeur("LED")') + " : la dernière valeur reçue pour ce "
      "nom (ligne " + m("LED=1") + "), 0 tant que rien n'est arrivé. Le "
      "programme ne s'arrête pas pour attendre.",
      m("lire_message()") + " : la prochaine ligne reçue, telle quelle, ou "
      + m('""') + " s'il n'y en a pas (ESP32, Pico, micro:bit).")
programme('''
    #cible ESP32-DevKit

    LED = 2
    POT = 34

    fonction au_demarrage()
        configurer_pin(LED, SORTIE)
    fin

    fonction au_toujours()
        afficher("POT=", lire_adc(POT))          # mesure vers le PC
        si recevoir_valeur("LED") == 1 alors     # ordre venu du PC
            allumer_pin(LED)
        sinon
            eteindre_pin(LED)
        fin
        attendre(200)
    fin
''')
puces("En simulation, tape " + m("LED=1") + " dans la zone d'envoi du "
      "terminal : la LED s'allume.",
      "Sur <b>PICAXE</b>, " + m('recevoir_valeur("LED")') + " attend au "
      "plus 0,1 s une ligne " + m("LED=…") + ", en majuscules. Le câble "
      "est alors réservé aux messages : pour reprogrammer la puce, coupe "
      "l'alimentation, lance l'envoi, puis remets-la.",
      "Sur PICAXE, la puce ne garde pas en mémoire un message arrivé "
      "pendant qu'elle fait autre chose : l'appli du PC doit répéter ses "
      "ordres (par exemple chaque seconde).",
      "En nœuds : le nœud <b>Valeur reçue (câble)</b> (Entrées) fait "
      "la même chose.")
note("Exemples : " + m("esp32_liaison_pc") + " et " +
     m("picaxe_liaison_pc_14m2") + ", en code et en nœuds.")
h2("Envoyer des valeurs sur le réseau (OSC)")
p("L'ESP32 et le Pico W ont le WiFi. Avec le protocole <b>OSC</b>, très "
  "utilisé en régie son et lumière, un potentiomètre devient un fader à "
  "distance pour une console ou un logiciel de spectacle.")
programme('''
    #cible ESP32-DevKit

    POT = 34

    fonction au_demarrage()
        WiFi_connecter("MonReseau", "MotDePasse")
        afficher("Connecté : " + WiFi_adresse_ip())
        OSC_destination("192.168.1.100", 8000)
    fin

    fonction au_toujours()
        niveau = lire_adc(POT) / 4095        # de 0 à 1
        OSC_envoyer("/fader/1", niveau)
        attendre(50)
    fin
''')
puces("Remplace le nom du réseau, le mot de passe, l'adresse IP de "
      "l'ordinateur qui reçoit, et son port OSC.",
      "La plupart des consoles et logiciels attendent une valeur de "
      "<b>0 à 1</b> pour un fader : d'où la division par 4095.",
      "Envoyer toutes les 50 ms (20 fois par seconde) suffit pour un "
      "mouvement fluide sans encombrer le réseau.")
exercice("N'envoie la valeur OSC que lorsqu'elle a changé de plus de 1 % "
         "depuis le dernier envoi, pour soulager le réseau.",
         '''
    #cible ESP32-DevKit

    POT = 34
    dernier = -1

    fonction au_demarrage()
        WiFi_connecter("MonReseau", "MotDePasse")
        OSC_destination("192.168.1.100", 8000)
    fin

    fonction au_toujours()
        niveau = lire_adc(POT) / 4095
        si abs(niveau - dernier) > 0.01 alors
            OSC_envoyer("/fader/1", niveau)
            dernier = niveau
        fin
        attendre(20)
    fin
''')
