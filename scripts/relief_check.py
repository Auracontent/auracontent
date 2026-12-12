"""Contrôle du relief 2.5D (Depth Anything) d'un épisode d'archives.

    uv run python scripts/relief_check.py episodes/mystery/<épisode>

Pour chaque plan avec relief, écrit dans <épisode>/relief_check/ :
  - <n>_<image>_carte.jpg : la carte de profondeur (blanc = proche, noir = loin) à côté de l'image ;
  - <n>_<image>_ab.jpg    : début et fin du plan, SANS relief (haut) et AVEC relief (bas) ;
et affiche l'écart réel entre premier plan et fond, en pixels, sur le plan.
Une carte « plate » (écart p90 - p10 < 0,25) donne un relief quasi invisible.
"""
from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import importlib  # noqa: E402


def _engine(ep: Path):
    """Moteur de la chaîne de l'épisode (episodes/<chaîne>/...) : chaque chaîne a le sien (frontieres, mystery)."""
    parts = ep.resolve().parts
    ch = parts[parts.index("episodes") + 1] if "episodes" in parts[:-1] else "mystery"
    pkg = f"auracontent.channels.{ch}"
    return (importlib.import_module(f"{pkg}.depth"), importlib.import_module(f"{pkg}.frames").Renderer,
            importlib.import_module(f"{pkg}.timeline").load)


def keyed_frame(r, s: dict, u: float, with_depth: bool) -> np.ndarray:
    t = s["t0"] + u * (s["t1"] - s["t0"]) * 0.999
    if with_depth:
        return r.shot_frame(s, t)
    saved = r.depth_of(s["image"])
    r.depths[s["image"]] = None
    try:
        return r.shot_frame(s, t)
    finally:
        r.depths[s["image"]] = saved


def main(ep: Path) -> int:
    global depth
    depth, Renderer, load = _engine(ep)
    r = Renderer(ep, load(ep))
    out = ep / "relief_check"
    out.mkdir(exist_ok=True)
    n_ok = 0
    for i, s in enumerate(r.shots):
        k = r.depth_strength(s) if s.get("image") and s.get("type", "image") == "image" else 0
        if k <= 0:
            continue
        name = f"{i:02d}_{s['image']}"
        dmap = r.depth_of(s["image"])
        dur = s["t1"] - s["t0"]
        if dmap is None:
            print(f"❌ plan {i} ({s['image']}, {dur:.1f} s) : PAS de carte {depth.path_for(ep / 'img' / (s['image'] + '.jpg')).name}")
            continue
        p10, p90 = np.percentile(dmap, [10, 90])
        spread = float(p90 - p10)
        rel_px = depth.DEFAULT_PX * k * spread
        verdict = "✅" if spread >= 0.25 and rel_px >= 40 else "⚠️ faible"
        print(f"{verdict} plan {i} ({s['image']}, {dur:.1f} s) : carte p10={p10:.2f} p90={p90:.2f} "
              f"(écart {spread:.2f}) → glissement 1er plan/fond ≈ {rel_px:.0f} px sur le plan ({rel_px / dur:.0f} px/s)")
        n_ok += 1
        img = r.img(s["image"])
        vis = cv2.applyColorMap((dmap * 255).astype(np.uint8), cv2.COLORMAP_BONE)[..., ::-1]
        side = np.concatenate([img, vis], 1)
        side = cv2.resize(side, (1600, int(1600 * side.shape[0] / side.shape[1])))
        cv2.imwrite(str(out / f"{name}_carte.jpg"), side[..., ::-1])
        rows = []
        for wd in (False, True):
            a = keyed_frame(r, s, 0.0, wd); b = keyed_frame(r, s, 1.0, wd)
            rows.append(np.concatenate([a, b], 1))
        ab = np.clip(np.concatenate(rows, 0), 0, 255).astype(np.uint8)
        ab = cv2.resize(ab, (ab.shape[1] // 3, ab.shape[0] // 3))
        cv2.imwrite(str(out / f"{name}_ab.jpg"), ab[..., ::-1])
    print(f"   {n_ok} plan(s) avec carte ; images de contrôle dans {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
