"""Fabrique les exemples du mode Nœuds (fichiers .fsp)."""
import sys
from pathlib import Path
ICI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ICI))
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

X = [40, 270, 500, 730, 960]
EX.update({
 "noeuds_clignotant_pic.fsp": ("PIC16F84A", "Clignotant tant que le bouton est appuyé", [
     N(1, "entree", X[0], 40, broche="RB1", appui="1"),
     N(2, "clignotant", X[0], 190, periode="1000"),
     N(3, "et", X[1], 110),
     N(4, "sortie", X[2], 110, broche="RB0")],
     [F(1, "etat", 3, "a"), F(2, "etat", 3, "b"), F(3, "s", 4, "e")]),
 "noeuds_variateur_pico.fsp": ("RP2040-Pico", "Variateur de LED", [
     N(1, "entree_analogique", X[0], 60, broche="26"),
     N(2, "echelle", X[1], 60, de_min="0", de_max="4095", vers_min="0", vers_max="100"),
     N(3, "sortie_pwm", X[2], 80, broche="15", frequence="1000")],
     [F(1, "valeur", 2, "e"), F(2, "s", 3, "e")]),
 "noeuds_compteur_tm1637_esp32.fsp": ("ESP32-DevKit", "Compteur sur afficheur 4 chiffres", [
     N(1, "entree", X[0], 40, broche="4", appui="0"),
     N(2, "entree", X[0], 200, broche="0", appui="0"),
     N(3, "front", X[1], 40),
     N(4, "compteur", X[2], 60, objectif="9999"),
     N(5, "afficheur_4", X[3], 60, clk="18", dio="19")],
     [F(1, "etat", 3, "e"), F(3, "s", 4, "plus"), F(2, "etat", 4, "raz"),
      F(4, "valeur", 5, "e")]),
 "noeuds_station_lcd_esp32.fsp": ("ESP32-DevKit", "Mesure affichée sur écran LCD", [
     N(1, "entree_analogique", X[0], 120, broche="34"),
     N(2, "echelle", X[1], 120, de_min="0", de_max="4095", vers_min="0", vers_max="100"),
     N(3, "lcd", X[2], 20, ligne="1", colonne="1", texte="Station meteo", adresse="0x27"),
     N(4, "texte", X[2], 170, avant="", apres=" %"),
     N(5, "lcd", X[3], 170, ligne="2", colonne="1", texte="Mesure : ", adresse="0x27"),
     N(6, "comparer", X[2], 330, op=">", seuil="80"),
     N(7, "sortie", X[3], 330, broche="2")],
     [F(1, "valeur", 2, "e"), F(2, "s", 4, "e"), F(4, "s", 5, "e"),
      F(2, "s", 6, "a"), F(6, "s", 7, "e")]),
 "noeuds_servo_esp32.fsp": ("ESP32-DevKit", "Servomoteur piloté par un potentiomètre", [
     N(1, "entree_analogique", X[0], 60, broche="34"),
     N(2, "echelle", X[1], 60, de_min="0", de_max="4095", vers_min="0", vers_max="180"),
     N(3, "servo", X[2], 80, broche="13")],
     [F(1, "valeur", 2, "e"), F(2, "s", 3, "e")]),
 "noeuds_osc_esp32.fsp": ("ESP32-DevKit", "Potentiomètre vers une console lumière (OSC)", [
     N(1, "entree_analogique", X[0], 60, broche="36"),
     N(2, "echelle", X[1], 60, de_min="0", de_max="4095", vers_min="0", vers_max="100"),
     N(3, "osc", X[2], 60, adresse="/capteur/lumiere", ip="192.168.1.100", port="8000",
       reseau="MonReseau", mdp="MotDePasse")],
     [F(1, "valeur", 2, "e"), F(2, "s", 3, "e")]),
 "noeuds_humeur_microbit.fsp": ("microbit-v2", "Humeur : boutons et secousse", [
     N(1, "bouton_ab", X[0], 30, bouton="A"),
     N(2, "bouton_ab", X[0], 160, bouton="B"),
     N(3, "geste", X[0], 290, geste="secouée"),
     N(4, "image", X[1], 30, image="content"),
     N(5, "image", X[1], 160, image="triste"),
     N(6, "image", X[1], 290, image="surpris"),
     N(7, "note", X[1], 420, frequence="880", duree="150")],
     [F(1, "etat", 4, "e"), F(2, "etat", 5, "e"), F(3, "etat", 6, "e"), F(3, "etat", 7, "e")]),
 "noeuds_de_microbit.fsp": ("microbit-v2", "Dé électronique : secoue la carte", [
     N(1, "geste", X[0], 80, geste="secouée"),
     N(2, "hasard", X[1], 40, min="1", max="6"),
     N(3, "nombre_matrice", X[2], 50),
     N(4, "note", X[1], 200, frequence="660", duree="100")],
     [F(1, "etat", 2, "tirer"), F(2, "valeur", 3, "e"), F(1, "etat", 4, "e")]),
 "noeuds_niveau_microbit.fsp": ("microbit-v2", "Niveau à bulle", [
     N(1, "accelerometre", X[0], 120, axe="x"),
     N(2, "comparer", X[1], 40, op=">", seuil="200"),
     N(3, "comparer", X[1], 220, op="<", seuil="-200"),
     N(4, "image", X[2], 40, image="fleche_droite"),
     N(5, "image", X[2], 220, image="fleche_gauche")],
     [F(1, "valeur", 2, "a"), F(1, "valeur", 3, "a"), F(2, "s", 4, "e"), F(3, "s", 5, "e")]),
 "noeuds_variateur_picaxe.fsp": ("PICAXE-14M2", "Variateur de LED au potentiomètre", [
     N(1, "entree_analogique", X[0], 60, broche="B.2"),
     N(2, "echelle", X[1], 60, de_min="0", de_max="255", vers_min="0", vers_max="100"),
     N(3, "sortie_pwm", X[2], 80, broche="C.2", frequence="1000")],
     [F(1, "valeur", 2, "e"), F(2, "s", 3, "e")]),
 "noeuds_bouton_led_orangepi.fsp": ("OrangePi-One", "Bouton, LED et compteur d'appuis", [
     N(1, "entree", X[0], 60, broche="13", appui="0"),
     N(2, "sortie", X[1], 30, broche="11"),
     N(3, "front", X[1], 160),
     N(4, "compteur", X[2], 160, objectif="100"),
     N(5, "afficher", X[3], 160, texte="Appui n° ")],
     [F(1, "etat", 2, "e"), F(1, "etat", 3, "e"), F(3, "s", 4, "plus"), F(4, "valeur", 5, "e")]),
})
ENTETES.update({
 "noeuds_clignotant_pic.fsp": "# LED + 330 Ω sur RB0 (patte 6), bouton sur RB1 (patte 7) avec 10 kΩ vers 0 V\n# Tant que le bouton est appuyé, la LED clignote (1 seconde)",
 "noeuds_variateur_pico.fsp": "# Potentiomètre sur GP26, LED + 330 Ω sur GP15 :\n# le potentiomètre règle la luminosité",
 "noeuds_compteur_tm1637_esp32.fsp": "# Afficheur TM1637 : CLK broche 18, DIO broche 19, 5 V et GND\n# Bouton broche 4 : compte · bouton BOOT (0) : remise à zéro",
 "noeuds_station_lcd_esp32.fsp": "# Écran LCD I2C 16×2 (SDA 21, SCL 22, adresse 0x27), potentiomètre broche 34\n# Ligne 1 : un titre · ligne 2 : la mesure en % · LED broche 2 au-delà de 80 %",
 "noeuds_servo_esp32.fsp": "# Servo : commande broche 13, + sur 5 V, - sur GND · potentiomètre broche 34\n# Tourner le potentiomètre fait tourner le servo de 0 à 180°",
 "noeuds_osc_esp32.fsp": "# Potentiomètre broche 36 → message OSC /capteur/lumiere de 0 à 100\n# Mets ton réseau WiFi, son mot de passe et l'adresse IP de l'ordinateur",
 "noeuds_humeur_microbit.fsp": "# Bouton A : content · bouton B : triste · secouée : surprise et une note",
 "noeuds_de_microbit.fsp": "# Secoue la carte : un nombre de 1 à 6 s'affiche, avec un petit bip",
 "noeuds_niveau_microbit.fsp": "# Penche la carte : une flèche indique de quel côté elle penche",
 "noeuds_variateur_picaxe.fsp": "# Potentiomètre sur B.2, LED + 330 Ω sur C.2 : le potentiomètre règle la luminosité",
 "noeuds_bouton_led_orangepi.fsp": "# Bouton broche 13 (vers la masse), LED + 330 Ω broche 11\n# La LED s'allume pendant l'appui ; la console compte les appuis",
})

for nom, (cible, titre, ns, fs) in EX.items():
    g = {"version": 1, "cadence": 20, "noeuds": ns, "fils": fs}
    code = generer_fs(g, cible)
    code = code.replace("# Programme construit en mode Nœuds — Français'Script",
                        f"# {titre} — exemple du mode Nœuds\n{ENTETES[nom]}", 1)
    open(ICI / "fs_v8" / "exemples" / nom, "w", encoding="utf-8").write(code)
    print(nom)
