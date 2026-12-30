"""Miniatures « une idée » (30/12/2026, demande du créateur d'après les conseils de YouTube Studio) : un sujet, 2 à 4 mots,
une lumière. Prend la suite de affiche.py quand le plan porte `"miniature_style"` ; les épisodes d'avant gardent la leur.

plan.json :
  "miniature": ["PLUTÔT LA CENDRE"]          long : un seul texte, 2 à 4 mots ; Short : 1 à 3 lignes, 8 mots au plus
                                             (["QUI A TRACÉ", "LES FRONTIÈRES", "DE L'AFRIQUE ?"])
  "miniature_idee": "Des Européens ont tracé les frontières de l'Afrique"   Short : ce qu'un inconnu comprend en la voyant seule
  "miniature_couleurs": ["blanc", "bande", "or"]   Short « recit » et « libre » : une par ligne (bande : blanc sur rouge)
  "miniature_date": "1884"                   Short « recit » et « libre », facultatif : étiquette rouge collée au titre
  "miniature_style"   long : "affiche" (sujet au centre, texte en haut), "droite" (sujet à droite, texte à gauche),
                      "gauche" (l'inverse)
                      Short : "visage" (gros plan, texte dessous), "scene" (l'archive entière), "geant" (mots géants derrière la
                      tête), "bord" (demi-visage au bord, mots empilés), "trio" (2 ou 3 archives en colonnes,
                      `"miniature_images": ["a", "b", "c"]`), "objet" (texte en haut, objet éclairé dessous), "recit" (deux images, l'une au-dessus et
                      l'autre au-dessous du texte : `"miniature_images": ["conference", "@carte"]`)
                      « @carte » : l'Afrique en papier et ses frontières sous une règle, dessinée ; « @afrique » : sans règle
  "miniature_style": "libre"                 le réalisateur compose lui-même (Short ou long), selon l'histoire :
     "miniature_calques": [                    du fond vers l'avant ; x, y, taille en fractions de l'image
        {"image": "foule", "plein": true, "ombre": 0.5},                       archive plein cadre, assombrie
        {"image": "roi", "x": 0.7, "y": 0.4, "taille": 0.45, "lumiere": "rouge"},   sujet détouré : x, y = centre de la tête
                                                                               (ou de l'objet), taille = sa hauteur
        {"image": "lettre", "x": 0.25, "y": 0.7, "taille": 0.4, "detoure": false}],  photo posée, bords fondus
     "miniature_texte": {"x": 0.5, "y": 0.62, "taille": 0.09, "lignes": 2, "aligne": "centre", "police": "sans", "trait": true}
     Le moteur garde l'identité : noir et blanc chaud, crème, brique et or, polices, grain, ombres.
  "miniature_photos": ["foule", "palais"]    long : 1 à 3 autres archives de la vidéo, fondues derrière le sujet
  "miniature_accent": "CENDRE"               facultatif : le mot en couleur (un « ? » final l'est toujours)
  "miniature_lueur"   "chaude" (défaut), "rouge", "feu" (braises : seulement si l'histoire parle d'un feu)
  "miniature_decor"   {"prompt": "...", "seed": 3}   facultatif : décor généré par IA (lieu, matière, ciel ; jamais une
                      personne), derrière le sujet. Sans réponse du service gratuit : fond peint par le moteur.
  "miniature_ia"      {"salle": {"prompt": "diplomats around a long table, huge map on the wall, 1880s", "seed": 3}} : images
                      créées par IA pour la miniature (Cloudflare, gratuit) ; leur clé s'emploie partout où l'on met une
                      archive (calques, `miniature_images`, `miniature_photos`). Scènes, foules, batailles, objets, lieux ; les gens
                      sont anonymes, de dos, de loin ou en silhouette. "format" : "portrait", "carre" ou "paysage"
  "miniature_y"       Short « scene » : hauteur du texte (0 à 1, défaut 0.17), pour ne couvrir aucun visage

Le visage d'une personne réelle est celui de l'archive : détouré et éclairé sur ses bords, jamais redessiné par une IA."""
from __future__ import annotations

import io
import re
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from . import affiche as A

SINCE = "2026-12-31"                      # épisodes datés de ce jour ou après : style obligatoire (lint)
STYLES = {"long": ("affiche", "droite", "gauche", "libre"), "short": ("visage", "scene", "geant", "bord", "trio", "objet", "recit", "libre")}
DESSINS = ("@carte", "@afrique")
COULEURS = {"blanc": (255, 252, 246), "bande": (255, 252, 246), "or": (222, 178, 92), "rouge": (214, 50, 44)}
HAUT = 340                                # Short : aucun texte au-dessus (recadré ou couvert par YouTube : la date en haut ne se voyait pas)
SANG = (168, 20, 24)                       # bande peinte des Shorts « recit » et « libre »
ECART = {"long": 1, "short": 3}         # composition différente des n épisodes précédents du même format
LUEURS = {"chaude": (226, 132, 58), "rouge": (190, 44, 40), "feu": (255, 112, 30)}
ROUGE = (184, 58, 44)
MOTS = (2, 4)
FORMATS_IA = {"portrait": (1088, 1920), "carre": (1088, 1088), "paysage": (1920, 1088)}
# une miniature n'est ni une fausse archive, ni un faux portrait du héros, ni une image violente
REFUS_IA = ("portrait", "face", "close-up", "corpse", "dead body", "bodies", "blood", "execution", "hanging", "lynching", "massacre",
            "torture", "slave", "slaves", "child", "children")
GENS = re.compile(r"\b(men|man|women|woman|people|person|crowds?|diplomats?|soldiers?|warriors?|army|armies|kings?|queens?|officers?|"
                  r"rulers?|villagers?|workers?|horsemen|riders?|figures?|silhouettes?|hands?|leaders?|merchants?)\b", re.I)
DECOR = "miniature_decor"                 # img/miniature_decor.jpg


def mots(texte: str) -> int:
    return len([m for m in texte.split() if any(c.isalnum() for c in m)])


def problemes(plan: dict, precedents: list[dict] | None = None) -> list[str]:
    """Ce qui ne va pas dans la miniature du plan ; `precedents` : les épisodes d'avant, du même format."""
    from .reconstitutions import FAUX_WORDS, HUMAIN, INTERDITS_REALISTE
    fmt = plan.get("format", "short"); styles = STYLES.get(fmt, STYLES["short"]); out = []
    rows = [str(x) for x in plan.get("miniature") or [] if str(x).strip()]
    if fmt == "short":
        if not 1 <= len(rows) <= 3 or not 2 <= mots(" ".join(rows)) <= 8:
            out.append("\"miniature\" : 1 à 3 lignes, 2 à 8 mots en tout, comprises sans le titre (« QUI A TRACÉ / LES FRONTIÈRES / DE L'AFRIQUE ? »)")
        if mots(str(plan.get("miniature_idee") or "")) < 5:
            out.append("\"miniature_idee\" : la phrase qu'un inconnu dirait en voyant la miniature seule ; si elle ne raconte pas l'histoire, change la miniature")
        coul = plan.get("miniature_couleurs")
        if coul is not None and (len(coul) != len(rows) or set(coul) - set(COULEURS)):
            out.append(f"\"miniature_couleurs\" : une par ligne, parmi {', '.join(COULEURS)}")
        if len(str(plan.get("miniature_date") or "")) > 12:
            out.append("\"miniature_date\" : 12 signes au plus (« 1884 »)")
    elif len(rows) != 1 or not MOTS[0] <= mots(rows[0]) <= MOTS[1]:
        out.append(f"\"miniature\" : un seul texte de {MOTS[0]} à {MOTS[1]} mots (« PLUTÔT LA CENDRE »), sans date ni sous-ligne")
    st = plan.get("miniature_style")
    if st not in styles:
        out.append(f"\"miniature_style\" : {' ou '.join(styles)} (docs/frontieres.md, « Miniature personnalisée »)")
    elif st != "libre" and st in [h.get("miniature_style") for h in (precedents or [])[-ECART.get(fmt, 1):]]:
        libres = [s for s in styles if s not in [h.get("miniature_style") for h in precedents[-ECART.get(fmt, 1):]]]
        out.append(f"composition « {st} » déjà prise par un des {ECART.get(fmt, 1)} épisodes précédents : prends {', '.join(libres)}")
    if st == "trio" and not 2 <= len(set(plan.get("miniature_images") or [])) <= 3:
        out.append("\"trio\" : \"miniature_images\", 2 ou 3 archives différentes de \"images\"")
    cal = plan.get("miniature_calques") or []
    if st == "libre":
        ok = isinstance(cal, list) and 1 <= len(cal) <= 5 and all(isinstance(c, dict) and c.get("image") for c in cal)
        if not ok:
            out.append("\"libre\" : \"miniature_calques\", 1 à 5 calques avec leur \"image\", du fond vers l'avant")
        for c in cal if ok else []:
            if not c.get("plein") and not all(isinstance(c.get(k), (int, float)) and 0 <= c[k] <= 1.6 for k in ("x", "y", "taille")):
                out.append(f"calque « {c['image']} » : x, y et taille en fractions de l'image (0 à 1), ou \"plein\": true")
            if c.get("lumiere", "chaude") not in LUEURS:
                out.append(f"calque « {c['image']} » : lumiere = {', '.join(LUEURS)}")
        if precedents and cal and cal == precedents[-1].get("miniature_calques"):
            out.append("mêmes calques que l'épisode précédent : compose pour cette histoire")
    photos = plan.get("miniature_photos") or []
    if fmt == "long":                                    # la miniature montre plusieurs photos de la vidéo (créateur, 30/12/2026)
        vues = {c.get("image") for c in cal if isinstance(c, dict)} if st == "libre" else set(photos) - {plan.get("miniature_image")}
        if st == "libre" and len(vues) < 2 or st != "libre" and not 1 <= len(vues) <= 3:
            out.append("long : montre d'autres photos de la vidéo, \"miniature_photos\" (1 à 3 archives, autres que le sujet), "
                       "ou au moins 2 archives dans les calques")
    connues = {**(plan.get("images") or {}), **(plan.get("reconstitutions") or {}), **dict.fromkeys(DESSINS), **(plan.get("miniature_ia") or {})}
    perdues = [k for k in [*photos, *(c.get("image") for c in cal if isinstance(c, dict))] if k and k not in connues]
    if perdues:
        out.append(f"miniature : absentes de \"images\" : {', '.join(map(str, perdues))}")
    if st == "recit" and len(plan.get("miniature_images") or []) != 2:
        out.append("\"recit\" : \"miniature_images\", l'image du haut puis celle du bas")
    from .timeline import _sans_accents
    noms = {w for t in [plan.get("header", ""), *(e.get("qui", "") for e in (plan.get("paroles") or {}).values() if isinstance(e, dict))]
            for w in re.findall(r"[a-z]{4,}", _sans_accents(str(t)))}
    for k, e in (plan.get("miniature_ia") or {}).items():
        p = _sans_accents(str(e.get("prompt", "") if isinstance(e, dict) else ""))
        if len(p.split()) < 4:
            out.append(f"miniature_ia « {k} » : un \"prompt\" en anglais qui décrit la scène"); continue
        bad = [w for w in (*REFUS_IA, *FAUX_WORDS) if re.search(rf"\b{re.escape(w)}\b", p)]
        if bad:
            out.append(f"miniature_ia « {k} » : « {bad[0]} » refusé (ni faux portrait, ni fausse archive, ni violence)")
        if set(re.findall(r"[a-z]{4,}", p)) & noms:
            out.append(f"miniature_ia « {k} » : pas de personne nommée ; le visage du héros vient de l'archive, l'IA fait la scène autour")
        if e.get("format", "portrait") not in FORMATS_IA:
            out.append(f"miniature_ia « {k} » : format = {', '.join(FORMATS_IA)}")
        if k in (plan.get("images") or {}):
            out.append(f"miniature_ia « {k} » : cette clé est déjà une archive de \"images\"")
    absentes = [k for k in plan.get("miniature_images") or [] if k not in connues]
    if absentes:
        out.append(f"\"miniature_images\" : absentes de \"images\" : {', '.join(absentes)}")
    if plan.get("miniature_lueur", "chaude") not in LUEURS:
        out.append(f"\"miniature_lueur\" : {', '.join(LUEURS)}")
    acc = str(plan.get("miniature_accent") or "").upper()
    if acc and rows and acc not in " ".join(rows).upper().split():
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


def image_ia(episode: Path, plan: dict, cle: str) -> Image.Image | None:
    """L'image créée par IA pour la miniature, gardée dans build/ ; second modèle gratuit en secours, None si rien ne répond."""
    import hashlib

    from . import reconstitutions as R
    e = plan["miniature_ia"][cle]; seed = int(e.get("seed", 1))
    gens = ("anonymous people seen from behind, from afar or in silhouette, no recognizable face" if GENS.search(e["prompt"])
            else "nobody, no people")
    prompt = (f"{e['prompt'].strip().rstrip('.')}, {gens}. Cinematic documentary illustration, dramatic low-key lighting, strong focal point, "
              "simple readable composition, muted colours, accurate period details, no text, no letters, no logo, no watermark")[:2048]
    f = episode / "build" / "miniature_ia" / f"{cle}-{hashlib.sha1(f'{prompt}{seed}'.encode()).hexdigest()[:8]}.jpg"
    if not f.exists():
        data = None
        for modele in (R.MODEL_REALISTE, R.MODEL):
            try:
                data = R.generate_one(prompt, seed, model=modele, taille=FORMATS_IA[e.get("format", "portrait")]); break
            except R.Indisponible as x:
                print(f"   ⚠️ image IA « {cle} », {modele.rsplit('/', 1)[-1]} : {x}")
        if data is None:
            return None
        f.parent.mkdir(parents=True, exist_ok=True); Image.open(io.BytesIO(data)).convert("RGB").save(f, quality=93)
    return Image.open(f).convert("RGB")


def _couvre(im: Image.Image, W: int, H: int) -> np.ndarray:
    s = max(W / im.width, H / im.height); im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    return np.asarray(im.crop((x, y, x + W, y + H))).astype(np.float32)


def _photos(W: int, H: int, ims: list[Image.Image]) -> np.ndarray:
    """Les autres photos de la vidéo côte à côte, noir et blanc chaud, chacune fondue dans la suivante."""
    n = len(ims); o = np.zeros((H, W, 3), np.float32); xx = np.mgrid[0:H, 0:W][1].astype(np.float32); lw = W / n; f = 130
    for i, im in enumerate(ims):
        g = int(max(0, i * lw - f)); d = int(min(W, (i + 1) * lw + f))
        c = _couvre(Image.fromarray(np.clip(A._nb(im), 0, 255).astype(np.uint8)).convert("RGB"), d - g, H)[..., 0]
        m = np.ones((H, W), np.float32)
        if i:
            m *= np.clip((xx - (i * lw - f)) / (2 * f), 0, 1)
        o[:, g:d] = o[:, g:d] * (1 - m[:, g:d, None]) + c[..., None] * np.array((1.0, 0.90, 0.78), np.float32) * m[:, g:d, None]
    return o


def _fond(W: int, H: int, cx: float, cy: float, coul, dec: Image.Image | None, feu: bool,
          photos: list[Image.Image] | None = None) -> np.ndarray:
    """Nuit et brume, une lueur derrière le sujet ; le décor généré, assombri et flou, si on l'a."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    if photos:                                           # l'histoire derrière le héros : on la reconnaît, le texte reste lisible
        o = _photos(W, H, photos) * 0.50 + np.array(A.NUIT, np.float32) * 0.5
    elif dec is not None:
        o = cv2.GaussianBlur(_couvre(dec, W, H), (0, 0), 5) * 0.50 + np.array(A.NUIT, np.float32) * 0.5
    else:
        o = np.empty((H, W, 3), np.float32); o[:] = (20, 18, 20)
        o += A._brume(W, H, 330, 21, 0.8)[..., None] * np.array((26, 23, 24), np.float32)
    r = min(W, H)
    g = np.exp(-(((xx - cx) / (0.62 * r)) ** 2 + ((yy - cy) / (0.52 * r)) ** 2))[..., None]
    o += g * np.array(coul, np.float32) * (0.42 if feu else 0.34) * (0.45 if photos else 1)
    if feu:                                              # chaleur qui monte du bas, braises
        b = np.clip((yy - 0.45 * H) / (0.55 * H), 0, 1)[..., None] * A._brume(W, H, 150, 5, 2.2)[..., None]
        o += b * np.array(coul, np.float32) * (0.22 if photos else 0.50)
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
    if "\n" in texte:                                    # lignes choisies par le réalisateur
        return [x.strip() for r in texte.split("\n") if (x := re.sub(r" ([?!])", "\u00a0\\1", r)).strip()]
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


def dessin(nom: str, W: int = 1080, H: int = 1000) -> Image.Image:
    """L'Afrique découpée dans du papier, ses frontières d'aujourd'hui à l'encre, une règle posée dessus (« @carte »)."""
    import json

    from config.settings import ASSETS_DIR
    lit = lambda f: json.loads((ASSETS_DIR / "frontieres" / f).read_text(encoding="utf-8"))     # noqa: E731
    S = 2; w, h = W * S, H * S; r = np.random.default_rng(4)
    veines = cv2.resize(r.normal(0, 1, (h // 5, 14)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    bois = np.array((44, 33, 26), np.float32) + veines[..., None] * np.array((7, 6, 5), np.float32)
    k = h * 0.98 / 74; P = lambda c: [(w * 0.47 + (x - 17.5) * k, h * 0.50 - (y - 1.5) * k) for x, y in c]     # noqa: E731
    m = Image.new("L", (w, h)); d = ImageDraw.Draw(m)
    for t in lit("afrique.json"):
        d.polygon(P(t), fill=255)
    a = np.asarray(m).astype(np.float32) / 255
    ombre = cv2.GaussianBlur(np.roll(a, (14 * S, 10 * S), (0, 1)), (0, 0), 14 * S) * 0.75
    papier = np.array((205, 172, 126), np.float32) * (0.80 + 0.36 * A._brume(w, h, 260, 9)[..., None])
    papier *= (1 - 0.30 * (cv2.GaussianBlur(1 - a, (0, 0), 12 * S) * a))[..., None]
    o = bois * (1 - ombre[..., None]); o = o * (1 - a[..., None]) + papier * a[..., None]
    im = Image.fromarray(np.clip(o, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(im)
    for t in lit("frontieres_actuelles.json"):
        for c in (t if t and isinstance(t[0][0], list) else [t]):
            d.line(P(c), fill=(52, 34, 22), width=3 * S, joint="curve")
    if nom == "@carte":
        lr, hr = int(w * 0.66), 92 * S; rg = Image.new("RGBA", (lr, hr), (0, 0, 0, 0)); q = ImageDraw.Draw(rg)
        for y in range(hr):
            v = int(176 - 46 * abs(y / hr - 0.35)); q.line((0, y, lr, y), fill=(v, v, v - 4, 255))
        f = A._sans(600, 90)(20 * S)
        for i in range(0, lr // (9 * S)):
            x = i * 9 * S; q.line((x, 0, x, (30 if i % 10 == 0 else 20 if i % 5 == 0 else 12) * S), fill=(30, 28, 27, 255), width=S)
            if i % 10 == 0:
                q.text((x + 4 * S, 32 * S), str(i // 10), font=f, fill=(30, 28, 27, 255))
        rg = rg.rotate(-19, expand=True, resample=Image.BICUBIC); pos = (int(w * 0.40), int(h * 0.24))
        so = Image.new("L", im.size); so.paste(rg.getchannel("A"), (pos[0] + 8 * S, pos[1] + 16 * S))
        im.paste(Image.new("RGB", im.size, (8, 5, 4)), (0, 0), so.filter(ImageFilter.GaussianBlur(9 * S)).point(lambda v: int(v * 0.7)))
        im.paste(rg, pos, rg)
    return im.resize((W, H), Image.LANCZOS)


def _bande(im: Image.Image, x0: float, y0: float, x1: float, y1: float, graine: int = 0) -> None:
    """Un coup de peinture rouge aux bords irréguliers."""
    r = np.random.default_rng(graine); n = 46; e = (y1 - y0) * 0.055
    haut = [(x0 + (x1 - x0) * i / n, y0 + r.normal(0, e) * 0.6) for i in range(n + 1)]
    bas = [(x0 + (x1 - x0) * i / n, y1 + r.normal(0, e) * 0.6) for i in range(n, -1, -1)]
    dr = [(x1 + r.uniform(-8, 26), y0 + (y1 - y0) * i / 9) for i in range(1, 9)]; ga = [(x0 - r.uniform(-8, 26), y1 - (y1 - y0) * i / 9) for i in range(1, 9)]
    m = Image.new("L", im.size); ImageDraw.Draw(m).polygon([*haut, *dr, *bas, *ga], fill=255)
    t = cv2.resize(r.normal(0, 1, (im.height // 3, 10)).astype(np.float32), im.size, interpolation=cv2.INTER_CUBIC)
    c = np.clip(np.array(SANG, np.float32) * (1 + 0.10 * t[..., None]), 0, 255).astype(np.uint8)
    im.paste(Image.fromarray(c), (0, 0), m.filter(ImageFilter.GaussianBlur(1.2)))


def _serif_plein(t: int):
    """Fraunces aux déliés épais : lisible en tout petit (le « 4 » de 1884 disparaissait)."""
    return A._police("Fraunces-Variable.ttf", t, weight=900, optical=20)


def recit(haut: Image.Image, bas: Image.Image, texte: str, noms: tuple[str, str] = ("haut", "bas"), ia=(), **k) -> np.ndarray:
    """Short : une image, la question, une seconde image qui y répond ou la complique."""
    t = {"y": 0.535, "taille": 0.075, "police": "serif", **(k.pop("t", None) or {})}
    return libre("short", [({"image": noms[0], "plein": True, "zone": [0, 0.53], "ombre": 0.12, "couleur": noms[0] in ia}, haut),
                           ({"image": noms[1], "plein": True, "zone": [0.56, 1.0], "ombre": 0.05, "couleur": noms[1] in ia}, bas)], texte, t, **k)


def libre(fmt: str, calques: list[tuple[dict, Image.Image]], texte: str, t: dict | None = None, accent: str = "", lueur: str = "chaude",
          decor_im: Image.Image | None = None, alertes: list[str] | None = None, couleurs: list[str] | None = None,
          date: str = "") -> np.ndarray:
    """Composition du réalisateur : ses calques, son texte ; la palette, les polices et la finition restent celles de la chaîne.
    `alertes` reçoit ce qui gêne la lecture (texte sur un visage, hors cadre, dans la zone de YouTube)."""
    long = fmt == "long"; W, H = (1920, 1080) if long else (1080, 1920); t = t or {}; al = alertes if alertes is not None else []
    texte, accent = A._maj(texte.strip()), A._maj(accent.strip()); tetes: list[tuple[str, tuple]] = []
    sujets = [c for c, _ in calques if not c.get("plein")]
    c0 = sujets[-1] if sujets else {"x": 0.5, "y": 0.4}
    o = _fond(W, H, c0["x"] * W, c0["y"] * H, LUEURS[lueur], decor_im, lueur == "feu")
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); zones = False
    for c, im in calques:
        im = im.convert("RGB"); coul = LUEURS[c.get("lumiere", lueur)]; clair = 1 - float(c.get("ombre", 0.45 if c.get("plein") else 0))
        if c.get("plein"):
            y0, y1 = (int(H * v) for v in c.get("zone", (0, 1)))
            if str(c.get("image", "")).startswith("@") or c.get("couleur"):      # dessin du moteur : ses couleurs
                b = _couvre(im, W, y1 - y0)
            else:
                b = A._ton(_couvre(Image.fromarray(np.clip(A._nb(im), 0, 255).astype(np.uint8)).convert("RGB"), W, y1 - y0)[..., 0])
            p = np.zeros((H, W, 3), np.float32); p[y0:y1] = b * clair
            if c.get("lumiere"):                          # la couleur entre par un côté, comme une lampe
                b = np.clip((xx / W if c.get("cote") != "gauche" else 1 - xx / W) - 0.5, 0, 1) * 1.8
                p = p * (1 + b[..., None] * (np.array(coul, np.float32) / 128 - 1))
            m = np.ones((H, W, 1), np.float32) * 0.90        # une zone se fond dans la nuit, côté texte
            if y0 > 0:
                m *= np.clip((yy - y0) / 150, 0, 1)[..., None]
            if y1 < H:
                m *= np.clip((y1 - yy) / 190, 0, 1)[..., None]
            o = o * (1 - m) + p * m; zones = zones or "zone" in c; continue
        h, x, y = c["taille"] * H, c["x"] * W, c["y"] * H; d = face = None
        if c.get("detoure", True):
            try:
                d = A.detoure(im)
            except Exception as e:   # noqa: BLE001 : sans modèle, la photo est posée entière
                print(f"   ⚠️ détourage indisponible ({type(e).__name__})")
        a = np.asarray(d.getchannel("A")) > 128 if d is not None else None
        if d is None or not 0.03 < a.mean() < 0.95:       # photo posée, bords fondus
            g = A._nb(im); s = h / im.height; m = A._bords(im.width, im.height, 0.12, 0.10)
            x0, y0 = x - im.width * s / 2, y - h / 2
            m = np.clip(A._pose(m, s, x0, y0, W, H, cv2.BORDER_CONSTANT), 0, 1)[..., None]
            o = o * (1 - m) + A._ton(A._pose(g, s, x0, y0, W, H, cv2.BORDER_CONSTANT)) * clair * m; continue
        v = c.get("visage")
        if v:
            face = (v[0] * d.width, v[1] * d.height, v[2] * d.height)
        elif v is not False:
            face = A.tete(d)
        if face:
            s = h / face[2]; x0, y0 = x - face[0] * s, y - face[1] * s
            tetes.append((c["image"], (x - h * 0.30, y - h * 0.42, x + h * 0.30, y + h * 0.46)))
        else:
            ys, xs = np.nonzero(a); s = h / (ys.max() - ys.min() + 1)
            x0, y0 = x - (xs.min() + xs.max()) / 2 * s, y - (ys.min() + ys.max()) / 2 * s
        o2 = _pose_sujet(o, d, s, x0, y0, coul, not face, 1 if x >= W / 2 else -1); o = o2 * clair + o * (1 - clair)
    if not long:
        o = A._voile(o, np.clip((yy - 1400) / 260, 0, 1) * (0.30 if zones else 0.94))
    serif = t.get("police", "serif" if long else "sans") == "serif"; pol = A._sans(900, 74) if not serif else A._serif if long else _serif_plein
    ls = _lignes(texte, max(1, min(3, int(t.get("lignes", 2))))); centre = t.get("aligne", "centre") != "gauche"
    maxw = min(W - 110, int(float(t.get("largeur", 0.9)) * W)); taille = int(float(t.get("taille", 0.2 if long else 0.1)) * H * 1.35)
    f = min((A._ajuste(l, pol, taille, maxw) for l in ls), key=lambda f: f.size); b = f.getbbox("H"); hl = b[3] - b[1]
    lg = max(f.getlength(l) for l in ls); ht = hl * (1.32 * len(ls) - 0.32)
    x, y = float(t.get("x", 0.5)) * W, float(t.get("y", 0.75 if long else 0.62)) * H - ht / 2
    bx = (x - lg / 2, y, x + lg / 2, y + ht) if centre else (x, y, x + lg, y + ht)
    o = A._voile(o, np.exp(-(((xx - (bx[0] + bx[2]) / 2) / (lg * 0.62 + 90)) ** 4 + ((yy - y - ht / 2) / (ht * 0.62 + 90)) ** 4)) * 0.45)
    im = A._fini(o)
    if couleurs and len(couleurs) == len(ls):
        for i, (l, q) in enumerate(zip(ls, couleurs)):
            lw = f.getlength(l); xl = x - lw / 2 if centre else x; yl = y + i * hl * 1.42 - (0.05 * hl * len(ls))
            if q == "bande":
                _bande(im, max(-30, xl - 42), yl - hl * 0.26, min(W + 30, xl + lw + 42), yl + hl * 1.24, i)
                ImageDraw.Draw(im).text((xl, yl - b[1]), l, font=f, fill=COULEURS[q])
            else:
                A._ecrit(im, (xl, yl - b[1]), l, f, COULEURS[q], flou=16)
        g, dr, bas = int(bx[0]), int(bx[2]), int(bx[3])
    else:
        g, dr, bas = _texte(im, ls, pol, f.size, maxw, x, y, accent, A.OR_DOUX if lueur == "feu" or not serif else ROUGE, centre)
    by = bx[1] - (0.31 * hl if couleurs and couleurs[0] == "bande" else 0)
    if date:
        fd = pol(120 if not long else 90); lw = fd.getlength(date); bd = fd.getbbox("0"); hd = bd[3] - bd[1]; yd = by - hd * 1.95
        if yd < (HAUT if not long else 40):                 # pas la place au-dessus : sous le titre
            yd = bas + hd * 0.75
        _bande(im, -30, yd - hd * 0.32, 70 + lw + 56, yd + hd * 1.32, 7); ImageDraw.Draw(im).text((70, yd - bd[1]), date, font=fd, fill=COULEURS["blanc"])
    if t.get("trait"):
        ImageDraw.Draw(im).rectangle((max(g, 40), bas + 14, min(dr, W - 40), bas + 30), fill=A.BRIQUE)
    for nom, (a0, b0, a1, b1) in tetes:
        if min(a1, bx[2]) > max(a0, bx[0]) and min(b1, bx[3]) > max(b0, bx[1]):
            al.append(f"le texte couvre le visage de « {nom} » : déplace \"miniature_texte\"")
    if bx[0] < 30 or bx[2] > W - 30 or bx[1] < (30 if long else HAUT):
        al.append("le texte sort du cadre visible : déplace-le ou réduis-le")
    if not long and bx[3] > 1500 or long and bx[3] > H - 30 or long and bx[2] > W * 0.86 and bx[3] > H * 0.87:
        al.append("le texte passe sous l'interface de YouTube (quart bas d'un Short, minuteur en bas à droite d'un long)")
    return np.asarray(im.resize((1280, 720), Image.LANCZOS) if long else im)


def _geant(dec, face, texte: str, accent: str, coul, decor_im, feu: bool) -> np.ndarray:
    """Short : les mots en très grand derrière la tête, qui en mord le bas ; la profondeur d'une affiche de cinéma."""
    W, H = 1080, 1920; ls = _lignes(texte, 2)
    im = A._fini(_fond(W, H, W / 2, 900, coul, decor_im, feu))
    f = min((A._ajuste(t, A._sans(900, 68), 420, W - 90) for t in ls), key=lambda f: f.size)
    _, _, bas = _texte(im, ls, A._sans(900, 68), f.size, W - 90, W / 2, HAUT, accent, A.OR_DOUX if feu else ROUGE, True)
    s = 760 / face[2]; haut = bas - 34                   # le sommet du crâne passe juste devant le bas des lettres
    x0, y0 = W / 2 - face[0] * s, haut - (face[1] - face[2] / 2) * s
    o = _pose_sujet(np.asarray(im).astype(np.float32), dec, s, x0, y0, coul, False, 1)
    yy = np.arange(H, dtype=np.float32)[:, None] * np.ones((1, W), np.float32)
    return np.asarray(A._fini(A._voile(o, np.clip((yy - 1330) / 330, 0, 1) * 0.95)))


def _trio(ims: list[Image.Image], texte: str, accent: str, coul) -> np.ndarray:
    """Short : 2 ou 3 archives en colonnes, la tête de chacun à la même hauteur ; le texte dessous. Chaque visage reste entier."""
    W, H = 1080, 1920; n = len(ims[:3]); lw = W // n; haut, bas = 240, 1130
    o = np.empty((H, W, 3), np.float32); o[:] = A.NUIT
    for i, im in enumerate(ims[:3]):
        im = im.convert("RGB"); face = None
        try:
            d = A.detoure(im)
            if d is not None:
                face, im = A.tete(d), im.resize(d.size, Image.LANCZOS)
        except Exception:   # noqa: BLE001 : sans modèle, le centre haut de l'archive
            pass
        g = A._nb(im); h, w = g.shape; ph = bas - haut
        s = max(lw / w, ph / h, min(0.86 * lw / (face[2] * 0.72), 470 / face[2]) if face else 0)
        cx, cy = (face[0], face[1]) if face else (w / 2, h * 0.38)
        x0, y0 = min(0, max(lw - w * s, lw / 2 - cx * s)), min(0, max(ph - h * s, ph * 0.42 - cy * s))
        c = A._ton(A._pose(g, s, x0, y0, lw, ph) * (0.92 if i != n // 2 or n == 2 else 1.0))
        if n == 3 and i == 1 or n == 2 and i == 1:       # une colonne prend la lumière de couleur : l'œil s'y pose
            c = c * (0.55 + 0.45 * np.array(coul, np.float32) / max(coul))
        o[haut:bas, i * lw:i * lw + lw] = c
    yy = np.arange(H, dtype=np.float32)[:, None] * np.ones((1, W), np.float32)
    o = A._voile(o, np.clip((yy - 960) / 170, 0, 1)); o = A._voile(o, np.clip(1 - (yy - haut) / 90, 0, 1))
    for i in range(1, n):
        o[haut:bas - 60, i * lw - 4:i * lw + 4] = A.NUIT
    im = A._fini(o)
    _texte(im, _lignes(texte, 2), A._sans(900, 74), 210, W - 110, W / 2, 1140, accent, A.OR_DOUX, True)
    return np.asarray(im)


def compose(fmt: str, archive: Image.Image, texte: str, style: str, accent: str = "", lueur: str = "chaude", visage=None,
            decor_im: Image.Image | None = None, y_texte: float | None = None, cadre=None, autres: list[Image.Image] | None = None,
            photos: list[Image.Image] | None = None) -> np.ndarray:
    """La miniature (RGB), 1280 x 720 (long) ou 1080 x 1920 (Short)."""
    long = fmt == "long"; W, H = (1920, 1080) if long else (1080, 1920)
    texte, accent, coul = A._maj(texte.strip()), A._maj(accent.strip()), LUEURS[lueur]
    if style == "trio":
        return _trio(autres or [archive], texte, accent, coul)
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
    if style == "geant" and dec is not None and face:
        return _geant(dec, face, texte, accent, coul, decor_im, lueur == "feu")
    cx = W * 0.97 if style == "bord" and face else W / 2 if not long or style == "affiche" else W * (0.735 if style == "droite" else 0.265)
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
            o = A._voile(o, np.clip((yy - 1230) / 260, 0, 1) * 0.97); o = A._voile(o, np.clip(1 - yy / 640, 0, 1) * 0.80)
        elif style == "affiche":
            o = A._voile(o, np.clip(1 - yy / 520, 0, 1) * 0.92)
        else:
            o = A._voile(o, np.clip(1.25 - np.abs(xx - (W - cx)) / 620, 0, 1) * 0.80)
    else:
        if face:
            hv = (560 if style == "affiche" else 620) if long else 1240 if style == "bord" else 800
            cy = (700 if style == "affiche" else 480) if long else 800 if style == "bord" else 660
            s = hv / face[2]; x0, y0 = cx - face[0] * s, cy - face[1] * s
            y0 = max(y0, H - dec.height * s) if long and dec.height * s > H * 0.5 else y0
        else:                                            # objet : entier, le plus grand possible, à côté du texte
            ys, xs = np.nonzero(np.asarray(dec.getchannel("A")) > 128)
            bw, bh = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
            mw, mh, y1 = ((800, 960, 1020) if style != "affiche" else (1200, 760, 1050)) if long else (
                (940, 760, 1500) if style == "objet" else (940, 1000, 1130))
            s = min(mw / bw, mh / bh); x0 = cx - (xs.min() + bw / 2) * s; y0 = y1 - (ys.min() + bh) * s
            cy = y1 - bh * s / 2
        o = _fond(W, H, cx, cy, coul, decor_im, lueur == "feu", photos)
        o = _pose_sujet(o, dec, s, x0, y0, coul, not face, -1 if style == "gauche" else 1)
        if not long:
            yy = np.arange(H, dtype=np.float32)[:, None] * np.ones((1, W), np.float32)
            if style == "bord" and face:
                xx = np.arange(W, dtype=np.float32)[None, :] * np.ones((H, 1), np.float32)
                o = A._voile(o, np.clip((640 - xx) / 420, 0, 1) * 0.80); o = A._voile(o, np.clip((yy - 1420) / 260, 0, 1) * 0.95)
            else:
                o = A._voile(o, np.clip((yy - (1480 if style == "objet" else 980)) / 380, 0, 1) * 0.95)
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
    if style == "bord" and face:                         # un mot par ligne, alignés à gauche, un trait rouge vertical
        ls = [m for x in _lignes(texte, 2) for m in (x.split(" ") if mots(texte) > 2 else [x])]
        ls = ls if len(ls) <= 4 else _lignes(texte, 3)
        f = min((A._ajuste(t, A._sans(900, 74), 230, 480) for t in ls), key=lambda f: f.size); b = f.getbbox("H")
        haut = len(ls) * (b[3] - b[1]) * 1.32; y = 860 - haut / 2
        ImageDraw.Draw(im).rectangle((60, y, 74, y + haut - (b[3] - b[1]) * 0.32), fill=A.BRIQUE)
        _texte(im, ls, A._sans(900, 74), f.size, 480, 106, y, accent, A.OR_DOUX, False)
        return np.asarray(im)
    if style == "objet":
        g, dr, bas = _texte(im, _lignes(texte, 2), A._serif, 210, W - 120, W / 2, HAUT, accent, rouge, True)
        return np.asarray(im)
    ls = _lignes(texte, 2)
    y = H * (y_texte if y_texte is not None else 0.17) if dec is None else 1130
    g, dr, bas = _texte(im, ls, A._sans(900, 74), 200, W - 110, W / 2, y, accent, A.OR_DOUX, True)
    if dec is not None:
        ImageDraw.Draw(im).rectangle((max(g, 120), bas + 14, min(dr, W - 120), bas + 34), fill=A.BRIQUE)
    return np.asarray(im)
