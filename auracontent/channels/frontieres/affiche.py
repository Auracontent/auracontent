"""Miniatures « documentaire » (24/12/2026, choisies par le créateur : esprit Arte, une archive et trois lignes), Shorts et
formats longs. Le visage vient toujours de l'archive : rien n'est redessiné ni généré. Aucun logo, aucun contour noir
épais, aucun bloc opaque : seulement des dégradés, le rouge brique et l'or doux.

- Long 16:9 : portrait détouré à gauche, fondu dans la brume vers une seconde archive (`fond`), sur-titre en haut à
  gauche (« 1892 — HISTOIRE DU DAHOMEY »), titre serif crème, filet rouge, accroche blanche, sous-titre gris.
- Short 9:16 : bandeau rouge (« 1957 • ACCRA »), visage au centre, dégradé noir en bas, ligne choc crème, sous-ligne or,
  filet. La page de la chaîne ne montre que le 3:4 central (y 240 à 1680) : tout y tient.

Détourage : IS-Net (Apache 2.0) lu par OpenCV, téléchargé une fois. Sans modèle, ou si l'archive n'est pas un portrait
net (objet, lieu, foule), l'archive entière prend la place du portrait, cadrée par `cadre` ([cx, cy, h])."""
from __future__ import annotations

import os
import re
from pathlib import Path

import cv2
import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from config.settings import ASSETS_DIR

ISNET_URL = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx"
ISNET = Path(os.getenv("ISNET_PATH", str(Path.home() / ".cache/torch/isnet-general-use.onnx")))   # dossier en cache (CI)
FONTS = ASSETS_DIR / "frontieres" / "fonts"
CREME, BRIQUE, OR_DOUX, GRIS = (243, 234, 214), (158, 42, 43), (214, 184, 122), (214, 208, 200)
NUIT = (13, 10, 10)


def _modele():
    if os.getenv("MINIATURE_SANS_IA"):
        return None
    if not ISNET.exists():
        ISNET.parent.mkdir(parents=True, exist_ok=True)
        tmp = ISNET.with_suffix(".part")
        with requests.get(ISNET_URL, stream=True, timeout=120) as r:
            r.raise_for_status()
            with open(tmp, "wb") as f:
                for b in r.iter_content(1 << 20):
                    f.write(b)
        tmp.replace(ISNET)
    return cv2.dnn.readNetFromONNX(str(ISNET))


def detoure(im: Image.Image) -> Image.Image | None:
    """Le sujet sur fond transparent (petites archives agrandies), None sans modèle."""
    net = _modele()
    if net is None:
        return None
    im = im.convert("RGB"); k = 1400 / max(im.size)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    x = cv2.resize(np.asarray(im), (1024, 1024), interpolation=cv2.INTER_AREA).astype(np.float32)
    net.setInput((x / max(x.max(), 1) - 0.5).transpose(2, 0, 1)[None])
    m = net.forward(net.getUnconnectedOutLayersNames()[0])[0, 0]
    m = (m - m.min()) / max(float(m.max() - m.min()), 1e-6)
    a = Image.fromarray((m * 255).astype(np.uint8)).resize(im.size, Image.BICUBIC)
    im = im.convert("RGBA"); im.putalpha(a)
    return im


def tete(rgba: Image.Image) -> tuple[float, float, float] | None:
    """(cx, cy, hauteur) de la tête, d'après la silhouette : du sommet au rétrécissement du cou. None si le sujet
    détouré n'a pas l'allure d'un portrait."""
    m = (np.asarray(rgba.getchannel("A")) > 128).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    if n < 2:
        return None
    i = 1 + int(np.argmax(st[1:, 4])); m = lab == i; H, W = m.shape
    if not 0.10 < m.mean() < 0.92:
        return None
    y0 = int(st[i, 1]); rows = []
    top = np.flatnonzero(m[min(H - 1, y0 + max(2, H // 100))]); cx = float(np.median(top)) if len(top) else W / 2
    for y in range(y0, H):                             # largeur du morceau qui descend du sommet
        xs = np.flatnonzero(m[y])
        if not len(xs):
            break
        runs = np.split(xs, np.flatnonzero(np.diff(xs) > 1) + 1)
        r = min(runs, key=lambda r: 0 if r[0] <= cx <= r[-1] else min(abs(r[0] - cx), abs(r[-1] - cx)))
        rows.append((r[0], r[-1])); cx = 0.9 * cx + 0.1 * (r[0] + r[-1]) / 2 if y - y0 < H * 0.25 else cx
    w = cv2.GaussianBlur(np.array([b - a for a, b in rows], np.float32)[:, None], (1, 9), 0)[:, 0]
    best, cou = 0.0, None
    for k, v in enumerate(w):
        if v > best:
            best = float(v)
        elif best > W * 0.06 and k > best * 0.8 and v < best * 0.88:
            cou = k; break
        if k > 40 and best > W * 0.75:
            break
    if cou is None:
        return None
    zone = rows[:cou]; larg = float(np.percentile(w[:cou], 90))
    h = min(max(cou * 1.02, larg * 1.5), larg * 1.7)
    if h < H * 0.09 or y0 < H * 0.004:                 # tête minuscule, ou coupée en haut de l'archive
        return None
    return float(np.median([(a + b) / 2 for a, b in zone])), y0 + h / 2, h


def _police(fichier: str, taille: int, **axes) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONTS / fichier), taille); val = []
    for a in f.get_variation_axes():
        n = a["name"]; n = (n.decode() if isinstance(n, bytes) else n).lower()
        v = next((x for k, x in axes.items() if k in n), a["default"])
        val.append(min(max(v, a["minimum"]), a["maximum"]))
    f.set_variation_by_axes(val)
    return f


def _serif(t: int) -> ImageFont.FreeTypeFont:
    return _police("Fraunces-Variable.ttf", t, weight=800, optical=144)


def _sans(graisse: int, largeur: int):
    return lambda t: _police("Archivo-Variable.ttf", t, weight=graisse, width=largeur)


def _larg(t: str, f, esp: float) -> float:
    return sum(f.getlength(c) + esp for c in t) - esp


def _ajuste(t: str, police, taille: int, maxw: float, esp: float = 0):
    while _larg(t, police(taille), esp) > maxw and taille > 24:
        taille -= 2
    return police(taille)


def _ecrit(im: Image.Image, xy, t: str, f, coul, esp: float = 0, flou: int = 12, force: float = 0.95) -> None:
    """Texte (espacé si besoin) sur une ombre très diffuse, jamais un contour."""
    def trace(d, c):
        x, y = xy
        if not esp:
            d.text((x, y), t, font=f, fill=c); return
        for ch in t:
            d.text((x, y), ch, font=f, fill=c); x += f.getlength(ch) + esp
    m = Image.new("L", im.size); trace(ImageDraw.Draw(m), 255)
    im.paste(Image.new("RGB", im.size, (6, 4, 4)), (0, 0), m.filter(ImageFilter.GaussianBlur(flou)).point(lambda v: min(255, int(v * force))))
    trace(ImageDraw.Draw(im), coul)


def _brume(w: int, h: int, s: float, graine: int, etire: float = 1.0) -> np.ndarray:
    r = np.random.default_rng(graine); o = np.zeros((h, w), np.float32); a, t = 1.0, 0.0
    for _ in range(5):
        n = r.random((max(3, int(h / (s * etire)) + 3), max(3, int(w / s) + 3))).astype(np.float32)
        o += a * cv2.resize(n, (w, h), interpolation=cv2.INTER_CUBIC); t += a; a *= 0.5; s = max(2, s / 2)
    return o / t


def _nb(im: Image.Image) -> np.ndarray:
    """Noir et blanc d'archive : contraste local doux, un peu de netteté."""
    g = cv2.createCLAHE(1.6, (4, 4)).apply(cv2.cvtColor(np.asarray(im.convert("RGB")), cv2.COLOR_RGB2GRAY)).astype(np.float32)
    return np.clip(g + 0.35 * (g - cv2.GaussianBlur(g, (0, 0), 2.5)), 0, 255)


def _ton(g: np.ndarray) -> np.ndarray:
    return g[..., None] * np.array((1, 0.965, 0.90), np.float32)


def _voile(o: np.ndarray, v: np.ndarray, coul=NUIT) -> np.ndarray:
    return o * (1 - v[..., None]) + np.array(coul, np.float32) * v[..., None]


def _pose(g: np.ndarray, s: float, x0: float, y0: float, W: int, H: int, bord=cv2.BORDER_REPLICATE) -> np.ndarray:
    """`g` agrandi `s` fois, coin haut gauche en (x0, y0) ; hors de l'archive, son bord étalé et flouté."""
    k = cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC if s > 1 else cv2.INTER_AREA)
    o = cv2.warpAffine(k, np.float32([[1, 0, x0], [0, 1, y0]]), (W, H), borderMode=bord)
    if bord == cv2.BORDER_CONSTANT:
        return o
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dehors = ((yy < y0) | (yy > y0 + k.shape[0]) | (xx < x0) | (xx > x0 + k.shape[1])).astype(np.float32)
    if dehors.any():
        m = cv2.GaussianBlur(dehors, (0, 0), 24); o = o * (1 - m) + cv2.GaussianBlur(o, (0, 0), 40) * m
    return o


def _fini(o: np.ndarray) -> Image.Image:
    H, W = o.shape[:2]; yy, xx = np.mgrid[0:H, 0:W]
    o = o * (1.04 - 0.42 * ((xx / W - 0.5) ** 2 + (yy / H - 0.5) ** 2))[..., None]
    return Image.fromarray(np.clip(o + np.random.default_rng(2).normal(0, 4.5, (H, W, 1)), 0, 255).astype(np.uint8))


def _maj(t: str) -> str:
    """Capitales, sauf l'exposant des siècles : « XIIIe SIÈCLE », pas « XIIIE »."""
    return re.sub(r"\b([IVX]+)E(?= SIÈCLE)", r"\1e", t.upper())


def _bords(w: int, h: int, x: float, y: float = 0.0) -> np.ndarray:
    """Masque qui adoucit les bords d'une archive (fractions de la largeur et de la hauteur)."""
    a = np.clip(np.minimum(np.arange(w) + 1, w - np.arange(w)) / max(1.0, w * x), 0, 1) if x else np.ones(w)
    b = np.clip(np.minimum(np.arange(h) + 1, h - np.arange(h)) / max(1.0, h * y), 0, 1) if y else np.ones(h)
    m = (b[:, None] * a[None, :]).astype(np.float32)
    return m * m * (3 - 2 * m)


def _coupe(t: str, n: int = 13) -> list[str]:
    """Une ligne choc trop longue passe sur deux lignes équilibrées."""
    mots = t.split()
    if len(t) <= n or len(mots) < 2:
        return [t]
    k = min(range(1, len(mots)), key=lambda i: max(len(" ".join(mots[:i])), len(" ".join(mots[i:]))))
    return [" ".join(mots[:k]), " ".join(mots[k:])]


def _long(archive, decoupe, face, cadre, fond, date, titre, accroche, sous) -> Image.Image:
    W, H = 1920, 1080; yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    o = np.empty((H, W, 3), np.float32); o[:] = (19, 15, 14)
    o += np.exp(-(((xx - 480) / 430) ** 2 + ((yy - 430) / 430) ** 2))[..., None] * np.array((92, 80, 70), np.float32)
    if fond is not None:                                 # seconde archive, fondue dans la brume, à droite et en bas
        g = _nb(fond); h0, w0 = g.shape
        if h0 > 1.2 * w0:                                # statue, personne en pied : entière en largeur, sous le texte
            s = 660 / w0; x0, y0, bx = 1200, 440, 0.30
        else:
            s = max(1160 / w0, 700 / h0); x0, y0, bx = W - 1160 - (w0 * s - 1160) / 2, H - 700 - (h0 * s - 700) / 2, 0.0
        m = _pose(_bords(w0, h0, bx), s, x0, y0, W, H, cv2.BORDER_CONSTANT)
        g = _pose(g, s, x0, y0, W, H, cv2.BORDER_CONSTANT)
        m = np.clip(m, 0, 1) * np.clip((xx - 800) / 420, 0, 1) * np.clip((yy - 400) / 430, 0, 1) * 0.80
        o = o * (1 - m[..., None]) + (g[..., None] * np.array((0.74, 0.60, 0.50), np.float32)) * m[..., None]
    br = _brume(W, H, 330, 21, 0.8)
    b = np.clip((br - 0.40) * 2.6, 0, 1) * np.clip((xx - 420) / 520, 0, 1) * np.exp(-((yy - 520) / 420) ** 2)
    o = o * (1 - 0.30 * b[..., None]) + b[..., None] * np.array((40, 30, 27), np.float32)
    n = _brume(W, H, 240, 31)
    if face:                                             # portrait détouré
        cx, cy, h = 480, 520, 730; s = h / face[2]
        L = _pose(_nb(decoupe), s, cx - face[0] * s, cy - face[1] * s, W, H, cv2.BORDER_CONSTANT)
        A = _pose(np.asarray(decoupe.getchannel("A")).astype(np.float32) / 255 * _bords(*decoupe.size, 0.16), s, cx - face[0] * s, cy - face[1] * s, W, H, cv2.BORDER_CONSTANT)
        A = np.clip(A, 0, 1) * (1 - np.clip((xx - 740 + 260 * (n - 0.5)) / 330, 0, 1) ** 1.2)
    else:                                                # objet, lieu, scène : l'archive entière à gauche
        g = _nb(archive); c = cadre or (0.5, 0.45, 0.9)
        s = max(H / (g.shape[0] * min(1.0, max(c[2], 0.35))), 1180 / g.shape[1], H / g.shape[0])
        x0 = min(0, max(1180 - g.shape[1] * s, 500 - c[0] * g.shape[1] * s)); y0 = min(90, max(H - g.shape[0] * s, H * 0.47 - c[1] * g.shape[0] * s))
        L = _pose(g, s, x0, y0, W, H); A = 1 - np.clip((xx - 640 + 300 * (n - 0.5)) / 430, 0, 1) ** 1.1
    A = A * (1 - 0.75 * np.clip((yy - 820) / 260, 0, 1))
    o = o * (1 - A[..., None]) + _ton(L * 0.92) * A[..., None]
    o = _voile(o, np.clip((xx - 700) / 430, 0, 1) * np.exp(-((yy - 440) / 360) ** 2) * 0.76)
    o = _voile(o, np.clip(1 - yy / 200, 0, 1) * np.clip(1 - (xx - 500) / 800, 0, 1) * 0.85)
    im = _fini(o); X, mw = 905, W - 905 - 80

    lignes = _coupe(titre, 12); f = min((_ajuste(t, _serif, 230, mw) for t in lignes), key=lambda f: f.size)
    y = 235 if len(lignes) < 2 else 150; bas = 0.0
    for t in lignes:
        bb = f.getbbox(t); _ecrit(im, (X - bb[0], y - bb[1]), t, f, CREME, flou=16); y += bb[3] - bb[1] + 30; bas = max(bas, bb[2] - bb[0])
    y += 8; ImageDraw.Draw(im).rectangle((X, y, X + int(bas), y + 7), fill=BRIQUE); y += 44
    if accroche:
        f = _ajuste(accroche, _sans(800, 68), 128, mw, 1); bb = f.getbbox(accroche)
        _ecrit(im, (X, y - bb[1]), accroche, f, (255, 255, 255), 1); y += bb[3] - bb[1] + 36
    if sous:
        _ecrit(im, (X, y), sous, _ajuste(sous, _sans(500, 100), 52, mw), GRIS, flou=8, force=1.0)
    if date:
        _ecrit(im, (64, 50), date, _ajuste(date, _sans(650, 92), 46, 900, 3), CREME, 3, flou=9, force=1.1)
    return im.resize((1280, 720), Image.LANCZOS)


def _short(archive, face, cadre, date, choc, sous) -> Image.Image:
    W, H = 1080, 1920; g = _nb(archive); h, w = g.shape; yy, _ = np.mgrid[0:H, 0:W].astype(np.float32)
    if face:                                             # tout le visage entre le bandeau et la ligne choc
        s = 790 / face[2]; x0, y0 = W / 2 - face[0] * s, 800 - face[1] * s
        if w * s > W:
            x0 = min(0, max(W - w * s, x0))
    else:
        c = cadre or (0.5, 0.5, 0.8); s = max(1000 / (h * min(1.0, max(c[2], 0.35))), W / w)
        x0, y0 = min(0, max(W - w * s, W / 2 - c[0] * w * s)), 800 - c[1] * h * s
        y0 = min(386, y0) if h * s < 1500 else min(240, y0); y0 = max(y0, min(386, 1420 - h * s))
    o = _ton(_pose(g, s, x0, y0, W, H) * 0.90)
    v = np.clip((yy - 960) / 420, 0, 1); o = _voile(o, v * v * (3 - 2 * v) * 0.90, (11, 9, 9))
    o = _voile(o, np.clip(1 - (yy - 120) / 420, 0, 1) * 0.62, (11, 9, 9))
    im = _fini(o)
    if date:
        ImageDraw.Draw(im).rectangle((0, 268, W, 386), fill=BRIQUE)
        f = _ajuste(date, _sans(750, 96), 66, W - 160, 5); bb = f.getbbox("H"); d = ImageDraw.Draw(im)
        x, y = (W - _larg(date, f, 5)) / 2, 268 + (118 - (bb[3] - bb[1])) / 2 - bb[1]
        for ch in date:
            d.text((x, y), ch, font=f, fill=(255, 255, 255)); x += f.getlength(ch) + 5
    lignes = _coupe(choc); fs = [_ajuste(t, _sans(900, 74), 190, W - 130) for t in lignes]
    haut = sum(f.getbbox(t)[3] - f.getbbox(t)[1] + 26 for f, t in zip(fs, lignes))
    y = min(1300, 1545 - haut)
    for f, t in zip(fs, lignes):
        bb = f.getbbox(t); _ecrit(im, ((W - f.getlength(t)) / 2, y - bb[1]), t, f, CREME, flou=14); y += bb[3] - bb[1] + 26
    y += 16
    if sous:
        f = _ajuste(sous, _sans(650, 88), 58, W - 150, 2); bb = f.getbbox("H")
        _ecrit(im, ((W - _larg(sous, f, 2)) / 2, y - bb[1]), sous, f, OR_DOUX, 2); y += bb[3] - bb[1] + 36
    ImageDraw.Draw(im).rectangle((W / 2 - 150, y, W / 2 + 150, y + 5), fill=OR_DOUX)
    return im


def compose(fmt: str, scene: np.ndarray, archive: Image.Image | None, date: str, lignes: list[str],
            visage=None, cadre=None, fond: Image.Image | None = None) -> np.ndarray:
    """La miniature (RGB) : 1080 x 1920 (Short) ou 1280 x 720 (long). `lignes` : Short, [ligne choc, sous-ligne] ; long,
    [titre, accroche, sous-titre]. `visage` : [cx, cy, h] de la tête en fractions de l'archive (sinon trouvée dans la
    silhouette) ; False : pas de portrait. `cadre` : [cx, cy, h] d'une scène. `scene` : l'image de la vidéo, faute d'archive."""
    if archive is None:
        archive, cadre, visage = Image.fromarray(np.clip(scene, 0, 255).astype(np.uint8)), (0.5, 0.5, 1.0), False
    archive = archive.convert("RGB"); decoupe = face = None
    if visage is not False:
        try:
            decoupe = detoure(archive)
        except Exception as e:   # noqa: BLE001 : hors ligne, modèle illisible : l'archive entière suffit
            print(f"   ⚠️ détourage indisponible ({type(e).__name__}) : miniature avec l'archive entière")
        if decoupe is not None:
            archive = archive.resize(decoupe.size, Image.LANCZOS)
        if visage:
            face = (visage[0] * archive.width, visage[1] * archive.height, visage[2] * archive.height)
        elif decoupe is not None:
            face = tete(decoupe)
    t = [str(x) for x in lignes] + ["", "", ""]
    if fmt == "short":
        im = _short(archive, face, cadre, _maj(date).replace("·", "•"), t[0].upper(), t[1].upper())
    else:
        im = _long(archive, decoupe, face if decoupe is not None else None, cadre, fond, _maj(date), t[0].upper(), t[1].upper(), t[2])
    return np.asarray(im)
