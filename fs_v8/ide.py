"""
Français'Script v8 — IDE en ligne de commande
================================================

Interface principale pour compiler, valider, exécuter les programmes .fsp.

Usage :
    python3 -m fs_v8.ide compiler mon_prog.fsp
    python3 -m fs_v8.ide valider mon_prog.fsp
    python3 -m fs_v8.ide exec mon_prog.fsp    (PC uniquement)
    python3 -m fs_v8.ide info                 (liste les cibles)

Note : Une IDE graphique Tkinter viendra en v8.1
"""
from __future__ import annotations

import sys
import os
from pathlib import Path

from .noyau.parseur import parser, ErreurLexicale, ErreurSyntaxique
from .noyau.validation import valider
from .noyau.cible import (
    lister_cibles, obtenir_cible, cibles_par_famille, Famille
)
from .backends.backend_base import obtenir_backend


# Couleurs ANSI
class C:
    RESET = "\033[0m"
    VIOLET = "\033[35m"
    CYAN = "\033[36m"
    VERT = "\033[32m"
    JAUNE = "\033[33m"
    ROUGE = "\033[31m"
    GRAS = "\033[1m"


def afficher_banniere():
    print(f"{C.VIOLET}{C.GRAS}")
    print("╔══════════════════════════════════════════════╗")
    print("║      🇫🇷  Français'Script 10                  ║")
    print("║      Compilateur multi-cibles                ║")
    print("╚══════════════════════════════════════════════╝")
    print(C.RESET)


def commande_info():
    """Affiche les cibles disponibles."""
    afficher_banniere()
    print(f"{C.CYAN}📋 Cibles disponibles :{C.RESET}\n")

    for famille in Famille:
        cibles = cibles_par_famille(famille)
        if not cibles:
            continue
        print(f"  {C.GRAS}{famille.name}{C.RESET}")
        for cible in cibles:
            r = cible.ressources
            print(f"    • {C.VERT}{cible.nom:20s}{C.RESET} "
                  f"{cible.description}")
            print(f"      {C.JAUNE}{r.flash_ko():.1f} Ko flash · "
                  f"{r.ram_octets} o RAM · "
                  f"{r.pins_io} pins · "
                  f"{r.frequence_hz/1_000_000:.0f} MHz{C.RESET}")
        print()


def commande_valider(fichier: str):
    """Valide un fichier .fsp."""
    afficher_banniere()
    print(f"{C.CYAN}📋 Validation de {fichier}{C.RESET}\n")

    if not Path(fichier).exists():
        print(f"{C.ROUGE}✗ Fichier introuvable : {fichier}{C.RESET}")
        return 1

    with open(fichier, encoding="utf-8") as f:
        source = f.read()

    try:
        programme = parser(source)
    except (ErreurLexicale, ErreurSyntaxique) as e:
        print(f"{C.ROUGE}✗ {e}{C.RESET}")
        return 1

    rapport = valider(programme)
    rapport.afficher()

    return 0 if rapport.valide() else 1


def commande_compiler(fichier: str, sortie: str = None):
    """Compile un fichier .fsp vers du code natif."""
    afficher_banniere()
    print(f"{C.CYAN}⚙️  Compilation de {fichier}{C.RESET}\n")

    if not Path(fichier).exists():
        print(f"{C.ROUGE}✗ Fichier introuvable : {fichier}{C.RESET}")
        return 1

    with open(fichier, encoding="utf-8") as f:
        source = f.read()

    # 1. Parser
    try:
        programme = parser(source)
        print(f"  ✓ Parsing réussi ({len(programme.fonctions)} fonctions)")
    except (ErreurLexicale, ErreurSyntaxique) as e:
        print(f"{C.ROUGE}✗ {e}{C.RESET}")
        return 1

    # 2. Valider
    rapport = valider(programme)
    if not rapport.valide():
        print(f"{C.ROUGE}  ✗ Validation échouée :{C.RESET}")
        rapport.afficher()
        return 1
    else:
        n_avs = len(rapport.avertissements())
        if n_avs:
            print(f"  ⚠️  {n_avs} avertissement(s)")
        print(f"  ✓ Validation OK")

    # 3. Obtenir le backend
    cible = rapport.cible
    backend = obtenir_backend(cible)
    if backend is None:
        print(f"{C.ROUGE}✗ Pas de backend disponible pour {cible.nom}{C.RESET}")
        return 1

    print(f"  → Cible : {C.VERT}{cible.nom}{C.RESET} "
          f"(backend {backend.nom})")

    # 4. Compiler
    resultat = backend.compiler(programme)
    if not resultat.succes:
        print(f"{C.ROUGE}  ✗ Compilation échouée :{C.RESET}")
        for e in resultat.erreurs:
            print(f"    {e}")
        return 1

    print(f"  ✓ Compilation réussie ({resultat.metadonnees['lignes']} lignes)")

    # 5. Écrire le fichier de sortie
    if sortie is None:
        sortie = str(Path(fichier).with_suffix(resultat.extension))

    with open(sortie, "w", encoding="utf-8") as f:
        f.write(resultat.code_source)

    print(f"\n{C.VERT}✓ Fichier généré : {sortie}{C.RESET}")
    if resultat.metadonnees.get("hex"):
        fichier_hex = os.path.splitext(sortie)[0] + ".hex"
        with open(fichier_hex, "w", encoding="ascii") as f:
            f.write(resultat.metadonnees["hex"])
        print(f"{C.VERT}✓ Fichier à flasher : {fichier_hex}{C.RESET}")
    for a in resultat.avertissements:
        print(f"{C.JAUNE}⚠ {a}{C.RESET}")

    # Suggestion d'exécution pour PC
    if cible.nom == "PC":
        print(f"\n💡 Pour exécuter : {C.CYAN}python3 {sortie}{C.RESET}")

    return 0


def commande_exec(fichier: str):
    """Compile ET exécute un fichier .fsp (PC uniquement)."""
    afficher_banniere()

    if not Path(fichier).exists():
        print(f"{C.ROUGE}✗ Fichier introuvable : {fichier}{C.RESET}")
        return 1

    # Compiler dans un fichier temporaire
    import tempfile
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".py", delete=False
    ) as tmp:
        tmp_path = tmp.name

    print(f"{C.CYAN}🚀 Compilation et exécution de {fichier}{C.RESET}\n")

    # Compiler
    with open(fichier, encoding="utf-8") as f:
        source = f.read()

    try:
        programme = parser(source)
    except (ErreurLexicale, ErreurSyntaxique) as e:
        print(f"{C.ROUGE}✗ {e}{C.RESET}")
        return 1

    if programme.cible != "PC":
        print(f"{C.ROUGE}✗ 'exec' ne fonctionne que sur cible PC "
              f"(ta cible : {programme.cible}){C.RESET}")
        print(f"   Utilise 'compiler' puis flashe manuellement.")
        return 1

    rapport = valider(programme)
    if not rapport.valide():
        rapport.afficher()
        return 1

    backend = obtenir_backend(rapport.cible)
    resultat = backend.compiler(programme)
    if not resultat.succes:
        for e in resultat.erreurs:
            print(f"  {e}")
        return 1

    with open(tmp_path, "w", encoding="utf-8") as f:
        f.write(resultat.code_source)

    # Exécuter
    print(f"{C.VIOLET}{'─'*50}{C.RESET}")
    print(f"{C.GRAS}Sortie du programme :{C.RESET}\n")
    import subprocess
    r = subprocess.run(
        [sys.executable, tmp_path],
        capture_output=False
    )
    print(f"\n{C.VIOLET}{'─'*50}{C.RESET}")
    print(f"Code de sortie : {r.returncode}")

    os.unlink(tmp_path)
    return r.returncode


def commande_aide():
    """Affiche l'aide."""
    afficher_banniere()
    print(f"{C.CYAN}Usage :{C.RESET}\n")
    print(f"  {C.VERT}python3 -m fs_v8.ide{C.RESET} <commande> [args]")
    print()
    print(f"{C.CYAN}Commandes :{C.RESET}\n")
    print(f"  {C.GRAS}info{C.RESET}                        Liste les cibles disponibles")
    print(f"  {C.GRAS}valider{C.RESET}   <fichier.fsp>     Vérifie le programme")
    print(f"  {C.GRAS}compiler{C.RESET}  <fichier.fsp>     Compile vers code natif")
    print(f"  {C.GRAS}exec{C.RESET}      <fichier.fsp>     Compile ET exécute (PC seulement)")
    print(f"  {C.GRAS}aide{C.RESET}                        Affiche cette aide")
    print()
    print(f"{C.CYAN}Exemples :{C.RESET}\n")
    print(f"  python3 -m fs_v8.ide info")
    print(f"  python3 -m fs_v8.ide compiler exemples/clignotant_pic.fsp")
    print(f"  python3 -m fs_v8.ide exec exemples/hello_pc.fsp")


def main():
    from .chemins import console_utf8
    console_utf8()
    if len(sys.argv) < 2:
        commande_aide()
        return 0

    cmd = sys.argv[1]

    if cmd in ("info", "-i", "--info"):
        commande_info()
        return 0

    if cmd in ("aide", "help", "-h", "--help"):
        commande_aide()
        return 0

    if len(sys.argv) < 3:
        print(f"{C.ROUGE}✗ Argument manquant. Tape 'aide' pour l'usage.{C.RESET}")
        return 1

    fichier = sys.argv[2]

    if cmd == "valider":
        return commande_valider(fichier)
    elif cmd == "compiler":
        sortie = sys.argv[3] if len(sys.argv) > 3 else None
        return commande_compiler(fichier, sortie)
    elif cmd == "exec":
        return commande_exec(fichier)
    else:
        print(f"{C.ROUGE}✗ Commande inconnue : {cmd}{C.RESET}")
        commande_aide()
        return 1


if __name__ == "__main__":
    sys.exit(main())
