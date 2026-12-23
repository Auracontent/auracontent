"""Bannière et logo « Avant les Frontières » au format bandeau rouge (23/12/2026, demande du créateur) : grand nom
blanc en capitales, devise en dessous, fond rouge texturé ; les zones violettes du premier essai sont remplacées par
des couleurs à la chaîne, pour ne pas ressembler à Historique !

    uv run --group media python scripts/frontieres_banniere_rouge.py   # -> assets/frontieres/images/charte_rouge/

Palette choisie : « nuit » (rouge #C82626 + noir chaud + filet or). Fichiers : banniere_nuit.png (2560 x 1440, texte
dans la zone sûre 1546 x 423) et logo_nuit.png (800 x 800, photo de profil YouTube et Facebook).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "assets" / "frontieres" / "fonts"
OUT = ROOT / "assets" / "frontieres" / "images" / "charte_rouge"
COAST = json.loads((ROOT / "assets" / "frontieres" / "afrique.json").read_text())
ROUGE = (200, 38, 38)
BLANC = (255, 255, 255)
PALETTES = {   # « nuit » choisie par le créateur le 23/12/2026 ; « terre » gardée pour mémoire
    "nuit": {"fond": (200, 38, 38), "ombre": (28, 20, 16), "touche": (201, 162, 74)},     # noir chaud, or
}


def archivo(size: int, weight: int = 900, width: int = 100) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONTS / "Archivo-Variable.ttf"), size)
    f.set_variation_by_axes([weight, width])
    return f


def texture(w: int, h: int, pal: dict, seed: int = 3) -> Image.Image:
    """Fond rouge : bandes horizontales de rouges voisins, une zone d'ombre en bas à gauche (à la place du violet),
    quelques rectangles décalés et du grain. Rien de copié : bandes et zones tirées au hasard, graine fixe."""
    rng = np.random.default_rng(seed)
    base = np.array(pal["fond"], np.float32)
    a = np.tile(base, (h, w, 1))
    y = 0
    while y < h:                                   # bandes horizontales
        bh = int(rng.integers(h // 60, h // 14)); k = float(rng.uniform(0.86, 1.06))
        a[y:y + bh] *= k; y += bh
    sh = np.array(pal["ombre"], np.float32)        # zone d'ombre en bas à gauche, en dégradé
    yy, xx = np.mgrid[0:h, 0:w]
    # bloc d'ombre dans la moitié basse de la bande visible (comme le violet du premier essai, d'une autre couleur)
    # bords nets, en marches d'escalier (comme un bloc imprimé), pas de flou
    m = ((yy / h > 0.555) & (xx / w < 0.52)).astype(np.float32)
    m = np.maximum(m, ((yy / h > 0.60) & (xx / w < 0.58)).astype(np.float32) * 0.75)
    a = a * (1 - m[..., None] * 0.9) + sh * (m[..., None] * 0.9)
    for _ in range(9):                             # rectangles décalés
        x0, y0 = int(rng.integers(0, w)), int(rng.integers(0, h))
        rw, rh = int(rng.integers(w // 14, w // 4)), int(rng.integers(h // 40, h // 10))
        a[y0:y0 + rh, x0:x0 + rw] *= float(rng.uniform(0.8, 1.1))
    tc = np.array(pal["touche"], np.float32)       # deux fins traits de la couleur de touche
    for _ in range(2):
        y0 = int(rng.integers(h // 2, h - h // 20)); x0 = int(rng.integers(0, w // 3))
        a[y0:y0 + max(2, h // 220), x0:x0 + int(rng.integers(w // 10, w // 4))] = tc
    a += rng.normal(0, 7, (h, w, 1))
    return Image.fromarray(np.clip(a, 0, 255).astype("uint8"))


def centered(d, cx, y, text, f, fill):
    d.text((cx - d.textlength(text, font=f) / 2, y), text, font=f, fill=fill)


def banner(pal: dict) -> Image.Image:
    W, H = 2560, 1440
    im = texture(W, H, pal)
    d = ImageDraw.Draw(im)
    title = "AVANT LES FRONTIÈRES"
    size = 230
    while archivo(size).getlength(title) > 1500 and size > 80:   # zone sûre : 1546 x 423 au centre
        size -= 4
    f = archivo(size)
    y = H // 2 - int(size * 0.78)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).text((W / 2 - f.getlength(title) / 2 + 6, y + 8),
                                                                             title, font=f, fill=pal["ombre"] + (150,))
    im = Image.alpha_composite(im.convert("RGBA"), sh)
    d = ImageDraw.Draw(im)
    centered(d, W / 2, y, title, f, BLANC)
    sub = "HISTOIRE DE L'AFRIQUE  •  UN ROI, UN OBJET, UN ROYAUME  •  UN DOCUMENTAIRE CHAQUE DIMANCHE"
    fs = 44
    while archivo(fs, 800).getlength(sub) > 1500:
        fs -= 1
    centered(d, W / 2, y + int(size * 1.08), sub, archivo(fs, 800), BLANC)
    return im.convert("RGB")


def logo(pal: dict, size: int = 800) -> Image.Image:
    S = 2; n = size * S
    tex = texture(n, n, pal, seed=11).convert("RGBA")
    mask = Image.new("L", (n, n), 0); ImageDraw.Draw(mask).ellipse([0, 0, n - 1, n - 1], fill=255)
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0)); im.paste(tex, (0, 0), mask)
    d = ImageDraw.Draw(im)
    lat0, lat1 = -35.0, 37.6
    k = n * 0.74 / (lat1 - lat0)
    cx, cy = n * 0.51, n * 0.5
    for poly in COAST:
        d.polygon([(cx + (lon - 17.0) * k, cy - (lat - (lat0 + lat1) / 2) * k) for lon, lat in poly], fill=BLANC + (255,))
    f = archivo(int(n * 0.21), 900, 85)
    tw = d.textlength("AF", font=f)
    d.text((n * 0.45 - tw / 2, n * 0.26), "AF", font=f, fill=pal["fond"] + (255,))
    return im.resize((size, size), Image.LANCZOS)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, pal in PALETTES.items():
        banner(pal).save(OUT / f"banniere_{name}.png")
        logo(pal).save(OUT / f"logo_{name}.png")
    print(f"✅ {OUT}")


if __name__ == "__main__":
    main()
