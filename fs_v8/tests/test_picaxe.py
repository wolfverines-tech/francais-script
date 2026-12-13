"""
Tests de la cible PICAXE (Français'Script 10) : traduction en BASIC et
comportement vérifié dans le simulateur.
"""
from __future__ import annotations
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
        for nom in ("PICAXE-08M2", "PICAXE-14M2", "PICAXE-18M2", "PICAXE-20M2", "PICAXE-28X2"):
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
        self.assertEqual(len(puces), 5)          # 08M2, 14M2, 18M2, 20M2, 28X2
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


class TestVerification113(unittest.TestCase):
    """Corrections de la 11.3, trouvées en passant le BASIC produit au
    compilateur officiel et en relisant les manuels PICAXE."""

    def test_nombre_a_gauche_d_une_comparaison(self):
        # le BASIC refuse « if 5 > x » : FS retourne la comparaison
        sim, r = lancer("LIMITE = 5\nx = 3\nfonction au_demarrage()\n"
                        "    si 5 > x alors\n        afficher(1)\n    fin\n"
                        "    si LIMITE == 5 alors\n        afficher(2)\n    fin\n"
                        "    afficher(3 < 4)\nfin\n")
        self.assertEqual(sim.terminal.split(), ["1", "2", "1"])
        self.assertNotIn("if 5 ", r.code_source)
        self.assertNotIn("if LIMITE ", r.code_source)

    def test_noms_a_b_c_d(self):
        # « symbol a = … » est refusé (noms de ports) : renommés
        sim, r = lancer("a = 6\nb = 7\nc = 2\nd = 1\nfonction au_demarrage()\n"
                        "    afficher(a * b - c + d)\nfin\n")
        self.assertEqual(sim.terminal.strip(), "41")
        self.assertNotRegex(r.code_source, r"symbol [abcd] =")

    def test_regler_pwm_plafonne_a_100(self):
        src = ("x = 250\nfonction au_demarrage()\n    configurer_pwm(\"C.2\", 1000)\n"
               "    regler_pwm(\"C.2\", x)\nfin\n")
        sim, r = lancer(src)
        periode, rapport = sim.pwm["C.2"]
        self.assertLessEqual(rapport, 4 * (periode + 1))
        self.assertIn("max 100", r.code_source)

    def test_hasard_brasse_dans_la_boucle(self):
        src = ("fonction au_toujours()\n    afficher(aleatoire(1, 6))\n"
               "    attendre(100)\nfin\n")
        r = compiler(src)
        lignes = [l.strip() for l in r.code_source.splitlines()]
        self.assertEqual(lignes[lignes.index("main:") + 1].split()[0], "random")

    def test_noeud_echelle_sans_debordement(self):
        from ..vue_noeuds import generer_fs
        g = {"noeuds": [
            {"id": 1, "type": "entree_analogique", "x": 0, "y": 0,
             "params": {"broche": "B.2"}},
            {"id": 2, "type": "echelle", "x": 0, "y": 0,
             "params": {"de_min": "0", "de_max": "1023", "vers_min": "0",
                        "vers_max": "100"}},
            {"id": 3, "type": "afficher", "x": 0, "y": 0,
             "params": {"texte": ""}}],
            "fils": [{"de": 1, "port_de": "valeur", "vers": 2, "port_vers": "e"},
                     {"de": 2, "port_de": "s", "vers": 3, "port_vers": "e"}]}
        code = generer_fs(g, "PICAXE-14M2")
        for brut, attendu in ((0, 0), (512, 50), (1023, 100)):
            sim, _ = lancer(code, duree=60, adc={"B.2": brut})
            v = int(sim.terminal.split()[-1])
            self.assertLessEqual(abs(v - attendu), 1, (brut, v))

    def test_noeud_echelle_sur_pic_8_bits(self):
        # sur PIC (nombres de 0 à 255), « x × 100 / 255 » débordait
        from ..vue_noeuds import generer_fs
        from .test_pic16 import SimIntegre
        for v, attendu in ((0, 0), (128, 50), (255, 100)):
            g = {"noeuds": [
                {"id": 1, "type": "valeur", "x": 0, "y": 0,
                 "params": {"valeur": str(v)}},
                {"id": 2, "type": "echelle", "x": 0, "y": 0,
                 "params": {"de_min": "0", "de_max": "255", "vers_min": "0",
                            "vers_max": "100"}},
                {"id": 3, "type": "afficher", "x": 0, "y": 0,
                 "params": {"texte": ""}}],
                "fils": [{"de": 1, "port_de": "s", "vers": 2, "port_vers": "e"},
                         {"de": 2, "port_de": "s", "vers": 3, "port_vers": "e"}]}
            s = SimIntegre(generer_fs(g, "PIC16F877A"))
            s.cpu.executer(300000)
            self.assertLessEqual(abs(int(bytes(s.serie).split()[0]) - attendu), 2, v)

    def test_variateur_pot_atteint_100_en_fin_de_course(self):
        src = lire(os.path.join(EXEMPLES, "picaxe_variateur_pot_14m2.fsp"))
        for brut, pct in ((1023, 100), (256, 25)):
            sim, _ = lancer(src, duree=100, adc={"B.2": brut})
            periode, rapport = sim.pwm["C.2"]
            self.assertAlmostEqual(rapport / (4 * (periode + 1)) * 100, pct,
                                   delta=1.5)


class Test28X2(unittest.TestCase):
    def test_canal_adc_et_adcsetup(self):
        src = ("fonction au_toujours()\n    afficher(lire_adc(\"A.0\"), \" \", "
               "lire_adc(\"C.7\"))\n    attendre(100)\nfin\n")
        sim, r = lancer(src, "PICAXE-28X2", duree=150,
                        adc={"A.0": 300, "C.7": 700})
        self.assertIn("readadc10 0,", r.code_source)       # canal, pas A.0
        self.assertIn("readadc10 19,", r.code_source)
        self.assertIn("let adcsetup = %0000000000000001", r.code_source)
        self.assertIn("let adcsetup2 = %0000000000001000", r.code_source)
        self.assertEqual(sim.terminal.split()[:2], ["300", "700"])

    def test_pwm_a_8_mhz(self):
        r = compiler("fonction au_demarrage()\n    configurer_pwm(\"C.2\", 1000)\nfin\n",
                     "PICAXE-28X2")
        # 8 MHz : 8 000 000 / (4 × 16 × 125) = 1000 Hz
        self.assertIn("pwmout pwmdiv16, C.2, 124, 0", r.code_source)

    def test_c1_c2_meme_frequence(self):
        r = compiler("fonction au_demarrage()\n    configurer_pwm(\"C.1\", 1000)\n"
                     "    configurer_pwm(\"C.2\", 2000)\nfin\n", "PICAXE-28X2")
        self.assertFalse(r.succes)
        self.assertIn("même minuterie", r.erreurs[0])

    def test_broches_et_variables(self):
        r = compiler("fonction au_demarrage()\n    allumer_pin(\"A.4\")\nfin\n",
                     "PICAXE-28X2")
        self.assertFalse(r.succes)          # A.4 = sortie du câble
        noms = "\n".join(f"v{i} = {i}" for i in range(20))
        corps = "".join(f"    v{i} = v{i} + 1\n" for i in range(20))
        r = compiler(noms + "\nfonction au_demarrage()\n" + corps + "fin\n",
                     "PICAXE-28X2")
        self.assertTrue(r.succes, r.erreurs)    # 24 variables sur 28X2

    def test_exemple_28x2(self):
        src = lire(os.path.join(EXEMPLES, "picaxe_variateur_28x2.fsp"))
        sim, _ = lancer(src, "PICAXE-28X2", duree=200,
                        adc={"A.0": 1023}, entrees={"C.0": 1})
        self.assertEqual(sim.sorties.get("B.0"), 1)
        periode, rapport = sim.pwm["C.2"]
        self.assertEqual(rapport, 4 * (periode + 1))


DOSSIER_COMPILATEURS = os.environ.get("FS_COMPILATEURS_PICAXE", "")


@unittest.skipUnless(DOSSIER_COMPILATEURS, "compilateurs PICAXE officiels absents "
                     "(variable FS_COMPILATEURS_PICAXE)")
class TestCompilateurOfficiel(unittest.TestCase):
    """Tous les exemples PICAXE passent le compilateur officiel (non fourni)."""

    def test_exemples(self):
        from ..backends import compilateur_picaxe as cp
        for f in sorted(glob.glob(os.path.join(EXEMPLES, "picaxe_*.fsp"))):
            src = lire(f)
            r = compiler(src)
            puce = re.search(r"#cible\s+(\S+)", src).group(1)
            exe = cp.chercher(puce, DOSSIER_COMPILATEURS)
            self.assertIsNotNone(exe, puce)
            rap = cp.verifier(exe, r.code_source)
            with self.subTest(exemple=os.path.basename(f)):
                self.assertTrue(rap.ok, rap.message)


if __name__ == "__main__":
    unittest.main()
