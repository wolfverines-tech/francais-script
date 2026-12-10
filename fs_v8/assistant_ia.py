"""
Assistant IA de Français'Script — un client HTTP simple qui parle à
plusieurs fournisseurs (Gemini, Groq, Mistral, Anthropic, OpenAI, Ollama).

Interface unique :

    resultat = interroger(prompt, systeme, fournisseur, cle, modele)

Renvoie un texte (la réponse du modèle) ou lève ErreurIA en cas de souci.
Aucune bibliothèque tierce : urllib.request suffit et évite de gonfler
l'exe PyInstaller.
"""

from __future__ import annotations
import json
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Callable, Optional


class ErreurIA(Exception):
    """Une requête à l'IA a échoué (réseau, clé, quota, réponse illisible)."""


# ═════════════════════════════════════════════════════════════
# Catalogue des fournisseurs
# ═════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class Fournisseur:
    """Description d'un fournisseur d'IA disponible dans FS."""
    identifiant: str
    nom_affichage: str
    modele_par_defaut: str
    lien_cle: str                   # où récupérer la clé
    palier_gratuit: str             # phrase courte à afficher
    besoin_cle: bool = True
    besoin_reseau: bool = True


CATALOGUE = {
    "gemini": Fournisseur(
        identifiant="gemini",
        nom_affichage="Google Gemini",
        modele_par_defaut="gemini-2.0-flash",
        lien_cle="https://aistudio.google.com/apikey",
        palier_gratuit="1 500 requêtes/jour gratuites, sans carte bancaire"),
    "groq": Fournisseur(
        identifiant="groq",
        nom_affichage="Groq (Llama, Qwen)",
        modele_par_defaut="llama-3.3-70b-versatile",
        lien_cle="https://console.groq.com/keys",
        palier_gratuit="palier gratuit rapide, sans carte bancaire"),
    "mistral": Fournisseur(
        identifiant="mistral",
        nom_affichage="Mistral (français, Europe)",
        modele_par_defaut="mistral-small-latest",
        lien_cle="https://console.mistral.ai/api-keys",
        palier_gratuit="palier gratuit, données en Europe"),
    "anthropic": Fournisseur(
        identifiant="anthropic",
        nom_affichage="Anthropic (Claude)",
        modele_par_defaut="claude-sonnet-4-5",
        lien_cle="https://console.anthropic.com/settings/keys",
        palier_gratuit="5 $ offerts à l'ouverture du compte"),
    "openai": Fournisseur(
        identifiant="openai",
        nom_affichage="OpenAI (GPT)",
        modele_par_defaut="gpt-4o-mini",
        lien_cle="https://platform.openai.com/api-keys",
        palier_gratuit="payant, 5 $ minimum sur le compte"),
    "ollama": Fournisseur(
        identifiant="ollama",
        nom_affichage="Ollama (local, offline)",
        modele_par_defaut="qwen2.5-coder:7b",
        lien_cle="https://ollama.com/download",
        palier_gratuit="tourne sur votre PC, sans internet ni compte",
        besoin_cle=False, besoin_reseau=False),
}


DEFAUT = "gemini"       # le fournisseur proposé au premier lancement


# ═════════════════════════════════════════════════════════════
# Point d'entrée
# ═════════════════════════════════════════════════════════════

TIMEOUT_S = 60


def interroger(prompt: str,
               systeme: str,
               fournisseur: str,
               cle: str = "",
               modele: str = "",
               timeout: float = TIMEOUT_S,
               journal: Optional[Callable[[str], None]] = None) -> str:
    """Envoie une requête à l'IA et renvoie sa réponse texte.

    prompt : ce que demande l'utilisateur
    systeme : le préambule qui décrit le langage FS et la cible
    fournisseur : identifiant dans CATALOGUE
    cle : clé API (ignorée pour Ollama)
    modele : nom précis du modèle ou "" pour le défaut du fournisseur
    """
    if fournisseur not in CATALOGUE:
        raise ErreurIA(f"Fournisseur inconnu : {fournisseur!r}. "
                       f"Choix : {', '.join(CATALOGUE)}")
    f = CATALOGUE[fournisseur]
    modele = modele or f.modele_par_defaut
    if f.besoin_cle and not cle:
        raise ErreurIA(
            f"Clé API manquante pour {f.nom_affichage}. "
            f"Récupère-la sur {f.lien_cle} et colle-la dans les préférences.")
    if journal:
        journal(f"IA : {f.nom_affichage} / {modele}")
    handler = _HANDLERS[fournisseur]
    return handler(prompt, systeme, cle, modele, timeout)


# ═════════════════════════════════════════════════════════════
# Utilitaires HTTP
# ═════════════════════════════════════════════════════════════

def _post_json(url: str, entetes: dict, corps: dict,
               timeout: float) -> dict:
    donnees = json.dumps(corps).encode("utf-8")
    requete = urllib.request.Request(url, data=donnees, headers=entetes,
                                     method="POST")
    contexte = ssl.create_default_context()
    try:
        with urllib.request.urlopen(requete, timeout=timeout,
                                    context=contexte) as reponse:
            texte = reponse.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8", errors="replace")[:500]
        except Exception:
            pass
        raise ErreurIA(
            f"Le fournisseur a répondu par une erreur ({e.code} {e.reason})."
            + (f"\nDétail : {detail}" if detail else "")
            + "\nVérifie ta clé, ton quota et ta connexion internet.")
    except urllib.error.URLError as e:
        raise ErreurIA(
            f"Impossible de joindre le fournisseur : {e.reason}.\n"
            f"Vérifie ta connexion internet.")
    try:
        return json.loads(texte)
    except json.JSONDecodeError as e:
        raise ErreurIA(f"Réponse illisible : {e}\n{texte[:300]}")


# ═════════════════════════════════════════════════════════════
# Implémentations par fournisseur
# ═════════════════════════════════════════════════════════════

def _appel_gemini(prompt, systeme, cle, modele, timeout):
    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
           f"{modele}:generateContent?key={cle}")
    corps = {
        "systemInstruction": {"parts": [{"text": systeme}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 2048},
    }
    reponse = _post_json(url, {"Content-Type": "application/json"},
                         corps, timeout)
    try:
        return reponse["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError, TypeError):
        raise ErreurIA(f"Réponse Gemini inattendue : {reponse}")


def _appel_groq(prompt, systeme, cle, modele, timeout):
    return _appel_openai_compatible(
        "https://api.groq.com/openai/v1/chat/completions",
        prompt, systeme, cle, modele, timeout)


def _appel_mistral(prompt, systeme, cle, modele, timeout):
    return _appel_openai_compatible(
        "https://api.mistral.ai/v1/chat/completions",
        prompt, systeme, cle, modele, timeout)


def _appel_openai(prompt, systeme, cle, modele, timeout):
    return _appel_openai_compatible(
        "https://api.openai.com/v1/chat/completions",
        prompt, systeme, cle, modele, timeout)


def _appel_openai_compatible(url, prompt, systeme, cle, modele, timeout):
    """OpenAI, Groq et Mistral partagent la même API."""
    corps = {
        "model": modele,
        "messages": [{"role": "system", "content": systeme},
                     {"role": "user", "content": prompt}],
        "temperature": 0.3,
        "max_tokens": 2048,
    }
    entetes = {"Content-Type": "application/json",
               "Authorization": f"Bearer {cle}"}
    reponse = _post_json(url, entetes, corps, timeout)
    try:
        return reponse["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise ErreurIA(f"Réponse inattendue : {reponse}")


def _appel_anthropic(prompt, systeme, cle, modele, timeout):
    url = "https://api.anthropic.com/v1/messages"
    corps = {
        "model": modele,
        "max_tokens": 2048,
        "temperature": 0.3,
        "system": systeme,
        "messages": [{"role": "user", "content": prompt}],
    }
    entetes = {"Content-Type": "application/json",
               "x-api-key": cle,
               "anthropic-version": "2023-06-01"}
    reponse = _post_json(url, entetes, corps, timeout)
    try:
        return reponse["content"][0]["text"]
    except (KeyError, IndexError, TypeError):
        raise ErreurIA(f"Réponse Anthropic inattendue : {reponse}")


def _appel_ollama(prompt, systeme, cle, modele, timeout):
    url = "http://localhost:11434/api/chat"
    corps = {
        "model": modele,
        "messages": [{"role": "system", "content": systeme},
                     {"role": "user", "content": prompt}],
        "stream": False,
        "options": {"temperature": 0.3},
    }
    reponse = _post_json(url, {"Content-Type": "application/json"},
                         corps, timeout)
    try:
        return reponse["message"]["content"]
    except (KeyError, TypeError):
        raise ErreurIA(f"Réponse Ollama inattendue : {reponse}")


_HANDLERS = {
    "gemini": _appel_gemini,
    "groq": _appel_groq,
    "mistral": _appel_mistral,
    "anthropic": _appel_anthropic,
    "openai": _appel_openai,
    "ollama": _appel_ollama,
}


# ═════════════════════════════════════════════════════════════
# Ollama : détection au démarrage
# ═════════════════════════════════════════════════════════════

def ollama_disponible(timeout: float = 1.0) -> bool:
    """Renvoie vrai si Ollama tourne sur localhost:11434."""
    try:
        with urllib.request.urlopen("http://localhost:11434/api/tags",
                                    timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def ollama_modeles(timeout: float = 2.0) -> list:
    """Liste les modèles installés dans Ollama."""
    try:
        with urllib.request.urlopen("http://localhost:11434/api/tags",
                                    timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
            return [m["name"] for m in data.get("models", [])]
    except Exception:
        return []
