"""
Tests de la cible PICAXE (Français'Script 10) : traduction en BASIC et
comportement vérifié dans le simulateur.
"""
import glob
import os
import re
import unittest

from fs_v8.noyau.parseur import parser
from fs_v8.noyau.validation import valider
from fs_v8.noyau.cible import obtenir_cible
from fs_v8.backends.backend_base import obtenir_backend
from fs_v8.backends.simulateur_picaxe import SimulateurPICAXE, ErreurSimulation

EXEMPLES = os.path.join(os.path.dirname(__file__), "..", "exemples")


def lire(chemin):
    with open(chemin, encoding="utf8") as f:
        return f.read()


def compiler(source, puce="PICAXE-14M2"):
    if "#cible" not in source:
        source = f"#cible {puce}\n" + source
    p = parser(source)
    return obtenir_backend(obtenir_cible(p.cible)).compiler(p)


def lancer(source, puce="PICAXE-14M2", duree=2000, **reglages):
    r = compiler(source, puce)
    assert r.succes, r.erreurs
    sim = SimulateurPICAXE(r.code_source)
    for k, v in reglages.items():
        getattr(sim, k).update(v)
    sim.executer(duree_ms=duree)
    return sim, r


class TestCatalogue(unittest.TestCase):
    def test_quatre_puces(self):
        for nom in ("PICAXE-08M2", "PICAXE-14M2", "PICAXE-18M2", "PICAXE-20M2"):
            c = obtenir_cible(nom)
            self.assertIsNotNone(c, nom)
            self.assertEqual(c.famille.value, "picaxe")
            self.assertIn("lire_adc", c.fonctions_natives())

    def test_backend(self):
        self.assertEqual(obtenir_backend(obtenir_cible("PICAXE-08M2")).nom, "PICAXE BASIC")


class TestCalculs(unittest.TestCase):
    """Le BASIC PICAXE calcule de gauche à droite : les priorités doivent être respectées quand même."""

    def resultat(self, expr, avant=""):
        sim, _ = lancer(f"{avant}\nfonction au_demarrage()\n    afficher({expr})\nfin\n")
        return int(sim.terminal.strip())

    def test_priorites(self):
        self.assertEqual(self.resultat("2 + 3 * 4"), 14)
        self.assertEqual(self.resultat("(2 + 3) * 4"), 20)
        self.assertEqual(self.resultat("100 - 10 - 5"), 85)
        self.assertEqual(self.resultat("100 - (10 - 5)"), 95)
        self.assertEqual(self.resultat("20 / 2 * 3"), 30)
        self.assertEqual(self.resultat("2 * 3 + 4 * 5"), 26)
        self.assertEqual(self.resultat("17 % 5"), 2)

    def test_variables(self):
        self.assertEqual(self.resultat("a * b - c", "a = 6\nb = 7\nc = 2"), 40)

    def test_affectation_qui_relit_la_variable(self):
        sim, _ = lancer("x = 10\nfonction au_demarrage()\n    x = 100 - x\n    x = x * 2 + x\n    afficher(x)\nfin\n")
        self.assertEqual(sim.terminal.strip(), "270")

    def test_min_max(self):
        self.assertEqual(self.resultat("max(3, 9)"), 9)
        self.assertEqual(self.resultat("min(3, 9)"), 3)

    def test_comparaison_comme_valeur(self):
        self.assertEqual(self.resultat("5 > 3"), 1)
        self.assertEqual(self.resultat("non (5 > 3)"), 0)


class TestStructures(unittest.TestCase):
    def test_si_sinon_si(self):
        src = """n = 0
fonction au_demarrage()
    pour n de 0 à 3 faire
        si n == 0 alors
            afficher("zero")
        sinon si n == 1 alors
            afficher("un")
        sinon si n < 3 alors
            afficher("deux")
        sinon
            afficher("beaucoup")
        fin si
    fin pour
fin
"""
        sim, r = lancer(src)
        self.assertEqual(sim.terminal.split(), ["zero", "un", "deux", "beaucoup"])
        self.assertIn("elseif", r.code_source)
        self.assertEqual(r.code_source.count("if ") - r.code_source.count("elseif"), r.code_source.count("endif"))

    def test_selon(self):
        src = """fonction nom(x)
    selon x faire
        cas 1, 2
            retourner 10
        cas 3
            retourner 30
        sinon
            retourner 99
    fin
fin
fonction au_demarrage()
    afficher(nom(1), " ", nom(2), " ", nom(3), " ", nom(7))
fin
"""
        sim, _ = lancer(src)
        self.assertEqual(sim.terminal.split(), ["10", "10", "30", "99"])

    def test_tantque_condition_calculee(self):
        sim, _ = lancer("i = 0\nfonction au_demarrage()\n    tant_que i * 2 < 10 faire\n        i = i + 1\n    fin\n    afficher(i)\nfin\n")
        self.assertEqual(sim.terminal.strip(), "5")

    def test_tantque_et_ou(self):
        sim, _ = lancer("a = 0\nb = 0\nfonction au_demarrage()\n    tantque a < 3 et b < 10 faire\n        a = a + 1\n        b = b + 2\n    fin\n    afficher(a, b)\nfin\n")
        self.assertEqual(sim.terminal.strip(), "36")

    def test_et_ou_melanges(self):
        # « ou » / « et » mélangés : le BASIC n'a pas de priorités, on doit quand même obtenir le bon résultat
        sim, _ = lancer("a = 1\nb = 0\nc = 0\nfonction au_demarrage()\n    si a == 1 ou b == 1 et c == 1 alors\n        afficher(1)\n    sinon\n        afficher(0)\n    fin\nfin\n")
        self.assertEqual(sim.terminal.strip(), "1")

    def test_pour_a_rebours_jusqu_a_zero(self):
        sim, _ = lancer("fonction au_demarrage()\n    pour i de 10 à 0 pas -2 faire\n        afficher(i)\n    fin\n    afficher(\"fin\")\nfin\n")
        self.assertEqual(sim.terminal.split(), ["10", "8", "6", "4", "2", "0", "fin"])

    def test_pour_a_rebours_pas_impair(self):
        sim, _ = lancer("fonction au_demarrage()\n    pour i de 7 à 0 pas -3 faire\n        afficher(i)\n    fin\nfin\n")
        self.assertEqual(sim.terminal.split(), ["7", "4", "1"])

    def test_pour_avec_pas(self):
        sim, _ = lancer("fonction au_demarrage()\n    pour i de 0 à 10 pas 5 faire\n        afficher(i)\n    fin\nfin\n")
        self.assertEqual(sim.terminal.split(), ["0", "5", "10"])

    def test_fonctions_parametres_et_retour(self):
        src = """fonction carre_plus(x, y)
    retourner x * x + y
fin
fonction double(v)
    retourner v + v
fin
fonction au_demarrage()
    afficher(double(carre_plus(3, 1)))
fin
"""
        sim, _ = lancer(src)
        self.assertEqual(sim.terminal.strip(), "20")

    def test_valeurs_initiales(self):
        # bug de la v9.71 : les valeurs de départ étaient perdues
        sim, r = lancer("compteur = 7\nBOUTON = \"C.3\"\nfonction au_demarrage()\n    afficher(compteur)\nfin\n")
        self.assertEqual(sim.terminal.strip(), "7")
        self.assertIn("symbol BOUTON = C.3", r.code_source)


class TestBroches(unittest.TestCase):
    def test_bouton_led(self):
        src = lire(os.path.join(EXEMPLES, "picaxe_bouton_led_14m2.fsp"))
        sim, r = lancer(src, entrees={"C.3": 1}, duree=50)
        self.assertEqual(sim.sorties.get("B.1"), 1)
        self.assertIn("input BOUTON", r.code_source)
        self.assertIn("pinC.3", r.code_source)
        sim, _ = lancer(src, entrees={"C.3": 0}, duree=50)
        self.assertEqual(sim.sorties.get("B.1"), 0)

    def test_numero_de_broche(self):
        r = compiler("fonction au_demarrage()\n    allumer_pin(2)\nfin\n", "PICAXE-08M2")
        self.assertIn("high C.2", r.code_source)
        r = compiler("fonction au_demarrage()\n    allumer_pin(2)\nfin\n", "PICAXE-18M2")
        self.assertIn("high B.2", r.code_source)

    def test_clignotant(self):
        src = lire(os.path.join(EXEMPLES, "picaxe_clignotant_08m2.fsp"))
        sim, _ = lancer(src, duree=2600)
        changements = [t for t, b, v in sim.journal if b == "C.1"]
        self.assertEqual(changements, [0, 500, 1000, 1500, 2000, 2500])

    def test_feu_tricolore(self):
        src = lire(os.path.join(EXEMPLES, "picaxe_feu_tricolore_18m2.fsp"))
        sim, _ = lancer(src, duree=7500)
        allumages = [(t, b) for t, b, v in sim.journal if v == 1]
        self.assertEqual(allumages, [(0, "B.0"), (3000, "B.2"), (6000, "B.1"), (7000, "B.0")])

    def test_de(self):
        src = lire(os.path.join(EXEMPLES, "picaxe_de_electronique_14m2.fsp"))
        sim, _ = lancer(src, entrees={"C.3": 1}, duree=700)
        face = int(re.search(r"Face : (\d)", sim.terminal).group(1))
        self.assertTrue(1 <= face <= 6)
        allumees = sum(1 for b in ("B.1", "B.2", "B.3", "B.4", "B.5", "C.0", "C.1") if sim.sorties.get(b) == 1)
        self.assertEqual(allumees, face)       # autant de points que la face

    def test_aleatoire_dans_les_bornes(self):
        sim, _ = lancer("fonction au_demarrage()\n    pour i de 1 à 200 faire\n        afficher(aleatoire(3, 8))\n    fin\nfin\n")
        valeurs = {int(x) for x in sim.terminal.split()}
        self.assertTrue(valeurs <= set(range(3, 9)))
        self.assertGreater(len(valeurs), 3)

    def test_adc(self):
        src = lire(os.path.join(EXEMPLES, "picaxe_potentiometre_14m2.fsp"))
        sim, _ = lancer(src, adc={"B.1": 1023}, duree=150)
        self.assertIn("Potentiometre : 1023 (100 %)", sim.terminal)

    def test_pwm(self):
        src = lire(os.path.join(EXEMPLES, "picaxe_variateur_14m2.fsp"))
        r = compiler(src)
        self.assertIn("pwmout pwmdiv4, LED, 249, 0", r.code_source)
        sim = SimulateurPICAXE(r.code_source)
        sim.executer(duree_ms=650)          # 21 paliers de 30 ms : on est en haut
        self.assertEqual(sim.pwm["C.2"][1], 1000)

    def test_eeprom(self):
        sim, _ = lancer("fonction au_demarrage()\n    EEPROM_ecrire(5, 42)\n    afficher(EEPROM_lire(5))\nfin\n")
        self.assertEqual(sim.terminal.strip(), "42")


class TestErreurs(unittest.TestCase):
    def erreur(self, src, puce="PICAXE-14M2"):
        r = compiler(src, puce)
        self.assertFalse(r.succes)
        return " ".join(r.erreurs)

    def test_broche_inexistante(self):
        self.assertIn("n'existe pas", self.erreur("fonction au_demarrage()\n    allumer_pin(\"B.7\")\nfin\n", "PICAXE-08M2"))

    def test_entree_seule(self):
        self.assertIn("entrée seulement", self.erreur("fonction au_demarrage()\n    allumer_pin(\"C.3\")\nfin\n"))

    def test_adc_impossible(self):
        self.assertIn("tension", self.erreur("fonction au_demarrage()\n    x = lire_adc(\"B.0\")\nfin\n"))

    def test_decimal(self):
        self.assertIn("virgule", self.erreur("fonction au_demarrage()\n    x = 2.5\nfin\n"))

    def test_negatif(self):
        self.assertIn("négatifs", self.erreur("fonction au_demarrage()\n    x = -3\nfin\n"))

    def test_recursion(self):
        self.assertIn("elle-même", self.erreur("fonction f(n)\n    retourner f(n)\nfin\nfonction au_demarrage()\n    f(1)\nfin\n"))

    def test_trop_de_variables(self):
        src = "\n".join(f"v{i} = {i}" for i in range(12)) + "\nfonction au_demarrage()\n" + \
              "\n".join(f"    v{i} = v{i} + 1" for i in range(12)) + "\nfin\n"
        self.assertIn("trop de variables", self.erreur(src))

    def test_texte_hors_afficher(self):
        self.assertIn("afficher", self.erreur("fonction au_demarrage()\n    x = \"bonjour\"\nfin\n"))

    def test_fonction_inconnue(self):
        self.assertIn("n'existe pas sur PICAXE", self.erreur("fonction au_demarrage()\n    WiFi_connecter(\"a\", \"b\")\nfin\n"))


class TestExemples(unittest.TestCase):
    def test_tous_les_exemples_picaxe(self):
        fichiers = sorted(glob.glob(os.path.join(EXEMPLES, "picaxe_*.fsp")))
        self.assertGreaterEqual(len(fichiers), 9)
        for f in fichiers:
            with self.subTest(exemple=os.path.basename(f)):
                p = parser(lire(f))
                self.assertTrue(valider(p).valide(), [str(x) for x in valider(p).erreurs()])
                r = obtenir_backend(obtenir_cible(p.cible)).compiler(p)
                self.assertTrue(r.succes, r.erreurs)
                sim = SimulateurPICAXE(r.code_source)     # le BASIC est bien formé (blocs fermés)
                try:
                    sim.executer(duree_ms=1000, pas_max=20000)
                except ErreurSimulation as e:
                    self.fail(f"{f} : {e}")


class TestAssistantNouveauProjet(unittest.TestCase):
    """Les modèles de départ proposés pour PICAXE compilent et tournent."""

    def test_modeles_picaxe(self):
        from ..wizard_nouveau_projet import (MODELES, generer_code,
                                             cibles_de_famille, FAMILLES_UI)
        from ..noyau.parseur import parser
        from ..noyau.validation import valider
        from ..backends.backend_base import obtenir_backend
        from ..backends.simulateur_picaxe import SimulateurPICAXE
        self.assertIn("PICAXE", [f[0] for f in FAMILLES_UI])
        puces = cibles_de_famille("PICAXE")
        self.assertEqual(len(puces), 4)
        for c in puces:
            modeles = [m for m in MODELES if m.compatible(c)]
            self.assertGreaterEqual(len(modeles), 5, c.nom)
            for m in modeles:
                with self.subTest(puce=c.nom, modele=m.id):
                    prog = parser(generer_code(m.id, c.nom, "Essai"))
                    self.assertTrue(valider(prog).valide())
                    res = obtenir_backend(c).compiler(prog)
                    self.assertTrue(res.succes, res.erreurs)
                    SimulateurPICAXE(res.code_source).executer(1000)


if __name__ == "__main__":
    unittest.main()
