"""Bannière YouTube d'« Avant les Frontières » (charte validée le 16/12/2026, docs/frontieres.md « Positionnement »).

    uv run python scripts/frontieres_banniere.py      # -> assets/frontieres/images/avant_les_frontieres_banniere.png

Idée : une petite carte de l'Afrique d'un seul tenant où les frontières actuelles (pointillé clair sur l'Afrique rouge du logo) n'apparaissent
que progressivement, d'ouest en est ; à côté, le nom en Fraunces, la devise en Archivo étroite, la promesse en IBM Plex
Mono. Composition centrée et compacte, fond uni (16/12/2026 : la version avec une grande carte s'affichait mal dans
l'éditeur de bannière de YouTube).

Zones YouTube (2560 x 1440) : télévision = tout ; ordinateur = bande centrale 2560 x 423 ; mobile et zone sûre =
1546 x 423 au centre. Tout le texte tient dans la zone sûre.
Contours : assets/frontieres/afrique.json (côtes) et assets/frontieres/frontieres_actuelles.json (frontières
intérieures), Natural Earth 1:50m, domaine public ; la Somalie y est d'un seul tenant (frontière reconnue par l'ONU).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "assets" / "frontieres" / "fonts"
OUT = ROOT / "assets" / "frontieres" / "images" / "avant_les_frontieres_banniere.png"
COAST = json.loads((ROOT / "assets" / "frontieres" / "afrique.json").read_text())
BORDERS = json.loads((ROOT / "assets" / "frontieres" / "frontieres_actuelles.json").read_text())

ENCRE = (21, 17, 14)
PARCHEMIN = (237, 227, 207)
ROUGE = (200, 38, 38)                # le rouge du logo (#C82626), gardé par le créateur le 16/12/2026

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
    """Composition centrée et compacte (comme l'ancienne bannière, qui s'affichait bien dans l'éditeur de YouTube) :
    à gauche la carte de l'Afrique où les frontières apparaissent d'ouest en est, à droite le nom et la devise ;
    le tout au centre de l'image, dans la zone visible sur tous les appareils."""
    img = Image.new("RGBA", (W * S, H * S), ENCRE + (255,))
    map_h = 340
    lat0, lat1, lon0, lon1 = -35.0, 37.6, -17.6, 51.5
    map_w = map_h * (lon1 - lon0) / (lat1 - lat0)
    title = fraunces(84 * S)
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    text_w = probe.textlength("Avant les Frontières", font=title) / S
    gap = 70
    x_map = W / 2 - (map_w + gap + text_w) / 2
    x_txt = x_map + map_w + gap
    cy = (SAFE[1] + SAFE[3]) / 2
    proj = projector((x_map + map_w / 2) * S, cy * S, map_h * S)

    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for part in COAST:
        d.polygon([proj(x, y) for x, y in part], fill=ROUGE + (255,))
    x_a, x_b = x_map + 0.30 * map_w, x_map + 0.85 * map_w

    def ramp(x: float) -> float:
        return float(np.clip((x - x_a) / (x_b - x_a), 0, 1)) * 0.9
    img = Image.alpha_composite(img, layer)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))         # traits sur un calque à part : un tiret presque
    d = ImageDraw.Draw(layer)                                    # transparent ne perce pas le rouge
    for line in BORDERS:
        dashed(d, [proj(x, y) for x, y in line], PARCHEMIN, 2 * S, 5 * S, 4 * S, ramp)
    for part in COAST:
        pts = [proj(x, y) for x, y in part]
        d.line(pts + pts[:1], fill=PARCHEMIN + (210,), width=2 * S, joint="curve")
    img = Image.alpha_composite(img, layer)

    t = Image.new("RGBA", img.size, (0, 0, 0, 0))
    td = ImageDraw.Draw(t)
    x0 = x_txt * S
    kick, tag, prom = mono(20 * S), archivo(30 * S), mono(18 * S)
    asc = -title.getbbox("H", anchor="ls")[1]
    block = 20 * S + 34 * S + asc + 26 * S + 4 * S + 24 * S + 30 * S + 22 * S + 18 * S
    y = cy * S - block / 2
    tracked(td, x0, y, "HISTOIRE DE L'AFRIQUE", kick, PARCHEMIN + (175,), 6 * S)
    y += 20 * S + 34 * S + asc
    td.text((x0 - 4 * S, y), "Avant les Frontières", font=title, fill=PARCHEMIN + (255,), anchor="ls")
    y += 26 * S
    td.rectangle([x0, y, x0 + 80 * S, y + 4 * S], fill=ROUGE + (255,))
    y += 4 * S + 24 * S
    tracked(td, x0, y, "UN ROI, UN OBJET, UN ROYAUME", tag, PARCHEMIN + (255,), 3 * S)
    y += 30 * S + 22 * S
    tracked(td, x0, y, "Un documentaire chaque dimanche", prom, PARCHEMIN + (150,), 1 * S)
    img = Image.alpha_composite(img, t).convert("RGB").resize((W, H), Image.LANCZOS)

    rng = np.random.default_rng(16)                          # grain de film fin
    a = np.asarray(img).astype(np.int16) + rng.normal(0, 2.5, (H, W, 1)).astype(np.int16)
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
