# Partie 3 et annexes du livre — lues par generer_livre.py (exec)

partie("Partie 3<br/>Construire de vrais automatismes",
       "Penser en étapes comme un grafcet, faire plusieurs choses à la "
       "fois, passer du code aux nœuds.")

# ─── chapitre 22 ──────────────────────────────────────────────────────
h1("22. Penser en étapes : le grafcet en Français'Script")
p("Dès qu'un montage fait plus qu'une chose, les " + m("si") + " "
  "s'empilent et le programme devient un plat de spaghettis. Les "
  "automaticiens ont une méthode éprouvée : le <b>grafcet</b>. On la "
  "transpose très simplement en Français'Script.")
h2("Le principe")
puces("Le système est toujours dans <b>une étape</b>, et une seule. On "
      "la range dans une variable : " + m("etape") + ".",
      "Chaque étape a ses <b>actions</b> : ce qui est allumé pendant "
      "qu'on y est.",
      "Des <b>transitions</b> font passer d'une étape à une autre quand "
      "leur condition devient vraie (un bouton, un capteur, un temps "
      "écoulé).",
      "On compte le <b>temps passé dans l'étape</b> dans une variable, "
      "remise à zéro à chaque changement d'étape.")
p("Le programme a alors toujours la même forme, en trois blocs :")
code_brut('''
    fonction au_toujours()
        # 1. TRANSITIONS : faut-il changer d'étape ?
        si etape == 0 et <condition> alors
            changer_etape(1)
        sinon si etape == 1 et <condition> alors
            changer_etape(2)
        fin

        # 2. ACTIONS : que fait-on dans l'étape où l'on est ?
        si etape == 0 alors
            ...
        fin

        # 3. LE TEMPS passe
        temps = temps + 1
        attendre(100)
    fin
''', etiquette="Le modèle à recopier")
h2("Tutoriel : le feu piéton, d'abord sur l'ordinateur")
p("Un feu pour voitures avec un bouton d'appel pour les piétons :")
tableau(["Étape", "Actions", "Transition vers l'étape suivante"],
        [["0", "voitures au vert", "un piéton a appelé <b>et</b> le vert "
          "dure depuis au moins 5 s"],
         ["1", "voitures à l'orange", "2 secondes écoulées"],
         ["2", "voitures au rouge, piétons au vert",
          "6 secondes écoulées → retour à l'étape 0"]],
        [1.6 * cm, 6 * cm, 9.4 * cm])
p("Avant de câbler, on teste la <b>logique</b> sur l'ordinateur : une "
  "boucle " + m("pour") + " fait passer le temps seconde par seconde, et "
  "on décide à l'avance quand le piéton appuie (à 2 s et à 15 s).")
programme('''
    #cible PC

    etape = 0
    temps = 0           # secondes passées dans l'étape
    appel = 0           # 1 = un piéton attend
    NOMS = ["voitures VERT", "voitures ORANGE", "voitures ROUGE, piétons VERT"]

    fonction changer_etape(nouvelle, t)
        etape = nouvelle
        temps = 0
        afficher("t = " + t + " s → étape " + nouvelle + " : " + NOMS[nouvelle])
    fin

    fonction au_demarrage()
        afficher("t = 0 s → étape 0 : " + NOMS[0])
        pour t de 1 à 24 faire
            si t == 2 ou t == 15 alors
                appel = 1
                afficher("t = " + t + " s   (un piéton appuie)")
            fin
            # transitions
            si etape == 0 et appel == 1 et temps >= 5 alors
                appel = 0
                changer_etape(1, t)
            sinon si etape == 1 et temps >= 2 alors
                changer_etape(2, t)
            sinon si etape == 2 et temps >= 6 alors
                changer_etape(0, t)
            fin
            temps = temps + 1
        fin
    fin
''')
p("Le journal montre que tout est juste : l'appel de 2 s attend la fin "
  "des 5 s de vert minimum, l'orange dure 2 s, le rouge 6 s. On peut "
  "maintenant passer à la carte en confiance.")
h2("Le même feu sur ESP32")
p("On ne change que trois choses : les vraies broches, le bouton lu par " +
  m("quand_front") + ", et le temps compté en <b>dixièmes de seconde</b> "
  "(un tour de " + m("au_toujours") + " toutes les 100 ms).")
programme('''
    #cible ESP32-DevKit

    V_VERT = 5          # feu voitures
    V_ORANGE = 18
    V_ROUGE = 19
    P_VERT = 21         # feu piétons
    BOUTON = 4          # bouton d'appel, vers la masse

    etape = 0
    temps = 0           # dixièmes de seconde passés dans l'étape
    appel = 0

    fonction bouton_appuye()
        appel = 1
    fin

    fonction changer_etape(nouvelle)
        etape = nouvelle
        temps = 0
    fin

    fonction au_demarrage()
        quand_front(BOUTON, bouton_appuye)
    fin

    fonction au_toujours()
        # 1. transitions
        si etape == 0 et appel == 1 et temps >= 50 alors
            appel = 0
            changer_etape(1)
        sinon si etape == 1 et temps >= 20 alors
            changer_etape(2)
        sinon si etape == 2 et temps >= 60 alors
            changer_etape(0)
        fin
        # 2. actions
        eteindre_pin(V_VERT)
        eteindre_pin(V_ORANGE)
        eteindre_pin(V_ROUGE)
        eteindre_pin(P_VERT)
        si etape == 0 alors
            allumer_pin(V_VERT)
        sinon si etape == 1 alors
            allumer_pin(V_ORANGE)
        sinon
            allumer_pin(V_ROUGE)
            allumer_pin(P_VERT)
        fin
        # 3. le temps passe
        temps = temps + 1
        attendre(100)
    fin
''')
astuce("Dessine toujours ton grafcet sur papier avant d'écrire : un "
       "rectangle par étape, un trait par transition avec sa condition. "
       "Le programme s'écrit ensuite presque tout seul, ligne pour ligne.")
h2("Faire deux choses à la fois")
p("Avec " + m("attendre(3000)") + ", la carte dort 3 secondes et ne voit "
  "plus rien. La méthode des étapes résout ce problème : chaque tour de " +
  m("au_toujours") + " est court (100 ms), et les durées sont des "
  "<b>compteurs</b>. On peut donc faire tourner plusieurs « grafcets » "
  "côte à côte, chacun avec ses variables.")
programme('''
    #cible ESP32-DevKit

    TEMOIN = 2          # clignote en permanence (« je suis vivant »)
    LAMPE = 5           # minuterie de 10 s
    BOUTON = 4

    tours_temoin = 0
    reste_lampe = 0

    fonction appui()
        reste_lampe = 100
    fin

    fonction au_demarrage()
        quand_front(BOUTON, appui)
    fin

    fonction au_toujours()
        # tâche 1 : le témoin change d'état toutes les 5 × 100 ms
        tours_temoin = tours_temoin + 1
        si tours_temoin >= 5 alors
            tours_temoin = 0
            basculer_pin(TEMOIN)
        fin
        # tâche 2 : la minuterie de la lampe
        si reste_lampe > 0 alors
            allumer_pin(LAMPE)
            reste_lampe = reste_lampe - 1
        sinon
            eteindre_pin(LAMPE)
        fin
        attendre(100)
    fin
''')
h2("Exercice de synthèse : la porte de garage")
p("Une porte motorisée : un bouton, un moteur qui monte (broche 5), un "
  "moteur qui descend (broche 18), un fin de course haut (broche 13) et "
  "un fin de course bas (broche 14), tous deux reliés à la masse quand ils "
  "sont actionnés (lus à 0).")
exercice("Écris le grafcet : 0 = fermée, attente ; un appui → 1 = "
         "ouverture jusqu'au fin de course haut → 2 = ouverte, attente 20 s "
         "(ou un appui) → 3 = fermeture jusqu'au fin de course bas → 0. "
         "Pendant la fermeture, un appui fait rouvrir (sécurité).",
         '''
    #cible ESP32-DevKit

    MONTEE = 5
    DESCENTE = 18
    FDC_HAUT = 13
    FDC_BAS = 14
    BOUTON = 4

    etape = 0
    temps = 0
    appui = 0

    fonction bouton()
        appui = 1
    fin

    fonction changer_etape(nouvelle)
        etape = nouvelle
        temps = 0
        appui = 0
    fin

    fonction au_demarrage()
        quand_front(BOUTON, bouton)
    fin

    fonction au_toujours()
        # transitions
        si etape == 0 et appui == 1 alors
            changer_etape(1)
        sinon si etape == 1 et lire_pin(FDC_HAUT) == 0 alors
            changer_etape(2)
        sinon si etape == 2 et (temps >= 200 ou appui == 1) alors
            changer_etape(3)
        sinon si etape == 3 et appui == 1 alors
            changer_etape(1)                    # sécurité : on rouvre
        sinon si etape == 3 et lire_pin(FDC_BAS) == 0 alors
            changer_etape(0)
        fin
        # actions
        si etape == 1 alors
            eteindre_pin(DESCENTE)
            allumer_pin(MONTEE)
        sinon si etape == 3 alors
            eteindre_pin(MONTEE)
            allumer_pin(DESCENTE)
        sinon
            eteindre_pin(MONTEE)
            eteindre_pin(DESCENTE)
        fin
        temps = temps + 1
        attendre(100)
    fin
''', explication="On éteint toujours un sens <b>avant</b> d'allumer "
     "l'autre : les deux commandes du moteur ne doivent jamais être "
     "actives en même temps.")

# ─── chapitre 23 ──────────────────────────────────────────────────────
h1("23. Du code aux nœuds")
p("Le mode <b>Nœuds</b> permet de construire un programme en reliant des "
  "boîtes par des fils, comme un schéma : une entrée, une opération, une "
  "sortie. Français'Script écrit le programme correspondant, en vrai "
  "code, que tu peux lire et étudier.")
image("noeuds.png", "Le mode Nœuds : les boîtes à gauche, le schéma au "
      "centre, les réglages du nœud choisi à droite.")
h2("Lire un schéma")
puces("À gauche de chaque nœud : ses <b>entrées</b>. À droite : ses "
      "<b>sorties</b>.",
      "Un fil emmène la valeur d'une sortie vers une entrée.",
      "Le schéma est calculé <b>à chaque tour</b>, des entrées (capteurs, "
      "boutons) vers les sorties (LED, afficheurs) : c'est exactement "
      "la boucle " + m("au_toujours") + ".")
h2("Comparer les deux versions")
p("Dans le panneau <b>Exemples</b>, la plupart des exemples ont une "
  "ligne « ⊶ en nœuds » sous leur nom. Ouvre les deux versions côte à "
  "côte, par exemple <b>Compteur tm1637</b> :")
puces("La version <b>code</b> est écrite à la main : courte, avec une "
      "boucle " + m("tantque") + ".",
      "La version <b>nœuds</b> relie un Clignotant (un top toutes les "
      "200 ms) à un Front (on ne garde que le passage à 1), à un "
      "Compteur, puis à l'Afficheur 4 chiffres.",
      "Dans l'onglet du code de la version nœuds, chaque nœud est devenu "
      "un petit paragraphe commenté. Les durées y sont comptées en "
      "<b>tours</b> : c'est la méthode des compteurs du chapitre 22.")
h2("Tutoriel : le télérupteur en nœuds")
etapes("Choisis la carte <b>ESP32-DevKit</b>, puis <b>Affichage › "
       "Nœuds</b>.",
       "Dans la liste, catégorie <b>Entrées</b>, fais glisser une "
       "<b>Entrée</b> sur le schéma. Dans ses réglages : broche 4, appui = "
       "0.",
       "Catégorie <b>Mémoire et temps</b> : ajoute un "
       "<b>Télérupteur</b>.",
       "Catégorie <b>Sorties</b> : ajoute une <b>Sortie</b>, broche 5.",
       "Tire un fil de la sortie « État » de l'Entrée vers l'entrée du "
       "Télérupteur, puis de la sortie du Télérupteur vers la Sortie.",
       "Clique sur <b>Simuler</b> ou ouvre le <b>Montage simulé</b> : "
       "chaque appui allume ou éteint la LED.",
       "Ouvre l'onglet du code : retrouve la mémoire de l'état précédent "
       "du bouton, comme au chapitre 14.")
h2("Quand choisir les nœuds, quand choisir le code ?")
tableau(["Les nœuds", "Le code"],
        [["voir d'un coup d'œil qui commande quoi",
          "tout est possible : fonctions, listes, textes, fenêtres"],
         ["montages simples : capteur → traitement → sortie",
          "logique à étapes (grafcet), calculs, protocoles"],
         ["découvrir, expliquer, montrer à quelqu'un",
          "programmes longs, réutilisables, bien commentés"]],
        [8.5 * cm, 8.5 * cm])
astuce("Les deux se complètent : commence un montage en nœuds, ouvre le "
       "code produit, et sers-t'en de point de départ pour écrire ta "
       "propre version à la main.")
p("<b>À toi :</b> refais en nœuds la veilleuse du chapitre 15 (Entrée "
  "analogique broche 34 → Comparer « &lt; 1000 » → Sortie broche 5), "
  "puis compare avec l'exemple « Veilleuse » des PICAXE, qui existe dans "
  "les deux versions.")

# ─── chapitre 24 ──────────────────────────────────────────────────────
h1("24. Mener son propre projet")
p("Tu as maintenant tous les outils. Voici la méthode pour qu'un projet "
  "aboutisse, plutôt que de finir au fond d'un tiroir.")
h2("1. Écrire ce qu'on veut, en une phrase par fonction")
p("« Quand il fait nuit et que quelqu'un passe, la lampe s'allume 2 "
  "minutes. » Puis lister les entrées (capteur de lumière, détecteur de "
  "mouvement), les sorties (relais de la lampe), et les étapes.")
h2("2. Avancer par petits morceaux testés")
etapes("Faire clignoter une LED sur la carte : on sait que la chaîne "
       "atelier → carte marche.",
       "Lire chaque capteur seul, en affichant sa valeur.",
       "Commander chaque sortie seule.",
       "Assembler la logique, en simulation d'abord.",
       "Essayer en vrai, avec une LED à la place du relais.")
p("Un morceau qui marche est une base solide ; dix morceaux écrits d'un "
  "coup et jamais essayés sont dix pannes mélangées.")
h2("3. Garder des versions")
p("Avant une grosse modification, enregistre une copie : " +
  m("lampe_v1.fsp") + ", " + m("lampe_v2.fsp") + "… Si tout casse, tu "
  "repars de la version qui marchait.")
h2("4. Commenter pour le « toi » de dans six mois")
code_brut('''
    # Lampe de jardin automatique — ESP32
    # Câblage : LDR + 10 k sur GPIO34, PIR sur GPIO4, relais sur GPIO5
    # v2 : ajout de l'hystérésis sur la lumière (plus de clignotement)

    NUIT = 900          # en dessous : il fait nuit (à régler sur place)
    DUREE = 1200        # 2 minutes, en dixièmes de seconde
''', etiquette="Un en-tête utile")
h2("Idées de projets")
tableau(["Projet", "Carte conseillée", "Ce qu'on y apprend"],
        [["Arrosage automatique (capteur d'humidité, pompe)", "ESP32",
          "seuil, hystérésis, minuterie"],
         ["Compte-tours de vélo ou de moto", "ESP32 + TM1637",
          "comptage d'impulsions, calcul de vitesse"],
         ["Jeu de réflexes : la LED s'allume au hasard, on appuie vite",
          "micro:bit", "hasard, mesure du temps, score"],
         ["Fader OSC pour la régie lumière", "ESP32",
          "WiFi, OSC, filtrage des valeurs"],
         ["Chenillard de vitrine programmable", "PICAXE-18M2",
          "listes d'étapes, temporisations"],
         ["Station météo d'atelier sur écran LCD", "ESP32 + LCD",
          "capteurs, affichage, moyenne"]],
        [6.6 * cm, 3.4 * cm, 7 * cm])

# ═════════════════════════════════════════════════════════════════════
partie("Annexes", "Les solutions des exercices, l'aide-mémoire et le "
       "lexique.")
h1("A. Solutions des exercices")
p("Il y a toujours plusieurs bonnes solutions : si ton programme fait ce "
  "qui est demandé, il est juste, même s'il ne ressemble pas à celui-ci. "
  "Pour les exercices sur l'ordinateur, la console montre le résultat "
  "obtenu en exécutant la solution.")
solutions()

h1("B. Aide-mémoire du langage")
tableau(["Écriture", "Sens"],
        [[m("#cible ESP32-DevKit"), "la carte visée (première ligne)"],
         [m("# texte"), "commentaire, ignoré"],
         [m("LED = 5"), "ranger une valeur dans une variable"],
         [m('"texte"'), "un texte ; " + m("\\n") + " à la ligne"],
         [m("+ - * / %"), "calculs (% = reste de la division)"],
         [m("== != < > <= >="), "comparaisons"],
         [m("et  ou  non"), "combiner des conditions"],
         [m("vrai  faux"), "les deux valeurs d'une condition"],
         [m("[1, 2, 3]") + ", " + m("liste[0]"),
          "une liste ; son premier élément"],
         [m("si … alors … sinon si … alors … sinon … fin"), "décider"],
         [m("pour i de 1 à 10 pas 2 faire … fin"),
          "répéter un nombre connu de fois"],
         [m("tantque condition faire … fin"), "répéter tant que"],
         [m("fonction nom(a, b) … fin"), "définir une fonction"],
         [m("retourner valeur"), "renvoyer un résultat"],
         [m("fonction au_demarrage()"), "exécutée une fois au démarrage"],
         [m("fonction au_toujours()"), "répétée sans fin (cartes)"],
         [m("fonction au_minuterie()"), "toutes les 10 ms (PIC)"]],
        [8 * cm, 9 * cm])
h2("Les fonctions les plus utiles")
tableau(["Fonction", "Rôle"],
        [[m("afficher(x)"), "écrire dans la console"],
         [m("demander(question)"), "poser une question (PC)"],
         [m("attendre(ms)"), "pause en millisecondes"],
         [m("aleatoire(min, max)"), "nombre entier au hasard"],
         [m("abs(x)  min(a, b)  max(a, b)"), "valeur absolue, minimum, "
          "maximum"],
         [m("configurer_pin(b, SORTIE)"), "broche en sortie (ou ENTREE)"],
         [m("allumer_pin(b)  eteindre_pin(b)  basculer_pin(b)"),
          "commander une sortie"],
         [m("lire_pin(b)"), "lire une entrée : 0 ou 1"],
         [m("lire_adc(b)"), "mesurer une tension (0 à 4095 sur ESP32)"],
         [m("configurer_pwm(b, f)  regler_pwm(b, %)"),
          "puissance variable"],
         [m("quand_front(b, fonction)"), "réagir à chaque appui"],
         [m("creer_afficheur_tm1637(clk, dio)"), "afficheur 4 chiffres"],
         [m("afficher_nombre(aff, n)"), "afficher un nombre"],
         [m("creer_lcd_i2c(0x27, 16, 2)"), "écran LCD"],
         [m("lcd_ecrire(ecran, ligne, colonne, texte)"),
          "écrire sur l'écran LCD"]],
        [8 * cm, 9 * cm])
p("La liste complète, carte par carte, est dans le <b>mode d'emploi</b> "
  "(menu Aide), au chapitre « Les fonctions, cible par cible ».")
h2("Calculs utiles")
tableau(["Besoin", "Formule"],
        [["Résistance d'une LED", "R = (U alim − U led) / I   (I en "
          "ampères : 15 mA = 0.015)"],
         ["Passer d'une plage à une autre",
          m("c + (v - a) * (d - c) / (b - a)")],
         ["Mesure ESP32 / Pico en volts", m("v * 3.3 / 4095")],
         ["Mesure en pourcent", m("v * 100 / 4095") + " (PIC : " +
          m("v / 5 * 2") + ")"],
         ["Servo à 50 Hz", m("2.5 + angle * 10 / 180") + " %"],
         ["Durée en tours de boucle", "durée (ms) / pause de la boucle (ms)"],
         ["km/h en m/s", "÷ 3.6"]],
        [5.5 * cm, 11.5 * cm])

h1("C. Petit lexique")
tableau(["Mot", "Définition"],
        [["Broche", "patte d'un composant ou trou d'un connecteur, par "
          "laquelle la carte lit ou commande"],
         ["Bloc", "suite d'ordres entre une ouverture (si, pour, "
          "fonction…) et son fin"],
         ["Boucle", "partie du programme qui se répète"],
         ["Compiler", "traduire le programme dans le langage de la carte"],
         ["Condition", "question dont la réponse est vrai ou faux"],
         ["Drapeau", "variable vrai/faux (ou 0/1) qui retient qu'un "
          "événement a eu lieu"],
         ["Étape", "situation stable d'un automatisme (grafcet)"],
         ["Front", "instant où un signal passe de 0 à 1 ou de 1 à 0"],
         ["Fonction", "morceau de programme nommé, qu'on peut appeler"],
         ["Hystérésis", "deux seuils différents pour allumer et éteindre, "
          "pour éviter les hésitations"],
         ["Masse (GND)", "le 0 V, référence commune de tout le montage"],
         ["Paramètre", "valeur transmise à une fonction"],
         ["PWM", "allumer/éteindre très vite pour doser une puissance"],
         ["Rebond", "contacts parasites d'un bouton qui se ferme"],
         ["Résistance de tirage", "résistance qui maintient une entrée à "
          "1 (ou à 0) quand rien n'y est relié"],
         ["Simulation", "exécution du programme sans la vraie carte"],
         ["Transition", "condition qui fait passer d'une étape à une autre"],
         ["Variable", "boîte nommée qui contient une valeur"],
         ["Variable partagée", "variable visible par toutes les fonctions"]],
        [4.2 * cm, 12.8 * cm])
