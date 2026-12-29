"""Carte animée de la chaîne (29/12/2026, demande du créateur ; remplace la carte « papier » pour les épisodes datés du
30/12/2026 et après) : fond sombre, fleuves et frontières fins, territoire du récit qui s'étend en rouge depuis son
centre, caméra qui avance. Tout est redessiné à chaque image à partir des tracés : net à tous les zooms.

Plan : {"type": "map", "bbox": [lon0, lon1, lat0, lat1] (facultatif : l'Afrique entière),
  "zones": [{"pays": ["COD"]} | {"provinces": ["COD:Katanga"]} | {"points": [[lon, lat], ...], "source": "..."},
            avec "label": "Katanga", "at": réf (facultatifs)],
  "cam": [[u, cx, cy, h], ...] (facultatif : sinon la caméra va seule de la vue large au territoire),
  "pins": [{"lon", "lat", "label", "at"}], "route": {"from", "to", "at", "until", "bend", "cross"},
  "names": [{"text", "lon", "lat"}], "frontieres": false (cache les frontières d'aujourd'hui)}
Données : assets/frontieres/cartes/monde.json.gz (Natural Earth, domaine public).
"""
from __future__ import annotations

import gzip
import json
import math
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from config.settings import ASSETS_DIR

SINCE = "2026-12-30"
DATA = ASSETS_DIR / "frontieres" / "cartes" / "monde.json.gz"
POLICE = ASSETS_DIR / "frontieres" / "fonts" / "Archivo-Variable.ttf"
AFRIQUE = [-19.0, 52.0, -36.0, 38.5]
MER, TERRE = (9, 11, 13), (33, 36, 38)
COTE, FRONTIERE, FLEUVE = (96, 100, 102), (74, 78, 80), (62, 92, 114)
ROUGE, BLANC = (200, 38, 38), (240, 240, 238)
SHIFT = 4                                         # précision des tracés : 1/16 de pixel (pas de tremblement)


@lru_cache(maxsize=1)
def monde() -> dict:
    d = json.loads(gzip.decompress(DATA.read_bytes()))
    arr = lambda r: np.asarray(r, np.float64)     # noqa: E731
    return {"pays": {k: [arr(r) for r in v["anneaux"]] for k, v in d["pays"].items()},
            "noms": {k: v["nom"] for k, v in d["pays"].items()},
            "fleuves": [(n, arr(x)) for n, x in d["fleuves"]], "lacs": [arr(x) for x in d["lacs"]],
            "provinces": {f"{p}:{n}": [arr(r) for r in rs] for p, x in d["provinces"].items() for n, rs in x.items()}}


def anneaux(zone: dict) -> list[np.ndarray]:
    """Tracés d'une zone ; KeyError avec le nom inconnu (lint.py le dit au réalisateur)."""
    m = monde(); out = []
    for p in zone.get("pays") or []:
        out += m["pays"][p]
    for p in zone.get("provinces") or []:
        out += m["provinces"][p]
    if zone.get("points"):
        out.append(np.asarray(zone["points"], np.float64))
    return out


def problemes(s: dict) -> list[str]:
    """Ce qui empêcherait la carte de se dessiner, ou la rendrait trompeuse."""
    out = []
    for z in s.get("zones") or []:
        try:
            if not anneaux(z):
                out.append("zone vide : \"pays\", \"provinces\" ou \"points\"")
        except KeyError as e:
            k = str(e.args[0]); p = k.split(":")[0]
            proches = [x for x in monde()["provinces"] if x.startswith(p + ":")] if ":" in k else []
            out.append(f"« {k} » inconnu" + (f" (au choix : {', '.join(proches)})" if proches else
                                             " : code à 3 lettres du pays (COD, ETH) ou « COD:Katanga »"))
        if z.get("points") and (len(z["points"]) < 3 or not str(z.get("source") or "").strip()):
            out.append("zone dessinée par \"points\" : au moins 3 points et la \"source\" du tracé (atlas, historien)")
    return out


def _ease(x: float) -> float:
    x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)


class Carte:
    def __init__(self, s: dict, ref, size: tuple[int, int]):
        """`ref` : référence de temps du plan (« L12 ») -> secondes ; `size` : (largeur, hauteur) de l'image."""
        self.s, self.W, self.H = s, *size
        self.t0, self.t1 = float(s["t0"]), float(s["t1"])
        self.k = 1.0 if self.W > self.H else 1.15   # Short : textes un peu plus grands
        b = s.get("bbox") or AFRIQUE
        self.kx = math.cos(math.radians(min(60, abs((b[2] + b[3]) / 2))))
        self.bbox = b
        at = lambda e, d: ref(e["at"]) if e.get("at") is not None else d      # noqa: E731
        self.zones = []
        for i, z in enumerate(s.get("zones") or []):
            rs = [self._geo(r) for r in anneaux(z)]
            pts = np.vstack(rs); lo, hi = pts.min(0), pts.max(0)
            gros = max(rs, key=lambda r: abs(cv2.contourArea(r.astype(np.float32))))
            m = cv2.moments(gros.astype(np.float32))
            c = np.array([m["m10"], m["m01"]]) / m["m00"] if m["m00"] else (lo + hi) / 2
            self.zones.append({"r": rs, "c": c, "lo": lo, "hi": hi, "t": at(z, self.t0 + 0.9 + 0.8 * i),
                               "rayon": float(np.hypot(*(pts - c).T).max()), "dessin": bool(z.get("points")),
                               "trou": "ZAF" in (z.get("pays") or []) and "LSO" not in (z.get("pays") or []),
                               "label": self.texte(z["label"].upper(), 54, 780) if z.get("label") else None})
        self.pins = [(self._geo([[p["lon"], p["lat"]]])[0], at(p, self.t0 + 0.6),
                      self.texte(p["label"], 40, 650) if p.get("label") else None) for p in s.get("pins") or []]
        self.names = [(self._geo([[n["lon"], n["lat"]]])[0], self.texte(n["text"].upper(), int(n.get("size", 30)), 500, 0.6))
                      for n in s.get("names") or []]
        self.route = None
        if s.get("route"):
            r = s["route"]; a, e = self._geo([r["from"], r["to"]]); q = np.linspace(0, 1, 90)[:, None]
            d = e - a; n = np.array([d[1], -d[0]]); n = n if n[1] <= 0 else -n    # courbe vers le haut
            self.route = (a + d * q + n * float(r.get("bend", 0.2)) * np.sin(np.pi * q),
                          at(r, self.t0 + 0.8), ref(r["until"]) if r.get("until") is not None else self.t1 - 0.8, bool(r.get("cross")))
        self.cam = self._camera()

    # ---------- repère ----------
    def _geo(self, pts) -> np.ndarray:
        a = np.array(pts, np.float64); return np.stack([a[:, 0] * self.kx, -a[:, 1]], 1)

    def _cadre(self, lo, hi, marge: float) -> tuple[float, float, float]:
        """(centre x, centre y, hauteur) du cadre qui contient lo..hi avec sa marge, dans le format de l'image."""
        w, h = hi - lo
        return (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, max(h, w * self.H / self.W, 5.0) * marge

    def _camera(self) -> list[tuple]:
        lo0, lo1, la0, la1 = self.bbox
        a, b = self._geo([[lo0, la1], [lo1, la0]])
        if self.s.get("cam"):
            return [(k[0], a[0] + k[1] * (b[0] - a[0]), a[1] + k[2] * (b[1] - a[1]), k[3] * (b[1] - a[1])) for k in self.s["cam"]]
        large = self._cadre(a, b, 1.04)
        pts = [z[k] for z in self.zones for k in ("lo", "hi")] + [p for p, _, _ in self.pins]
        if self.route:
            pts += [self.route[0].min(0), self.route[0].max(0)]
        if not pts:
            return [(0, *large), (1, large[0], large[1], large[2] * 0.93)]
        pts = np.array(pts); x, y, h = self._cadre(pts.min(0), pts.max(0), 1.9)
        h = min(h, large[2] * 0.92)
        return [(0, *large), (0.08, large[0], large[1], large[2] * 0.995), (0.6, x, y, h), (1, x, y, h * 0.95)]

    def vue(self, u: float) -> tuple[float, float, float]:
        c = self.cam
        for p, q in zip(c, c[1:]):
            if u <= q[0]:
                v = _ease((u - p[0]) / max(1e-6, q[0] - p[0]))
                h = p[3] * (q[3] / p[3]) ** v              # zoom régulier à l'œil
                w = (p[3] - h) / (p[3] - q[3]) if abs(p[3] - q[3]) > 1e-6 else v
                return p[1] + (q[1] - p[1]) * w, p[2] + (q[2] - p[2]) * w, h
        return c[-1][1:]

    # ---------- dessin ----------
    @staticmethod
    def texte(tx: str, size: int, graisse: int, force: float = 1.0) -> np.ndarray:
        f = ImageFont.truetype(str(POLICE), size); f.set_variation_by_axes([graisse, 88])
        p = 26; im = Image.new("RGBA", (int(f.getlength(tx)) + 2 * p, int(size * 1.35) + 2 * p), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((p, p), tx, font=f, fill=(*BLANC, int(255 * force)))
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(8)).point(lambda v: min(215, int(v * 2.2))))
        sh.alpha_composite(im)
        return np.asarray(sh)

    def _px(self, r: np.ndarray) -> np.ndarray:
        return np.round((r * self.z + self.o) * (1 << SHIFT)).astype(np.int32).reshape(-1, 1, 2)

    def _vu(self, r: np.ndarray) -> bool:
        a, b = r.min(0) * self.z + self.o, r.max(0) * self.z + self.o
        return b[0] > -20 and b[1] > -20 and a[0] < self.W + 20 and a[1] < self.H + 20

    def _fond(self) -> tuple:
        if hasattr(self, "_traces"):
            return self._traces
        m = monde()
        self._traces = ([self._geo(r) for rs in m["pays"].values() for r in rs], [(n, self._geo(x)) for n, x in m["fleuves"]],
                [self._geo(x) for x in m["lacs"]])
        return self._traces

    def frame(self, t: float, paste) -> np.ndarray:
        W, H = self.W, self.H
        x, y, h = self.vue((t - self.t0) / max(1e-6, self.t1 - self.t0))
        self.z = H / h; self.o = np.array([W / 2 - x * self.z, H / 2 - y * self.z])
        pays, fleuves, lacs = self._fond()
        fr = np.empty((H, W, 3), np.uint8); fr[:] = MER
        terre = np.zeros((H, W), np.uint8)
        vus = [self._px(r) for r in pays if self._vu(r)]
        for r in vus:
            cv2.fillPoly(terre, [r], 255, cv2.LINE_AA, SHIFT)
        halo = cv2.resize(cv2.GaussianBlur(cv2.resize(terre, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), 9), (W, H))
        f = fr.astype(np.float32) + halo[..., None].astype(np.float32) / 255 * 11     # la mer s'éclaire près des côtes
        a = terre[..., None].astype(np.float32) / 255
        fr = (f * (1 - a) + np.array(TERRE, np.float32) * a).astype(np.uint8)
        rang = 4 if h > 45 else 6 if h > 20 else 12
        for n, l in fleuves:
            if n <= rang and self._vu(l):
                cv2.polylines(fr, [self._px(l)], False, FLEUVE, 2, cv2.LINE_AA, SHIFT)
        for l in lacs:
            if self._vu(l) and (np.ptp(l, 0) * self.z).max() > 6:
                p = self._px(l); cv2.fillPoly(fr, [p], (15, 22, 28), cv2.LINE_AA, SHIFT); cv2.polylines(fr, [p], True, FLEUVE, 1, cv2.LINE_AA, SHIFT)
        if self.s.get("frontieres", True):
            cv2.polylines(fr, vus, True, FRONTIERE, 1, cv2.LINE_AA, SHIFT)
        cote = np.abs(cv2.GaussianBlur(cv2.morphologyEx(terre, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)), (0, 0), 1.0).astype(np.float32) / 255 - 0.5)
        cote = np.clip(1 - cote * 2.6, 0, 1)[..., None] * 0.8
        out = fr.astype(np.float32); out = out * (1 - cote) + np.array(COTE, np.float32) * cote

        for z in self.zones:
            if t < z["t"]:
                continue
            m = np.zeros((H, W), np.uint8)
            for r in z["r"]:
                cv2.fillPoly(m, [self._px(r)], 255, cv2.LINE_AA, SHIFT)
            m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))       # provinces voisines : un seul bloc
            if z["trou"]:
                for r in monde()["pays"]["LSO"]:
                    cv2.fillPoly(m, [self._px(self._geo(r))], 0, cv2.LINE_AA, SHIFT)
            m = m.astype(np.float32) / 255
            if z["dessin"]:
                m *= terre.astype(np.float32) / 255
            v = _ease((t - z["t"]) / 1.6)
            if v < 1:                                          # le territoire s'étend depuis son centre
                c = z["c"] * self.z + self.o; yy, xx = np.ogrid[0:H, 0:W]
                d = np.sqrt((xx - c[0]) ** 2 + (yy - c[1]) ** 2)
                bord = max(30.0, 0.18 * z["rayon"] * self.z)
                m = m * np.clip((v * (z["rayon"] * self.z + bord) - d) / bord, 0, 1).astype(np.float32)
            trait = np.clip(1.15 - np.abs(cv2.GaussianBlur(m, (0, 0), 1.6) - 0.5) * 2.7, 0, 1)
            lueur = cv2.resize(cv2.GaussianBlur(cv2.resize(trait, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), 5), (W, H))
            souffle = 0.85 + 0.15 * math.sin((t - z["t"]) * 1.7)
            rouge = np.array(ROUGE, np.float32)
            out = out * (1 - 0.5 * m[..., None]) + rouge * 0.5 * m[..., None]
            out = out + rouge * (lueur * 0.9 * souffle)[..., None]
            out = out * (1 - trait[..., None]) + np.array((236, 74, 68), np.float32) * trait[..., None]

        for p, spr in self.names:
            paste(out, spr, *(p * self.z + self.o), min(1.0, (t - self.t0) / 0.8))
        if self.route and t >= self.route[1]:
            pts, ta, tb, croix = self.route
            v = min(1.0, (t - ta) / max(0.1, tb - ta)); n = v * (len(pts) - 1); i = int(n)
            tete = pts[i] if i + 1 >= len(pts) else pts[i] + (pts[i + 1] - pts[i]) * (n - i)
            ligne = self._px(np.vstack([pts[:i + 1], tete]))
            c = np.zeros((H, W), np.uint8); cv2.polylines(c, [ligne], False, 255, int(6 * self.k), cv2.LINE_AA, SHIFT)
            g = cv2.GaussianBlur(c, (0, 0), 9).astype(np.float32)[..., None] / 255
            c = c.astype(np.float32)[..., None] / 255
            out = out * (1 - 0.5 * g); out = out * (1 - c) + np.array(BLANC, np.float32) * c
            q = tuple(int(e) for e in tete * self.z + self.o)
            if croix and v >= 1:
                e = int(26 * self.k * min(1.0, (t - tb) / 0.2))
                for d in (1, -1):
                    cv2.line(out, (q[0] - e, q[1] - d * e), (q[0] + e, q[1] + d * e), (236, 74, 68), 9, cv2.LINE_AA)
            else:
                cv2.circle(out, q, int(11 * self.k), BLANC, -1, cv2.LINE_AA)
        for p, ta, spr in self.pins:
            if t < ta:
                continue
            v = _ease((t - ta) / 0.4); px, py = p * self.z + self.o; q = (int(px), int(py))
            onde = ((t - ta) % 2.2) / 2.2                       # onde qui s'écarte du point
            calque = out.copy(); cv2.circle(calque, q, int((14 + 46 * onde) * self.k), (236, 74, 68), 3, cv2.LINE_AA)
            out = out + (calque - out) * (0.8 * (1 - onde))
            cv2.circle(out, q, max(1, int(15 * self.k * v)), BLANC, -1, cv2.LINE_AA)
            cv2.circle(out, q, max(1, int(10 * self.k * v)), ROUGE, -1, cv2.LINE_AA)
            if spr is not None:
                lx = px + spr.shape[1] / 2 + 6 if px + spr.shape[1] + 20 < W else px - spr.shape[1] / 2 - 6
                paste(out, spr, lx, py - 4, v)
        for z in self.zones:
            if z["label"] is not None and t >= z["t"] + 1.2:
                c = z["c"] * self.z + self.o; w = z["label"].shape[1] / 2
                paste(out, z["label"], min(max(c[0], w + 20), W - w - 20), c[1], _ease((t - z["t"] - 1.2) / 0.6))
        return out.astype(np.float32)
