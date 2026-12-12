# Français'Script 11

Langage de programmation en français, avec son atelier (IDE). Il permet d'écrire, simuler et envoyer des programmes vers :

- le PC ;
- l'ESP32 ;
- le Raspberry Pi Pico ;
- le micro:bit ;
- les PIC ;
- les PICAXE ;
- les cartes Linux à connecteur 40 broches (Raspberry Pi, Orange Pi).

## Récupérer le programme prêt à l'emploi

1. Sur cette page GitHub, clique à droite sur **Releases**.
2. Prends la plus récente :
   - **FrancaisScript_11.2.1_portable.exe** : un seul fichier, à poser où tu veux (clé USB, bureau…) ;
   - ou **FrancaisScript_11.2.1_Windows_dossier.zip** : la version dossier, à décompresser. Elle démarre plus vite.

## Comment le .exe est fabriqué

À chaque envoi de modifications, GitHub fabrique le programme tout seul sur un PC Windows (onglet **Actions**). Une fabrication dure environ 5 minutes ; une coche verte veut dire « réussi ». Le résultat apparaît ensuite dans **Releases**.

## Contenu

| Élément | Rôle |
|---|---|
| `fs_v8/` | le logiciel (langage, compilateurs, simulateurs, interface) |
| `fs_v8/exemples/` | les programmes d'exemple |
| `fs_v8/ressources/` | icône, mode d'emploi et livre d'apprentissage (PDF) |
| `FrancaisScript.spec` | la recette de fabrication du .exe |
| `CARNET_DE_BORD_v11.md` | ce qui a changé dans la version 11 (atelier simplifié, pas à pas) |
| `CARNET_DE_BORD_v10.md` | ce qui a changé dans les versions 10 et 10.1 (PICAXE, cartes Linux, Nœuds) |
| `GUIDE_WINDOWS.md` | installation et fabrication à la main sous Windows |
