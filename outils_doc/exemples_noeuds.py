"""Fabrique les versions en nœuds des exemples (fichiers « …_noeuds.fsp »).

Chaque exemple en code qui peut se dessiner en nœuds a son jumeau :
  variateur_pic877a.fsp        → le programme écrit à la main
  variateur_pic877a_noeuds.fsp → le même montage, construit en nœuds
Usage : python outils_doc/exemples_noeuds.py
"""
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ICI))
from fs_v8.vue_noeuds import generer_fs, NOEUDS          # noqa: E402

EXEMPLES = ICI / "fs_v8" / "exemples"


def N(i, t, x, y, **p):
    d = NOEUDS[t]
    pp = {k: v for k, _, v, _ in d["params"]}
    pp.update(p)
    return {"id": i, "type": t, "x": x, "y": y, "params": pp}


def F(a, pa, b, pb):
    return {"de": a, "port_de": pa, "vers": b, "port_vers": pb}


X = [40, 270, 500, 730, 960]

# nom du jumeau : (carte, titre, explication, nœuds, fils)
EX = {
 # ── ESP32 ──────────────────────────────────────────────────────────
 "compteur_tm1637": ("ESP32-DevKit", "Compteur sur afficheur 4 chiffres",
     "Afficheur TM1637 : CLK broche 18, DIO broche 19, 5 V et GND.\n"
     "Le clignotant donne un top toutes les 200 ms ; le compteur les compte\n"
     "et l'afficheur montre le total.", [
     N(1, "clignotant", X[0], 60, periode="200"),
     N(2, "front", X[1], 60),
     N(3, "compteur", X[2], 60, objectif="9999"),
     N(4, "afficheur_4", X[3], 60, clk="18", dio="19")],
     [F(1, "etat", 2, "e"), F(2, "s", 3, "plus"), F(3, "valeur", 4, "e")]),
 "station_meteo_lcd": ("ESP32-DevKit", "Mesure affichée sur écran LCD",
     "Écran LCD I2C 16×2 (SDA 19, SCL 18, adresse 0x27).\n"
     "Potentiomètre sur la broche 34 : ligne 2, la mesure en %.", [
     N(1, "lcd", X[2], 20, ligne="1", colonne="1", texte="Français Script",
       adresse="0x27"),
     N(2, "entree_analogique", X[0], 170, broche="34"),
     N(3, "echelle", X[1], 170, de_min="0", de_max="4095", vers_min="0",
       vers_max="100"),
     N(4, "texte", X[2], 170, avant="", apres=" %"),
     N(5, "lcd", X[3], 170, ligne="2", colonne="1", texte="Potentio : ",
       adresse="0x27")],
     [F(2, "valeur", 3, "e"), F(3, "s", 4, "e"), F(4, "s", 5, "e")]),
 "capteur_esp32": ("ESP32-DevKit", "Potentiomètre envoyé en OSC (WiFi)",
     "Potentiomètre broche 36 → message OSC /capteur/lumiere de 0 à 1.\n"
     "LED broche 2 allumée. Mets ton réseau WiFi, son mot de passe et\n"
     "l'adresse IP de l'ordinateur qui reçoit (console lumière…).", [
     N(1, "valeur", X[0], 30, valeur="1"),
     N(2, "sortie", X[1], 30, broche="2"),
     N(3, "entree_analogique", X[0], 170, broche="36"),
     N(4, "echelle", X[1], 170, de_min="0", de_max="4095", vers_min="0",
       vers_max="1"),
     N(5, "osc", X[2], 170, adresse="/capteur/lumiere", ip="192.168.1.100",
       port="8000", reseau="MonReseau", mdp="MotDePasse")],
     [F(1, "valeur", 2, "e"), F(3, "valeur", 4, "e"), F(4, "s", 5, "e")]),
 "compteur_bouton_esp32": ("ESP32-DevKit", "Compteur à bouton et variateur",
     "Bouton broche 4 : compte (au 5e appui la LED broche 2 clignote).\n"
     "Bouton broche 15 : remise à zéro. Potentiomètre broche 34 : LED 5.", [
     N(1, "entree", X[0], 40, broche="4", appui="0"),
     N(2, "entree", X[0], 170, broche="15", appui="0"),
     N(3, "front", X[1], 40),
     N(4, "compteur", X[2], 60, objectif="5"),
     N(5, "clignotant", X[2], 230, periode="800"),
     N(6, "et", X[3], 150),
     N(7, "sortie", X[4], 150, broche="2"),
     N(8, "afficher", X[3], 30, texte="Appuis : "),
     N(9, "entree_analogique", X[0], 330, broche="34"),
     N(10, "echelle", X[1], 330, de_min="0", de_max="4095", vers_min="0",
       vers_max="100"),
     N(11, "sortie_pwm", X[2], 380, broche="5", frequence="1000")],
     [F(1, "etat", 3, "e"), F(3, "s", 4, "plus"), F(2, "etat", 4, "raz"),
      F(4, "valeur", 8, "e"), F(4, "atteint", 6, "a"), F(5, "etat", 6, "b"),
      F(6, "s", 7, "e"), F(9, "valeur", 10, "e"), F(10, "s", 11, "e")]),
 "servo_esp32": ("ESP32-DevKit", "Servomoteur piloté par un potentiomètre",
     "Servo : commande broche 13, + sur 5 V, − sur GND.\n"
     "Potentiomètre broche 34 : de 0 à 180°.", [
     N(1, "entree_analogique", X[0], 60, broche="34"),
     N(2, "echelle", X[1], 60, de_min="0", de_max="4095", vers_min="0",
       vers_max="180"),
     N(3, "servo", X[2], 80, broche="13")],
     [F(1, "valeur", 2, "e"), F(2, "s", 3, "e")]),
 # ── Pico ───────────────────────────────────────────────────────────
 "pico_variateur": ("RP2040-Pico", "Variateur de LED",
     "Potentiomètre sur GP26, LED + 330 Ω sur GP15.", [
     N(1, "entree_analogique", X[0], 60, broche="26"),
     N(2, "echelle", X[1], 60, de_min="0", de_max="4095", vers_min="0",
       vers_max="100"),
     N(3, "sortie_pwm", X[2], 80, broche="15", frequence="1000")],
     [F(1, "valeur", 2, "e"), F(2, "s", 3, "e")]),
 # ── micro:bit ──────────────────────────────────────────────────────
 "clignotant_microbit": ("microbit-v2", "LED clignotante",
     "LED + 330 Ω sur la broche 0 : elle change d'état toutes les 500 ms.", [
     N(1, "clignotant", X[0], 60, periode="1000"),
     N(2, "sortie", X[1], 60, broche="0")],
     [F(1, "etat", 2, "e")]),
 "humeur_microbit": ("microbit-v2", "Humeur : boutons et secousse",
     "Bouton A : content et une note · bouton B : triste ·\n"
     "secouée : surpris et une note · sinon : endormi.", [
     N(1, "bouton_ab", X[0], 30, bouton="A"),
     N(2, "bouton_ab", X[0], 170, bouton="B"),
     N(3, "geste", X[0], 310, geste="secouée"),
     N(4, "image", X[2], 20, image="content"),
     N(5, "note", X[2], 140, frequence="660", duree="150"),
     N(6, "image", X[2], 260, image="triste"),
     N(7, "image", X[2], 380, image="surpris"),
     N(8, "note", X[2], 500, frequence="880", duree="150"),
     N(9, "ou", X[1], 420),
     N(10, "ou", X[1], 540),
     N(11, "non", X[2], 620),
     N(12, "image", X[3], 620, image="endormi")],
     [F(1, "etat", 4, "e"), F(1, "etat", 5, "e"), F(2, "etat", 6, "e"),
      F(3, "etat", 7, "e"), F(3, "etat", 8, "e"),
      F(1, "etat", 9, "a"), F(2, "etat", 9, "b"), F(9, "s", 10, "a"),
      F(3, "etat", 10, "b"), F(10, "s", 11, "a"), F(11, "s", 12, "e")]),
 "niveau_microbit": ("microbit-v2", "Niveau à bulle",
     "Penche la carte : une flèche indique de quel côté elle penche ;\n"
     "à plat, elle sourit.", [
     N(1, "accelerometre", X[0], 100, axe="x"),
     N(2, "accelerometre", X[0], 380, axe="y"),
     N(3, "comparer", X[1], 20, op=">", seuil="200"),
     N(4, "comparer", X[1], 150, op="<", seuil="-200"),
     N(5, "comparer", X[1], 300, op=">", seuil="200"),
     N(6, "comparer", X[1], 430, op="<", seuil="-200"),
     N(7, "image", X[2], 20, image="fleche_droite"),
     N(8, "image", X[2], 150, image="fleche_gauche"),
     N(9, "image", X[2], 300, image="fleche_bas"),
     N(10, "image", X[2], 430, image="fleche_haut"),
     N(11, "ou", X[3], 90), N(12, "ou", X[3], 360), N(13, "ou", X[4], 220),
     N(14, "non", X[4], 360), N(15, "image", X[4], 470, image="content")],
     [F(1, "valeur", 3, "a"), F(1, "valeur", 4, "a"), F(2, "valeur", 5, "a"),
      F(2, "valeur", 6, "a"), F(3, "s", 7, "e"), F(4, "s", 8, "e"),
      F(5, "s", 9, "e"), F(6, "s", 10, "e"),
      F(3, "s", 11, "a"), F(4, "s", 11, "b"), F(5, "s", 12, "a"),
      F(6, "s", 12, "b"), F(11, "s", 13, "a"), F(12, "s", 13, "b"),
      F(13, "s", 14, "a"), F(14, "s", 15, "e")]),
 "de_microbit": ("microbit-v2", "Dé électronique",
     "Secoue la carte : un nombre de 1 à 6 s'affiche, avec un bip.", [
     N(1, "geste", X[0], 80, geste="secouée"),
     N(2, "hasard", X[1], 40, min="1", max="6"),
     N(3, "nombre_matrice", X[2], 50),
     N(4, "note", X[1], 200, frequence="660", duree="100")],
     [F(1, "etat", 2, "tirer"), F(2, "valeur", 3, "e"), F(1, "etat", 4, "e")]),
 # ── PIC ────────────────────────────────────────────────────────────
 "clignotant_pic": ("PIC16F84A", "Clignotant tant que le bouton est appuyé",
     "LED + 330 Ω sur RB0 (patte 6), bouton sur RB1 (patte 7).", [
     N(1, "entree", X[0], 40, broche="RB1", appui="1"),
     N(2, "clignotant", X[0], 190, periode="1000"),
     N(3, "et", X[1], 110),
     N(4, "sortie", X[2], 110, broche="RB0")],
     [F(1, "etat", 3, "a"), F(2, "etat", 3, "b"), F(3, "s", 4, "e")]),
 "variateur_pic877a": ("PIC16F877A", "Variateur et bouton marche / arrêt",
     "Potentiomètre sur AN0 (RA0) → luminosité de la LED PWM (RC2).\n"
     "Bouton sur RB1 (vers la masse) → allume / éteint la LED RD0.", [
     N(1, "entree_analogique", X[0], 40, broche="AN0"),
     N(2, "echelle", X[1], 40, de_min="0", de_max="255", vers_min="0",
       vers_max="100"),
     N(3, "sortie_pwm", X[2], 60, broche="RC2", frequence="1000"),
     N(4, "entree", X[0], 220, broche="RB1", appui="0"),
     N(5, "telerupteur", X[1], 220),
     N(6, "sortie", X[2], 220, broche="RD0")],
     [F(1, "valeur", 2, "e"), F(2, "s", 3, "e"), F(4, "etat", 5, "e"),
      F(5, "s", 6, "e")]),
 # ── PICAXE ─────────────────────────────────────────────────────────
 "picaxe_bouton_led_14m2": ("PICAXE-14M2", "Bouton et LED",
     "Bouton entre C.3 et +5 V (10 kΩ vers 0 V), LED + 330 Ω sur B.1.", [
     N(1, "entree", X[0], 60, broche="C.3", appui="1"),
     N(2, "sortie", X[1], 60, broche="B.1")],
     [F(1, "etat", 2, "e")]),
 "picaxe_clignotant_08m2": ("PICAXE-08M2", "Clignotant",
     "LED + 330 Ω sur C.1 (patte 6) : elle change d'état toutes les 500 ms.", [
     N(1, "clignotant", X[0], 60, periode="1000"),
     N(2, "sortie", X[1], 60, broche="C.1")],
     [F(1, "etat", 2, "e")]),
 "picaxe_veilleuse_08m2": ("PICAXE-08M2", "Veilleuse automatique",
     "Photorésistance sur C.4, LED + 330 Ω sur C.1 :\n"
     "la LED s'allume quand il fait sombre.", [
     N(1, "entree_analogique", X[0], 60, broche="C.4"),
     N(2, "comparer", X[1], 60, op="<", seuil="300"),
     N(3, "sortie", X[2], 60, broche="C.1")],
     [F(1, "valeur", 2, "a"), F(2, "s", 3, "e")]),
 "picaxe_potentiometre_14m2": ("PICAXE-14M2", "Lecture d'un potentiomètre",
     "Curseur du potentiomètre sur B.1 : la valeur s'affiche quand elle "
     "change.", [
     N(1, "entree_analogique", X[0], 60, broche="B.1"),
     N(2, "afficher", X[1], 60, texte="Potentiometre : ")],
     [F(1, "valeur", 2, "e")]),
 "picaxe_variateur_14m2": ("PICAXE-14M2", "Variateur automatique",
     "LED + 330 Ω sur C.2 : sa luminosité monte puis descend.", [
     N(1, "rampe", X[0], 60, min="0", max="100", duree="600"),
     N(2, "sortie_pwm", X[1], 60, broche="C.2", frequence="1000")],
     [F(1, "valeur", 2, "e")]),
 "picaxe_veilleuse_bouton_14m2": ("PICAXE-14M2",
     "Veilleuse : bouton ou obscurité",
     "Bouton C.3 : allume / éteint la LED B.1.\n"
     "Photorésistance sur B.2 : dans le noir, la LED s'allume 5 secondes.", [
     N(1, "entree", X[0], 40, broche="C.3", appui="1"),
     N(2, "telerupteur", X[1], 40),
     N(3, "entree_analogique", X[0], 190, broche="B.2"),
     N(4, "comparer", X[1], 190, op="<", seuil="300"),
     N(5, "minuterie", X[2], 190, duree="5000"),
     N(6, "ou", X[3], 110),
     N(7, "sortie", X[4], 110, broche="B.1")],
     [F(1, "etat", 2, "e"), F(2, "s", 6, "a"), F(3, "valeur", 4, "a"),
      F(4, "s", 5, "go"), F(5, "s", 6, "b"), F(6, "s", 7, "e")]),
 "picaxe_variateur_pot_14m2": ("PICAXE-14M2",
     "Variateur de LED au potentiomètre",
     "Potentiomètre sur B.2, LED + 330 Ω sur C.2.", [
     N(1, "entree_analogique", X[0], 60, broche="B.2"),
     N(2, "echelle", X[1], 60, de_min="0", de_max="1023", vers_min="0",
       vers_max="100"),
     N(3, "sortie_pwm", X[2], 80, broche="C.2", frequence="1000")],
     [F(1, "valeur", 2, "e"), F(2, "s", 3, "e")]),
 "esp32_liaison_pc": ("ESP32-DevKit", "Dialogue avec une appli du PC (câble USB)",
     "Potentiomètre sur la broche 34 : la carte envoie POT=… au PC.\n"
     "L'appli du PC envoie LED=1 ou LED=0 : la LED de la broche 2 suit.", [
     N(1, "entree_analogique", X[0], 40, broche="34"),
     N(2, "afficher", X[1], 40, texte="POT="),
     N(3, "valeur_cable", X[0], 200, nom="LED"),
     N(4, "sortie", X[1], 200, broche="2")],
     [F(1, "valeur", 2, "e"), F(3, "valeur", 4, "e")]),
 "picaxe_liaison_pc_14m2": ("PICAXE-14M2", "Dialogue avec une appli du PC (câble)",
     "Potentiomètre sur B.2 : la puce envoie POT=… (4800 bauds).\n"
     "L'appli du PC envoie LED=1 ou LED=0 (en majuscules) : la LED de B.1 suit.", [
     N(1, "entree_analogique", X[0], 40, broche="B.2"),
     N(2, "afficher", X[1], 40, texte="POT="),
     N(3, "valeur_cable", X[0], 200, nom="LED"),
     N(4, "sortie", X[1], 200, broche="B.1")],
     [F(1, "valeur", 2, "e"), F(3, "valeur", 4, "e")]),
 "picaxe_variateur_28x2": ("PICAXE-28X2", "Variateur et bouton marche / arrêt",
     "Potentiomètre sur A.0 → luminosité de la LED PWM (C.2).\n"
     "Bouton sur C.0 (+5 V, 10 kΩ vers 0 V) → allume / éteint la LED B.0.", [
     N(1, "entree_analogique", X[0], 40, broche="A.0"),
     N(2, "echelle", X[1], 40, de_min="0", de_max="1023", vers_min="0",
       vers_max="100"),
     N(3, "sortie_pwm", X[2], 60, broche="C.2", frequence="1000"),
     N(4, "entree", X[0], 220, broche="C.0", appui="1"),
     N(5, "telerupteur", X[1], 220),
     N(6, "sortie", X[2], 220, broche="B.0")],
     [F(1, "valeur", 2, "e"), F(2, "s", 3, "e"), F(4, "etat", 5, "e"),
      F(5, "s", 6, "e")]),
 "picaxe_chenillard_18m2": ("PICAXE-18M2", "Chenillard 4 LED",
     "4 LED (+ 330 Ω) sur B.0 à B.3 : la lumière va et vient.", [
     N(1, "sequenceur", X[0], 60, durees="150, 150, 150, 150", retour="oui"),
     N(2, "sortie", X[1], 20, broche="B.0"),
     N(3, "sortie", X[1], 130, broche="B.1"),
     N(4, "sortie", X[1], 240, broche="B.2"),
     N(5, "sortie", X[1], 350, broche="B.3")],
     [F(1, "s1", 2, "e"), F(1, "s2", 3, "e"), F(1, "s3", 4, "e"),
      F(1, "s4", 5, "e")]),
 "picaxe_feu_tricolore_18m2": ("PICAXE-18M2", "Feu tricolore",
     "Rouge sur B.0, orange sur B.1, vert sur B.2 (+ 330 Ω).\n"
     "Rouge 3 s, vert 3 s, orange 1 s.", [
     N(1, "sequenceur", X[0], 60, durees="3000, 3000, 1000", retour="non"),
     N(2, "sortie", X[1], 20, broche="B.0"),
     N(3, "sortie", X[1], 140, broche="B.2"),
     N(4, "sortie", X[1], 260, broche="B.1")],
     [F(1, "s1", 2, "e"), F(1, "s2", 3, "e"), F(1, "s3", 4, "e")]),
 # ── cartes Linux ───────────────────────────────────────────────────
 "linux_clignotant_raspberry": ("RaspberryPi-400", "LED clignotante",
     "LED + 330 Ω entre la broche 11 (GPIO17) et une masse (broche 9).", [
     N(1, "clignotant", X[0], 60, periode="1000"),
     N(2, "sortie", X[1], 60, broche="11")],
     [F(1, "etat", 2, "e")]),
 "linux_variateur_raspberry": ("RaspberryPi-400", "Variateur automatique",
     "LED broche 12 (GPIO18) : elle s'allume et s'éteint doucement.", [
     N(1, "rampe", X[0], 60, min="0", max="100", duree="840"),
     N(2, "sortie_pwm", X[1], 60, broche="12", frequence="200")],
     [F(1, "valeur", 2, "e")]),
 "linux_bouton_led_orangepi": ("OrangePi-One",
     "Bouton, LED et compteur d'appuis",
     "Bouton broche 13 (vers la masse), LED + 330 Ω broche 11.\n"
     "La LED s'allume pendant l'appui ; la console compte les appuis.", [
     N(1, "entree", X[0], 60, broche="13", appui="0"),
     N(2, "sortie", X[1], 30, broche="11"),
     N(3, "front", X[1], 160),
     N(4, "compteur", X[2], 160, objectif="100"),
     N(5, "afficher", X[3], 160, texte="Appui n° ")],
     [F(1, "etat", 2, "e"), F(1, "etat", 3, "e"), F(3, "s", 4, "plus"),
      F(4, "valeur", 5, "e")]),
 "linux_minuterie_escalier_raspberry": ("RaspberryPi-400",
     "Minuterie d'escalier",
     "Bouton broche 13 : allume la lumière (relais broche 11) 30 secondes.\n"
     "Les 5 dernières secondes, le voyant broche 12 clignote.", [
     N(1, "entree", X[0], 60, broche="13", appui="0"),
     N(2, "minuterie", X[1], 60, duree="30000"),
     N(3, "sortie", X[2], 40, broche="11"),
     N(4, "comparer", X[2], 170, op="<", seuil="5000"),
     N(5, "clignotant", X[2], 300, periode="500"),
     N(6, "et", X[3], 200),
     N(7, "et", X[4], 200),
     N(8, "sortie", X[4], 330, broche="12")],
     [F(1, "etat", 2, "go"), F(2, "s", 3, "e"), F(2, "reste", 4, "a"),
      F(4, "s", 6, "a"), F(2, "s", 6, "b"), F(6, "s", 7, "a"),
      F(5, "etat", 7, "b"), F(7, "s", 8, "e")]),
}


def fabriquer():
    for vieux in EXEMPLES.glob("noeuds_*.fsp"):     # anciens noms (11.1)
        vieux.unlink()
    for base, (cible, titre, expl, ns, fs) in EX.items():
        g = {"version": 1, "cadence": 20, "noeuds": ns, "fils": fs}
        code = generer_fs(g, cible)
        entete = [f"# {titre} — version en nœuds",
                  *("# " + l for l in expl.splitlines()),
                  f"# Le même exemple, écrit en code : {base}",
                  "# Affichage › Nœuds pour voir le schéma."]
        code = code.replace(
            "# Programme construit en mode Nœuds — Français'Script",
            "\n".join(entete), 1)
        (EXEMPLES / f"{base}_noeuds.fsp").write_text(code, encoding="utf-8")
        print(f"{base}_noeuds.fsp")


if __name__ == "__main__":
    fabriquer()
