"""Profondeur des archives (Depth Anything, https://github.com/LiheYoung/Depth-Anything) pour un mouvement 2.5D.

Une carte de profondeur par archive (proche = 1, loin = 0) est calculée une fois et rangée à côté de l'image
(`img/<clé>.depth.png`). Au rendu, les zones proches glissent un peu plus que le fond : la photo prend du relief et
bouge dès la première image, sans rien inventer dans l'image (ce n'est qu'un mouvement de caméra sur la vraie archive).

Modèle : `LiheYoung/depth-anything-small-hf`, le SEUL des trois sous licence Apache-2.0 (base et large sont
CC-BY-NC-4.0, non commerciales : interdits pour une chaîne monétisée).
Dépendances facultatives : torch, transformers (installées par le workflow). Sans elles, pas de carte : le plan reste
plat, comme avant.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

MODEL = "LiheYoung/depth-anything-small-hf"
MAX_SIDE = 1024          # l'estimation n'a pas besoin de la pleine résolution
DEFAULT_PX = 150         # glissement du premier plan par rapport au fond sur tout le plan, en pixels (1080 de large)
DEFAULT_ZOOM = 0.12      # le premier plan grossit de 12 % de plus que le fond sur tout le plan (effet d'avancée)
# Malpasset (2/12) : avec 34 px et sans avancée, le relief ne se voyait pas sous le zoom du cadrage ; Colonne Vendôme
# (2/12) : à 90 px / 7 %, toujours peu visible sous un zoom de cadrage de 0,6 à 0,4 : 150 px / 12 %, cadrage presque fixe.


def path_for(img: Path) -> Path:
    return img.with_name(img.stem + ".depth.png")


def load(img: Path) -> np.ndarray | None:
    """Carte rangée (float32, 0 = loin, 1 = proche, même taille que l'image) ou None."""
    p = path_for(img)
    if not p.exists():
        return None
    d = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
    return None if d is None else d.astype(np.float32) / 65535.0


def _normalize(raw: np.ndarray, shape: tuple[int, int]) -> np.ndarray:
    d = cv2.resize(raw.astype(np.float32), (shape[1], shape[0]), interpolation=cv2.INTER_CUBIC)
    lo, hi = np.percentile(d, 2), np.percentile(d, 98)
    d = np.clip((d - lo) / max(1e-6, hi - lo), 0, 1)
    return cv2.GaussianBlur(d, (0, 0), max(2.0, shape[1] / 300))   # bords doux : pas de déchirure au glissement


def estimate(images: list[Path]) -> int:
    """Calcule les cartes manquantes ; renvoie leur nombre. Sans torch/transformers ou sans modèle : 0, sans erreur."""
    todo = [p for p in images if p.exists() and not path_for(p).exists()]
    if not todo:
        return 0
    try:
        from PIL import Image
        from transformers import pipeline
        pipe = pipeline("depth-estimation", model=MODEL, device=-1)
    except Exception as e:
        print(f"   profondeur indisponible ({type(e).__name__}) : plans sans relief")
        return 0
    n = 0
    for p in todo:
        try:
            im = Image.open(p).convert("RGB")
            im.thumbnail((MAX_SIDE, MAX_SIDE))
            out = pipe(im)
            raw = out["predicted_depth"]
            raw = raw.squeeze().cpu().numpy() if hasattr(raw, "cpu") else np.asarray(out["depth"], np.float32)
            w, h = Image.open(p).size
            d = _normalize(raw, (h, w))
            cv2.imwrite(str(path_for(p)), (d * 65535).astype(np.uint16))
            n += 1
        except Exception as e:
            print(f"   profondeur de {p.name} : {type(e).__name__}, plan sans relief")
    print(f"   profondeur : {n} carte(s) calculée(s) ({MODEL})")
    return n


def warp(frame: np.ndarray, depth: np.ndarray, shift_px: float, lift_px: float = 0.0, zoom: float = 0.0) -> np.ndarray:
    """Décale chaque pixel selon sa profondeur (proche = plus de décalage) : `shift_px` horizontal, `lift_px` vertical,
    `zoom` (grossissement relatif, autour du centre) pour le premier plan ; le plan moyen ne bouge pas.
    Échantillonnage inverse avec cv2.remap."""
    if abs(shift_px) < 0.05 and abs(lift_px) < 0.05 and abs(zoom) < 1e-4:
        return frame
    h, w = frame.shape[:2]
    d = depth.astype(np.float32) - 0.5          # le plan moyen reste fixe : le relief se répartit devant et derrière
    xs, ys = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    cx, cy = w / 2, h * 0.45
    mx = (xs - float(shift_px) * d - (xs - cx) * float(zoom) * d).astype(np.float32)
    my = (ys - float(lift_px) * d - (ys - cy) * float(zoom) * d).astype(np.float32)
    return cv2.remap(frame, mx, my, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def motion(u: float, strength: float = 1.0) -> tuple[float, float, float]:
    """Mouvement du premier plan au temps u (0 → 1 du plan), en douceur : glissement de -A/2 à +A/2, un peu de
    montée, et avancée (grossissement relatif) de -Z/2 à +Z/2."""
    s = (0.5 - 0.5 * np.cos(np.pi * min(1.0, max(0.0, u)))) - 0.5
    a = DEFAULT_PX * float(strength)
    return float(a * s), float(0.3 * a * s), float(DEFAULT_ZOOM * float(strength) * s)
