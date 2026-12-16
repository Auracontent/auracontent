"""Identité de « Avant les Frontières » (charte validée le 16/12/2026, docs/frontieres.md « Positionnement ») :
emblème, logo, photo de profil et filigrane des vidéos.

    uv run python scripts/frontieres_identite.py      # -> assets/frontieres/images/

- L'emblème : l'Afrique d'un seul tenant, sans aucune frontière (Madagascar comprise), en latérite, sur un disque
  d'encre cerclé d'un fin anneau bronze. C'est aussi la photo de profil.
- Le nom en Fraunces (graisse 800), couleur parchemin sur fond sombre, encre sur fond clair.
- Couleurs : encre #15110E, parchemin #EDE3CF, latérite #B4432A, bronze #C6953F (discret : l'anneau seulement).
- Contour de l'Afrique : assets/frontieres/afrique.json (Natural Earth 1:50m, domaine public, simplifié).
- Fichiers : avant_les_frontieres_avatar.png (800 x 800), avant_les_frontieres_logo.png (fond sombre, transparent),
  avant_les_frontieres_logo_clair.png (fond clair, transparent), avant_les_frontieres_embleme.png (transparent),
  avant_les_frontieres_watermark.png (filigrane des vidéos, contour sombre). La bannière : scripts/frontieres_banniere.py.
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "frontieres" / "images"
FRAUNCES = ROOT / "assets" / "frontieres" / "fonts" / "Fraunces-Variable.ttf"
AFRIQUE = json.loads((ROOT / "assets" / "frontieres" / "afrique.json").read_text())   # [[lon, lat], ...] par terre
ENCRE = (21, 17, 14)
PARCHEMIN = (237, 227, 207)
LATERITE = (180, 67, 42)
BRONZE = (198, 149, 63)
NAME = "avant_les_frontieres"


def fraunces(size: int, weight: int = 800) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FRAUNCES), size)
    f.set_variation_by_axes([144, weight, 0, 0])                # opsz, wght, SOFT, WONK
    return f


def emblem(size: int, S: int = 4) -> Image.Image:
    """L'emblème, transparent autour : disque d'encre, anneau bronze, l'Afrique en latérite."""
    n = size * S
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = n / 2
    d.ellipse([0, 0, n - 1, n - 1], fill=ENCRE + (255,))
    ring = n * 0.026
    inset = n * 0.045
    d.ellipse([inset, inset, n - inset, n - inset], outline=BRONZE + (255,), width=max(1, round(ring)))
    xs = [x for part in AFRIQUE for x, _ in part]
    ys = [y for part in AFRIQUE for _, y in part]
    k = 0.60 * n / (max(ys) - min(ys))                           # l'Afrique occupe 60 % de la hauteur
    mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    for part in AFRIQUE:
        d.polygon([(c + (x - mx) * k, c - (y - my) * k) for x, y in part], fill=LATERITE + (255,))
    return im.resize((size, size), Image.LANCZOS)


def avatar(size: int = 800) -> Image.Image:
    """Photo de profil : l'emblème plein cadre (YouTube rogne en cercle : l'anneau reste visible)."""
    bg = Image.new("RGBA", (size, size), ENCRE + (255,))
    bg.alpha_composite(emblem(size))
    return bg.convert("RGB")


def lockup(height: int, ink: tuple, lines: tuple[str, ...] = ("Avant les", "Frontières"), S: int = 4) -> Image.Image:
    """Emblème + nom en Fraunces (une ou deux lignes), transparent."""
    h = height * S
    f = fraunces(int(h * (0.42 if len(lines) == 2 else 0.62)))
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    asc = -f.getbbox("H", anchor="ls")[1]
    widths = [probe.textlength(t, font=f) for t in lines]
    gap = h * 0.18
    W = int(h + gap + max(widths) + h * 0.05)
    im = Image.new("RGBA", (W, h), (0, 0, 0, 0))
    im.alpha_composite(emblem(height, S).resize((h, h), Image.LANCZOS), (0, 0))
    d = ImageDraw.Draw(im)
    lead = asc * 1.32
    block = asc + lead * (len(lines) - 1)
    base = (h - block) / 2 + asc
    for i, t in enumerate(lines):
        d.text((h + gap, base + i * lead), t, font=f, fill=ink + (255,), anchor="ls")
    return im.resize((round(W / S), height), Image.LANCZOS)


def outlined(im: Image.Image, strength: float = 0.8) -> Image.Image:
    """Halo sombre très doux sous le filigrane : lisible sur une archive claire comme sombre."""
    a = im.split()[3].filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(3))
    sh = Image.new("RGBA", im.size, ENCRE + (0,))
    sh.putalpha(a.point(lambda v: int(v * strength)))
    sh.alpha_composite(im)
    return sh


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    avatar().save(OUT / f"{NAME}_avatar.png")
    emblem(800).save(OUT / f"{NAME}_embleme.png")
    lockup(240, PARCHEMIN, ("Avant les Frontières",)).save(OUT / f"{NAME}_logo.png")
    lockup(240, ENCRE, ("Avant les Frontières",)).save(OUT / f"{NAME}_logo_clair.png")
    wm = lockup(160, PARCHEMIN)
    pad = 16
    canvas = Image.new("RGBA", (wm.width + 2 * pad, wm.height + 2 * pad), (0, 0, 0, 0))
    canvas.alpha_composite(wm, (pad, pad))
    outlined(canvas).save(OUT / f"{NAME}_watermark.png")
    print("\n".join(f"{p.relative_to(ROOT)}  {Image.open(p).size}" for p in sorted(OUT.iterdir())))


if __name__ == "__main__":
    main()
