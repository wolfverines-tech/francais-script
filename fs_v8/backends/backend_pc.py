"""
Français'Script v8 — Backend PC (Python/Tkinter)
==================================================

Compile un programme Français'Script en un script Python 3 exécutable.
"""
from __future__ import annotations

from ..noyau.arbre import (
    Programme, DefinitionFonction, Instruction,
    Assignation, Si, TantQue, Pour, Retour, ExpressionInstruction,
    Expression, Nombre, Chaine, Booleen, Identifiant,
    OpBinaire, OpUnaire, AppelFonction, Liste, AccesIndex
)
from .backend_base import (BackendBase, ResultatCompilation,
                           variables_programme, declaration_globale,
                           litteral_texte)
from .runtime_bornier import FONCTIONS_BORNIER, RUNTIME_BORNIER


# Widgets de fenêtre gérés par le runtime Tkinter
WIDGETS_PC = ("creer_fenetre", "creer_etiquette", "creer_bouton",
              "creer_champ_texte", "creer_case_a_cocher", "creer_slider",
              "creer_liste_deroulante", "lire_valeur", "changer_valeur",
              "changer_texte",
              "creer_zone_texte",
              "creer_bouton_radio",
              "lire_choix",
              "creer_liste",
              "creer_compteur",
              "creer_barre_progression",
              "creer_image",
              "creer_cadre",
              "creer_separateur",
              "creer_tableau",
              "ajouter_ligne",
              "creer_toile",
              "dessiner_ligne",
              "dessiner_rectangle",
              "dessiner_cercle",
              "dessiner_texte",
              "effacer_toile",
              "creer_menu",
              "creer_minuterie",
              "demarrer_minuterie",
              "arreter_minuterie",
              "afficher_message",
              "poser_question",
              "demander_texte",
              "choisir_fichier",
              "choisir_fichier_a_enregistrer",
              "ajouter_element",
              "vider",
              "changer_police",
              "changer_couleurs",
              "changer_taille",
              "deplacer",
              "cacher",
              "montrer",
              "activer",
              "fermer_fenetre",
              "lire_texte")

FONCTIONS_SERIE = ("port_ouvrir", "port_lire", "port_lire_ligne",
                   "port_lire_hexa", "port_ecrire", "port_fermer",
                   "ports_disponibles")
RUNTIME_SERIE = """
# ─── Port série du PC (adaptateur USB-RS232, carte…) ───
_fs_port = None

def ports_disponibles():
    try:
        from serial.tools import list_ports
        return [p.device for p in list_ports.comports()]
    except ImportError:
        print("✗ Module pyserial absent (pip install pyserial)")
        return []

def port_ouvrir(nom, vitesse=9600):
    global _fs_port
    import serial
    try:
        # accepte « COM3 », « /dev/ttyUSB0 » et les URL pyserial (loop://)
        _fs_port = serial.serial_for_url(str(nom), int(vitesse), timeout=0.1)
        return True
    except (serial.SerialException, ValueError) as e:
        print(f"✗ Port {nom} : {e}")
        print("  Ports présents :", ", ".join(ports_disponibles()) or "aucun")
        _fs_port = None
        return False

def _fs_recu():
    # Lit une rafale complète : s'arrête après 20 ms sans nouvel octet,
    # pour ne pas couper une trame en morceaux.
    import time as _t
    if _fs_port is None:
        return b""
    try:
        donnees = _fs_port.read(_fs_port.in_waiting or 1)
        while donnees:
            _t.sleep(0.02)
            suite = _fs_port.read(_fs_port.in_waiting)
            if not suite:
                break
            donnees += suite
        return donnees
    except Exception as e:
        print(f"✗ Lecture du port : {e}")
        return b""

def port_lire():
    # octets tels quels (latin-1 : un caractère par octet)
    return _fs_recu().decode("latin-1")

def port_lire_hexa():
    # ex. "02 41 42 0D" : pratique pour décoder un protocole inconnu
    return " ".join(f"{o:02X}" for o in _fs_recu())

def port_lire_ligne():
    if _fs_port is None:
        return ""
    return _fs_port.readline().decode("latin-1").rstrip("\\r\\n")

def port_ecrire(donnees):
    if _fs_port is None:
        return
    if isinstance(donnees, (list, tuple)):
        _fs_port.write(bytes(int(o) & 255 for o in donnees))
    else:
        _fs_port.write(str(donnees).encode("latin-1", "replace"))

def port_fermer():
    global _fs_port
    if _fs_port is not None:
        _fs_port.close()
        _fs_port = None
"""

FONCTIONS_SAUVEGARDE = ("sauvegarder", "charger")
RUNTIME_SAUVEGARDE = """
# ─── Sauvegarde (fichier fs_donnees.json à côté du programme) ───
import json as _fs_json
import os as _fs_os
_FS_FICHIER = _fs_os.path.join(
    _fs_os.path.dirname(_fs_os.path.abspath(__file__)), "fs_donnees.json")

def _fs_tout_charger():
    try:
        with open(_FS_FICHIER, encoding="utf-8") as f:
            return _fs_json.load(f)
    except (OSError, ValueError):
        return {}

def sauvegarder(nom, valeur):
    d = _fs_tout_charger()
    d[nom] = valeur
    with open(_FS_FICHIER + ".tmp", "w", encoding="utf-8") as f:
        _fs_json.dump(d, f, ensure_ascii=False, indent=1)
    _fs_os.replace(_FS_FICHIER + ".tmp", _FS_FICHIER)

def charger(nom, defaut=0):
    return _fs_tout_charger().get(nom, defaut)
"""

RUNTIME_GUI = """
# ─── Runtime fenêtre Français'Script (Tkinter) ───
# Le Designer construit sa vue avec CE MÊME code : ce que l'on voit dans le
# Designer est ce que l'on obtient à l'exécution.
import tkinter as _tk
from tkinter import ttk as _ttk

_fs_fenetre = None
_fs_echelle = 1.0         # écrans à 150 %, 200 % : positions agrandies
_fs_radios = {}          # groupe → variable partagée
_fs_barre_menus = None
_fs_reglages = []        # curseurs et compteurs, pour le bornier d'Établi


def _fs_declarer_reglage(w, mini, maxi, valeur, action=None):
    # un réglage porte sa plage : de quoi le piloter de l'extérieur
    _fs_reglages.append({"w": w, "mini": mini, "maxi": maxi,
                         "depart": valeur, "action": action, "nom": None})
    return w


def creer_fenetre(titre="Français'Script", largeur=520, hauteur=380,
                  couleur=None):
    global _fs_fenetre, _fs_echelle
    _fs_fenetre = _tk.Tk()
    _fs_echelle = max(1.0, round(_fs_fenetre.winfo_fpixels("1i") / 96, 2))
    _fs_fenetre.title(str(titre))
    _fs_fenetre.geometry(f"{_fs_px(largeur)}x{_fs_px(hauteur)}")
    if couleur:
        _fs_fenetre.configure(bg=couleur)
    _fs_fenetre.bind("<Destroy>", _fs_fermeture, add="+")
    return _fs_fenetre

def fermer_fenetre():
    if _fs_fenetre is not None:
        _fs_fermeture()
        _fs_fenetre.destroy()

def _fs_tk():
    if _fs_fenetre is None:
        creer_fenetre()
    return _fs_fenetre

def _fs_appel(action, *args):
    # appelle action(choix) si la fonction attend un paramètre, sinon action()
    if action is None:
        return
    n = getattr(getattr(action, "__code__", None), "co_argcount", 0)
    return action(*args[:n])

def _fs_px(n):
    return int(round(float(n) * _fs_echelle))

def _fs_placer(w, x, y, largeur=None, hauteur=None):
    opts = {}
    if largeur:
        opts["width"] = _fs_px(largeur)
    if hauteur:
        opts["height"] = _fs_px(hauteur)
    w.place(x=_fs_px(x), y=_fs_px(y), **opts)
    w._fs_geo = (x, y, largeur, hauteur)       # en unités logiques
    return w

def _fs_options(texte):
    t = str(texte)
    return [o.strip() for o in t.split(";" if ";" in t else ",") if o.strip()]

# ─── Widgets ───

def creer_etiquette(texte="", x=10, y=10, largeur=None, hauteur=None):
    w = _tk.Label(_fs_tk(), text=str(texte), anchor="w", justify="left")
    return _fs_placer(w, x, y, largeur, hauteur)

def creer_bouton(texte="OK", action=None, x=10, y=10, largeur=None,
                 hauteur=None):
    w = _tk.Button(_fs_tk(), text=str(texte),
                   command=(lambda: _fs_appel(action)) if action else None)
    return _fs_placer(w, x, y, largeur, hauteur)

def creer_champ_texte(defaut="", x=10, y=10, largeur=180, action=None):
    w = _tk.Entry(_fs_tk())
    w.insert(0, str(defaut))
    if action:
        w.bind("<Return>", lambda e: _fs_appel(action))
    return _fs_placer(w, x, y, largeur)

def creer_zone_texte(texte="", x=10, y=10, largeur=240, hauteur=100):
    w = _tk.Text(_fs_tk(), wrap="word")
    w.insert("1.0", str(texte))
    return _fs_placer(w, x, y, largeur, hauteur)

def creer_case_a_cocher(texte="", coche=False, x=10, y=10, action=None):
    var = _tk.BooleanVar(value=bool(coche))
    w = _tk.Checkbutton(_fs_tk(), text=str(texte), variable=var,
                        command=(lambda: _fs_appel(action)) if action
                        else None)
    w._fs_var = var
    return _fs_placer(w, x, y)

def creer_bouton_radio(texte="", groupe="choix", x=10, y=10, choisi=False,
                       action=None):
    var = _fs_radios.setdefault(str(groupe), _tk.StringVar(value=""))
    w = _tk.Radiobutton(_fs_tk(), text=str(texte), value=str(texte),
                        variable=var,
                        command=(lambda: _fs_appel(action, str(texte)))
                        if action else None)
    w._fs_radio = var
    if choisi:
        var.set(str(texte))
    return _fs_placer(w, x, y)

def lire_choix(groupe="choix"):
    var = _fs_radios.get(str(groupe))
    return var.get() if var is not None else ""

def creer_liste_deroulante(options="", x=10, y=10, largeur=150, action=None):
    choix = _fs_options(options)
    w = _ttk.Combobox(_fs_tk(), values=choix, state="readonly")
    if choix:
        w.set(choix[0])
    if action:
        w.bind("<<ComboboxSelected>>", lambda e: _fs_appel(action, w.get()))
    return _fs_placer(w, x, y, largeur)

def creer_liste(options="", x=10, y=10, largeur=150, hauteur=100,
                action=None):
    w = _tk.Listbox(_fs_tk(), exportselection=False)
    for o in _fs_options(options):
        w.insert("end", o)
    if action:
        w.bind("<<ListboxSelect>>", lambda e: _fs_appel(action,
                                                        lire_valeur(w)))
    return _fs_placer(w, x, y, largeur, hauteur)

def creer_compteur(mini=0, maxi=100, valeur=0, x=10, y=10, largeur=80,
                   action=None):
    w = _tk.Spinbox(_fs_tk(), from_=mini, to=maxi,
                    command=(lambda: _fs_appel(action)) if action else None)
    w.delete(0, "end")
    w.insert(0, str(valeur))
    return _fs_declarer_reglage(_fs_placer(w, x, y, largeur),
                                mini, maxi, valeur, action)

def creer_slider(mini=0, maxi=100, valeur=50, x=10, y=10, largeur=180,
                 action=None):
    w = _tk.Scale(_fs_tk(), from_=mini, to=maxi, orient="horizontal")
    w.set(valeur)
    if action:
        w.configure(command=lambda _v: _fs_appel(action))
    return _fs_declarer_reglage(_fs_placer(w, x, y, largeur),
                                mini, maxi, valeur, action)

def creer_barre_progression(maxi=100, x=10, y=10, largeur=200, valeur=0):
    w = _ttk.Progressbar(_fs_tk(), maximum=maxi, value=valeur,
                         mode="determinate")
    return _fs_placer(w, x, y, largeur)

def creer_image(fichier="", x=10, y=10):
    try:
        img = _tk.PhotoImage(file=str(fichier))
        w = _tk.Label(_fs_tk(), image=img, bd=0)
        w._fs_image = img
    except Exception:
        w = _tk.Label(_fs_tk(), text="[image : " + str(fichier) + "]",
                      relief="groove", padx=8, pady=8)
    return _fs_placer(w, x, y)

def creer_cadre(titre="", x=10, y=10, largeur=200, hauteur=120):
    w = _tk.LabelFrame(_fs_tk(), text=str(titre))
    return _fs_placer(w, x, y, largeur, hauteur)

def creer_separateur(x=10, y=10, largeur=200):
    return _fs_placer(_ttk.Separator(_fs_tk(), orient="horizontal"), x, y,
                      largeur)

def creer_tableau(colonnes="Colonne", x=10, y=10, largeur=300, hauteur=150,
                  action=None):
    noms = _fs_options(colonnes)
    w = _ttk.Treeview(_fs_tk(), columns=noms, show="headings",
                      selectmode="browse")
    for n in noms:
        w.heading(n, text=n)
        w.column(n, width=_fs_px(max(40, int(largeur) // max(1, len(noms)))),
                 stretch=True)
    if action:
        w.bind("<<TreeviewSelect>>", lambda e: _fs_appel(action,
                                                         lire_valeur(w)))
    return _fs_placer(w, x, y, largeur, hauteur)

def ajouter_ligne(tableau, valeurs):
    if isinstance(valeurs, (list, tuple)):
        vals = [str(v) for v in valeurs]
    else:
        vals = _fs_options(valeurs) if ";" in str(valeurs) else [str(valeurs)]
    tableau.insert("", "end", values=vals)

def creer_toile(x=10, y=10, largeur=240, hauteur=160, couleur="white"):
    w = _tk.Canvas(_fs_tk(), bg=couleur, highlightthickness=1,
                   highlightbackground="#999999")
    return _fs_placer(w, x, y, largeur, hauteur)

def dessiner_ligne(toile, x1, y1, x2, y2, couleur="black", epaisseur=1):
    e = _fs_echelle
    toile.create_line(x1 * e, y1 * e, x2 * e, y2 * e, fill=couleur,
                      width=epaisseur * e)

def dessiner_rectangle(toile, x, y, largeur, hauteur, couleur="black",
                       rempli=False):
    e = _fs_echelle
    toile.create_rectangle(x * e, y * e, (x + largeur) * e, (y + hauteur) * e,
                           outline=couleur, fill=couleur if rempli else "")

def dessiner_cercle(toile, x, y, rayon, couleur="black", rempli=False):
    e = _fs_echelle
    toile.create_oval((x - rayon) * e, (y - rayon) * e, (x + rayon) * e,
                      (y + rayon) * e, outline=couleur,
                      fill=couleur if rempli else "")

def dessiner_texte(toile, x, y, texte, couleur="black", taille=10):
    toile.create_text(x * _fs_echelle, y * _fs_echelle, text=str(texte),
                      fill=couleur, anchor="nw",
                      font=("Segoe UI", int(taille)))

def effacer_toile(toile):
    toile.delete("all")

# ─── Menus et minuteries ───

def creer_menu(titre="Fichier", elements="Quitter", action=None):
    global _fs_barre_menus
    fen = _fs_tk()
    if not isinstance(fen, (_tk.Tk, _tk.Toplevel)):
        return None                      # vue du Designer : menus dessinés
    if _fs_barre_menus is None:
        _fs_barre_menus = _tk.Menu(fen)
        fen.configure(menu=_fs_barre_menus)
    m = _tk.Menu(_fs_barre_menus, tearoff=0)
    for e in _fs_options(elements):
        if e == "-":
            m.add_separator()
        else:
            m.add_command(label=e, command=lambda c=e: _fs_appel(action, c))
    _fs_barre_menus.add_cascade(label=str(titre), menu=m)
    return m

_fs_minuteries = []

class _FsMinuterie:
    # le prochain tic est mémorisé pour pouvoir l'annuler : une fenêtre ne
    # doit jamais se fermer avec un rappel encore programmé
    def __init__(self, periode_ms, action, active):
        self.periode, self.action = int(periode_ms), action
        self.active, self.prochain = False, None
        _fs_minuteries.append(self)
        if active:
            self.demarrer()
    def demarrer(self):
        if not self.active:
            self.active = True
            self.prochain = _fs_tk().after(self.periode, self._tic)
    def arreter(self):
        self.active = False
        if self.prochain is not None:
            try:
                _fs_tk().after_cancel(self.prochain)
            except _tk.TclError:
                pass
            self.prochain = None
    def _tic(self):
        self.prochain = None
        if self.active:
            _fs_appel(self.action)
            if self.active:
                self.prochain = _fs_tk().after(self.periode, self._tic)

def _fs_fermeture(evenement=None):
    # fenêtre principale fermée : plus aucun rappel en attente
    if evenement is None or evenement.widget is _fs_fenetre:
        for m in _fs_minuteries:
            m.arreter()

def creer_minuterie(periode_ms=1000, action=None, active=True):
    return _FsMinuterie(periode_ms, action, active)

def demarrer_minuterie(m):
    m.demarrer()

def arreter_minuterie(m):
    m.arreter()

# ─── Boîtes de dialogue ───

def afficher_message(texte, titre="Information"):
    from tkinter import messagebox
    messagebox.showinfo(str(titre), str(texte), parent=_fs_tk())

def poser_question(texte, titre="Question"):
    from tkinter import messagebox
    return bool(messagebox.askyesno(str(titre), str(texte), parent=_fs_tk()))

def demander_texte(question, defaut=""):
    from tkinter import simpledialog
    r = simpledialog.askstring("Français'Script", str(question),
                               initialvalue=str(defaut), parent=_fs_tk())
    return "" if r is None else r

def choisir_fichier(titre="Ouvrir un fichier"):
    from tkinter import filedialog
    return filedialog.askopenfilename(title=str(titre), parent=_fs_tk()) or ""

def choisir_fichier_a_enregistrer(titre="Enregistrer sous"):
    from tkinter import filedialog
    return filedialog.asksaveasfilename(title=str(titre),
                                        parent=_fs_tk()) or ""

# ─── Lire et modifier ───

def lire_valeur(w):
    if hasattr(w, "_fs_var"):
        return w._fs_var.get()
    if hasattr(w, "_fs_radio"):
        return w._fs_radio.get() == w.cget("value")
    if isinstance(w, _tk.Text):
        return w.get("1.0", "end-1c")
    if isinstance(w, _tk.Listbox):
        sel = w.curselection()
        return w.get(sel[0]) if sel else ""
    if isinstance(w, _ttk.Treeview):
        sel = w.selection()
        return ";".join(str(v) for v in w.item(sel[0], "values")) \\
            if sel else ""
    if isinstance(w, _ttk.Progressbar):
        return w["value"]
    if isinstance(w, _tk.Spinbox):
        t = w.get()
        try:
            return int(t)
        except ValueError:
            return t
    if isinstance(w, (_ttk.Combobox, _tk.Entry)):
        return _fs_nombre(w.get())
    if isinstance(w, _tk.Scale):
        return w.get()
    return w.cget("text")

def lire_texte(w):
    # le texte tel qu'il est affiché (sans conversion en nombre)
    if isinstance(w, _tk.Text):
        return w.get("1.0", "end-1c")
    if isinstance(w, (_tk.Entry, _tk.Spinbox, _ttk.Combobox)):
        return w.get()
    if isinstance(w, (_tk.Listbox, _ttk.Treeview)):
        return str(lire_valeur(w))
    try:
        return str(w.cget("text"))
    except _tk.TclError:
        return str(lire_valeur(w))

def _fs_nombre(texte):
    # « 7 » → 7, « 3,5 » → 3.5 (virgule acceptée) ; sinon le texte tel quel
    t = str(texte).strip()
    try:
        return int(t)
    except ValueError:
        pass
    try:
        return float(t.replace(",", "."))
    except ValueError:
        return texte

def changer_valeur(w, v):
    if hasattr(w, "_fs_var"):
        w._fs_var.set(bool(v))
    elif hasattr(w, "_fs_radio"):
        if v:
            w._fs_radio.set(w.cget("value"))
    elif isinstance(w, _tk.Text):
        w.delete("1.0", "end")
        w.insert("1.0", str(v))
    elif isinstance(w, _ttk.Progressbar):
        w["value"] = v
    elif isinstance(w, (_tk.Scale, _ttk.Combobox)):
        w.set(v)
    elif isinstance(w, (_tk.Entry, _tk.Spinbox)):
        w.delete(0, "end")
        w.insert(0, str(v))
    else:
        w.configure(text=str(v))

def changer_texte(w, texte):
    if isinstance(w, (_tk.Entry, _tk.Spinbox, _tk.Text)):
        changer_valeur(w, texte)
    else:
        w.configure(text=str(texte))

def ajouter_element(w, texte):
    if isinstance(w, _tk.Listbox):
        w.insert("end", str(texte))
    elif isinstance(w, _ttk.Combobox):
        w["values"] = list(w["values"]) + [str(texte)]
    elif isinstance(w, _ttk.Treeview):
        ajouter_ligne(w, texte)
    elif isinstance(w, _tk.Text):
        w.insert("end", str(texte) + "\\n")
        w.see("end")

def vider(w):
    if isinstance(w, _tk.Listbox):
        w.delete(0, "end")
    elif isinstance(w, _ttk.Combobox):
        w["values"] = []
        w.set("")
    elif isinstance(w, _ttk.Treeview):
        w.delete(*w.get_children())
    elif isinstance(w, _tk.Text):
        w.delete("1.0", "end")
    elif isinstance(w, _tk.Canvas):
        w.delete("all")
    elif isinstance(w, _tk.Entry):
        w.delete(0, "end")

# ─── Apparence ───

def changer_police(w, taille=10, gras=False, famille="Segoe UI"):
    w.configure(font=(str(famille), int(taille), "bold" if gras else "normal"))

def changer_couleurs(w, fond=None, texte=None):
    if fond:
        w.configure(bg=fond)
    if texte:
        try:
            w.configure(fg=texte)
        except _tk.TclError:
            pass

def changer_taille(w, largeur, hauteur=None):
    x, y, _, h = getattr(w, "_fs_geo", (0, 0, None, None))
    _fs_placer(w, x, y, largeur, hauteur or h)

def deplacer(w, x, y):
    _, _, l, h = getattr(w, "_fs_geo", (0, 0, None, None))
    _fs_placer(w, x, y, l, h)

def cacher(w):
    w._fs_cache = w.place_info()
    w.place_forget()

def montrer(w):
    info = getattr(w, "_fs_cache", None)
    if info:
        w.place(**{k: v for k, v in info.items() if k in ("x", "y", "width",
                                                         "height")})

def activer(w, etat=True):
    try:
        w.configure(state="normal" if etat else "disabled")
    except _tk.TclError:
        pass

# ─── Boucle ───

def _fs_boucle_gui(fonction, periode_ms=20):
    _FsMinuterie(periode_ms, fonction, True)       # s'enregistre seule

def _fs_lancer_gui():
    if _fs_fenetre is not None:
        _fs_fenetre.mainloop()

"""


class BackendPC(BackendBase):
    """
    Backend qui compile Français'Script → Python 3.

    Mappe les fonctions natives françaises vers du Python standard.
    """

    nom = "PC"
    extension_sortie = ".py"

    # Table de correspondance : fonction FS → code Python
    FONCTIONS_MAP = {
        "afficher": "_fs_afficher",
        "demander": "_fs_demander",
        "abs": "abs",
        "min": "min",
        "max": "max",
        "attendre": "_fs_attendre",  # helper qui traduit ms → sec
        "carre": "_fs_carre",
        "racine": "_fs_racine",
        "puissance": "_fs_puissance",
        "aleatoire": "_fs_aleatoire",
    }

    # Table pour les opérateurs
    OPERATEURS_MAP = {
        "et": "and",
        "ou": "or",
        "non": "not",
    }

    def __init__(self, cible):
        super().__init__(cible)
        self.indentation = 0

    def compiler(self, programme: Programme) -> ResultatCompilation:
        """Compile un programme AST en code Python."""
        resultat = ResultatCompilation(succes=True, extension=".py")

        try:
            self._variables_programme = variables_programme(programme)
            fonctions = self._generer_fonctions(programme)
            # Runtime Tkinter uniquement si le programme crée des widgets
            self.utilise_gui = any(f"{w}(" in fonctions
                                   for w in WIDGETS_PC)
            code = self._generer_prelude(programme)
            if self.utilise_gui:
                code += RUNTIME_GUI
            # Des réglages à l'écran : ils deviennent pilotables de l'extérieur
            self.utilise_bornier = self.utilise_gui and any(
                f"{f}(" in fonctions for f in FONCTIONS_BORNIER)
            if self.utilise_bornier:
                code += RUNTIME_BORNIER
            if any(f"{f}(" in fonctions for f in FONCTIONS_SERIE):
                code += RUNTIME_SERIE
            if any(f"{f}(" in fonctions for f in FONCTIONS_SAUVEGARDE):
                code += RUNTIME_SAUVEGARDE
            code += self._generer_constantes(programme)
            code += fonctions
            code += self._generer_main(programme)

            resultat.code_source = code
            resultat.metadonnees = {
                "lignes": len(code.splitlines()),
                "cible": self.cible.nom,
                "backend": self.nom,
            }
        except Exception as e:
            resultat.ajouter_erreur(f"Erreur de compilation : {e}")
            import traceback
            resultat.ajouter_erreur(traceback.format_exc())

        return resultat

    def flasher(self, resultat: ResultatCompilation) -> bool:
        """Pour PC, pas de flashage — le script Python est directement exécutable."""
        return True

    # ─────────────────────────────────────────────────────────────
    # Génération du code
    # ─────────────────────────────────────────────────────────────

    def _generer_prelude(self, programme: Programme) -> str:
        """En-tête du fichier Python."""
        return f'''#!/usr/bin/env python3
"""
Généré par Français'Script 10
Cible : {self.cible.nom}
Backend : PC (Python 3)
"""

import time
import math
import random

# Constantes système
SORTIE = "sortie"
ENTREE = "entree"
vrai = True
faux = False


# ─── Helpers Français'Script ───

def _fs_texte(x):
    # vrai / faux écrits en français
    if x is True:
        return "vrai"
    if x is False:
        return "faux"
    return str(x)

def _fs_afficher(*valeurs):
    print(*[_fs_texte(v) for v in valeurs])

def _fs_plus(a, b):
    # texte + nombre (variables) : le nombre est écrit en texte
    if isinstance(a, str) or isinstance(b, str):
        return _fs_texte(a) + _fs_texte(b)
    return a + b

def _fs_attendre(ms):
    """attendre(ms) : pause en millisecondes."""
    time.sleep(ms / 1000)

def _fs_carre(x):
    return x * x

def _fs_racine(x):
    return math.sqrt(x)

def _fs_puissance(x, n):
    return x ** n

def _fs_aleatoire(mini=0, maxi=100):
    return random.randint(mini, maxi)

def _fs_demander(question=""):
    """Réponse tapée : un nombre si c'en est un (« 3,5 » donne 3.5)."""
    r = input(question)
    t = r.strip().replace(",", ".")
    try:
        return int(t)
    except ValueError:
        try:
            return float(t)
        except ValueError:
            return r


# ═════════════════════════════════════════════════════════
#   PROGRAMME COMPILÉ
# ═════════════════════════════════════════════════════════

'''

    def _generer_constantes(self, programme: Programme) -> str:
        """Génère les déclarations de constantes globales."""
        if not programme.constantes:
            return ""

        lignes = ["# Constantes globales"]
        for nom, valeur in programme.constantes.items():
            code_valeur = self._generer_expression(valeur)
            lignes.append(f"{nom} = {code_valeur}")
        return "\n".join(lignes) + "\n\n"

    def _generer_fonctions(self, programme: Programme) -> str:
        """Génère toutes les fonctions."""
        parts = []
        for fonction in programme.fonctions:
            parts.append(self._generer_fonction(fonction))
        return "\n".join(parts)

    def _generer_fonction(self, fonction: DefinitionFonction) -> str:
        """Génère une fonction Python."""
        params = ", ".join(fonction.parametres)
        entete = f"def {fonction.nom}({params}):"

        if not fonction.corps:
            return f"{entete}\n    pass\n\n"

        corps_lignes = []
        glob = declaration_globale(fonction, self._variables_programme)
        if glob:
            corps_lignes.append(f"    {glob}")
        for instr in fonction.corps:
            corps_lignes.append(self._generer_instruction(instr, indent=1))

        return f"{entete}\n{chr(10).join(corps_lignes)}\n\n"

    def _generer_main(self, programme: Programme) -> str:
        """
        Génère le bloc if __name__ == '__main__' qui appelle
        au_demarrage() et éventuellement une boucle au_toujours().
        """
        if not (programme.a_demarrage() or programme.a_boucle()):
            return ""

        lignes = ["", "", "if __name__ == '__main__':"]

        if programme.a_demarrage():
            lignes.append("    au_demarrage()")

        if getattr(self, "utilise_gui", False):
            # Fenêtre : la boucle au_toujours() tourne via after()
            # pour ne pas bloquer l'interface.
            if programme.a_boucle():
                lignes.append("    _fs_boucle_gui(au_toujours)")
            if getattr(self, "utilise_bornier", False):
                lignes.append("    _fs_bornier_brancher()")
            lignes.append("    _fs_lancer_gui()")
            return "\n".join(lignes) + "\n"

        if programme.a_boucle():
            lignes.append("    try:")
            lignes.append("        while True:")
            lignes.append("            au_toujours()")
            lignes.append("    except KeyboardInterrupt:")
            lignes.append("        print('\\nArrêt du programme.')")

        return "\n".join(lignes) + "\n"

    # ─────────────────────────────────────────────────────────────
    # Génération des instructions
    # ─────────────────────────────────────────────────────────────

    def _indent(self, niveau: int) -> str:
        return "    " * niveau

    def _generer_instruction(self, instr: Instruction, indent: int = 0) -> str:
        """Une instruction ; repère la ligne source (« # @L12 ») quand le
        mode pas à pas le demande (attribut marquer_lignes)."""
        code = self._generer_instruction_brute(instr, indent)
        n = getattr(instr, "ligne", 0)
        if getattr(self, "marquer_lignes", False) and n:
            premiere, _, reste = code.partition("\n")
            code = f"{premiere}  # @L{n}" + ("\n" + reste if reste else "")
        return code

    def _generer_instruction_brute(self, instr: Instruction,
                                   indent: int = 0) -> str:
        """Dispatch selon le type d'instruction."""
        if isinstance(instr, Assignation):
            valeur = self._generer_expression(instr.valeur)
            return f"{self._indent(indent)}{instr.cible} = {valeur}"

        elif isinstance(instr, Si):
            return self._generer_si(instr, indent)

        elif isinstance(instr, TantQue):
            return self._generer_tantque(instr, indent)

        elif isinstance(instr, Pour):
            return self._generer_pour(instr, indent)

        elif isinstance(instr, Retour):
            if instr.valeur:
                v = self._generer_expression(instr.valeur)
                return f"{self._indent(indent)}return {v}"
            return f"{self._indent(indent)}return"

        elif isinstance(instr, ExpressionInstruction):
            expr = self._generer_expression(instr.expression)
            return f"{self._indent(indent)}{expr}"

        else:
            return f"{self._indent(indent)}# instr inconnue : {type(instr).__name__}"

    def _generer_si(self, instr: Si, indent: int) -> str:
        cond = self._generer_expression(instr.condition)
        lignes = [f"{self._indent(indent)}if {cond}:"]

        if not instr.corps_si:
            lignes.append(f"{self._indent(indent+1)}pass")
        else:
            for i in instr.corps_si:
                lignes.append(self._generer_instruction(i, indent+1))

        if instr.corps_sinon:
            lignes.append(f"{self._indent(indent)}else:")
            for i in instr.corps_sinon:
                lignes.append(self._generer_instruction(i, indent+1))

        return "\n".join(lignes)

    def _generer_tantque(self, instr: TantQue, indent: int) -> str:
        cond = self._generer_expression(instr.condition)
        lignes = [f"{self._indent(indent)}while {cond}:"]

        if not instr.corps:
            lignes.append(f"{self._indent(indent+1)}pass")
        else:
            for i in instr.corps:
                lignes.append(self._generer_instruction(i, indent+1))

        return "\n".join(lignes)

    def _generer_pour(self, instr: Pour, indent: int) -> str:
        debut = self._generer_expression(instr.debut)
        fin = self._generer_expression(instr.fin)
        # fin incluse : borne selon le signe du pas
        from .backend_base import borne_pour
        pas = self._generer_expression(instr.pas) if instr.pas else None
        fin_py = borne_pour(fin, instr.pas, pas)

        if instr.pas:
            entete = f"for {instr.variable} in range({debut}, {fin_py}, {pas}):"
        else:
            entete = f"for {instr.variable} in range({debut}, {fin_py}):"

        lignes = [f"{self._indent(indent)}{entete}"]

        if not instr.corps:
            lignes.append(f"{self._indent(indent+1)}pass")
        else:
            for i in instr.corps:
                lignes.append(self._generer_instruction(i, indent+1))

        return "\n".join(lignes)

    # ─────────────────────────────────────────────────────────────
    # Génération des expressions
    # ─────────────────────────────────────────────────────────────

    def _generer_expression(self, expr: Expression) -> str:
        """Dispatch selon le type d'expression."""
        if isinstance(expr, Nombre):
            return str(expr.valeur)

        elif isinstance(expr, Chaine):
            return litteral_texte(expr.valeur)

        elif isinstance(expr, Booleen):
            return "True" if expr.valeur else "False"

        elif isinstance(expr, Identifiant):
            return expr.nom

        elif isinstance(expr, OpBinaire):
            gauche = self._generer_expression(expr.gauche)
            droite = self._generer_expression(expr.droite)
            op = self.OPERATEURS_MAP.get(expr.operateur, expr.operateur)
            # Cas spécial : concaténation avec + où un côté est une chaîne
            # → force str() sur les deux côtés (comme le fait Français'Script)
            if expr.operateur == "+" and self._contient_chaine(expr):
                return f"(_fs_texte({gauche}) + _fs_texte({droite}))"
            if expr.operateur == "+" and not (self._numerique(expr.gauche)
                                              and self._numerique(expr.droite)):
                # une variable (ou un appel) : texte ou nombre, décidé à
                # l'exécution
                return f"_fs_plus({gauche}, {droite})"
            return f"({gauche} {op} {droite})"

        elif isinstance(expr, OpUnaire):
            operande = self._generer_expression(expr.operande)
            op = self.OPERATEURS_MAP.get(expr.operateur, expr.operateur)
            if expr.operateur == "non":
                return f"(not {operande})"
            return f"({op}{operande})"

        elif isinstance(expr, AppelFonction):
            nom_py = self.FONCTIONS_MAP.get(expr.nom, expr.nom)
            args = ", ".join(self._generer_expression(a) for a in expr.arguments)
            return f"{nom_py}({args})"

        elif isinstance(expr, Liste):
            elts = ", ".join(self._generer_expression(e) for e in expr.elements)
            return f"[{elts}]"

        elif isinstance(expr, AccesIndex):
            conteneur = self._generer_expression(expr.conteneur)
            index = self._generer_expression(expr.index)
            return f"{conteneur}[{index}]"

        else:
            return f"None  # expr inconnue: {type(expr).__name__}"

    def _numerique(self, e) -> bool:
        """Expression visiblement numérique (nombre, calcul de nombres)."""
        if isinstance(e, Nombre):
            return True
        if isinstance(e, OpUnaire):
            return e.operateur == "-" and self._numerique(e.operande)
        if isinstance(e, OpBinaire) and e.operateur in ("-", "*", "/", "%"):
            return True                      # jamais une concaténation
        if isinstance(e, AppelFonction) and e.nom in (
                "lire_adc", "lire_pin", "lire_comptage", "abs", "min", "max",
                "carre", "racine", "puissance", "aleatoire"):
            return True
        return False

    def _contient_chaine(self, expr) -> bool:
        """Détecte si un OpBinaire + contient une chaîne (pour str() auto)."""
        def est_chaine(e):
            if isinstance(e, Chaine):
                return True
            if isinstance(e, OpBinaire) and e.operateur == "+":
                return est_chaine(e.gauche) or est_chaine(e.droite)
            return False
        return est_chaine(expr.gauche) or est_chaine(expr.droite)


if __name__ == "__main__":
    from ..noyau.parseur import parser

    # Test de compilation vers PC
    SOURCE = """
#cible PC

MESSAGE = "Bonjour le monde !"

fonction saluer(nom)
    afficher(MESSAGE)
    afficher("Salut " + nom)
    retourner 42
fin

fonction au_demarrage()
    afficher("=== Démarrage ===")
    x = saluer("Fabrice")
    afficher("Résultat : " + x)

    pour i de 1 à 5 faire
        afficher("Itération " + i)
    fin

    si x > 40 alors
        afficher("Grand !")
    sinon
        afficher("Petit.")
    fin
fin
"""

    print("═" * 60)
    print("  TEST COMPILATION VERS PC")
    print("═" * 60)

    programme = parser(SOURCE)

    from ..noyau.cible import obtenir_cible
    cible = obtenir_cible("PC")
    backend = BackendPC(cible)
    resultat = backend.compiler(programme)

    if resultat.succes:
        print(f"\n✓ Compilation réussie ({resultat.metadonnees['lignes']} lignes)\n")
        print("─" * 60)
        print(resultat.code_source)
        print("─" * 60)
    else:
        print(f"\n✗ Erreurs :")
        for e in resultat.erreurs:
            print(f"   {e}")
