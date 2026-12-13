"""Aperçus animés du README (GitHub ne lit pas un .mp4 du dépôt dans un README, mais il anime un GIF).

    # quelques secondes de la vraie vidéo rendue (lancé par le workflow après chaque dépôt)
    uv run python scripts/apercu_gif.py video episodes/<chaîne>/<épisode>/out/<slug>.mp4 docs/img/<chaîne>-apercu.gif \
        [--start 0] [--duree 6] [--largeur 360]

    # en attendant la première vidéo : un enchaîné d'images réellement rendues (planches stills.jpg)
    uv run python scripts/apercu_gif.py planche docs/img/<galerie>.jpg docs/img/<chaîne>-apercu.gif \
        --cases <largeur>x<hauteur> [--largeur 360]
"""
from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

MAX_OCTETS = 6 * 2 ** 20          # au-delà, le README charge mal sur téléphone


def from_video(src: Path, out: Path, start: float = 0.0, duree: float = 6.0, largeur: int = 360, fps: int = 12) -> Path:
    """Extrait `duree` secondes à partir de `start`, palette optimisée (GIF de quelques Mo, sans clignotement)."""
    out.parent.mkdir(parents=True, exist_ok=True)
    for w, f in ((largeur, fps), (int(largeur * 0.8), fps - 2), (int(largeur * 0.65), fps - 4)):
        vf = (f"fps={f},scale={w}:-2:flags=lanczos,split[a][b];[a]palettegen=max_colors=160:stats_mode=diff[p];"
              "[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{start:.2f}", "-t", f"{duree:.2f}", "-i", str(src),
                        "-vf", vf, "-loop", "0", str(out)], check=True)
        if out.stat().st_size <= MAX_OCTETS:
            break
    return out


def from_sheet(sheet: Path, out: Path, case: tuple[int, int], gap: int = 6, largeur: int = 360,
               tenue: float = 1.1, fondu: float = 0.35, fps: int = 12) -> Path:
    """Enchaîné des cases d'une galerie (images rendues par le moteur), avec un fondu entre chaque."""
    im = Image.open(sheet).convert("RGB")
    cw, ch = case
    cols, rows = (im.width + gap) // (cw + gap), (im.height + gap) // (ch + gap)
    h = round(largeur * ch / cw)
    cases = [im.crop((c * (cw + gap), r * (ch + gap), c * (cw + gap) + cw, r * (ch + gap) + ch)).resize((largeur, h), Image.LANCZOS)
             for r in range(rows) for c in range(cols)]
    frames = []
    n_hold, n_fade = round(tenue * fps), round(fondu * fps)
    for i, a in enumerate(cases):
        b = cases[(i + 1) % len(cases)]
        frames += [a] * n_hold
        frames += [Image.blend(a, b, (k + 1) / (n_fade + 1)) for k in range(n_fade)]
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for k, fr in enumerate(frames):
            fr.save(f"{tmp}/{k:04d}.png")
        vf = ("split[a][b];[a]palettegen=max_colors=160:stats_mode=diff[p];"
              "[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", f"{tmp}/%04d.png",
                        "-vf", vf, "-loop", "0", str(out)], check=True)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["video", "planche"])
    ap.add_argument("source", type=Path)
    ap.add_argument("sortie", type=Path)
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--duree", type=float, default=6.0)
    ap.add_argument("--largeur", type=int, default=360)
    ap.add_argument("--cases", default="270x480", help="planche : taille d'une case, ex. 270x480 ou 384x216")
    a = ap.parse_args(argv)
    if a.mode == "video":
        from_video(a.source, a.sortie, a.start, a.duree, a.largeur)
    else:
        w, h = (int(v) for v in a.cases.split("x"))
        from_sheet(a.source, a.sortie, (w, h), largeur=a.largeur)
    print(f"{a.sortie} : {a.sortie.stat().st_size // 1024} Ko")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
