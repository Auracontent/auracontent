"""Bannière YouTube d'« Avant les Frontières » (charte validée le 16/12/2026, docs/frontieres.md « Positionnement »).

    uv run python scripts/frontieres_banniere.py      # -> assets/frontieres/images/avant_les_frontieres_banniere.png

Idée : l'Afrique d'un seul tenant, dessinée comme une carte ancienne ; les frontières actuelles (pointillé indigo)
n'apparaissent que progressivement, d'ouest en est : à gauche, le continent d'avant le découpage ; à droite, celui
d'aujourd'hui. Le nom en Fraunces, la devise en Archivo étroite, la promesse en IBM Plex Mono.

Zones YouTube (2560 x 1440) : télévision = tout ; ordinateur = bande centrale 2560 x 423 ; mobile et zone sûre =
1546 x 423 au centre. Tout le texte tient dans la zone sûre.
Contours : assets/frontieres/afrique.json (côtes) et assets/frontieres/frontieres_actuelles.json (frontières
intérieures), Natural Earth 1:50m, domaine public ; la Somalie y est d'un seul tenant (frontière reconnue par l'ONU).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "assets" / "frontieres" / "fonts"
OUT = ROOT / "assets" / "frontieres" / "images" / "avant_les_frontieres_banniere.png"
COAST = json.loads((ROOT / "assets" / "frontieres" / "afrique.json").read_text())
BORDERS = json.loads((ROOT / "assets" / "frontieres" / "frontieres_actuelles.json").read_text())

ENCRE = (21, 17, 14)
PARCHEMIN = (237, 227, 207)
LATERITE = (180, 67, 42)
INDIGO_CLAIR = (112, 131, 180)      # l'indigo de la charte (#2A3A5E), éclairci pour se lire sur l'encre
TERRE = (33, 26, 21)

W, H = 2560, 1440
S = 2                                 # dessin à 2x puis réduction : traits nets
SAFE = (507, 508, 2053, 931)          # zone sûre (mobile)


def fraunces(size: int, weight: int = 800) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONTS / "Fraunces-Variable.ttf"), size)
    f.set_variation_by_axes([144, weight, 0, 0])               # opsz, wght, SOFT, WONK
    return f


def archivo(size: int, weight: int = 800, width: int = 75) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONTS / "Archivo-Variable.ttf"), size)
    f.set_variation_by_axes([weight, width])
    return f


def mono(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / "IBMPlexMono-Medium.ttf"), size)


def tracked(d: ImageDraw.ImageDraw, x: float, y: float, text: str, f, fill, track: float) -> float:
    for ch in text:
        d.text((x, y), ch, font=f, fill=fill)
        x += f.getlength(ch) + track
    return x


def projector(cx: float, cy: float, height: float):
    """Projection équirectangulaire corrigée (cos 0°) : l'Afrique centrée en (cx, cy), haute de `height` px."""
    lat0, lat1 = -35.0, 37.6
    k = height / (lat1 - lat0)
    lon_c, lat_c = 17.0, (lat0 + lat1) / 2
    return lambda lon, lat: (cx + (lon - lon_c) * k, cy - (lat - lat_c) * k)


def dashed(d: ImageDraw.ImageDraw, pts, color, width: int, dash: float, gap: float, alpha_at) -> None:
    """Polyligne en pointillé ; l'opacité de chaque tiret dépend de sa position (alpha_at(x))."""
    carry = 0.0
    on = True
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        seg = float(np.hypot(x1 - x0, y1 - y0))
        t = 0.0
        while t < seg:
            step = min((dash if on else gap) - carry, seg - t)
            if on:
                a, b = t / seg, (t + step) / seg
                xa, ya = x0 + (x1 - x0) * a, y0 + (y1 - y0) * a
                xb, yb = x0 + (x1 - x0) * b, y0 + (y1 - y0) * b
                al = alpha_at((xa + xb) / 2 / S)
                if al > 0:
                    d.line([(xa, ya), (xb, yb)], fill=color + (int(255 * al),), width=width)
            t += step
            carry += step
            if carry >= (dash if on else gap) - 1e-6:
                carry, on = 0.0, not on


def build() -> Image.Image:
    img = Image.new("RGB", (W * S, H * S), ENCRE)
    proj = projector(1930 * S, 720 * S, 1000 * S)

    # lumière chaude, très douce, derrière le continent (aucun halo visible : un simple éclaircissement de l'encre)
    yy, xx = np.mgrid[0:H, 0:W]
    glow = np.exp(-(((xx - 1880) / 900.0) ** 2 + ((yy - 720) / 650.0) ** 2))
    base = np.array(ENCRE, float)[None, None, :] + glow[..., None] * np.array([16, 11, 6], float)[None, None, :]
    img = Image.fromarray(base.clip(0, 255).astype(np.uint8)).resize((W * S, H * S), Image.BICUBIC)

    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    # graticule de carte ancienne (tous les 10°), presque invisible
    for lon in range(-30, 70, 10):
        d.line([proj(lon, -60), proj(lon, 70)], fill=PARCHEMIN + (14,), width=2 * S // 2)
    for lat in range(-50, 70, 10):
        d.line([proj(-60, lat), proj(90, lat)], fill=PARCHEMIN + (14,), width=2 * S // 2)

    # la terre, d'un seul tenant
    for part in COAST:
        d.polygon([proj(x, y) for x, y in part], fill=TERRE + (255,))

    # frontières actuelles : absentes à l'ouest, de plus en plus nettes vers l'est
    def ramp(x: float) -> float:
        return float(np.clip((x - 1560) / (2180 - 1560), 0, 1)) * 0.85
    for line in BORDERS:
        dashed(d, [proj(x, y) for x, y in line], INDIGO_CLAIR, 3 * S, 9 * S, 7 * S, ramp)

    # les côtes, en parchemin, par-dessus
    for part in COAST:
        pts = [proj(x, y) for x, y in part]
        d.line(pts + pts[:1], fill=PARCHEMIN + (150,), width=3 * S, joint="curve")

    img = Image.alpha_composite(img.convert("RGBA"), layer)

    # textes : un bloc compact, centré verticalement dans la zone sûre, avec de la marge (rien ne touche les bords)
    t = Image.new("RGBA", img.size, (0, 0, 0, 0))
    td = ImageDraw.Draw(t)
    x0 = 640 * S
    kick, ft, tag, prom = mono(20 * S), fraunces(78 * S), archivo(30 * S), mono(18 * S)
    asc = -ft.getbbox("H", anchor="ls")[1]
    block = 20 * S + 34 * S + asc + 26 * S + 4 * S + 24 * S + 30 * S + 22 * S + 18 * S
    y = (SAFE[1] + SAFE[3]) / 2 * S - block / 2
    tracked(td, x0, y, "HISTOIRE DE L'AFRIQUE", kick, PARCHEMIN + (175,), 6 * S)
    y += 20 * S + 34 * S + asc
    td.text((x0 - 4 * S, y), "Avant les Frontières", font=ft, fill=PARCHEMIN + (255,), anchor="ls")
    y += 26 * S
    td.rectangle([x0, y, x0 + 80 * S, y + 4 * S], fill=LATERITE + (255,))
    y += 4 * S + 24 * S
    tracked(td, x0, y, "UN ROI, UN OBJET, UN ROYAUME", tag, PARCHEMIN + (255,), 3 * S)
    y += 30 * S + 22 * S
    tracked(td, x0, y, "Un documentaire chaque dimanche", prom, PARCHEMIN + (150,), 1 * S)
    img = Image.alpha_composite(img, t).convert("RGB").resize((W, H), Image.LANCZOS)

    # grain de film fin
    rng = np.random.default_rng(16)
    a = np.asarray(img).astype(np.int16) + rng.normal(0, 3.2, (H, W, 1)).astype(np.int16)
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


def preview(img: Image.Image, path: Path) -> None:
    """Planche de contrôle : télévision, ordinateur (bande 2560 x 423), mobile (1546 x 423)."""
    tv = img.resize((1280, 720), Image.LANCZOS)
    desk = img.crop((0, 508, 2560, 931)).resize((1280, 212), Image.LANCZOS)
    mob = img.crop(SAFE).resize((773, 212), Image.LANCZOS)
    sheet = Image.new("RGB", (1280, 720 + 212 + 212 + 60), (245, 245, 245))
    sheet.paste(tv, (0, 0)); sheet.paste(desk, (0, 740)); sheet.paste(mob, (0, 972))
    d = ImageDraw.Draw(sheet)
    d.rectangle([SAFE[0] / 2, SAFE[1] / 2, SAFE[2] / 2, SAFE[3] / 2], outline=(220, 60, 60), width=2)
    sheet.save(path, quality=90)


if __name__ == "__main__":
    im = build()
    im.save(OUT, optimize=False)
    print(OUT, im.size, f"{OUT.stat().st_size / 1e6:.2f} Mo")
    preview(im, Path("/tmp/banniere_controle.jpg"))
