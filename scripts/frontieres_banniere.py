"""Bannière YouTube d'« Avant les Frontières » : identité d'origine gardée par le créateur (16/12/2026).

    uv run python scripts/frontieres_banniere.py      # -> assets/frontieres/images/avant_les_frontieres_banniere.png

Fond noir, logo « AVANT LES / FRONTIÈRES » (l'Afrique dans le O, rouge et blanc) à gauche ; à droite « HISTOIRE DE
L'AFRIQUE » (HISTOIRE en rouge), la devise et le rendez-vous « UN DOCUMENTAIRE CHAQUE DIMANCHE ». Composition centrée
et compacte (la version avec une grande carte s'affichait mal dans l'éditeur de bannière de YouTube).

Zones YouTube (2560 x 1440) : télévision = tout ; ordinateur = bande centrale 2560 x 423 ; mobile et zone sûre =
1546 x 423 au centre. Tout tient dans la zone sûre.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "assets" / "frontieres" / "fonts"
OUT = ROOT / "assets" / "frontieres" / "images" / "avant_les_frontieres_banniere.png"


W, H = 2560, 1440
S = 2                                 # dessin à 2x puis réduction : traits nets
SAFE = (507, 508, 2053, 931)          # zone sûre (mobile)


def tracked(d: ImageDraw.ImageDraw, x: float, y: float, text: str, f, fill, track: float) -> float:
    for ch in text:
        d.text((x, y), ch, font=f, fill=fill)
        x += f.getlength(ch) + track
    return x


def montserrat(size: int, weight: int = 700) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONTS / "Montserrat-Variable.ttf"), size)
    f.set_variation_by_axes([weight])
    return f


NOIR, BLANC, ROUGE, GRIS = (17, 17, 17), (255, 255, 255), (200, 38, 38), (170, 170, 170)
LOGO = ROOT / "assets" / "frontieres" / "images" / "avant_les_frontieres_logo.png"


def build() -> Image.Image:
    """Identité d'origine (choix du créateur, 16/12/2026) : fond noir, le logo « AVANT LES / FRONTIÈRES » (l'Afrique
    dans le O) à gauche, à droite « HISTOIRE DE L'AFRIQUE », la devise et le rendez-vous du dimanche. Composition
    centrée et compacte, toute dans la zone sûre."""
    img = Image.new("RGB", (W * S, H * S), NOIR)
    logo = Image.open(LOGO).convert("RGBA")
    lw = 700 * S
    logo = logo.resize((lw, int(logo.height * lw / logo.width)), Image.LANCZOS)
    f1, f2, f3 = montserrat(36 * S, 700), montserrat(31 * S, 600), montserrat(21 * S, 600)
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    texts = [probe.textlength("HISTOIRE DE L'AFRIQUE", font=f1),
             probe.textlength("UN ROI, UN OBJET, UN ROYAUME", font=f2),
             probe.textlength("UN DOCUMENTAIRE CHAQUE DIMANCHE", font=f3) + 23 * 2 * S]
    gap = 90 * S
    total = lw + gap + max(texts)
    x0 = (W * S - total) / 2
    cy = (SAFE[1] + SAFE[3]) / 2 * S
    img.paste(logo, (int(x0), int(cy - logo.height / 2)), logo)
    d = ImageDraw.Draw(img)
    xt = x0 + lw + gap
    d.rectangle([xt - 45 * S, cy - 82 * S, xt - 41 * S, cy + 82 * S], fill=(60, 60, 60))   # filet de séparation
    y = cy - 72 * S
    d.text((xt, y), "HISTOIRE", font=f1, fill=ROUGE)
    d.text((xt + probe.textlength("HISTOIRE ", font=f1), y), "DE L'AFRIQUE", font=f1, fill=BLANC)
    y += 54 * S
    d.text((xt, y), "UN ROI, UN OBJET, UN ROYAUME", font=f2, fill=GRIS)
    y += 58 * S
    tracked(d, xt, y, "UN DOCUMENTAIRE CHAQUE DIMANCHE", f3, BLANC, 2 * S)
    img = img.resize((W, H), Image.LANCZOS)
    rng = np.random.default_rng(16)                          # grain très fin, comme l'ancienne bannière
    a = np.asarray(img).astype(np.int16) + rng.normal(0, 2.0, (H, W, 1)).astype(np.int16)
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
