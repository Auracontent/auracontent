"""Scènes documentaires (30/12/2026, demande du créateur) : trois façons de filmer une archive au lieu de la faire défiler.

  table     la table lumineuse : l'archive est posée parmi d'autres, une loupe se pose dessus, et on entre dans l'image :
            {"type": "table", "image": clé, "avec": [clés posées autour, 0 à 3], "loupe": [cx, cy, h] (centre et hauteur de
             la zone lue, 0..1 de l'image), "ligne": [x0, y0, x1, y1] (mot ou phrase souligné en rouge, facultatif),
             "entre": [cx, cy, h] (la loupe s'ouvre et l'image remplit l'écran, facultatif), "etiquette", "source"}
  preuves   l'enquête : 2 ou 3 sources côte à côte (2 en Short) ; la 1re est là tout de suite, les autres
            arrivent quand la voix en parle ("at") :
            {"type": "preuves", "panneaux": [{"image", "cadre": [cx, cy, h], "titre", "source", "at": réf,
             "cercle": [x, y, r] (r : part de la hauteur de l'image)}], "verdict": "…" (facultatif), "verdict_at": réf}
  balayage  le sujet sort du noir : un trait de lumière passe sur l'image et suit ses formes :
            {"type": "balayage", "image": clé, "keys": [...], "sens": "droite" | "gauche" | "haut" | "bas"}

Idées de mise en scène inspirées de Lemo-Opuscar (LemoLab, code MIT) ; code écrit pour ce moteur. L'archive n'est jamais
retouchée : lumière, cadre et trait rouge sont posés autour ou par-dessus, comme la main d'un documentariste.
"""
from __future__ import annotations

import math
from functools import lru_cache

import cv2
import numpy as np

TYPES = ("table", "preuves", "balayage")
SINCE = "2027-01-01"              # épisodes datés de ce jour ou après : scènes attendues (lint)
DUREE_MIN = {"table": (3.0, 6.0), "preuves": (3.5, 6.0), "balayage": (2.0, 4.0)}      # (Short, long), secondes
NB_SHORT, NB_LONG = (1, 2), (4, 14)
GROSSIT_MAX = 2.4                 # pixels d'écran par pixel d'archive dans la loupe : au-delà, c'est flou
TITRE_MAX, SOURCE_MAX, VERDICT_MAX = 34, 60, 60


def _ease(x: float) -> float:
    x = min(1.0, max(0.0, x)); return x * x * x * (x * (6 * x - 15) + 10)


def _sortie(x: float) -> float:
    return 1 - (1 - min(1.0, max(0.0, x))) ** 3


def _quadrillage(w: int, h: int):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    return xx, yy


def images_de(s: dict) -> list[str]:
    """Toutes les archives d'une scène, y compris celles posées autour."""
    return [k for k in [s.get("image"), *(s.get("avec") or []),
                        *((p or {}).get("image") for p in s.get("panneaux") or [])] if k]


class Scenes:
    """Dessine les scènes pour un Renderer (`r`) ; tout est fonction du temps : même image à chaque rendu."""

    def __init__(self, r):
        self.r = r
        self.W, self.H = r.size
        self.tables: dict[int, tuple] = {}

    def frame(self, s: dict, t: float) -> np.ndarray:
        return getattr(self, "_" + s["type"])(s, t)

    # ---------- table lumineuse ----------
    @staticmethod
    def _pose(fond: np.ndarray, img: np.ndarray, cx: float, cy: float, sc: float, rot: float, bord: float) -> np.ndarray:
        """Pose un tirage (bord blanc, ombre, lumière qui passe sur la tranche) ; rend la matrice archive -> table."""
        ih, iw = img.shape[:2]; b = int(max(iw, ih) * bord)
        tir = cv2.copyMakeBorder(img, b, b, b, b, cv2.BORDER_CONSTANT, value=(232, 231, 228)) if b else img
        th, tw = tir.shape[:2]
        if sc < 0.5:                                  # réduction : pas de moirage dans les trames et les gravures
            q = max(sc * 2, 0.05)
            tir = cv2.resize(tir, None, fx=q, fy=q, interpolation=cv2.INTER_AREA)
        fx, fy = tir.shape[1] / tw, tir.shape[0] / th
        c, n = math.cos(rot) * sc, math.sin(rot) * sc
        M = np.float32([[c, -n, cx - c * tw / 2 + n * th / 2], [n, c, cy - n * tw / 2 - c * th / 2]])
        Mt = M @ np.diag([1 / fx, 1 / fy, 1]).astype(np.float32)
        size = (fond.shape[1], fond.shape[0])
        a = cv2.warpAffine(np.full(tir.shape[:2], 255, np.uint8), Mt, size, flags=cv2.INTER_LINEAR)
        q = 4
        pet = cv2.resize(a, (size[0] // q, size[1] // q), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        ombre = cv2.warpAffine(cv2.GaussianBlur(pet, (0, 0), 7), np.float32([[1, 0, 3], [0, 1, 6]]), (pet.shape[1], pet.shape[0]))
        fond *= 1 - 0.55 * cv2.resize(ombre, size)[..., None]
        al = (a.astype(np.float32) / 255)[..., None]
        fond *= 1 - al
        fond += cv2.warpAffine(tir, Mt, size, flags=cv2.INTER_LINEAR).astype(np.float32) * al
        return M @ np.array([[1, 0, b], [0, 1, b], [0, 0, 1]], np.float32)

    def _table_de(self, s: dict) -> tuple:
        """La table préparée une fois par plan : (image, matrice archive -> table). Taille : deux fois l'écran."""
        if id(s) in self.tables:
            return self.tables[id(s)]
        W, H = self.W, self.H; TW, TH = W * 2, H * 2
        xx, yy = _quadrillage(TW // 8, TH // 8)
        d = np.hypot((xx / xx.max() - .5) * 1.15, (yy / yy.max() - .5) * 1.05)
        lum = 40 + 176 * np.exp(-(d / 0.44) ** 2.4)           # verre éclairé par-dessous, pièce sombre autour
        fond = np.repeat(cv2.resize(lum.astype(np.float32), (TW, TH), interpolation=cv2.INTER_CUBIC)[..., None], 3, 2)
        fond *= np.array([.985, 1.0, 1.0], np.float32)
        autour = (s.get("avec") or [])[:3]
        places = ([(.13, .33, -.07), (.88, .30, .06), (.86, .84, -.05)] if W > H else
                  [(.20, .15, -.07), (.82, .86, .06), (.16, .88, .05)])
        for k, (px, py, rot) in zip(autour, places):
            a = self.r.img(k); ih, iw = a.shape[:2]
            sc = min(TW * (.36 if W > H else .62) / iw, TH * (.46 if W > H else .30) / ih)
            self._pose(fond, a, px * TW, py * TH, sc, rot, 0.018)
        a = self.r.img(s["image"]); ih, iw = a.shape[:2]
        sc = min(TW * (.60 if W > H else .80) / iw, TH * (.80 if W > H else .56) / ih)
        cy = .5 if W > H else .44                              # Short : la phrase est écrite en bas
        M = self._pose(fond, a, TW * .5, TH * cy, sc, float(s.get("angle", -1.2)) * math.pi / 180, 0.018)
        self.tables = {id(s): (np.clip(fond, 0, 255).astype(np.uint8), M)}     # une seule gardée : ~25 Mo
        return self.tables[id(s)]

    def rayon(self) -> float:
        return self.H * 0.30 if self.W > self.H else self.W * 0.36

    def _table(self, s: dict, t: float) -> np.ndarray:
        W, H = self.W, self.H
        fond, M = self._table_de(s)
        d = s["t1"] - s["t0"]; x = t - s["t0"]
        lx, ly, lh = s["loupe"]
        a = self.r.img(s["image"]); ih, iw = a.shape[:2]
        cible = M @ np.array([lx * iw, ly * ih, 1], np.float32)      # point lu, sur la table
        pose = min(1.3, d * 0.24)                                     # la loupe touche le papier
        ouvre = d * 0.60 if s.get("entre") else d + 9
        # caméra : elle glisse sur la table et s'approche du point lu
        g = _ease(x / max(0.1, min(d, pose + 1.6)))
        zoom = 0.56 + 0.12 * g + 0.05 * x / d
        vise = np.array([W, 2 * H * (.5 if W > H else .44)]) * (1 - g) + np.array([cible[0], cible[1]]) * g
        vise[0] += (1 - g) * W * -0.10
        bx, by = W / 2 / zoom, H / 2 / zoom                           # jamais hors de la table
        ecran = np.array([W / 2, H * (.5 if W > H else .40)])
        vise = np.clip(vise, [bx, ecran[1] / zoom], [2 * W - bx, 2 * H - (H - ecran[1]) / zoom])
        rot = (1 - g) * 0.022
        c, n = math.cos(rot) * zoom, math.sin(rot) * zoom
        V = np.array([[c, -n, ecran[0] - c * vise[0] + n * vise[1]], [n, c, ecran[1] - n * vise[0] - c * vise[1]]], np.float32)
        fr = cv2.warpAffine(fond, V, (W, H), flags=cv2.INTER_AREA if zoom < .6 else cv2.INTER_LINEAR,
                            borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        # la loupe
        p = _sortie((x - pose + 0.55) / 0.55)
        if p > 0:
            R0 = self.rayon()
            o = _ease((x - ouvre) / max(0.6, min(1.7, d - ouvre)))
            c0 = V @ np.array([cible[0], cible[1], 1], np.float32)
            derive = np.array([math.sin(x * .5), math.cos(x * .43)]) * 3 * (1 - o)
            centre = c0 + np.array([W * .30, -H * .55]) * (1 - p) + derive
            centre = centre * (1 - o) + np.array([W / 2, H / 2]) * o
            R = R0 * (1 + 0.35 * (1 - p)) * (1 - o) + math.hypot(W, H) * 0.62 * o
            fr *= 1 - 0.38 * p * (1 - o)                              # la table s'efface, le verre éclaire
            g0 = 2 * R0 / (lh * ih)                                   # pixels d'écran par pixel d'archive
            ex, ey, eh = s.get("entre") or (lx, ly, lh)
            g1 = max(H / (eh * ih), W / iw, H / ih)
            gr = math.exp(math.log(g0) * (1 - o) + math.log(g1) * o) * (1 + 0.02 * x / d)
            mx, my = W / 2 / g1, H / 2 / g1
            sx = lx * iw * (1 - o) + min(max(ex * iw, mx), iw - mx) * o
            sy = ly * ih * (1 - o) + min(max(ey * ih, my), ih - my) * o
            self._verre(fr, a, centre, R, gr, sx, sy, o, p)
            if s.get("ligne"):
                v = _ease((x - pose - 0.55) / 0.7) * (1 - o)
                if v > 0:
                    x0, _y0, x1, y1 = s["ligne"]
                    P = lambda u, w: (centre[0] + (u * iw - sx) * gr, centre[1] + (w * ih - sy) * gr)      # noqa: E731
                    (ax, ay), (bx_, _) = P(x0, y1), P(x1, y1)
                    cv2.line(fr, (int(ax), int(ay + 8)), (int(ax + (bx_ - ax) * v), int(ay + 8)), self.r.accent, 7, cv2.LINE_AA)
        self._etiquette(fr, s, x, d, pose)
        return fr

    def _verre(self, fr, a, centre, R, gr, sx, sy, o, p) -> None:
        """L'intérieur de la loupe (l'archive grossie, un peu courbe au bord), sa bague et son ombre."""
        W, H = self.W, self.H; cx, cy = float(centre[0]), float(centre[1])
        m = R * 1.35 + 30
        x0, x1, y0, y1 = int(max(0, cx - m)), int(min(W, cx + m)), int(max(0, cy - m)), int(min(H, cy + m))
        if x0 >= x1 or y0 >= y1:
            return
        xx, yy = np.meshgrid(np.arange(x0, x1, dtype=np.float32), np.arange(y0, y1, dtype=np.float32))
        dx, dy = xx - cx, yy - cy; r = np.sqrt(dx * dx + dy * dy); u = np.minimum(r / R, 1.2)
        zone = fr[y0:y1, x0:x1]
        if o < 1:
            so = np.sqrt((dx - 14) ** 2 + (dy - 30) ** 2)
            zone *= 1 - (0.55 * p * (1 - o) * np.clip(1 - (so - R) / (R * .28), 0, 1) ** 2)[..., None]
        k = (1 + 0.13 * (1 - o) * u ** 4) / gr
        mapx, mapy = sx + dx * k, sy + dy * k
        src = a
        if gr < 0.6:                                                  # archive très grande : réduite d'abord, sans moirage
            q = max(gr * 1.5, 0.1); src = self._reduite(a, round(q, 2)); q = src.shape[0] / a.shape[0]
            mapx, mapy = mapx * q, mapy * q
        dedans = cv2.remap(src, mapx, mapy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=(26, 26, 26)).astype(np.float32)
        dedans = np.clip(dedans, 0, 255) * (1 + 0.07 * (1 - o) - 0.20 * (1 - o) * u ** 6)[..., None]
        al = np.clip(R - r, 0, 1.5)[..., None] / 1.5
        zone[:] = zone * (1 - al) + dedans * al
        if o < 1:                                                     # bague noire, un reflet en haut à gauche
            e = R * 0.055; ring = np.clip(1.5 - np.abs(r - R - e / 2) + e / 2, 0, 1.5) / 1.5
            ang = np.cos(np.arctan2(dy, dx) + 2.2)
            ton = 22 + 70 * np.clip(ang, 0, 1) ** 3 * np.exp(-((r - R - e * .35) / (e * .3)) ** 2)
            f = (ring * (1 - o))[..., None]
            zone[:] = zone * (1 - f) + ton[..., None] * f

    @lru_cache(maxsize=4)
    def _reduite_cle(self, ident: int, q: float):
        return cv2.resize(self._src, None, fx=q, fy=q, interpolation=cv2.INTER_AREA)

    def _reduite(self, a: np.ndarray, q: float) -> np.ndarray:
        self._src = a
        return self._reduite_cle(id(a), q)

    def _etiquette(self, fr, s, x, d, retard) -> None:
        if not s.get("etiquette"):
            return
        spr = self._nom(str(s["etiquette"]), str(s.get("source") or ""))
        v = min(_ease((x - retard - 0.4) / 0.5), (d - x) / 0.4)
        if v <= 0:
            return
        from .frames import paste
        y = self.H - 60 - spr.shape[0] / 2 if self.W > self.H else 430
        n = 330
        if self.W > self.H:                                           # bas gauche assombri : lisible sur du papier clair
            fr[-n:] *= 1 - np.linspace(0, .62 * v, n, dtype=np.float32)[:, None, None] * np.linspace(1, 0, self.W, dtype=np.float32)[None, :, None]
        else:
            band = np.exp(-((np.arange(self.H, dtype=np.float32) - y) / 130) ** 2) * .62 * v
            fr *= 1 - band[:, None, None]
        paste(fr, spr, 60 + spr.shape[1] / 2 - (1 - v) * 18, y, v)

    @lru_cache(maxsize=32)
    def _nom(self, titre: str, sub: str) -> np.ndarray:
        return self.r._plaque(titre, sub)

    # ---------- preuves côte à côte ----------
    def cases(self, n: int) -> list[tuple[int, int, int, int]]:
        """(x, y, largeur, hauteur) de chaque panneau ; côte à côte dans les deux formats."""
        W, H = self.W, self.H
        if W > H:
            m, e = 90, 46; w = (W - 2 * m - (n - 1) * e) // n; h = 640 if n == 2 else 600
            return [(m + i * (w + e), 120, w, h) for i in range(n)]
        m, e = 60, 30; w = (W - 2 * m - (n - 1) * e) // n          # sous l'en-tête, au-dessus de la phrase écrite
        return [(m + i * (w + e), 385, w, 590) for i in range(n)]

    def _preuves(self, s: dict, t: float) -> np.ndarray:
        from .frames import paste
        W, H = self.W, self.H; pans = s["panneaux"]; x = t - s["t0"]; d = s["t1"] - s["t0"]
        fr = np.full((H, W, 3), 13, np.float32)
        quand = [s["t0"]] + [max(s["t0"], self.r.tl.t(p.get("at", s["from"]))) for p in pans[1:]]     # jamais d'écran vide
        points = []
        for p, a0, (px, py, pw, ph) in zip(pans, quand, self.cases(len(pans))):
            v = t - a0
            if v < 0:
                continue
            a = self.r.img(p["image"]); ih, iw = a.shape[:2]
            cx, cy, h = p.get("cadre") or (.5, .5, 1.0)
            h *= 1 - 0.05 * _ease(x / d)
            ch = h * ih; cw = ch * pw / ph
            if cw > iw:
                cw = iw; ch = cw * ph / pw
            if ch > ih:
                ch = ih; cw = ch * pw / ph
            x0 = min(max(cx * iw - cw / 2, 0), iw - cw); y0 = min(max(cy * ih - ch / 2, 0), ih - ch); sc = pw / cw
            src, q = a, 1.0
            if sc < .5:
                src = self._reduite(a, round(sc * 1.6, 2)); q = src.shape[0] / ih
            im = cv2.warpAffine(src, np.float32([[sc / q, 0, -x0 * sc], [0, sc / q, -y0 * sc]]), (pw, ph),
                                flags=cv2.INTER_LINEAR).astype(np.float32)
            if v < 0.16:                                              # la preuve arrive : un éclair bref
                im += (255 - im) * (1 - v / 0.16) * .75
            vu = max(2, int(ph * _sortie(v / 0.35)))                  # le panneau s'ouvre du haut
            fr[py:py + vu, px:px + pw] = im[:vu]
            cv2.rectangle(fr, (px, py), (px + pw - 1, py + vu - 1), (70, 70, 70), 2)
            w = _ease((v - .25) / .4)
            spr = self._legende(str(p.get("titre", "")), str(p.get("source", "")), pw)
            paste(fr, spr, px + spr.shape[1] / 2, py + ph + 10 + spr.shape[0] / 2, w)
            if p.get("cercle"):
                qx, qy, qr = p["cercle"]
                ox, oy, rr = px + (qx * iw - x0) * sc, py + (qy * ih - y0) * sc, qr * ih * sc
                k = _ease((v - .8) / .7)
                if not (px < ox < px + pw and py < oy < py + ph):
                    continue                                          # hors du cadre choisi : rien à entourer
                if k > 0:
                    cv2.ellipse(fr, (int(ox), int(oy)), (int(rr), int(rr)), -90, 0, 360 * k, self.r.accent, 6, cv2.LINE_AA)
                points.append((ox, oy, rr, a0 + 1.5))
        for (ax, ay, ar, _), (bx, by, br, tb) in zip(points, points[1:]):     # les sources se répondent
            k = _ease((t - tb - .1) / .6)
            L = math.hypot(bx - ax, by - ay)
            if k > 0 and L > ar + br + 20:
                ux, uy = (bx - ax) / L, (by - ay) / L; q, fin = ar + 6, ar + 6 + (L - ar - br - 12) * k
                while q < fin:
                    e = min(q + 18, fin)
                    cv2.line(fr, (int(ax + ux * q), int(ay + uy * q)), (int(ax + ux * e), int(ay + uy * e)), self.r.accent, 5, cv2.LINE_AA)
                    q += 32
        if s.get("verdict"):
            v = _ease((t - self.r.tl.t(s.get("verdict_at", quand[-1] + 2.0))) / .5)
            if v > 0:
                spr = self._phrase(str(s["verdict"]))
                paste(fr, spr, W / 2 if W < H else 90 + spr.shape[1] / 2, (H - 92 if W > H else 1100), v)
        return fr

    @lru_cache(maxsize=32)
    def _legende(self, titre: str, source: str, large: int) -> np.ndarray:
        from PIL import Image, ImageDraw

        from .frames import ARCHIVO, MONO, font
        n, m = 42, 25
        while font(ARCHIVO, n, (800, 82)).getlength(titre) > large and n > 24:
            n -= 2
        while font(MONO, m).getlength(source) > large and m > 15:
            m -= 1
        im = Image.new("RGBA", (large, n + m + 26), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.text((0, n), titre, font=font(ARCHIVO, n, (800, 82)), fill=(244, 244, 241, 255), anchor="ls")
        d.text((0, n + m + 12), source, font=font(MONO, m), fill=(176, 176, 172, 255), anchor="ls")
        return np.asarray(im)

    @lru_cache(maxsize=16)
    def _phrase(self, texte: str) -> np.ndarray:
        from PIL import Image, ImageDraw

        from .frames import ARCHIVO, font
        n = 54
        while font(ARCHIVO, n, (800, 82)).getlength(texte) > self.W - 240 and n > 28:
            n -= 2
        f = font(ARCHIVO, n, (800, 82)); im = Image.new("RGBA", (int(f.getlength(texte)) + 60, int(n * 1.5)), self.r.accent + (255,))
        ImageDraw.Draw(im).text((30, im.height / 2), texte, font=f, fill=(255, 255, 255, 255), anchor="lm")
        return np.asarray(im)

    # ---------- balayage ----------
    def _balayage(self, s: dict, t: float) -> np.ndarray:
        from .frames import keyed
        W, H = self.W, self.H; d = s["t1"] - s["t0"]; x = t - s["t0"]; u = x / max(d, 1e-6)
        cx, cy, h = keyed(s.get("keys") or [[0, .5, .5, 1.0], [1, .5, .5, .92]], u)
        im = self.r.crop(s["image"], cx, cy, h).astype(np.float32)
        duree = min(3.2, d * 0.6)
        if x > duree * 1.5:
            return im
        g = im.mean(axis=2)
        doux = cv2.resize(cv2.GaussianBlur(cv2.resize(g, (W // 6, H // 6), interpolation=cv2.INTER_AREA), (0, 0), 3), (W, H)) / 255
        xx, yy = _quadrillage(W, H)
        sens = s.get("sens", "droite")
        pos = {"droite": xx / W, "gauche": 1 - xx / W, "bas": yy / H, "haut": 1 - yy / H}[sens]
        pos = pos + .16 * (.5 - doux)                                 # le trait épouse les formes claires
        front = -.12 + 1.30 * (1 - (1 - min(1.0, x / duree)) ** 1.6)
        e = front - pos                                               # > 0 : déjà éclairé
        vu = np.clip(e / .05, 0, 1); vu = vu * vu * (3 - 2 * vu)
        eteint = 1 if x < duree else max(0.0, 1 - (x - duree) / (duree * .5))
        trait = np.exp(-(e / .007) ** 2) + .34 * np.exp(-np.clip(e, 0, None) / .045) * (e > 0)
        bords = np.abs(cv2.Laplacian(cv2.GaussianBlur(g, (0, 0), 1.6), cv2.CV_32F, ksize=3))
        echo = np.clip(bords * 2.2, 0, 90) * np.exp(-np.clip(e, 0, None) / .22) * (e > 0) * eteint     # contours qui s'éteignent
        out = im * (vu * (1 + .25 * np.exp(-np.clip(e, 0, None) / .15) * eteint))[..., None]
        froid = np.array([.92, .97, 1.0], np.float32)
        return out + (np.clip(trait * (35 + g * .85), 0, 215) * eteint + echo)[..., None] * froid


# ---------- règles (lint.py) ----------
def _cadre(v, n: int) -> bool:
    return isinstance(v, (list, tuple)) and len(v) == n and all(isinstance(x, (int, float)) and 0 <= x <= 1 for x in v)


def problemes(s: dict, long: bool) -> list[str]:
    """Ce qui ne va pas dans une scène, en clair."""
    k = s.get("type"); out = []
    if "t0" in s and s["t1"] - s["t0"] < DUREE_MIN[k][long] - 0.05:
        out.append(f"{k} de {s['t1'] - s['t0']:.1f} s : au moins {DUREE_MIN[k][long]:g} s, le temps de voir le geste")
    if k == "table":
        if not s.get("image") or not _cadre(s.get("loupe"), 3) or not .03 <= s["loupe"][2] <= .7:
            out.append("table : \"image\" et \"loupe\" [cx, cy, h] (le détail lu, h de 0,03 à 0,7)")
        if len(s.get("avec") or []) > 3:
            out.append("table : 3 archives au plus dans \"avec\"")
        if s.get("ligne") is not None and not _cadre(s["ligne"], 4):
            out.append("table : \"ligne\" [x0, y0, x1, y1], de 0 à 1")
        if s.get("entre") is not None and not _cadre(s["entre"], 3):
            out.append("table : \"entre\" [cx, cy, h], de 0 à 1")
        if s.get("ligne") and s.get("entre"):
            out.append("table : \"ligne\" (on lit) ou \"entre\" (on entre dans la photo), pas les deux")
        if not str(s.get("etiquette") or "").strip() or not str(s.get("source") or "").strip():
            out.append("table : \"etiquette\" (ce qu'est l'archive) et \"source\" (date, fonds)")
        if len(str(s.get("etiquette") or "")) > 40 or len(str(s.get("source") or "")) > SOURCE_MAX:
            out.append(f"table : \"etiquette\" 40 signes au plus, \"source\" {SOURCE_MAX} au plus")
    elif k == "preuves":
        ps = s.get("panneaux") or []
        if not 2 <= len(ps) <= (3 if long else 2) or any(not isinstance(p, dict) or not p.get("image") for p in ps):
            out.append(f"preuves : 2 {'ou 3 ' if long else ''}\"panneaux\", chacun avec son \"image\"")
            return out
        if len({p["image"] for p in ps}) < len(ps):
            out.append("preuves : des sources différentes, pas deux fois la même archive")
        for p in ps:
            ti, so = str(p.get("titre") or "").strip(), str(p.get("source") or "").strip()
            if not ti or not so or len(ti) > TITRE_MAX or len(so) > SOURCE_MAX:
                out.append(f"preuves « {ti or p['image']} » : \"titre\" ({TITRE_MAX} signes au plus) et \"source\" ({SOURCE_MAX} au plus)")
            for c in ("cadre", "cercle"):
                if p.get(c) is not None and not _cadre(p[c], 3):
                    out.append(f"preuves « {ti} » : \"{c}\" [x, y, taille], de 0 à 1")
        if len(str(s.get("verdict") or "")) > VERDICT_MAX:
            out.append(f"preuves : \"verdict\" {VERDICT_MAX} signes au plus")
    elif not s.get("image"):
        out.append("balayage : \"image\" manquante")
    elif s.get("sens", "droite") not in ("droite", "gauche", "haut", "bas"):
        out.append("balayage : \"sens\" : droite, gauche, haut ou bas")
    return out


def controler(plan: dict, shots: list[dict], err, date: str | None) -> None:
    long = plan.get("format") == "long"; sc = [(k, s) for k, s in enumerate(shots) if s.get("type") in TYPES]
    for k, s in sc:
        for m in problemes(s, long):
            err("scene", f"plan {k} : {m}")
        ia = [x for x in images_de(s) if x in (plan.get("reconstitutions") or {})]
        if ia:
            err("scene", f"plan {k} : « {ia[0]} » est une reconstitution : une scène documentaire examine de vraies archives")
        if s["type"] == "balayage" and k == 0 and not long:
            err("scene", "plan 0 : pas de balayage en ouverture d'un Short, le sujet se voit dès la 1re image")
    if any(a + 1 == b for (a, _), (b, _) in zip(sc, sc[1:])):
        err("scene", "deux scènes (table, preuves, balayage) de suite : un temps fort, puis des archives simples")
    if not date or date < SINCE or plan.get("extrait_de"):
        return
    lo, hi = NB_LONG if long else NB_SHORT
    if not lo <= len(sc) <= hi:
        err("scene", f"{len(sc)} scène(s) documentaire(s) : {lo} à {hi} ({', '.join(TYPES)}), sur les preuves et les moments forts")
    elif long and not {"table", "preuves"} <= {s["type"] for _, s in sc}:
        err("scene", "au moins une \"table\" (un document lu à la loupe) et une \"preuves\" (deux sources face à face)")


def nettete(shots: list[dict], taille, short: bool) -> list[str]:
    """Le détail lu à la loupe est-il assez grand dans l'archive ? `taille(clé)` : (largeur, hauteur) ou None."""
    diam = 2 * (1080 * 0.36 if short else 1080 * 0.30); out = []
    for k, s in enumerate(shots):
        t = taille(s.get("image")) if s.get("type") == "table" and _cadre(s.get("loupe"), 3) else None
        if t and s["loupe"][2] * t[1] * GROSSIT_MAX < diam:
            out.append(f"plan {k} : la loupe grossit trop « {s['image']} » ({s['loupe'][2] * t[1]:.0f} px lus) : h plus grand ou "
                       "archive en plus haute définition")
    return out
