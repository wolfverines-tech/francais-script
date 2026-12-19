# Français'Script — les réglages posés deviennent pilotables

Un ajout, aucun retrait. Tout ce que Français'Script faisait, il le fait
pareil.

## Ce qui change

Quand tu poses un **curseur** ou un **compteur** dans le Designer, tu lui
donnes déjà un nom, un minimum et un maximum. C'est exactement ce qu'il faut
pour qu'un bouton physique puisse le piloter.

L'appli compilée le dit maintenant au bornier d'Établi, et elle le dit toute
seule. Tu n'écris rien, tu ne coches rien : poser le curseur suffit.

Le nom de la variable devient le nom du réglage. `vitesse_moteur` s'affiche
« Vitesse moteur » sur l'écran du bornier.

## Ce qu'on y gagne

Pose un curseur `vitesse` de 0 à 240. Lance le programme (F9). Ouvre Établi,
va sur l'écran du bornier, clique « Apprendre », tourne un bouton de ton
pupitre, clique « Vitesse ».

Le bouton pilote le curseur, et l'action `au_changement_vitesse` part comme
si tu l'avais déplacé à la souris. Le jour où tu veux ce bouton sur une autre
appli, tu le réapprends en trois secondes, sans rien réécrire nulle part.

## Ce qui n'a pas changé

- **Sans Établi, rien ne change.** L'appli essaie de joindre le bornier cinq
  fois, puis cesse. Mesuré : 0,17 s de processeur en 22 secondes, rien
  d'affiché, aucune erreur.
- **Rien à installer.** Le code ajouté ne se sert que de la bibliothèque
  standard de Python — il parle le WebSocket à la main. L'appli reste un
  fichier unique, et le .exe se fabrique comme avant.
- Seuls le curseur et le compteur se déclarent. Un bouton, une liste ou une
  case n'ont pas de plage : un potentiomètre n'aurait rien à y faire.
- Les cibles ESP32, PIC, PICAXE, micro:bit et Linux ne sont pas touchées :
  c'est le backend PC seul qui a changé.

## Les fichiers

| Fichier | Ce qui s'y passe |
|---|---|
| `fs_v8/backends/runtime_bornier.py` | **nouveau** — tout le lien avec le bornier |
| `fs_v8/backends/backend_pc.py` | le curseur et le compteur se déclarent ; le runtime n'est ajouté que s'il y en a |
| `fs_v8/designer_fenetre.py` | une ligne : la vue du Designer repart à vide quand elle se refait |
| `fs_v8/tests/test_bornier.py` | **nouveau** — 10 tests sur le code produit |
| `essai-bornier.py` + `essai-bornier.js` | **nouveau** — la preuve, appli et bornier en marche |

## Vérifier

Les tests ordinaires, qui ne demandent rien d'autre :

```
python -m pytest fs_v8/tests/test_bornier.py
```

La preuve complète, qui demande Node et le bornier :

```
BORNIER=/chemin/vers/bornier.js python3 essai-bornier.py
```

Français'Script compile une appli « Variateur » à deux réglages, l'appli se
présente au bornier, et un bouton la pilote :

```
l'appli annonce : vitesse (0→240), consigne (5→30)
bouton appris sur « vitesse » (cc:1:21)
bouton appris sur « consigne » (cc:1:21)
l'appli a dit : vitesse=0  vitesse=240  consigne=5  consigne=30
```

La dernière ligne est celle qui compte : le même bouton pilote les deux
réglages, chacun dans sa plage à lui, et aucune ligne n'a été ajoutée entre
les deux.
