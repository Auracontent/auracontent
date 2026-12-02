"""Relief 2.5D des archives (auracontent/archive/depth.py), sans le modèle : cartes de profondeur simulées."""
import builtins

import cv2
import numpy as np
import pytest

from auracontent.archive import depth


def _stripes(h=200, w=300):
    img = np.zeros((h, w, 3), np.uint8)
    img[:, ::20] = 255                     # repères verticaux tous les 20 px
    return img


def test_near_pixels_slide_and_far_pixels_stay():
    img = _stripes()
    d = np.zeros(img.shape[:2], np.float32); d[:, 150:] = 1.0     # moitié droite proche, moitié gauche loin
    out = depth.warp(img, d, shift_px=10)
    # loin (0) : décalage de -5 px * ... ; proche (1) : +5 px ; on mesure le déplacement de chaque moitié
    def shift(a, b):
        best = min(range(-12, 13), key=lambda k: np.abs(np.roll(a, k, axis=1).astype(int) - b.astype(int)).mean())
        return best
    left = shift(img[:, 20:130], out[:, 20:130]); right = shift(img[:, 170:280], out[:, 170:280])
    assert right - left == 10                # le premier plan glisse de 10 px par rapport au fond


def test_no_motion_returns_the_frame_untouched():
    img = _stripes()
    assert depth.warp(img, np.ones(img.shape[:2], np.float32), 0.0) is img


def test_motion_goes_from_minus_half_to_plus_half():
    a0, _ = depth.motion(0.0); a1, _ = depth.motion(1.0); am, _ = depth.motion(0.5)
    assert a0 == pytest.approx(-depth.DEFAULT_PX / 2) and a1 == pytest.approx(depth.DEFAULT_PX / 2) and am == pytest.approx(0)


def test_depth_map_roundtrip(tmp_path):
    img = tmp_path / "tre.jpg"; cv2.imwrite(str(img), _stripes())
    d = np.linspace(0, 1, 300, dtype=np.float32)[None, :].repeat(200, 0)
    cv2.imwrite(str(depth.path_for(img)), (d * 65535).astype(np.uint16))
    back = depth.load(img)
    assert back.shape == (200, 300) and np.abs(back - d).max() < 1e-3


def test_without_transformers_no_map_and_no_error(tmp_path, monkeypatch):
    img = tmp_path / "tre.jpg"; cv2.imwrite(str(img), _stripes())
    real_import = builtins.__import__

    def no_transformers(name, *a, **k):
        if name == "transformers":
            raise ImportError("absent")
        return real_import(name, *a, **k)
    monkeypatch.setattr(builtins, "__import__", no_transformers)
    assert depth.estimate([img]) == 0 and depth.load(img) is None
