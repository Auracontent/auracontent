"""Rendu image par image d'un documentaire (1920x1080, 30 i/s) : archives en relief, noms et chiffres en or,
cartons de chapitre, signature de la chaîne.

Identité Le Fric en Clair : or #E0A526 (noms, chiffres, filets), turquoise #0E9F8E (série), encre #1A1A1A, papier #F7F3EA,
le bonhomme du logo en signature. Une archive en largeur remplit l'écran (caméra + relief) ; une archive en hauteur
(portrait) est posée comme un tirage sur un fond flou de la même image.
"""
from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from config.settings import ASSETS_DIR

from auracontent.archive import depth

from .plan import CROSSFADE, FPS, H, W, Shot, Timeline

FONTS = ASSETS_DIR / "finance" / "fonts"
ANTON, POPPINS = FONTS / "Anton-Regular.ttf", FONTS / "Poppins-Bold.ttf"
MASCOT = ASSETS_DIR / "finance" / "images" / "mascotte_content.png"
GOLD, TURQ, INK, PAPER, WHITE = (224, 165, 38), (14, 159, 142), (26, 26, 26), (247, 243, 234), (255, 255, 255)
DEPTH_SCALE = W / 1080          # depth.motion est réglé pour 1080 px de large
FILL_ASPECT = 1.25              # au-dessus : l'archive remplit l'écran ; en dessous : tirage sur fond flou
DEFAULT_CAM = [[0, 0.5, 0.5, 1.0], [1, 0.5, 0.47, 0.86]]   # lente avancée vers le centre


@lru_cache(maxsize=32)
def font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size)


def ease(x: float) -> float:
    x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)


def keyed(keys, u: float) -> list[float]:
    keys = [list(k) for k in keys]
    if len(keys) == 1:
        return keys[0][1:]
    for (f0, *a), (f1, *b) in zip(keys, keys[1:]):
        if u <= f1:
            v = ease((u - f0) / max(1e-6, f1 - f0)); return [p + (q - p) * v for p, q in zip(a, b)]
    return keys[-1][1:]


def paste(fr: np.ndarray, spr: np.ndarray, x0: int, y0: int, alpha: float = 1.0) -> None:
    """Colle un sprite RGBA (uint8) à la position (x0, y0), coin haut-gauche."""
    if alpha <= 0:
        return
    h, w = spr.shape[:2]
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(fr.shape[1], x0 + w), min(fr.shape[0], y0 + h)
    if xa >= xb or ya >= yb:
        return
    s = spr[ya - y0:yb - y0, xa - x0:xb - x0].astype(np.float32); a = s[..., 3:4] / 255 * alpha
    fr[ya:yb, xa:xb] = fr[ya:yb, xa:xb] * (1 - a) + s[..., :3] * a


def text_sprite(text: str, size: int, color=GOLD, path: Path = ANTON, stroke: int = 0, spacing: int = 0) -> np.ndarray:
    f = font(path, size)
    chars = list(text) if spacing else [text]
    widths = [f.getbbox(c)[2] - f.getbbox(c)[0] for c in chars] if spacing else [f.getbbox(text)[2] - f.getbbox(text)[0]]
    w = sum(widths) + spacing * (len(chars) - 1) + 4 * stroke + 20
    asc, desc = f.getmetrics(); h = asc + desc + 4 * stroke + 20
    im = Image.new("RGBA", (int(w), int(h)), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    x = 10 + 2 * stroke
    for c, cw in zip(chars, widths):
        d.text((x, 10 + 2 * stroke), c, font=f, fill=color + (255,), stroke_width=stroke, stroke_fill=INK + (255,))
        x += cw + spacing
    return np.asarray(im)


def shadow(spr: np.ndarray, blur: int = 14, offset: int = 10, opacity: float = 0.55) -> np.ndarray:
    """Ajoute une ombre portée douce sous un sprite RGBA."""
    pad = blur * 2 + offset
    h, w = spr.shape[:2]
    out = np.zeros((h + 2 * pad, w + 2 * pad, 4), np.float32)
    a = np.zeros((h + 2 * pad, w + 2 * pad), np.float32)
    a[pad + offset:pad + offset + h, pad + offset:pad + offset + w] = spr[..., 3] / 255 * opacity
    a = cv2.GaussianBlur(a, (0, 0), blur)
    out[..., 3] = a * 255
    s = spr.astype(np.float32); sa = s[..., 3:4] / 255
    reg = out[pad:pad + h, pad:pad + w]
    reg[..., :3] = s[..., :3] * sa + reg[..., :3] * (1 - sa)
    reg[..., 3] = np.maximum(reg[..., 3], s[..., 3])
    return out.clip(0, 255).astype(np.uint8)


class Renderer:
    def __init__(self, episode: Path, tl: Timeline):
        self.ep, self.tl, self.plan = episode, tl, tl.plan
        self.images: dict[str, np.ndarray] = {}
        self.depths: dict[str, np.ndarray | None] = {}
        self.backs: dict[str, np.ndarray] = {}
        self.prints: dict[str, np.ndarray] = {}
        for s in tl.shots:
            if s.kind == "image" and not (episode / "img" / f"{s.image}.jpg").exists():
                raise ValueError(f"plan.json : image « {s.image} » absente de img/ (lancer fetch)")
        rng = np.random.default_rng(7)
        yy, xx = np.mgrid[0:H, 0:W]
        r = ((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2
        self.vig = (1 - 0.32 * r ** 1.3).clip(0.55, 1)[..., None].astype(np.float32)
        self.grain = [cv2.GaussianBlur(rng.normal(0, 6, (H, W)).astype(np.float32), (0, 0), 0.8)[..., None] for _ in range(4)]
        self.labels: dict[int, np.ndarray] = {}
        self.bigs: dict[int, np.ndarray] = {}
        self.wm = self._watermark()
        self.cards: dict[tuple, np.ndarray] = {}

    # ---------- archives ----------
    def img(self, key: str) -> np.ndarray:
        if key not in self.images:
            a = cv2.imread(str(self.ep / "img" / f"{key}.jpg"), cv2.IMREAD_COLOR)[..., ::-1].astype(np.float32)
            g = a.mean(axis=2, keepdims=True)
            a = 0.5 * a + 0.5 * np.concatenate([g * 1.07, g * 1.0, g * 0.88], axis=2)   # archive réchauffée
            a = (a - a.mean()) * 1.12 + a.mean()
            self.images[key] = np.clip(a, 0, 255).astype(np.uint8)
        return self.images[key]

    def depth_of(self, key: str) -> np.ndarray | None:
        if key not in self.depths:
            d = depth.load(self.ep / "img" / f"{key}.jpg")
            a = self.img(key)
            self.depths[key] = None if d is None else cv2.resize(d.astype(np.float32), (a.shape[1], a.shape[0]))
        return self.depths[key]

    def is_fill(self, key: str) -> bool:
        a = self.img(key); return a.shape[1] / a.shape[0] >= FILL_ASPECT

    def fill(self, s: Shot, u: float) -> np.ndarray:
        a = self.img(s.image); ih, iw = a.shape[:2]
        cx, cy, h = keyed(s.cam or DEFAULT_CAM, u)
        ch = min(h * ih, iw * H / W); cw = ch * W / H
        x0 = min(max(cx * iw - cw / 2, 0), iw - cw); y0 = min(max(cy * ih - ch / 2, 0), ih - ch)
        sc = W / cw
        M = np.float32([[sc, 0, -x0 * sc], [0, sc, -y0 * sc]])
        fr = cv2.warpAffine(a, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        d = self.depth_of(s.image) if s.depth > 0 else None
        if d is not None:
            dm = cv2.warpAffine(d, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            dx, dy, dz = depth.motion(u, s.depth * DEPTH_SCALE)
            fr = depth.warp(fr, dm, dx, dy, dz / DEPTH_SCALE)
        return fr

    def back(self, key: str) -> np.ndarray:
        if key not in self.backs:
            a = self.img(key); ih, iw = a.shape[:2]
            sc = max(W / iw, H / ih) * 1.15
            b = cv2.resize(a, (int(iw * sc), int(ih * sc)))
            y0, x0 = (b.shape[0] - H) // 2, (b.shape[1] - W) // 2
            b = cv2.GaussianBlur(b[y0:y0 + H, x0:x0 + W].astype(np.float32), (0, 0), 28) * 0.42
            self.backs[key] = b
        return self.backs[key]

    def print_of(self, key: str) -> np.ndarray:
        """Tirage : l'archive avec un bord papier, un filet or et une ombre portée."""
        if key not in self.prints:
            a = self.img(key); ih, iw = a.shape[:2]
            th = int(H * 0.80); tw = int(iw * th / ih)
            if tw > W * 0.62:
                tw = int(W * 0.62); th = int(ih * tw / iw)
            im = cv2.resize(a, (tw, th), interpolation=cv2.INTER_AREA)
            b = 14
            card = np.zeros((th + 2 * b, tw + 2 * b, 4), np.uint8); card[..., :3] = PAPER; card[..., 3] = 255
            card[b:b + th, b:b + tw, :3] = im
            cv2.rectangle(card, (b - 4, b - 4), (b + tw + 3, b + th + 3), GOLD + (255,), 2)
            self.prints[key] = shadow(card)
        return self.prints[key]

    def fit(self, s: Shot, u: float) -> np.ndarray:
        fr = self.back(s.image).copy()
        spr = self.print_of(s.image)
        cx, cy, h = keyed(s.cam or [[0, 0.62, 0.5, 1.0], [1, 0.62, 0.5, 1.05]], u)
        k = h if h > 0.5 else 1.0                       # h sert d'échelle du tirage (1.0 = 80 % de la hauteur)
        if abs(k - 1.0) > 1e-3:
            spr = cv2.resize(spr, (int(spr.shape[1] * k), int(spr.shape[0] * k)), interpolation=cv2.INTER_LINEAR)
        paste(fr, spr, int(cx * W - spr.shape[1] / 2), int(cy * H - spr.shape[0] / 2))
        return fr

    def shot_frame(self, s: Shot, t: float) -> np.ndarray:
        u = (t - s.t0) / max(1e-6, s.t1 - s.t0)
        if s.kind in ("title", "chapter"):
            return self.card(s, t)
        if s.kind == "end":
            key = self.plan.get("end_image") or self.tl.lines[0].get("image")
            e = Shot(s.t0, s.t1, "image", image=key, cam=self.plan.get("end_cam"), depth=0.4)
            return (self.fill(e, u) if self.is_fill(key) else self.fit(e, u)).astype(np.float32)
        return (self.fill(s, u) if self.is_fill(s.image) else self.fit(s, u)).astype(np.float32)

    # ---------- cartons ----------
    def card(self, s: Shot, t: float) -> np.ndarray:
        if s.kind == "title":
            key = ("title",)
            if key not in self.cards:
                fr = np.zeros((H, W, 3), np.float32) + np.array(INK, np.float32)
                ser = text_sprite(self.plan.get("series", "LES TITANS DU FRIC").upper(), 46, TURQ, POPPINS, spacing=6)
                ttl = text_sprite(self.plan.get("title", "").upper(), 150, GOLD)
                if ttl.shape[1] > W - 160:
                    ttl = cv2.resize(ttl, (W - 160, int(ttl.shape[0] * (W - 160) / ttl.shape[1])))
                paste(fr, ser, (W - ser.shape[1]) // 2, int(H * 0.30))
                paste(fr, ttl, (W - ttl.shape[1]) // 2, int(H * 0.40))
                self.cards[key] = fr
            fr = self.cards[key].copy()
        else:
            key = ("chapter", s.chapter)
            if key not in self.cards:
                first = next((ln.get("image") for ln in self.tl.lines if ln["chapter"] == s.chapter and ln.get("image")), None)
                fr = (self.back(first) * 0.8) if first else np.zeros((H, W, 3), np.float32) + np.array(INK, np.float32)
                num = text_sprite(f"CHAPITRE {s.chapter}", 44, GOLD, POPPINS, spacing=8)
                ttl = text_sprite(self.plan["chapters"][s.chapter]["title"].upper(), 130, WHITE, stroke=3)
                if ttl.shape[1] > W - 160:
                    ttl = cv2.resize(ttl, (W - 160, int(ttl.shape[0] * (W - 160) / ttl.shape[1])))
                paste(fr, num, (W - num.shape[1]) // 2, int(H * 0.33))
                paste(fr, ttl, (W - ttl.shape[1]) // 2, int(H * 0.42))
                self.cards[key] = fr
            fr = self.cards[key].copy()
        v = ease((t - s.t0) / 0.6)                       # le filet or se déroule sous le titre
        y = int(H * (0.66 if s.kind == "title" else 0.62)); half = int(260 * v)
        cv2.rectangle(fr, (W // 2 - half, y), (W // 2 + half, y + 5), GOLD, -1)
        return fr

    # ---------- textes ----------
    def label(self, i: int) -> np.ndarray:
        if i not in self.labels:
            self.labels[i] = shadow(text_sprite(self.tl.lines[i]["label"].upper(), 76, GOLD, stroke=2), blur=10, offset=4)
        return self.labels[i]

    def big(self, i: int) -> np.ndarray:
        if i not in self.bigs:
            self.bigs[i] = shadow(text_sprite(self.tl.lines[i]["big"].upper(), 200, GOLD, stroke=5), blur=16, offset=8)
        return self.bigs[i]

    def overlays(self, fr: np.ndarray, t: float) -> None:
        for i, ln in enumerate(self.tl.lines):
            if ln.get("label") and ln["t0"] + 0.1 <= t <= ln["t1"] + 0.4:
                spr = self.label(i)
                a = min(ease((t - ln["t0"] - 0.1) / 0.35), ease((ln["t1"] + 0.4 - t) / 0.3))
                slide = int(40 * (1 - ease((t - ln["t0"] - 0.1) / 0.4)))
                paste(fr, spr, 90 - slide, H - 250, a)
                bar = int(min(spr.shape[1] - 60, 520) * ease((t - ln["t0"] - 0.2) / 0.5))
                if bar > 0:
                    fr[H - 112:H - 106, 110:110 + bar] = fr[H - 112:H - 106, 110:110 + bar] * (1 - a) + np.array(GOLD) * a
            if ln.get("big") and ln["t0"] <= t <= ln["t1"] + 0.3:
                spr = self.big(i)
                k = ease((t - ln["t0"]) / 0.3); pop = 0.85 + 0.15 * k + 0.05 * math.sin(math.pi * min(1, (t - ln["t0"]) / 0.3))
                a = min(k, ease((ln["t1"] + 0.3 - t) / 0.3))
                s = cv2.resize(spr, (max(1, int(spr.shape[1] * pop)), max(1, int(spr.shape[0] * pop))))
                paste(fr, s, (W - s.shape[1]) // 2, (H - s.shape[0]) // 2 - 40, a)

    def _watermark(self) -> np.ndarray | None:
        name = text_sprite("LE FRIC EN CLAIR", 30, WHITE, POPPINS, stroke=0, spacing=2)
        if not MASCOT.exists():
            return name
        m = Image.open(MASCOT).convert("RGBA"); h = 74; m = m.resize((int(m.width * h / m.height), h))
        mm = np.asarray(m)
        out = np.zeros((max(h, name.shape[0]), mm.shape[1] + name.shape[1] + 6, 4), np.uint8)
        out[(out.shape[0] - name.shape[0]) // 2:(out.shape[0] - name.shape[0]) // 2 + name.shape[0], :name.shape[1]] = name
        out[(out.shape[0] - h) // 2:(out.shape[0] - h) // 2 + h, name.shape[1] + 6:] = mm
        return out

    # ---------- image ----------
    def shot_at(self, t: float) -> int:
        for i, s in enumerate(self.tl.shots):
            if s.t0 <= t < s.t1:
                return i
        return len(self.tl.shots) - 1

    def frame(self, fi: int) -> np.ndarray:
        t = fi / FPS
        i = self.shot_at(t); s = self.tl.shots[i]
        fr = self.shot_frame(s, t)
        if i and t - s.t0 < CROSSFADE:                    # fondu enchaîné avec le plan précédent
            p = self.tl.shots[i - 1]
            v = ease((t - s.t0) / CROSSFADE)
            fr = self.shot_frame(p, min(t, p.t1 - 1e-3)) * (1 - v) + fr * v
        if s.kind not in ("title", "chapter"):
            self.overlays(fr, t)
        fr *= self.vig
        fr += self.grain[fi % len(self.grain)]
        if self.wm is not None and s.kind != "title":
            paste(fr, self.wm, W - self.wm.shape[1] - 36, H - self.wm.shape[0] - 30, 0.82)
        tail = self.tl.dur - t                            # fondu au noir sur la dernière seconde
        if tail < 1.0:
            fr *= max(0.0, tail)
        return np.clip(fr, 0, 255).astype(np.uint8)
