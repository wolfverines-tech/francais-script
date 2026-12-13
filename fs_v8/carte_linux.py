"""
Français'Script 10 — Envoi d'un programme sur une carte Linux
=============================================================

La carte (Raspberry Pi, Orange Pi…) est sur le même réseau que le PC.
Tout passe par SSH, déjà intégré à Windows 10 et 11 (commandes ssh, scp,
ssh-keygen) : rien à installer sur le PC.

Trois actions, à la souris :
  1. Associer ce PC à la carte (une seule fois) : crée une clé sur le PC et
     la dépose sur la carte. Le mot de passe de la carte est demandé une
     seule fois, dans une fenêtre noire.
  2. Préparer la carte (une seule fois) : installe la bibliothèque des
     broches (python3-libgpiod) et donne à l'utilisateur le droit de s'en
     servir. Demande le mot de passe (sudo).
  3. Envoyer et lancer : copie le programme dans ~/francais_script/ et le
     lance ; ce qu'il affiche arrive dans les Messages de l'IDE.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tkinter as tk
from pathlib import Path

from . import chemins

DOSSIER_CARTE = "francais_script"
REGLE_UDEV = ('SUBSYSTEM=="gpio", KERNEL=="gpiochip*", GROUP="gpio", '
              'MODE="0660"')


def _fichier_reglages() -> Path:
    return chemins.dossier_utilisateur() / "cartes_linux.json"


def lire_reglages() -> dict:
    try:
        return json.loads(_fichier_reglages().read_text(encoding="utf-8"))
    except Exception:
        return {"adresse": "", "utilisateur": ""}


def ecrire_reglages(r: dict):
    try:
        _fichier_reglages().write_text(json.dumps(r, ensure_ascii=False),
                                       encoding="utf-8")
    except OSError:
        pass


def cle_ssh() -> Path:
    return Path.home() / ".ssh" / "id_ed25519"


def ssh_disponible() -> bool:
    return shutil.which("ssh") is not None and shutil.which("scp") is not None


def options_ssh(lot=True) -> list:
    o = ["-o", "StrictHostKeyChecking=accept-new", "-o", "ConnectTimeout=8"]
    if lot:
        o += ["-o", "BatchMode=yes"]          # jamais de question cachée
    return o


def commandes_association(utilisateur, adresse) -> list:
    """Commandes à taper (fenêtre noire) pour associer le PC à la carte."""
    cle = cle_ssh()
    cmds = []
    if not cle.exists():
        if os.name == "nt":
            cmds.append(f'if not exist "{cle.parent}" mkdir "{cle.parent}"')
        cmds.append(f'ssh-keygen -t ed25519 -N "" -f "{cle}"')
    commande_distante = ("mkdir -p ~/.ssh && chmod 700 ~/.ssh && "
                         "cat >> ~/.ssh/authorized_keys && "
                         "chmod 600 ~/.ssh/authorized_keys")
    lecture = "type" if os.name == "nt" else "cat"
    cmds.append(f'{lecture} "{cle}.pub" | ssh -o StrictHostKeyChecking='
                f'accept-new {utilisateur}@{adresse} "{commande_distante}"')
    return cmds


def commande_preparation() -> str:
    """Commande envoyée à la carte. Le script est transmis encodé en base64 :
    aucun guillemet ne risque d'être mal compris par la console Windows."""
    import base64
    script = script_preparation()
    return ("echo " + base64.b64encode(script.encode()).decode() +
            " | base64 -d | bash")


def script_preparation() -> str:
    """Ce qui est lancé sur la carte (avec sudo) pour pouvoir piloter les
    broches sans être administrateur."""
    return ("set -e\n"
            "sudo apt-get update && "
            "sudo apt-get install -y python3-libgpiod python3-serial "
            "python3-tk && "
            "sudo groupadd -f gpio && sudo usermod -aG gpio $USER && "
            f"echo '{REGLE_UDEV}' | "
            "sudo tee /etc/udev/rules.d/99-francais-script-gpio.rules && "
            "sudo udevadm control --reload-rules && sudo udevadm trigger && "
            "echo && echo 'Carte prête. Redémarre-la une fois "
            "(sudo reboot) pour que les droits soient pris en compte.'\n")


def ouvrir_fenetre_noire(titre: str, commandes: list):
    """Lance des commandes dans une console visible (le mot de passe y est
    tapé par l'utilisateur, jamais vu par Français'Script)."""
    if os.name == "nt":
        script = Path(chemins.dossier_utilisateur()) / "carte_linux.cmd"
        lignes = ["@echo off", "chcp 65001 >nul", f"title {titre}",
                  "echo.", f"echo   {titre}", "echo."]
        for c in commandes:
            lignes.append(c)
            lignes.append("if errorlevel 1 goto erreur")
        lignes += ["echo.", "echo   Termine. Tu peux fermer cette fenetre.",
                   "pause >nul", "exit /b",
                   ":erreur", "echo.",
                   "echo   Une etape a echoue : lis le message ci-dessus.",
                   "pause >nul"]
        script.write_text("\r\n".join(lignes), encoding="utf-8")
        subprocess.Popen(["cmd", "/c", "start", titre, "cmd", "/c",
                          str(script)], creationflags=0x08000000)
        return True
    for term in ("x-terminal-emulator", "gnome-terminal", "konsole",
                 "xterm"):
        if shutil.which(term):
            ligne = " && ".join(commandes) + "; read -p 'Entrée pour fermer'"
            subprocess.Popen([term, "-e", "bash", "-c", ligne])
            return True
    return False


def commande_lancement(utilisateur, adresse, fichier_distant, fenetre=False):
    """ssh qui lance le programme sur la carte et renvoie sa sortie.
    -tt : la fermeture de la connexion (bouton Arrêter) arrête aussi le
    programme sur la carte."""
    prefixe = "DISPLAY=:0 " if fenetre else ""
    return (["ssh", "-tt"] + options_ssh() +
            [f"{utilisateur}@{adresse}",
             f"cd ~/{DOSSIER_CARTE} && {prefixe}PYTHONUNBUFFERED=1 "
             f"python3 -u {fichier_distant}"])


def copier(utilisateur, adresse, fichier_local: Path, nom_distant: str):
    """Copie le programme sur la carte. Renvoie (ok, message)."""
    base = {"capture_output": True, "text": True, "timeout": 30,
            **chemins.options_processus()}
    r = subprocess.run(["ssh"] + options_ssh() +
                       [f"{utilisateur}@{adresse}",
                        f"mkdir -p ~/{DOSSIER_CARTE}"], **base)
    if r.returncode != 0:
        return False, expliquer_erreur(r.stderr or r.stdout)
    r = subprocess.run(["scp"] + options_ssh() +
                       [str(fichier_local),
                        f"{utilisateur}@{adresse}:{DOSSIER_CARTE}/"
                        f"{nom_distant}"], **base)
    if r.returncode != 0:
        return False, expliquer_erreur(r.stderr or r.stdout)
    return True, ""


def expliquer_erreur(texte: str) -> str:
    t = (texte or "").lower()
    if "permission denied" in t:
        return ("la carte refuse la connexion : fais d'abord « Associer ce PC "
                "à la carte » (une seule fois)")
    if "could not resolve" in t or "name or service not known" in t:
        return ("adresse introuvable : vérifie l'adresse de la carte "
                "(ex. 192.168.1.42, ou raspberrypi.local)")
    if "timed out" in t or "no route" in t or "unreachable" in t:
        return ("la carte ne répond pas : est-elle allumée et sur le même "
                "réseau que le PC ?")
    if "connection refused" in t:
        return ("la carte refuse SSH : active SSH sur la carte "
                "(Raspberry Pi : sudo raspi-config › Interface › SSH)")
    if "host key verification failed" in t:
        return ("la carte a changé (nouvelle carte SD ?) : supprime sa ligne "
                "dans le fichier .ssh/known_hosts du PC")
    return (texte or "erreur inconnue").strip()


class DialogueCarteLinux:
    """Fenêtre « Envoyer à la carte Linux »."""

    def __init__(self, parent, couleurs, cible, a_envoyer, journal):
        """a_envoyer(utilisateur, adresse) : lancé par le bouton principal."""
        C = couleurs
        self.r = lire_reglages()
        self.f = f = tk.Toplevel(parent)
        f.title(f"Envoyer à la carte — {cible.modele}")
        f.configure(bg=C.BG_APP)
        f.transient(parent)
        f.resizable(False, False)
        tk.Label(f, text=f"Envoyer à la carte {cible.modele}", bg=C.BG_APP,
                 fg=C.TEXT_MAIN, font=("Segoe UI", 13, "bold")).pack(
            anchor="w", padx=16, pady=(14, 2))
        tk.Label(f, text=("La carte doit être allumée, sur le même réseau que "
                          "le PC, avec SSH activé."), bg=C.BG_APP,
                 fg=C.TEXT_DIM, font=("Segoe UI", 10)).pack(anchor="w",
                                                           padx=16)
        g = tk.Frame(f, bg=C.BG_APP)
        g.pack(fill="x", padx=16, pady=10)
        self.v_adr = tk.StringVar(value=self.r.get("adresse", ""))
        defaut = "pi" if cible.nom.startswith("Raspberry") else ""
        self.v_util = tk.StringVar(value=self.r.get("utilisateur") or defaut)
        for i, (lib, var, aide) in enumerate((
                ("Adresse de la carte", self.v_adr,
                 "ex. 192.168.1.42 ou raspberrypi.local"),
                ("Utilisateur", self.v_util, "le nom choisi à l'installation"))):
            tk.Label(g, text=lib, bg=C.BG_APP, fg=C.TEXT_MAIN,
                     font=("Segoe UI", 10)).grid(row=i, column=0, sticky="w",
                                                 pady=3)
            tk.Entry(g, textvariable=var, width=28, font=("Consolas", 11),
                     bg=C.BG_PANEL, fg=C.TEXT_MAIN, insertbackground="white",
                     relief="flat").grid(row=i, column=1, padx=8)
            tk.Label(g, text=aide, bg=C.BG_APP, fg=C.TEXT_MUTED,
                     font=("Segoe UI", 8)).grid(row=i, column=2, sticky="w")

        style = dict(relief="flat", bd=0, padx=14, pady=7, fg="white",
                     font=("Segoe UI", 10, "bold"), cursor="hand2", anchor="w")
        etapes = tk.Frame(f, bg=C.BG_APP)
        etapes.pack(fill="x", padx=16)
        tk.Label(etapes, text="UNE SEULE FOIS", bg=C.BG_APP, fg=C.TEXT_MUTED,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(4, 2))
        tk.Button(etapes, text="①  Associer ce PC à la carte "
                  "(mot de passe demandé une fois)", bg=C.BG_PANEL_2,
                  command=self._associer, **style).pack(fill="x", pady=2)
        tk.Button(etapes, text="②  Préparer la carte : bibliothèque des "
                  "broches et droits d'accès", bg=C.BG_PANEL_2,
                  command=self._preparer, **style).pack(fill="x", pady=2)
        tk.Label(etapes, text="ENSUITE, À CHAQUE FOIS", bg=C.BG_APP,
                 fg=C.TEXT_MUTED, font=("Segoe UI", 8, "bold")).pack(
            anchor="w", pady=(10, 2))
        tk.Button(etapes, text="⬆  Envoyer et lancer le programme",
                  bg=C.SUCCESS, command=self._envoyer,
                  **style).pack(fill="x", pady=2)
        self.etat = tk.Label(f, text="", bg=C.BG_APP, fg=C.TEXT_DIM,
                             font=("Segoe UI", 9), wraplength=560,
                             justify="left")
        self.etat.pack(anchor="w", padx=16, pady=(8, 2))
        tk.Button(f, text="Fermer", bg=C.BG_PANEL_2, command=f.destroy,
                  relief="flat", bd=0, padx=14, pady=5, fg="white",
                  font=("Segoe UI", 10)).pack(anchor="e", padx=16, pady=12)
        self.a_envoyer, self.journal, self.C = a_envoyer, journal, C
        if not ssh_disponible():
            self._dire("SSH est introuvable sur ce PC. Sous Windows 10/11 : "
                       "Paramètres › Applications › Fonctionnalités "
                       "facultatives › ajouter « Client OpenSSH ».", False)

    def _valeurs(self):
        adr, util = self.v_adr.get().strip(), self.v_util.get().strip()
        if not adr or not util:
            self._dire("Indique l'adresse de la carte et l'utilisateur.",
                       False)
            return None
        self.r.update(adresse=adr, utilisateur=util)
        ecrire_reglages(self.r)
        return util, adr

    def _dire(self, texte, ok=None):
        self.etat.config(text=texte, fg=(self.C.SUCCESS if ok else
                                         self.C.TEXT_DIM if ok is None
                                         else "#ff6b6b"))

    def _associer(self):
        v = self._valeurs()
        if not v:
            return
        if ouvrir_fenetre_noire("Associer ce PC a la carte",
                                commandes_association(*v)):
            self._dire("Une fenêtre noire s'est ouverte : tape le mot de "
                       "passe de la carte quand il est demandé (rien ne "
                       "s'affiche pendant la frappe, c'est normal).")

    def _preparer(self):
        v = self._valeurs()
        if not v:
            return
        util, adr = v
        cmd = (f'ssh -t -o StrictHostKeyChecking=accept-new {util}@{adr} '
               f'"{commande_preparation()}"')
        if ouvrir_fenetre_noire("Preparer la carte", [cmd]):
            self._dire("Une fenêtre noire s'est ouverte : la carte installe "
                       "ce qu'il faut (1 à 3 minutes, mot de passe demandé "
                       "par sudo). Redémarre ensuite la carte une fois.")

    def _envoyer(self):
        v = self._valeurs()
        if not v:
            return
        self._dire("Envoi en cours…")
        self.f.update_idletasks()
        ok, msg = self.a_envoyer(*v)
        if ok:
            self._dire("Programme lancé sur la carte : sa sortie s'affiche "
                       "dans les Messages. ■ Arrêter le stoppe.", True)
        else:
            self._dire("✗ " + msg, False)
