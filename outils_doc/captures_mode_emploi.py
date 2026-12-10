import sys; sys.path.insert(0, "/home/claude/fs10")
from pathlib import Path
import tkinter as tk
from PIL import ImageGrab
from fs_v8.ide_graphique import IDEFrancaisScript
EX = Path("/home/claude/fs10/fs_v8/exemples"); OUT = "/tmp/manuel/img/"
ide = IDEFrancaisScript(); R = ide.racine; R.geometry("1400x850+0+0")
def cap(nom, fen=None):
    R.update()
    if fen is None:
        ImageGrab.grab(bbox=(0, 0, 1400, 850)).save(OUT + nom)
    else:
        f = fen; f.update()
        ImageGrab.grab(bbox=(f.winfo_rootx(), f.winfo_rooty(), f.winfo_rootx() + f.winfo_width(), f.winfo_rooty() + f.winfo_height())).save(OUT + nom)
    print("capture", nom)
def ouvrir(n): ide._ouvrir_fichier(EX / n)
def etapes():
    yield lambda: ouvrir("picaxe_feu_tricolore_18m2.fsp")
    yield lambda: (ide._compiler(), cap("editeur.png"))
    yield lambda: ide._choisir_carte()
    def carte():
        f = [w for w in R.winfo_children() if isinstance(w, tk.Toplevel)][-1]
        f.geometry("+80+60"); R.update(); cap("carte.png", f); f.grab_release(); f.destroy()
    yield carte
    def picaxe_sim():
        ouvrir("picaxe_de_electronique_14m2.fsp"); ide._apercu(); ide.simulateur_pic.f.geometry("+60+40")
    yield picaxe_sim
    yield lambda: None
    yield lambda: (cap("f6_picaxe.png", ide.simulateur_pic.f), ide.simulateur_pic.fermer())
    def picaxe_prep():
        ouvrir("picaxe_potards_18m2.fsp"); ide._compiler_et_flasher()
    yield picaxe_prep
    def picaxe_prep2():
        f = [w for w in R.winfo_children() if isinstance(w, tk.Toplevel)][-1]
        f.geometry("+80+60"); R.update(); cap("picaxe_preparer.png", f); f.destroy()
    yield picaxe_prep2
    def linux_envoi():
        import fs_v8.carte_linux as cl; cl.ssh_disponible = lambda: True   # PC Windows
        ouvrir("linux_bouton_led_orangepi.fsp"); ide._compiler_et_flasher()
    yield linux_envoi
    def linux_envoi2():
        f = [w for w in R.winfo_children() if isinstance(w, tk.Toplevel)][-1]
        f.geometry("+80+60"); R.update(); cap("linux_envoi.png", f); f.destroy()
    yield linux_envoi2
    def wiz():
        from fs_v8.wizard_nouveau_projet import WizardNouveauProjet
        w = WizardNouveauProjet(R); w.fen.geometry("+100+60"); R.update()
        if hasattr(w, "_choisir_famille"): w._choisir_famille("RP2")
        R.update(); cap("wizard.png", w.fen); w.fen.destroy()
    yield wiz
    def blocs():
        ide._changer_mode("editeur"); ouvrir("pico_variateur.fsp")
        ide._changer_mode("blocs")          # transcription automatique
    yield blocs
    yield lambda: cap("blocs.png")
    def designer_vb():
        ide._changer_mode("editeur"); ide._changer_famille("PC"); ide.modele_actuel.set("PC"); ide._changer_modele()
        ouvrir("calculatrice_fenetre.fsp"); ide._changer_mode("designer")
        d = ide.vues_modes["designer"]; e = next(x for x in d.ui.elements if x.nom == "touche_egal"); d.selectionner(e)
    yield designer_vb
    yield lambda: cap("designer_vb.png")
    def designer_ecran():
        ide._changer_mode("editeur"); ouvrir("ecran_jc3248.fsp"); ide._changer_mode("designer")
        d = ide.vues_modes["designer_ecran"]          # l'exemple, relu
        d.selection = next(w for w in d.widgets if w.genre == "bouton"); d._afficher_props(); d._dessiner_selection()
    yield designer_ecran
    yield lambda: cap("designer_ecran.png")
    def montage():
        ide._changer_mode("editeur"); ouvrir("variateur_pic877a.fsp"); ide._changer_mode("designer")
        v = ide.vues_modes["montage"]; v.basculer()
        pot = next(c for c in v.composants if c["genre"] == "pot"); x, y = v.positions[pot["id"]]
        E = type("E", (), {}); a = E(); a.x, a.y = x + 20, y + 20; v._appui(a); g = E(); g.x, g.y = x + 20, y - 60; v._glisser(g); v._relacher(g)
    yield montage
    yield lambda: None
    yield lambda: cap("montage.png")
    def cablage():
        ide.vues_modes["montage"].arreter(); ide._changer_mode("editeur"); ouvrir("trip_esp32.fsp"); ide._changer_mode("cablage")
    yield cablage
    yield lambda: cap("cablage.png")
    def noeuds():
        ide._changer_mode("editeur"); ouvrir("noeuds_compteur_esp32.fsp"); ide._changer_mode("noeuds")
        v = ide.vues_modes["noeuds"]; v.selection = ("noeud", 3); v.dessiner()
        try: v.afficher_reglages()
        except Exception: pass
    yield noeuds
    yield lambda: ide.vues_modes["noeuds"].tout_voir()
    yield lambda: cap("noeuds.png")
    def f6_pic():
        ide._changer_mode("editeur"); ouvrir("variateur_pic877a.fsp"); ide._apercu(); ide.simulateur_pic.fen.geometry("+60+40")
        ide.simulateur_pic.curseurs[0].set(3.5)
    yield f6_pic
    yield lambda: None
    yield lambda: None
    yield lambda: (cap("f6_pic.png", ide.simulateur_pic.fen), ide.simulateur_pic.fermer())
    def f6_ecran():
        ouvrir("ecran_jc3248.fsp"); ide._apercu(); ide.simulateur.fen.geometry("+60+40")
    yield f6_ecran
    yield lambda: None
    yield lambda: (cap("f6_ecran.png", ide.simulateur.fen), ide.simulateur.fermer())
    yield lambda: R.destroy()
it = etapes()
def suivant():
    try:
        next(it)()
    except StopIteration:
        return
    R.after(700, suivant)
R.after(500, suivant); R.mainloop()
