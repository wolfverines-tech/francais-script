"""
Français'Script — Le bornier : les réglages d'une appli deviennent pilotables
=============================================================================

Un curseur ou un compteur posé dans le Designer porte déjà tout ce qu'il
faut pour être piloté de l'extérieur : un nom, un minimum, un maximum.
Ce module ajoute au programme généré de quoi le dire au bornier d'Établi,
qui associe alors n'importe quel bouton physique à n'importe quel réglage.

Rien à écrire dans le programme Français'Script : poser le curseur suffit.

Le code ci-dessous n'emploie que la bibliothèque standard de Python — il
parle le WebSocket à la main — pour que l'appli reste un fichier unique,
sans rien à installer.
"""

# Fonctions dont la présence déclenche l'ajout du runtime
FONCTIONS_BORNIER = ("creer_slider", "creer_compteur")

PORT_BORNIER = 7811

RUNTIME_BORNIER = '''
# ─── Le bornier (Établi) : les réglages de cette appli sont pilotables ───
# Python standard uniquement : rien à installer.
# Sans Établi en marche, ce code ne fait rien et ne ralentit rien.
import base64 as _bo_b64
import json as _bo_json
import os as _bo_os
import socket as _bo_sock
import struct as _bo_struct
import threading as _bo_fil
import time as _bo_temps

_fs_bornier = None
_BO_PORT = 7811


class _FsBornier:
    """Liaison avec le bornier d'Établi, sur 127.0.0.1 seulement."""

    def __init__(self, nom, reglages):
        self.nom = nom
        self.reglages = reglages
        self.prise = None
        self.tampon = b""
        self.recus = []            # (nom du réglage, valeur) à appliquer
        self.verrou = _bo_fil.Lock()       # garde self.recus
        self.plume = _bo_fil.Lock()        # garde l'écriture sur la prise
        self.essais = 0
        self.vu = False
        self.dernieres = {}

    # ── la poignée de main ──

    def _poignee(self):
        p = _bo_sock.create_connection(("127.0.0.1", _BO_PORT), 2)
        p.settimeout(3)
        cle = _bo_b64.b64encode(_bo_os.urandom(16)).decode()
        p.sendall(("GET / HTTP/1.1\\r\\n"
                   "Host: 127.0.0.1:" + str(_BO_PORT) + "\\r\\n"
                   "Upgrade: websocket\\r\\n"
                   "Connection: Upgrade\\r\\n"
                   "Sec-WebSocket-Key: " + cle + "\\r\\n"
                   "Sec-WebSocket-Version: 13\\r\\n\\r\\n").encode())
        tete = b""
        while b"\\r\\n\\r\\n" not in tete:
            bout = p.recv(1024)
            if not bout:
                raise OSError("le bornier a raccroche")
            tete += bout
            if len(tete) > 16384:
                raise OSError("reponse trop longue")
        if b" 101" not in tete.split(b"\\r\\n")[0]:
            raise OSError("ce n'est pas le bornier")
        p.settimeout(None)
        return p, tete.split(b"\\r\\n\\r\\n", 1)[1]

    # ── lire ──

    def _lire(self, combien):
        while len(self.tampon) < combien:
            bout = self.prise.recv(4096)
            if not bout:
                raise OSError("fin de liaison")
            self.tampon += bout
        morceau = self.tampon[:combien]
        self.tampon = self.tampon[combien:]
        return morceau

    def _trame(self):
        """Le texte d'une trame, ou None si ce n'en est pas une."""
        tete = self._lire(2)
        code = tete[0] & 0x0F
        longueur = tete[1] & 0x7F
        masque = tete[1] & 0x80
        if longueur == 126:
            longueur = _bo_struct.unpack(">H", self._lire(2))[0]
        elif longueur == 127:
            longueur = _bo_struct.unpack(">Q", self._lire(8))[0]
        if longueur > (1 << 20):
            raise OSError("trame demesuree")
        cle = self._lire(4) if masque else b""
        charge = self._lire(longueur) if longueur else b""
        if cle:
            charge = bytes(o ^ cle[i % 4] for i, o in enumerate(charge))
        if code == 8:
            raise OSError("le bornier ferme")
        if code == 9:                      # on lui rend son ping
            self._brut(0x8A, charge)
            return None
        if code != 1:
            return None
        return charge.decode("utf-8", "replace")

    # ── écrire ──

    def _brut(self, premier, charge):
        n = len(charge)
        trame = bytearray([premier])
        if n < 126:
            trame.append(0x80 | n)
        elif n < 65536:
            trame.append(0x80 | 126)
            trame += _bo_struct.pack(">H", n)
        else:
            trame.append(0x80 | 127)
            trame += _bo_struct.pack(">Q", n)
        cle = _bo_os.urandom(4)
        trame += cle
        trame += bytes(o ^ cle[i % 4] for i, o in enumerate(charge))
        with self.plume:
            if self.prise is not None:
                self.prise.sendall(bytes(trame))

    def envoyer(self, objet):
        try:
            self._brut(0x81, _bo_json.dumps(objet).encode())
        except Exception:
            pass

    # ── le fil qui écoute ──

    def _bonjour(self):
        self.envoyer({"quoi": "bonjour", "appli": self.nom,
                      "reglages": [{"nom": r["nom"], "titre": r["titre"],
                                    "min": r["mini"], "max": r["maxi"],
                                    "pas": 1, "valeur": r["depart"]}
                                   for r in self.reglages]})

    def _tourner(self):
        while True:
            try:
                self.prise, self.tampon = self._poignee()
                self.vu = True
                self.essais = 0
                self._bonjour()
                # à chaque (re)connexion, le pouls redira les valeurs
                # du moment, même si on a bougé un curseur entre-temps
                self.dernieres = {}
                while True:
                    texte = self._trame()
                    if texte is None:
                        continue
                    try:
                        message = _bo_json.loads(texte)
                    except Exception:
                        continue
                    if not isinstance(message, dict):
                        continue
                    if message.get("quoi") == "regle":
                        with self.verrou:
                            self.recus.append((message.get("reglage"),
                                               message.get("valeur")))
            except Exception:
                pass
            with self.plume:
                try:
                    if self.prise is not None:
                        self.prise.close()
                except Exception:
                    pass
                self.prise = None
            self.essais += 1
            if not self.vu and self.essais > 4:
                return        # pas de bornier ici : on cesse de frapper
            _bo_temps.sleep(3)

    def demarrer(self):
        fil = _bo_fil.Thread(target=self._tourner, daemon=True)
        fil.start()


def _fs_bornier_titre(nom):
    """« vitesse_moteur » devient « Vitesse moteur »."""
    mots = str(nom).replace("_", " ").strip()
    return mots[:1].upper() + mots[1:] if mots else str(nom)


def _fs_bornier_brancher():
    """Donne un nom à chaque réglage et se présente au bornier."""
    global _fs_bornier
    if not _fs_reglages or _fs_fenetre is None or _fs_bornier is not None:
        return
    # le nom de la variable du programme est le nom du réglage
    for cle, valeur in list(globals().items()):
        if cle.startswith("_"):
            continue
        for r in _fs_reglages:
            if r["nom"] is None and valeur is r["w"]:
                r["nom"] = cle
                break
    pris = set()
    reglages = []
    for rang, r in enumerate(_fs_reglages, 1):
        nom = r["nom"] or ("reglage_" + str(rang))
        while nom in pris:
            nom = nom + "_" + str(rang)
        pris.add(nom)
        r["nom"], r["titre"] = nom, _fs_bornier_titre(nom)
        reglages.append(r)
    try:
        appli = _fs_fenetre.title() or "Français'Script"
    except Exception:
        appli = "Français'Script"
    _fs_bornier = _FsBornier(appli, reglages)
    _fs_bornier.demarrer()
    _fs_bornier_pouls()


def _fs_bornier_pouls():
    """Sur le fil de la fenêtre : applique ce qui arrive, dit ce qui change."""
    if _fs_bornier is None or _fs_fenetre is None:
        return
    with _fs_bornier.verrou:
        a_faire = list(_fs_bornier.recus)
        del _fs_bornier.recus[:]
    for nom, valeur in a_faire:
        for r in _fs_bornier.reglages:
            if r["nom"] != nom:
                continue
            try:
                # jamais hors de la plage du réglage (le compteur ne
                # se borne pas tout seul, contrairement au curseur)
                valeur = float(valeur)
                valeur = max(r["mini"], min(r["maxi"], valeur))
                if valeur == int(valeur):
                    valeur = int(valeur)
                changer_valeur(r["w"], valeur)
                # le Scale appelle l'action tout seul, pas le Spinbox
                if r["action"] and isinstance(r["w"], _tk.Spinbox):
                    _fs_appel(r["action"])
            except Exception:
                pass
    for r in _fs_bornier.reglages:
        try:
            v = lire_valeur(r["w"])
        except Exception:
            continue
        if _fs_bornier.dernieres.get(r["nom"]) != v:
            _fs_bornier.dernieres[r["nom"]] = v
            _fs_bornier.envoyer({"quoi": "valeur", "reglage": r["nom"],
                                 "valeur": v})
    try:
        _fs_fenetre.after(120, _fs_bornier_pouls)
    except Exception:
        pass

'''
