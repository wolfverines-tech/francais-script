"""
Remplacement des emojis hors plan de base Unicode (U+1F…) par des
symboles BMP, affichables par Tk sous Windows (Segoe UI Symbol).

Tk 8.6 découpe les emojis U+1F… en deux moitiés UTF-16 et affiche
« □□ » ; les symboles U+2xxx s'affichent partout.

Usage (outil de maintenance) :  python -m fs_v8.outils_icones
"""
from __future__ import annotations
from pathlib import Path

CORRESPONDANCE = {
    "🇫🇷 ": "", "🇫🇷": "",
    "📄": "✎", "📂": "☰", "💾": "⬇", "🖥": "⌨", "📡": "≋", "🔌": "▦",
    "🎨": "✐", "🔘": "●", "🧱": "▤", "📊": "▥", "📥": "⇤", "🗑": "✖",
    "📌": "▸", "🎛": "◐", "🔄": "↻", "🏷": "¶", "📝": "▭", "🔽": "▾",
    "🎚": "↔", "🧩": "◆", "🧹": "⌫", "🔧": "⚙", "🎬": "★", "🔀": "⇄",
    "🔢": "±", "📦": "▣", "📋": "☷", "🖨": "⇩", "👋": "✋", "🪟": "▢",
    "🚀": "➤", "🎯": "◎", "💡": "✦", "\ufe0f": "",
}

FICHIERS_UI = ["ide_graphique.py", "designer_pc.py", "vue_blocs.py",
               "vue_cablage.py", "wizard_nouveau_projet.py",
               "simulateur_ecran.py", "simulateur_pic_fenetre.py",
               "designer_ecran.py", "designer_fenetre.py",
               "vue_montage.py"]


def convertir(texte: str) -> str:
    for ancien, nouveau in CORRESPONDANCE.items():
        texte = texte.replace(ancien, nouveau)
    return texte


def hors_bmp(texte: str) -> set:
    return {c for c in texte if ord(c) > 0xFFFF}


if __name__ == "__main__":
    base = Path(__file__).parent
    for nom in FICHIERS_UI:
        f = base / nom
        avant = f.read_text(encoding="utf-8")
        apres = convertir(avant)
        reste = hors_bmp(apres)
        if apres != avant:
            f.write_text(apres, encoding="utf-8")
        print(f"{nom:28} {'modifié' if apres != avant else 'inchangé'}"
              f"{'  ⚠ reste : ' + ''.join(reste) if reste else ''}")
