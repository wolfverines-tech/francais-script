"""Captures d'écran de l'atelier 11 pour le mode d'emploi (Linux + xvfb).
Usage : xvfb-run -a -s "-screen 0 1440x860x24" python outils_doc/captures_v11.py"""
import subprocess
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ICI))
from fs_v8 import ide_simple                                    # noqa: E402

IMG = Path("/tmp/manuel/img")
IMG.mkdir(parents=True, exist_ok=True)
EX = ICI / "fs_v8" / "exemples"
ide_simple._prefs = lambda: {"fs11_theme": "clair",
                             "fs11_panneaux": {"variables": True}}
ide_simple._sauver_pref = lambda k, v: None
ide = ide_simple.IDESimple()
r = ide.racine
r.geometry("1400x840+0+0")

PROG = '''# Somme des carrés de 1 à 3
#cible PC

variable total = 0

fonction carre_de(n)
    r = n * n
    retourner r
fin

fonction au_demarrage()
    pour i de 1 à 3 faire
        total = total + carre_de(i)
    fin
    afficher("Total : " + total)
    nom = demander("Ton prénom ?")
    afficher("Bonjour " + nom)
fin
'''


def cap(nom):
    r.update()
    subprocess.run(["import", "-window", "root", "-crop", "1400x840+0+0",
                    str(IMG / nom)])


def charger(code):
    ide.editeur.config(state="normal")
    ide.editeur.delete("1.0", "end")
    ide.editeur.insert("1.0", code)
    ide._on_editor_change()


def etapes():
    yield lambda: (charger(PROG), ide._log_effacer(),
                   ide._log("Français'Script 11.2 prêt. Écris ton programme, "
                            "puis ▶ Lancer.", "titre"))
    yield lambda: ide._lancer()
    yield lambda: (ide.saisie.insert(0, "Fabrice"), ide._envoyer_saisie())
    yield lambda: cap("atelier.png")
    yield lambda: (ide.points_arret.add(15), ide._maj_numeros_ligne(),
                   ide._lancer_pas_a_pas())
    yield lambda: ide._ordre("suivant")
    yield lambda: ide._ordre("pas")
    yield lambda: ide._ordre("pas")
    yield lambda: cap("pas_a_pas.png")
    yield lambda: ide._arreter_execution()
    yield lambda: (ide._effacer_points(), ide._log_effacer(),
                   charger('#cible PC\n\nfonction au_demarrage()\n'
                           '    pommes = 12\n    paniers = 0\n'
                           '    afficher("Par panier : " + pommes / paniers)\n'
                           'fin\n'), ide._lancer())
    yield lambda: cap("erreur.png")
    yield lambda: ide._ouvrir_fichier(EX / "compteur_bouton_esp32_noeuds.fsp")
    yield lambda: (ide.vars_panneaux["noeuds"].set(True),
                   ide._basculer_panneau("noeuds", sauver=False))
    yield lambda: (setattr(ide.vues_modes["noeuds"], "selection", ("noeud", 3)),
                   ide.vues_modes["noeuds"].afficher_reglages(),
                   ide.vues_modes["noeuds"].tout_voir())
    yield lambda: cap("noeuds.png")
    yield lambda: ide._ouvrir_fichier(EX / "compteur_tm1637_noeuds.fsp")
    yield lambda: (ide.vars_panneaux["montage"].set(True),
                   ide._basculer_panneau("montage", sauver=False))
    yield lambda: ide.vues_modes["montage"].demarrer()
    yield lambda: None
    yield lambda: cap("montage.png")
    yield lambda: ide.vues_modes["montage"].arreter()
    yield lambda: ide._choisir_carte()
    yield lambda: subprocess.run(["import", "-window", "root", "-crop",
                                  "750x478+0+0", str(IMG / "carte.png")])
    yield lambda: r.destroy()


t = 300
for f in etapes():
    r.after(t, f)
    t += 900
r.mainloop()
