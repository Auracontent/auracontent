"""Charte d'« Avant les Frontières » (23/12/2026, choisie par le créateur) : rouge #C82626 texturé en bandes, noir chaud,
filet or, logo rond « AF ». Les mêmes codes que la bannière (`scripts/frontieres_banniere_rouge.py`), pour les
miniatures, le carton d'accroche et le filigrane des Shorts. Pas de diagonale, pas de « ! » : rien d'Historique !"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

ROUGE = (200, 38, 38)
NOIR = (28, 20, 16)        # noir chaud du bloc de la bannière
OR = (201, 162, 74)        # filet et sous-titres (or, jamais le jaune de « C'est arrivé ici »)
LOGO = "frontieres/images/avant_les_frontieres_af.png"


@lru_cache(maxsize=16)
def _band(w: int, h: int, seed: int) -> bytes:
    rng = np.random.default_rng(seed)
    a = np.tile(np.array(ROUGE, np.float32), (h, w, 1))
    y = 0
    while y < h:                                         # bandes horizontales de rouges voisins
        bh = int(rng.integers(max(2, h // 12), max(3, h // 4))); a[y:y + bh] *= float(rng.uniform(0.86, 1.06)); y += bh
    for _ in range(5):                                   # rectangles décalés, comme un bloc imprimé
        x0, y0 = int(rng.integers(0, w)), int(rng.integers(0, h))
        a[y0:y0 + int(rng.integers(h // 8, h // 3 + 2)), x0:x0 + int(rng.integers(w // 14, w // 4))] *= float(rng.uniform(0.82, 1.08))
    a += rng.normal(0, 7, (h, w, 1))
    return np.clip(a, 0, 255).astype(np.uint8).tobytes()


def band(w: int, h: int, seed: int = 5) -> np.ndarray:
    """Bande rouge texturée (RGB uint8, h x w x 3), graine fixe : identique à chaque rendu."""
    return np.frombuffer(_band(w, h, seed), np.uint8).reshape(h, w, 3)
