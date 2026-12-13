"""
Français'Script — flashage d'un PIC avec le PICkit 3 (MPLAB X IPE)
===================================================================

Le PICkit 3 est piloté par « ipecmd », l'outil en ligne de commande de
MPLAB X IPE (Microchip). Rien d'autre à installer : l'assemblage .asm →
.hex est fait par l'assembleur intégré de Français'Script.

⚠ MPLAB X 6.25 et suivants ne gèrent plus le PICkit 3. La dernière
version compatible est la 6.20 (page d'archives Microchip).

Commande utilisée :
    ipecmd -TPPK3 -P16F877A -F"prog.hex" -M -Y -OL [-W5]
      -TPPK3 PICkit 3 · -P puce · -F fichier · -M tout programmer
      -Y vérifier · -OL relâcher MCLR (le programme démarre) ·
      -W5 alimenter le montage en 5 V depuis le PICkit (optionnel)
"""
from __future__ import annotations

import os
import platform
import re
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

VERSION_MAX_PICKIT3 = (6, 20)
PAGE_ARCHIVES = ("https://www.microchip.com/en-us/tools-resources/"
                 "archives/mplab-ecosystem")
MODELES_SUPPORTES = ["PIC16F84A", "PIC16F628A", "PIC16F648A", "PIC16F877A",
                     "PIC12F508", "PIC12F629", "PIC12F675", "PIC12F683"]


# ═════════════════════════════════════════════════════════════════════
# RECHERCHE DE MPLAB X / IPECMD
# ═════════════════════════════════════════════════════════════════════

@dataclass
class InstallationMPLAB:
    dossier: Path
    version: tuple            # (6, 20)
    ipecmd: Optional[list]    # commande de base, ex. ["…\\ipecmd.exe"]

    @property
    def texte_version(self):
        return "v" + ".".join(str(n) for n in self.version)

    @property
    def gere_pickit3(self):
        return self.version <= VERSION_MAX_PICKIT3


def _bases_mplab() -> list:
    bases = []
    if os.environ.get("MPLABX_DIR"):                # emplacement imposé
        bases.append(Path(os.environ["MPLABX_DIR"]))
    systeme = platform.system()
    if systeme == "Windows":
        for pf in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                   os.environ.get("ProgramFiles(x86)",
                                  r"C:\Program Files (x86)")):
            bases.append(Path(pf) / "Microchip" / "MPLABX")
    elif systeme == "Darwin":
        bases.append(Path("/Applications/microchip/mplabx"))
    else:
        bases += [Path("/opt/microchip/mplabx"), Path("/usr/local/mplabx")]
    return bases


def _commande_ipecmd(dossier: Path) -> Optional[list]:
    ipe = dossier / "mplab_platform" / "mplab_ipe"
    for nom in ("ipecmd.exe", "ipecmd.sh"):
        if (ipe / nom).exists():
            return [str(ipe / nom)]
    for jar in (ipe / "ipecmd.jar", dossier / "mplab_ipe" / "ipecmd.jar"):
        if jar.exists():
            java = _java(dossier)
            if java:
                return [java, "-jar", str(jar)]
    return None


def _java(dossier: Path) -> Optional[str]:
    for motif in ("sys/java/*/bin/java.exe", "sys/java/*/bin/java"):
        for j in sorted(dossier.glob(motif)):
            return str(j)
    return "java" if subprocess.run(
        ["java", "-version"], capture_output=True).returncode == 0 \
        else None


def installations_mplab() -> list:
    """Toutes les versions de MPLAB X trouvées, la plus récente d'abord."""
    trouvees = []
    for base in _bases_mplab():
        if not base.exists():
            continue
        candidats = [base] if re.match(r"v\d", base.name) else \
            [d for d in base.iterdir() if d.is_dir()]
        for d in candidats:
            m = re.fullmatch(r"v(\d+)\.(\d+)", d.name)
            if m:
                trouvees.append(InstallationMPLAB(
                    d, (int(m.group(1)), int(m.group(2))),
                    _commande_ipecmd(d)))
    return sorted(trouvees, key=lambda i: i.version, reverse=True)


def choisir_mplab():
    """(installation utilisable ou None, message explicatif)."""
    toutes = installations_mplab()
    utilisables = [i for i in toutes if i.gere_pickit3 and i.ipecmd]
    if utilisables:
        i = utilisables[0]
        return i, f"MPLAB X IPE {i.texte_version}"
    if toutes:
        versions = ", ".join(i.texte_version for i in toutes)
        if all(not i.gere_pickit3 for i in toutes):
            return None, (
                f"MPLAB X trouvé ({versions}), mais le PICkit 3 n'est plus "
                "géré depuis la version 6.25.\n→ Installe MPLAB X v6.20 "
                f"(page d'archives Microchip) :\n  {PAGE_ARCHIVES}\n"
                "  Les deux versions peuvent cohabiter.")
        return None, (f"MPLAB X trouvé ({versions}) mais « ipecmd » est "
                      "introuvable : l'IPE a-t-il été installé ?")
    return None, ("MPLAB X IPE introuvable.\n→ Installe MPLAB X v6.20 "
                  f"(page d'archives Microchip, avec l'IPE) :\n  "
                  f"{PAGE_ARCHIVES}")


# ═════════════════════════════════════════════════════════════════════
# COMMANDE ET INTERPRÉTATION
# ═════════════════════════════════════════════════════════════════════

def commande(installation: InstallationMPLAB, puce: str, fichier_hex: str,
             alimenter: bool = False) -> list:
    if puce not in MODELES_SUPPORTES:
        raise ValueError(f"PIC non pris en charge : {puce}")
    args = installation.ipecmd + [
        "-TPPK3", f"-P{puce.replace('PIC', '', 1)}", f"-F{fichier_hex}",
        "-M", "-Y", "-OL"]
    if alimenter:
        args.append("-W5")
    return args


# (motif dans la sortie d'ipecmd, explication, solution)
DIAGNOSTICS = [
    (r"no voltage has been detected on VDD|Target VDD not detected|"
     r"target (board|circuit) .*power",
     "le montage n'est pas alimenté",
     "Alimente le montage, ou coche « PIC : alimenter le montage par le "
     "PICkit (5 V) » dans le menu Compilation (consommation ≤ 30 mA)."),
    (r"Target Device ID \(0x0\)|Invalid Device ID|device id.*0x0\b",
     "le PICkit ne voit pas le PIC",
     "Vérifie le câble ICSP : 1 MCLR, 2 VDD, 3 VSS, 4 PGD, 5 PGC (la "
     "flèche du PICkit = broche 1), et l'alimentation du PIC."),
    (r"Device ID.*(does not match|mismatch)|doesn't match",
     "le PIC branché n'est pas celui du programme",
     "Change « #cible » dans le programme, ou le PIC sur le support."),
    (r"Verif\w* failed|Verify failed|Verification failed",
     "la vérification a échoué (le PIC ne contient pas ce qui a été écrit)",
     "Recommence ; si ça persiste : câble ICSP plus court, alimentation "
     "plus stable, ou PIC protégé en lecture à effacer."),
    (r"Connection Failed|Failed to connect|No (tool|programmer)|"
     r"PICkit 3 not found|tool.*not (found|connected)|Unable to connect",
     "PICkit 3 non détecté",
     "Branche le PICkit 3 en USB (voyant allumé), ferme MPLAB X IDE/IPE "
     "s'ils sont ouverts, et utilise MPLAB X ≤ 6.20."),
]


@dataclass
class ResultatFlash:
    succes: bool = False
    message: str = ""
    solution: str = ""
    sortie: list = field(default_factory=list)
    duree_s: float = 0.0
    commande: list = field(default_factory=list)


def interpreter(code_retour: int, sortie: str) -> tuple:
    """(succès, explication, solution) à partir de la sortie d'ipecmd."""
    for motif, explication, solution in DIAGNOSTICS:
        if re.search(motif, sortie, re.I):
            return False, explication, solution
    if code_retour == 0:
        return True, "PIC programmé et vérifié", ""
    return False, f"ipecmd a échoué (code {code_retour})", \
        "Voir la sortie de MPLAB IPE ci-dessus."


def flasher(puce: str, fichier_hex: str, alimenter: bool = False,
            journal: Callable[[str], None] = print,
            installation: Optional[InstallationMPLAB] = None,
            delai_s: int = 180) -> ResultatFlash:
    """Programme le PIC ; la sortie d'ipecmd est relayée ligne par ligne."""
    r = ResultatFlash()
    debut = time.monotonic()
    if installation is None:
        installation, info = choisir_mplab()
        if installation is None:
            r.message, r.solution = "MPLAB X IPE non utilisable", info
            return r
        journal(f"→ {info}")
    if not Path(fichier_hex).exists():
        r.message = f"fichier .hex introuvable : {fichier_hex}"
        return r
    # Java sous Windows gère mal les accents et espaces dans les chemins :
    # copie sous un nom simple, passée en relatif depuis son dossier.
    dossier = Path(fichier_hex).resolve().parent
    copie = dossier / "fs_flash.hex"
    if copie != Path(fichier_hex).resolve():
        copie.write_bytes(Path(fichier_hex).read_bytes())
    r.commande = commande(installation, puce, copie.name, alimenter)
    journal("→ Programmation par le PICkit 3 (10 à 30 s)…")
    options = {"creationflags": 0x08000000} \
        if platform.system() == "Windows" else {}
    try:
        proc = subprocess.Popen(
            r.commande, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL, text=True, errors="replace",
            cwd=str(dossier), **options)
        for ligne in proc.stdout:
            ligne = ligne.rstrip()
            if ligne:
                r.sortie.append(ligne)
                journal("   " + ligne)
            if time.monotonic() - debut > delai_s:
                proc.kill()
                r.message = f"délai dépassé ({delai_s} s)"
                return r
        code = proc.wait()
    except OSError as e:
        r.message = f"impossible de lancer ipecmd : {e}"
        return r
    finally:
        if copie != Path(fichier_hex).resolve():
            copie.unlink(missing_ok=True)
    r.succes, r.message, r.solution = interpreter(code, "\n".join(r.sortie))
    if alimenter and r.message == "le montage n'est pas alimenté":
        r.message = "le PICkit n'arrive pas à alimenter le montage"
        r.solution = ("Le PICkit 3 fournit 30 mA au plus : montage trop "
                      "gourmand (LED, relais…) ou court-circuit entre VDD et "
                      "VSS ? Utilise une alimentation externe et décoche "
                      "l'option.")
    r.duree_s = time.monotonic() - debut
    return r


# ═════════════════════════════════════════════════════════════════════
# COMPATIBILITÉ : ancienne interface objet (CLI, tests v8)
# ═════════════════════════════════════════════════════════════════════

class FlasheurPICkit3:
    MODELES_SUPPORTES = {m: m for m in MODELES_SUPPORTES}

    def __init__(self):
        self.installation, self.info = choisir_mplab()
        self.assembleur = "intégré"

    def environnement_pret(self):
        return (self.installation is not None,
                [] if self.installation else [self.info])

    def assembler(self, fichier_asm: str, modele: Optional[str] = None):
        from .assembleur_pic16 import assembler, ErreurAssemblage
        chemin = Path(fichier_asm)
        source = chemin.read_text(encoding="utf-8")
        if modele is None:
            m = re.search(r"LIST\s+p=(\w+)", source, re.I)
            modele = "PIC" + m.group(1).upper() if m else ""
        try:
            texte_hex = assembler(source, modele)
        except ErreurAssemblage as e:
            return False, "", str(e)
        sortie = chemin.with_suffix(".hex")
        sortie.write_text(texte_hex, encoding="ascii")
        return True, str(sortie), "assembleur intégré"

    def flasher(self, modele_pic, fichier_hex, alimenter=False,
                journal=print):
        return flasher(modele_pic, fichier_hex, alimenter, journal,
                       self.installation)


def main(argv=None):
    import sys
    from ..chemins import console_utf8
    console_utf8()
    argv = sys.argv[1:] if argv is None else argv
    print("MPLAB X trouvé :", ", ".join(
        f"{i.texte_version}{'' if i.gere_pickit3 else ' (sans PICkit 3)'}"
        for i in installations_mplab()) or "aucun")
    inst, info = choisir_mplab()
    print(("✓ " if inst else "✗ ") + info)
    if len(argv) >= 2:
        puce, fichier = argv[0], argv[1]
        r = flasher(puce, fichier, "--alimenter" in argv)
        print(("✓ " if r.succes else "✗ ") + r.message)
        if r.solution:
            print("→ " + r.solution)
        return 0 if r.succes else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
