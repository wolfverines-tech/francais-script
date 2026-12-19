# Carnet de bord — Français'Script 11.0 et 11.1

12 décembre 2026

## 1. La demande

Fabrice trouvait l'interface de la version 10 trop chargée. Il a demandé une version plus simple, en s'inspirant d'un atelier Python dont il apprécie l'interface.

Ses choix :

- garder les **Nœuds** et le **Montage simulé** ;
- retirer les Blocs, le Câblage et les dessinateurs de fenêtre et d'écran ;
- ouvrir les outils gardés comme des **panneaux**, par le menu Affichage ;
- ajouter l'**exécution pas à pas** ;
- proposer un thème **clair** et un thème **foncé**, au choix.

## 2. Le nouvel écran

- **En haut**, une barre de boutons :
  - Nouveau, Ouvrir, Enregistrer ;
  - ▶ Lancer, ⇣ Pas à pas, ↷ Ligne suivante, ↘ Entrer, ↗ Sortir, » Continuer, ■ Arrêter ;
  - ✔ Vérifier, et ◉ Simuler quand une carte est choisie ;
  - à droite, le bouton de la carte.
- **Au centre**, le code, dans un onglet qui porte le nom du fichier.
- **En dessous**, la console : la sortie du programme, les erreurs, et la case « Réponse au programme ».
- **À droite**, les variables.
- **Menu Affichage**, pour ouvrir les panneaux :
  - Variables, Exemples et Ma carte s'ouvrent sur les côtés ;
  - Nœuds et Montage simulé s'ouvrent en onglet à côté du code ;
  - Code produit s'ouvre en onglet à côté de la console.

  Chaque panneau se ferme avec sa croix ✕, et l'atelier se souvient des panneaux ouverts.
- **Thème clair ou foncé**. Le changement se fait aussitôt, sans perdre le programme. La taille du texte est réglable.

Le bouton Lancer change de nom selon la carte : « Lancer » sur PC, « Envoyer » sur une carte, « Préparer » pour un PICAXE.

## 3. Le pas à pas

**Principe** : le programme PC est compilé en Python, puis l'atelier y ajoute une « sonde » (fichier `pas_a_pas.py`).

- Chaque instruction garde le numéro de sa ligne dans ton programme, sous la forme d'une marque `# @L12`.
- La sonde arrête le programme avant chaque ligne. Elle envoie à l'atelier la ligne en cours et les variables (celles du programme et celles de la fonction en cours), puis attend un ordre.
- Les ordres possibles :
  - **Ligne suivante** : ne descend pas dans les fonctions appelées ;
  - **Entrer** : descend dans la fonction appelée ;
  - **Sortir** : finit la fonction en cours ;
  - **Continuer** : va jusqu'au prochain point d'arrêt ;
  - **Arrêter**.
- **Points d'arrêt** : un clic sur un numéro de ligne (le numéro passe en rouge avec un ●). On peut les changer pendant une pause.
- **Panneau Variables** : les valeurs qui viennent de changer sont en couleur. Après un lancement normal, il montre les variables à la fin du programme.
- **La console répond au programme** : quand celui-ci appelle `demander`, la case de saisie s'active.
- **Erreurs** : une erreur du programme est traduite en français (division par zéro, nom inconnu…) et sa ligne est surlignée en rouge. Les détails techniques de Python sont masqués.

## 4. Ce qui n'a pas changé

Le langage, les compilateurs, les cartes, l'envoi, les simulateurs, les Nœuds, le Montage, l'Assistant IA et les exemples sont ceux de la version 10.1.

Le nouvel atelier (`ide_simple.py`) réutilise toutes les fonctions de l'ancien (`ide_graphique.py`) et n'en remplace que l'interface.

## 5. Corrections au passage

- **Programmes compilés en .exe** : ils peuvent désormais lire l'entrée standard. C'est ce qui permet de répondre à `demander` depuis la console.
- **Panneau Nœuds** : thème clair, couleurs adaptées.
- **Messages** : plus aucun nom d'autre logiciel dans les messages du port série.

## 6. Vérifications

- 9 nouveaux tests pour le pas à pas :
  - ligne suivante, entrer, sortir, points d'arrêt, arrêt ;
  - variables à la fin du programme ;
  - réponse au programme ;
  - traduction des erreurs.
- **366 tests OK** au total.
- Essais de l'interface, en clair et en foncé :
  - pas à pas complet ;
  - point d'arrêt ;
  - réponse au programme ;
  - erreur surlignée ;
  - Nœuds et Montage en onglets ;
  - changement de thème sans perte du programme.

## 7. Mode d'emploi

Nouveaux chapitres :

- 2 « L'atelier » ;
- 3 « Lancer et suivre pas à pas ».

Les chapitres sur les Blocs, le Câblage et les dessinateurs ont été retirés. Les raccourcis de l'aide-mémoire ont été mis à jour.

## 8. Raccourcis (en bonus des boutons)

| Touche | Action |
|---|---|
| F5 | Lancer |
| Ctrl+F5 | Pas à pas |
| F6 | Ligne suivante |
| F7 | Entrer |
| Maj+F7 | Sortir |
| F8 | Continuer |
| Ctrl+F2 | Arrêter |
| F9 | Vérifier |

## 9. Version 11.1 : les composants dans les nœuds

Demande de Fabrice : les exemples des cartes existaient en code, mais pas en nœuds, et il manquait les composants (afficheurs, capteurs…) dans le mode Nœuds.

**13 nouveaux nœuds.** Chacun est grisé sur les cartes qui n'ont pas la fonction.

- **Entrées** (micro:bit) :
  - Bouton A / B ;
  - Accéléromètre (axe x, y ou z) ;
  - Geste (secouée, penchée, face en haut ou en bas, en chute) ;
  - Température.
- **Calcul** :
  - Hasard : un nombre tiré à chaque front sur « Tirer » ;
  - Texte + nombre : par exemple « 21 » devient « 21 °C ».
- **Sorties** :
  - Servomoteur : de 0 à 180°, PWM à 50 Hz.
- **Nouvelle famille rose « Afficheurs, sons, réseau »** :
  - Afficheur 4 chiffres (TM1637), avec ses deux broches CLK et DIO ;
  - Écran LCD 16×2 en I2C : un texte devant puis la valeur, ou un texte fixe si l'entrée n'est pas reliée ;
  - Image et Nombre sur la matrice du micro:bit ;
  - Note de musique ;
  - Envoi OSC en WiFi, pour une console lumière ou un logiciel son.

Les afficheurs et l'OSC n'écrivent que **quand la valeur change**. Cela évite de saturer l'écran ou le réseau.

**11 nouveaux exemples en nœuds** :

| Carte | Exemples |
|---|---|
| ESP32 | compteur sur afficheur 4 chiffres, mesure sur écran LCD, servo, envoi OSC |
| Pico | variateur |
| micro:bit | humeur, dé, niveau à bulle |
| PIC16F84A | clignotant |
| PICAXE | variateur |
| Orange Pi | bouton + LED + compteur |

Avec les 3 exemples de la 10.1, il y a désormais **14 exemples en nœuds**. Ils compilent tous pour leur carte.

**Vérifications** : 3 nouveaux tests (composants ESP32, composants micro:bit, nœuds grisés selon la carte) ; le test des exemples vérifie maintenant les 14. **369 tests OK**.

**Mode d'emploi** : au chapitre 6, un tableau des nœuds de composants et un tableau des 14 exemples.

## 10. Version 11.2 : exemples en code ET en nœuds, montage revu

**Ce que Fabrice a signalé** : une « Erreur interne : cannot unpack non-iterable NoneType object » ; des exemples en code sans leur version en nœuds ; les afficheurs absents de la simulation ESP32 ; l'onglet Montage simulé resté à l'ancienne apparence et trop grand pour la fenêtre.

**Corrections**

- **Erreur interne** : elle venait de l'onglet Montage simulé ouvert alors que la carte était « Ordinateur » (pas de brochage). L'onglet affiche maintenant « Pas de montage pour … » avec un conseil (micro:bit : utiliser ◉ Simuler).
- **Montage simulé** :
  - il suit le thème clair/foncé ;
  - la platine se met à l'échelle de la fenêtre (zoom automatique de 35 % à 140 %) ;
  - les étiquettes des potentiomètres ne débordent plus.
- **Afficheurs simulés** :
  - les afficheurs 4 chiffres TM1637 et les écrans LCD I2C 16×2 apparaissent sous la carte dans le montage (ESP32 et Pico) ;
  - ils apparaissent aussi dans la fenêtre ◉ Simuler ;
  - ils montrent en direct ce que le programme y écrit.
- **Bug corrigé au passage** : un programme qui n'utilisait que le TM1637 plantait en simulation (fonction `afficher_nombre` absente du programme produit).

**Exemples** : chaque exemple qui peut se dessiner en nœuds a maintenant son jumeau, soit **25 paires** (`nom.fsp` / `nom_noeuds.fsp`). Les anciens `noeuds_*.fsp` sont remplacés.

| Carte | Paires |
|---|---|
| ESP32 | compteur TM1637, écran LCD, capteur OSC, compteur à bouton, servo |
| Pico | variateur |
| micro:bit | clignotant, humeur, niveau, dé |
| PIC | clignotant 16F84A, variateur 16F877A |
| PICAXE | bouton+LED, clignotant, veilleuse, potentiomètre, variateur, veilleuse à bouton, variateur au potentiomètre, chenillard, feu tricolore |
| Raspberry / Orange Pi | clignotant, variateur, minuterie d'escalier, bouton+LED |

- **Panneau Exemples** :
  - une ligne « ⊶ en nœuds » sous chaque exemple qui a son jumeau ;
  - ouvrir la version en nœuds affiche l'onglet Nœuds ;
  - la console rappelle le nom de l'autre version.
- **Exemples restés en code seulement** (les nœuds ne savent pas le faire) :
  - les programmes pour l'ordinateur ;
  - l'écran JC3248, le trip, le PIC 12F675 ;
  - l'I2C et le SPI sur PIC ;
  - le dé électronique et les potards PICAXE ;
  - le panneau de commande Linux.

**Nouveaux nœuds**

- **Rampe** : monte puis redescend, pour faire « respirer » une LED.
- **Séquenceur** : allume ses sorties l'une après l'autre, avec aller-retour possible ; sert au chenillard et au feu tricolore.
- **Image** : nouveau réglage « garder l'image / effacer » quand l'entrée repasse à 0.
- **Écran LCD** : plusieurs nœuds LCD à la même adresse écrivent sur le même écran.

**Vérifications** :
- 3 nouveaux tests : feu tricolore simulé, LCD partagé, afficheurs relevés par le simulateur ;
- le test des exemples vérifie que chaque version en nœuds a sa version en code ;
- **372 tests OK**.

**Mode d'emploi** :
- chapitre 6 : tableau des 25 paires, nœuds Rampe et Séquenceur ;
- chapitre 7 : nouvelle capture du montage avec l'afficheur, zoom et thème.

## 11. Version 11.2.1 : le livre d'apprentissage

**Demande de Fabrice** : un « livre d'apprentissage » avec plus d'explications, de tutoriels et d'exemples que le mode d'emploi.

**Le livre** (`Francais_Script_livre_apprentissage.pdf`, 84 pages) :
- il s'ouvre par **Aide › Livre d'apprentissage (PDF)** ;
- le mode d'emploi y renvoie dès sa première page.

| Partie | Contenu |
|---|---|
| 1. Les bases, sur l'ordinateur | 8 leçons (afficher, variables, demander, si, boucles, fonctions, listes et hasard, trouver ses erreurs) + 2 projets (le juste prix, une vraie fenêtre) |
| 2. Les cartes | du PC à la carte, LED, bouton (front, télérupteur), mesure (règle de trois, hystérésis), PWM et servo, TM1637 et LCD, micro:bit, PIC, PICAXE, Raspberry Pi et OSC |
| 3. Vrais automatismes | le grafcet en Français'Script (feu piéton testé sur PC puis sur ESP32, plusieurs tâches à la fois, porte de garage), du code aux nœuds, mener un projet |
| Annexes | solutions des 33 exercices, aide-mémoire, calculs utiles, lexique |

**Chaque programme du livre est vérifié à la fabrication** (98 programmes) :
- vérification et compilation pour sa carte ;
- sur PC, le programme est exécuté et ce qu'il affiche est recopié dans le livre, réponses au clavier comprises.

Le livre ne peut donc pas montrer un programme faux ni un résultat inventé. Outils : `outils_doc/generer_livre.py`, `livre_base.py`, `livre_partie2.py`, `livre_partie3.py`.

**Défauts du langage trouvés en écrivant le livre, et corrigés**
- **Texte + nombre** : « texte + nombre » échouait sur PC quand le texte était dans une variable et le nombre un calcul (`t = t + (a * b)`). Corrigé sur PC, Linux, ESP32, Pico et micro:bit.
- **Booléens en français** : `afficher(5 > 3)` écrivait « True ». Il écrit maintenant **vrai** ; « faux » de même, y compris collé à un texte.
- **`demander()`** : une réponse qui est un nombre devient un nombre (« 3,5 » compris). On peut donc calculer directement avec, par exemple « 2026 − année ».
- **Entrées des cartes** : sur ESP32, Pico et micro:bit, une broche en entrée n'avait pas de tirage interne. Un bouton câblé vers la masse donnait donc des lectures au hasard sur une vraie carte. L'entrée a maintenant son tirage vers le +3,3 V (sauf GPIO34 à 39, qui n'en ont pas).
- **Exemple station_meteo_lcd** : le commentaire de câblage indiquait SDA 21 / SCL 22. Le programme utilise en réalité **SDA 19 / SCL 18** ; commentaire corrigé.

**Vérifications** : 1 nouveau test (texte + calcul, vrai/faux en français) ; le test du mode d'emploi vérifie aussi la présence du livre ; **373 tests OK**.

## 12. Version 11.3 : le module PICAXE vérifié avec les outils officiels

**Demande de Fabrice** : vérifier que le module PICAXE fonctionne bien. Fabrice a fourni :
- les manuels 1, 2, 3 et 5 en français ;
- les compilateurs officiels pour Linux et ses propres programmes de cartes.

Il possède les puces 08M2, 14M2, 18M2, 20M2 et 28X2, les cartes d'essai et le câble.

**Méthode** :
- tout le BASIC produit par Français'Script passe dans le **compilateur officiel** de la puce (`-s`, vérification complète) ;
- 4 programmes d'essai couvrent tout le langage (calculs, conditions, boucles, fonctions, EEPROM, hasard, PWM, ADC), compilés pour les 4 puces M2 ;
- les règles des manuels sont comparées au code produit et au simulateur.

**Défauts trouvés et corrigés** :

| Défaut | Effet sur la vraie puce | Correction |
|---|---|---|
| Une constante nommée `POT` (ou tout autre mot du BASIC) | programme refusé par le compilateur | la liste officielle complète (806 mots) est maintenant évitée |
| Variables `a`, `b`, `c`, `d` | refusées (noms de ports) | renommées automatiquement |
| `si 5 > x`, `si LIMITE == 5`, `tant_que vrai` | refusés : le BASIC n'accepte pas un nombre à gauche | comparaison retournée (`x < 5`) ou passage par une variable |
| `regler_pwm` avec une valeur > 100 % | signal « erratique » (manuel 2, pwmout) | plafonné à 100 % |
| Exemple variateur au potentiomètre | 100 % atteint au quart de la course, puis débordement | `lire_adc(POT) * 10 / 102` (lire_adc donne 0 à 1023) |
| Nœud « Mise à l'échelle » (0…1023 → 0…100) | débordement au-delà de 65 535 (et de 255 sur PIC) | calcul réorganisé, erreur d'arrondi d'une unité au plus |
| `aleatoire` | même suite de tirages après chaque mise sous tension | la suite avance à chaque tour de boucle |
| Vue Câblage | un `lire_adc` placé dans un autre appel n'était pas vu | détecté |

**Nouvelle puce : PICAXE-28X2** :
- ports A, B et C (20 broches), 24 variables, horloge 8 MHz, terminal 9600 bauds ;
- `readadc10` reçoit le **numéro de canal** (A.0 → 0, C.7 → 19, …) et les entrées analogiques sont déclarées par `adcsetup` (manuel 2) ;
- PWM sur B.0, B.5, C.1, C.2 ; réglages calculés pour 8 MHz. C.1 et C.2 partagent leur minuterie : une fréquence différente est refusée ;
- brochage DIP-28 dans le montage (Reset avec 4,7 kΩ, broches du câble) ;
- simulateur, modèles de départ et nouvel exemple `picaxe_variateur_28x2` (code + nœuds).

**Vérifier et envoyer depuis l'atelier** :
- la fenêtre « Préparer pour la puce » retrouve le compilateur officiel **déjà installé** avec le logiciel PICAXE (ou dans un dossier choisi) ;
- **Vérifier** : relecture par le compilateur officiel ;
- **Envoyer dans la puce** : transfert par le câble, sur le port choisi.

Les compilateurs **ne sont pas fournis** avec Français'Script : leur licence interdit de les redistribuer.

**Vérifications** :
- les 22 exemples PICAXE (code + nœuds), les 25 modèles de départ et les programmes d'essai : **tous acceptés par le compilateur officiel** (40 programmes) ;
- 13 nouveaux tests, dont un qui passe tous les exemples au compilateur officiel quand il est présent ;
- **386 tests OK**.

## 13. Version 11.3.1 : édition Windows 7 (64 bits)

**Demande de Fabrice** : faire fonctionner Français'Script sur un PC sous Windows 7 64 bits.

**Le problème** : Français'Script est fabriqué avec Python 3.12. Or, depuis sa version 3.9, Python ne démarre plus sous Windows 7.

**La solution** : une deuxième fabrication, avec Python 3.8 et des outils de la même époque. GitHub la fabrique juste après la version normale et l'ajoute à la même « Release ».

**Ce que j'ai modifié dans le code** (sans rien changer pour la version normale) :
- 60 fichiers commencent maintenant par `from __future__ import annotations`. Les indications de type comme `list[str]`, refusées par Python 3.8, ne sont alors plus évaluées au démarrage.
- L'enregistrement du programme micro:bit n'utilise plus une option qui n'existe qu'à partir de Python 3.10.
- L'installation de MicroPython sur ESP32 fonctionne avec les deux versions de l'outil de programmation :
  - la version 4 (Windows 7) attend `write_flash` et `--flash_mode` ;
  - la version 5 attend `write-flash` et `--flash-mode`.

**Vérifications** :
- Les 386 tests passent avec Python 3.8 et avec Python 3.12.
- Tous les modules se chargent sous Python 3.8.
- Une recherche automatique ne trouve plus aucune fonction réservée aux Python récents.
- L'interface a été parcourue sous Python 3.12 après les changements.

- Sur le PC Windows de fabrication, avec Python 3.8 : **386 tests OK**, y compris ceux qui ouvrent de vraies fenêtres (montage simulé).

**Limite** : la fabrication se fait sur un Windows récent. Le vrai test sous Windows 7 sera la première ouverture sur ton PC.

**En passant** : deux tests du montage simulé échouaient sur le PC de fabrication (bouton du PIC16F628A, potentiomètre du Pico). Ce n'était pas un défaut de Français'Script : depuis la 11.2, le montage est zoomé pour tenir dans la fenêtre, et ces tests cliquaient encore aux coordonnées d'avant le zoom. Les tests convertissent maintenant les coordonnées, et ils passent de nouveau.

## 14. Version 11.4 : la carte reçoit les ordres du PC par le câble

**Demande de Fabrice** : qu'une carte programmée en Français'Script puisse aussi *recevoir* des messages d'une appli du PC (VisualCraft) par le câble USB. Jusqu'ici, seul le PIC le pouvait.

**Deux nouvelles fonctions** :

| Fonction | Ce qu'elle donne | Cartes |
|---|---|---|
| `recevoir_valeur("LED")` | la dernière valeur reçue pour ce nom (ligne `LED=1`), 0 tant que rien n'est arrivé | ESP32, Pico, micro:bit, PICAXE |
| `lire_message()` | la prochaine ligne reçue, ou `""` | ESP32, Pico, micro:bit |

- **ESP32 et Pico** : la carte lit le câble sans s'arrêter. Le micro:bit passe par son port série. Les noms ne tiennent pas compte des majuscules.
- **PICAXE** :
  - `recevoir_valeur` devient `serrxd [100, …], ("LED="), #variable` : la puce attend 0,1 s au plus.
  - Français'Script ajoute `disconnect` au démarrage.
  - Le nom doit être en majuscules.
  - Une puce M2 ne garde pas un message arrivé pendant qu'elle fait autre chose : l'appli du PC doit répéter ses ordres.
- **Nœuds** : nouveau nœud « Valeur reçue (câble) », dans Entrées.
- **Simulation** :
  - la zone d'envoi du terminal du montage transmet la ligne à la carte simulée (ESP32, Pico, PICAXE) ;
  - la fenêtre de simulation ESP32 a sa propre case « Envoyer par le câble ».
- **Exemples** : `esp32_liaison_pc` et `picaxe_liaison_pc_14m2`, en code et en nœuds.

**Vérifications** :
- 46 programmes PICAXE, dont les nouveaux, acceptés par le compilateur officiel.
- 5 nouveaux tests : compilation pour 3 cartes, simulation ESP32 avec messages, simulation PICAXE avec `serrxd`, les deux exemples.
- Mode d'emploi et livre (section « Dialoguer avec une appli du PC par le câble ») à jour.

## 15. Version 11.5 : les réglages deviennent pilotables par le bornier d'Établi

Un ajout, aucun retrait (le détail est dans `BORNIER.md`).

- Un **curseur** ou un **compteur** posé dans le Designer se déclare tout seul
  au bornier d'Établi, avec son nom, son minimum et son maximum. Le nom de la
  variable devient le titre du réglage : `vitesse_moteur` → « Vitesse moteur ».
- Dans Établi, écran du bornier : « Apprendre », tourner un bouton du pupitre,
  cliquer le réglage. Le bouton pilote le curseur et l'action
  `au_changement_…` part comme à la souris.
- Sans Établi, l'appli essaie cinq fois de joindre le bornier puis cesse,
  sans rien afficher. La liaison ne passe que par le PC lui-même (127.0.0.1,
  port 7811), en Python standard : rien à installer.
- Ajout à l'intégration : une valeur reçue est toujours ramenée dans la plage
  du réglage (le compteur ne se limitait pas tout seul), et à chaque
  (re)connexion l'appli redit au bornier ses valeurs du moment.
- Seule la cible PC change. ESP32, PIC, PICAXE, micro:bit et Linux : inchangés.
- Fichiers : `backends/runtime_bornier.py` (nouveau), `backends/backend_pc.py`,
  `designer_fenetre.py`, `tests/test_bornier.py` (nouveau, 10 tests),
  `essai-bornier.py` + `essai-bornier.js` (essai complet avec le bornier).
