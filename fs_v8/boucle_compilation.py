"""
Boucle de compilation pour l'assistant IA.

Après réception du code proposé par l'IA, on tente de le compiler pour
la cible en cours. Si ça échoue, on renvoie l'erreur à l'IA avec un
message court en français demandant la correction, jusqu'à 2 essais
supplémentaires.

Ce module est purement du texte : il extrait le code d'une réponse
Markdown, essaie de le compiler, et si nécessaire fabrique un prompt
de correction. Il ne parle pas à l'IA directement — c'est le dialogue
qui orchestre.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Optional

from .noyau.parseur import parser
from .noyau.validation import valider
from .backends.backend_base import obtenir_backend


@dataclass
class ResultatEssai:
    """Résultat d'un essai de compilation du code proposé par l'IA."""
    reussi: bool
    code_extrait: str
    erreurs: list          # liste de chaînes lisibles
    reponse_brute: str     # ce que l'IA avait envoyé


def tester_code(reponse_brute: str, cible) -> ResultatEssai:
    """Extrait le code de la réponse et tente de le compiler."""
    from .dialogue_ia import _extraire_code
    code = _extraire_code(reponse_brute)
    if not code:
        return ResultatEssai(False, "", ["Aucun code trouvé dans la réponse."],
                              reponse_brute)
    # On accepte que l'IA oublie la ligne #cible : on la rajoute au besoin
    if "#cible" not in code:
        code = f"#cible {cible.nom}\n{code}"
    try:
        programme = parser(code)
    except Exception as e:
        return ResultatEssai(False, code,
                              [f"Erreur d'analyse : {e}"], reponse_brute)
    # Vérifier que la cible du programme correspond
    if programme.cible != cible.nom:
        return ResultatEssai(False, code,
            [f"La cible du programme ({programme.cible}) ne correspond "
             f"pas à la cible en cours ({cible.nom})."], reponse_brute)
    # Validation sémantique
    rapport = valider(programme)
    if not rapport.valide():
        erreurs = [str(e) for e in rapport.erreurs()]
        return ResultatEssai(False, code, erreurs, reponse_brute)
    # Compilation
    backend = obtenir_backend(cible)
    resultat = backend.compiler(programme)
    if not resultat.succes:
        return ResultatEssai(False, code, list(resultat.erreurs),
                              reponse_brute)
    return ResultatEssai(True, code, [], reponse_brute)


def prompt_de_correction(essai: ResultatEssai) -> str:
    """Fabrique un message à envoyer à l'IA pour corriger le code."""
    erreurs_texte = "\n".join(f"- {e}" for e in essai.erreurs[:6])
    return (
        "Le code que tu m'as proposé ne compile pas.\n"
        "Voici les erreurs signalées par Français'Script :\n\n"
        f"{erreurs_texte}\n\n"
        "Corrige le code en tenant compte de ces erreurs. "
        "Renvoie une nouvelle version complète dans un bloc ```, "
        "en n'utilisant QUE les fonctions natives listées dans mon "
        "premier message. Pas d'explication supplémentaire, juste le "
        "code corrigé.")
