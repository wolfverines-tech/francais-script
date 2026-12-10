# Carnet de bord — Français'Script 10.1

*Décembre 2026 — Fabrice, avec Claude*

## Point de départ

- Base de travail : les sources propres de la **9.15** (dernière version dont on avait le code complet).
- La **9.71** n'existait qu'en .exe. Avec l'accord de Fabrice, je l'ai ouverte et lancée pour la tester. J'y ai trouvé trois problèmes :
  - **Arduino** : la compilation plantait (`KeyError 'lignes'`), parce qu'il manquait une information dans le résultat du compilateur Arduino.
  - **PICAXE** : la traduction en BASIC était fausse :
    - des `endif` manquaient ;
    - les valeurs de départ des variables étaient perdues ;
    - `configurer_pin`, `lire_pin` et les boucles `pour` n'étaient pas traduits ;
    - les lignes `sertxd` étaient mal formées.
  - **Exemples PICAXE** : ils visaient en réalité un PIC16F84A (ligne `#cible` erronée).
- Demande de Fabrice : d'abord **PICAXE**, puis **réorganiser l'interface**, devenue trop confuse au fil des versions.

## 1. PICAXE, refait de zéro

**Nouveau compilateur** (`backends/backend_picaxe.py`). Il traduit Français'Script en BASIC PICAXE pour les puces M2 :

| Puce | Broches |
|---|---|
| 08M2 | 8 |
| 14M2 | 14 |
| 18M2 | 18 |
| 20M2 | 20 |

Le BASIC des PICAXE calcule strictement de gauche à droite, sans parenthèses. Le compilateur découpe donc les calculs pour respecter les règles habituelles : `a + b * c` donne bien `a + (b × c)`.

Ce que le compilateur gère :

- `si / sinon si / sinon`, `tantque`, `tant_que`, `pour` (y compris à rebours) et `selon / cas`.
- Les fonctions, avec paramètres et valeur de retour.
- Les nombres entiers de 0 à 65 535 et 10 variables au plus.
- Les broches `"B.0"`, `"C.3"`.
- La lecture des tensions sur 10 bits, le PWM, l'EEPROM, `aleatoire`, `min`, `max`, `abs` et `carre`.
- `afficher` sur le terminal série, accents retirés.

Il signale en français :

- une broche inexistante ;
- une sortie demandée sur une broche « entrée seule » ;
- un PWM ou une lecture de tension impossible sur une broche ;
- un nombre à virgule ou négatif ;
- une fonction récursive ;
- un dépassement des 10 variables.

**Langage** :

- `sinon si` sur une seule ligne, avec un seul `fin` pour toute la chaîne.
- `selon … cas … autrement`.
- `variable x = 0`.
- `fin si`, `fin pour`, etc. acceptés.

**Simulateur PICAXE** (`backends/simulateur_picaxe.py` et `simulateur_picaxe_fenetre.py`) : il exécute le vrai BASIC produit. La fenêtre affiche :

- les LED de sortie ;
- les boutons d'entrée (appui, ou case « maintenu ») ;
- un curseur par entrée de tension ;
- des barres PWM ;
- le terminal.

Contrôles : Pause, Recommencer, vitesse ×1 à ×10.

**Montage** : les quatre puces ont leur vrai brochage DIP sur la platine d'essai. Le montage se simule : on clique sur les boutons et on tourne les potentiomètres. Le schéma de câblage prévoit des boutons avec 10 kΩ vers 0V (appui = 1).

**Exemples** : 9 programmes PICAXE.

- clignotant
- chenillard
- feu tricolore
- bouton + LED
- potentiomètre
- variateur PWM
- veilleuse
- dé électronique
- trois potentiomètres

**Nouveau projet** : la famille PICAXE est proposée avec 5 modèles de départ, adaptés aux broches de chaque puce.

## 2. Interface réorganisée

Principe : **tout à la souris, de gauche à droite, dans l'ordre où on travaille**. Les raccourcis clavier restent possibles en bonus.

- **Vraie barre de menus** : Fichier (avec Exemples et Enregistrer sous), Édition, Carte, Programme, Affichage, Outils, Aide.
- **Barre d'outils en trois groupes** :
  - fichier : Nouveau, Ouvrir, Enregistrer ;
  - programme : ✔ Vérifier, ▶ Simuler, ⬆ Envoyer, ■ Arrêter ;
  - carte, à droite : le bouton de la carte choisie, puis l'Assistant.
- Le **bouton vert change de nom selon la carte** : « Lancer », « Envoyer à la carte », « Programmer le PIC », « Préparer pour la puce ».
- **Colonne de gauche** : les 4 modes en gros boutons (Code, Blocs, Montage / Fenêtre / Écran, Câblage).
- **Exemples rangés par carte** dans un arbre (Ordinateur, ESP32, Pico, micro:bit, PIC, PICAXE).
- **Panneau « Ma carte »** : mémoire, variables, broches, horloge, ce que la carte « sait faire » et, pour les puces, la liste des broches utilisables. Il contient aussi le bouton « Changer de carte… ».
- **Choix de la carte** dans une seule fenêtre : la famille à gauche, les modèles à droite avec une phrase d'explication. Le choix écrit la ligne `#cible`, et modifier `#cible` à la main met à jour l'affichage.
- **Sous le code**, deux onglets :
  - **Messages** ;
  - **Code produit** : on voit enfin ce que Français'Script fabrique (Python, BASIC, assembleur), avec un bouton Copier.
- **PICAXE, « Préparer pour la puce »** : une fenêtre avec le BASIC, les boutons « Copier le programme » et « Enregistrer le .bas », et le mode opératoire en 3 étapes.

## 3. Corrections au passage

- L'Assistant IA ne pouvait ni lire la carte, ni insérer de code : il utilisait des noms internes qui n'existaient plus. C'est corrigé.
- « modifié » s'affichait juste après l'ouverture d'un fichier. C'est corrigé.
- Le nombre de lignes compilées ne fait plus planter les compilateurs qui ne le donnent pas (cause du bug Arduino de la 9.71).
- La coloration reconnaît `tant_que`, `selon`, `cas`, `autrement` et `variable`.
- Plus aucune mention d'autres logiciels dans les textes de l'appli et du mode d'emploi. Les comparaisons avec d'autres logiciels ont été remplacées par des descriptions.

## 4. Mode d'emploi

Le PDF de 31 pages est régénéré pour la v10 :

- nouvelle interface ;
- choix de la carte ;
- chapitre « Particularités des PICAXE » ;
- simulation PICAXE ;
- « Préparer pour la puce » ;
- dépannage PICAXE ;
- colonne PICAXE dans la table des fonctions.

Pour le régénérer, voir `outils_doc/LISEZMOI.txt`.

## 5. Vérifications

- **346 tests automatiques OK**, dont 37 pour PICAXE et 15 pour les cartes Linux : précédence des calculs, structures, broches vérifiées dans le simulateur, messages d'erreur, exemples, modèles de départ.
- Interface lancée et pilotée sur écran virtuel : ouverture, Vérifier, Code produit, Simuler, Préparer, Montage simulé, Choix de la carte.
- Les 4 puces × 5 modèles de départ compilent et tournent dans le simulateur.

## 6. Fabrication du .exe

On ne peut pas fabriquer un .exe Windows depuis mon environnement. La fabrication se fait sur un PC Windows de GitHub, avec le fichier `.github/workflows/fabriquer-exe.yml`.

Deux résultats :

- `FrancaisScript_10.1_portable.exe` : un seul fichier ;
- `FrancaisScript_10.1_Windows_dossier.zip` : la version dossier, qui démarre plus vite et déclenche moins de fausses alertes antivirus.

## 7. Nouvelle famille « Carte Linux » (Raspberry Pi, Orange Pi)

Demande de Fabrice : rendre utilisable son Orange Pi One (Allwinner H3), et en même temps les Raspberry Pi.

**Cartes** :

- Raspberry Pi 400, 5, 4 B, 3 B / B+ et Zero 2 W ;
- Orange Pi One et Orange Pi PC (même connecteur).

**Langage** : c'est le Python du PC, plus le pilotage des broches.

- On garde les fenêtres, les textes, les nombres à virgule et le port série.
- `lire_adc` est refusé : ces cartes n'ont pas d'entrée analogique.

**Broches** : on écrit le numéro sur le connecteur 40 broches (`LED = 11`), le même pour toutes les cartes. Le nom propre à la carte est aussi accepté, entre guillemets : `"GPIO17"` (Raspberry Pi), `"PA7"` (Orange Pi). La vérification refuse en français une broche d'alimentation (3V3, 5V, GND) ou un nom inconnu.

**Pilotage réel** : par libgpiod, la méthode standard de Linux. Elle marche aussi sur le Raspberry Pi 5.

- Les versions 1 et 2 de la bibliothèque sont gérées.
- Raspberry Pi : la broche est retrouvée par son nom (`GPIO17`).
- Orange Pi : la broche est retrouvée par le contrôleur du H3 et son numéro de ligne.
- Les entrées ont un tirage interne à 1.
- Le PWM est logiciel.

**Envoi par le réseau** : SSH, déjà intégré à Windows 10 et 11. Trois boutons :

- ① Associer ce PC à la carte (une seule fois) ;
- ② Préparer la carte (une seule fois) : installe la bibliothèque, crée le groupe `gpio` et règle les droits ;
- Envoyer et lancer : la sortie du programme arrive dans les Messages, ■ Arrêter le stoppe sur la carte.

**Simulation** :

- ▶ Simuler lance le programme sur le PC : les changements de broches s'affichent dans les Messages.
- Le mode Montage dessine le vrai connecteur 40 broches, et ses LED et boutons sont vivants.

**Ajouts** :

- 4 exemples : clignotant Raspberry Pi, bouton + LED Orange Pi, variateur PWM, panneau de commande en fenêtre ;
- 5 modèles de départ dans « Nouveau projet ».

**Tests** : 15 tests. Le pilotage des broches est vérifié avec une imitation des deux versions de libgpiod, faute de carte réelle ici. Il reste à faire un essai sur l'Orange Pi One de Fabrice.

**À vérifier sur la vraie carte** : le brochage Orange Pi est noté de mémoire, d'après la documentation habituelle du connecteur H3. Il faut le confirmer avec un premier clignotant sur la broche 11.

## 8. Version 10.1 : le mode Nœuds

Demande de Fabrice : retrouver dans FS le principe des schémas à nœuds de µStudio et Broche.

**Principe** : un 5ᵉ mode, « ⊶ Nœuds », dans la colonne de gauche (et Affichage → Nœuds). On pose des boîtes et on les relie par des fils. Le schéma est **traduit en Français'Script** dans l'onglet Code. Tout le reste marche donc sans changement : Vérifier, Simuler, Montage, Câblage, envoi à la carte, sur toutes les familles sauf le PC.

**Les 18 nœuds**, en cinq couleurs :

- Entrées : Entrée, Entrée analogique, Valeur fixe, Clignotant ;
- Logique : ET, OU, NON, Comparer ;
- Calcul : Opération, Mise à l'échelle ;
- Mémoire et temps : Front montant, Compteur, Minuterie, Retard, Télérupteur, Mémoire ;
- Sorties : Sortie, Sortie variable (PWM), Afficher.

Un nœud impossible sur la carte choisie est grisé dans la palette.

**Édition à la souris** : glisser un nœud, glisser le fond, tirer un fil d'une pastille de sortie vers une entrée, reprendre un fil par son bout, clic droit (Dupliquer, Supprimer), Annuler / Rétablir, zoom, Tout voir. Les réglages du nœud choisi sont à droite.

**Traduction** :

- Le schéma est recalculé à chaque tour de boucle (20 ms par défaut), dans l'ordre des fils.
- Les durées sont comptées en tours, pour que les nombres tiennent dans les 0–255 des PIC.
- Les broches deviennent des constantes (`BROCHE_3 = RB0`), car les PIC exigent des broches fixes. Sur PIC, `AN0` devient le canal 0.
- Les valeurs fixes sont écrites en clair, sans variable, pour ménager les 10 variables des PICAXE.
- Une boucle de fils est refusée avec un message en français.
- Le schéma est rangé dans la dernière ligne du fichier (`# @noeuds …`) et retrouvé à la réouverture.
- Si le programme a été écrit à la main, FS demande avant de le remplacer.

**Exemples** : compteur ESP32, veilleuse PICAXE-14M2, minuterie d'escalier Raspberry Pi 400.

**Vérifications** :

- 11 nouveaux tests, **357 tests OK** en tout ;
- compilation sur ESP32, Pico, PICAXE, PIC16F877A, PIC12F675 et Raspberry Pi ;
- la veilleuse tourne correctement dans le simulateur PICAXE ;
- l'escalier tourne dans le montage simulé du Raspberry Pi.

**Mode d'emploi** : nouveau chapitre 6 « Le mode Nœuds », avec capture, table des nœuds et exemples.

## Reste à faire

- Reporter les nouveautés de la 9.71 : cible Arduino (avec la correction), vue grafcet, organigramme, traducteurs, circuit imprimé, banc, packs.
- Demandes plus anciennes de Fabrice : vrais tableaux, variables locales, WiFi sur ESP32.
- PICAXE, plus tard : servos, `sound`, lecture de température, I2C.
- Cartes Linux, plus tard : lancement automatique au démarrage de la carte, I2C (capteurs, convertisseur analogique pour remplacer `lire_adc`).
