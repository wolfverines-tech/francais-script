"""Captures de l'aide à la saisie (liste, paramètres, préemption)."""
import sys; sys.path.insert(0, "/home/claude/fs10")
from PIL import ImageGrab
from fs_v8.ide_graphique import IDEFrancaisScript
OUT = "/tmp/manuel/img/"
ide = IDEFrancaisScript(); R = ide.racine; R.geometry("1400x850+0+0")
E = ide.editeur
BASE = "#cible ESP32-DevKit\n\nLED = 2\n\nfonction au_demarrage()\n    configurer_pin(LED, SORTIE)\n"

def zone(nom):
    R.update()
    x, y = E.winfo_rootx(), E.winfo_rooty()
    ImageGrab.grab(bbox=(x - 50, y - 30, x + 900, y + 330)).save(OUT + nom)
    print("capture", nom)

def charger(texte):
    E.delete("1.0", "end"); E.insert("1.0", texte); ide._on_editor_change()
    E.mark_set("insert", "end-1c"); E.focus_force(); R.update()

def liste():
    charger(BASE + "    rem")
    mot, debut = ide.assistant._mot_en_cours()
    ide.assistant._ouvrir_ou_maj(mot, debut)
def aide():
    ide.assistant._fermer_liste()
    charger(BASE + "    configurer_pwm(LED, ")
    ide.assistant._maj_aide_parametres()
def pre():
    ide.assistant.aide.place_forget()
    charger(BASE + "    configurer_pwm(LED, 1000)\n    ")
    ide.assistant._suggérer_preemption()

etapes = [liste, lambda: zone("saisie_liste.png"), aide,
          lambda: zone("saisie_aide.png"), pre,
          lambda: zone("saisie_preemption.png"), lambda: R.destroy()]
def suivant():
    if etapes:
        etapes.pop(0)()
        R.after(600, suivant)
R.after(800, suivant); R.mainloop()
