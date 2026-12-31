"""Style « enquête » (31/12/2026, demande du créateur) : les preuves d'une affaire posées côte à côte, qui se répondent.

plan.json : `"style": "enquete"`. Fond presque noir, archives en noir et blanc, un seul rouge, qui ne sert qu'à MONTRER (cercle, lien, heure,
ce qui n'est pas résolu). Rien ne vole ni ne rebondit : les pièces apparaissent d'un coup, seuls les tracés se dessinent. Ce qui est dessiné
porte l'étiquette « schéma ». Types de plans (`shots`), tous avec `from` / `to` ; `at` : référence de temps (timeline.py) :

  titre    {"surtitre": "Enquête", "lignes": ["L'empreinte", "oubliée"], "lieu": ["Musée du Louvre, Paris", "lundi · fermé au public"]}
  photo    PIÈCE en grand + {"lieu": [nom, détail], "tampon": {"texte": "ARRÊTÉ", "at": "L9@0.8"}}
  preuves  {"pieces": [2 ou 3 PIÈCES], "lien": "L1@0.5", "coches": "L1.end", "nom": [nom, détail], "reference": "378.699"}
  trajet   {"date": "21 août 1911", "heure": "≈ 07:00", "lieux": [{"nom", "note", "x", "y"}], "depuis": 0, "jusqua": 2, "etiquette": {"texte", "lieu": 2}}
  heure    {"image", "source", "de": ["lundi 21 août", "07:00"], "a": ["mardi 22 août", "≈ 24 h"], "note": "sans aucune alerte"}
  choix    {"image", "source", "titre": "Classé par", "oui": "mensurations", "non": "empreintes", "at_oui", "at_non"}
  nombre   {"valeur": 257, "mot": "employés", "note": "empreintes relevées", "oublie": "Peruggia : jamais relevé", "at"}  (un point par personne)
  duree    {"valeur": 28, "unite": "mois", "approx": true, "de": ["août 1911", "vol"], "a": ["déc. 1913", "retour"], "image"}
  citation {"image", "source", "surligne": [[x0, y0, x1, y1]], "texte": "« … »", "auteur": "Le Petit Parisien, 23 août 1911"}  (document réel)
  bilan    {"image", "source", "etabli": [..], "question": "pourquoi ?", "incertain": [..], "at": "L10"}
  reunion  {"centre": PIÈCE + {"nom", "reference"}, "pieces": [4 PIÈCES avec "nom"], "lien": "L12"}

PIÈCE : {"image": clé} ou {"dessin": "empreinte"} + "source" (« photo de police »), "focus": [cx, cy], "zoom": 1.2, "at" (apparition),
        "cercles": [{"x", "y", "r", "at", "texte"}] (fractions de l'ARCHIVE, r en fraction de sa largeur),
        "cadre": {"x0", "y0", "x1", "y1", "texte", "at"} (rectangle en pointillés).
"""
from __future__ import annotations

import math
import re
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from .frames import FONTS, Renderer, font, paste
from .timeline import FPS, H, W, Timeline

SANS, MONO, SERIF = FONTS / "Archivo-Variable.ttf", FONTS / "IBMPlexMono-Medium.ttf", FONTS / "Caladea-Bold.ttf"
BG, PAN, LINE = (11, 12, 14), (20, 22, 25), (46, 50, 56)
TEXT, DIM, FAINT, ACC = (236, 234, 228), (139, 144, 151), (74, 79, 87), (255, 74, 46)
X0, X1, Y0, Y1 = 48, 1032, 236, 1262        # zone des pièces : sous le logo, au-dessus des sous-titres
SUB_Y = 1322                                # sous-titres : au-dessus de la zone que les plateformes couvrent (y > 1440)
TYPES = ("titre", "photo", "preuves", "trajet", "heure", "choix", "nombre", "duree", "citation", "bilan", "reunion")
MAX_USES = 4                                # une même archive : reprise permise (on y revient avec une preuve de plus), pas à l'infini


def seg(t: float, a: float, b: float) -> float:
    return min(1.0, max(0.0, (t - a) / max(1e-6, b - a)))


def out3(k: float) -> float:
    return 1 - (1 - k) ** 3


def _h(n: float) -> float:
    s = math.sin(n * 127.1) * 43758.5453
    return s - math.floor(s)


def pieces(shot: dict) -> list[dict]:
    """Toutes les pièces d'un plan (celles qui portent une archive ou un dessin)."""
    k = shot.get("type")
    if k == "preuves":
        return list(shot.get("pieces", []))
    if k == "reunion":
        return [shot.get("centre", {})] + list(shot.get("pieces", []))
    return [shot] if shot.get("image") or shot.get("dessin") else []


def verifier(plan: dict) -> list[str]:
    """Erreurs du plan, en clair. Les règles de texte de la chaîne (lint.py) s'appliquent en plus."""
    err, uses, shots = [], {}, plan.get("shots", [])
    images = plan.get("images") or {}
    for i, s in enumerate(shots):
        k = s.get("type")
        if k not in TYPES:
            err.append(f"plan {i} : type « {k} » inconnu du style enquête ({', '.join(TYPES)})")
            continue
        for p in pieces(s):
            if p.get("image"):
                uses[p["image"]] = uses.get(p["image"], 0) + 1
                if p["image"] not in images:
                    err.append(f"plan {i} : image « {p['image']} » absente de \"images\"")
                if k != "reunion" and not p.get("source"):
                    err.append(f"plan {i} : la pièce « {p['image']} » n'a pas de \"source\" (« photo · Louvre, 1911 »)")
            elif p.get("dessin") != "empreinte":
                err.append(f"plan {i} : pièce sans \"image\"")
            elif k != "reunion" and "schéma" not in str(p.get("source", "")):
                err.append(f"plan {i} : un dessin porte \"source\": \"schéma · …\" (jamais présenté comme une archive)")
        n = {"preuves": (2, 3), "reunion": (4, 4), "trajet": (2, 6)}.get(k)
        got = len(s.get("lieux" if k == "trajet" else "pieces", []))
        if n and not n[0] <= got <= n[1]:
            err.append(f"plan {i} ({k}) : {got} éléments, il en faut {n[0] if n[0] == n[1] else f'{n[0]} à {n[1]}'}")
    if shots and shots[0].get("type") not in ("preuves", "photo"):
        err.append("le 1er plan montre les preuves décisives (« preuves » ou « photo ») : on comprend l'affaire sans le son")
    for a, b in zip(shots, shots[1:]):
        if a.get("type") == b.get("type") and a.get("type") not in ("photo", "trajet"):
            err.append(f"deux plans « {a.get('type')} » de suite : varie la mise en page")
    if len({s.get("type") for s in shots}) < 5:
        err.append("moins de 5 sortes de plans : une enquête change de mise en page à chaque découverte")
    if len(uses) < 3:
        err.append("moins de 3 archives réelles : l'affaire n'a pas assez de preuves pour ce style, prends le style habituel")
    err += [f"l'archive « {k} » revient {v} fois (maximum {MAX_USES})" for k, v in uses.items() if v > MAX_USES]
    return err


# ---------------------------------------------------------------- dessin
@lru_cache(maxsize=800)
def _txt(s: str, size: int, poids: str, col: tuple) -> np.ndarray:
    path, var = {"mono": (MONO, None), "serif": (SERIF, None)}.get(poids, (SANS, poids))
    f = font(path, size, var); w = int(f.getlength(s)) + 8
    im = Image.new("RGBA", (max(8, w), int(size * 1.45)), col + (0,))
    ImageDraw.Draw(im).text((2, 2), s, font=f, fill=col + (255,))
    return np.asarray(im)


def largeur(s: str, size: int, poids: str = "Bold") -> int:
    path, var = {"mono": (MONO, None), "serif": (SERIF, None)}.get(poids, (SANS, poids))
    return int(font(path, size, var).getlength(s))


def texte(fr, s, x, y, size=40, poids="Bold", col=TEXT, a=1.0, al="g", max_w=None) -> int:
    """`y` : haut du texte ; `al` : g(auche), c(entre), d(roite). Rétrécit si besoin pour tenir dans `max_w`."""
    s = str(s).replace("'", "\u2019")
    while max_w and size > 22 and largeur(s, size, poids) > max_w:
        size -= 2
    w = largeur(s, size, poids)
    if a > 0:
        spr = _txt(s, size, poids, col); x = x - (w / 2 if al == "c" else w if al == "d" else 0)
        paste(fr, spr, round(x) + spr.shape[1] / 2, round(y) + spr.shape[0] / 2, a)
    return w


def trait(fr, a, b, col=LINE, ep=2, k=1.0, pointille=None):
    if k <= 0:
        return
    b = (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k); d = math.dist(a, b)
    if not pointille:
        cv2.line(fr, _p(a), _p(b), col, ep, cv2.LINE_AA, 4)
        return
    on, off = pointille; s = 0.0
    while s < d:
        e = min(d, s + on)
        cv2.line(fr, _p((a[0] + (b[0] - a[0]) * s / d, a[1] + (b[1] - a[1]) * s / d)),
                 _p((a[0] + (b[0] - a[0]) * e / d, a[1] + (b[1] - a[1]) * e / d)), col, ep, cv2.LINE_AA, 4)
        s += on + off


def _p(q):
    return int(round(q[0] * 16)), int(round(q[1] * 16))


def boite(fr, x, y, w, h, col=LINE, ep=2, fond=None, pointille=None):
    if fond is not None:
        fr[int(y):int(y + h), int(x):int(x + w)] = fond
    for a, b in (((x, y), (x + w, y)), ((x + w, y), (x + w, y + h)), ((x + w, y + h), (x, y + h)), ((x, y + h), (x, y))):
        trait(fr, a, b, col, ep, 1, pointille)


def eclair(fr, t, at, x, y, w, h):
    k = 1 - seg(t, at, at + 0.14)
    if t >= at and k > 0:
        z = fr[int(y):int(y + h), int(x):int(x + w)]; z += (255 - z) * k


def etiquette(fr, s, x, y):
    fr[int(y):int(y + 22), int(x):int(x + 8)] = TEXT
    texte(fr, s, x + 20, y - 5, 26, "mono", max_w=X1 - x - 20)


def cercle(fr, c, r, k, mot=None, cote=1):
    if k <= 0:
        return
    cv2.ellipse(fr, _p(c), (int(r * 16), int(r * 16)), 0, -90, -90 + 360 * out3(k), ACC, 4, cv2.LINE_AA, 4)
    if mot and k > 0.6:
        a = seg(k, 0.6, 0.8); w = largeur(mot.replace("'", "\u2019"), 36) + 28
        if (c[0] + cote * (r * .72 + 64) + (w if cote > 0 else -w)) > X1 + 8 or cote < 0:
            cote = -1
        if c[0] - r * .72 - 64 - w < X0 - 8 and cote < 0:
            cote = 1
        p = (c[0] + cote * r * .72, c[1] - r * .72); q = (p[0] + cote * 46, p[1] - 40)
        trait(fr, p, q, ACC, 3, a); bx = q[0] if cote > 0 else q[0] - w
        fr[int(q[1] - 30):int(q[1] + 28), int(max(0, bx)):int(bx + w)] = BG
        texte(fr, mot, bx + 14, q[1] - 24, 36, a=a)


def coche(fr, x, y, t, at):
    if t < at:
        return
    boite(fr, x - 22, y - 22, 44, 44, ACC, 3, BG)
    for a, b in (((x - 12, y), (x - 3, y + 11)), ((x - 3, y + 11), (x + 13, y - 11))):
        trait(fr, a, b, ACC, 5)


def nom_de_lieu(fr, nom, detail, x, y, k):
    if k <= 0:
        return
    fr[int(y):int(y + 92 * out3(k)), int(x):int(x + 7)] = ACC
    texte(fr, nom, x + 26, y - 2, 46, a=k, max_w=600); texte(fr, detail.upper(), x + 26, y + 54, 27, "mono", DIM, k, max_w=640)


# empreinte dessinée : boucles concentriques déformées (toujours sous l'étiquette « schéma »)
def _crete(i):
    r = .035 + i * .05
    return [((math.cos(a) * r * .74 * e + .04 * math.sin(r * 7)), math.sin(a) * r * e + (1 - r) * .13)
            for a in (j / 90 * 2 * math.pi + i * .37 for j in range(91))
            for e in (1 + .1 * math.sin(a * 2 + i * .35) + .035 * math.sin(a * 5 + i * 1.9),)]


CRETES = [_crete(i) for i in range(19)]
REPERES = [(-.2, -.32), (.27, -.08), (-.33, .2), (.12, .42), (.02, -.62)]


def empreinte(fr, cx, cy, r, k):
    for i, pts in enumerate(CRETES):
        n = int(min(1.0, max(0.0, k * 1.6 - i * .032)) * 90); run = []
        for j in range(n + 1):
            x, y = pts[j]
            if _h(i * 13 + j // 7) < .13 or (x / .74) ** 2 + (y / .98) ** 2 > 1:
                if len(run) > 1:
                    cv2.polylines(fr, [np.array(run, np.int32)], False, TEXT, max(2, int(r * .019)), cv2.LINE_AA, 4)
                run = []
            else:
                run.append(_p((cx + x * r, cy + y * r)))
        if len(run) > 1:
            cv2.polylines(fr, [np.array(run, np.int32)], False, TEXT, max(2, int(r * .019)), cv2.LINE_AA, 4)


class Enquete(Renderer):
    """Même contrat que Renderer (shots, stamps, frame, depth_strength) : planche, rendu et mixage ne changent pas."""

    def __init__(self, episode: Path, tl: Timeline):
        self.ep, self.tl, self.plan = episode, tl, tl.plan
        if err := verifier(self.plan):
            raise SystemExit("plan.json (style enquête, docs/mystery.md section 8 bis) :\n" + "\n".join(f"   ❌ {e}" for e in err))
        self.shots = []
        for s in self.plan["shots"]:
            d = dict(s); d["t0"], d["t1"] = tl.t(s["from"]), tl.t(s["to"]); self.shots.append(d)
        self.shots.sort(key=lambda s: s["t0"])
        self._check_shots()
        for s in self.shots:
            for p in pieces(s):
                if p.get("image") and not (self.ep / "img" / f"{p['image']}.jpg").exists():
                    raise ValueError(f"plan.json : image « {p['image']} » absente de img/")
        self.stamps, self.flashes = [], []
        self.gris: dict[str, np.ndarray] = {}
        self.vues: dict[tuple, np.ndarray] = {}
        self.wm = self._watermark()
        r = np.random.default_rng(3)
        self.grain = [r.normal(0, 9, (H, W, 1)).astype(np.float32) for _ in range(6)]
        self.sons = evenements(self)

    def depth_strength(self, s: dict) -> float:
        return 0.0

    # ---------- pièces ----------
    def _archive(self, key: str) -> np.ndarray:
        if key not in self.gris:
            im = np.asarray(Image.open(self.ep / "img" / f"{key}.jpg").convert("L"), np.float32)
            lo, hi = np.percentile(im, (0.7, 99.5)); x = ((im - lo) / max(1, hi - lo)).clip(0, 1)
            x = x + .28 * (x - .5) * (1 - np.abs(2 * x - 1))
            self.gris[key] = np.repeat((8 + 232 * x.clip(0, 1))[..., None], 3, 2).astype(np.float32)
        return self.gris[key]

    def archive(self, fr, key, x, y, w, h, focus=(.5, .5), zoom=1.0, fi=0, col=LINE, ep=2):
        """Pose l'archive sans la déformer ; rend la fonction (fraction de l'archive -> écran)."""
        im = self._archive(key); ih, iw = im.shape[:2]
        sw, sh = (iw, iw * h / w) if iw * h / w <= ih else (ih * w / h, ih)
        sw, sh = sw / zoom, sh / zoom
        sx, sy = min(max(focus[0] * iw - sw / 2, 0), iw - sw), min(max(focus[1] * ih - sh / 2, 0), ih - sh); k = w / sw
        m = np.array([[k, 0, -sx * k], [0, k, -sy * k]], np.float32)
        v = cv2.warpAffine(im, m, (int(w), int(h)), flags=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        g = self.grain[fi % 6][:int(h), :int(w)]
        fr[int(y):int(y) + int(h), int(x):int(x) + int(w)] = np.clip(v + g, 0, 255)
        boite(fr, x, y, w, h, col, ep)
        return lambda px, py: (x + (px * iw - sx) * k, y + (py * ih - sy) * k), iw * k

    def piece(self, fr, p, x, y, w, h, t, t0, fi, defaut=0.0, pousse=0.0, tag=True):
        """Une pièce avec son étiquette, ses cercles, son cadre. Rend l'ancre des liens (centre du 1er cercle, sinon le milieu)."""
        at = self.tl.t(p["at"]) if p.get("at") is not None else t0 + defaut
        if t < at:
            return None
        if tag and p.get("source"):
            etiquette(fr, p["source"], x, y - 34)
        if p.get("dessin") == "empreinte":
            boite(fr, x, y, w, h, LINE, 2, PAN); r = min(w * .6, h * .46)
            empreinte(fr, x + w / 2, y + h / 2, r, seg(t, at, at + 1.3))
            pos, larg = (lambda px, py: (x + px * w, y + py * h)), w
        else:
            pos, larg = self.archive(fr, p["image"], x, y, w, h, p.get("focus", (.5, .5)), float(p.get("zoom", 1)) * (1 + pousse), fi)
        ancre = None
        for i, c in enumerate(p.get("cercles", [])):
            q = pos(c["x"], c["y"]); ca = self.tl.t(c["at"]) if c.get("at") is not None else at + .35 + .22 * i
            cercle(fr, q, float(c.get("r", .06)) * larg, seg(t, ca, ca + .5), c.get("texte"), -1 if q[0] > W / 2 else 1); ancre = ancre or q
        if c := p.get("cadre"):
            ca = self.tl.t(c["at"]) if c.get("at") is not None else at + .8
            if t >= ca:
                a, b = pos(c["x0"], c["y0"]), pos(c["x1"], c["y1"]); boite(fr, *a, b[0] - a[0], b[1] - a[1], ACC, 4, None, (14, 10))
                if c.get("texte"):
                    lw = largeur(c["texte"], 42) + 32; mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
                    fr[int(my - 34):int(my + 34), int(mx - lw / 2):int(mx + lw / 2)] = BG; texte(fr, c["texte"], mx, my - 28, 42, al="c")
        eclair(fr, t, at, x, y, w, h)
        return ancre or (x + w / 2, y + h / 2)

    # ---------- plans ----------
    def dessiner(self, fr, s, t, fi):
        u, d = t - s["t0"], s["t1"] - s["t0"]
        getattr(self, "_" + s["type"])(fr, s, t, u, d, fi)

    def _quand(self, s, cle, defaut):
        return self.tl.t(s[cle]) if s.get(cle) is not None else s["t0"] + defaut

    def _titre(self, fr, s, t, u, d, fi):
        texte(fr, s.get("surtitre", "Enquête"), X0, 470, 34, "mono", ACC)
        for i, ln in enumerate(s["lignes"]):
            texte(fr, ln, X0 - 4, 520 + i * 138, 136, "ExtraBold", max_w=X1 - X0)
        if s.get("lieu"):
            nom_de_lieu(fr, *s["lieu"], X0, 560 + len(s["lignes"]) * 138, seg(u, .4, .7))
        k = 1 - seg(u, 0, .35)                                    # retour en arrière : quelques lignes de balayage
        if k > 0:
            for i in range(48):
                y = int((i * 40 + u * 4200) % H); e = int(_h(i + int(u * 30)) * 16)
                fr[y:y + e] += (np.array(TEXT) - fr[y:y + e]) * .5 * k

    def _photo(self, fr, s, t, u, d, fi):
        bas = bool(s.get("lieu") or s.get("tampon")); h = (Y1 - 124 if bas else Y1) - Y0
        self.piece(fr, s, X0, Y0, X1 - X0, h, t, s["t0"], fi, 0, .05 * u / max(d, .1))
        if s.get("lieu"):
            nom_de_lieu(fr, *s["lieu"], X0, Y1 - 96, seg(u, .2, .4))
        if s.get("tampon") and t >= self.tl.t(s["tampon"]["at"]):
            m = s["tampon"]["texte"]; w = largeur(m, 58) + 70
            fr[Y1 - 96:Y1, X1 - w:X1] = ACC; texte(fr, m, X1 - w / 2, Y1 - 86, 58, "ExtraBold", BG, al="c")

    def _preuves(self, fr, s, t, u, d, fi):
        ps = s["pieces"]; bas = bool(s.get("nom") or s.get("reference")); mil = (X0 + X1) // 2; g = 12
        if len(ps) == 3:
            c = [(X0, Y0, X1 - X0, 470), (X0, Y0 + 520, mil - X0 - g, Y1 - Y0 - 520), (mil + g, Y0 + 520, X1 - mil - g, Y1 - Y0 - 520)]
        else:
            h = (640 if bas else Y1 - Y0); c = [(X0, Y0, mil - X0 - g, h), (mil + g, Y0, X1 - mil - g, h)]
        anc = [self.piece(fr, p, *z, t, s["t0"], fi, i * .45) for i, (p, z) in enumerate(zip(ps, c))]
        if s.get("lien") is not None:
            a = self.tl.t(s["lien"])
            for i, (p, q) in enumerate(zip(anc[-2:-1], anc[-1:])):
                if p and q:
                    n = [(p[0] + x * 130, p[1] + y * 130) for x, y in REPERES] if ps[-2].get("dessin") else [p]
                    for j, m in enumerate(n):
                        trait(fr, m, q, ACC, 3, out3(seg(t, a + j * .09, a + .5 + j * .09)), (12, 9))
        if s.get("coches") is not None:
            for i, (x, y, w, _h2) in enumerate(c):
                coche(fr, x + w - 26, y + 26, t, self.tl.t(s["coches"]) + i * .12)
        if s.get("nom"):
            nom_de_lieu(fr, *s["nom"], X0, Y0 + 690, seg(t, self._quand(s, "coches", 1.5) + .2, self._quand(s, "coches", 1.5) + .4))
        if s.get("reference") and t >= self._quand(s, "coches", 1.5) + .5:
            texte(fr, s["reference"], X0 - 4, Y0 + 830, 150, "mono", ACC, max_w=X1 - X0)

    def _trajet(self, fr, s, t, u, d, fi):
        texte(fr, s.get("date", ""), X0, 156, 50, max_w=560) if s.get("date") else None
        if s.get("heure"):
            texte(fr, s["heure"], X1, 140, 78, "mono", ACC, al="d")
        etiquette(fr, s.get("source", "schéma · trajet, sans échelle"), X0, Y0 + 4); y0 = Y0 + 40
        boite(fr, X0, y0, X1 - X0, Y1 - y0, LINE, 2, PAN)
        L = s["lieux"]; pt = [(X0 + 120 + l["x"] * (X1 - X0 - 240), y0 + 170 + l["y"] * (Y1 - y0 - 350)) for l in L]
        for a, b in zip(pt, pt[1:]):
            trait(fr, a, b, FAINT, 2)
        for l, q in zip(L, pt):
            boite(fr, q[0] - 95, q[1] - 62, 190, 124, DIM, 3, PAN)
        a, b = int(s.get("depuis", 0)), int(s.get("jusqua", len(L) - 1))
        for i in range(a):
            trait(fr, pt[i], pt[i + 1], ACC, 5, 1, (14, 10))
        k = seg(u, .2, max(.6, d - .5)) * (b - a); pos = pt[a]
        for i in range(a, b):
            q = min(1.0, max(0.0, k - (i - a)))
            if q > 0:
                trait(fr, pt[i], pt[i + 1], ACC, 5, q, (14, 10)); pos = tuple(pt[i][j] + (pt[i + 1][j] - pt[i][j]) * q for j in (0, 1))
        cv2.circle(fr, _p(pos), int((14 + 2 * math.sin(t * 6)) * 16), ACC, -1, cv2.LINE_AA, 4)
        for l, q in zip(L, pt):                                   # les noms par-dessus le trajet, sur un fond qui le coupe
            w = max(largeur(l["nom"], 34), largeur(l.get("note", ""), 26, "Medium")) / 2 + 10
            fr[int(q[1] + 66):int(q[1] + (148 if l.get("note") else 112)), int(q[0] - w):int(q[0] + w)] = PAN
            texte(fr, l["nom"], q[0], q[1] + 68, 34, al="c", max_w=330)
            if l.get("note"):
                texte(fr, l["note"], q[0], q[1] + 110, 26, "Medium", DIM, al="c", max_w=330)
        if e := s.get("etiquette"):
            q = pt[int(e["lieu"])]
            if k >= int(e["lieu"]) - a:
                w = largeur(e["texte"], 38) + 40; x = min(max(q[0] - w / 2, X0 + 14), X1 - 14 - w)
                boite(fr, x, q[1] - 150, w, 70, ACC, 3, BG); texte(fr, e["texte"], x + 20, q[1] - 141, 38)

    def _heure(self, fr, s, t, u, d, fi):
        k = seg(u, .2, max(.8, d - .6)); fini = k >= 1
        jour, heure = s["a"] if fini else s["de"]
        if not fini and (m := re.fullmatch(r"(\d\d):(\d\d)", heure)):
            n = int(m[1]) * 60 + int(m[2]) + int(k * 1440); heure = f"{n // 60 % 24:02d}:{n % 60:02d}"; jour = s["de"][0] if n < 1440 else s["a"][0]
        texte(fr, jour, X0, Y0 - 34, 54, max_w=X1 - X0); texte(fr, heure, X0 - 6, Y0 + 26, 170, "mono", ACC if fini else TEXT, max_w=X1 - X0)
        if fini and s.get("note"):
            texte(fr, s["note"], X0, Y0 + 232, 34, "Medium", DIM)
        self.piece(fr, s, X0, Y0 + 330, X1 - X0, Y1 - Y0 - 330, t, s["t0"], fi)

    def _choix(self, fr, s, t, u, d, fi):
        self.piece(fr, s, X0, Y0, X1 - X0, 690, t, s["t0"], fi)
        texte(fr, s["titre"], X0, Y0 + 716, 30, "mono", DIM); y = Y0 + 764
        a, b = self._quand(s, "at_oui", d * .35), self._quand(s, "at_non", d * .65)
        if t >= a:
            coche(fr, X0 + 24, y + 44, t, a); texte(fr, s["oui"], X0 + 76, y, 70, max_w=880)
        if t >= b:
            boite(fr, X0 + 2, y + 148, 44, 44, FAINT, 3, None, (8, 6)); w = texte(fr, s["non"], X0 + 76, y + 126, 70, col=DIM, max_w=880)
            trait(fr, (X0 + 68, y + 176), (X0 + 88 + min(w, 880), y + 176), ACC, 7, seg(t, b + .35, b + .75))

    def _nombre(self, fr, s, t, u, d, fi):
        n = int(s["valeur"]); k = seg(u, .1, min(2.2, d * .6)); v = round(n * k)
        w = texte(fr, str(v), X0 - 6, Y0 - 40, 210, "mono"); x = X0 + max(w, largeur(str(n), 210, "mono")) + 34
        texte(fr, s["mot"], x, Y0 + 40, 50, max_w=X1 - x); texte(fr, s.get("note", ""), x, Y0 + 102, 32, "Medium", DIM, max_w=X1 - x) if s.get("note") else None
        if n <= 400:
            c = max(8, math.ceil(math.sqrt(n * 984 / 800))); r = math.ceil((n + 1) / c); g = min(984 / c, 760 / r); y0 = Y0 + 230
            q = lambda i: (X0 + g * (i % c + .5), y0 + g * (i // c + .5))  # noqa: E731
            for i in range(n):
                cv2.circle(fr, _p(q(i)), int((g * .27 if i < v else 4) * 16), TEXT if i < v else LINE, -1, cv2.LINE_AA, 4)
            if s.get("oublie"):
                a = self._quand(s, "at", d * .7); lx, ly = X0 + 30, y0 + g * r + 34
                cercle(fr, (lx, ly), 26, seg(t, a, a + .4)); texte(fr, s["oublie"], lx + 50, ly - 32, 46, col=ACC, a=seg(t, a + .3, a + .45), max_w=880)

    def _duree(self, fr, s, t, u, d, fi):
        k = out3(seg(u, .1, min(1.9, d * .7))); fini = k >= 1; v = ("≈" if s.get("approx") and fini else "") + str(round(int(s["valeur"]) * k))
        w = texte(fr, v, X0 - 8, Y0 + 40, 270, "mono", ACC if fini else TEXT); texte(fr, s["unite"], X0 + w + 34, Y0 + 180, 110, max_w=X1 - X0 - w - 40)
        x, y, l, n = X0 + 40, Y0 + 500, X1 - X0 - 80, min(60, int(s["valeur"])); trait(fr, (x, y), (x + l, y), DIM, 3)
        for i in range(n + 1):
            h = 10 if i % 4 else 22; trait(fr, (x + i * l / n, y - h), (x + i * l / n, y + h), TEXT if i / n <= k else FAINT, 3)
        trait(fr, (x, y), (x + l * k, y), ACC, 9); trait(fr, (x + l * k, y - 78), (x + l * k, y + 56), ACC, 5)
        for (a, b), px, al in ((s["de"], x - 20, "g"), (s["a"], x + l + 20, "d")):
            texte(fr, a, px, y + 74, 38, al=al); texte(fr, b, px, y + 122, 29, "Medium", DIM, al=al)
        if s.get("image"):
            self.piece(fr, s, X0, Y0 + 730, X1 - X0, Y1 - Y0 - 730, t, s["t0"], fi)

    def _citation(self, fr, s, t, u, d, fi):
        etiquette(fr, s["source"], X0, Y0 - 34)
        pos, _ = self.archive(fr, s["image"], X0, Y0, X1 - X0, 620, s.get("focus", (.5, .5)), float(s.get("zoom", 1)), fi)
        at = self._quand(s, "at", .5)
        for i, (x0, y0, x1, y1) in enumerate(s.get("surligne", [])):
            k = seg(t, at + i * .5, at + .5 + i * .5); a, b = pos(x0, y0), pos(x1, y1)
            z = fr[int(max(Y0, a[1])):int(min(Y0 + 620, b[1])), int(max(X0, a[0])):int(min(X1, a[0] + (b[0] - a[0]) * k))]
            z *= np.array(ACC, np.float32) / 255 * .6 + .4
        eclair(fr, t, s["t0"], X0, Y0, X1 - X0, 620); fr[Y0 + 680:Y0 + 960, X0:X0 + 7] = ACC
        for i, ln in enumerate(couper(s["texte"], 48, 900, "serif", 4)):
            texte(fr, ln, X0 + 40, Y0 + 676 + i * 62, 48, "serif", a=seg(t, at, at + .1))
        texte(fr, s.get("auteur", ""), X0 + 40, Y0 + 926, 28, "mono", DIM, max_w=900) if s.get("auteur") else None

    def _bilan(self, fr, s, t, u, d, fi):
        self.piece(fr, s, X0, Y0, X1 - X0, 400, t, s["t0"], fi); y = Y0 + 424
        texte(fr, "Établi", X0, y, 42); trait(fr, (X0, y + 60), (X1, y + 60), LINE, 2)
        for i, x in enumerate(s["etabli"][:2]):
            if u > .3 + i * .3:
                fr[y + 76 + i * 86:y + 150 + i * 86, X0:X1] = PAN; coche(fr, X0 + 44, y + 113 + i * 86, t, s["t0"] + .3 + i * .3)
                texte(fr, x, X0 + 92, y + 87 + i * 86, 38, "Medium", max_w=870)
        y += 270; a = self._quand(s, "at", d * .4)
        if t >= a:
            texte(fr, f"Non résolu : {s['question']}", X0, y, 42, col=ACC, max_w=X1 - X0); trait(fr, (X0, y + 60), (X1, y + 60), ACC, 2)
        for i, x in enumerate(s["incertain"][:2]):
            if t > a + .35 + i * .6:
                fr[y + 76 + i * 86:y + 150 + i * 86, X0:X1] = PAN; boite(fr, X0 + 24, y + 93 + i * 86, 40, 40, ACC, 3, None, (8, 6))
                texte(fr, x, X0 + 92, y + 87 + i * 86, 38, "Medium", max_w=870)

    def _reunion(self, fr, s, t, u, d, fi):
        l, h = 430, 290; c = [(X0, Y0), (X1 - l, Y0), (X0, Y1 - h), (X1 - l, Y1 - h)]; m = ((X0 + X1) / 2, (Y0 + Y1) / 2)
        for i, (p, (x, y)) in enumerate(zip(s["pieces"], c)):
            q = dict(p); q.pop("at", None); q.pop("cercles", None)
            if self.piece(fr, q, x, y, l, h, t, s["t0"], fi, .05 + i * .16, tag=False) and p.get("nom"):
                texte(fr, p["nom"], x, y + h + 6 if i < 2 else y - 48, 32, max_w=l)
        a = self._quand(s, "lien", .8); b = s["t0"] + .7
        for i, (x, y) in enumerate(c):
            trait(fr, (x + (l - 40 if i % 2 == 0 else 40), y + (h if i < 2 else 0)), (m[0] + (90 if i % 2 else -90), m[1] + (-170 if i < 2 else 170)),
                  ACC, 3, out3(seg(t, a + i * .12, a + .5 + i * .12)), (12, 9))
        if t >= b:
            p = s["centre"]; z = (m[0] - 140, m[1] - 170, 280, 340)
            if p.get("dessin"):
                self.piece(fr, p, *z, t, s["t0"], fi, .7, tag=False)
            else:
                self.archive(fr, p["image"], *z, p.get("focus", (.5, .5)), float(p.get("zoom", 1)), fi, ACC, 5)
            eclair(fr, t, b, *z)
            if p.get("nom"):
                texte(fr, p["nom"], z[0] - 24, m[1] - 24, 36, al="d", max_w=290)
            if p.get("reference"):
                texte(fr, p["reference"], z[0] + z[2] + 24, m[1] - 30, 50, "mono", ACC, max_w=X1 - z[0] - z[2] - 24)

    # ---------- habillage ----------
    def _sous_titre(self, fr, t):
        for a, b, tx in self.tl.lines:
            if a - .03 <= t < b + .22 and not any(a < c <= t for c, _, _ in self.tl.lines):
                for i, ln in enumerate(couper(tx, 50, 960, "Bold", 2)):
                    texte(fr, ln, W / 2, SUB_Y + i * 62, 50, al="c", max_w=984)
                return

    def _fin(self, fr, t):
        k = seg(t, self.tl.vo_end + .05, self.tl.vo_end + .25)
        if k <= 0:
            return
        fr *= 1 - .9 * k; suiv = self.plan.get("suivant") or {}
        if suiv.get("nom") and suiv.get("accroche"):
            haut, lignes, bas = f"Prochain épisode · {suiv['nom']}", couper(suiv["accroche"][:1].upper() + suiv["accroche"][1:], 84, 960, "ExtraBold", 3), "Abonne-toi pour ne pas le rater"
        else:
            sub = self.plan.get("end_sub") or ["Abonne-toi : la prochaine", "est peut-être chez toi"]
            haut, lignes, bas = "Affaire suivante", couper(" ".join(sub), 84, 960, "ExtraBold", 3), "C'est arrivé ici"
        texte(fr, haut, X0, 640, 38, "mono", ACC, k, max_w=X1 - X0)
        for i, ln in enumerate(lignes):
            texte(fr, ln, X0 - 3, 700 + i * 100, 84, "ExtraBold", a=k, max_w=X1 - X0)
        texte(fr, bas, X0, 730 + len(lignes) * 100, 40, "Medium", DIM, k, max_w=X1 - X0)

    def frame(self, fi: int) -> np.ndarray:
        t = fi / FPS; fr = np.empty((H, W, 3), np.float32); fr[:] = BG
        s = next((s for s in self.shots if s["t0"] <= t < s["t1"]), self.shots[-1])
        self.dessiner(fr, s, t, fi)
        if t < self.tl.vo_end + .25:
            self._sous_titre(fr, t)
        if self.plan.get("header") and t < self.tl.vo_end:           # « OISE · 60 » : la série des départements
            texte(fr, self.plan["header"], X1, 74, 30, "mono", DIM, al="d", max_w=640)
        self._fin(fr, t)
        if self.wm:
            spr, op, x, y = self.wm; paste(fr, spr, x + spr.shape[1] / 2, y + spr.shape[0] / 2, op)
        return np.clip(fr, 0, 255).astype(np.uint8)


def couper(s: str, size: int, max_w: int, poids: str = "Bold", max_l: int = 2) -> list[str]:
    """Lignes équilibrées ; « ? » et « ! » ne restent jamais seuls à la ligne."""
    s = re.sub(r" ([?!:;»])", "\u00a0\\1", s).replace("« ", "«\u00a0").replace("'", "\u2019"); mots = s.split(" ")

    def lignes(m):
        out = [""]
        for x in mots:
            e = f"{out[-1]} {x}".strip()
            if largeur(e, size, poids) > m and out[-1]:
                out.append(x)
            else:
                out[-1] = e
        return out
    n = max(1, min(max_l, len(lignes(max_w)))); m = max_w
    while len(lignes(m)) > n:
        m += 40                                    # trop long : lignes plus larges, texte() réduit la taille
    while m > 200 and len(lignes(m - 20)) == n:
        m -= 20
    return lignes(m)


# ---------------------------------------------------------------- son
def evenements(r: Enquete) -> list[tuple[str, float]]:
    """Bruitages déduits des plans : ce qu'on voit apparaître s'entend."""
    ev, tl = [], r.tl
    for s in r.shots:
        a, d, k = s["t0"], s["t1"] - s["t0"], s["type"]
        if k == "titre":
            ev += [("retour", a), ("coup", a + .05)]
        for i, p in enumerate(pieces(s)):
            at = tl.t(p["at"]) if p.get("at") is not None else a + (.45 * i if k == "preuves" else .16 * i if k == "reunion" else 0)
            ev.append(("crayon_long" if p.get("dessin") else "photo", at))
            for j, c in enumerate(p.get("cercles", []) if k != "reunion" else []):
                ev.append(("crayon", tl.t(c["at"]) if c.get("at") is not None else at + .35 + .22 * j))
        if k == "trajet":
            ev.append(("crayon_long", a + .2))
        if k in ("heure", "duree", "nombre"):
            f = {"heure": max(.8, d - .6), "duree": min(1.9, d * .7), "nombre": min(2.2, d * .6)}[k]
            ev += [("tic", a + .15 + (f - .15) * i / 26) for i in range(26)] + [("coup", a + f)]
        if k == "preuves":
            if s.get("lien") is not None:
                ev.append(("crayon", tl.t(s["lien"])))
            if s.get("coches") is not None:
                c = tl.t(s["coches"]); ev += [("note1", c), ("note2", c + .12)] + ([("coup", c + .5)] if s.get("reference") else [])
        if k == "photo" and s.get("tampon"):
            ev.append(("coup", tl.t(s["tampon"]["at"])))
        if k == "choix":
            ev += [("note1", r._quand(s, "at_oui", d * .35)), ("crayon", r._quand(s, "at_non", d * .65) + .35)]
        if k == "nombre" and s.get("oublie"):
            ev += [("crayon", r._quand(s, "at", d * .7)), ("coup", r._quand(s, "at", d * .7) + .3)]
        if k == "citation":
            ev.append(("crayon_long", r._quand(s, "at", .5)))
        if k == "bilan":
            ev += [("note1", a + .3), ("note2", a + .6)]
        if k == "reunion":
            ev += [("crayon", r._quand(s, "lien", .8) + i * .12) for i in range(4)]
    return sorted(ev, key=lambda e: e[1])


def musique(tl: Timeline, shots: list[dict], sons: list[tuple[str, float]], sr: int) -> tuple[np.ndarray, np.ndarray]:
    """(musique, bruitages) : contrebasses, horloge toutes les demi-secondes, pizzicati à partir du 1er tiers, accord qui s'ouvre à la réunion."""
    D = tl.dur; n = int(sr * D); mus, sfx = np.zeros(n), np.zeros(n); h = np.random.default_rng(7)
    T = lambda d: np.arange(int(max(.05, d) * sr)) / sr  # noqa: E731
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)  # noqa: E731

    def filtre(x, bas=None, haut=None):
        f = np.fft.rfftfreq(len(x), 1 / sr); g = np.ones_like(f)
        if haut:
            g = g / np.sqrt(1 + (f / haut) ** 4)
        if bas:
            r = (f / bas) ** 2; g = g * r / np.sqrt(1 + r ** 2)
        return np.fft.irfft(np.fft.rfft(x) * g, len(x))

    def pose(b, t, x, g=1.0):
        i = int(t * sr)
        if 0 <= i < n:
            x = x[:n - i]; b[i:i + len(x)] += x * g

    def cordes(ms, a, b, g):
        t = T(b - a); x = sum(2 * ((hz(m) * e * t + k * .3) % 1) - 1 for k, m in enumerate(ms) for e in (.997, 1, 1.004)) / len(ms) / 3
        pose(mus, a, filtre(x, 40, 700) * np.minimum(1, t / .8) * np.minimum(1, np.maximum(0, b - a - t) / .6), g)

    fin = next((s["t0"] for s in shots if s["type"] == "reunion"), tl.vo_end); deb = shots[min(len(shots) - 1, max(1, len(shots) // 3))]["t0"]
    cordes((26, 38), 0, D, .30); acc = [(50, 57, 62, 65), (46, 53, 58, 62), (43, 50, 55, 58), (45, 52, 57, 61)]
    for i, t in enumerate(np.arange(deb, fin, .25)):
        s = T(.5); f = hz(acc[(i // 16) % 4][(0, 2, 1, 3, 2, 1, 3, 2)[i % 8]])
        pose(mus, t, (np.sin(2 * np.pi * f * s) + .4 * np.sin(4 * np.pi * f * s)) * np.exp(-s * 11) * np.minimum(1, s / .003), .15 if i % 8 else .24)
    cordes((50, 57, 62, 64, 65), fin, D, .24)
    clic = lambda: filtre(h.normal(0, 1, int(.03 * sr)), 1800, 6000) * np.exp(-T(.05)[:int(.03 * sr)] * 170)  # noqa: E731
    cloche = lambda m, d=.25: (lambda s: np.sin(2 * np.pi * hz(m) * s + 1.4 * np.exp(-s * 9) * np.sin(8 * np.pi * hz(m) * s)) * np.exp(-s / (d * .5)))(T(d * 3))  # noqa: E731

    def coup():
        s = T(.9); return np.sin(2 * np.pi * (38 * s + 5 * (1 - np.exp(-s * 22)))) * np.exp(-s * 5) + filtre(h.normal(0, 1, len(s)), None, 500) * .3 * np.exp(-s * 22)

    def crayon(d):
        s = T(d); return filtre(h.normal(0, 1, len(s)), 1500, 5000) * (.6 + .4 * np.sin(2 * np.pi * 13 * s)) * np.sqrt(np.abs(np.sin(np.pi * s / d)))

    def retour():
        s = T(.45); return filtre(h.normal(0, 1, len(s)), 400, 6000) * np.exp(-s * 3) * (.5 + .5 * np.sign(np.sin(2 * np.pi * 34 * s)))
    for i, t in enumerate(np.arange(.5, fin, .5)):
        pose(sfx, t, clic(), .16 if i % 2 else .22)
    jeu = {"photo": lambda t: (pose(sfx, t, clic(), .5), pose(sfx, t + .07, clic(), .35)), "crayon": lambda t: pose(sfx, t, crayon(.45), .10),
           "crayon_long": lambda t: pose(sfx, t, crayon(1.4), .07), "coup": lambda t: pose(sfx, t, coup(), .7), "tic": lambda t: pose(sfx, t, clic(), .2),
           "note1": lambda t: pose(sfx, t, cloche(69), .18), "note2": lambda t: pose(sfx, t, cloche(74), .18), "retour": lambda t: pose(sfx, t, retour(), .22)}
    pose(sfx, 0, coup(), .7)
    for nom, t in sons:
        jeu[nom](t)
    return mus, sfx
