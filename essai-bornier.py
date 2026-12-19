#!/usr/bin/env python3
"""
essai-bornier.py — la preuve, de bout en bout
==============================================

Français'Script compile une petite appli à curseur, l'appli se présente
toute seule au bornier d'Établi, et un bouton la pilote — sans qu'une
ligne ait été écrite pour ça nulle part.

    python3 essai-bornier.py

Il faut : Tkinter, Node, et le bornier (bornier.js). Si le bornier n'est
pas trouvé, indique-le :

    BORNIER=/chemin/vers/bornier.js python3 essai-bornier.py

Sans écran (serveur, session distante), lance-le sous xvfb-run.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))

from fs_v8.backends.backend_base import obtenir_backend      # noqa: E402
from fs_v8.noyau.cible import obtenir_cible                  # noqa: E402
from fs_v8.noyau.parseur import parser                       # noqa: E402
from fs_v8.noyau.validation import valider                   # noqa: E402

NOM = "Variateur"

PROGRAMME = """#cible PC

# ═══ Interface (Designer) ═══
fonction creer_interface()
    creer_fenetre("Variateur", 320, 200)
    creer_etiquette("Vitesse du moteur", 16, 16)
    vitesse = creer_slider(0, 240, 120, 16, 40, 280, au_changement_vitesse)
    creer_etiquette("Consigne", 16, 90)
    consigne = creer_compteur(5, 30, 20, 16, 114, 80, au_changement_consigne)
fin
# ═══ Fin de l'interface ═══

fonction au_changement_vitesse()
    afficher("vitesse=" + lire_valeur(vitesse))
fin

fonction au_changement_consigne()
    afficher("consigne=" + lire_valeur(consigne))
fin

fonction au_demarrage()
    creer_interface()
fin
"""

fautes = 0


def verifier(ok, quoi):
    global fautes
    print(("   OK   " if ok else "  RATÉ  ") + quoi)
    if not ok:
        fautes += 1


def trouver_bornier():
    pistes = [os.environ.get("BORNIER"),
              ICI / "bornier.js",
              Path.home() / "bornier" / "bornier.js",
              ICI.parent / "bornier" / "bornier.js"]
    for p in pistes:
        if p and Path(p).is_file():
            return Path(p).resolve()
    return None


def compiler(source):
    prog = parser(source)
    rapport = valider(prog)
    if not rapport.valide():
        raise SystemExit("programme refusé : "
                         + "; ".join(str(e) for e in rapport.erreurs()))
    res = obtenir_backend(obtenir_cible("PC")).compiler(prog)
    if not res.succes:
        raise SystemExit("compilation ratée : " + "; ".join(res.erreurs))
    return res.code_source


def main():
    print("\n== Français'Script : un curseur posé, un bouton qui le tourne ==\n")

    bornier = trouver_bornier()
    if bornier is None:
        raise SystemExit("bornier.js introuvable — indique-le avec BORNIER=…")
    try:
        import tkinter                                        # noqa: F401
    except ImportError:
        raise SystemExit("Tkinter manque : installe python3-tk")

    code = compiler(PROGRAMME)
    verifier("class _FsBornier" in code,
             "l'appli compilée emporte sa déclaration")
    verifier("_fs_bornier_brancher()" in code,
             "elle se présentera au bornier toute seule")

    atelier = Path(tempfile.mkdtemp(prefix="essai-bornier-"))
    try:
        # une copie du bornier : les associations de l'utilisateur restent
        # intactes, et l'essai repart du même point à chaque fois
        copie = atelier / "bornier.js"
        shutil.copy(bornier, copie)
        # le pupitre va à côté du bornier : Node y trouve « ws »
        pupitre_js = atelier / "essai-bornier.js"
        shutil.copy(ICI / "essai-bornier.js", pupitre_js)
        modules = bornier.parent / "node_modules"
        if modules.is_dir():
            (atelier / "node_modules").symlink_to(modules)

        appli = atelier / "variateur.py"
        appli.write_text(code, encoding="utf-8")

        milieu = dict(os.environ, PYTHONUNBUFFERED="1")
        pupitre = subprocess.Popen(
            ["node", str(pupitre_js), str(copie), NOM],
            stdout=subprocess.PIPE, text=True, cwd=atelier)
        try:
            programme = subprocess.Popen(
                [sys.executable, str(appli)], stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True, env=milieu, cwd=atelier)
            try:
                vu = {}
                for ligne in pupitre.stdout:
                    if not ligne.startswith("@essai "):
                        continue           # le journal du bornier lui-même
                    etape = json.loads(ligne[7:])
                    vu.setdefault(etape["etape"], []).append(etape)
                    if etape["etape"] == "personne":
                        break
                    if etape["etape"] == "vue":
                        noms = [(r["nom"], r["min"], r["max"])
                                for r in etape["reglages"]]
                        print("   l'appli annonce : "
                              + ", ".join(f"{n} ({a}→{b})"
                                          for n, a, b in noms))
                    if etape["etape"] == "appris":
                        print(f"   bouton appris sur « {etape['reglage']} »"
                              f" ({etape['capte']})")
                    if etape["etape"] == "fini":
                        break
                pupitre.wait(timeout=10)
            finally:
                programme.terminate()
                sortie, erreurs = programme.communicate(timeout=10)
        finally:
            pupitre.terminate()
            try:
                pupitre.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pupitre.kill()
    finally:
        shutil.rmtree(atelier, ignore_errors=True)

    if not vu.get("vue"):
        print(erreurs[-1500:] if erreurs else "(pas d'erreur affichée)")
        raise SystemExit("l'appli ne s'est pas présentée au bornier")

    verifier(True, "l'appli s'est présentée au bornier")
    reglages = {r["nom"]: r for r in vu["vue"][0]["reglages"]}
    verifier(set(reglages) == {"vitesse", "consigne"},
             "ses deux réglages portent le nom de leurs variables")
    verifier(reglages.get("vitesse", {}).get("titre") == "Vitesse",
             "le titre affiché vient du nom de la variable")
    verifier((reglages.get("vitesse", {}).get("min"),
              reglages.get("vitesse", {}).get("max")) == (0, 240),
             "le curseur garde sa plage, 0 → 240")
    verifier((reglages.get("consigne", {}).get("min"),
              reglages.get("consigne", {}).get("max")) == (5, 30),
             "le compteur garde la sienne, 5 → 30")

    dit = [l for l in sortie.splitlines() if "=" in l]
    print("   l'appli a dit : " + "  ".join(dit))
    verifier("vitesse=0" in dit and "vitesse=240" in dit,
             "le bouton pilote le curseur, mis à l'échelle (0 → 240)")
    verifier("consigne=5" in dit and "consigne=30" in dit,
             "le MÊME bouton pilote l'autre réglage, dans son unité à lui")

    print()
    if fautes:
        raise SystemExit(f"{fautes} vérification(s) ratée(s)")
    print("tout est passé\n")


if __name__ == "__main__":
    main()
