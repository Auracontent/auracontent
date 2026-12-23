"""Miniature des Shorts de « C'est arrivé ici » (23/12/2026, sur le modèle validé par le créateur) : le personnage en
buste (tête et épaules) en haut, une phrase-choc de 3 lignes dessous en grosses capitales penchées, un seul mot en
jaune, le logo « ICI » en haut à droite ; ni sous-titre ni bandeau.

plan.json :
    "miniature": {"texte": ["IL A FAIT", "*RASER* LA", "PRISON DU ROI"],   # *mot* = en jaune (un seul)
                  "image": "<clé de images>",                              # portrait en buste, pas un gros plan
                  "cadre": [0.5, 0.35, 1.0]}                               # centre x, centre y (fractions), zoom (facultatif)
Sans "miniature" : l'accroche (`hook`, dernière ligne en jaune) sur l'image du premier plan.
Tout reste dans la bande que YouTube garde pour la grille des Shorts (y 240 à 1680).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .frames import MONT, YEL, font

W, H = 1080, 1920
BAND = (240, 1680)          # zone visible dans la grille des Shorts
PORTRAIT_H = 0.50           # le portrait occupe la moitié haute de la bande, puis se fond dans le noir
TEXT_TOP = 1010
SLANT = 0.16                # italique : cisaillement de chaque ligne autour de son centre
LOGO = Path(__file__).resolve().parents[3] / "assets" / "mystery" / "images" / "cest-arrive-ici_profil.png"


def spec(plan: dict) -> tuple[list[str], str | None, list[float]]:
    m = plan.get("miniature") or {}
    lines = [str(x) for x in (m.get("texte") or [])][:3]
    if not lines:                                     # repli : l'accroche, la dernière ligne en jaune
        hook = [str(x) for x in (plan.get("hook") or [])][:3] or [str(plan.get("title", ""))[:24]]
        lines = hook[:-1] + [f"*{hook[-1]}*"] if len(hook) > 1 else hook
    key = m.get("image") or next((s.get("image") for s in plan.get("shots", []) if s.get("image")), None)
    cadre = list(m.get("cadre") or [0.5, 0.33, 1.0]) + [1.0] * 3
    return [x.upper() for x in lines], key, [float(c) for c in cadre[:3]]


def _portrait(img: Image.Image, cx: float, cy: float, zoom: float, w: int, h: int) -> Image.Image:
    """Recadre l'archive au format w x h autour de (cx, cy) ; zoom 1 = la plus grande zone possible."""
    iw, ih = img.size
    ratio = w / h
    cw = min(iw, ih * ratio) / max(zoom, 1.0); ch = cw / ratio
    x0 = min(max(cx * iw - cw / 2, 0), iw - cw); y0 = min(max(cy * ih - ch / 2, 0), ih - ch)
    return img.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((w, h), Image.LANCZOS)


def _text(lines: list[str]) -> tuple[Image.Image, Image.Image]:
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); y = TEXT_TOP
    for ln in lines:
        parts = [(p, i % 2 == 1) for i, p in enumerate(re.split(r"\*", ln)) if p]
        plain = "".join(p for p, _ in parts)
        size = 230
        while font(MONT, size, "Black").getlength(plain) > W - 120 and size > 70:
            size -= 6
        f = font(MONT, size, "Black"); x = (W - f.getlength(plain)) / 2
        L = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
        for p, yellow in parts:
            d.text((x, y), p, font=f, fill=(YEL if yellow else (255, 255, 255)) + (255,), stroke_width=10,
                   stroke_fill=(0, 0, 0, 255))
            x += f.getlength(p)
        yc = y + size * 0.55
        layer.alpha_composite(L.transform(L.size, Image.AFFINE, (1, SLANT, -SLANT * yc, 0, 1, 0), resample=Image.BICUBIC))
        y += size
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh.putalpha(layer.split()[3].filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v * 0.7)))
    return sh, layer


def build(episode: Path, out: Path | None = None) -> Path | None:
    """Fabrique out/cover.jpg ; None si l'image manque (l'appelant reprend alors l'image de la vidéo)."""
    plan = json.loads((episode / "plan.json").read_text(encoding="utf-8"))
    lines, key, (cx, cy, zoom) = spec(plan)
    src = next(iter(sorted((episode / "img").glob(f"{key}.*"))), None) if key else None
    if src is None or not lines:
        return None
    img = Image.open(src).convert("RGB")
    ph_h = int((BAND[1] - BAND[0]) * PORTRAIT_H) + 260
    por = _portrait(img, cx, cy, zoom, W, ph_h).filter(ImageFilter.UnsharpMask(2, 60, 2))
    canvas = np.zeros((H, W, 3), np.float32) + np.array([12, 10, 8], np.float32)
    top = BAND[0] - 120
    m = np.clip((ph_h - 1 - np.arange(ph_h)) / (ph_h * 0.30), 0, 1)[:, None, None]   # le bas du portrait se fond
    canvas[top:top + ph_h] = np.asarray(por, np.float32) * m + canvas[top:top + ph_h] * (1 - m)
    canvas[:top] *= 0.0
    im = Image.fromarray(np.clip(canvas, 0, 255).astype(np.uint8)).convert("RGBA")
    sh, layer = _text(lines)
    im.alpha_composite(sh, (0, 10)); im.alpha_composite(layer)
    if LOGO.exists():
        n = 150
        lg = Image.open(LOGO).convert("RGBA").resize((n, n), Image.LANCZOS)
        mask = Image.new("L", (n, n), 0); ImageDraw.Draw(mask).rounded_rectangle([0, 0, n - 1, n - 1], 28, fill=255)
        lg.putalpha(mask); im.alpha_composite(lg, (W - n - 50, BAND[0] + 30))
    out = out or episode / "out" / "cover.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(out, quality=90)
    return out
