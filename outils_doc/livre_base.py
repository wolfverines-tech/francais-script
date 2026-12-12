"""Outils de mise en page du livre d'apprentissage de Français'Script.

Chaque programme du livre est VÉRIFIÉ à la fabrication :
  - il doit passer la vérification et la compilation pour sa carte ;
  - sur PC, il est exécuté et ce qu'il affiche est recopié dans le livre
    (les réponses tapées au clavier sont fournies par le livre).
La fabrication s'arrête au moindre programme faux.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from textwrap import dedent

ICI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ICI))

from reportlab.lib.pagesizes import A4                          # noqa: E402
from reportlab.lib.units import cm                              # noqa: E402
from reportlab.lib import colors                                # noqa: E402
from reportlab.lib.styles import ParagraphStyle                 # noqa: E402
from reportlab.lib.enums import TA_CENTER                       # noqa: E402
from reportlab.pdfbase import pdfmetrics                        # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont                    # noqa: E402
from reportlab.pdfbase.pdfmetrics import registerFontFamily     # noqa: E402
from reportlab.platypus import (BaseDocTemplate, PageTemplate,  # noqa: E402
                                Frame, Paragraph, Spacer, Image, Table,
                                TableStyle, PageBreak, KeepTogether,
                                NextPageTemplate, CondPageBreak)
from reportlab.platypus.tableofcontents import TableOfContents  # noqa: E402
from PIL import Image as PILImage                               # noqa: E402

from fs_v8.noyau.parseur import parser                          # noqa: E402
from fs_v8.noyau.validation import valider                      # noqa: E402
from fs_v8.backends.backend_base import obtenir_backend         # noqa: E402

VERSION = "11.2.1"
IMG = "/tmp/manuel/img/"

D = "/usr/share/fonts/truetype/dejavu/"
pdfmetrics.registerFont(TTFont("DV", D + "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DV-B", D + "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("DV-I", D + "DejaVuSans-Oblique.ttf"))
pdfmetrics.registerFont(TTFont("DVM", D + "DejaVuSansMono.ttf"))
pdfmetrics.registerFont(TTFont("DVM-B", D + "DejaVuSansMono-Bold.ttf"))
registerFontFamily("DV", normal="DV", bold="DV-B", italic="DV-I",
                   boldItalic="DV-B")

VIOLET = colors.HexColor("#6d28d9")
VIOLET_CLAIR = colors.HexColor("#ede9fe")
GRIS = colors.HexColor("#4b5563")
CODE_FOND = colors.HexColor("#f3f0ff")
CONSOLE_FOND = colors.HexColor("#1f2937")
VERT = colors.HexColor("#047857")

S = {
    "titre": ParagraphStyle("titre", fontName="DV-B", fontSize=30,
                            leading=36, textColor=VIOLET, alignment=TA_CENTER),
    "sous": ParagraphStyle("sous", fontName="DV", fontSize=13, leading=18,
                           textColor=GRIS, alignment=TA_CENTER),
    "partie": ParagraphStyle("partie", fontName="DV-B", fontSize=26,
                             leading=32, textColor=VIOLET,
                             alignment=TA_CENTER),
    "h1": ParagraphStyle("h1", fontName="DV-B", fontSize=18, leading=23,
                         textColor=VIOLET, spaceBefore=6, spaceAfter=8),
    "h2": ParagraphStyle("h2", fontName="DV-B", fontSize=12.5, leading=16,
                         textColor=colors.HexColor("#4c1d95"),
                         spaceBefore=10, spaceAfter=4, keepWithNext=1),
    "h3": ParagraphStyle("h3", fontName="DV-B", fontSize=10.5, leading=14,
                         textColor=colors.HexColor("#6b21a8"),
                         spaceBefore=6, spaceAfter=2, keepWithNext=1),
    "p": ParagraphStyle("p", fontName="DV", fontSize=10, leading=14.5,
                        spaceAfter=6),
    "puce": ParagraphStyle("puce", fontName="DV", fontSize=10, leading=14,
                           leftIndent=14, bulletIndent=3, spaceAfter=2),
    "code": ParagraphStyle("code", fontName="DVM", fontSize=8.6, leading=11.4,
                           backColor=CODE_FOND, borderPadding=6,
                           leftIndent=6, rightIndent=6, spaceBefore=2,
                           spaceAfter=12),
    "console": ParagraphStyle("console", fontName="DVM", fontSize=8.4,
                              leading=11, backColor=CONSOLE_FOND,
                              textColor=colors.HexColor("#e5e7eb"),
                              borderPadding=6, leftIndent=6, rightIndent=6,
                              spaceBefore=0, spaceAfter=10),
    "etiquette": ParagraphStyle("etiquette", fontName="DV-B", fontSize=8,
                                leading=10, textColor=GRIS, spaceBefore=6,
                                spaceAfter=10, keepWithNext=1),
    "legende": ParagraphStyle("legende", fontName="DV-I", fontSize=8,
                              leading=10, textColor=GRIS,
                              alignment=TA_CENTER, spaceAfter=8),
    "cell": ParagraphStyle("cell", fontName="DV", fontSize=8.5, leading=11),
    "cellc": ParagraphStyle("cellc", fontName="DVM", fontSize=8,
                            leading=10.5),
    "cellt": ParagraphStyle("cellt", fontName="DV-B", fontSize=8.5,
                            leading=11, textColor=colors.white),
    "note": ParagraphStyle("note", fontName="DV", fontSize=9.5, leading=13,
                           backColor=colors.HexColor("#fef3c7"),
                           borderPadding=7, leftIndent=7, rightIndent=7,
                           spaceBefore=4, spaceAfter=10),
    "astuce": ParagraphStyle("astuce", fontName="DV", fontSize=9.5,
                             leading=13,
                             backColor=colors.HexColor("#dcfce7"),
                             borderPadding=7, leftIndent=7, rightIndent=7,
                             spaceBefore=4, spaceAfter=10),
    "exo": ParagraphStyle("exo", fontName="DV", fontSize=10, leading=14,
                          backColor=colors.HexColor("#e0f2fe"),
                          borderPadding=7, leftIndent=7, rightIndent=7,
                          spaceBefore=6, spaceAfter=10),
    "toc1": ParagraphStyle("toc1", fontName="DV-B", fontSize=10.5,
                           leading=15),
    "toc2": ParagraphStyle("toc2", fontName="DV", fontSize=9.2, leading=12.5,
                           leftIndent=14),
}


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def m(t):
    """Petit bout de code dans une phrase."""
    return f"<font face='DVM'>{esc(t)}</font>"


class Doc(BaseDocTemplate):
    def __init__(self, fichier, titre_pied):
        super().__init__(fichier, pagesize=A4, leftMargin=2 * cm,
                         rightMargin=2 * cm, topMargin=2 * cm,
                         bottomMargin=2 * cm,
                         title="Apprendre à programmer avec Français'Script",
                         author="Français'Script",
                         keywords=f"version={VERSION}")
        self.titre_pied = titre_pied
        cadre = Frame(self.leftMargin, self.bottomMargin, self.width,
                      self.height, id="c")
        self.addPageTemplates([
            PageTemplate("couverture", [cadre]),
            PageTemplate("normal", [cadre], onPage=self._pied)])

    def _pied(self, c, doc):
        c.saveState()
        c.setFont("DV", 7.5)
        c.setFillColor(GRIS)
        c.drawString(2 * cm, 1.2 * cm, self.titre_pied)
        c.drawRightString(A4[0] - 2 * cm, 1.2 * cm, str(doc.page))
        c.setStrokeColor(VIOLET_CLAIR)
        c.line(2 * cm, 1.5 * cm, A4[0] - 2 * cm, 1.5 * cm)
        c.restoreState()

    def afterFlowable(self, f):
        if isinstance(f, Paragraph) and f.style.name in ("partie", "h1", "h2"):
            niveau = {"partie": 0, "h1": 1, "h2": 2}[f.style.name]
            texte = f.getPlainText()
            if f.style.name == "partie":
                texte = f.text.replace("<br/>", " — ")
            cle = f"s{self.seq.nextf('titres')}"
            self.canv.bookmarkPage(cle)
            self.canv.addOutlineEntry(texte, cle, niveau, closed=niveau > 0)
            if niveau < 2:
                self.notify("TOCEntry", (niveau, texte, self.page, cle))


H = []                                   # le contenu du livre


def partie(titre, sous=""):
    H.append(PageBreak())
    H.append(Spacer(1, 7 * cm))
    H.append(Paragraph(titre, S["partie"]))
    if sous:
        H.append(Spacer(1, 0.6 * cm))
        H.append(Paragraph(sous, S["sous"]))


def h1(t):
    H.append(PageBreak())
    H.append(Paragraph(t, S["h1"]))


def h2(t):
    H.append(CondPageBreak(3.5 * cm))
    H.append(Paragraph(t, S["h2"]))


def h3(t):
    H.append(CondPageBreak(2.5 * cm))
    H.append(Paragraph(t, S["h3"]))


def p(t):
    H.append(Paragraph(t, S["p"]))


def puces(*items):
    for it in items:
        H.append(Paragraph(it, S["puce"], bulletText="•"))
    H.append(Spacer(1, 4))


def etapes(*items):
    for i, it in enumerate(items, 1):
        H.append(Paragraph(it, S["puce"], bulletText=f"{i}."))
    H.append(Spacer(1, 4))


def note(t):
    H.append(Paragraph("<b>Attention.</b> " + t, S["note"]))


def astuce(t):
    H.append(Paragraph("<b>Astuce.</b> " + t, S["astuce"]))


def _bloc(texte, style):
    lignes = esc(texte.rstrip("\n")).replace(" ", "&nbsp;").split("\n")
    return Paragraph("<br/>".join(lignes), S[style])


def code_brut(t, etiquette=None):
    """Code montré sans vérification (un morceau de programme)."""
    elems = []
    if etiquette:
        elems.append(Paragraph(etiquette, S["etiquette"]))
    elems.append(_bloc(dedent(t).strip("\n"), "code"))
    H.append(KeepTogether(elems))


def image(nom, legende, largeur=16 * cm):
    im = PILImage.open(IMG + nom)
    l, h = im.size
    hauteur = largeur * h / l
    if hauteur > 11 * cm:
        largeur, hauteur = largeur * 11 * cm / hauteur, 11 * cm
    H.append(KeepTogether([Image(IMG + nom, width=largeur, height=hauteur),
                           Spacer(1, 3), Paragraph(legende, S["legende"])]))


def tableau(entetes, lignes, largeurs, mono_col0=False):
    donnees = [[Paragraph(e, S["cellt"]) for e in entetes]]
    for ligne in lignes:
        donnees.append([Paragraph(str(c), S["cellc"] if (i == 0 and mono_col0)
                                  else S["cell"])
                        for i, c in enumerate(ligne)])
    t = Table(donnees, colWidths=largeurs, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), VIOLET),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, VIOLET_CLAIR]),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#c4b5fd")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    H.append(t)
    H.append(Spacer(1, 8))


# ─── vérification et exécution des programmes ──────────────────────────
LANCEUR = r'''
import builtins, sys, runpy
reponses = sys.argv[2:]
def _entree(question=""):
    r = reponses.pop(0) if reponses else ""
    print(f"{question}  ▸ {r}")
    return r
builtins.input = _entree
runpy.run_path(sys.argv[1], run_name="__main__")
'''
NB_PROGRAMMES = [0]


def compiler(code):
    prog = parser(code)
    r = valider(prog)
    if not r.valide():
        raise SystemExit("PROGRAMME INVALIDE :\n" + code + "\n" +
                         "\n".join(f"ligne {e.ligne} : {e.message}"
                                   for e in r.erreurs()))
    res = obtenir_backend(r.cible).compiler(prog)
    if not res.succes:
        raise SystemExit("COMPILATION IMPOSSIBLE :\n" + code + "\n" +
                         "\n".join(res.erreurs))
    return r.cible, res


def executer(code_py, reponses=()):
    dossier = tempfile.mkdtemp()
    prog = os.path.join(dossier, "prog.py")
    lanceur = os.path.join(dossier, "lanceur.py")
    Path(prog).write_text(code_py, encoding="utf-8")
    Path(lanceur).write_text(LANCEUR, encoding="utf-8")
    pr = subprocess.run([sys.executable, lanceur, prog, *map(str, reponses)],
                        capture_output=True, text=True, timeout=30,
                        env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    if pr.returncode != 0:
        raise SystemExit("ERREUR À L'EXÉCUTION :\n" + pr.stderr)
    return pr.stdout


def programme(code, reponses=(), lancer=True, etiquette="À taper",
              sortie=True, attendu=None):
    """Un programme complet : vérifié, compilé, et sur PC exécuté.
    attendu : texte qui doit apparaître dans ce qu'il affiche."""
    code = dedent(code).strip("\n") + "\n"
    cible, res = compiler(code)
    NB_PROGRAMMES[0] += 1
    elems = []
    if etiquette:
        elems.append(Paragraph(etiquette, S["etiquette"]))
    elems.append(_bloc(code, "code"))
    if cible.nom == "PC" and lancer:
        out = executer(res.code_source, reponses)
        if attendu is not None and attendu not in out:
            raise SystemExit(f"Sortie inattendue :\n{out}\n(attendu {attendu})")
        if sortie:
            elems.append(Paragraph("Ce qui s'affiche dans la console",
                                   S["etiquette"]))
            elems.append(_bloc(out if out.strip() else "(rien)", "console"))
    H.append(KeepTogether(elems) if len(code) < 1800 else elems[0])
    if len(code) >= 1800:
        H.extend(elems[1:])
    return code


# ─── exercices et solutions ────────────────────────────────────────────
EXERCICES = []          # (numéro, chapitre, énoncé, code solution, réponses)


def exercice(enonce, solution, reponses=(), explication=""):
    n = len(EXERCICES) + 1
    solution = dedent(solution).strip("\n") + "\n"
    compiler(solution)                    # la solution doit être juste
    EXERCICES.append((n, enonce, solution, reponses, explication))
    H.append(Paragraph(f"<b>Exercice {n}.</b> {enonce} "
                       f"<i>(solution page « Solutions », n° {n})</i>",
                       S["exo"]))


def solutions():
    for n, enonce, sol, reponses, explication in EXERCICES:
        h2(f"Exercice {n}")
        p(f"<i>{enonce}</i>")
        programme(sol, reponses=reponses, etiquette="Une solution",
                  lancer="creer_fenetre" not in sol)
        if explication:
            p(explication)


def couverture(titre, sous_titre, ligne):
    H.append(Spacer(1, 5 * cm))
    H.append(Paragraph(titre, S["titre"]))
    H.append(Spacer(1, 0.4 * cm))
    H.append(Paragraph(sous_titre, ParagraphStyle(
        "x", parent=S["titre"], fontSize=19, leading=24, textColor=GRIS)))
    H.append(Spacer(1, 1 * cm))
    H.append(Paragraph(f"Pour la version {VERSION} — décembre 2026",
                       S["sous"]))
    H.append(Spacer(1, 0.4 * cm))
    H.append(Paragraph(ligne, S["sous"]))
    H.append(NextPageTemplate("normal"))
    H.append(PageBreak())
    H.append(Paragraph("Sommaire", ParagraphStyle("sommaire", parent=S["h1"])))
    toc = TableOfContents()
    toc.levelStyles = [S["toc1"], S["toc2"]]
    H.append(toc)


def fabriquer(sortie, pied):
    doc = Doc(sortie, pied)
    doc.multiBuild(H)
    return doc.page
