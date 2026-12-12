"""Identité de « Le Trône Vide » : pictogramme plat (SVG maître), logotype et déclinaisons PNG.

    uv run --with cairosvg python scripts/trone_identite.py      # -> assets/trone/images/

Style : à plat, comme une identité de studio (aplats francs, aucun dégradé, aucun halo), lisible en 48 px.
- pictogramme : un trône à dossier en arche, dont l'assise est un vide découpé ; une couronne flotte au-dessus.
- logotype : « le trône vide » en minuscules très grasses (Outfit) ; l'accent circonflexe du « ô » est une couronne.
- palette (rien du jaune et noir de « C'est arrivé ici ») : indigo nuit #141B2E, terre cuite #D0573A, ivoire #F2E6CF.
- fichiers : trone_vide_pictogramme.svg (maître), trone_vide_logo.png (fond transparent), trone_vide_avatar.png
  (800, fond terre cuite), trone_vide_banniere.png (2560 x 1440, zone sûre 1546 x 423 au centre),
  trone_vide_watermark.png (filigrane des vidéos).
"""
from __future__ import annotations

import io
import random
from pathlib import Path

import cairosvg
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "trone" / "images"
OUTFIT = ROOT / "assets" / "trone" / "fonts" / "Outfit-Variable.ttf"
INDIGO = (20, 27, 46)
TERRA = (208, 87, 58)
IVORY = (242, 230, 207)


def hexa(c: tuple) -> str:
    return "#%02X%02X%02X" % c


def pictogram_svg(fg: tuple = TERRA) -> str:
    """Pictogramme, viewBox 100 x 100, une seule couleur ; l'assise vide est un trou (evenodd)."""
    f = hexa(fg)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="100" height="100">
  <path fill="{f}" d="M38 20 L38 8 L44 13 L50 4 L56 13 L62 8 L62 20 Z"/>
  <path fill="{f}" fill-rule="evenodd" d="M32 77 V44 A18 18 0 0 1 68 44 V77 Z M42 77 V47 A8 8 0 0 1 58 47 V77 Z"/>
  <rect fill="{f}" x="17" y="56" width="17" height="20" rx="2"/>
  <rect fill="{f}" x="66" y="56" width="17" height="20" rx="2"/>
  <rect fill="{f}" x="17" y="74" width="66" height="10" rx="2"/>
  <rect fill="{f}" x="26" y="84" width="9" height="12" rx="1.5"/>
  <rect fill="{f}" x="65" y="84" width="9" height="12" rx="1.5"/>
</svg>"""


def pictogram(size: int, fg: tuple = TERRA) -> Image.Image:
    data = cairosvg.svg2png(bytestring=pictogram_svg(fg).encode(), output_width=size, output_height=size)
    return Image.open(io.BytesIO(data)).convert("RGBA")


def font(size: int, weight: int) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(OUTFIT), size)
    try:
        f.set_variation_by_axes([weight])
    except (OSError, ValueError):
        pass
    return f


def crown(d: ImageDraw.ImageDraw, cx: float, bottom: float, w: float, fill) -> None:
    """Petite couronne pleine (le circonflexe du « ô »)."""
    h = w * 0.62
    x0, x1, top = cx - w / 2, cx + w / 2, bottom - h
    d.polygon([(x0, bottom), (x0, top + h * 0.25), (cx - w * 0.22, top + h * 0.55), (cx, top),
               (cx + w * 0.22, top + h * 0.55), (x1, top + h * 0.25), (x1, bottom)], fill=fill)


def word(d: ImageDraw.ImageDraw, xy, text: str, f, fill, crown_fill=None) -> float:
    """Écrit `text` ; un « ô » reçoit une couronne à la place de l'accent. Renvoie la largeur."""
    x, y = xy
    for ch in text:
        if ch == "ô":
            d.text((x, y), "o", font=f, fill=fill)
            bx0, by0, bx1, _ = d.textbbox((x, y), "o", font=f)
            crown(d, (bx0 + bx1) / 2, by0 - f.size * 0.07, (bx1 - bx0) * 0.78, crown_fill or fill)
            x += f.getlength("o")
        else:
            d.text((x, y), ch, font=f, fill=fill)
            x += f.getlength(ch)
    return x - xy[0]


def logo(scale: float = 1.0, ink: tuple = IVORY, accent: tuple = TERRA, shadow: bool = False) -> Image.Image:
    """Logo horizontal : pictogramme + « le / trône / vide » empilés, fond transparent."""
    S = 3 * scale
    fb, fs = font(int(110 * S), 900), font(int(44 * S), 600)
    pic = pictogram(int(300 * S), accent)
    tw = max(fb.getlength("trône"), fb.getlength("vide"))
    W, H = int(pic.width + 30 * S + tw + 20 * S), int(330 * S)
    txt = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(txt)
    x = pic.width + 30 * S
    d.text((x + 6 * S, 40 * S), "le", font=fs, fill=ink)
    word(d, (x, 70 * S), "trône", fb, ink, accent)
    word(d, (x, 178 * S), "vide", fb, accent)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if shadow:                                  # lisible sur une archive claire comme sombre
        a = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        a.alpha_composite(txt)
        a.alpha_composite(pic, (0, int(15 * S)))
        sh = Image.new("RGBA", (W, H), (8, 10, 18, 0))
        edge = a.split()[3].filter(ImageFilter.MaxFilter(int(4 * S) | 1)).filter(ImageFilter.GaussianBlur(1.2 * S))
        sh.putalpha(edge.point(lambda v: int(v * 0.85)))
        im.alpha_composite(sh)
    im.alpha_composite(pic, (0, int(15 * S)))
    im.alpha_composite(txt)
    return im.resize((int(W / 3), int(H / 3)), Image.LANCZOS)


def paper(w: int, h: int, base: tuple, seed: int = 7) -> Image.Image:
    """Fond indigo à grain de papier, plis à peine visibles (pas de dégradé décoratif)."""
    rnd = random.Random(seed)
    im = Image.new("RGB", (w, h), base)
    noise = Image.effect_noise((w // 2, h // 2), 18).resize((w, h)).filter(ImageFilter.GaussianBlur(1))
    im = Image.blend(im, Image.merge("RGB", [noise.point(lambda v, c=c: max(0, min(255, c + (v - 128) // 10)))
                                             for c in base]), 0.55)
    d = ImageDraw.Draw(im, "RGBA")
    for _ in range(5):                          # plis
        x = rnd.randint(int(w * 0.1), int(w * 0.9))
        d.line([(x, 0), (x + rnd.randint(-80, 80), h)], fill=(255, 255, 255, 6), width=3)
    return im


def avatar(size: int = 800) -> Image.Image:
    """Photo de profil : aplat terre cuite, trône indigo (YouTube rogne en cercle : le pictogramme reste au centre)."""
    im = Image.new("RGB", (size, size), TERRA)
    p = pictogram(int(size * 0.72), INDIGO)
    im.paste(p, ((size - p.width) // 2, int(size * 0.12)), p)
    return im


def banner(w: int = 2560, h: int = 1440) -> Image.Image:
    im = paper(w, h, INDIGO)
    lg = logo(1.55)
    fs = font(38, 700)
    lines = [("HISTOIRE", TERRA, " DE L'AFRIQUE"), ("UN ROI, UN OBJET, UN ROYAUME", IVORY, "")]
    tag_w = max(fs.getlength(a + b) for a, _, b in lines)
    gap = 70
    x0 = int((w - (lg.width + gap + tag_w)) // 2)
    im.paste(lg, (x0, (h - lg.height) // 2), lg)
    d = ImageDraw.Draw(im)
    tx, ty = x0 + lg.width + gap, h // 2 + 20
    for i, (a, ca, b) in enumerate(lines):
        y = ty + i * 52
        d.text((tx, y), a, font=fs, fill=ca)
        d.text((tx + fs.getlength(a), y), b, font=fs, fill=IVORY)
    return im


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "trone_vide_pictogramme.svg").write_text(pictogram_svg())
    logo(2).save(OUT / "trone_vide_logo.png")
    avatar().save(OUT / "trone_vide_avatar.png")
    banner().save(OUT / "trone_vide_banniere.png")
    logo(0.62, shadow=True).save(OUT / "trone_vide_watermark.png")
    print("\n".join(str(p.relative_to(ROOT)) for p in sorted(OUT.iterdir())))


if __name__ == "__main__":
    main()
