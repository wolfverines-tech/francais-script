# Français'Script 10 sous Windows

Contenu : IDE (Éditeur, Blocs, Designer, Câblage), compilation PC / ESP32 / PIC,
envoi direct sur ESP32 et flashage PICkit 3 (F9), simulation sans matériel (F6)
pour l'écran tactile JC3248W535 et les PIC16.

## Installer (rien à installer vraiment)

1. Décompresse **FrancaisScript_9.8.1_Windows.zip** où tu veux (par exemple
   `C:\Outils\`) : tu obtiens un dossier **FrancaisScript**.
2. Dans ce dossier, double-clique **FrancaisScript.exe**. Garde le
   sous-dossier `_internal` à côté : l'exe en a besoin.

Pour le lancer plus vite ensuite : clic droit sur FrancaisScript.exe →
*Envoyer vers → Bureau (créer un raccourci)*.

Pourquoi un dossier et plus un seul fichier ? Un exe « fichier unique »
s'extrait dans un dossier temporaire à chaque lancement, et les antivirus
jugent ce comportement suspect. En dossier : plus d'extraction, moins de
fausses alertes, et un démarrage plus rapide.

### Premier lancement : « Windows a protégé votre ordinateur »

L'exe n'est pas signé numériquement (un certificat de signature coûte
plusieurs centaines d'euros par an), donc SmartScreen se méfie la première
fois. Clique sur **Informations complémentaires**, puis **Exécuter quand
même**. Windows ne le redemandera plus pour ce fichier.

### Si Windows annonce « virus détecté »

C'est un **faux positif** connu des programmes Python empaquetés avec
PyInstaller : ils partagent le même programme de démarrage que certains
logiciels malveillants, et Français'Script fait des choses qui, vues de
loin, ressemblent à un virus (écrire dans le registre pour associer les
.fsp, télécharger un firmware, copier un fichier sur le lecteur du Pico).
Depuis la 9.8.1, ce programme de démarrage est **recompilé depuis ses
sources** (dossier `outils_bootloader`) et l'exe est en dossier : deux
mesures qui réduisent beaucoup ces alertes, sans pouvoir les garantir.

Si l'alerte apparaît quand même, **vérifie avant d'autoriser** :

1. Dans le dossier, clic droit → *Ouvrir dans le Terminal* (ou PowerShell),
   puis tape : `Get-FileHash .\FrancaisScript.exe`
2. Compare avec l'empreinte de la version publiée :
   `SHA256 FrancaisScript.exe : c05d66ca604574f1d9705e581c25fa95eac9fd7f167faa84d631ea9799b3d89f`
3. Si c'est **identique**, le fichier est bien celui qui a été construit
   et testé : *Sécurité Windows → Protection contre les virus → Historique
   de protection* → l'élément → **Actions → Autoriser**. Si c'est
   **différent**, ne l'autorise pas.

Tu peux aussi signaler le faux positif à Microsoft
(https://www.microsoft.com/wdsi/filesubmission) : après analyse, l'alerte
disparaît pour tout le monde. Et tu peux toujours reconstruire l'exe
toi-même depuis les sources (voir plus bas).

## Où sont mes fichiers ?

Tout est dans **Documents\FrancaisScript** (menu *Aide → Ouvrir le dossier
des projets*) :

| Élément | Emplacement |
|---|---|
| Nouveaux projets (Ctrl+N) | `Documents\FrancaisScript\<nom>\<nom>.fsp` |
| Exemples, modifiables | `Documents\FrancaisScript\exemples\` |
| Programmes compilés (.py, .asm) | à côté du .fsp |
| Journal des erreurs | `Documents\FrancaisScript\erreurs.log` |

Les exemples sont copiés au premier lancement. Si tu en modifies un, ta
version est conservée : elle n'est jamais écrasée.

## Ouvrir les .fsp par double-clic

Menu **Aide → Associer les fichiers .fsp à Français'Script**. Pas besoin
d'être administrateur : l'association ne concerne que ton compte.

Si tu déplaces le .exe, refais cette opération (l'association pointe vers
l'ancien emplacement).

## Créer une application fenêtrée : le Designer (façon Visual Basic)

Cible **PC**, mode **✐ Designer** (Ctrl+3). À gauche la **boîte à outils**
(18 éléments), au centre **ta fenêtre**, à droite les **propriétés**.

- **Poser** : clique un outil, puis dans la fenêtre (double-clic sur un
  outil = le poser directement). **Déplacer** : glisser, ou flèches du
  clavier (Maj = 8 pixels). **Redimensionner** : poignées violettes.
  **Supprimer** : touche Suppr.
- **Double-clic sur un bouton** (ou « Écrire le code de l'événement ») :
  l'éditeur s'ouvre dans sa fonction, prête à remplir — comme en VB.
- **Synchronisé avec l'éditeur** : le Designer réécrit seulement le bloc
  « Interface » du programme ; tes fonctions ne sont jamais modifiées.
  Un programme existant s'ouvre dans le Designer (même un ancien, écrit à
  la main) ; ce qu'il ne sait pas représenter est gardé tel quel.
- Ce que montre le Designer est construit avec le même code que le
  programme lancé : pas de surprise à l'exécution.

| Boîte à outils | Fonctions utiles |
|---|---|
| Étiquette, Bouton, Champ texte, Zone de texte, Case à cocher, Bouton radio | `lire_valeur(w)` (nombre si possible), `lire_texte(w)` (texte brut), `changer_texte`, `changer_valeur`, `lire_choix("groupe")` |
| Liste déroulante, Liste, Tableau | `ajouter_element`, `ajouter_ligne(tableau, "a;b")`, `vider` |
| Compteur, Curseur, Barre de progression | `lire_valeur`, `changer_valeur` |
| Image (PNG/GIF), Toile de dessin | `dessiner_ligne`, `dessiner_rectangle`, `dessiner_cercle`, `dessiner_texte`, `effacer_toile` |
| Cadre, Séparateur | regroupement visuel |
| Menu, Minuterie (invisibles) | la fonction du menu reçoit `choix` ; `arreter_minuterie`, `demarrer_minuterie` |

Et partout : `afficher_message`, `poser_question` (oui/non),
`demander_texte`, `choisir_fichier`, `choisir_fichier_a_enregistrer`,
`changer_police`, `changer_couleurs`, `activer`, `cacher`, `montrer`,
`deplacer`, `fermer_fenetre`.

Exemple : **calculatrice_fenetre.fsp** — ouvre-la, passe en Designer.

## Tester un montage sans matériel : le mode Montage (PIC, ESP32, Pico)

Avec une cible **PIC, ESP32 ou Pico**, le mode **✐ Designer** (Ctrl+3)
devient une **platine d'essai façon Fritzing** : la puce ou la carte avec
son vrai brochage, et, pour chaque broche utilisée par ton programme, son
composant câblé (LED + résistance, bouton, potentiomètre, capteur de roue,
afficheurs HT1621). Rien à dessiner : le montage est déduit du code.

**▶ Simuler** : le programme tourne (PIC : le vrai .hex, instruction par
instruction ; ESP32 / Pico : le vrai MicroPython) et la platine devient une
**face avant façon LabVIEW** :

- les LED s'allument (en PWM, leur luminosité suit le %) ;
- **clic** sur un bouton = appuyé tant que tu tiens la souris ;
- **glisser** vers le haut ou le bas = tourner un potentiomètre, régler
  le capteur d'impulsions ;
- les afficheurs HT1621 affichent ce que le programme leur envoie ;
- à droite : les **sondes** (valeurs en direct) et le **terminal**.

Glisser un composant (hors simulation) le déplace sur la platine. **↻ Relire
le code** reprend le programme de l'éditeur. En quittant le mode, la
simulation s'arrête.

## Dessiner un écran tactile : le Designer

Avec la cible **ESP32-JC3248W535**, le mode **✐ Designer** (Ctrl+3)
devient un Designer d'écran : clique un widget de la palette (étiquette,
bouton, curseur, interrupteur, jauge, barre, voyant, carte), glisse-le
sur l'écran 320 × 480, règle ses propriétés à droite. Le code est généré
en direct, avec une fonction d'action prête à remplir pour chaque bouton,
curseur et interrupteur.

Le rendu n'est pas une imitation : le Designer compile le code et le fait
tourner dans le même simulateur que F6. **⇤ Envoyer vers l'éditeur**
copie le programme dans l'éditeur (nouveau fichier non enregistré), puis
F6 pour l'essayer, F9 pour la carte.

Avec une autre cible, le mode Designer reste le Designer de fenêtres PC.

## Capteurs, afficheurs, sauvegarde (ESP32 et Pico)

| Fonction | Rôle |
|---|---|
| `demarrer_comptage(broche)` | compte les impulsions (capteur de roue vers GND, tirage interne) ; `demarrer_comptage(broche, 5)` ignore les rebonds de moins de 5 ms (contact reed) |
| `lire_comptage(broche)` · `remettre_comptage(broche)` | lire / remettre à zéro le compteur |
| `quand_front(broche, ma_fonction)` | appelle `ma_fonction()` à chaque appui (anti-rebond 50 ms) |
| `aff = creer_afficheur_ht1621(cs, wr, data)` | afficheur LCD 6 chiffres HT1621 (modules PDC-6X1) ; plusieurs afficheurs peuvent partager CS et DATA |
| `afficher_nombre(aff, 123.45, 2)` | nombre avec 0 à 3 décimales (« Err » s'il ne tient pas) ; `effacer_afficheur(aff)` |
| `sauvegarder("total", valeur)` · `charger("total", 0)` | valeurs gardées en mémoire flash, même après une coupure de courant |

La sauvegarde écrit d'abord un fichier temporaire puis le renomme : une
coupure pendant l'écriture ne peut pas abîmer la valeur précédente. La
mémoire flash s'use à force d'écritures : sauvegarde à l'arrêt ou toutes
les quelques dizaines de secondes, pas à chaque impulsion (rien n'est
écrit si la valeur n'a pas changé).

**F6** : le curseur « Impulsions / s » fait tourner les compteurs (la
vitesse), le bouton « Un front » déclenche `quand_front`, et les
afficheurs HT1621 sont dessinés à partir des vraies trames envoyées.
La sauvegarde est gardée quand tu cliques « Relancer », comme après une
vraie coupure. Le schéma de câblage montre capteur, bouton et modules.

Exemple : **trip_esp32.fsp** (capteur de roue, deux afficheurs partiel /
total, remise à zéro, total sauvegardé).

## Port série du PC (adaptateur USB-RS232…)

Cible **PC** : `port_ouvrir("COM3", 9600)` (renvoie vrai si le port est
ouvert), `port_lire()` (texte reçu), `port_lire_hexa()` (octets en
hexadécimal, ex. « 02 41 0D » : idéal pour décoder un protocole
inconnu), `port_lire_ligne()`, `port_ecrire("texte\r\n")`,
`port_fermer()`, `ports_disponibles()`. Une lecture rend une trame
entière (elle attend 20 ms de silence). Sur PC aussi, `sauvegarder` et
`charger` fonctionnent (fichier fs_donnees.json à côté du programme).

## Raspberry Pi Pico (Pico, Pico W / WH, Pico 2, Pico 2 W)

Famille **◈ Pico** dans la barre du haut. Même langage que l'ESP32, en
MicroPython : un même programme passe d'une carte à l'autre.

- **`LED_CARTE`** = la LED soudée sur le Pico (GP25 sur Pico et Pico 2 ;
  « LED » sur les versions W : Français'Script choisit pour toi).
- `lire_adc` : **GP26, GP27 ou GP28** seulement, résultat 0 à 4095
  (comme sur l'ESP32).
- Liaison série UART0 : TX GP0, RX GP1 · I2C0 : SDA GP4, SCL GP5 ·
  SPI0 : SCK GP18, MOSI GP19, MISO GP16.
- WiFi, Bluetooth et OSC : versions **W** seulement.
- Logique 3,3 V ; **aucun pilote USB** à installer.

**Installer MicroPython** (une seule fois) : télécharge le fichier `.uf2`
de ta carte sur micropython.org (RPI_PICO, RPI_PICO_W, RPI_PICO2 ou
RPI_PICO2_W), puis débranche le Pico, **maintiens le bouton BOOTSEL** et
rebranche-le : un lecteur « RPI-RP2 » (ou « RP2350 ») apparaît. Menu
**Compilation → ESP32 / Pico : installer MicroPython…** : choisis le
fichier, l'IDE le copie et le Pico redémarre. Ensuite, **F9** envoie ton
programme et affiche sa sortie ; **F6** le simule sans carte.

Exemple : **pico_variateur.fsp** (potentiomètre → luminosité d'une LED).

## Programmer un ESP32

### Une seule fois : MicroPython sur la carte

Français'Script envoie ton programme à **MicroPython**, qui doit être
installé sur l'ESP32 (une fois pour toutes) :

1. Télécharge le firmware sur https://micropython.org/download/ :
   `ESP32_GENERIC` (DevKit), `ESP32_GENERIC_C3` (C3 SuperMini) ou
   `ESP32_GENERIC_S3` (JC3248W535). Prends le fichier **.bin**.
2. Dans l'IDE, choisis la bonne cible, puis menu **Compilation →
   ESP32 : installer MicroPython…** et sélectionne le .bin.

Si l'installation n'arrive pas à se connecter : maintiens **BOOT**, appuie
sur **EN/RST**, relâche **BOOT**, puis recommence.

### Pilote USB (si aucun port n'apparaît)

Regarde la puce USB près du connecteur de la carte :

| Puce | Pilote |
|---|---|
| CP2102 / CP2104 | « CP210x » de Silicon Labs |
| CH340 / CH9102 | « CH341SER » de WCH |
| C3 / S3 en USB natif | aucun (Windows 10/11 le reconnaît) |

Vérifie aussi le câble : beaucoup de câbles USB ne font que la charge.

### Au quotidien : F9

**F9** compile, envoie `main.py` sur la carte (vérifié octet par octet),
redémarre la carte, puis affiche la sortie de `afficher()` dans la
console. **Ctrl+F2** arrête le programme et **libère le port** (utile
avant d'ouvrir Thonny ou un autre moniteur série).

Le port est choisi automatiquement s'il n'y a qu'une carte ; sinon une
fenêtre te le demande (★ = carte ESP32 reconnue). Si ta carte n'est pas
dans la liste, tape son port dans **« Autre port »** : tu le trouves dans
le Gestionnaire de périphériques, rubrique *Ports (COM et LPT)*. Pour
changer de port : **Compilation → ESP32 : choisir le port…**

Si l'envoi échoue avec « port déjà utilisé », ferme Thonny, Arduino IDE
ou tout moniteur série ouvert sur ce port.

Le programme reste sur la carte : il redémarre tout seul à la mise sous
tension, même sans PC.

## Écran tactile JC3248W535

### Essayer sans la carte : F6

**F6** (ou le bouton **◧ Aperçu**) ouvre un écran 320 × 480 simulé à côté
de l'éditeur : clique et glisse dessus comme avec le doigt. Le simulateur
exécute exactement le code qui partira sur la carte, et il est aussi
exigeant qu'elle : une erreur dans l'aperçu serait une erreur sur la
carte. Un potentiomètre simulé répond à `lire_adc()` et les broches de
sortie s'affichent en voyants. F6 marche aussi pour la DevKit et la C3
(sans écran, mais avec broches et potentiomètre).

Pour démarrer : **Ctrl+N → ESP32 → JC3248W535 → Écran tactile**, ou
l'exemple **ecran_jc3248.fsp** (tableau de bord de régie).

### Préparer la carte (une seule fois)

Menu **Compilation → ESP32 : installer MicroPython…** avec la cible
JC3248W535 : l'IDE installe automatiquement MicroPython **avec LVGL 9**
et le pilote de l'écran (firmware de de-dh, licence MIT). Il est
téléchargé une fois (3 Mo), vérifié par empreinte SHA-256, puis gardé
dans `Documents\FrancaisScript\jc3248w535` : ensuite, plus besoin
d'Internet.

Au premier **F9**, les 4 pilotes de l'écran sont déposés dans `/lib` sur
la carte (ensuite, seulement s'ils changent). La carte redémarre
complètement après chaque envoi : c'est normal, l'écran l'exige.

### Les fonctions d'écran

| Fonction | Rôle |
|---|---|
| `creer_ecran("#101018")` | couleur de fond (appelle-la en premier) |
| `creer_etiquette(texte, x, y, taille)` | texte ; taille 12, 14 ou 16 |
| `creer_bouton(texte, action, x, y, largeur, hauteur)` | bouton tactile |
| `creer_slider(min, max, valeur, x, y, largeur, action)` | curseur |
| `creer_switch(etat, x, y, action)` | interrupteur |
| `creer_jauge(min, max, valeur, x, y, taille)` | jauge circulaire |
| `creer_barre(min, max, valeur, x, y, largeur)` | barre de niveau |
| `creer_voyant(couleur, x, y, allume)` | voyant lumineux |
| `creer_carte(x, y, largeur, hauteur, couleur)` | panneau de fond |
| `lire_valeur(w)` · `changer_valeur(w, v)` | lire / régler un widget |
| `changer_texte(w, t)` · `changer_couleur(w, c)` | modifier l'affichage |

Les coordonnées sont en pixels, (0, 0) en haut à gauche, écran en
portrait 320 × 480. `creer_etiquette`, `creer_bouton`, `creer_slider`,
`lire_valeur`, `changer_valeur` et `changer_texte` marchent aussi sur PC.

Les variables créées dans `au_demarrage` (comme `jauge = creer_jauge(…)`)
sont utilisables dans toutes les autres fonctions.

## Programmer un PIC (16F84A, 16F628A, 16F648A, 16F877A, 12F629, 12F675, 12F683)

### Essayer sans PIC : F6

**F6** ouvre la puce simulée avec son vrai brochage : une LED sur chaque
sortie, un bouton cliquable sur chaque entrée (il relie la broche à la
masse tant que tu appuies), un curseur 0-5 V par entrée analogique, un
terminal pour la liaison série et le contenu de l'EEPROM. Le simulateur
exécute le vrai fichier .hex, instruction par instruction, en temps réel.

Pour démarrer : l'exemple **variateur_pic877a.fsp** (potentiomètre →
LED en PWM, bouton, messages chaque seconde) ou **clignotant_pic.fsp**.

### Compiler : F5

F5 écrit deux fichiers à côté du programme : **.asm** (lisible) et
**.hex** (à flasher). L'assembleur est intégré : pas besoin de MPASM ni
de gputils. La console indique la place utilisée :
`393 instructions, RAM 27/96 octets, pile 6/8`.

### Flasher avec le PICkit 3 : F9

Il faut **MPLAB X v6.20** (avec l'IPE), sur la page d'archives de
Microchip : https://www.microchip.com/en-us/tools-resources/archives/mplab-ecosystem

⚠ **Les versions 6.25 et suivantes ne reconnaissent plus le PICkit 3.**
Si tu as déjà une version plus récente, installe la 6.20 à côté : les
deux cohabitent, et Français'Script choisit automatiquement la bonne.
Menu **Compilation → PIC : vérifier MPLAB X / PICkit 3** pour contrôler.

Ferme MPLAB X IDE et IPE avant F9 (ils monopolisent le PICkit). F9
compile, programme, vérifie, puis **relâche le reset : le programme
démarre aussitôt**, même PICkit branché.

Câble ICSP (la flèche du PICkit = broche 1) :

| PICkit 3 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Signal | MCLR/VPP | VDD | VSS | PGD | PGC |
| 16F84A / 628A / 648A | 4 | 14 | 5 | 13 (RB7) | 12 (RB6) |
| 16F877A | 1 | 11 ou 32 | 12 ou 31 | 40 (RB7) | 39 (RB6) |

Si le montage n'a pas sa propre alimentation, coche **Compilation → PIC :
alimenter le montage par le PICkit (5 V)** (30 mA au plus).

En cas d'échec, la console explique la cause et quoi faire (PICkit non
détecté, montage non alimenté, PIC non vu, mauvais PIC, vérification
échouée).

### Les PIC 8 broches : 12F629, 12F675 et 12F683

Broches **GP0 à GP5** (`LED = GP2` ; « pin N » = GPN). Oscillateur
interne : aucun quartz (12F675 : 4 MHz ; 12F683 : 8, 4, 2, 1 MHz…).
GP3 est une entrée seule : si ton programme la lit (bouton), le
compilateur désactive MCLR pour la libérer. Entrées analogiques
`lire_adc(0…3)` = AN0 (GP0), AN1 (GP1), AN2 (GP2), AN3 (GP4) ; les
autres broches sont mises en numérique automatiquement. Interruption
sur front : `fonction au_front_gp2()`. PWM sur GP2 (12F683 seulement).
Le **12F629** est un 12F675 sans entrées analogiques (`lire_adc` refusé).

12F675 : sa calibration d'oscillateur, écrite en usine dans la dernière
case de la mémoire, est lue au démarrage et n'est jamais écrasée par le
.hex. MPLAB IPE la préserve aussi lors de l'effacement.

Exemple : **clignoteur_12f675.fsp** (vitesse réglée par potentiomètre,
pause par bouton).

Câble ICSP pour les 12F (DIP-8) : MCLR = broche 4, VDD = 1, VSS = 8,
PGD = 7 (GP0), PGC = 6 (GP1).

Le PIC12F508 (cœur « baseline » 12 bits, sans interruption) n'est pas
encore compilé : écriture et schéma de câblage seulement.

### Ce que le langage sait faire sur PIC

Nombres de 0 à 255 (calculs modulo 256 ; `attendre()` jusqu'à 65 535 ms,
exact au cycle près) ; `si`, `tantque`, `pour … pas` ; fonctions avec
paramètres (pas de récursion : la pile du PIC n'a que 8 niveaux).

| Fonction | PIC |
|---|---|
| `allumer_pin`, `eteindre_pin`, `basculer_pin`, `lire_pin` | tous (broches `RB0`, `RA2`, `RC6`… ; `pin N` = RBN) |
| `afficher("t=" + x)`, `UART_envoyer`, `UART_lire` | 628A, 648A, 877A (9600 bauds) |
| `lire_adc(canal)` | 877A (canal 0 à 7 = AN0…AN7, résultat 0-255) |
| `EEPROM_ecrire`, `EEPROM_lire` | tous |
| `configurer_pwm(RB3 ou RC2, fréquence)`, `regler_pwm(…, %)` | 628A, 648A (RB3), 877A (RC2) |
| `fonction au_minuterie()` | appelée toutes les 10 ms |
| `fonction au_front_rb0()` | appelée à chaque front montant sur RB0 |

Dans une interruption, garde un code court : pas d'`attendre`, de
multiplication ni d'envoi série (le compilateur le signale).

## Écrans haute résolution (150 %, 200 %)

L'interface s'adapte à la mise à l'échelle de Windows : barres,
panneaux, schémas et simulateurs sont agrandis ensemble, les textes ne
sont plus coupés. Si un réglage d'écran change, relance simplement
Français'Script.

## Onglet micro:bit dans « Nouveau projet » (Ctrl+N)

Le wizard de nouveau projet a maintenant un **onglet micro:bit** (violet)
avec 4 modèles prêts à démarrer : cœur qui bat, boutons A/B, dé
électronique (secousse), niveau à bulle. L'onglet ESP32 gagne deux
modèles pour les afficheurs : **TM1637** (LED 4 chiffres) et **LCD I2C
16×2**. Fini de les découvrir par hasard.

## Simulateur visuel du micro:bit (F6)

Appuyer sur F6 sur une cible micro:bit ouvre maintenant une fenêtre
qui **dessine la vraie carte** : PCB noir arrondi, matrice LED 5×5
qui s'anime en rouge, boutons A et B ronds. Quatre gestes :

- **Clic gauche** sur A ou B : appuie sur le bouton (il devient rouge)
- **Clic droit** sur la carte : déclenche un geste `shake` pendant 500 ms
- **Flèches ← → ↑ ↓** : inclinent la carte (500 milli-g)
- La matrice LED réagit en temps réel selon le programme

Le module MicroPython `microbit` est simulé (30 images pré-fabriquées,
display, button_a/b, accelerometer, temperature, music.pitch). Sur v2,
`jouer_note` est journalisé dans la console.

## Assistant IA (Ctrl+I)

Un bouton violet ✨ Assistant IA dans la barre du haut ouvre une
boîte de dialogue où tu décris en français ce que tu veux faire.
L'IA génère du code Français'Script pour la cible sélectionnée,
que FS **vérifie en compilant** avant de te le montrer. Si ça ne
compile pas, FS demande à l'IA de corriger jusqu'à 2 fois.

**Six fournisseurs** dans Préférences → Assistant IA :

- **Google Gemini** — palier gratuit, 1 500 requêtes/jour, sans carte
- **Groq** — palier gratuit rapide, Llama et Qwen
- **Mistral** — français, hébergé en Europe
- **Anthropic (Claude)** — 5 $ offerts puis payant
- **OpenAI (GPT)** — payant d'entrée
- **Ollama (local)** — hors ligne, 8 Go de RAM requis

Le fournisseur par défaut est **Gemini** : clé à récupérer sur
aistudio.google.com/apikey en 3 minutes, sans carte bancaire.
Le mode par défaut est **expliquer** (code + commentaires en
français), option **coder** pour du code seul.

Clés stockées **obscurcies** dans `%APPDATA%/FrancaisScript/
preferences.json` — pas en clair.

## Programmer le micro:bit avec ses vraies capacités

Le micro:bit a maintenant ses **fonctions dédiées** :

- **Matrice LED 5×5** : `afficher_image("coeur")` (30 images pré-nommées),
  `led_matrice(x, y, luminosite)`, `matrice_effacer()`
- **Boutons A et B** : `bouton_appuye("A")`, `bouton_appuye("B")`
- **Accéléromètre** : `accelero_x()`, `accelero_y()`, `accelero_z()` en
  milli-g, plus `geste("shake")` pour les gestes reconnus
- **Autres** : `temperature()` (°C), `jouer_note(freq, duree_ms)` (v2)

Deux exemples fournis : `humeur_microbit.fsp` (émotions selon
bouton/secousse), `niveau_microbit.fsp` (bulle à la matrice LED).

## Flashage micro:bit v1 ET v2

**F9** flashe désormais aussi bien la **v1** que la **v2** : le
programme est combiné avec le firmware MicroPython dans un fichier
`.hex` universel (technique de Mu Editor / uflash), copié sur le
lecteur MICROBIT, la carte se re-programme automatiquement.

## Écran tactile JC3248 en paysage

`creer_ecran("#101018", "paysage")` bascule l\'écran en mode paysage
(480×320 au lieu de 320×480). L\'aperçu F6 et la vraie carte
respectent l\'orientation.

## Flashage automatique du micro:bit v2

Sur la cible **micro:bit v2**, **F9** (Compiler + Flasher) copie
maintenant le programme sur le lecteur USB **MICROBIT** en tant que
`main.py`. La carte redémarre et lance ton programme aussitôt. Pas
besoin de Mu Editor.

Pour la v1, le firmware doit être combiné avec le programme dans un
seul `.hex` — c'est encore Mu Editor qui fait ça mieux. Un message
clair l'indique pendant le flashage.

## Afficheurs LED et écrans LCD (ESP32 / Pico / micro:bit)

Deux nouveaux composants entrent dans le langage :

- **`creer_afficheur_tm1637(clk, dio)`** — afficheur LED 4 chiffres,
  2 fils seulement. Très courant dans les kits.
- **`creer_lcd_i2c(0x27, 16, 2)`** — écran LCD alphanumérique 16×2
  ou 20×4 via un adaptateur PCF8574 (module « I2C LCD 1602 »).
  `lcd_ecrire(ecran, ligne, colonne, texte)` place du texte à la
  position voulue, `lcd_effacer(ecran)` efface tout.

Les pilotes sont embarqués dans le programme compilé — aucune
bibliothèque à installer sur la carte.

## Mode Montage : bandeau d'aide et halo bleu

Un bandeau en haut du Montage rappelle clairement l'état :
- **jaune « ● Clique sur ▶ Simuler pour lancer le programme »**
  quand rien ne tourne
- **vert « ▶ Simulation en cours »** pendant la simulation

Quand la simulation tourne, un **halo bleu tireté** entoure chaque
composant interactif (bouton, potentiomètre, capteur d'impulsions)
— tu vois d'un coup d'œil sur quoi tu peux cliquer. Cliquer sur un
bouton à l'arrêt affiche dans le terminal un rappel de démarrer la
simulation.

## Bouton ⏹ Stop et resynchronisation Blocs

Le bouton **⏹ Stop** en rouge à côté de **▶ Simuler** arrête la
simulation en cours (PIC, ESP32/Pico avec écran, programme PC…). Il
est gris tant que rien ne tourne. Raccourci clavier : **Ctrl+F2**.

Le mode **Blocs** est maintenant synchronisé avec l'éditeur, comme le
Designer : en y retournant après avoir modifié le code, les blocs se
mettent à jour tout seuls — plus besoin de cliquer sur « Transcrire ».

## Nouvelle cible : le micro:bit

Français'Script sait maintenant compiler pour le **BBC micro:bit**
(**v1** avec nRF51822, ou **v2** avec nRF52833). Le bouton famille
**● micro:bit** apparaît dans la barre. Le même programme marche sur
les deux versions ; seule change la ligne `#cible microbit-v1` ou
`microbit-v2`.

## I2C et SPI sur PIC (bit-banging)

Les bus **I2C** et **SPI** marchent maintenant sur les PIC (628A, 648A,
877A) — pas seulement sur ESP32 et Pico. Le pilotage est fait par le
programme (« bit-banging »), donc **deux broches quelconques** pour I2C,
**trois** pour SPI : pas d'obligation de câbler sur RC3/RC4.

```
#cible PIC16F877A

fonction au_demarrage()
    I2C_init(RC4, RC3)             # sda, scl : où tu veux
    I2C_ecrire(0x40, 0xF3)         # écrire un octet
    val = I2C_lire(0x40)           # lire un octet
fin
```

Nouveauté du langage : les nombres s'écrivent aussi en **hexadécimal**
(`0xF3`, adresse `0x48`) et en **binaire** (`0b10110001`). Un souligné
peut être glissé pour la lisibilité : `0b1010_1010`.

Exemples fournis :
- `capteur_i2c_pic.fsp` : sonde de température TC74
- `spi_74hc595_pic.fsp` : chenillard sur décaleur 74HC595

## Autocomplétion (Ctrl+Espace)

Dans l'éditeur, dès la deuxième lettre tapée, une liste propose ce qui
existe **sur ta carte** : fonctions du langage, tes constantes, tes
variables, tes fonctions, et les noms de broches (RA0, GP26…). ↑ ↓ pour
naviguer, **Entrée** ou **Tab** pour accepter. Ctrl+Espace force l'ouverture.

Des raccourcis posent la structure complète (avec le « fin » qui va
bien) : `si`, `pour`, `tantque`, `fonction`, `au_demarrage`,
`au_toujours`, `au_minuterie`.

Après un `nom(`, l'aide aux paramètres s'affiche : elle met en évidence
celui que tu es en train de saisir, avec son type (broche, 0..100, etc.).

Après une ligne complète, la **ligne suivante probable** apparaît en gris
sous ton curseur ; **Tab** l'accepte, **Échap** ou frappe la fait
disparaître. Quelques suites reconnues : `configurer_pwm` → `regler_pwm`,
`creer_afficheur_ht1621` → `afficher_nombre`, `demarrer_comptage` →
`lire_comptage`, `port_ouvrir` → `port_lire_ligne`, `WiFi_connecter` →
`afficher(WiFi_adresse_ip())`, `configurer_pin(…, SORTIE)` →
`allumer_pin(…)`. Ce qui n'existe pas sur ta carte n'est jamais proposé.

## Mode d'emploi

Le mode d'emploi complet (PDF illustré : langage, fonctions cible par
cible, Blocs, Designer, Montage, simulation, compilation et flash)
s'ouvre par **Aide → Mode d'emploi** ou la touche **F1**.

## Raccourcis

| Touche | Action |
|---|---|
| Ctrl+N | Nouveau projet (assistant) |
| Ctrl+O / Ctrl+S | Ouvrir / Sauvegarder |
| F5 | Compiler |
| F6 | Simulation sans matériel (ESP32, écran tactile, PIC) |
| F9 | Compiler + exécuter (PC), envoyer (ESP32) ou flasher avec le PICkit 3 (PIC) |
| Ctrl+F2 | Arrêter le programme en cours |
| Ctrl+1 … Ctrl+4 | Éditeur, Blocs, Designer, Câblage |

## Reconstruire le .exe après une modification du code

Il faut **Python 3.10 ou plus récent** depuis https://www.python.org
(pas la version du Microsoft Store). À l'installation, coche
« Add python.exe to PATH » ; « tcl/tk and IDLE » est coché par défaut.

Puis double-clique **`construire_exe.bat`**. Il :

1. vérifie Python et Tkinter ;
2. crée un environnement isolé `.venv_build` (ton Python n'est pas touché) ;
3. lance les 294 tests : **si un test échoue, aucun .exe n'est produit** ;
4. construit le dossier `dist\FrancaisScript` (avec le programme de
   démarrage recompilé de `outils_bootloader`) et l'ouvre.

La première fois, compte quelques minutes (téléchargement de PyInstaller).

## Utiliser sans .exe (mode développement)

```
py lanceur_francais_script.py
py lanceur_francais_script.py mon_programme.fsp
py -m fs_v8.tests.test_v81
```

## Limites connues

- PIC : 96 octets de RAM utilisés sur le 877A (banque 0), programmes de
  2048 instructions au plus ; PIC12F508 : pas encore compilé.
- ESP32 : `BLE_connecter` est prévu en v11 (refusé à la compilation).
- Écran JC3248W535 : portrait uniquement pour l'instant.
- En cas de souci : `FrancaisScript.exe --diagnostic` (dans une invite de
  commandes) écrit `Documents\FrancaisScript\diagnostic.txt`.
- PIC12F : écriture et schéma de câblage possibles, compilation prévue en v10.
