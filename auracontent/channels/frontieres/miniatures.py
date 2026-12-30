"""Miniatures « une idée » (30/12/2026, demande du créateur d'après les conseils de YouTube Studio) : un sujet, 2 à 4 mots,
une lumière. Prend la suite de affiche.py quand le plan porte `"miniature_style"` ; les épisodes d'avant gardent la leur.

plan.json :
  "miniature": ["PLUTÔT LA CENDRE"]          un seul texte, 2 à 4 mots
  "miniature_style"   long : "affiche" (sujet au centre, texte en haut), "droite" (sujet à droite, texte à gauche),
                      "gauche" (l'inverse) ; Short : "visage" (gros plan, texte dessous), "scene" (archive entière)
  "miniature_accent": "CENDRE"               facultatif : le mot en couleur (un « ? » final l'est toujours)
  "miniature_lueur"   "chaude" (défaut), "rouge", "feu" (braises : seulement si l'histoire parle d'un feu)
  "miniature_decor"   {"prompt": "...", "seed": 3}   facultatif : décor généré par IA (lieu, matière, ciel ; jamais une
                      personne), derrière le sujet. Sans réponse du service gratuit : fond peint par le moteur.
  "miniature_y"       Short « scene » : hauteur du texte (0 à 1, défaut 0.29), pour ne couvrir aucun visage

Le visage d'une personne réelle est celui de l'archive : détouré et éclairé sur ses bords, jamais redessiné par une IA."""
from __future__ import annotations

import io
import re
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from . import affiche as A

SINCE = "2026-12-31"                      # épisodes datés de ce jour ou après : style obligatoire (lint)
STYLES = {"long": ("affiche", "droite", "gauche"), "short": ("visage", "scene")}
LUEURS = {"chaude": (226, 132, 58), "rouge": (190, 44, 40), "feu": (255, 112, 30)}
ROUGE = (184, 58, 44)
MOTS = (2, 4)
DECOR = "miniature_decor"                 # img/miniature_decor.jpg


def mots(texte: str) -> int:
    return len([m for m in texte.split() if any(c.isalnum() for c in m)])


def problemes(plan: dict, precedent: dict | None = None) -> list[str]:
    """Ce qui ne va pas dans la miniature du plan ; `precedent` : l'épisode d'avant, du même format."""
    from .reconstitutions import FAUX_WORDS, HUMAIN, INTERDITS_REALISTE
    fmt = plan.get("format", "short"); styles = STYLES.get(fmt, STYLES["short"]); out = []
    rows = [str(x) for x in plan.get("miniature") or [] if str(x).strip()]
    if len(rows) != 1 or not MOTS[0] <= mots(rows[0]) <= MOTS[1]:
        out.append(f"\"miniature\" : un seul texte de {MOTS[0]} à {MOTS[1]} mots (« PLUTÔT LA CENDRE »), sans date ni sous-ligne")
    st = plan.get("miniature_style")
    if st not in styles:
        out.append(f"\"miniature_style\" : {' ou '.join(styles)} (docs/frontieres.md, « Miniature personnalisée »)")
    elif fmt == "long" and precedent and precedent.get("miniature_style") == st:
        out.append(f"composition « {st} » déjà prise par l'épisode long précédent : change-la, les vidéos ne doivent pas être interchangeables")
    if plan.get("miniature_lueur", "chaude") not in LUEURS:
        out.append(f"\"miniature_lueur\" : {', '.join(LUEURS)}")
    acc = str(plan.get("miniature_accent") or "").upper()
    if acc and rows and acc not in rows[0].upper().split():
        out.append(f"\"miniature_accent\" « {acc} » n'est pas un mot de la miniature")
    dec = plan.get("miniature_decor")
    if dec is not None:
        p = str(dec.get("prompt", "") if isinstance(dec, dict) else "").lower()
        bad = [w for w in (*INTERDITS_REALISTE, *FAUX_WORDS) if f" {w} " in f" {p.replace(',', ' ')} "]
        if not p.strip():
            out.append("\"miniature_decor\" : {\"prompt\": \"…\"} décrit un lieu, une matière ou un ciel, en anglais")
        elif bad or HUMAIN.search(p):
            out.append("\"miniature_decor\" : un décor sans personne ni fausse archive ("
                       f"« {bad[0] if bad else HUMAIN.search(p)[0]} ») ; le héros vient de l'archive")
    return out


def decor(episode: Path, plan: dict) -> Image.Image | None:
    """Le décor généré (Cloudflare, gratuit), gardé dans img/ ; None sans demande ou sans réponse."""
    d = plan.get("miniature_decor")
    if not isinstance(d, dict) or not d.get("prompt"):
        return None
    f = episode / "img" / f"{DECOR}.jpg"
    if not f.exists():
        from . import reconstitutions as R
        fiche = {"prompt": f"{d['prompt']}, dark moody background, large empty areas", "style": "realiste"}
        try:
            data = R.generate_one(R.full_prompt(fiche), int(d.get("seed", 7)), model=R.MODEL_REALISTE)
        except R.Indisponible as e:
            print(f"   ⚠️ décor de miniature indisponible ({e}) : fond du moteur")
            return None
        f.parent.mkdir(exist_ok=True); Image.open(io.BytesIO(data)).convert("RGB").save(f, quality=92)
    return Image.open(f).convert("RGB")


def _couvre(im: Image.Image, W: int, H: int) -> np.ndarray:
    s = max(W / im.width, H / im.height); im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    return np.asarray(im.crop((x, y, x + W, y + H))).astype(np.float32)


def _fond(W: int, H: int, cx: float, cy: float, coul, dec: Image.Image | None, feu: bool) -> np.ndarray:
    """Nuit et brume, une lueur derrière le sujet ; le décor généré, assombri et flou, si on l'a."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    if dec is not None:
        o = cv2.GaussianBlur(_couvre(dec, W, H), (0, 0), 5) * 0.50 + np.array(A.NUIT, np.float32) * 0.5
    else:
        o = np.empty((H, W, 3), np.float32); o[:] = (20, 18, 20)
        o += A._brume(W, H, 330, 21, 0.8)[..., None] * np.array((26, 23, 24), np.float32)
    r = min(W, H)
    g = np.exp(-(((xx - cx) / (0.62 * r)) ** 2 + ((yy - cy) / (0.52 * r)) ** 2))[..., None]
    o += g * np.array(coul, np.float32) * (0.42 if feu else 0.34)
    if feu:                                              # chaleur qui monte du bas, braises
        b = np.clip((yy - 0.45 * H) / (0.55 * H), 0, 1)[..., None] * A._brume(W, H, 150, 5, 2.2)[..., None]
        o += b * np.array(coul, np.float32) * 0.50
        rg = np.random.default_rng(11); m = Image.new("L", (W, H)); d = ImageDraw.Draw(m)
        for _ in range(85):
            x, y, t = rg.uniform(0, W), rg.uniform(0.18, 1) * H, rg.uniform(1.5, 5.5); a = rg.uniform(-0.6, 0.6)
            d.line((x, y, x + a * 4 * t, y - 4 * t), fill=int(rg.uniform(120, 255)), width=max(2, int(t)))
        e = np.asarray(m).astype(np.float32)
        o += (np.maximum(e, 2.2 * cv2.GaussianBlur(e, (0, 0), 9)) / 255)[..., None] * np.array((255, 170, 90), np.float32)
    return o


def _pose_sujet(o: np.ndarray, rgba: Image.Image, s: float, x0: float, y0: float, coul, objet: bool, cote: int) -> np.ndarray:
    """Le sujet détouré, tel que l'archive le montre : noir et blanc chaud, ses contours pris par la lueur."""
    H, W = o.shape[:2]; yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    al = np.asarray(rgba.getchannel("A")).astype(np.float32) / 255
    al = np.clip((cv2.GaussianBlur(al, (0, 0), 1.2) - 0.35) / 0.5, 0, 1)
    g = A._pose(A._nb(rgba), s, x0, y0, W, H, cv2.BORDER_CONSTANT)
    m = np.clip(A._pose(al, s, x0, y0, W, H, cv2.BORDER_CONSTANT), 0, 1)
    c = np.array(coul, np.float32) / 255
    ton = np.array((1.10, 0.80, 0.55) if objet else (1, 0.955, 0.88), np.float32)
    L = 255 * (np.clip(g, 0, 255) / 255)[..., None] ** 1.12 * ton
    dehors = cv2.GaussianBlur(1 - m, (0, 0), 16)         # forte au bord de la silhouette, nulle au milieu
    sens = np.clip(0.55 + cote * (xx - (x0 + rgba.width * s / 2)) / (0.9 * W), 0.15, 1)
    L = L + (np.clip(dehors * 1.9 - 0.10, 0, 1) * sens)[..., None] * (60 + 0.9 * g[..., None]) * c * 1.5
    m = m * (1 - 0.80 * np.clip((yy - 0.82 * H) / (0.18 * H), 0, 1))
    ombre = cv2.GaussianBlur(m, (0, 0), 34) * 0.55
    o = o * (1 - ombre[..., None] * (1 - m[..., None]))
    return o * (1 - m[..., None]) + L * m[..., None]


def _lignes(texte: str, n: int) -> list[str]:
    """Le texte en `n` lignes au plus, équilibrées ; un « ? » ou « ! » reste avec son mot."""
    ms: list[str] = []
    for m in texte.split():
        if ms and not any(c.isalnum() for c in m):
            ms[-1] += "\u00a0" + m
        else:
            ms.append(m)
    if n < 2 or len(ms) < 2:
        return [" ".join(ms)]
    best = None
    for k in range(1, len(ms)):
        for reste in ([[ms[k:]]] if n == 2 else [[ms[k:]]] + [[ms[k:j], ms[j:]] for j in range(k + 1, len(ms))]):
            ls = [" ".join(x) for x in [ms[:k], *reste]]
            v = max(map(len, ls))
            if best is None or v < best[0]:
                best = (v, ls)
    return best[1]


def _texte(im: Image.Image, lignes: list[str], police, taille: int, maxw: int, x: float, y: float, accent: str, coul,
           centre: bool) -> tuple[int, int, int]:
    """Écrit les lignes à la même taille ; rend (gauche, droite, bas) de la dernière."""
    f = min((A._ajuste(t, police, taille, maxw) for t in lignes), key=lambda f: f.size)
    b0 = f.getbbox("H"); hl = b0[3] - b0[1]; d = ImageDraw.Draw(im); g = dr = 0
    for t in lignes:
        lg = f.getlength(t); xl = x - lg / 2 if centre else x; g, dr = int(xl), int(xl + lg)
        A._ecrit(im, (xl, y - b0[1]), t, f, A.CREME, flou=18)
        for m in re.finditer(r"[^\s\u00a0]+", t):              # le mot (ou le « ? ») en couleur, par-dessus
            if m[0] == "?" or (accent and m[0] == accent):
                d.text((xl + f.getlength(t[:m.start()]), y - b0[1]), m[0], font=f, fill=coul)
        y += int(hl * 1.32)
    return g, dr, int(y - hl * 0.30)


def compose(fmt: str, archive: Image.Image, texte: str, style: str, accent: str = "", lueur: str = "chaude", visage=None,
            decor_im: Image.Image | None = None, y_texte: float | None = None, cadre=None) -> np.ndarray:
    """La miniature (RGB), 1280 x 720 (long) ou 1080 x 1920 (Short)."""
    long = fmt == "long"; W, H = (1920, 1080) if long else (1080, 1920)
    texte, accent, coul = A._maj(texte.strip()), A._maj(accent.strip()), LUEURS[lueur]
    archive = archive.convert("RGB"); dec = face = None
    if style != "scene":
        try:
            dec = A.detoure(archive)
        except Exception as e:   # noqa: BLE001 : hors ligne, modèle illisible : l'archive entière suffit
            print(f"   ⚠️ détourage indisponible ({type(e).__name__}) : miniature avec l'archive entière")
    if dec is not None:
        if visage:
            face = (visage[0] * dec.width, visage[1] * dec.height, visage[2] * dec.height)
        elif visage is not False:
            face = A.tete(dec)
        a = np.asarray(dec.getchannel("A")) > 128
        if not 0.04 < a.mean() < 0.93:
            dec = face = None
    cx = W / 2 if style in ("affiche", "visage", "scene") else W * (0.735 if style == "droite" else 0.265)
    if dec is None:                                      # scène, carte, foule : l'archive plein cadre, assombrie sous le texte
        g = A._nb(archive); h, w = g.shape; c = cadre or (0.5, 0.5, 1.0)
        if long:
            s = max(W / w, H / h); x0, y0 = (W - w * s) / 2, min(0, max(H - h * s, H * 0.5 - c[1] * h * s))
        else:                                            # Short : la scène tient au-dessus du quart bas, laissé libre
            s = max(W / w, 1250 / h); x0 = min(0, max(W - w * s, W / 2 - c[0] * w * s)); y0 = min(200, 1450 - h * s)
        o = A._ton(A._pose(g, s, x0, y0, W, H) * 0.80)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); bord = xx / W if style != "gauche" else 1 - xx / W
        o = o * (1 + (np.clip(bord - 0.55, 0, 1) * 1.6)[..., None] * (np.array(coul, np.float32) / 128 - 1))
        if not long:
            o = A._voile(o, np.clip((yy - 1230) / 260, 0, 1) * 0.97); o = A._voile(o, np.clip(1 - yy / 300, 0, 1) * 0.85)
        elif style == "affiche":
            o = A._voile(o, np.clip(1 - yy / 520, 0, 1) * 0.92)
        else:
            o = A._voile(o, np.clip(1.25 - np.abs(xx - (W - cx)) / 620, 0, 1) * 0.80)
    else:
        if face:
            hv = (560 if style == "affiche" else 620) if long else 800
            cy = (700 if style == "affiche" else 480) if long else 660
            s = hv / face[2]; x0, y0 = cx - face[0] * s, cy - face[1] * s
            y0 = max(y0, H - dec.height * s) if long and dec.height * s > H * 0.5 else y0
        else:                                            # objet : entier, le plus grand possible, à côté du texte
            ys, xs = np.nonzero(np.asarray(dec.getchannel("A")) > 128)
            bw, bh = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
            mw, mh, y1 = ((800, 960, 1020) if style != "affiche" else (1200, 760, 1050)) if long else (940, 1000, 1130)
            s = min(mw / bw, mh / bh); x0 = cx - (xs.min() + bw / 2) * s; y0 = y1 - (ys.min() + bh) * s
            cy = y1 - bh * s / 2
        o = _fond(W, H, cx, cy, coul, decor_im, lueur == "feu")
        o = _pose_sujet(o, dec, s, x0, y0, coul, not face, -1 if style == "gauche" else 1)
        if not long:
            yy = np.arange(H, dtype=np.float32)[:, None] * np.ones((1, W), np.float32)
            o = A._voile(o, np.clip((yy - 980) / 380, 0, 1) * 0.95)
        elif style == "affiche":
            yy = np.arange(H, dtype=np.float32)[:, None] * np.ones((1, W), np.float32)
            o = A._voile(o, np.clip(1 - yy / 380, 0, 1) * 0.55)
        else:                                            # le côté du texte s'assombrit : l'épaule ne passe pas dessous
            xx = np.arange(W, dtype=np.float32)[None, :] * np.ones((H, 1), np.float32)
            u = xx if style == "gauche" else W - xx
            o = A._voile(o, np.clip((u - 800) / 320, 0, 1) * 0.72)
    im = A._fini(o); rouge = A.OR_DOUX if lueur == "feu" else ROUGE      # le rouge se perd sur un feu
    if long:
        if style == "affiche":
            _texte(im, _lignes(texte, 1), A._serif, 250, W - 220, W / 2, 95, accent, rouge, True)
        else:
            ls = _lignes(texte, 3 if mots(texte) > 2 else 2); f = min((A._ajuste(t, A._serif, 260, 940) for t in ls), key=lambda f: f.size)
            b = f.getbbox("H"); haut = len(ls) * (b[3] - b[1]) * 1.32
            _texte(im, ls, A._serif, f.size, 940, 100 if style == "droite" else W - 1040, max(80, 510 - haut / 2), accent, rouge, False)
        return np.asarray(im.resize((1280, 720), Image.LANCZOS))
    ls = _lignes(texte, 2)
    y = H * (y_texte if y_texte is not None else 0.29) if dec is None else 1130
    g, dr, bas = _texte(im, ls, A._sans(900, 74), 200, W - 110, W / 2, y, accent, A.OR_DOUX, True)
    if dec is not None:
        ImageDraw.Draw(im).rectangle((max(g, 120), bas + 14, min(dr, W - 120), bas + 34), fill=A.BRIQUE)
    return np.asarray(im)
