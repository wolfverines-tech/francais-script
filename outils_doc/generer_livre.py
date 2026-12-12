"""Fabrique le livre d'apprentissage de Français'Script (PDF).
Usage : python outils_doc/generer_livre.py
Chaque programme est vérifié, compilé, et ceux pour l'ordinateur sont
exécutés : ce qu'ils affichent est recopié tel quel dans le livre."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from livre_base import *          # noqa: F401,F403,E402
from livre_base import H, NB_PROGRAMMES, EXERCICES  # noqa: E402

SORTIE = "/tmp/manuel/Francais_Script_livre_apprentissage.pdf"

couverture("Apprendre à programmer<br/>avec Français'Script",
           "Le livre d'apprentissage",
           "Des leçons pas à pas, des tutoriels de montages et des "
           "exercices corrigés,<br/>de la première ligne de programme au "
           "premier montage qui marche.")

# ═════════════════════════════════════════════════════════════════════
partie("Partie 1<br/>Les bases, sur l'ordinateur",
       "Afficher, calculer, décider, répéter : tout ce qu'il faut savoir "
       "avant de brancher une carte.")
# ═════════════════════════════════════════════════════════════════════

h1("1. Avant de commencer")
p("Ce livre complète le <b>mode d'emploi</b>. Le mode d'emploi décrit "
  "l'atelier bouton par bouton et liste toutes les fonctions. Ce livre, "
  "lui, t'apprend à <b>programmer</b> : on part de zéro, on avance par "
  "petites leçons, et chaque leçon se termine par des exercices.")
h2("Ce qu'est un programme")
p("Un programme est une <b>liste d'ordres</b> donnés à une machine, dans "
  "un ordre précis. La machine les exécute un par un, sans réfléchir et "
  "sans rien deviner : si l'ordre est mal écrit, elle s'arrête et le dit. "
  "C'est exactement comme une recette de cuisine ou un grafcet : des "
  "étapes, des conditions pour passer à la suivante, et des actions.")
p("Français'Script a été pensé pour qu'on écrive ces ordres <b>en "
  "français</b> : " + m("afficher") + ", " + m("attendre") + ", " +
  m("si … alors … fin") + ", " + m("pour i de 1 à 10 faire") + ". Le même "
  "langage sert pour l'ordinateur, l'ESP32, le Pico, le micro:bit, les PIC, "
  "les PICAXE et les cartes Linux comme le Raspberry Pi.")
h2("Comment lire ce livre")
puces("La <b>partie 1</b> se fait entièrement sur l'ordinateur (carte "
      "« Ordinateur ») : pas besoin de matériel. On y apprend tout le "
      "langage.",
      "La <b>partie 2</b> passe aux cartes électroniques : LED, boutons, "
      "potentiomètres, afficheurs. Tout peut d'abord être essayé en "
      "<b>simulation</b>, avant de brancher quoi que ce soit.",
      "La <b>partie 3</b> montre comment organiser un vrai projet : "
      "découper en étapes (comme un grafcet), et passer du code aux nœuds.",
      "À la fin : les <b>solutions</b> de tous les exercices, un "
      "<b>aide-mémoire</b> et un petit lexique.")
p("Dans les pages qui suivent, tu trouveras toujours la même présentation :")
programme('''
    #cible PC

    fonction au_demarrage()
        afficher("Ceci est un programme à taper")
    fin
''', etiquette="À taper — le programme, à recopier dans l'éditeur")
p("Le cadre clair contient le programme. Le cadre sombre montre ce que "
  "le programme <b>affiche vraiment</b> : tous les programmes de ce livre "
  "ont été exécutés pour fabriquer ces pages. Quand le programme pose une "
  "question, la réponse tapée est notée après le signe ▸.")
astuce("Recopie les programmes à la main plutôt que de les copier-coller : "
       "c'est en tapant qu'on retient, et qu'on apprend à repérer ses "
       "fautes de frappe.")
h2("L'atelier en deux minutes")
image("atelier.png", "L'atelier : l'éditeur au centre, la console en bas, "
      "les panneaux à gauche et à droite.")
puces("<b>L'éditeur</b> (au centre) : c'est là qu'on écrit.",
      "<b>Lancer</b> : exécute le programme. Ce qu'il affiche apparaît dans "
      "la <b>console</b>, en bas.",
      "<b>Pas à pas</b> : exécute une ligne à la fois, pour voir ce qui se "
      "passe (leçon 9).",
      "<b>Vérifier</b> : relit le programme et signale les fautes, sans le "
      "lancer.",
      "<b>Carte</b> (en haut à droite) : la machine visée. Pour la partie 1, "
      "choisis <b>Ordinateur</b>.",
      "Le menu <b>Affichage</b> ouvre les panneaux : Variables, Exemples, "
      "Ma carte, Nœuds, Montage simulé.")

# ─── leçon 2 ──────────────────────────────────────────────────────────
h1("2. Leçon 1 : afficher")
p("Le tout premier ordre à connaître est " + m("afficher") + " : il écrit "
  "quelque chose dans la console.")
programme('''
    #cible PC

    fonction au_demarrage()
        afficher("Bonjour !")
        afficher("Je m'appelle Français'Script.")
    fin
''')
h2("Ligne par ligne")
puces(m("#cible PC") + " dit pour quelle machine est le programme. Ici, "
      "l'ordinateur. L'atelier l'écrit pour toi quand tu choisis la carte.",
      m("fonction au_demarrage()") + " ouvre le bloc des ordres exécutés "
      "<b>une fois, au démarrage</b>.",
      "Les deux " + m("afficher") + " sont <b>décalés de 4 espaces</b> : "
      "ils sont <i>dans</i> le bloc. La touche Tab fait le décalage.",
      m("fin") + " ferme le bloc. Tout bloc ouvert se ferme par " +
      m("fin") + ".")
p("Le texte se met entre <b>guillemets droits</b> " + m('"…"') + ". Les "
  "ordres sont exécutés de haut en bas, dans l'ordre où ils sont écrits.")
h2("Les commentaires")
p("Tout ce qui suit un " + m("#") + " est un <b>commentaire</b> : la "
  "machine l'ignore. Il sert à expliquer le programme… à toi-même, dans "
  "trois mois.")
programme('''
    #cible PC

    # Mon premier programme commenté
    fonction au_demarrage()
        afficher("Ligne 1")     # ceci s'affiche
        # afficher("Ligne 2")   cette ligne est « éteinte »
        afficher("Ligne 3")
    fin
''')
astuce("Mettre un " + m("#") + " devant une ligne est la façon la plus "
       "simple de la désactiver pour un essai, sans l'effacer.")
h2("Afficher des nombres et sauter des lignes")
programme('''
    #cible PC

    fonction au_demarrage()
        afficher(42)
        afficher(3.5)
        afficher("Première ligne\\nDeuxième ligne")
        afficher("Il a dit \\"bonjour\\"")
    fin
''')
puces("Les nombres s'écrivent <b>sans guillemets</b>, et les décimaux avec "
      "un <b>point</b> : " + m("3.5") + " (pas " + m("3,5") + ").",
      m("\\n") + " dans un texte passe à la ligne.",
      m('\\"') + " met un guillemet à l'intérieur d'un texte.")
h2("Les erreurs, ce n'est pas grave")
p("Tape ce programme, avec sa faute :")
code_brut('''
    #cible PC

    fonction au_demarrage()
        afficher("Bonjour)
    fin
''', etiquette="Programme avec une faute")
p("Le guillemet fermant manque. En cliquant sur <b>Lancer</b>, l'atelier "
  "refuse et surligne la ligne fautive, avec un message en français "
  "(« Chaîne non terminée »). On corrige, on relance. Les erreurs font "
  "partie du travail : même les programmeurs chevronnés en font toute la "
  "journée.")
image("erreur.png", "Une erreur est signalée sur sa ligne, en français.",
      14 * cm)
h2("Exercices")
exercice("Écris un programme qui affiche ton prénom sur une ligne, puis "
         "ta ville sur la ligne suivante.",
         '''
    #cible PC

    fonction au_demarrage()
        afficher("Fabrice")
        afficher("Marseille")
    fin
''')
exercice("Affiche un petit cadre de trois lignes, avec un seul " +
         m("afficher") + " (indice : " + m("\\n") + ").",
         '''
    #cible PC

    fonction au_demarrage()
        afficher("+-------+\\n| Salut |\\n+-------+")
    fin
''')

# ─── leçon 3 ──────────────────────────────────────────────────────────
h1("3. Leçon 2 : variables et calculs")
p("Une <b>variable</b> est une boîte avec un nom, dans laquelle on range "
  "une valeur. On la crée en lui donnant une valeur avec " + m("=") + ".")
programme('''
    #cible PC

    fonction au_demarrage()
        pommes = 12
        poires = 5
        total = pommes + poires
        afficher(total)
    fin
''')
p("Lis " + m("total = pommes + poires") + " ainsi : « calcule pommes + "
  "poires, et range le résultat dans la boîte total ». Le signe " + m("=") +
  " n'est pas une égalité mathématique, c'est un <b>rangement</b>. C'est "
  "pourquoi on peut écrire :")
programme('''
    #cible PC

    fonction au_demarrage()
        compteur = 0
        compteur = compteur + 1
        compteur = compteur + 1
        afficher(compteur)
    fin
''')
p("À chaque ligne, on prend la valeur actuelle, on ajoute 1, et on range "
  "le résultat dans la même boîte. C'est le geste le plus courant de la "
  "programmation : <b>compter</b>.")
h2("Les noms de variables")
puces("Des lettres, des chiffres et le souligné " + m("_") + ", sans "
      "espace, sans commencer par un chiffre : " + m("temperature") + ", " +
      m("nb_appuis") + ", " + m("led2") + ".",
      "Majuscules et minuscules comptent : " + m("Total") + " et " +
      m("total") + " sont deux boîtes différentes.",
      "L'habitude : les <b>minuscules</b> pour ce qui change "
      "(" + m("compteur") + "), les <b>MAJUSCULES</b> pour ce qui ne bouge "
      "pas, comme un numéro de broche (" + m("LED = 2") + ").",
      "Choisis des noms qui disent ce qu'ils contiennent : " +
      m("vitesse_kmh") + " vaut mieux que " + m("v") + ".")
h2("Les opérations")
tableau(["Écriture", "Sens", "Exemple", "Résultat"],
        [["+", "addition", m("7 + 2"), "9"],
         ["-", "soustraction", m("7 - 2"), "5"],
         ["*", "multiplication", m("7 * 2"), "14"],
         ["/", "division", m("7 / 2"), "3.5"],
         ["%", "reste de la division", m("7 % 2"), "1"],
         ["( )", "grouper", m("(2 + 3) * 4"), "20"]],
        [2.2 * cm, 4.5 * cm, 4.5 * cm, 5.8 * cm])
programme('''
    #cible PC

    fonction au_demarrage()
        afficher(2 + 3 * 4)
        afficher((2 + 3) * 4)
        afficher(17 % 5)
        afficher(10 / 4)
    fin
''')
p("Comme à l'école, la multiplication passe avant l'addition. En cas de "
  "doute, mets des parenthèses : elles ne coûtent rien.")
astuce("Le reste " + m("%") + " sert plus qu'on ne croit : " +
       m("n % 2") + " vaut 0 si n est pair et 1 s'il est impair ; " +
       m("secondes % 60") + " donne les secondes d'une minute entamée.")
h2("Mélanger texte et nombres")
p("Le signe " + m("+") + " entre un texte et un nombre <b>colle</b> le "
  "nombre au texte :")
programme('''
    #cible PC

    fonction au_demarrage()
        prix = 4.5
        quantite = 3
        afficher("Prix total : " + prix * quantite + " euros")
    fin
''')
h2("Tutoriel : convertir des minutes")
p("On veut savoir combien d'heures et de minutes font 135 minutes.")
etapes("135 divisé par 60 donne 2,25 : il y a donc <b>2 heures</b> "
       "entières.",
       "Le reste de 135 divisé par 60 donne les <b>minutes restantes</b> : "
       "15.",
       "Pour obtenir 2 sans les décimales, on enlève d'abord le reste : "
       "(135 − 15) / 60 = 2.")
programme('''
    #cible PC

    fonction au_demarrage()
        duree = 135
        minutes = duree % 60
        heures = (duree - minutes) / 60
        afficher(duree + " min = " + heures + " h " + minutes)
    fin
''')
p("Le résultat s'affiche " + m("2.0") + " : une division donne toujours "
  "un nombre à virgule sur l'ordinateur. Ce n'est pas faux, juste "
  "bavard. Sur les PIC et les PICAXE, qui ne connaissent que les entiers, "
  "il s'afficherait 2.")
h2("Exercices")
exercice("Une moto consomme 5.2 litres aux 100 km. Calcule et affiche la "
         "consommation pour un trajet de 340 km.",
         '''
    #cible PC

    fonction au_demarrage()
        conso = 5.2
        trajet = 340
        litres = conso * trajet / 100
        afficher("Il faut " + litres + " litres")
    fin
''')
exercice("Une LED rouge a une tension de 2 V et doit recevoir 0.015 A "
         "(15 mA). Sur une alimentation de 5 V, la résistance vaut "
         "(5 − 2) / 0.015. Affiche sa valeur en ohms.",
         '''
    #cible PC

    fonction au_demarrage()
        alim = 5
        tension_led = 2
        courant = 0.015
        r = (alim - tension_led) / courant
        afficher("Résistance : " + r + " ohms")
    fin
''', explication="On prendra la valeur normalisée juste au-dessus : "
     "220 ohms.")
exercice("Convertis 7384 secondes en heures, minutes et secondes.",
         '''
    #cible PC

    fonction au_demarrage()
        total = 7384
        secondes = total % 60
        minutes_totales = (total - secondes) / 60
        minutes = minutes_totales % 60
        heures = (minutes_totales - minutes) / 60
        afficher(heures + " h " + minutes + " min " + secondes + " s")
    fin
''')

# ─── leçon 4 ──────────────────────────────────────────────────────────
h1("4. Leçon 3 : poser une question")
p(m("demander") + " affiche une question, attend que l'on tape une "
  "réponse dans la console, et renvoie cette réponse. Dans l'atelier, on "
  "tape la réponse dans le champ <b>Réponse au programme</b>, sous la "
  "console, puis on appuie sur Entrée.")
programme('''
    #cible PC

    fonction au_demarrage()
        prenom = demander("Comment t'appelles-tu ?")
        afficher("Enchanté, " + prenom + " !")
    fin
''', reponses=["Fabrice"])
h2("Une réponse qui est un nombre")
p("Si la réponse tapée est un nombre, " + m("demander") + " renvoie un "
  "<b>nombre</b> : on peut calculer avec. On peut même taper une virgule "
  "(« 3,5 ») : elle est comprise comme un point.")
programme('''
    #cible PC

    fonction au_demarrage()
        annee = demander("En quelle année es-tu né ?")
        age = 2026 - annee
        afficher("Cette année, tu fêtes tes " + age + " ans.")
    fin
''', reponses=["1975"])
h2("Tutoriel : la calculatrice de résistance")
p("Reprenons le calcul de résistance de l'exercice 4, mais cette fois "
  "c'est l'utilisateur qui donne les valeurs.")
programme('''
    #cible PC

    # Calcul de la résistance d'une LED
    fonction au_demarrage()
        afficher("=== Résistance pour une LED ===")
        alim = demander("Tension d'alimentation (V) ?")
        led = demander("Tension de la LED (V) ?")
        ma = demander("Courant voulu (mA) ?")
        r = (alim - led) / (ma / 1000)
        afficher("Il faut une résistance de " + r + " ohms.")
    fin
''', reponses=["12", "3,2", "20"])
p("Remarque " + m("ma / 1000") + " : on demande des milliampères, plus "
  "parlants, et on les convertit en ampères pour le calcul.")
h2("Exercices")
exercice("Demande une température en degrés Celsius et affiche-la en "
         "degrés Fahrenheit (F = C × 9 / 5 + 32).",
         '''
    #cible PC

    fonction au_demarrage()
        c = demander("Température en °C ?")
        f = c * 9 / 5 + 32
        afficher(c + " °C = " + f + " °F")
    fin
''', reponses=["20"])
exercice("Demande la distance d'une étape (km) et la vitesse moyenne "
         "prévue (km/h), puis affiche la durée en minutes.",
         '''
    #cible PC

    fonction au_demarrage()
        distance = demander("Distance de l'étape (km) ?")
        vitesse = demander("Vitesse moyenne (km/h) ?")
        minutes = distance / vitesse * 60
        afficher("Durée : " + minutes + " minutes")
    fin
''', reponses=["180", "45"])

# ─── leçon 5 ──────────────────────────────────────────────────────────
h1("5. Leçon 4 : décider")
p("Un programme devient intéressant quand il <b>choisit</b> quoi faire "
  "selon la situation. C'est le rôle de " + m("si … alors … fin") + ".")
programme('''
    #cible PC

    fonction au_demarrage()
        temperature = demander("Température de l'atelier ?")
        si temperature < 15 alors
            afficher("Il fait froid : allume le chauffage.")
        fin
        afficher("Bonne journée !")
    fin
''', reponses=["11"])
p("Les ordres placés entre " + m("alors") + " et " + m("fin") + " ne "
  "s'exécutent <b>que si</b> la condition est vraie. La dernière ligne, "
  "elle, s'exécute toujours.")
h2("Sinon")
programme('''
    #cible PC

    fonction au_demarrage()
        niveau = demander("Niveau de la batterie (%) ?")
        si niveau < 20 alors
            afficher("Batterie faible, recharge !")
        sinon
            afficher("Batterie correcte.")
        fin
    fin
''', reponses=["64"])
h2("Plusieurs cas : sinon si")
programme('''
    #cible PC

    fonction au_demarrage()
        vitesse = demander("Vitesse (km/h) ?")
        si vitesse == 0 alors
            afficher("À l'arrêt")
        sinon si vitesse < 50 alors
            afficher("En ville")
        sinon si vitesse < 90 alors
            afficher("Sur route")
        sinon
            afficher("Sur voie rapide")
        fin
    fin
''', reponses=["70"])
p("Les cas sont essayés <b>dans l'ordre</b> ; le premier qui est vrai "
  "gagne, et les suivants sont ignorés. À 70 km/h, « vitesse < 50 » est "
  "faux, « vitesse < 90 » est vrai : on affiche « Sur route » et on "
  "s'arrête là.")
h2("Les comparaisons")
tableau(["Écriture", "Se lit", "Exemple vrai"],
        [["==", "est égal à", m("3 == 3")],
         ["!=", "est différent de", m("3 != 4")],
         ["&lt;", "est plus petit que", m("2 < 5")],
         ["&gt;", "est plus grand que", m("5 > 2")],
         ["&lt;=", "est plus petit ou égal", m("5 <= 5")],
         ["&gt;=", "est plus grand ou égal", m("6 >= 5")]],
        [2.5 * cm, 6 * cm, 8.5 * cm])
note("Ne confonds pas " + m("=") + " (ranger une valeur) et " + m("==") +
     " (comparer). " + m("si x = 3 alors") + " est refusé par la "
     "vérification.")
h2("Combiner des conditions : et, ou, non")
puces(m("a et b") + " est vrai si les <b>deux</b> sont vraies.",
      m("a ou b") + " est vrai si <b>au moins une</b> est vraie.",
      m("non a") + " est vrai si a est fausse.")
programme('''
    #cible PC

    fonction au_demarrage()
        heure = demander("Quelle heure est-il (0 à 23) ?")
        si heure >= 8 et heure < 18 alors
            afficher("L'atelier est ouvert.")
        sinon
            afficher("L'atelier est fermé.")
        fin
        si heure < 6 ou heure > 22 alors
            afficher("Chut, tout le monde dort.")
        fin
    fin
''', reponses=["23"])
h2("Tutoriel : le thermostat")
p("On écrit la logique d'un thermostat de serre : en dessous de 10 °C, "
  "chauffage ; au-dessus de 28 °C, ventilation ; entre les deux, rien. "
  "On ajoute une alarme en cas de gel.")
programme('''
    #cible PC

    fonction au_demarrage()
        t = demander("Température mesurée (°C) ?")
        si t < 10 alors
            afficher("Chauffage : MARCHE")
            si t < 0 alors
                afficher("ALARME : risque de gel !")
            fin
        sinon si t > 28 alors
            afficher("Ventilation : MARCHE")
        sinon
            afficher("Tout va bien, rien à faire.")
        fin
    fin
''', reponses=["-3"])
p("Un " + m("si") + " peut se trouver <b>dans</b> un autre " + m("si") +
  " : chaque bloc a son " + m("fin") + ", et le décalage montre qui est "
  "dans quoi.")
h2("Exercices")
exercice("Demande un nombre et affiche s'il est pair ou impair (indice : "
         "le reste de la division par 2).",
         '''
    #cible PC

    fonction au_demarrage()
        n = demander("Un nombre entier ?")
        si n % 2 == 0 alors
            afficher(n + " est pair")
        sinon
            afficher(n + " est impair")
        fin
    fin
''', reponses=["17"])
exercice("Demande une note sur 20 et affiche la mention : moins de 10 "
         "« insuffisant », de 10 à moins de 12 « passable », de 12 à moins "
         "de 14 « assez bien », de 14 à moins de 16 « bien », 16 et plus "
         "« très bien ».",
         '''
    #cible PC

    fonction au_demarrage()
        note = demander("Note sur 20 ?")
        si note < 10 alors
            afficher("insuffisant")
        sinon si note < 12 alors
            afficher("passable")
        sinon si note < 14 alors
            afficher("assez bien")
        sinon si note < 16 alors
            afficher("bien")
        sinon
            afficher("très bien")
        fin
    fin
''', reponses=["14,5"])
exercice("Une moto peut partir si le réservoir contient au moins 3 litres "
         "<b>et</b> si la béquille est relevée (1 = relevée). Demande les "
         "deux valeurs et affiche « Départ possible » ou ce qui manque.",
         '''
    #cible PC

    fonction au_demarrage()
        essence = demander("Litres dans le réservoir ?")
        bequille = demander("Béquille relevée (1 = oui, 0 = non) ?")
        si essence >= 3 et bequille == 1 alors
            afficher("Départ possible")
        sinon
            si essence < 3 alors
                afficher("Il faut faire le plein")
            fin
            si bequille == 0 alors
                afficher("Relève la béquille")
            fin
        fin
    fin
''', reponses=["2", "0"])

# ─── leçon 6 ──────────────────────────────────────────────────────────
h1("6. Leçon 5 : répéter")
p("Les machines adorent répéter. Français'Script a deux façons de le "
  "faire : " + m("pour") + " quand on sait <b>combien de fois</b>, et " +
  m("tantque") + " quand on répète <b>jusqu'à ce que</b> quelque chose "
  "change.")
h2("La boucle « pour »")
programme('''
    #cible PC

    fonction au_demarrage()
        pour i de 1 à 5 faire
            afficher("Tour numéro " + i)
        fin
        afficher("Terminé")
    fin
''')
p(m("i") + " est une variable qui prend successivement les valeurs 1, 2, "
  "3, 4 et 5. Les ordres entre " + m("faire") + " et " + m("fin") + " sont "
  "exécutés une fois pour chaque valeur. Le dernier nombre (5) est "
  "<b>compris</b>.")
h3("Compter de 2 en 2, ou à rebours")
programme('''
    #cible PC

    fonction au_demarrage()
        pour i de 0 à 10 pas 2 faire
            afficher(i)
        fin
        pour i de 3 à 1 pas -1 faire
            afficher(i + "…")
        fin
        afficher("Partez !")
    fin
''')
h2("Accumuler un résultat")
p("Un grand classique : additionner tous les nombres de 1 à 100. On "
  "prépare une boîte " + m("somme") + " à 0 <b>avant</b> la boucle, et on "
  "y ajoute chaque nombre.")
programme('''
    #cible PC

    fonction au_demarrage()
        somme = 0
        pour n de 1 à 100 faire
            somme = somme + n
        fin
        afficher("1 + 2 + … + 100 = " + somme)
    fin
''')
h2("La boucle « tantque »")
p(m("tantque") + " répète tant que la condition est vraie. Elle est "
  "vérifiée <b>avant</b> chaque tour.")
programme('''
    #cible PC

    fonction au_demarrage()
        epargne = 0
        mois = 0
        tantque epargne < 1000 faire
            epargne = epargne + 150
            mois = mois + 1
        fin
        afficher("Il faut " + mois + " mois pour mettre 1000 euros de côté.")
        afficher("On aura alors " + epargne + " euros.")
    fin
''')
note("Si la condition d'un " + m("tantque") + " ne devient jamais fausse, "
     "la boucle tourne <b>sans fin</b>. Sur l'ordinateur, le bouton "
     "<b>Arrêter</b> stoppe le programme. Vérifie toujours que quelque "
     "chose, dans la boucle, rapproche de la sortie.")
h2("Une question qui se répète")
p("On peut redemander tant que la réponse ne convient pas :")
programme('''
    #cible PC

    fonction au_demarrage()
        n = demander("Un nombre entre 1 et 10 ?")
        tantque n < 1 ou n > 10 faire
            afficher("Non, entre 1 et 10 !")
            n = demander("Un nombre entre 1 et 10 ?")
        fin
        afficher("Merci, tu as choisi " + n)
    fin
''', reponses=["25", "0", "7"])
h2("Des boucles dans des boucles")
p("Une table de multiplication complète : pour chaque ligne, on parcourt "
  "toutes les colonnes.")
programme('''
    #cible PC

    fonction au_demarrage()
        pour ligne de 1 à 4 faire
            texte = ""
            pour col de 1 à 4 faire
                texte = texte + (ligne * col) + "\\t"
            fin
            afficher(texte)
        fin
    fin
''')
p("La variable " + m("texte") + " est remise à vide au début de chaque "
  "ligne, puis on y colle les résultats séparés par une tabulation " +
  m("\\t") + ".")
h2("Exercices")
exercice("Affiche la table de 7, de 7 × 1 à 7 × 10, sous la forme "
         "« 7 x 3 = 21 ».",
         '''
    #cible PC

    fonction au_demarrage()
        pour i de 1 à 10 faire
            afficher("7 x " + i + " = " + 7 * i)
        fin
    fin
''')
exercice("Calcule la somme des nombres impairs de 1 à 99.",
         '''
    #cible PC

    fonction au_demarrage()
        somme = 0
        pour n de 1 à 99 pas 2 faire
            somme = somme + n
        fin
        afficher(somme)
    fin
''', explication="Le résultat, 2500, est 50 × 50 : la somme des n "
     "premiers nombres impairs vaut toujours n × n.")
exercice("Une bactérie se divise en deux toutes les 20 minutes. En partant "
         "d'une seule, combien de temps faut-il pour dépasser un million ? "
         "Utilise " + m("tantque") + ".",
         '''
    #cible PC

    fonction au_demarrage()
        nombre = 1
        minutes = 0
        tantque nombre <= 1000000 faire
            nombre = nombre * 2
            minutes = minutes + 20
        fin
        heures = (minutes - minutes % 60) / 60
        afficher(minutes + " minutes, soit " + heures + " h " + minutes % 60)
        afficher("Il y en a alors " + nombre)
    fin
''')
exercice("Affiche un triangle d'étoiles de 5 lignes : une étoile, puis "
         "deux, … jusqu'à cinq.",
         '''
    #cible PC

    fonction au_demarrage()
        pour ligne de 1 à 5 faire
            etoiles = ""
            pour i de 1 à ligne faire
                etoiles = etoiles + "*"
            fin
            afficher(etoiles)
        fin
    fin
''')

# ─── leçon 7 ──────────────────────────────────────────────────────────
h1("7. Leçon 6 : les fonctions")
p("Quand un programme grandit, on le <b>découpe</b> en morceaux qui ont "
  "chacun un nom et un rôle. Ces morceaux sont des <b>fonctions</b>. Tu en "
  "utilises déjà : " + m("au_demarrage") + " en est une, et " +
  m("afficher") + " aussi.")
h2("Une fonction simple")
programme('''
    #cible PC

    fonction trait()
        afficher("------------------------")
    fin

    fonction au_demarrage()
        trait()
        afficher("  Bulletin météo")
        trait()
        afficher("Soleil, 24 °C")
        trait()
    fin
''')
p("La fonction " + m("trait") + " est écrite une fois, et appelée trois "
  "fois. Pour changer le trait partout, on ne modifie qu'un seul endroit.")
h2("Des paramètres")
p("Une fonction peut recevoir des valeurs : ses <b>paramètres</b>, "
  "écrits entre les parenthèses.")
programme('''
    #cible PC

    fonction saluer(nom, heure)
        si heure < 18 alors
            afficher("Bonjour " + nom)
        sinon
            afficher("Bonsoir " + nom)
        fin
    fin

    fonction au_demarrage()
        saluer("Léa", 9)
        saluer("Marc", 20)
    fin
''')
h2("Renvoyer un résultat")
p(m("retourner") + " renvoie une valeur à celui qui a appelé la fonction, "
  "et quitte la fonction immédiatement.")
programme('''
    #cible PC

    fonction resistance_led(alim, tension_led, courant_ma)
        retourner (alim - tension_led) / (courant_ma / 1000)
    fin

    fonction au_demarrage()
        afficher("LED rouge sur 5 V : " + resistance_led(5, 2, 15) + " ohms")
        afficher("LED bleue sur 12 V : " + resistance_led(12, 3.2, 20) + " ohms")
    fin
''')
h2("Variables partagées et variables locales")
p("Une variable créée <b>en haut du programme</b> (hors de toute fonction) "
  "ou dans " + m("au_demarrage") + " est <b>partagée</b> : toutes les "
  "fonctions la voient et peuvent la modifier. Pratique pour un score, un "
  "compteur, un état.")
programme('''
    #cible PC

    score = 0

    fonction marquer(points)
        score = score + points
        afficher("+" + points + " → score : " + score)
    fin

    fonction au_demarrage()
        marquer(10)
        marquer(5)
        marquer(20)
    fin
''')
astuce("Une bonne fonction fait <b>une seule chose</b>, et son nom le dit "
       "avec un verbe : " + m("calculer_moyenne") + ", " +
       m("allumer_alarme") + ", " + m("lire_temperature") + ".")
h2("Exercices")
exercice("Écris une fonction " + m("maximum3(a, b, c)") + " qui renvoie le "
         "plus grand des trois nombres, et essaie-la.",
         '''
    #cible PC

    fonction maximum3(a, b, c)
        plus_grand = a
        si b > plus_grand alors
            plus_grand = b
        fin
        si c > plus_grand alors
            plus_grand = c
        fin
        retourner plus_grand
    fin

    fonction au_demarrage()
        afficher(maximum3(4, 19, 7))
        afficher(maximum3(30, 2, 11))
    fin
''', explication="On aurait aussi pu écrire " + m("max(a, max(b, c))") +
     " avec la fonction toute prête " + m("max") + ".")
exercice("Écris une fonction " + m("est_bissextile(annee)") + " qui renvoie "
         "vrai si l'année est bissextile : divisible par 4, mais pas par "
         "100, sauf si elle l'est par 400.",
         '''
    #cible PC

    fonction est_bissextile(annee)
        retourner (annee % 4 == 0 et annee % 100 != 0) ou annee % 400 == 0
    fin

    fonction au_demarrage()
        pour a de 1998 à 2004 faire
            si est_bissextile(a) alors
                afficher(a + " : bissextile")
            fin
        fin
        afficher("1900 : " + est_bissextile(1900))
        afficher("2000 : " + est_bissextile(2000))
    fin
''')

# ─── leçon 8 ──────────────────────────────────────────────────────────
h1("8. Leçon 7 : listes et hasard")
h2("Les listes")
p("Une <b>liste</b> range plusieurs valeurs dans une seule variable, entre "
  "crochets. On lit un élément par sa <b>position</b>, en comptant à "
  "partir de <b>0</b>.")
programme('''
    #cible PC

    fonction au_demarrage()
        jours = ["lundi", "mardi", "mercredi", "jeudi", "vendredi"]
        afficher(jours[0])
        afficher(jours[4])
        pour i de 0 à 4 faire
            afficher("Jour " + (i + 1) + " : " + jours[i])
        fin
    fin
''')
note("Le premier élément est le n° <b>0</b>, pas le n° 1. Une liste de 5 "
     "éléments va donc de 0 à 4 ; demander " + m("jours[5]") + " provoque "
     "une erreur.")
h2("Tutoriel : la moyenne des mesures")
programme('''
    #cible PC

    fonction au_demarrage()
        mesures = [21.5, 22.0, 23.5, 22.5, 20.0, 19.5]
        somme = 0
        plus_haute = mesures[0]
        pour i de 0 à 5 faire
            somme = somme + mesures[i]
            plus_haute = max(plus_haute, mesures[i])
        fin
        afficher("Moyenne : " + somme / 6 + " °C")
        afficher("Maximum : " + plus_haute + " °C")
    fin
''')
h2("Le hasard")
p(m("aleatoire(mini, maxi)") + " tire un nombre entier au hasard, bornes "
  "comprises. À chaque lancement, le résultat change.")
programme('''
    #cible PC

    fonction au_demarrage()
        pour i de 1 à 3 faire
            tirage = aleatoire(1, 6)
            afficher("Lancer " + i + " : " + tirage)
        fin
    fin
''', sortie=False)
p("Le hasard se combine très bien avec les listes, pour piocher un "
  "élément :")
programme('''
    #cible PC

    fonction au_demarrage()
        menus = ["pâtes", "pizza", "salade", "couscous", "gratin"]
        afficher("Ce soir : " + menus[aleatoire(0, 4)])
    fin
''', sortie=False)
h2("Exercices")
exercice("Range les mois de l'année dans une liste, demande un numéro de "
         "mois (1 à 12) et affiche son nom.",
         '''
    #cible PC

    fonction au_demarrage()
        mois = ["janvier", "février", "mars", "avril", "mai", "juin",
                "juillet", "août", "septembre", "octobre", "novembre",
                "décembre"]
        n = demander("Numéro du mois ?")
        afficher(mois[n - 1])
    fin
''', reponses=["8"])
exercice("Lance 600 fois un dé et compte combien de fois le 6 est sorti. "
         "(Le résultat tourne autour de 100.)",
         '''
    #cible PC

    fonction au_demarrage()
        six = 0
        pour i de 1 à 600 faire
            si aleatoire(1, 6) == 6 alors
                six = six + 1
            fin
        fin
        afficher("Le 6 est sorti " + six + " fois")
    fin
''')

# ─── leçon 9 ──────────────────────────────────────────────────────────
h1("9. Leçon 8 : trouver ses erreurs")
p("Un programme qui ne fait pas ce qu'on veut, c'est normal. La vraie "
  "compétence, c'est de trouver <b>pourquoi</b>. Il y a deux sortes "
  "d'erreurs.")
h2("Les erreurs d'écriture")
p("Le programme est mal écrit : l'atelier refuse de le lancer et "
  "surligne la ligne. Ce sont les plus faciles.")
tableau(["Message", "Cause probable", "Correction"],
        [["Chaîne non terminée", "un guillemet oublié", "fermer le texte "
          "par " + m('"')],
         ["Attendu « fin »", "un si, pour, tantque ou fonction non fermé",
          "ajouter le " + m("fin") + " au bon niveau de décalage"],
         ["Variable inconnue", "faute de frappe, majuscule différente",
          "vérifier l'orthographe exacte"],
         ["Fonction inconnue", "nom mal écrit, ou fonction absente de la "
          "carte choisie", "regarder le panneau Ma carte"],
         ["Attendu « alors »", m("si") + " sans " + m("alors"),
          "écrire " + m("si … alors")]],
        [4.2 * cm, 6.3 * cm, 6.5 * cm])
astuce("Le bouton <b>Vérifier</b> relit tout le programme sans le lancer. "
       "Prends l'habitude de cliquer dessus souvent.")
h2("Les erreurs de raisonnement")
p("Le programme se lance, mais le résultat est faux. L'atelier ne peut "
  "pas deviner ce que tu voulais : il faut <b>observer</b>. Exemple : ce "
  "programme doit calculer la moyenne de 3 notes.")
programme('''
    #cible PC

    fonction au_demarrage()
        a = 12
        b = 15
        c = 18
        moyenne = a + b + c / 3
        afficher("Moyenne : " + moyenne)
    fin
''', etiquette="Programme qui se trompe")
p("33 au lieu de 15 ! La division est faite avant l'addition : seul " +
  m("c") + " est divisé par 3. Il fallait " + m("(a + b + c) / 3") + ".")
h2("Le pas à pas")
p("Pour comprendre ce que fait vraiment un programme, on le fait avancer "
  "<b>ligne par ligne</b> :")
etapes("Clique dans la marge, à gauche d'un numéro de ligne : un rond "
       "rouge apparaît. C'est un <b>point d'arrêt</b>.",
       "Clique sur <b>Pas à pas</b>. Le programme démarre et s'arrête sur "
       "la première ligne (ou sur le point d'arrêt).",
       "<b>Ligne suivante</b> exécute la ligne surlignée et passe à la "
       "suivante. <b>Entrer</b> descend dans une fonction appelée, "
       "<b>Sortir</b> en remonte, <b>Continuer</b> file jusqu'au prochain "
       "point d'arrêt.",
       "Le panneau <b>Variables</b> montre en direct la valeur de chaque "
       "variable.")
image("pas_a_pas.png", "Le pas à pas : la ligne en cours est surlignée, "
      "les variables sont à droite.")
h2("Afficher pour comprendre")
p("L'autre méthode, toute simple : ajouter des " + m("afficher") + " "
  "provisoires pour voir les valeurs intermédiaires.")
programme('''
    #cible PC

    fonction au_demarrage()
        total = 0
        pour i de 1 à 4 faire
            total = total + i * i
            afficher("  (contrôle) i = " + i + ", total = " + total)
        fin
        afficher("Somme des carrés : " + total)
    fin
''')
p("Une fois le problème trouvé, on met un " + m("#") + " devant les lignes "
  "de contrôle, ou on les efface.")
h2("La méthode en 4 questions")
etapes("Qu'est-ce que j'attendais ? (le noter, avec un exemple chiffré)",
       "Qu'est-ce que j'obtiens ?",
       "À quelle ligne les deux se séparent-ils ? (pas à pas, afficher)",
       "Pourquoi cette ligne fait-elle ça ? (relire chaque mot)")

# ─── projet 1 ─────────────────────────────────────────────────────────
h1("10. Projet : le juste prix")
p("On rassemble tout ce qu'on a appris dans un petit jeu : l'ordinateur "
  "choisit un nombre entre 1 et 100, le joueur doit le deviner. À chaque "
  "essai, l'ordinateur répond « plus grand » ou « plus petit ».")
h2("Étape 1 : découper le problème")
puces("Tirer un nombre au hasard : " + m("aleatoire(1, 100)") + ".",
      "Demander un essai : " + m("demander") + ".",
      "Comparer : " + m("si … sinon si … fin") + ".",
      "Recommencer tant que ce n'est pas trouvé : " + m("tantque") + ".",
      "Compter les essais : une variable qu'on augmente de 1.")
h2("Étape 2 : une version qu'on peut tester")
p("Le hasard rend les essais difficiles à vérifier. Astuce de "
  "programmeur : on commence avec un nombre <b>fixe</b>, qu'on remplacera "
  "par le hasard quand tout marchera.")
programme('''
    #cible PC

    fonction au_demarrage()
        secret = 42          # plus tard : aleatoire(1, 100)
        essais = 0
        proposition = 0
        tantque proposition != secret faire
            proposition = demander("Ta proposition ?")
            essais = essais + 1
            si proposition < secret alors
                afficher("C'est plus grand.")
            sinon si proposition > secret alors
                afficher("C'est plus petit.")
            fin
        fin
        afficher("Bravo ! Trouvé en " + essais + " essais.")
    fin
''', reponses=["50", "25", "37", "43", "40", "42"])
p("Pourquoi " + m("proposition = 0") + " avant la boucle ? Parce que " +
  m("tantque") + " teste la condition <b>avant</b> le premier tour : la "
  "variable doit déjà exister, avec une valeur différente du secret.")
h2("Étape 3 : la version complète")
p("On remplace 42 par le hasard, on range la partie dans une fonction et "
  "on ajoute une limite de 7 essais.")
programme('''
    #cible PC

    fonction jouer_une_partie()
        secret = aleatoire(1, 100)
        essais = 0
        trouve = faux
        tantque non trouve et essais < 7 faire
            proposition = demander("Essai " + (essais + 1) + "/7 ?")
            essais = essais + 1
            si proposition == secret alors
                trouve = vrai
            sinon si proposition < secret alors
                afficher("Plus grand !")
            sinon
                afficher("Plus petit !")
            fin
        fin
        si trouve alors
            afficher("Gagné en " + essais + " essais !")
        sinon
            afficher("Perdu… c'était " + secret)
        fin
    fin

    fonction au_demarrage()
        afficher("=== Le juste prix ===")
        jouer_une_partie()
    fin
''', lancer=False)
p("Une variable qui vaut " + m("vrai") + " ou " + m("faux") + ", comme " +
  m("trouve") + ", s'appelle un <b>drapeau</b>. Elle rend la condition de "
  "la boucle très lisible : « tant que non trouvé et moins de 7 essais ».")
astuce("Avec une bonne méthode, on trouve toujours en 7 essais : on "
       "propose le milieu de l'intervalle restant (50, puis 25 ou 75, …). "
       "C'est la <b>recherche par dichotomie</b>.")
exercice("Ajoute au juste prix une question « Rejouer ? (1 = oui) » à la "
         "fin, et rejoue tant que la réponse est 1. (Pour tester, la "
         "solution garde un nombre secret fixe.)",
         '''
    #cible PC

    fonction jouer_une_partie(secret)
        essais = 0
        proposition = 0
        tantque proposition != secret faire
            proposition = demander("Ta proposition ?")
            essais = essais + 1
            si proposition < secret alors
                afficher("Plus grand !")
            sinon si proposition > secret alors
                afficher("Plus petit !")
            fin
        fin
        afficher("Gagné en " + essais + " essais !")
    fin

    fonction au_demarrage()
        encore = 1
        tantque encore == 1 faire
            jouer_une_partie(30)       # dans le vrai jeu : aleatoire(1, 100)
            encore = demander("Rejouer ? (1 = oui)")
        fin
        afficher("À bientôt !")
    fin
''', reponses=["50", "30", "1", "30", "0"])

# ─── projet 2 ─────────────────────────────────────────────────────────
h1("11. Projet : une vraie fenêtre")
p("Sur l'ordinateur, Français'Script sait créer des <b>fenêtres</b> avec "
  "des boutons, des champs de saisie et des curseurs. Le principe change "
  "un peu : au lieu de dérouler les ordres de haut en bas, le programme "
  "<b>attend</b> que l'utilisateur clique, et réagit.")
h2("Le principe : des actions")
p("Chaque bouton reçoit le nom d'une <b>fonction action</b>, appelée au "
  "clic. On écrit ces fonctions à part.")
programme('''
    #cible PC

    fonction dire_bonjour()
        afficher_message("Bonjour !", "Message")
    fin

    fonction au_demarrage()
        creer_fenetre("Ma première fenêtre", 300, 150)
        creer_bouton("Clique-moi", dire_bonjour, 90, 50, 120, 40)
    fin
''', lancer=False)
puces(m('creer_fenetre("titre", largeur, hauteur)') + " : la fenêtre, en "
      "pixels.",
      m("creer_bouton(texte, action, x, y, largeur, hauteur)") + " : le "
      "bouton, placé à x pixels du bord gauche et y pixels du haut.",
      "On écrit " + m("dire_bonjour") + " <b>sans parenthèses</b> : on "
      "donne le nom de la fonction, on ne l'appelle pas encore.")
h2("Tutoriel : le convertisseur de vitesse")
p("On veut une petite fenêtre qui convertit des km/h en m/s : un champ "
  "pour taper la vitesse, un bouton, et une étiquette pour le résultat.")
programme('''
    #cible PC

    fonction convertir()
        kmh = lire_valeur(champ)
        ms = kmh / 3.6
        changer_texte(resultat, kmh + " km/h = " + ms + " m/s")
    fin

    fonction au_demarrage()
        creer_fenetre("Convertisseur", 360, 170)
        creer_etiquette("Vitesse en km/h :", 20, 20)
        champ = creer_champ_texte("90", 160, 18, 120, convertir)
        creer_bouton("Convertir", convertir, 20, 60, 120, 34)
        resultat = creer_etiquette("…", 20, 110, 320)
    fin
''', lancer=False)
puces("Les variables " + m("champ") + " et " + m("resultat") + " sont "
      "créées dans " + m("au_demarrage") + " : elles sont donc "
      "<b>partagées</b>, et la fonction " + m("convertir") + " peut s'en "
      "servir.",
      m("lire_valeur(champ)") + " lit ce qui est tapé ; si c'est un nombre, "
      "on obtient un nombre.",
      m("changer_texte(resultat, …)") + " remplace le texte de l'étiquette.",
      "Le champ reçoit lui aussi " + m("convertir") + " : la touche Entrée "
      "lance la conversion.")
h2("Tutoriel : un curseur et une jauge")
p("Un curseur appelle son action à chaque mouvement, avec la nouvelle "
  "valeur en paramètre.")
programme('''
    #cible PC

    fonction curseur_bouge(valeur)
        changer_valeur(barre, valeur)
        changer_texte(texte, "Volume : " + valeur + " %")
    fin

    fonction au_demarrage()
        creer_fenetre("Volume", 340, 160)
        texte = creer_etiquette("Volume : 50 %", 20, 15)
        creer_slider(0, 100, 50, 20, 45, 300, curseur_bouge)
        barre = creer_barre_progression(100, 20, 110, 300, 50)
    fin
''', lancer=False)
astuce("Pour dessiner une fenêtre à la souris plutôt que de calculer les "
       "positions, l'atelier a un <b>designer</b> (voir le mode d'emploi).")
exercice("Fais une fenêtre « Compteur » : une étiquette qui affiche un "
         "nombre, un bouton « +1 » et un bouton « Remise à zéro ».",
         '''
    #cible PC

    nombre = 0

    fonction plus_un()
        nombre = nombre + 1
        changer_texte(affichage, "Compteur : " + nombre)
    fin

    fonction remise_a_zero()
        nombre = 0
        changer_texte(affichage, "Compteur : 0")
    fin

    fonction au_demarrage()
        creer_fenetre("Compteur", 300, 160)
        affichage = creer_etiquette("Compteur : 0", 20, 20)
        creer_bouton("+1", plus_un, 20, 70, 100, 40)
        creer_bouton("Remise à zéro", remise_a_zero, 140, 70, 140, 40)
    fin
''')

# ═════════════════════════════════════════════════════════════════════
exec(open(Path(__file__).with_name("livre_partie2.py"),
          encoding="utf-8").read())
exec(open(Path(__file__).with_name("livre_partie3.py"),
          encoding="utf-8").read())
# ═════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    pages = fabriquer(SORTIE, f"Français'Script {VERSION} — livre "
                      "d'apprentissage")
    print(f"✓ {SORTIE} : {pages} pages, {NB_PROGRAMMES[0]} programmes "
          f"vérifiés, {len(EXERCICES)} exercices")
