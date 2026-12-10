# 🇫🇷 Français'Script v9.15

## ✨ Nouveautés v9.15

- **Onglet micro:bit dans « Nouveau projet »** avec 4 modèles prêts : cœur qui bat, boutons A/B, dé électronique, niveau à bulle.
- **Modèles afficheurs** ajoutés à l'onglet ESP32 : TM1637 (LED 4 chiffres) et écran LCD 16×2 via I2C.
- **Simulateur visuel du micro:bit** : F6 dessine la vraie carte avec sa matrice LED 5×5 animée, boutons A/B cliquables, clic droit pour secouer, flèches pour incliner.
- Module `microbit` simulé complet : `Image` (30 motifs), `display`, `button_a/b`, `accelerometer`, `temperature`, `music.pitch`.
- `time.sleep_us` ajouté au simulateur pour supporter les pilotes précis (LCD I2C).
- 12 nouveaux tests `test_simulateur_microbit` (matrice, boutons, accéléro, gestes, music).
- 294 tests au total, 16 suites.

## ✨ Nouveautés v9.14

- **Assistant IA (Ctrl+I)** : décris ce que tu veux faire, l'IA génère du code Français'Script prêt à insérer. Six fournisseurs disponibles (Gemini, Groq, Mistral, Anthropic, OpenAI, Ollama), avec Gemini gratuit par défaut.
- **Vérification automatique** : le code proposé est compilé silencieusement avant d'être affiché ; en cas d'échec, l'IA est relancée avec l'erreur, jusqu'à 2 fois.
- **Prompt système adaptatif** : le modèle reçoit à chaque appel la syntaxe FS, la cible en cours et la liste des fonctions natives disponibles pour cette cible. Il ne peut pas te proposer WiFi sur un PIC ni matrix_led sur un ESP32.
- **Deux modes** : « expliquer » (code + commentaires en français, mode par défaut) ou « coder » (code seul).
- **Clés API obscurcies** dans le fichier de préférences.
- 26 tests dédiés (catalogue fournisseurs, prompt système par cible, préférences chiffrées, extraction de code Markdown, boucle de compilation).

## ✨ Nouveautés v9.13

- **10 fonctions dédiées micro:bit** : `afficher_image("coeur")` avec 30 images pré-nommées, `led_matrice(x, y, luminosite)`, `matrice_effacer()`, `bouton_appuye("A"/"B")`, `accelero_x/y/z()`, `geste("shake")`, `temperature()`, `jouer_note(freq, duree_ms)` (v2).
- **Flashage micro:bit v1 ET v2** avec F9 : uflash produit un HEX universel (firmware + programme) copié sur le lecteur MICROBIT. Marche pour les deux versions.
- **Écran JC3248 en paysage** : nouvel argument `orientation` à `creer_ecran(couleur, "paysage")`. Le simulateur F6 et la vraie carte respectent l'orientation.
- Deux nouveaux exemples micro:bit : `humeur_microbit.fsp`, `niveau_microbit.fsp`.
- 256 tests au total, 14 suites (deux nouveaux tests d'orientation, tests flasheur v1/v2).

## ✨ Nouveautés v9.12

- **Flashage micro:bit v2** avec F9 : copie du programme comme `main.py` sur le lecteur MICROBIT, redémarrage automatique. Détection par `DETAILS.TXT` ou nom de volume. Message clair orientant vers Mu Editor pour la v1.
- **Afficheurs LED TM1637** (4 chiffres, 2 fils) et **écrans LCD alphanumériques via I2C** (HD44780 + PCF8574, 16×2 ou 20×4) sur ESP32, Pico, micro:bit. Pilotes embarqués dans le code compilé.
- Nouvelle fonction commune **`afficher_texte(afficheur, "HELP")`** pour messages courts sur 7-segments.
- **Mode Montage plus évident** : bandeau d'aide jaune (à l'arrêt) ou vert (en simulation), halo bleu tireté autour des composants interactifs, message clair au clic sur un bouton à l'arrêt.
- Deux nouveaux exemples : `compteur_tm1637.fsp`, `station_meteo_lcd.fsp`.
- 10 tests afficheurs + 5 tests flasheur micro:bit (254 tests au total, 14 suites).

## ✨ Nouveautés v9.11

- Bouton ⏹ **Stop** rouge à côté de ▶ Simuler ; arrête simulation PIC, écran ESP32/Pico, programme PC. Bascule automatique rouge/gris.
- Mode **Blocs synchronisé** avec l'éditeur : resynchronisation automatique en entrant dans le mode si le code a changé.
- Sur **PC**, F6 (Simuler) lance l'application dans une fenêtre au lieu d'afficher un message.
- Nouvelle cible : **BBC micro:bit v1 et v2** (famille MICROBIT). Bouton famille dédié, exemple `clignotant_microbit.fsp`, backend MicroPython avec `from microbit import *`.
- Mode d'emploi : section syntaxe étoffée (guillemets, parenthèses, majuscules, indentation, caractères spéciaux, tableau des erreurs classiques et leur cause).

## ✨ Nouveautés v9.10

- I2C et SPI sur PIC (628A, 648A, 877A) en bit-banging logiciel : deux (I2C) ou trois (SPI) broches quelconques ; nouvelles fonctions `I2C_init`, `I2C_ecrire`, `I2C_lire`, `SPI_init`, `SPI_transfert`.
- Littéraux hexadécimaux (`0xF3`) et binaires (`0b10110001`) dans le lexer, avec soulignés (`0b1010_1010`).
- Deux nouveaux exemples : `capteur_i2c_pic.fsp` (TC74) et `spi_74hc595_pic.fsp` (chenillard sur décaleur).
- 18 tests I2C/SPI (compilation, reproductibilité, messages d'erreur, exécution au simulateur intégré).

## ✨ Nouveautés v9.9

- Autocomplétion dans l'éditeur (`autocompletion.py`, `assistant_saisie.py`) : liste filtrée par la cible (fonctions, constantes, variables, fonctions du programme, broches), structures toutes faites (si/pour/fonction…), aide aux paramètres, et préemption de la ligne suivante en gris (Tab). Ctrl+Espace, Tab, Entrée, Échap.

## ✨ Nouveautés v9.8.1

- Contre les faux positifs « virus détecté » : exe au format dossier (plus d'extraction temporaire) et bootloader PyInstaller recompilé depuis ses sources (`outils_bootloader`, PyInstaller fixé en 6.22.3).

## ✨ Nouveautés v9.8

- Designer d'écran (JC3248W535) synchronisé avec l'éditeur, comme le Designer de fenêtres : relecture d'un écran existant, bloc « Interface » seul réécrit, fonctions d'action libres (« Écrire le code de l'action »), textes avec guillemets conservés. Moteur d'aller-retour partagé (`designer_modele.integrer_bloc`, `analyser_bloc`).

## ✨ Nouveautés v9.7

- Transcription d'un programme en blocs (`blocs_transcription.py`) : automatique en entrant dans le mode Blocs, ou bouton « Transcrire le code de l'éditeur ». Garantie par les tests : code → blocs → code se compile à l'identique (même .hex sur PIC).
- Blocs : sinon, retourner, fonctions, début du programme, appeler, code, quand_front, pour avec variable et pas ; cible réelle ; défilement.
- Corrections du langage : `pour … pas -N` incluait mal sa borne (PC, ESP32, Pico) ; `texte + nombre` entre variables.

## ✨ Nouveautés v9.6

- Mode d'emploi PDF intégré (menu Aide, touche F1), généré depuis le catalogue réel des fonctions.
- Catalogue aligné sur les générateurs : `demander`, `abs`, `min`, `max`, `carre`, `racine`, `puissance`, `aleatoire` utilisables (PC, ESP32, Pico) ; I2C/SPI retirés des PIC (pas encore écrits) ; test qui vérifie que chaque fonction déclarée se compile.

## ✨ Nouveautés v9.5

- Mode Montage pour PIC / ESP32 / Pico (`vue_montage.py`) : platine façon Fritzing déduite du code, simulation vivante façon LabVIEW (LED, boutons, potentiomètres, capteur, afficheurs HT1621, sondes, terminal). Disposition : chaque composant face à sa broche, afficheurs sous la puce.
- Simulateur MicroPython : une tension par broche analogique.

## ✨ Nouveautés v9.4

- Designer de fenêtres façon Visual Basic (`designer_fenetre.py`, `designer_modele.py`) : 18 éléments, rendu par le runtime lui-même, aller-retour avec le code (seul le bloc « Interface » est réécrit), double-clic → code de l'événement.
- Runtime fenêtre étendu : listes, tableau, radios, compteur, progression, image, toile, cadre, menus, minuteries, boîtes de dialogue, apparence ; mise à l'échelle des écrans 150-200 %.
- `lire_texte`, et `lire_valeur` renvoie un nombre pour un champ numérique.

## ✨ Nouveautés v9.3

- Comptage d'impulsions, `quand_front`, afficheurs HT1621 (PDC-6X1), sauvegarde atomique — ESP32 et Pico, simulés dans F6.
- Port série du PC (`port_ouvrir`, `port_lire_hexa`…) et sauvegarde sur PC.
- Correctif : les textes contenant des sauts de ligne ("OK\r\n") produisaient du code invalide.

## ✨ Nouveautés v9.2

- Famille Raspberry Pi Pico (Pico, Pico W/WH, Pico 2, Pico 2 W) : variante RP2 du générateur MicroPython (read_u16, duty_u16, bus du Pico, `LED_CARTE`), simulateur strict, installation .uf2, brochage 40 broches.
- PIC12F629.
- Interface adaptée aux écrans haute résolution (`echelle.py`).

## ✨ Nouveautés v9.1

- PIC12F675 et PIC12F683 (cœur mid-range) : broches GP0-GP5, oscillateur interne, OSCCAL préservé, ANSEL réglé, MCLR libéré si GP3 est lue, ADC AN0-AN3, `au_front_gp2()`, PWM sur GP2 (683). Validés contre gpasm et gpsim.
- Le simulateur PIC lit 0 sur une broche restée analogique (comme le vrai PIC).
- Designer d'écran tactile (`designer_ecran.py`) : rendu par le simulateur LVGL de F6.

## ✨ Nouveautés v9 : PIC complet

- Backend PIC16 réécrit : calculs, comparaisons, `si`/`tantque`/`pour`, fonctions à paramètres, `attendre()` exact au cycle près, toutes les broches (`RA0`…`RE2`), UART, ADC, EEPROM, PWM, interruptions `au_minuterie` / `au_front_rb0`, pile de 8 niveaux vérifiée.
- Assembleur intégré (`backends/assembleur_pic16.py`) : .asm → .hex sans MPASM ni gputils, image mémoire identique à gpasm.
- Simulateur PIC intégré (`backends/simulateur_pic16.py`, F6) : validé contre gpsim.
- F9 : flashage PICkit 3 via MPLAB X IPE ≤ 6.20, erreurs traduites en diagnostics.

**Langage de programmation en français, multi-cibles, pour tous.**

Français'Script est un langage de programmation qui utilise des mots-clés français.
Il compile vers plusieurs cibles :

- 🖥️ **PC** (Python 3 + Tkinter) — pour des applications de bureau
- 📡 **ESP32** (MicroPython + LVGL) — pour l'IoT et l'électronique connectée
- 🔌 **PIC 16F/12F** (MPASM) — pour la microélectronique classique

---

## ✨ Nouveautés v8.1

Lancer l'IDE : `python3 -m fs_v8` (ou `FrancaisScript.exe` sous Windows,
voir `GUIDE_WINDOWS.md` : construction du .exe avec `construire_exe.bat`)

| Mode | Raccourci | Rôle |
|---|---|---|
| 📄 Éditeur | Ctrl+1 | Code avec coloration syntaxique |
| 🧱 Blocs | Ctrl+2 | Programmation par blocs façon Scratch (ESP32) |
| 🎨 Designer | Ctrl+3 | Fenêtres PC par glisser-déposer |
| ⚡ Câblage | Ctrl+4 | Schéma électrique déduit du code + nomenclature |

- **🚀 Nouveau projet (Ctrl+N)** : assistant en 3 étapes (famille → carte + modèle de départ → nom et dossier). Crée `<dossier>/<nom>/<nom>.fsp`.
- **Blocs et Designer n'écrasent jamais l'éditeur tout seuls** : bouton « 📥 Envoyer vers l'éditeur ». Le code importé devient un projet *non enregistré* (Ctrl+S demande un nom).
- **F9 sur PC** : le programme tourne dans un processus séparé, l'IDE reste utilisable. **Ctrl+F2** l'arrête.
- **Runtime fenêtre PC** : les programmes avec `creer_fenetre`, `creer_bouton`… s'exécutent vraiment (Tkinter).
- **Schéma de câblage** : brochages physiques DIP-18 / DIP-40 / DIP-8, ESP32 DevKit 30 broches, C3 SuperMini. Sortie → R + LED, entrée → bouton + pull-up 10 kΩ, ADC → potentiomètre. Exports PostScript, CSV (BOM), liste des connexions.
- **Vérifications de câblage** : GPIO34-39 en sortie, flash GPIO6-11, ADC2 + WiFi, GP3 entrée seule (PIC12), PIC sans ADC…
- Fichiers lus/écrits en **UTF-8** partout (accents corrects sous Windows).

Chaque module visuel se lance aussi seul :
`python3 -m fs_v8.vue_blocs`, `python3 -m fs_v8.designer_pc`,
`python3 -m fs_v8.vue_cablage mon_prog.fsp`, `python3 -m fs_v8.wizard_nouveau_projet`.

> **Convention des broches** : sur PIC16, `pin N` = **RBN** (PORTB) ;
> sur PIC12, `pin N` = **GPN** ; sur ESP32, `pin N` = **GPIO N**.

## ✨ Nouveautés v8

- 🎯 **Directive `#cible`** : un même compilateur, plusieurs cibles
- 🎯 **Directive `#horloge`** : configure la fréquence du microcontrôleur
- 🎯 **Architecture modulaire** : backends pluggables (facile d'en ajouter)
- 🎯 **Support des PIC** : PIC16F84A, 16F628A, 16F648A, 16F877A, 12F508, 12F675, 12F683
- 🎯 **Validation intelligente** : détecte les erreurs de cible avec suggestions
- 🎯 **Rapport de compilation** : ressources estimées (Flash, RAM), avertissements

---

## 📋 Structure du projet

```
fs_v8/
├── noyau/              Le cerveau du compilateur
│   ├── cible.py        Catalogue des cibles supportées
│   ├── lexer.py        Analyseur lexical (texte → jetons)
│   ├── parseur.py      Analyseur syntaxique (jetons → AST)
│   ├── arbre.py        Nœuds de l'AST
│   └── validation.py   Vérifie code ↔ cible
├── backends/           Les compilateurs vers code natif
│   ├── backend_base.py Interface commune
│   ├── backend_pc.py   → Python 3
│   ├── backend_esp32.py → MicroPython
│   └── backend_pic16.py → MPASM
├── exemples/           Exemples .fsp
│   ├── hello_pc.fsp
│   ├── calculatrice_pc.fsp
│   ├── clignotant_pic.fsp
│   └── capteur_esp32.fsp
├── tests/              Tests unitaires (34 tests)
│   └── test_tout.py
└── ide.py              Interface en ligne de commande
```

---

## 🚀 Utilisation

### Voir les cibles disponibles

```bash
python3 -m fs_v8.ide info
```

### Valider un programme

```bash
python3 -m fs_v8.ide valider mon_prog.fsp
```

### Compiler un programme

```bash
python3 -m fs_v8.ide compiler mon_prog.fsp
```

Cela produit :
- Un fichier `.py` pour la cible PC
- Un fichier `.py` MicroPython pour ESP32
- Un fichier `.asm` MPASM pour PIC

### Exécuter (PC seulement)

```bash
python3 -m fs_v8.ide exec mon_prog.fsp
```

---

## 📝 Syntaxe

### Directives

```
#cible PIC16F84A      # Choix de la cible
#horloge 4000000      # Fréquence (Hz), pour µC
```

### Constantes et variables

```
LED = 0
DELAI = 500
```

### Fonctions

```
fonction ma_fonction(param1, param2)
    afficher("hello")
    retourner param1 + param2
fin
```

### Fonctions spéciales

- `au_demarrage()` : appelée une fois au démarrage
- `au_toujours()` : appelée en boucle infinie
- `au_clic()`, `au_message_OSC()` : événements

### Structures de contrôle

```
si condition alors
    ...
sinon
    ...
fin

tantque condition faire
    ...
fin

pour i de 1 à 10 faire
    ...
fin

pour i de 0 à 100 pas 5 faire
    ...
fin
```

### Opérateurs

- Arithmétique : `+ - * / %`
- Comparaison : `== != < > <= >=`
- Logique : `et ou non`

### Types

- Nombres : `42`, `3.14`, `-5`
- Chaînes : `"Bonjour"`
- Booléens : `vrai`, `faux`
- Listes : `[1, 2, 3]` (PC et ESP32 seulement)

---

## 🎯 Fonctions natives par cible

### Base (toutes cibles)
- `afficher(x)` — imprime dans la console
- `attendre(ms)` — pause en millisecondes

### GPIO (µC)
- `configurer_pin(n, SORTIE|ENTREE)`
- `allumer_pin(n)`, `eteindre_pin(n)`, `basculer_pin(n)`
- `lire_pin(n)`

### ADC / PWM (µC compatibles)
- `lire_adc(n)`
- `configurer_pwm(n, freq)`, `regler_pwm(n, valeur)`

### Communication (µC)
- `UART_envoyer(x)`, `UART_lire()`
- `I2C_ecrire(...)`, `I2C_lire(...)`
- `SPI_transfert(...)`

### Mémoire (µC compatibles)
- `EEPROM_ecrire(adresse, valeur)`, `EEPROM_lire(adresse)`

### Sans-fil et spectacle (ESP32)
- `OSC_destination(ip, port)` puis `OSC_envoyer("/adresse", valeur…)` ; `OSC_recevoir(port)` renvoie `[adresse, valeurs…]` ou `[]`
- `WiFi_connecter(ssid, motdepasse)`
- `WiFi_adresse_ip()`
- `OSC_envoyer(chemin, valeur)`

### Interface graphique (PC : Tkinter, ESP32 : LVGL)
Sur PC (arguments positionnels ; x, y en pixels) :
- `creer_fenetre(titre, largeur, hauteur)`
- `creer_etiquette(texte, x, y)`
- `creer_bouton(texte, action, x, y)`
- `creer_champ_texte(defaut, x, y, largeur)`
- `creer_case_a_cocher(texte, coche, x, y)`
- `creer_slider(min, max, valeur, x, y, largeur)`
- `creer_liste_deroulante("A, B, C", x, y, largeur)`

---

## 🧪 Tests

```bash
python3 -m fs_v8.tests.test_tout -v
python3 -m fs_v8.tests.test_v81 -v
python3 -m fs_v8.tests.test_esp32 -v
python3 -m fs_v8.tests.test_ecran -v
python3 -m fs_v8.tests.test_pic16 -v
```

152 tests au total : `test_briques` (10 tests) ; `test_pico` (15 tests) ; `test_pic16` (45 tests) ; `test_ecran` (12 tests) exécute l'écran tactile dans un simulateur LVGL aussi strict que la carte ; `test_esp32` (12 tests) exécute réellement le MicroPython généré sur un faux matériel et rejoue le protocole raw REPL ; `test_v81` (18 tests) verrouille les bugs trouvés
pendant la v8.1 : code du Designer compilable, runtime fenêtre,
convention de broches, codes couleur, compilabilité de chaque modèle
de départ du wizard, compatibilité Windows (encodages, symboles).

`test_tout` (34 tests) couvre :
- Catalogue des cibles (6)
- Lexer (7)
- Parseur (6)
- Validation (4)
- Backend PC (3)
- Backend PIC16 (3)
- Backend ESP32 (3)
- Intégration (2)

---

## 🛠️ Prochaines étapes

### v8.2 (pistes)
- Designer : lire la valeur d'un widget (`lire_valeur(slider_1)`)
- Blocs : cible choisie depuis l'IDE (aujourd'hui ESP32-DevKit)
- Câblage : export PNG/PDF direct, brochage de la JC3248W535

### v9
- Backend PIC16 complet (types, listes, math)
- Flasheur PICkit 3 via `ipecmd.jar`
- Support des interruptions

### v10
- Backend PIC12 (baseline, très limité)
- Optimisation flash/RAM

### v11
- Généralisation ESP32 (DevKit, C3, Wing MA3)
- OSC natif pour spectacle vivant

---

## 💜 Auteur

Créé par Fabrice avec l'aide de Claude.
Inspiré par la volonté de rendre l'électronique accessible en français.

**Français'Script** — parce que "if" ne devrait pas être obligatoire.
