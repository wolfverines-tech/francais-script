"""
Tests du Designer de fenêtres (façon Visual Basic) et de l'aller-retour
=========================================================================

    python -m fs_v8.tests.test_designer
"""
from __future__ import annotations

import inspect
import os
import unittest
from pathlib import Path

from ..designer_modele import (CATALOGUE, DEBUT, FIN, lire_interface,
                               integrer, generer_bloc)
from ..backends.backend_pc import RUNTIME_GUI
from ..noyau.parseur import parser
from ..noyau.validation import valider
from ..noyau.cible import obtenir_cible
from ..backends.backend_base import obtenir_backend

EXEMPLES = Path(__file__).parent.parent / "exemples"


def compiler(code):
    prog = parser(code)
    rapport = valider(prog)
    assert rapport.valide(), [str(e) for e in rapport.erreurs()]
    res = obtenir_backend(obtenir_cible("PC")).compiler(prog)
    assert res.succes, res.erreurs
    return res.code_source


def hors_bloc(code):
    return code.split(DEBUT)[0] + code.split(FIN)[1]


def _affichage():
    if os.environ.get("FS_TEST_ISOLE"):
        return True          # déjà vérifié par le processus parent : une
    try:                     # seule fenêtre Tk par processus
        import tkinter
        tkinter.Tk().destroy()
        return True
    except Exception:
        return False


AFFICHAGE = _affichage()


def isole(methode):
    """Exécute un test graphique dans son propre processus Python.

    Plusieurs fenêtres Tk successives dans un même processus peuvent faire
    paniquer Tcl sous Windows (plantage intermittent) ; l'IDE, lui, lance
    toujours les programmes dans un processus séparé : on fait pareil."""
    import functools
    import subprocess
    import sys

    @functools.wraps(methode)
    def enveloppe(self):
        if os.environ.get("FS_TEST_ISOLE") == methode.__qualname__:
            return methode(self)
        env = dict(os.environ, FS_TEST_ISOLE=methode.__qualname__,
                   PYTHONIOENCODING="utf-8")
        module = Path(methode.__code__.co_filename).stem   # test_montage…
        nom = f"fs_v8.tests.{module}.{methode.__qualname__}"
        r = subprocess.run([sys.executable, "-m", "unittest", nom],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=env, timeout=180)
        self.assertEqual(r.returncode, 0,
                         f"{nom} (processus isolé) :\n{r.stderr[-3000:]}")
    return enveloppe


class TestCatalogue(unittest.TestCase):

    def test_defauts_identiques_au_runtime(self):
        """Un argument omis, relu puis réécrit, ne change rien."""
        rt = {}
        exec(RUNTIME_GUI, rt)
        for t in CATALOGUE.values():
            with self.subTest(fonction=t.fonction):
                params = list(inspect.signature(rt[t.fonction]).parameters
                              .values())
                self.assertEqual(len(params), len(t.args))
                for (cle, sorte, defaut), p in zip(t.args, params):
                    self.assertEqual(defaut, p.default, f"{t.fonction}.{cle}")

    def test_toutes_les_fonctions_sont_declarees(self):
        natives = set(obtenir_cible("PC").fonctions_natives())
        for t in CATALOGUE.values():
            self.assertIn(t.fonction, natives)
        for n in ("lire_texte", "lire_choix", "ajouter_element", "vider",
                  "afficher_message", "poser_question", "changer_police",
                  "fermer_fenetre", "dessiner_cercle", "arreter_minuterie"):
            self.assertIn(n, natives)


class TestAllerRetour(unittest.TestCase):

    def test_tous_les_widgets(self):
        lec = lire_interface("#cible PC\n")
        self.assertEqual(lec.mode, "vide")
        for g in CATALOGUE:
            lec.ui.nouvel_element(g, 20, 20)
        code = integrer("#cible PC\n", lec.ui, lec)
        compiler(code)
        lec2 = lire_interface(code)
        self.assertEqual(lec2.mode, "bloc")
        self.assertEqual([e.genre for e in lec2.ui.elements],
                         [e.genre for e in lec.ui.elements])
        # relire / réécrire sans rien changer : texte identique
        self.assertEqual(integrer(code, lec2.ui, lec2), code)

    def test_modifier_un_widget_ne_touche_que_le_bloc(self):
        src = (EXEMPLES / "calculatrice_fenetre.fsp").read_text(
            encoding="utf-8")
        lec = lire_interface(src)
        self.assertEqual(len(lec.ui.elements), 18)
        egal = next(e for e in lec.ui.elements if e.nom == "touche_egal")
        egal.props["x"] = 200
        egal.police = (22, True)
        code = integrer(src, lec.ui, lec)
        self.assertEqual(hors_bloc(code), hors_bloc(src))
        self.assertIn("touche_egal = creer_bouton(\"=\", au_egal, 200,", code)
        self.assertIn("changer_police(touche_egal, 22, vrai)", code)
        compiler(code)

    def test_ancien_programme_converti_sans_perte(self):
        src = ('#cible PC\n\nfonction au_demarrage()\n'
               '    creer_fenetre("Test", 300, 200)\n'
               '    niveau = creer_slider(0, 10, 3, 20, 20, 200, au_glisser)\n'
               '    info = creer_etiquette("?", 20, 80)\n'
               '    au_glisser()\nfin\n\n'
               'fonction au_glisser()\n'
               '    changer_texte(info, "Niveau : " + lire_valeur(niveau))\n'
               'fin\n')
        lec = lire_interface(src)
        self.assertEqual(lec.mode, "ancien")
        code = integrer(src, lec.ui, lec)
        compiler(code)
        dem = code.split("fonction au_demarrage()")[1].split("\nfin")[0]
        self.assertEqual([l.strip() for l in dem.splitlines() if l.strip()],
                         ["creer_interface()", "au_glisser()"])
        self.assertIn("fonction au_glisser()", code)

    def test_instruction_non_representable_conservee(self):
        lec = lire_interface("#cible PC\n")
        lec.ui.nouvel_element("bouton", 10, 10)
        code = integrer("#cible PC\n", lec.ui, lec)
        code = code.replace("    creer_fenetre(",
                            '    TITRE = "Réglages"\n    creer_fenetre(')
        lec = lire_interface(code)
        self.assertEqual([l.strip() for l in lec.ui.conservees],
                         ['TITRE = "Réglages"'])
        code2 = integrer(code, lec.ui, lec)
        self.assertIn('TITRE = "Réglages"', code2)
        compiler(code2)

    def test_evenements_crees_mais_jamais_reecrits(self):
        lec = lire_interface("#cible PC\n")
        b = lec.ui.nouvel_element("bouton", 10, 10)
        m = lec.ui.nouvel_element("menu")
        code = integrer("#cible PC\n", lec.ui, lec)
        self.assertIn(f"fonction au_clic_{b.nom}()", code)
        self.assertIn(f"fonction au_menu_{m.nom}(choix)", code)
        code = code.replace(f'afficher("{b.nom} : clic")',
                            'afficher("mon code")')
        lec = lire_interface(code)
        lec.ui.elements[0].props["x"] = 50
        code2 = integrer(code, lec.ui, lec)
        self.assertIn('afficher("mon code")', code2)
        self.assertEqual(code2.count(f"fonction au_clic_{b.nom}()"), 1)

    def test_texte_avec_guillemets(self):
        lec = lire_interface("#cible PC\n")
        e = lec.ui.nouvel_element("etiquette", 10, 10)
        e.props["texte"] = 'Il a dit "bonjour"\net partit'
        code = integrer("#cible PC\n", lec.ui, lec)
        compiler(code)
        self.assertEqual(lire_interface(code).ui.elements[0].props["texte"],
                         'Il a dit "bonjour"\net partit')

    def test_programme_errone_refuse(self):
        with self.assertRaises(ValueError):
            lire_interface("#cible PC\nfonction au_demarrage(\n")


def executer_programme(code_fs, essais):
    """Compile le programme et l'exécute COMME L'IDE : dans son propre
    processus, une seule fenêtre Tk. `essais` est du code Python joué dans
    ce processus une fois la fenêtre ouverte ; il remplit la liste
    `resultat`, renvoyée ici."""
    import json
    import subprocess
    import sys
    import tempfile
    import textwrap
    py = compiler(code_fs)
    harnais = ("def _fs_essais():\n"
               "    resultat = []\n"
               + textwrap.indent(textwrap.dedent(essais), "    ")
               + "\n    print('RESULTAT:' + __import__('json').dumps("
                 "resultat, ensure_ascii=False))\n"
                 "    _fs_fenetre.destroy()\n\n")
    py = harnais + py.replace(
        "_fs_lancer_gui()\n",
        "_fs_fenetre.after(200, _fs_essais)\n    _fs_lancer_gui()\n")
    chemin = os.path.join(tempfile.mkdtemp(), "prog.py")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(py)
    r = subprocess.run([sys.executable, chemin], capture_output=True,
                       text=True, encoding="utf-8", errors="replace",
                       timeout=60, env=dict(os.environ,
                                            PYTHONIOENCODING="utf-8"))
    ligne = next((l for l in r.stdout.splitlines()
                  if l.startswith("RESULTAT:")), None)
    assert r.returncode == 0 and ligne, r.stderr[-2000:]
    return json.loads(ligne[len("RESULTAT:"):])


@unittest.skipUnless(AFFICHAGE, "pas d'affichage graphique")
class TestExecution(unittest.TestCase):

    def test_calculatrice(self):
        src = (EXEMPLES / "calculatrice_fenetre.fsp").read_text(
            encoding="utf-8")
        essais = """
            import tkinter
            touches = {w.cget("text"): w for w in _fs_fenetre.winfo_children()
                       if isinstance(w, tkinter.Button)}
            for seq in ("7 × 6 =", "1 0 ÷ 4 =", "2 + 3 × 4 =", "1 , 5 + 2 ="):
                touches["C — effacer"].invoke()
                for t in seq.split():
                    touches[t].invoke()
                resultat.append(ecran.get())
        """
        self.assertEqual(executer_programme(src, essais),
                         ["42", "2.5", "20", "3.5"])

    def test_champ_numerique(self):
        src = ('#cible PC\nfonction au_demarrage()\n'
               '    creer_fenetre("x", 200, 100)\n'
               '    champ = creer_champ_texte("7", 10, 10)\nfin\n'
               'fonction double()\n    retourner lire_valeur(champ) * 2\nfin\n'
               'fonction brut()\n    retourner lire_texte(champ) + "0"\nfin\n')
        self.assertEqual(executer_programme(
            src, "resultat += [double(), brut()]"), [14, "70"])

    def test_tous_les_widgets_a_l_execution(self):
        lec = lire_interface("#cible PC\n")
        for g in CATALOGUE:
            lec.ui.nouvel_element(g, 20, 20)
        code = integrer("#cible PC\n", lec.ui, lec)
        n = executer_programme(
            code, "resultat.append(len(_fs_fenetre.winfo_children()))")[0]
        visuels = sum(1 for t in CATALOGUE.values() if t.visuel)
        self.assertGreaterEqual(n, visuels)


@unittest.skipUnless(AFFICHAGE, "pas d'affichage graphique")
class TestDesignerGraphique(unittest.TestCase):

    @isole
    def test_ouvrir_deplacer_double_clic(self):
        from ..designer_fenetre import DesignerFenetre
        src = (EXEMPLES / "calculatrice_fenetre.fsp").read_text(
            encoding="utf-8")
        codes, sauts = [], []
        d = DesignerFenetre(on_code_change=codes.append,
                            on_aller_au_code=lambda n, c: sauts.append(n))
        try:
            self.assertIsNone(d.charger_code(src))
            self.assertEqual(len(d.widgets), 18)
            e = next(x for x in d.ui.elements if x.nom == "touche_egal")
            d.selectionner(e)
            d._prop(e, "x", "140", int)
            self.assertEqual(hors_bloc(codes[-1]), hors_bloc(src))
            nouveau = d.ajouter("liste")
            self.assertIn(f"{nouveau.nom} = creer_liste(", codes[-1])
            d._double(nouveau)
            self.assertEqual(sauts, [f"au_choix_{nouveau.nom}"])
            self.assertIn(f"fonction au_choix_{nouveau.nom}(choix)", codes[-1])
            compiler(codes[-1])
        finally:
            d.racine.destroy()

    @isole
    def test_programme_errone_non_modifie(self):
        from ..designer_fenetre import DesignerFenetre
        codes = []
        d = DesignerFenetre(on_code_change=codes.append)
        try:
            self.assertIsNotNone(d.charger_code("#cible PC\nfonction x(\n"))
            d.ajouter("bouton")
            self.assertEqual(codes, [])
        finally:
            d.racine.destroy()


ECRAN = EXEMPLES / "ecran_jc3248.fsp"


class TestCatalogueEcran(unittest.TestCase):
    """Designer d'écran : défauts du catalogue = défauts du runtime ESP32."""

    def test_defauts_identiques_au_runtime(self):
        import ast
        from ..designer_ecran import CATALOGUE_ECRAN
        from ..backends import backend_esp32 as b
        source = "\n".join(v for v in b.RUNTIME_ESP32.values()
                           if isinstance(v, str))
        definitions = {}
        for bloc in source.split("\ndef ")[1:]:
            entete = "def " + bloc.split(":\n")[0] + ":\n    pass\n"
            try:
                f = ast.parse(entete).body[0]
            except SyntaxError:
                continue
            defauts = [ast.literal_eval(d) for d in f.args.defaults]
            noms = [a.arg for a in f.args.args]
            definitions[f.name] = dict(zip(noms[len(noms) - len(defauts):],
                                           defauts))
        correspondance = {"etiquette": "_fs_etiquette", "bouton": "_fs_bouton",
                          "slider": "_fs_slider", "switch": "_fs_switch",
                          "jauge": "_fs_jauge", "barre": "_fs_barre",
                          "voyant": "_fs_voyant", "carte": "_fs_carte"}
        for genre, (fonction, args, _) in CATALOGUE_ECRAN.items():
            with self.subTest(genre=genre):
                runtime = definitions[correspondance[genre]]
                noms_runtime = list(runtime)
                self.assertEqual([c for c, _, _ in args], noms_runtime[
                    len(noms_runtime) - len(args):] if len(args) <= len(
                        noms_runtime) else None)
                for cle, sorte, defaut in args:
                    self.assertEqual(defaut, runtime[cle], f"{genre}.{cle}")


@unittest.skipUnless(AFFICHAGE, "pas d'affichage graphique")
class TestDesignerEcran(unittest.TestCase):

    def ouvrir(self):
        from ..designer_ecran import DesignerEcran
        codes, sauts = [], []
        d = DesignerEcran(on_code_change=codes.append,
                          on_aller_au_code=lambda n, c: sauts.append(n))
        return d, codes, sauts

    def compiler_ecran(self, code):
        prog = parser(code)
        res = obtenir_backend(obtenir_cible("ESP32-JC3248W535")).compiler(
            prog)
        self.assertTrue(res.succes, res.erreurs)
        return res.code_source

    @isole
    def test_ouvrir_et_lire_n_ecrivent_rien(self):
        d, codes, _ = self.ouvrir()
        try:
            self.assertIsNone(d.charger_code(ECRAN.read_text(
                encoding="utf-8")))
            self.assertEqual(len(d.widgets), 11)
            self.assertEqual(codes, [])
        finally:
            d.racine.destroy()

    @isole
    def test_conversion_sans_perte(self):
        from ..simulateur_ecran import Simulateur
        src = ECRAN.read_text(encoding="utf-8")
        d, codes, sauts = self.ouvrir()
        try:
            d.charger_code(src)
            d.selection = next(w for w in d.widgets if w.nom == "jauge")
            d._maj("x", "100")
            code = codes[-1]
            dem = code.split("fonction au_demarrage()")[1].split("\nfin")[0]
            self.assertEqual([l.strip() for l in dem.splitlines()
                              if l.strip()], ["creer_interface()", "tops = 0"])
            for f in ("au_go", "au_blackout", "au_changement_niveau"):
                self.assertEqual(code.count(f"fonction {f}()"), 1)
            # même écran à l'exécution (hors déplacement de la jauge)
            d._maj("x", "90")
            ecrans = []
            for c in (src, codes[-1]):
                sim = Simulateur(sortie=lambda m: None)
                self.assertIsNone(sim.construire(self.compiler_ecran(c)))
                ecrans.append(sorted((o.genre, str(getattr(o, "texte", "")))
                                     for o in sim.ecran.enfants))
            self.assertEqual(ecrans[0], ecrans[1])
            # relire / réécrire : rien ne change
            n = len(codes)
            d.charger_code(codes[-1])
            d.mettre_a_jour()
            self.assertEqual(len(codes), n)
            # guillemets et action vers le code
            d.selection = next(w for w in d.widgets if w.genre == "etiquette")
            d._maj("texte", 'Il a dit "OK"')
            d.charger_code(codes[-1])
            self.assertIn('Il a dit "OK"',
                          [w.props.get("texte") for w in d.widgets])
            d.selection = next(w for w in d.widgets if w.genre == "bouton")
            d.aller_au_code()
            self.assertEqual(sauts, ["au_go"])
        finally:
            d.racine.destroy()

    @isole
    def test_programme_errone_non_modifie(self):
        d, codes, _ = self.ouvrir()
        try:
            self.assertIsNotNone(d.charger_code(
                "#cible ESP32-JC3248W535\nfonction x(\n"))
            d.ajouter("bouton")
            self.assertEqual(codes, [])
        finally:
            d.racine.destroy()


if __name__ == "__main__":
    unittest.main(verbosity=2)
