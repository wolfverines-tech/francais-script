"""
Tests écran tactile (LVGL), simulateur et portée des variables
===============================================================

Sans carte et sans fenêtre : le simulateur exécute le MicroPython
généré avec une imitation stricte de LVGL 9.

    python -m fs_v8.tests.test_ecran
"""
from __future__ import annotations

import re
import time
import unittest
from pathlib import Path

from ..noyau.parseur import parser
from ..noyau.validation import valider
from ..noyau.cible import obtenir_cible
from ..backends.backend_base import obtenir_backend
from ..backends.backend_esp32 import RUNTIME_ESP32, BROCHES_BUS
from ..backends import carte_jc3248
from ..simulateur_ecran import Simulateur

JC = "ESP32-JC3248W535"
EXEMPLES = Path(__file__).parent.parent / "exemples"

# Méthodes et constantes LVGL vérifiées une à une dans les en-têtes C de
# LVGL 9.2.2 (lv_slider.h, lv_arc.h, lv_obj.h…) et dans le lv_conf.h du
# firmware. Tout nouvel appel doit être vérifié AVANT d'être ajouté ici.
METHODES_VERIFIEES = {
    "add_event_cb", "add_state", "arc", "bar", "button", "center",
    "display_get_default",
    "color_hex", "get_text", "get_value", "has_state", "label", "led",
    "obj", "off", "on", "remove_flag", "remove_state", "screen_active",
    "set_bg_angles", "set_color", "set_pos", "set_range", "set_rotation",
    "set_size", "set_style_bg_color", "set_style_bg_opa",
    "set_style_border_width", "set_style_radius", "set_style_text_color",
    "set_style_text_font", "set_text", "set_value", "slider", "switch",
}
CONSTANTES_VERIFIEES = {
    "ANIM.OFF", "EVENT.CLICKED", "EVENT.VALUE_CHANGED", "STATE.CHECKED",
    "obj.FLAG.CLICKABLE", "obj.FLAG.SCROLLABLE", "PART.KNOB",
    "font_montserrat_12", "font_montserrat_14", "font_montserrat_16",
}


def compiler(source, cible=JC):
    prog = parser(source)
    rapport = valider(prog)
    assert rapport.valide(), [str(e) for e in rapport.erreurs()]
    res = obtenir_backend(obtenir_cible(cible)).compiler(prog)
    assert res.succes, res.erreurs
    return res.code_source


def simuler(code, attente=0.4):
    journal = []
    sim = Simulateur(sortie=journal.append)
    sim.lancer(code)
    time.sleep(attente)
    return sim, journal


def widgets(sim, genre):
    return [o for o in sim.ecran.enfants if o.genre == genre]


class TestRuntimeLVGL(unittest.TestCase):

    def setUp(self):
        self.code = RUNTIME_ESP32["ecran"].format(**BROCHES_BUS["defaut"])

    def test_seulement_des_methodes_verifiees(self):
        methodes = set(re.findall(r"[a-z_]\.(\w+)\(", self.code))
        methodes -= {"get", "replace", "items", "TaskHandler"}
        self.assertEqual(methodes - METHODES_VERIFIEES, set())

    def test_seulement_des_constantes_verifiees(self):
        consts = set(re.findall(
            r"lv\.((?:obj\.)?[A-Z]+\.[A-Z_]+|font_\w+)", self.code))
        self.assertEqual(consts - CONSTANTES_VERIFIEES, set())

    def test_pas_de_police_absente_du_firmware(self):
        self.assertIsNone(re.search(r"montserrat_(?!1[246]\b)\d+", self.code))


class TestSimulateurStrict(unittest.TestCase):
    """Le simulateur refuse ce que la carte refuserait."""

    def erreur(self, code):
        sim, journal = simuler("import lvgl as lv\n" + code, 0.25)
        sim.arreter()
        return journal[-1] if journal else ""

    def test_refus(self):
        cas = {
            "s = lv.slider(lv.screen_active())\ns.set_value(5)": "anim",
            "a = lv.arc(lv.screen_active())\na.set_value(5, lv.ANIM.OFF)":
                "positional",
            "f = lv.font_montserrat_24": "font_montserrat_24",
            "b = lv.btn(lv.screen_active())": "btn",
        }
        for code, attendu in cas.items():
            with self.subTest(code=code):
                self.assertIn(attendu, self.erreur(code))

    def test_code_correct(self):
        sim, journal = simuler(
            "import lvgl as lv\ns = lv.slider(lv.screen_active())\n"
            "s.set_value(7, lv.ANIM.OFF)\nprint(s.get_value())", 0.25)
        sim.arreter()
        self.assertEqual(journal, ["7"])


class TestExempleEcran(unittest.TestCase):
    """L'exemple livré fonctionne de bout en bout dans le simulateur."""

    def test_tableau_de_bord(self):
        code = compiler((EXEMPLES / "ecran_jc3248.fsp")
                        .read_text(encoding="utf-8"))
        sim, journal = simuler(code)
        try:
            arc, = widgets(sim, "arc")
            led, = widgets(sim, "led")
            slider, = widgets(sim, "slider")
            switch, = widgets(sim, "switch")
            bouton, = widgets(sim, "button")
            self.assertEqual(arc.valeur, 40)
            slider.valeur = 75
            sim._emettre(slider, 35)
            for _ in range(3):
                sim._emettre(bouton, 10)
            time.sleep(0.3)
            self.assertEqual(arc.valeur, 75)
            self.assertIn("Tops : 3", [o.texte for o in
                                       widgets(sim, "label")])
            switch.etats.add(1)
            sim._emettre(switch, 35)
            time.sleep(0.3)
            self.assertEqual(arc.valeur, 0)
            self.assertTrue(led.allumee)
            self.assertEqual(journal, ["GO n°1", "GO n°2", "GO n°3",
                                       "Blackout !"])
        finally:
            sim.arreter()

    def test_orientation_paysage(self):
        code = compiler("""#cible ESP32-JC3248W535
fonction au_demarrage()
    creer_ecran("#101018", "paysage")
    creer_etiquette("En paysage", 10, 10, 16)
fin
""")
        sim, _ = simuler(code)
        try:
            self.assertTrue(sim.paysage,
                            "creer_ecran(_, 'paysage') doit basculer le "
                            "simulateur en paysage")
        finally:
            sim.arreter()

    def test_orientation_portrait_par_defaut(self):
        code = compiler("""#cible ESP32-JC3248W535
fonction au_demarrage()
    creer_ecran("#101018")
fin
""")
        sim, _ = simuler(code)
        try:
            self.assertFalse(sim.paysage)
        finally:
            sim.arreter()

    def test_modeles_wizard_dans_le_simulateur(self):
        from ..wizard_nouveau_projet import MODELES, generer_code
        for m in MODELES:
            if m.compatible(obtenir_cible(JC)):
                with self.subTest(modele=m.id):
                    sim, journal = simuler(compiler(
                        generer_code(m.id, JC, "essai")), 0.3)
                    sim.arreter()
                    self.assertFalse([l for l in journal
                                      if l.startswith("✗")], journal)

    def test_ecran_refuse_sur_carte_sans_ecran(self):
        prog = parser('#cible ESP32-DevKit\nfonction au_demarrage()\n'
                      '    creer_bouton("Go", au_demarrage, 1, 1)\nfin\n')
        self.assertFalse(valider(prog).valide())


class TestPorteeVariables(unittest.TestCase):
    """Bug : les variables d'au_demarrage étaient invisibles ailleurs."""

    SOURCE = """#cible {cible}
compteur = 0
fonction au_demarrage()
    total = 10
    compteur = compteur + 1
    afficher("c=" + compteur)
    montrer(5)
fin
fonction montrer(total)
    afficher("param=" + total)
    afficher("c=" + compteur)
fin
"""

    def test_pc(self):
        import contextlib
        import io
        code = compiler(self.SOURCE.format(cible="PC"), "PC")
        sortie = io.StringIO()
        with contextlib.redirect_stdout(sortie):
            exec(compile(code, "prog.py", "exec"), {"__name__": "__main__"})
        self.assertEqual(sortie.getvalue().split(), ["c=1", "param=5", "c=1"])

    def test_parametre_reste_local(self):
        code = compiler(self.SOURCE.format(cible="PC"), "PC")
        corps = code[code.index("def montrer"):].split("\ndef ")[0]
        globales = [l for l in corps.splitlines()
                    if l.strip().startswith("global")]
        self.assertFalse(any("total" in l for l in globales), globales)

    def test_esp32(self):
        code = compiler(self.SOURCE.format(cible=JC))
        sim, journal = simuler(code)
        sim.arreter()
        self.assertEqual(journal, ["c=1", "param=5", "c=1"])


class TestRessourcesCarte(unittest.TestCase):

    def test_version_figee_et_empreintes(self):
        self.assertRegex(carte_jc3248.VERSION, r"^[0-9a-f]{40}$")
        for nom, h in list(carte_jc3248.PILOTES.items()) + \
                [carte_jc3248.FIRMWARE]:
            self.assertRegex(h, r"^[0-9a-f]{64}$", nom)
        self.assertIn("/lib/lv_config.py",
                      ["/" + n for n in carte_jc3248.PILOTES])


# ═════════════════════════════════════════════════════════════════════
# DESIGNER D'ÉCRAN
# ═════════════════════════════════════════════════════════════════════

def _affichage_disponible():
    try:
        import tkinter
        r = tkinter.Tk()
        r.destroy()
        return True
    except Exception:
        return False


@unittest.skipUnless(_affichage_disponible(), "pas d'affichage graphique")
class TestDesignerEcran(unittest.TestCase):

    def setUp(self):
        from ..designer_ecran import DesignerEcran, PALETTE
        self.d = DesignerEcran()
        self.d.racine.withdraw()
        self.palette = [g for g, *_ in PALETTE]

    def tearDown(self):
        self.d.racine.destroy()

    def test_tous_les_widgets_compilent_et_se_placent(self):
        d = self.d
        for k, genre in enumerate(self.palette):
            w = d.ajouter(genre)
            w.x, w.y = 10 + 3 * k, 12 + 50 * k
        d.mettre_a_jour()
        self.assertIn("compilé", d.lbl_etat.cget("text"))
        self.assertEqual(len(d.sim.ecran.enfants), len(self.palette))
        for w in d.widgets:
            x, y, _, _ = d._boite(w)
            self.assertEqual((x, y), (w.x, w.y), w.genre)

    def test_actions_facultatives(self):
        d = self.d
        for genre in ("bouton", "slider", "switch"):
            w = d.ajouter(genre)
            w.props["action"] = False
        d.mettre_a_jour()
        self.assertIn("compilé", d.lbl_etat.cget("text"))
        code = d.generer_code()
        self.assertNotIn("au_changement_", code)
        self.assertIn("fonction rien()", code)

    def test_meme_rendu_que_f6(self):
        """Le Designer et F6 construisent le même arbre de widgets."""
        d = self.d
        for genre in ("carte", "jauge", "bouton"):
            d.ajouter(genre)
        d.mettre_a_jour()
        code_mp = compiler(d.generer_code())
        sim, _ = simuler(code_mp)
        sim.arreter()
        f6 = [(o.genre, sim.boite(o)) for o in sim.ecran.enfants]
        designer = [(o.genre, d.sim.boite(o)) for o in d.sim.ecran.enfants]
        self.assertEqual(f6, designer)


if __name__ == "__main__":
    unittest.main(verbosity=2)
