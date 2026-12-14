"""
Français'Script 10 — Mode « Nœuds »
===================================

Le programme se construit en reliant des nœuds par des fils : chaque nœud
reçoit des valeurs à gauche et en renvoie à droite (entrées de la carte,
logique ET / OU, compteur, minuterie, mise à l'échelle, sorties…).

Le schéma est traduit en Français'Script ordinaire : Vérifier, Simuler,
Montage, Câblage et l'envoi à la carte fonctionnent donc sans changement,
sur toutes les cartes. Le schéma est rangé à la fin du programme, dans une
ligne de commentaire « # @noeuds … », pour être retrouvé à l'ouverture.

Fonctionnement : le programme tourne en boucle ; à chaque tour (la
« cadence », 20 ms par défaut) tous les nœuds sont calculés dans l'ordre
des fils, des entrées vers les sorties.
"""
from __future__ import annotations

import json
import functools
import re
import tkinter as tk
from tkinter import ttk

from . import echelle

# ─────────────────────────────────────────────────────────────────────
# Catalogue des nœuds
# ─────────────────────────────────────────────────────────────────────
# entrees / sorties : [(nom, libellé)]
# params : [(nom, libellé, défaut, choix ou None)]
# besoin : fonctions natives nécessaires sur la carte

CATEGORIES = [
    ("entrees", "Entrées", "#3b82f6"),
    ("logique", "Logique", "#a855f7"),
    ("calcul", "Calcul", "#14b8a6"),
    ("temps", "Mémoire et temps", "#f59e0b"),
    ("sorties", "Sorties", "#ef4444"),
    ("composants", "Afficheurs, sons, réseau", "#ec4899"),
]

IMAGES_MICROBIT = ["coeur", "coeur_petit", "content", "triste", "surpris",
                   "endormi", "confus", "oui", "non", "fleche_haut",
                   "fleche_bas", "fleche_gauche", "fleche_droite", "maison",
                   "canard", "tortue", "papillon", "musique", "diamant",
                   "carre", "triangle", "cible"]
GESTES = {"secouée": "shake", "penchée en haut": "up",
          "penchée en bas": "down", "penchée à gauche": "left",
          "penchée à droite": "right", "face en haut": "face up",
          "face en bas": "face down", "en chute": "freefall"}

OPS_COMPARER = [">", ">=", "<", "<=", "==", "!="]
OPS_CALCUL = ["+", "-", "×", "÷", "plus petit", "plus grand"]

NOEUDS = {
    # ── entrées ──
    "entree": dict(cat="entrees", titre="Entrée",
                   aide="Lit une broche : 1 quand le bouton est appuyé.",
                   sorties=[("etat", "État")],
                   params=[("broche", "Broche", "4", None),
                           ("appui", "Appuyé quand la broche vaut", "0",
                            ["0", "1"])],
                   besoin=["lire_pin"]),
    "entree_analogique": dict(cat="entrees", titre="Entrée analogique",
                              aide="Lit une tension (potentiomètre, capteur).",
                              sorties=[("valeur", "Valeur")],
                              params=[("broche", "Broche", "34", None)],
                              besoin=["lire_adc"]),
    "valeur_cable": dict(cat="entrees", titre="Valeur reçue (câble)",
                         aide="Dernière valeur envoyée par l'appli du PC "
                              "par le câble USB, pour ce nom (ligne "
                              "« LED=1 »). 0 tant que rien n'est arrivé.",
                         sorties=[("valeur", "Valeur")],
                         params=[("nom", "Nom", "LED", None)],
                         besoin=["recevoir_valeur"]),
    "valeur": dict(cat="entrees", titre="Valeur fixe",
                   aide="Un nombre qui ne change pas.",
                   sorties=[("valeur", "Valeur")],
                   params=[("valeur", "Valeur", "100", None)]),
    "clignotant": dict(cat="entrees", titre="Clignotant",
                       aide="Passe de 0 à 1 et de 1 à 0 régulièrement.",
                       sorties=[("etat", "État")],
                       params=[("periode", "Période complète (ms)", "1000",
                                None)]),
    # ── logique ──
    "et": dict(cat="logique", titre="ET", aide="1 si A et B valent 1.",
               entrees=[("a", "A"), ("b", "B")], sorties=[("s", "Sortie")]),
    "ou": dict(cat="logique", titre="OU", aide="1 si A ou B vaut 1.",
               entrees=[("a", "A"), ("b", "B")], sorties=[("s", "Sortie")]),
    "non": dict(cat="logique", titre="NON", aide="Inverse : 1 devient 0.",
                entrees=[("a", "Entrée")], sorties=[("s", "Sortie")]),
    "comparer": dict(cat="logique", titre="Comparer",
                     aide="1 si la comparaison est vraie. Sans fil sur B, "
                          "on compare au seuil.",
                     entrees=[("a", "A"), ("b", "B")],
                     sorties=[("s", "Vrai")],
                     params=[("op", "Comparaison", ">", OPS_COMPARER),
                             ("seuil", "Seuil (si B n'est pas relié)", "500",
                              None)]),
    # ── calcul ──
    "operation": dict(cat="calcul", titre="Opération",
                      aide="Calcule A + B, A − B… Sans fil sur B, B est la "
                           "valeur réglée.",
                      entrees=[("a", "A"), ("b", "B")],
                      sorties=[("s", "Résultat")],
                      params=[("op", "Opération", "+", OPS_CALCUL),
                              ("b", "Valeur de B (si pas de fil)", "1",
                               None)]),
    "echelle": dict(cat="calcul", titre="Mise à l'échelle",
                    aide="Transforme une plage en une autre, par exemple "
                         "0…4095 en 0…100 %.",
                    entrees=[("e", "Entrée")], sorties=[("s", "Sortie")],
                    params=[("de_min", "Entrée de", "0", None),
                            ("de_max", "Entrée à", "4095", None),
                            ("vers_min", "Sortie de", "0", None),
                            ("vers_max", "Sortie à", "100", None)]),
    # ── mémoire et temps ──
    "front": dict(cat="temps", titre="Front montant",
                  aide="Donne une impulsion d'un tour quand l'entrée passe "
                       "de 0 à 1.",
                  entrees=[("e", "Entrée")], sorties=[("s", "Impulsion")]),
    "compteur": dict(cat="temps", titre="Compteur",
                     aide="Compte les passages à 1. « Atteint » vaut 1 "
                          "à partir de l'objectif.",
                     entrees=[("plus", "Compter"), ("moins", "Décompter"),
                              ("raz", "Remise à 0")],
                     sorties=[("valeur", "Valeur"), ("atteint", "Atteint")],
                     params=[("objectif", "Objectif", "10", None)]),
    "minuterie": dict(cat="temps", titre="Minuterie",
                      aide="Reste à 1 pendant la durée, après chaque "
                           "déclenchement.",
                      entrees=[("go", "Déclencher"), ("stop", "Arrêter")],
                      sorties=[("s", "Sortie"), ("reste", "Reste (ms)")],
                      params=[("duree", "Durée (ms)", "2000", None)]),
    "retard": dict(cat="temps", titre="Retard",
                   aide="Passe à 1 quand l'entrée est à 1 depuis la durée "
                        "(temporisation).",
                   entrees=[("e", "Entrée")], sorties=[("s", "Sortie")],
                   params=[("duree", "Durée (ms)", "1000", None)]),
    "telerupteur": dict(cat="temps", titre="Télérupteur",
                        aide="Chaque appui inverse la sortie : un appui "
                             "allume, l'appui suivant éteint.",
                        entrees=[("e", "Entrée")], sorties=[("s", "Sortie")]),
    "memoire": dict(cat="temps", titre="Mémoire",
                    aide="« Mettre à 1 » allume et garde ; « Remettre à 0 » "
                         "éteint (prioritaire).",
                    entrees=[("set", "Mettre à 1"), ("reset", "Remettre à 0")],
                    sorties=[("s", "Sortie")]),
    # ── sorties ──
    "sortie": dict(cat="sorties", titre="Sortie",
                   aide="Allume la broche quand l'entrée vaut 1.",
                   entrees=[("e", "Entrée")],
                   params=[("broche", "Broche", "2", None)],
                   besoin=["allumer_pin"]),
    "sortie_pwm": dict(cat="sorties", titre="Sortie variable (PWM)",
                       aide="Puissance de 0 à 100 % (LED, moteur).",
                       entrees=[("e", "Pourcentage")],
                       params=[("broche", "Broche", "2", None),
                               ("frequence", "Fréquence (Hz)", "1000", None)],
                       besoin=["regler_pwm"]),
    "afficher": dict(cat="sorties", titre="Afficher",
                     aide="Écrit la valeur dans la console quand elle change.",
                     entrees=[("e", "Valeur")],
                     params=[("texte", "Texte devant", "Valeur : ", None)],
                     besoin=["afficher", "texte"]),
    "servo": dict(cat="sorties", titre="Servomoteur",
                  aide="Tourne le servo à l'angle donné (0 à 180°). "
                       "Fil de commande sur la broche, + sur 5 V.",
                  entrees=[("e", "Angle (°)")],
                  params=[("broche", "Broche", "13", None)],
                  besoin=["regler_pwm", "racine"]),
    # ── entrées des cartes ──
    "bouton_ab": dict(cat="entrees", titre="Bouton A / B",
                      aide="Bouton A ou B du micro:bit : 1 quand il est "
                           "appuyé.",
                      sorties=[("etat", "Appuyé")],
                      params=[("bouton", "Bouton", "A", ["A", "B"])],
                      besoin=["bouton_appuye"]),
    "accelerometre": dict(cat="entrees", titre="Accéléromètre",
                          aide="Inclinaison de la carte sur un axe, "
                               "d'environ −1024 à +1024 (0 = à plat).",
                          sorties=[("valeur", "Valeur")],
                          params=[("axe", "Axe", "x", ["x", "y", "z"])],
                          besoin=["accelero_x"]),
    "geste": dict(cat="entrees", titre="Geste",
                  aide="1 quand la carte est secouée, penchée, retournée…",
                  sorties=[("etat", "Détecté")],
                  params=[("geste", "Geste", "secouée", list(GESTES))],
                  besoin=["geste"]),
    "temperature": dict(cat="entrees", titre="Température",
                        aide="Température de la carte en °C (capteur "
                             "intégré).",
                        sorties=[("valeur", "°C")],
                        besoin=["temperature"]),
    "rampe": dict(cat="temps", titre="Rampe",
                  aide="Monte doucement du minimum au maximum, puis "
                       "redescend, sans fin (variateur automatique).",
                  sorties=[("valeur", "Valeur")],
                  params=[("min", "Minimum", "0", None),
                          ("max", "Maximum", "100", None),
                          ("duree", "Durée d'une montée (ms)", "1000",
                           None)]),
    "sequenceur": dict(cat="temps", titre="Séquenceur",
                       aide="Allume ses sorties l'une après l'autre (feu "
                            "tricolore, chenillard). Une durée par étape, "
                            "séparées par des virgules : 3000, 3000, 1000.",
                       sorties=[(f"s{k}", f"Étape {k}") for k in range(1, 7)],
                       params=[("durees", "Durées des étapes (ms)",
                                "1000, 1000, 1000", None),
                               ("retour", "Aller-retour (chenillard)", "non",
                                ["non", "oui"])]),
    "hasard": dict(cat="calcul", titre="Hasard",
                   aide="Tire un nombre au hasard entre le minimum et le "
                        "maximum chaque fois que « Tirer » passe à 1, et le "
                        "garde.",
                   entrees=[("tirer", "Tirer")],
                   sorties=[("valeur", "Nombre")],
                   params=[("min", "Minimum", "1", None),
                           ("max", "Maximum", "6", None)],
                   besoin=["aleatoire"]),
    "texte": dict(cat="calcul", titre="Texte + nombre",
                  aide="Fabrique un texte : ce qui est devant, la valeur, "
                       "puis ce qui est derrière (ex. « 21 °C »).",
                  entrees=[("e", "Valeur")], sorties=[("s", "Texte")],
                  params=[("avant", "Devant", "", None),
                          ("apres", "Derrière", " %", None)],
                  besoin=["texte"]),
    # ── afficheurs, sons, réseau ──
    "afficheur_4": dict(cat="composants", titre="Afficheur 4 chiffres",
                        aide="Afficheur à 4 chiffres (module TM1637) : "
                             "montre la valeur quand elle change.",
                        entrees=[("e", "Nombre")],
                        params=[("clk", "Broche CLK", "18", None),
                                ("dio", "Broche DIO", "19", None)],
                        besoin=["creer_afficheur_tm1637"]),
    "lcd": dict(cat="composants", titre="Écran LCD 16×2",
                aide="Écran LCD I2C (adresse 0x27 le plus souvent). Écrit "
                     "le texte devant puis la valeur, quand elle change. "
                     "Sans fil, n'écrit que le texte.",
                entrees=[("e", "Valeur")],
                params=[("ligne", "Ligne", "1", ["1", "2"]),
                        ("colonne", "Colonne (1 à 16)", "1", None),
                        ("texte", "Texte devant", "Valeur : ", None),
                        ("adresse", "Adresse I2C", "0x27", None)],
                besoin=["creer_lcd_i2c"]),
    "image": dict(cat="composants", titre="Image (matrice)",
                  aide="Montre une image sur la matrice de LED quand "
                       "l'entrée passe à 1.",
                  entrees=[("e", "Montrer")],
                  params=[("image", "Image", "coeur", IMAGES_MICROBIT),
                          ("zero", "Quand l'entrée repasse à 0",
                           "garder l'image", ["garder l'image", "effacer"])],
                  besoin=["afficher_image"]),
    "nombre_matrice": dict(cat="composants", titre="Nombre (matrice)",
                           aide="Montre la valeur sur la matrice de LED "
                                "quand elle change.",
                           entrees=[("e", "Nombre")],
                           besoin=["afficher_image"]),
    "note": dict(cat="composants", titre="Note de musique",
                 aide="Joue une note quand l'entrée passe à 1 (haut-parleur "
                      "du micro:bit v2).",
                 entrees=[("e", "Jouer")],
                 params=[("frequence", "Fréquence (Hz)", "440", None),
                         ("duree", "Durée (ms)", "200", None)],
                 besoin=["jouer_note"]),
    "osc": dict(cat="composants", titre="Envoi OSC (WiFi)",
                aide="Se connecte au WiFi au démarrage, puis envoie la "
                     "valeur en OSC (console lumière, logiciel son…) quand "
                     "elle change.",
                entrees=[("e", "Valeur")],
                params=[("adresse", "Adresse OSC", "/capteur/1", None),
                        ("ip", "Ordinateur (IP)", "192.168.1.100", None),
                        ("port", "Port", "8000", None),
                        ("reseau", "Réseau WiFi", "MonReseau", None),
                        ("mdp", "Mot de passe WiFi", "MotDePasse", None)],
                besoin=["OSC_envoyer"]),
}

for d in NOEUDS.values():
    d.setdefault("entrees", [])
    d.setdefault("sorties", [])
    d.setdefault("params", [])
    d.setdefault("besoin", [])

COULEUR_CAT = {c: col for c, _, col in CATEGORIES}


def noeud_possible(type_, fonctions_carte) -> bool:
    return all(f in fonctions_carte for f in NOEUDS[type_]["besoin"])


# ─────────────────────────────────────────────────────────────────────
# Graphe → Français'Script
# ─────────────────────────────────────────────────────────────────────

class ErreurNoeuds(Exception):
    pass


def graphe_vide():
    return {"version": 1, "cadence": 20, "noeuds": [], "fils": []}


def _nombre(texte, nom, titre):
    t = str(texte).strip().replace(",", ".")
    try:
        v = float(t)
    except ValueError:
        raise ErreurNoeuds(f"« {titre} » : {nom} doit être un nombre "
                           f"(« {texte} »)")
    return int(v) if v.is_integer() else v


def _broche(texte):
    """Nombre, nom de broche PIC (RB1, GP2, AN0) tel quel, sinon entre
    guillemets ("B.1" PICAXE, "GPIO17" carte Linux)."""
    import re
    t = str(texte).strip()
    if t.lstrip("-").isdigit() or re.fullmatch(r"R[A-E][0-7]|GP[0-5]|AN\d{1,2}",
                                                 t.upper()):
        return t.upper() if not t.isdigit() else t
    return '"' + t.replace('"', "") + '"'


def ordre_calcul(graphe):
    """Ordre des nœuds, des entrées vers les sorties. Erreur si les fils
    forment une boucle."""
    ids = [n["id"] for n in graphe["noeuds"]]
    avant = {i: set() for i in ids}
    for f in graphe["fils"]:
        if f["de"] in avant and f["vers"] in avant:
            avant[f["vers"]].add(f["de"])
    ordre, faits = [], set()
    while len(ordre) < len(ids):
        prets = [i for i in ids if i not in faits and avant[i] <= faits]
        if not prets:
            raise ErreurNoeuds("Des fils forment une boucle : un nœud ne "
                               "peut pas dépendre de sa propre sortie. "
                               "Utilise une Mémoire ou un Compteur.")
        for i in prets:
            ordre.append(i)
            faits.add(i)
    return ordre


@functools.lru_cache(maxsize=256)
def _rapport_entier(r, sp, maxi):
    """Pour calculer x × sp / r (x de 0 à r) sans dépasser « maxi » sur les
    puces à petits nombres. Renvoie (k, p, q) : on calcule x / k × p / q,
    combinaison choisie pour l'erreur la plus faible sur toute la plage."""
    if r * sp <= maxi:
        return 1, sp, r
    essais = sorted(set([0, r] + [r * i // 64 for i in range(65)]))
    meilleur = None
    for k in range(1, min(r, 64) + 1):
        rk = r // k
        if rk == 0:
            break
        for p in range(1, 256):
            if rk * p > maxi:
                break
            q = max(1, round(rk * p / sp))
            if meilleur and abs(p / q / k - sp / r) * r > meilleur[0] + 1:
                continue
            err = max(abs((x // k) * p // q - x * sp / r) for x in essais)
            if meilleur is None or err < meilleur[0] - 1e-9:
                meilleur = (err, k, p, q)
        if meilleur and meilleur[0] < 0.6:
            break
    return meilleur[1:]


def generer_fs(graphe, cible_nom: str) -> str:
    """Traduit le schéma en programme Français'Script."""
    from .noyau.cible import obtenir_cible
    _c = obtenir_cible(cible_nom)
    bits = _c.capacites.entiers_bits if _c else 32
    maxi = (1 << bits) - 1 if bits < 32 else 1 << 62
    noeuds = {n["id"]: n for n in graphe["noeuds"]}
    entree_de = {}                       # (vers, port) → expression
    for f in graphe["fils"]:
        if f["de"] in noeuds and f["vers"] in noeuds:
            entree_de[(f["vers"], f["port_vers"])] = \
                f"n{f['de']}_{f['port_de']}"
    # les valeurs fixes sont écrites directement dans les calculs
    for f in graphe["fils"]:
        n = noeuds.get(f["de"])
        if n and n["type"] == "valeur":
            v = n.get("params", {}).get("valeur", "0")
            entree_de[(f["vers"], f["port_vers"])] = str(
                _nombre(v, "la valeur", "Valeur fixe"))
    P = int(graphe.get("cadence", 20)) or 20

    variables, debut, boucle, constantes = [], [], [], []
    ecrans = set()

    def broche(n):
        """Constante BROCHE_<id> = broche du nœud."""
        nom = f"BROCHE_{n['id']}"
        valeur = _broche(n.get("params", {}).get("broche", ""))
        if valeur.startswith("AN") and valeur[2:].isdigit():
            valeur = valeur[2:]          # lire_adc attend le n° de canal
        if valeur in ('""', ""):
            raise ErreurNoeuds(f"« {NOEUDS[n['type']]['titre']} » : indique "
                               "la broche")
        constantes.append(f"{nom} = {valeur}")
        return nom

    def broche_param(n, cle, suffixe):
        """Constante BROCHE_<id>_<suffixe> pour un nœud à plusieurs
        broches."""
        valeur = _broche(n.get("params", {}).get(cle, ""))
        if valeur in ('""', ""):
            raise ErreurNoeuds(f"« {NOEUDS[n['type']]['titre']} » : indique "
                               f"la broche {suffixe}")
        nom = f"BROCHE_{n['id']}_{suffixe}"
        constantes.append(f"{nom} = {valeur}")
        return nom

    def var(nom, valeur=0):
        variables.append(f"variable {nom} = {valeur}")
        return nom

    def tours(ms):
        """Durée en tours de boucle (les compteurs restent petits : ça
        tient même sur un octet de PIC)."""
        return max(1, round(ms / P))

    def entree(n, port, defaut="0"):
        return entree_de.get((n["id"], port), defaut)

    def si(condition, cible, ind="    "):
        return [f"{ind}si {condition} alors", f"{ind}    {cible} = 1",
                f"{ind}sinon", f"{ind}    {cible} = 0", f"{ind}fin"]

    for i in ordre_calcul(graphe):
        n = noeuds[i]
        t, p, d = n["type"], n.get("params", {}), NOEUDS[n["type"]]
        titre = d["titre"]

        def param(nom):
            return p.get(nom, next(x[2] for x in d["params"] if x[0] == nom))

        o = f"n{i}_"
        if t == "valeur":
            continue
        for s, _ in d["sorties"]:
            if (t == "minuterie" and s == "reste" or t == "sequenceur") \
                    and not any(f["de"] == i and f["port_de"] == s
                                for f in graphe["fils"]):
                continue
            var(o + s)
        boucle.append(f"    # {titre} (nœud {i})")
        if t == "entree":
            b = broche(n)
            debut.append(f"    configurer_pin({b}, ENTREE)")
            boucle += si(f"lire_pin({b}) == {param('appui')}", o + "etat")
        elif t == "entree_analogique":
            boucle.append(f"    {o}valeur = lire_adc({broche(n)})")
        elif t == "valeur_cable":
            nom_cable = re.sub(r"[^A-Za-z0-9_]", "", str(param("nom"))).upper() or "VALEUR"
            boucle.append(f'    {o}valeur = recevoir_valeur("{nom_cable}")')
        elif t == "clignotant":
            demi = tours(_nombre(param("periode"), "la période", titre) / 2)
            c = var(f"n{i}_c")
            boucle += [f"    {c} = {c} + 1",
                       f"    si {c} >= {demi} alors",
                       f"        {c} = 0",
                       f"        {o}etat = 1 - {o}etat",
                       "    fin"]
        elif t in ("et", "ou"):
            mot = "et" if t == "et" else "ou"
            boucle += si(f"{entree(n, 'a')} != 0 {mot} {entree(n, 'b')} != 0",
                         o + "s")
        elif t == "non":
            boucle += si(f"{entree(n, 'a')} == 0", o + "s")
        elif t == "comparer":
            b = entree_de.get((i, "b")) or str(_nombre(param("seuil"),
                                                      "le seuil", titre))
            boucle += si(f"{entree(n, 'a')} {param('op')} {b}", o + "s")
        elif t == "operation":
            a = entree(n, "a")
            b = entree_de.get((i, "b")) or str(_nombre(param("b"),
                                                      "la valeur de B", titre))
            op = param("op")
            if op in ("+", "-"):
                boucle.append(f"    {o}s = {a} {op} {b}")
            elif op == "×":
                boucle.append(f"    {o}s = {a} * {b}")
            elif op == "÷":
                boucle += [f"    si {b} != 0 alors", f"        {o}s = {a} / {b}",
                           "    fin"]
            else:
                comp = "<" if op == "plus petit" else ">"
                boucle += [f"    si {a} {comp} {b} alors", f"        {o}s = {a}",
                           "    sinon", f"        {o}s = {b}", "    fin"]
        elif t == "echelle":
            e = entree(n, "e")
            a = _nombre(param("de_min"), "« Entrée de »", titre)
            b = _nombre(param("de_max"), "« Entrée à »", titre)
            c = _nombre(param("vers_min"), "« Sortie de »", titre)
            dd = _nombre(param("vers_max"), "« Sortie à »", titre)
            if a == b:
                raise ErreurNoeuds(f"« {titre} » : l'entrée de et à doivent "
                                   "être différentes")
            x = var(f"n{i}_x")
            bas, haut = (a, b) if a < b else (b, a)
            boucle += [f"    {x} = {e}",
                       f"    si {x} < {bas} alors", f"        {x} = {bas}",
                       "    fin",
                       f"    si {x} > {haut} alors", f"        {x} = {haut}",
                       "    fin"]
            r, sp = abs(b - a), abs(dd - c)
            ecart = f"({x} - {a})" if a < b else f"({a} - {x})"
            k_, p_, q_ = _rapport_entier(r, sp, maxi)
            exact = (k_, p_, q_) == (1, sp, r)
            calc = ecart + (f" / {k_}" if k_ > 1 else "") + \
                (f" * {p_}" if p_ > 1 else "") + (f" / {q_}" if q_ > 1 else "")
            signe = "+" if dd >= c else "-"
            if exact:
                boucle.append(f"    {o}s = {c} {signe} {calc}")
            else:
                # l'approximation peut dépasser un peu : on borne l'écart
                boucle += [f"    {o}s = {calc}",
                           f"    si {o}s > {sp} alors", f"        {o}s = {sp}",
                           "    fin",
                           f"    {o}s = {c} {signe} {o}s"]
        elif t == "front":
            prec = var(f"n{i}_p")
            e = entree(n, "e")
            boucle += si(f"{e} != 0 et {prec} == 0", o + "s")
            boucle.append(f"    {prec} = {e}")
        elif t == "compteur":
            objectif = _nombre(param("objectif"), "l'objectif", titre)
            for port in ("plus", "moins"):
                if (i, port) in entree_de:
                    prec = var(f"n{i}_{port[0]}")
                    e = entree_de[(i, port)]
                    signe = "+" if port == "plus" else "-"
                    boucle += [f"    si {e} != 0 et {prec} == 0 alors"]
                    if signe == "-":
                        boucle += [f"        si {o}valeur > 0 alors",
                                   f"            {o}valeur = {o}valeur - 1",
                                   "        fin"]
                    else:
                        boucle += [f"        {o}valeur = {o}valeur + 1"]
                    boucle += ["    fin", f"    {prec} = {e}"]
            if (i, "raz") in entree_de:
                boucle += [f"    si {entree_de[(i, 'raz')]} != 0 alors",
                           f"        {o}valeur = 0", "    fin"]
            boucle += si(f"{o}valeur >= {objectif}", o + "atteint")
        elif t == "minuterie":
            duree = tours(_nombre(param("duree"), "la durée", titre))
            prec = var(f"n{i}_p")
            t_ = var(f"n{i}_t")
            go = entree(n, "go")
            boucle += [f"    si {t_} > 0 alors", f"        {t_} = {t_} - 1",
                       "    fin",
                       f"    si {go} != 0 et {prec} == 0 alors",
                       f"        {t_} = {duree}", "    fin",
                       f"    {prec} = {go}"]
            if (i, "stop") in entree_de:
                boucle += [f"    si {entree_de[(i, 'stop')]} != 0 alors",
                           f"        {t_} = 0", "    fin"]
            boucle += si(f"{t_} > 0", o + "s")
            if any(f["de"] == i and f["port_de"] == "reste"
                   for f in graphe["fils"]):
                boucle.append(f"    {o}reste = {t_} * {P}")
        elif t == "retard":
            duree = tours(_nombre(param("duree"), "la durée", titre))
            c = var(f"n{i}_c")
            boucle += [f"    si {entree(n, 'e')} != 0 alors",
                       f"        si {c} < {duree} alors",
                       f"            {c} = {c} + 1", "        fin",
                       "    sinon", f"        {c} = 0", "    fin"]
            boucle += si(f"{c} >= {duree}", o + "s")
        elif t == "telerupteur":
            prec = var(f"n{i}_p")
            e = entree(n, "e")
            boucle += [f"    si {e} != 0 et {prec} == 0 alors",
                       f"        {o}s = 1 - {o}s", "    fin",
                       f"    {prec} = {e}"]
        elif t == "memoire":
            boucle += [f"    si {entree(n, 'set')} != 0 alors",
                       f"        {o}s = 1", "    fin",
                       f"    si {entree(n, 'reset')} != 0 alors",
                       f"        {o}s = 0", "    fin"]
        elif t == "sortie":
            b = broche(n)
            debut.append(f"    configurer_pin({b}, SORTIE)")
            boucle += [f"    si {entree(n, 'e')} != 0 alors",
                       f"        allumer_pin({b})", "    sinon",
                       f"        eteindre_pin({b})", "    fin"]
        elif t == "sortie_pwm":
            b = broche(n)
            f_ = _nombre(param("frequence"), "la fréquence", titre)
            debut.append(f"    configurer_pwm({b}, {f_})")
            boucle.append(f"    regler_pwm({b}, {entree(n, 'e')})")
        elif t == "servo":
            b = broche(n)
            debut.append(f"    configurer_pwm({b}, 50)")
            boucle.append(f"    regler_pwm({b}, 2.5 + {entree(n, 'e')} * 10 / 180)")
        elif t == "bouton_ab":
            boucle += si(f"bouton_appuye(\"{param('bouton')}\")", o + "etat")
        elif t == "accelerometre":
            axe = param("axe") if param("axe") in ("x", "y", "z") else "x"
            boucle.append(f"    {o}valeur = accelero_{axe}()")
        elif t == "geste":
            g = GESTES.get(param("geste"), "shake")
            boucle += si(f"geste(\"{g}\")", o + "etat")
        elif t == "temperature":
            boucle.append(f"    {o}valeur = temperature()")
        elif t == "rampe":
            a = _nombre(param("min"), "le minimum", titre)
            b = _nombre(param("max"), "le maximum", titre)
            n = tours(_nombre(param("duree"), "la durée", titre))
            c = var(f"n{i}_c")
            boucle += [f"    {c} = {c} + 1",
                       f"    si {c} >= {2 * n} alors", f"        {c} = 0",
                       "    fin",
                       f"    si {c} <= {n} alors",
                       f"        {o}valeur = {a} + {c} * {b - a} / {n}",
                       "    sinon",
                       f"        {o}valeur = {a} + ({2 * n} - {c}) * {b - a}"
                       f" / {n}", "    fin"]
        elif t == "sequenceur":
            try:
                durees = [tours(_nombre(x, "une durée", titre))
                          for x in str(param("durees")).replace(";", ",")
                          .split(",") if x.strip()]
            except ErreurNoeuds:
                raise
            if not 2 <= len(durees) <= 6:
                raise ErreurNoeuds(f"« {titre} » : de 2 à 6 durées, "
                                   "séparées par des virgules")
            ordre = list(range(len(durees)))
            if param("retour") == "oui" and len(durees) > 2:
                ordre += list(range(len(durees) - 2, 0, -1))
            pos = var(f"n{i}_p")
            t_ = var(f"n{i}_t")
            boucle.append(f"    {t_} = {t_} + 1")
            for k, etape in enumerate(ordre):
                mot = "si" if k == 0 else "sinon si"
                boucle += [f"    {mot} {pos} == {k} alors",
                           f"        si {t_} >= {durees[etape]} alors",
                           f"            {t_} = 0",
                           f"            {pos} = {(k + 1) % len(ordre)}",
                           "        fin"]
            boucle.append("    fin")
            for j in range(6):
                if not any(f["de"] == i and f["port_de"] == f"s{j + 1}"
                           for f in graphe["fils"]):
                    continue
                places = [k for k, e in enumerate(ordre) if e == j]
                if not places:
                    boucle.append(f"    {o}s{j + 1} = 0")
                    continue
                cond = " ou ".join(f"{pos} == {k}" for k in places)
                boucle += si(cond, f"{o}s{j + 1}")
        elif t == "hasard":
            a = _nombre(param("min"), "le minimum", titre)
            b = _nombre(param("max"), "le maximum", titre)
            prec = var(f"n{i}_p")
            e = entree(n, "tirer")
            boucle += [f"    si {e} != 0 et {prec} == 0 alors",
                       f"        {o}valeur = aleatoire({a}, {b})", "    fin",
                       f"    {prec} = {e}"]
        elif t == "texte":
            av = str(param("avant")).replace('"', "'")
            ap = str(param("apres")).replace('"', "'")
            boucle.append(f"    {o}s = \"{av}\" + {entree(n, 'e')} + \"{ap}\"")
        elif t == "afficheur_4":
            clk = broche_param(n, "clk", "CLK")
            dio = broche_param(n, "dio", "DIO")
            aff = var(f"n{i}_aff")
            prec = var(f"n{i}_p")
            premier = var(f"n{i}_f", 1)
            debut.append(f"    {aff} = creer_afficheur_tm1637({clk}, {dio})")
            e = entree(n, "e")
            boucle += [f"    si {e} != {prec} ou {premier} == 1 alors",
                       f"        afficher_nombre({aff}, {e})",
                       f"        {prec} = {e}", f"        {premier} = 0",
                       "    fin"]
        elif t == "lcd":
            adr = str(param("adresse")).strip() or "0x27"
            if not (adr.lower().startswith("0x") or adr.isdigit()):
                raise ErreurNoeuds(f"« {titre} » : adresse I2C du type 0x27")
            # un seul écran par adresse I2C, partagé par les nœuds LCD
            ecran = "ecran_" + "".join(ch for ch in adr if ch.isalnum())
            nouveau = ecran not in ecrans
            if nouveau:
                ecrans.add(ecran)
                var(ecran)
            ligne = 1 if str(param("ligne")) == "2" else 0
            col = max(0, int(_nombre(param("colonne"), "la colonne", titre)) - 1)
            texte = str(param("texte")).replace('"', "'")
            if nouveau:
                debut.insert(0, f"    {ecran} = creer_lcd_i2c({adr}, 16, 2)")
            if (i, "e") in entree_de:
                prec = var(f"n{i}_p")
                premier = var(f"n{i}_f", 1)
                e = entree_de[(i, "e")]
                place = max(1, 16 - col - len(texte))
                boucle += [f"    si {e} != {prec} ou {premier} == 1 alors",
                           f"        lcd_ecrire({ecran}, {ligne}, {col}, "
                           f"\"{texte}\" + {e} + \"{' ' * place}\")",
                           f"        {prec} = {e}", f"        {premier} = 0",
                           "    fin"]
            else:
                debut.append(f"    lcd_ecrire({ecran}, {ligne}, {col}, "
                             f"\"{texte}\")")
        elif t == "image":
            img = param("image")
            if img not in IMAGES_MICROBIT:
                img = "coeur"
            prec = var(f"n{i}_p")
            e = entree(n, "e")
            boucle += [f"    si {e} != 0 et {prec} == 0 alors",
                       f"        afficher_image(\"{img}\")",
                       "    fin"]
            if param("zero") == "effacer":
                boucle += [f"    si {e} == 0 et {prec} != 0 alors",
                           "        matrice_effacer()", "    fin"]
            boucle.append(f"    {prec} = {e}")
        elif t == "nombre_matrice":
            prec = var(f"n{i}_p")
            premier = var(f"n{i}_f", 1)
            e = entree(n, "e")
            boucle += [f"    si {e} != {prec} ou {premier} == 1 alors",
                       f"        afficher_image({e})",
                       f"        {prec} = {e}", f"        {premier} = 0",
                       "    fin"]
        elif t == "note":
            f_ = _nombre(param("frequence"), "la fréquence", titre)
            d_ = _nombre(param("duree"), "la durée", titre)
            prec = var(f"n{i}_p")
            e = entree(n, "e")
            boucle += [f"    si {e} != 0 et {prec} == 0 alors",
                       f"        jouer_note({f_}, {d_})", "    fin",
                       f"    {prec} = {e}"]
        elif t == "osc":
            def q(k):
                return '"' + str(param(k)).replace('"', "'") + '"'
            port = _nombre(param("port"), "le port", titre)
            debut += [f"    WiFi_connecter({q('reseau')}, {q('mdp')})",
                      f"    OSC_destination({q('ip')}, {port})"]
            prec = var(f"n{i}_p")
            premier = var(f"n{i}_f", 1)
            e = entree(n, "e")
            boucle += [f"    si {e} != {prec} ou {premier} == 1 alors",
                       f"        OSC_envoyer({q('adresse')}, {e})",
                       f"        {prec} = {e}", f"        {premier} = 0",
                       "    fin"]
        elif t == "afficher":
            prec = var(f"n{i}_p")
            premier = var(f"n{i}_f", 1)
            e = entree(n, "e")
            texte = str(param("texte")).replace('"', "'")
            boucle += [f"    si {e} != {prec} ou {premier} == 1 alors",
                       f"        afficher(\"{texte}\" + {e})",
                       f"        {prec} = {e}", f"        {premier} = 0",
                       "    fin"]

    lignes = ["# Programme construit en mode Nœuds — Français'Script",
              "# (modifie-le dans le mode Nœuds : ce texte est réécrit)",
              "", f"#cible {cible_nom}", ""]
    lignes += constantes + ([""] if constantes else []) + variables + [""]
    lignes += ["fonction au_demarrage()"] + (debut or ["    attendre(1)"]) + \
        ["fin", "", "fonction au_toujours()"] + boucle + \
        [f"    attendre({P})", "fin", "",
         "# @noeuds " + json.dumps(graphe, ensure_ascii=False,
                                   separators=(",", ":"))]
    return "\n".join(lignes) + "\n"


def graphe_depuis_code(code: str):
    """Retrouve le schéma rangé dans le programme (ou None)."""
    for ligne in reversed(code.splitlines()):
        if ligne.startswith("# @noeuds "):
            try:
                g = json.loads(ligne[len("# @noeuds "):])
                if isinstance(g, dict) and "noeuds" in g:
                    return g
            except ValueError:
                return None
    return None


# ─────────────────────────────────────────────────────────────────────
# Éditeur graphique
# ─────────────────────────────────────────────────────────────────────

LARGEUR, TETE, LIGNE = 178, 26, 22
FOND, GRILLE, CORPS, TEXTE, DOUX = ("#171425", "#211d33", "#2a2540",
                                    "#e9e6f5", "#a29cc0")
PANNEAU, CHAMP, CHAMP_OFF, TEXTE_OFF, BOUTON, BORD, PORT_IN, FIL = (
    "#1e1a30", "#2a2540", "#221e33", "#5c5677", "#3a3358", "#3d3658",
    "#d4d0e6", "#8b84ad")
SELECTION = "#fbbf24"
ERREUR = "#fca5a5"
RESUME = "#fbbf24"

THEMES = {
    "fonce": dict(FOND="#171425", GRILLE="#211d33", CORPS="#2a2540",
                  TEXTE="#e9e6f5", DOUX="#a29cc0", PANNEAU="#1e1a30",
                  CHAMP="#2a2540", CHAMP_OFF="#221e33", TEXTE_OFF="#5c5677",
                  BOUTON="#3a3358", BORD="#3d3658", PORT_IN="#d4d0e6",
                  FIL="#8b84ad", SELECTION="#fbbf24", RESUME="#fbbf24",
                  ERREUR="#fca5a5"),
    "clair": dict(FOND="#ffffff", GRILLE="#eceff3", CORPS="#ffffff",
                  TEXTE="#1f2328", DOUX="#57606a", PANNEAU="#f6f7f9",
                  CHAMP="#ffffff", CHAMP_OFF="#f0f1f3", TEXTE_OFF="#a5adb6",
                  BOUTON="#e6e9ee", BORD="#b8c0ca", PORT_IN="#8a929c",
                  FIL="#8a929c", SELECTION="#2563eb", RESUME="#b45309",
                  ERREUR="#dc2626"),
}


def appliquer_theme(nom: str):
    """« clair » ou « fonce » : à appeler avant de créer la vue."""
    globals().update(THEMES.get(nom, THEMES["fonce"]))


class VueNoeuds:
    """Éditeur de nœuds : palette à gauche, schéma au centre, réglages à
    droite. on_code_change(code) reçoit le Français'Script produit."""

    def __init__(self, parent, on_code_change, fonctions_carte=lambda: None,
                 cible_nom=lambda: "ESP32-DevKit"):
        self.on_code_change = on_code_change
        self.fonctions_carte = fonctions_carte
        self.cible_nom = cible_nom
        self.graphe = graphe_vide()
        # zoom en pixels réels : 1.0 à l'écran = echelle.ECHELLE
        self.zoom, self.dx, self.dy = echelle.ECHELLE, 40, 30
        self.selection = None            # ("noeud", id) ou ("fil", index)
        self._glisse = None
        self.annulations, self.refaire = [], []

        self.cadre = tk.Frame(parent, bg=FOND)
        self.cadre.pack(fill="both", expand=True)
        self.palette = tk.Frame(self.cadre, bg=PANNEAU,
                                width=echelle.px(235))
        self.palette.pack(side="left", fill="y")
        self.palette.pack_propagate(False)
        self.reglages = tk.Frame(self.cadre, bg=PANNEAU,
                                 width=echelle.px(300))
        self.reglages.pack(side="right", fill="y")
        self.reglages.pack_propagate(False)
        centre = tk.Frame(self.cadre, bg=FOND)
        centre.pack(side="left", fill="both", expand=True)
        self.canvas = tk.Canvas(centre, bg=FOND, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self._barre_zoom(centre)
        self.message = tk.Label(centre, text="", bg=FOND, fg=ERREUR,
                                font=("Segoe UI", 9), anchor="w",
                                wraplength=echelle.px(700), justify="left")
        self.message.place(x=10, rely=1.0, y=-8, anchor="sw")

        c = self.canvas
        c.bind("<ButtonPress-1>", self._clic)
        c.bind("<B1-Motion>", self._glisser)
        c.bind("<ButtonRelease-1>", self._relacher)
        c.bind("<Button-3>", self._menu_contextuel)
        c.bind("<MouseWheel>", self._molette)
        c.bind("<Button-4>", lambda e: self._zoomer(1.1, e.x, e.y))
        c.bind("<Button-5>", lambda e: self._zoomer(1 / 1.1, e.x, e.y))
        c.bind("<Configure>", lambda e: self.dessiner())
        c.bind("<Delete>", lambda e: self.supprimer_selection())
        self.construire_palette()
        self.afficher_reglages()

    # ── palette ──────────────────────────────────────────────────────
    def construire_palette(self):
        for w in self.palette.winfo_children():
            w.destroy()
        fns = self.fonctions_carte()
        tk.Label(self.palette, text="Clic : ajouter le nœud. Grisé : "
                 "impossible sur cette carte.", bg=PANNEAU, fg=DOUX,
                 font=("Segoe UI", 8), justify="left", wraplength=echelle.px(205),
                 anchor="w").pack(side="bottom", fill="x", padx=10, pady=6)
        haut = tk.Frame(self.palette, bg=PANNEAU)
        haut.pack(fill="both", expand=True)
        canvas = tk.Canvas(haut, bg=PANNEAU, highlightthickness=0,
                           width=echelle.px(215))
        barre = ttk.Scrollbar(haut, orient="vertical", command=canvas.yview)
        interieur = tk.Frame(canvas, bg=PANNEAU)
        interieur.bind("<Configure>", lambda e: canvas.configure(
            scrollregion=canvas.bbox("all")))
        fen = canvas.create_window((0, 0), window=interieur, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(
            fen, width=e.width))
        canvas.configure(yscrollcommand=barre.set)
        canvas.pack(side="left", fill="both", expand=True)
        barre.pack(side="right", fill="y")
        for cat, nom, couleur in CATEGORIES:
            tk.Label(interieur, text=nom, bg=PANNEAU, fg=couleur,
                     font=("Segoe UI", 9, "bold"), anchor="w").pack(
                fill="x", padx=10, pady=(12, 3))
            for t, d in NOEUDS.items():
                if d["cat"] != cat:
                    continue
                ok = fns is None or noeud_possible(t, fns)
                b = tk.Button(interieur, text=d["titre"], anchor="w",
                              relief="flat", bd=0, padx=10, pady=4,
                              font=("Segoe UI", 9), cursor="hand2",
                              bg=CHAMP if ok else CHAMP_OFF,
                              fg=TEXTE if ok else TEXTE_OFF,
                              activebackground=couleur,
                              state="normal" if ok else "disabled",
                              command=lambda tt=t: self.ajouter(tt))
                b.pack(fill="x", padx=8, pady=1)

    def _barre_zoom(self, parent):
        b = tk.Frame(parent, bg=CHAMP)
        b.place(relx=1.0, rely=1.0, x=-12, y=-12, anchor="se")
        style = dict(bg=CHAMP, fg=TEXTE, relief="flat", bd=0, padx=10,
                     pady=4, font=("Segoe UI", 10), cursor="hand2",
                     activebackground=BOUTON)
        tk.Button(b, text="Annuler", command=self.annuler,
                  **style).pack(side="left")
        tk.Button(b, text="Rétablir", command=self.retablir,
                  **style).pack(side="left")
        tk.Button(b, text="−", command=lambda: self._zoomer(1 / 1.2),
                  **style).pack(side="left")
        self.lbl_zoom = tk.Label(b, text="100 %", bg=CHAMP, fg=DOUX,
                                 font=("Segoe UI", 9), width=6)
        self.lbl_zoom.pack(side="left")
        tk.Button(b, text="+", command=lambda: self._zoomer(1.2),
                  **style).pack(side="left")
        tk.Button(b, text="Tout voir", command=self.tout_voir,
                  **style).pack(side="left")

    # ── données ──────────────────────────────────────────────────────
    def charger(self, graphe):
        self.graphe = graphe or graphe_vide()
        self.selection = None
        self.annulations, self.refaire = [], []
        self.construire_palette()
        self.dessiner()
        self.afficher_reglages()
        self.tout_voir()

    def _memoriser(self):
        self.annulations.append(json.dumps(self.graphe))
        self.annulations = self.annulations[-60:]
        self.refaire.clear()

    def annuler(self):
        if self.annulations:
            self.refaire.append(json.dumps(self.graphe))
            self.graphe = json.loads(self.annulations.pop())
            self.selection = None
            self._changement(memoriser=False)

    def retablir(self):
        if self.refaire:
            self.annulations.append(json.dumps(self.graphe))
            self.graphe = json.loads(self.refaire.pop())
            self.selection = None
            self._changement(memoriser=False)

    def _changement(self, memoriser=True):
        self.dessiner()
        self.afficher_reglages()
        try:
            code = generer_fs(self.graphe, self.cible_nom())
            self.message.config(text="")
            self.on_code_change(code)
        except ErreurNoeuds as e:
            self.message.config(text="⚠ " + str(e))

    def noeud(self, i):
        return next((n for n in self.graphe["noeuds"] if n["id"] == i), None)

    def ajouter(self, type_):
        self._memoriser()
        i = max([n["id"] for n in self.graphe["noeuds"]] + [0]) + 1
        w = self.canvas.winfo_width() or 800
        h = self.canvas.winfo_height() or 500
        x = (w / 2 - self.dx) / self.zoom - LARGEUR / 2 + (i % 5) * 18
        y = (h / 3 - self.dy) / self.zoom + (i % 5) * 18
        d = NOEUDS[type_]
        self.graphe["noeuds"].append({
            "id": i, "type": type_, "x": round(x), "y": round(y),
            "params": {nom: defaut for nom, _, defaut, _ in d["params"]}})
        self.selection = ("noeud", i)
        self._changement(memoriser=False)

    def supprimer_selection(self):
        if not self.selection:
            return
        self._memoriser()
        genre, v = self.selection
        if genre == "noeud":
            self.graphe["noeuds"] = [n for n in self.graphe["noeuds"]
                                     if n["id"] != v]
            self.graphe["fils"] = [f for f in self.graphe["fils"]
                                   if v not in (f["de"], f["vers"])]
        elif 0 <= v < len(self.graphe["fils"]):
            del self.graphe["fils"][v]
        self.selection = None
        self._changement(memoriser=False)

    def dupliquer(self, i):
        n = self.noeud(i)
        if not n:
            return
        self._memoriser()
        nouveau = json.loads(json.dumps(n))
        nouveau["id"] = max(m["id"] for m in self.graphe["noeuds"]) + 1
        nouveau["x"] += 30
        nouveau["y"] += 30
        self.graphe["noeuds"].append(nouveau)
        self.selection = ("noeud", nouveau["id"])
        self._changement(memoriser=False)

    # ── géométrie ────────────────────────────────────────────────────
    def hauteur(self, n):
        d = NOEUDS[n["type"]]
        lignes = max(len(d["entrees"]), len(d["sorties"]), 1)
        return TETE + lignes * LIGNE + 10 + (16 if self._resume(n) else 0)

    def ecran(self, x, y):
        return x * self.zoom + self.dx, y * self.zoom + self.dy

    def port(self, n, cote, nom):
        d = NOEUDS[n["type"]]
        liste = d["entrees"] if cote == "in" else d["sorties"]
        k = [p for p, _ in liste].index(nom)
        x = n["x"] + (0 if cote == "in" else LARGEUR)
        y = n["y"] + TETE + LIGNE * k + LIGNE / 2 + 4
        return self.ecran(x, y)

    # ── dessin ───────────────────────────────────────────────────────
    def dessiner(self):
        c, z = self.canvas, self.zoom
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        pas = 24 * z
        if pas > 6:
            x0 = self.dx % pas
            y0 = self.dy % pas
            for gx in range(int(w / pas) + 2):
                for gy in range(int(h / pas) + 2):
                    px, py = x0 + gx * pas, y0 + gy * pas
                    c.create_rectangle(px, py, px + 1, py + 1, outline="",
                                       fill=GRILLE)
        if not self.graphe["noeuds"]:
            c.create_text(w / 2, h / 2, fill=DOUX, font=("Segoe UI", 12),
                          justify="center",
                          text="Ajoute un nœud depuis la palette de gauche,"
                               "\npuis tire un fil du rond de droite d'un nœud"
                               "\nvers le rond de gauche d'un autre.")
        for k, f in enumerate(self.graphe["fils"]):
            a, b = self.noeud(f["de"]), self.noeud(f["vers"])
            if not a or not b:
                continue
            x1, y1 = self.port(a, "out", f["port_de"])
            x2, y2 = self.port(b, "in", f["port_vers"])
            choisi = self.selection == ("fil", k)
            dx = max(40 * z, abs(x2 - x1) / 2)
            c.create_line(x1, y1, x1 + dx, y1, x2 - dx, y2, x2, y2,
                          smooth=True, splinesteps=24,
                          width=(4 if choisi else 2.5) * z,
                          fill=SELECTION if choisi else FIL,
                          tags=("fil", f"fil{k}"))
        for n in self.graphe["noeuds"]:
            self._dessiner_noeud(n)
        if self._glisse and self._glisse[0] == "fil":
            _, n, port, x1, y1, x2, y2 = self._glisse
            c.create_line(x1, y1, x2, y2, fill=SELECTION, width=2, dash=(4, 3))
        self.lbl_zoom.config(text=f"{round(z / echelle.ECHELLE * 100)} %")

    def _dessiner_noeud(self, n):
        c, z, d = self.canvas, self.zoom, NOEUDS[n["type"]]
        x, y = self.ecran(n["x"], n["y"])
        L, H = LARGEUR * z, self.hauteur(n) * z
        coul = COULEUR_CAT[d["cat"]]
        choisi = self.selection == ("noeud", n["id"])
        tag = f"n{n['id']}"
        c.create_rectangle(x, y, x + L, y + H, fill=CORPS,
                           outline=SELECTION if choisi else BORD,
                           width=2 if choisi else 1, tags=("noeud", tag))
        c.create_rectangle(x, y, x + L, y + TETE * z, fill=coul, outline="",
                           tags=("tete", tag))
        police = max(6, round(9 * z / echelle.ECHELLE))
        c.create_text(x + 8 * z, y + TETE * z / 2, anchor="w", fill="white",
                      font=("Segoe UI", police, "bold"), text=d["titre"],
                      tags=("tete", tag))
        resume = self._resume(n)
        if resume:
            c.create_text(x + 8 * z, y + H - 10 * z, anchor="w",
                          fill=RESUME, font=("Segoe UI", max(5, police - 1)),
                          text=resume, tags=("noeud", tag))
        for k, (p, lib) in enumerate(d["entrees"]):
            px, py = self.port(n, "in", p)
            c.create_oval(px - 5 * z, py - 5 * z, px + 5 * z, py + 5 * z,
                          fill=PORT_IN, outline=FOND,
                          tags=("port_in", f"in:{n['id']}:{p}"))
            c.create_text(px + 10 * z, py, anchor="w", fill=DOUX,
                          font=("Segoe UI", max(5, police - 1)), text=lib,
                          tags=("noeud", tag))
        for k, (p, lib) in enumerate(d["sorties"]):
            px, py = self.port(n, "out", p)
            c.create_oval(px - 5 * z, py - 5 * z, px + 5 * z, py + 5 * z,
                          fill=coul, outline=FOND,
                          tags=("port_out", f"out:{n['id']}:{p}"))
            c.create_text(px - 10 * z, py, anchor="e", fill=DOUX,
                          font=("Segoe UI", max(5, police - 1)), text=lib,
                          tags=("noeud", tag))

    def _resume(self, n):
        p = n.get("params", {})
        t = n["type"]
        if "broche" in p:
            return f"broche {p['broche']}"
        if t == "valeur":
            return str(p.get("valeur"))
        if t in ("clignotant", "minuterie", "retard"):
            return f"{p.get('periode', p.get('duree'))} ms"
        if t in ("comparer", "operation"):
            return p.get("op", "")
        if t == "compteur":
            return f"objectif {p.get('objectif')}"
        if t == "afficheur_4":
            return f"CLK {p.get('clk')} · DIO {p.get('dio')}"
        if t == "lcd":
            return f"ligne {p.get('ligne')} · {p.get('adresse')}"
        if t in ("bouton_ab",):
            return f"bouton {p.get('bouton')}"
        if t == "accelerometre":
            return f"axe {p.get('axe')}"
        if t == "geste":
            return str(p.get("geste"))
        if t == "image":
            return str(p.get("image"))
        if t == "hasard":
            return f"{p.get('min')} à {p.get('max')}"
        if t == "note":
            return f"{p.get('frequence')} Hz"
        if t == "osc":
            return str(p.get("adresse"))
        if t == "texte":
            return f"{p.get('avant')}…{p.get('apres')}"
        if t == "rampe":
            return f"{p.get('min')} ↔ {p.get('max')}, {p.get('duree')} ms"
        if t == "sequenceur":
            return str(p.get("durees")) + (" ↔" if p.get("retour") == "oui"
                                           else "")
        return ""

    # ── souris ───────────────────────────────────────────────────────
    def _sous(self, x, y):
        for item in reversed(self.canvas.find_overlapping(x - 3, y - 3,
                                                          x + 3, y + 3)):
            tags = self.canvas.gettags(item)
            for t in tags:
                if t.startswith(("in:", "out:")):
                    genre, i, p = t.split(":")
                    return genre, int(i), p
            for t in tags:
                if t.startswith("fil") and t != "fil":
                    return "fil", int(t[3:]), None
            for t in tags:
                if t.startswith("n") and t[1:].isdigit():
                    return "noeud", int(t[1:]), None
        return None, None, None

    def _clic(self, e):
        self.canvas.focus_set()
        genre, i, p = self._sous(e.x, e.y)
        if genre == "out":
            x1, y1 = self.port(self.noeud(i), "out", p)
            self._glisse = ("fil", i, p, x1, y1, e.x, e.y)
        elif genre == "in":
            # reprendre un fil existant arrivant ici
            k = next((k for k, f in enumerate(self.graphe["fils"])
                      if f["vers"] == i and f["port_vers"] == p), None)
            if k is not None:
                self._memoriser()
                f = self.graphe["fils"].pop(k)
                x1, y1 = self.port(self.noeud(f["de"]), "out", f["port_de"])
                self._glisse = ("fil", f["de"], f["port_de"], x1, y1, e.x, e.y)
                self._fil_repris = True
        elif genre == "noeud":
            self.selection = ("noeud", i)
            n = self.noeud(i)
            self._memoriser()
            self._glisse = ("noeud", i, e.x, e.y, n["x"], n["y"], False)
            self.afficher_reglages()
        elif genre == "fil":
            self.selection = ("fil", i)
            self.afficher_reglages()
        else:
            self.selection = None
            self._glisse = ("fond", e.x, e.y, self.dx, self.dy)
            self.afficher_reglages()
        self.dessiner()

    def _glisser(self, e):
        g = self._glisse
        if not g:
            return
        if g[0] == "noeud":
            _, i, x0, y0, nx, ny, _b = g
            n = self.noeud(i)
            n["x"] = round(nx + (e.x - x0) / self.zoom)
            n["y"] = round(ny + (e.y - y0) / self.zoom)
            self._glisse = (*g[:6], True)
        elif g[0] == "fond":
            _, x0, y0, dx, dy = g
            self.dx, self.dy = dx + e.x - x0, dy + e.y - y0
        elif g[0] == "fil":
            self._glisse = (*g[:5], e.x, e.y)
        self.dessiner()

    def _relacher(self, e):
        g, self._glisse = self._glisse, None
        repris = getattr(self, "_fil_repris", False)
        self._fil_repris = False
        if not g:
            return
        if g[0] == "fil":
            genre, i, p = self._sous(e.x, e.y)
            if genre == "in" and i != g[1]:
                if not repris:
                    self._memoriser()
                self.graphe["fils"] = [f for f in self.graphe["fils"]
                                       if not (f["vers"] == i and
                                               f["port_vers"] == p)]
                self.graphe["fils"].append({"de": g[1], "port_de": g[2],
                                            "vers": i, "port_vers": p})
                self._changement(memoriser=False)
            elif repris:
                self._changement(memoriser=False)     # fil détaché
            else:
                self.dessiner()
        elif g[0] == "noeud":
            if g[6]:
                self._changement(memoriser=False)
            else:
                self.annulations.pop()                 # simple sélection
                self.dessiner()

    def _menu_contextuel(self, e):
        genre, i, _ = self._sous(e.x, e.y)
        if genre not in ("noeud", "fil"):
            return
        self.selection = (genre, i)
        self.dessiner()
        self.afficher_reglages()
        m = tk.Menu(self.canvas, tearoff=0)
        if genre == "noeud":
            m.add_command(label="Dupliquer", command=lambda: self.dupliquer(i))
        m.add_command(label="Supprimer", command=self.supprimer_selection)
        m.tk_popup(e.x_root, e.y_root)

    def _molette(self, e):
        self._zoomer(1.1 if e.delta > 0 else 1 / 1.1, e.x, e.y)

    def _zoomer(self, f, cx=None, cy=None):
        E = echelle.ECHELLE
        nz = max(0.4 * E, min(2.5 * E, self.zoom * f))
        if cx is None:
            cx, cy = self.canvas.winfo_width() / 2, self.canvas.winfo_height() / 2
        self.dx = cx - (cx - self.dx) * nz / self.zoom
        self.dy = cy - (cy - self.dy) * nz / self.zoom
        self.zoom = nz
        self.dessiner()

    def tout_voir(self):
        ns = self.graphe["noeuds"]
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        if not ns or w < 50:
            return
        x0 = min(n["x"] for n in ns) - 30
        y0 = min(n["y"] for n in ns) - 30
        x1 = max(n["x"] + LARGEUR for n in ns) + 30
        y1 = max(n["y"] + self.hauteur(n) for n in ns) + 30
        E = echelle.ECHELLE
        self.zoom = max(0.4 * E, min(1.4 * E, w / (x1 - x0),
                                     (h - 40) / (y1 - y0)))
        self.dx = (w - (x1 - x0) * self.zoom) / 2 - x0 * self.zoom
        self.dy = 10 - y0 * self.zoom
        self.dessiner()

    # ── panneau de réglages ──────────────────────────────────────────
    def afficher_reglages(self):
        f = self.reglages
        for w in f.winfo_children():
            w.destroy()

        def titre(t, couleur=TEXTE):
            tk.Label(f, text=t, bg=PANNEAU, fg=couleur, anchor="w",
                     font=("Segoe UI", 12, "bold")).pack(fill="x", padx=14,
                                                         pady=(14, 4))

        def texte(t, couleur=DOUX):
            tk.Label(f, text=t, bg=PANNEAU, fg=couleur, anchor="w",
                     justify="left", wraplength=echelle.px(265),
                     font=("Segoe UI", 9)).pack(fill="x", padx=14, pady=2)

        sel = self.selection
        if sel and sel[0] == "noeud" and self.noeud(sel[1]):
            n = self.noeud(sel[1])
            d = NOEUDS[n["type"]]
            titre(d["titre"], COULEUR_CAT[d["cat"]])
            texte(d["aide"])
            for nom, lib, defaut, choix in d["params"]:
                tk.Label(f, text=lib, bg=PANNEAU, fg=TEXTE, anchor="w",
                         font=("Segoe UI", 9)).pack(fill="x", padx=14,
                                                    pady=(10, 2))
                var = tk.StringVar(value=str(n["params"].get(nom, defaut)))
                if choix:
                    w = ttk.Combobox(f, textvariable=var, values=choix,
                                     state="readonly")
                    w.bind("<<ComboboxSelected>>",
                           lambda e, nn=n, k=nom, v=var: self._regler(nn, k,
                                                                      v.get()))
                else:
                    w = tk.Entry(f, textvariable=var, bg=CHAMP, fg=TEXTE,
                                 insertbackground=TEXTE, relief="flat",
                                 font=("Consolas", 11))
                    for ev in ("<Return>", "<FocusOut>"):
                        w.bind(ev, lambda e, nn=n, k=nom, v=var:
                               self._regler(nn, k, v.get()))
                w.pack(fill="x", padx=14, ipady=3)
            if d["params"]:
                texte("Valide avec Entrée ou en cliquant ailleurs.")
            style = dict(relief="flat", bd=0, padx=10, pady=5,
                         font=("Segoe UI", 9, "bold"), cursor="hand2")
            ligne = tk.Frame(f, bg=PANNEAU)
            ligne.pack(fill="x", padx=14, pady=16)
            tk.Button(ligne, text="Dupliquer", bg=BOUTON, fg=TEXTE,
                      command=lambda: self.dupliquer(n["id"]),
                      **style).pack(side="left")
            tk.Button(ligne, text="Supprimer", bg="#b91c1c", fg="white",
                      command=self.supprimer_selection,
                      **style).pack(side="left", padx=6)
            return
        if sel and sel[0] == "fil":
            titre("Fil")
            texte("Relie une sortie à une entrée. Pour le déplacer, attrape "
                  "son bout côté entrée.")
            tk.Button(f, text="Supprimer le fil", bg="#b91c1c", fg="white",
                      relief="flat", bd=0, padx=10, pady=5,
                      command=self.supprimer_selection).pack(anchor="w",
                                                             padx=14, pady=10)
            return
        titre("Programme")
        nb_n, nb_f = len(self.graphe["noeuds"]), len(self.graphe["fils"])
        texte(f"{nb_n} nœud(s), {nb_f} fil(s) · carte {self.cible_nom()}",
              TEXTE)
        tk.Label(f, text="Cadence (ms entre deux tours)", bg=PANNEAU,
                 fg=TEXTE, anchor="w", font=("Segoe UI", 9)).pack(
            fill="x", padx=14, pady=(10, 2))
        var = tk.StringVar(value=str(self.graphe.get("cadence", 20)))
        e = tk.Entry(f, textvariable=var, bg=CHAMP, fg=TEXTE,
                     insertbackground=TEXTE, relief="flat",
                     font=("Consolas", 11))
        e.pack(fill="x", padx=14, ipady=3)

        def cadence(_=None):
            try:
                v = max(1, min(1000, int(var.get())))
            except ValueError:
                return
            if v != self.graphe.get("cadence"):
                self._memoriser()
                self.graphe["cadence"] = v
                self._changement(memoriser=False)
        e.bind("<Return>", cadence)
        e.bind("<FocusOut>", cadence)
        titre("Mode d'emploi")
        for ligne in (
                "• Clique un nœud dans la palette pour l'ajouter.",
                "• Tire un fil du rond de droite d'un nœud vers le rond de "
                "gauche d'un autre.",
                "• Clique un nœud pour régler ses paramètres ici.",
                "• Clic droit : dupliquer, supprimer.",
                "• Molette : zoom ; glisser le fond : déplacer la vue.",
                "• Le programme Français'Script est écrit tout seul : "
                "▶ Simuler, le mode Montage et l'envoi à la carte "
                "l'utilisent.",
                "• Valeurs : 1 = vrai / allumé, 0 = faux / éteint."):
            texte(ligne)

    def _regler(self, n, cle, valeur):
        if str(n["params"].get(cle)) == str(valeur):
            return
        self._memoriser()
        n["params"][cle] = valeur
        self._changement(memoriser=False)
