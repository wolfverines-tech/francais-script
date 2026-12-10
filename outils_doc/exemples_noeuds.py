"""Fabrique les exemples du mode Nœuds (fichiers .fsp)."""
import sys
sys.path.insert(0, "/home/claude/fs10")
from fs_v8.vue_noeuds import generer_fs, NOEUDS

def N(i, t, x, y, **p):
    d = NOEUDS[t]; pp = {k: v for k, _, v, _ in d["params"]}; pp.update(p)
    return {"id": i, "type": t, "x": x, "y": y, "params": pp}
def F(a, pa, b, pb): return {"de": a, "port_de": pa, "vers": b, "port_vers": pb}

EX = {
 "noeuds_compteur_esp32.fsp": ("ESP32-DevKit", "Compteur à bouton et variateur", [
     N(1, "entree", 40, 40, broche="4", appui="0"),
     N(2, "entree", 40, 170, broche="0", appui="0"),
     N(3, "front", 260, 40),
     N(4, "compteur", 470, 60, objectif="5"),
     N(5, "clignotant", 470, 230, periode="400"),
     N(6, "et", 700, 150),
     N(7, "sortie", 920, 150, broche="2"),
     N(8, "afficher", 700, 30, texte="Appuis : "),
     N(9, "entree_analogique", 40, 330, broche="34"),
     N(10, "echelle", 260, 330, de_min="0", de_max="4095", vers_min="0", vers_max="100"),
     N(11, "sortie_pwm", 470, 360, broche="5", frequence="1000")],
     [F(1, "etat", 3, "e"), F(3, "s", 4, "plus"), F(2, "etat", 4, "raz"), F(4, "valeur", 8, "e"),
      F(4, "atteint", 6, "a"), F(5, "etat", 6, "b"), F(6, "s", 7, "e"),
      F(9, "valeur", 10, "e"), F(10, "s", 11, "e")]),
 "noeuds_veilleuse_picaxe.fsp": ("PICAXE-14M2", "Veilleuse : bouton ou obscurité", [
     N(1, "entree", 40, 40, broche="C.3", appui="1"),
     N(2, "telerupteur", 260, 40),
     N(3, "entree_analogique", 40, 190, broche="B.2"),
     N(4, "comparer", 260, 190, op="<", seuil="300"),
     N(5, "minuterie", 470, 190, duree="5000"),
     N(6, "ou", 690, 110),
     N(7, "sortie", 900, 110, broche="B.1")],
     [F(1, "etat", 2, "e"), F(2, "s", 6, "a"), F(3, "valeur", 4, "a"), F(4, "s", 5, "go"),
      F(5, "s", 6, "b"), F(6, "s", 7, "e")]),
 "noeuds_minuterie_escalier_raspberry.fsp": ("RaspberryPi-400", "Minuterie d'escalier", [
     N(1, "entree", 40, 60, broche="13", appui="0"),
     N(2, "minuterie", 260, 60, duree="30000"),
     N(3, "sortie", 480, 40, broche="11"),
     N(4, "comparer", 480, 170, op="<", seuil="5000"),
     N(5, "clignotant", 480, 300, periode="500"),
     N(6, "et", 700, 200),
     N(7, "et", 900, 200),
     N(8, "sortie", 1110, 200, broche="12")],
     [F(1, "etat", 2, "go"), F(2, "s", 3, "e"), F(2, "reste", 4, "a"), F(4, "s", 6, "a"),
      F(2, "s", 6, "b"), F(6, "s", 7, "a"), F(5, "etat", 7, "b"), F(7, "s", 8, "e")]),
}
ENTETES = {
 "noeuds_compteur_esp32.fsp": "# Bouton broche 4 : compte (5 appuis = la LED 2 clignote)\n# Bouton BOOT (broche 0) : remise à zéro\n# Potentiomètre broche 34 : luminosité de la LED broche 5",
 "noeuds_veilleuse_picaxe.fsp": "# Bouton C.3 (10 kΩ vers 0V) : allume / éteint la LED B.1\n# Photorésistance sur B.2 : dans le noir, la LED s'allume 5 secondes",
 "noeuds_minuterie_escalier_raspberry.fsp": "# Bouton broche 13 : allume la lumière (relais broche 11) 30 secondes\n# Les 5 dernières secondes, le voyant broche 12 clignote pour prévenir",
}
for nom, (cible, titre, ns, fs) in EX.items():
    g = {"version": 1, "cadence": 20, "noeuds": ns, "fils": fs}
    code = generer_fs(g, cible)
    code = code.replace("# Programme construit en mode Nœuds — Français'Script",
                        f"# {titre} — exemple du mode Nœuds\n{ENTETES[nom]}", 1)
    open(f"/home/claude/fs10/fs_v8/exemples/{nom}", "w", encoding="utf-8").write(code)
    print(nom)
