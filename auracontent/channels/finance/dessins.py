"""Objets du quotidien dans le style suisse : aplats, noir, papier, un seul rouge, aucun contour décoratif.

Chaque dessin tient dans un carré de 600 unités, rendu deux fois plus grand puis réduit (bords nets)."""
from __future__ import annotations

from functools import lru_cache

from PIL import Image, ImageDraw

NOIR, BLANC, GRIS, PALE, ROUGE = (17, 17, 17), (255, 255, 255), (150, 149, 143), (205, 204, 198), (227, 6, 19)
C = 600


class Toile:
    def __init__(self, cote: int):
        self.k = cote * 2 / C; self.cote = cote
        self.im = Image.new("RGBA", (cote * 2, cote * 2), (0, 0, 0, 0)); self.d = ImageDraw.Draw(self.im)

    def bloc(self, x, y, w, h, c, r=0):
        b = [v * self.k for v in (x, y, x + w, y + h)]
        self.d.rounded_rectangle(b, r * self.k, fill=c) if r else self.d.rectangle(b, fill=c)

    def rond(self, x, y, r, c):
        self.d.ellipse([v * self.k for v in (x - r, y - r, x + r, y + r)], fill=c)

    def poly(self, pts, c):
        self.d.polygon([(x * self.k, y * self.k) for x, y in pts], fill=c)

    def trait(self, pts, e, c):
        self.d.line([(x * self.k, y * self.k) for x, y in pts], fill=c, width=int(e * self.k), joint="curve")

    def texte(self, t, x, y, corps, c, graisse=800, ancre="ls", larg=None):
        from .suisse import police
        n = int(corps * self.k)
        while larg and n > 12 and police(n, graisse).getlength(t) > larg * self.k:
            n -= 1
        self.d.text((x * self.k, y * self.k), t, font=police(n, graisse), fill=c, anchor=ancre)

    def fini(self) -> Image.Image:
        return self.im.resize((self.cote, self.cote), Image.LANCZOS)


def telephone(t, montant="", titre="", rouge=False, **_):
    t.bloc(140, 10, 320, 580, NOIR, 46); t.bloc(158, 30, 284, 540, BLANC, 30); t.bloc(255, 44, 90, 14, NOIR, 7)
    t.texte(titre or "Solde", 184, 128, 30, GRIS, 600)
    t.bloc(158, 160, 284, 118, ROUGE if rouge else BLANC)
    t.texte(montant, 184, 246, 76, BLANC if rouge else NOIR, 800, larg=236)
    for i, w in enumerate((150, 110, 170, 90)):
        y = 330 + i * 56; t.bloc(184, y, w, 14, PALE); t.bloc(372, y, 44, 14, NOIR)


def ticket(t, lignes=(), total="", titre="relevé", rouge=False, **_):
    t.poly([(110, 20), (490, 20), (490, 560)] + [(490 - i * 38 - 19, 584 if i % 2 == 0 else 560) for i in range(10)] + [(110, 560)], BLANC)
    t.texte(titre, 146, 86, 48, NOIR); t.bloc(146, 108, 308, 4, NOIR)
    for i, (l, v) in enumerate(lignes[:5]):
        y = 166 + i * 56; t.texte(l, 146, y, 29, NOIR, 500, larg=214); t.texte(v, 454, y, 29, NOIR, 700, "rs")
    if total:
        t.bloc(110, 448, 380, 88, ROUGE if rouge else NOIR); t.texte("total", 146, 508, 36, BLANC, 600); t.texte(total, 454, 512, 54, BLANC, 800, "rs", 220)


def carte(t, montant="", rouge=False, **_):
    t.bloc(30, 120, 540, 340, ROUGE if rouge else NOIR, 26); t.bloc(78, 210, 84, 64, PALE, 10); t.bloc(78, 240, 84, 4, NOIR)
    for i in range(4):
        t.bloc(78 + i * 112, 330, 84, 14, BLANC)
    t.texte(montant, 78, 424, 54, BLANC, larg=440); t.bloc(440, 170, 84, 14, GRIS)


def cafe(t, montant="", **_):
    t.bloc(110, 200, 300, 250, NOIR, 0); t.rond(410, 300, 78, NOIR); t.rond(410, 300, 44, (0, 0, 0, 0)); t.bloc(110, 200, 300, 34, GRIS)
    t.bloc(60, 480, 440, 26, NOIR)
    for i in range(3):
        t.bloc(170 + i * 74, 80, 14, 84, PALE)
    t.texte(montant, 260, 370, 72, BLANC, ancre="ms", larg=250)


def courses(t, montant="", **_):
    t.bloc(150, 90, 70, 150, PALE); t.rond(330, 150, 62, GRIS); t.poly([(400, 60), (440, 60), (452, 240), (388, 240)], NOIR)
    t.bloc(110, 220, 380, 350, NOIR); t.bloc(110, 220, 380, 26, GRIS); t.texte(montant, 300, 430, 84, BLANC, ancre="ms", larg=320)


def abonnement(t, montant="", **_):
    t.bloc(40, 90, 520, 340, NOIR, 18); t.poly([(250, 170), (250, 300), (366, 235)], BLANC); t.bloc(80, 352, 440, 10, GRIS); t.bloc(80, 352, 150, 10, BLANC)
    t.bloc(220, 430, 160, 50, GRIS); t.bloc(160, 480, 280, 22, NOIR); t.texte(montant, 300, 582, 66, NOIR, ancre="ms", larg=360)


def essence(t, montant="", **_):
    t.bloc(120, 60, 270, 470, NOIR, 16); t.bloc(158, 104, 194, 130, BLANC); t.texte(montant, 255, 192, 62, NOIR, ancre="ms", larg=178)
    t.bloc(90, 530, 330, 34, NOIR); t.trait([(390, 330), (452, 330), (452, 470), (510, 470), (510, 200), (456, 140)], 20, NOIR); t.bloc(158, 270, 194, 12, GRIS)


def banque(t, montant="", **_):
    t.poly([(40, 190), (300, 50), (560, 190)], NOIR); t.bloc(60, 200, 480, 40, NOIR)
    for i in range(4):
        t.bloc(92 + i * 118, 260, 62, 210, NOIR if i % 2 == 0 else GRIS)
    t.bloc(40, 490, 520, 50, NOIR); t.texte(montant, 300, 528, 38, BLANC, ancre="ms", larg=460)


def maison(t, montant="", **_):
    t.poly([(30, 290), (300, 70), (570, 290)], NOIR); t.bloc(410, 90, 60, 120, NOIR); t.bloc(100, 290, 400, 270, NOIR)
    t.bloc(150, 420, 90, 140, GRIS); t.texte(montant, 372, 400, 62, BLANC, ancre="ms", larg=230)


def voiture(t, montant="", **_):
    t.poly([(150, 250), (220, 140), (410, 140), (480, 250)], NOIR); t.poly([(196, 250), (240, 172), (302, 172), (302, 250)], PALE); t.poly([(322, 250), (322, 172), (392, 172), (436, 250)], PALE)
    t.bloc(40, 250, 520, 150, NOIR, 20); t.rond(160, 400, 62, NOIR); t.rond(160, 400, 28, PALE); t.rond(440, 400, 62, NOIR); t.rond(440, 400, 28, PALE)
    t.texte(montant, 300, 350, 66, BLANC, ancre="ms", larg=360)


def billets(t, montant="", rouge=False, **_):
    t.bloc(100, 130, 460, 230, PALE); t.bloc(70, 180, 460, 230, GRIS); t.bloc(40, 230, 460, 230, ROUGE if rouge else NOIR)
    t.bloc(70, 260, 40, 12, GRIS); t.bloc(430, 418, 40, 12, GRIS); t.texte(montant, 270, 374, 82, BLANC, ancre="ms", larg=400)


def contrat(t, montant="", titre="contrat", rouge=False, **_):
    t.bloc(100, 20, 400, 560, BLANC); t.bloc(100, 20, 400, 16, NOIR); t.texte(titre, 140, 110, 48, NOIR, larg=320)
    for i, w in enumerate((320, 290, 310, 250, 320, 280)):
        t.bloc(140, 150 + i * 36, w, 12, PALE)
    t.bloc(100, 384, 400, 70, ROUGE if rouge else NOIR); t.texte(montant, 140, 434, 40, BLANC, larg=330); t.trait([(320, 540), (350, 500), (372, 540), (400, 506), (450, 530)], 7, NOIR)


def colis(t, montant="", **_):
    t.bloc(70, 170, 460, 370, NOIR); t.bloc(70, 170, 460, 70, GRIS); t.bloc(260, 170, 80, 150, PALE); t.texte(montant, 300, 440, 76, BLANC, ancre="ms", larg=400)


def calendrier(t, montant="", titre="", rouge=False, **_):
    t.bloc(70, 90, 460, 470, BLANC); t.bloc(70, 90, 460, 110, ROUGE if rouge else NOIR); t.bloc(160, 50, 26, 80, NOIR); t.bloc(414, 50, 26, 80, NOIR)
    t.texte(titre, 300, 164, 46, BLANC, 700, "ms", 400); t.texte(montant, 300, 440, 210, NOIR, ancre="ms", larg=400)


OBJETS = {f.__name__: f for f in (telephone, ticket, carte, cafe, courses, abonnement, essence, banque, maison, voiture, billets, contrat, colis, calendrier)}


@lru_cache(maxsize=128)
def _dessin(nom: str, cote: int, cle: tuple) -> Image.Image:
    t = Toile(cote); OBJETS[nom](t, **dict(cle)); return t.fini()


def dessin(nom: str, cote: int, **champs) -> Image.Image:
    fige = lambda v: tuple(fige(x) for x in v) if isinstance(v, (list, tuple)) else v      # noqa: E731
    return _dessin(nom, cote, tuple(sorted((k, fige(v)) for k, v in champs.items())))
