"""Identité de « Avant les Frontières » : logotype, médaillon et déclinaisons PNG.

    uv run python scripts/frontieres_identite.py      # -> assets/frontieres/images/

Style : à plat, comme une identité de studio (aucun dégradé, aucun halo), façon Nota Bene.
- « AVANT LES » petit et très espacé ; « FRONTIÈRES » en Archivo étroite très grasse, dont le O est un médaillon
  rouge : l'Afrique d'un seul tenant, sans aucune frontière (l'élément central, comme celui du logo de Nota Bene).
- le médaillon seul est la photo de profil.
- noir et blanc + une seule couleur, le rouge (rien du jaune de « C'est arrivé ici ») : noir #111111, blanc, rouge
  #C82626. Contour de l'Afrique : assets/frontieres/afrique.json (Natural Earth 1:50m, domaine public, simplifié).
- fichiers : avant_les_frontieres_logo.png (fond sombre, transparent), avant_les_frontieres_logo_clair.png (fond
  clair), avant_les_frontieres_avatar.png (800, le médaillon), avant_les_frontieres_banniere.png (2560 x 1440, zone
  sûre 1546 x 423 au centre), avant_les_frontieres_watermark.png (filigrane des vidéos, contour sombre).
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "frontieres" / "images"
ARCHIVO = ROOT / "assets" / "frontieres" / "fonts" / "Archivo-Variable.ttf"
AFRIQUE = json.loads((ROOT / "assets" / "frontieres" / "afrique.json").read_text())   # [[lon, lat], ...] par terre
BLACK = (17, 17, 17)
WHITE = (255, 255, 255)
RED = (200, 38, 38)
GREY = (170, 170, 170)
NAME = "avant_les_frontieres"


def font(size: int, weight: int, width: int = 100) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(ARCHIVO), size)
    f.set_variation_by_axes([weight, width])                  # axes d'Archivo : graisse, chasse
    return f


def tracked(d: ImageDraw.ImageDraw, x: float, y: float, text: str, f, fill, track: float) -> None:
    for ch in text:
        d.text((x, y), ch, font=f, fill=fill)
        x += f.getlength(ch) + track


def medallion(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, disc: tuple = RED, land: tuple = WHITE) -> None:
    """Le médaillon : un disque, et dedans l'Afrique d'un seul tenant, sans aucune frontière (Madagascar comprise)."""
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=disc)
    xs = [x for part in AFRIQUE for x, _ in part]
    ys = [y for part in AFRIQUE for _, y in part]
    k = 1.46 * r / max(max(xs) - min(xs), max(ys) - min(ys))
    mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    for part in AFRIQUE:
        d.polygon([(cx + (x - mx) * k, cy - (y - my) * k) for x, y in part], fill=land)


def wordmark(scale: float = 1.0, ink: tuple = WHITE, disc: tuple = RED, land: tuple = WHITE,
             outline: bool = False) -> Image.Image:
    """Logotype « AVANT LES / FR◉NTIÈRES » sur fond transparent : le O est le médaillon."""
    S = 4 * scale                                              # dessiné 4x plus grand puis réduit : bords nets
    big, small = font(int(190 * S), 900, 75), font(int(62 * S), 800, 100)
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    _, oy0, _, oy1 = probe.textbbox((0, 0), "O", font=big)
    _, ey0, _, _ = probe.textbbox((0, 0), "È", font=big)
    sx0, sy0, _, sy1 = probe.textbbox((0, 0), "AVANT LES", font=small)
    r = (oy1 - oy0) / 2 * 1.02
    gap, pad = 5 * S, int(30 * S)
    w_fr = big.getlength("FR")
    w = w_fr + 2 * gap + 2 * r + big.getlength("NTIÈRES")
    top_h, gap1 = sy1 - sy0, 30 * S
    W, H = int(w + 2 * pad), int(top_h + gap1 + (oy1 - ey0) + 2 * pad)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    tracked(d, pad - sx0 + 6 * S, pad - sy0, "AVANT LES", small, ink, 14 * S)
    y = pad + top_h + gap1 - ey0                               # le haut de l'accent du È sous « AVANT LES »
    d.text((pad, y), "FR", font=big, fill=ink)
    cx = pad + w_fr + gap + r
    medallion(d, cx, y + (oy0 + oy1) / 2, r, disc, land)
    d.text((cx + r + gap, y), "NTIÈRES", font=big, fill=ink)
    if outline:                                                # lisible sur une archive claire comme sombre
        edge = im.split()[3].filter(ImageFilter.MaxFilter(int(9 * S) | 1)).filter(ImageFilter.GaussianBlur(1.5 * S))
        sh = Image.new("RGBA", im.size, (8, 10, 18, 0))
        sh.putalpha(edge.point(lambda v: int(v * 0.85)))
        sh.alpha_composite(im)
        im = sh
    return im.resize((round(W / 4), round(H / 4)), Image.LANCZOS)


def fit(im: Image.Image, width: int) -> Image.Image:
    return im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)


def paper(w: int, h: int, base: tuple) -> Image.Image:
    """Aplat à grain de papier très léger (pas de dégradé décoratif)."""
    noise = Image.effect_noise((w // 2, h // 2), 18).resize((w, h)).filter(ImageFilter.GaussianBlur(1))
    grain = Image.merge("RGB", [noise.point(lambda v, c=c: max(0, min(255, c + (v - 128) // 10))) for c in base])
    return Image.blend(Image.new("RGB", (w, h), base), grain, 0.55)


def avatar(size: int = 800) -> Image.Image:
    """Photo de profil : le médaillon seul sur fond noir (YouTube rogne en cercle)."""
    S = 4
    im = Image.new("RGB", (size * S, size * S), BLACK)
    medallion(ImageDraw.Draw(im), size * S / 2, size * S / 2, size * S * 0.375)
    return im.resize((size, size), Image.LANCZOS)


def banner(w: int = 2560, h: int = 1440) -> Image.Image:
    """Bannière : logotype + promesse côte à côte, le tout dans la zone sûre de 1546 x 423 au centre."""
    im = paper(w, h, BLACK)
    lg = fit(wordmark(2), 860)
    fs = font(40, 700)
    lines = [("HISTOIRE", RED, " DE L'AFRIQUE"), ("UN ROI, UN OBJET, UN ROYAUME", GREY, "")]
    tag_w = max(fs.getlength(a + b) for a, _, b in lines)
    gap = 80
    x0 = int((w - (lg.width + gap + tag_w)) // 2)
    im.paste(lg, (x0, (h - lg.height) // 2), lg)
    d = ImageDraw.Draw(im)
    tx, ty = x0 + lg.width + gap, h // 2 - 30
    for i, (a, ca, b) in enumerate(lines):
        y = ty + i * 58
        d.text((tx, y), a, font=fs, fill=ca)
        d.text((tx + fs.getlength(a), y), b, font=fs, fill=WHITE)
    return im


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    wordmark(2).save(OUT / f"{NAME}_logo.png")
    wordmark(2, ink=BLACK).save(OUT / f"{NAME}_logo_clair.png")
    avatar().save(OUT / f"{NAME}_avatar.png")
    banner().save(OUT / f"{NAME}_banniere.png")
    wordmark(0.7, outline=True).save(OUT / f"{NAME}_watermark.png")
    print("\n".join(f"{p.relative_to(ROOT)}  {Image.open(p).size}" for p in sorted(OUT.iterdir())))


if __name__ == "__main__":
    main()
