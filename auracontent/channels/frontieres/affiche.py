"""Miniatures « affiche » (24/12/2026, style « rouge + or » choisi par le créateur), Shorts et formats longs : le sujet
de l'archive détouré en noir et blanc sur les blocs rouges et bruns de la bannière, le texte À CÔTÉ ou SOUS le visage,
jamais dessus, la date sur un coup de pinceau rouge, la phrase choc sur un coup de pinceau or, le disque AF seul en haut
à droite. Le visage est celui de l'archive : rien n'est redessiné ni généré.

Détourage : IS-Net (Apache 2.0) lu par OpenCV, téléchargé une fois. Sans modèle, ou si l'archive n'est pas un
portrait net (objet, lieu, foule), la scène occupe le haut (Short) ou la gauche (long), texte toujours à côté."""
from __future__ import annotations

import os
from pathlib import Path

import cv2
import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import charte
from config.settings import ASSETS_DIR

ISNET_URL = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx"
ISNET = Path(os.getenv("ISNET_PATH", str(Path.home() / ".cache/torch/isnet-general-use.onnx")))   # dossier en cache (CI)
POLICE = ASSETS_DIR / "frontieres/fonts/Archivo-Variable.ttf"
CREME, FONCE, BRUN = (246, 238, 222), (18, 13, 11), (24, 16, 14)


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


def font(sz,wght=900,wdth=70):
    f=ImageFont.truetype(str(POLICE),sz)
    ax=[a['name'] for a in f.get_variation_axes()]
    f.set_variation_by_axes([wght if b'eight' in (n if isinstance(n,bytes) else n.encode()) else wdth for n in ax]); return f


def noise(h,w,s,seed):
    r=np.random.default_rng(seed); n=r.random((max(2,h//s+2),max(2,w//s+2))).astype(np.float32); return cv2.resize(n,(w,h),interpolation=cv2.INTER_CUBIC)


def brush(w,h,col,seed):
    """Coup de pinceau : bords déchirés, poils secs aux extrémités."""
    r=np.random.default_rng(seed); x=np.arange(w,dtype=np.float32)[None]; y=np.arange(h,dtype=np.float32)[:,None]
    j=cv2.GaussianBlur(r.random((h,1)).astype(np.float32),(1,5),0)*w*.10+noise(h,1,14,seed+1)[:,:1]*w*.05
    k=cv2.GaussianBlur(r.random((h,1)).astype(np.float32),(1,5),0)*w*.10+noise(h,1,14,seed+2)[:,:1]*w*.05
    a=((x>j)&(x<w-k)).astype(np.float32)
    e=noise(1,w,30,seed+3)*h*.10; e2=noise(1,w,34,seed+4)*h*.10
    a*=((y>e)&(y<h-e2)); st=cv2.resize(r.random((h,max(2,w//160))).astype(np.float32),(w,h),interpolation=cv2.INTER_LINEAR)
    ed=np.clip(np.minimum(x,w-x)/(w*.16),0,1); a*=np.where(st>.34+.62*ed,0,1)
    a=cv2.GaussianBlur(a,(3,3),0); c=np.array(col,np.float32)*(.86+.22*st[...,None])
    return Image.fromarray(np.dstack([np.clip(c,0,255),a*255]).astype(np.uint8),'RGBA')


def texte(t,f,col,usure=.0,seed=1):
    x0,y0,x1,y1=f.getbbox(t); im=Image.new('L',(x1-x0+8,y1-y0+8)); ImageDraw.Draw(im).text((4-x0,4-y0),t,font=f,fill=255)
    a=np.asarray(im).astype(np.float32)
    if usure: 
        n=.6*noise(*a.shape,3,seed)+.4*noise(*a.shape,22,seed+9); a*=np.clip((n-usure)*14,0,1)
    return Image.fromarray(np.dstack([np.full((*a.shape,3),col,np.float32),a]).astype(np.uint8),'RGBA')


def ajuste(t,maxw,sz,wdth=70,maxh=9999):
    while True:
        f=font(sz,900,wdth); b=f.getbbox(t)
        if (b[2]-b[0]<=maxw and b[3]-b[1]<=maxh) or sz<34: return f
        sz-=4


def pose(im,s,cx,cy,rot=0,om=True):
    if rot: s=s.rotate(rot,Image.BICUBIC,expand=True)
    x,y=int(cx-s.width/2),int(cy-s.height/2); c=Image.new('RGBA',im.size); c.paste(s,(x,y))
    if om:
        k=Image.new('RGBA',im.size,(0,0,0,255)); k.putalpha(c.getchannel('A').point(lambda v:int(v*.8)).filter(ImageFilter.GaussianBlur(9))); im.alpha_composite(k)
    im.alpha_composite(c)


def blocs(W,H,lum,seed=5):
    """Fond de la banniere : grands blocs rouges et bruns, comme imprimes."""
    r=np.random.default_rng(seed); o=np.empty((H,W,3),np.float32); o[:]=(176,28,30); BR=(46,22,18)
    def R(x0,y0,x1,y1,c): o[int(y0*H):int(y1*H),int(x0*W):int(x1*W)]=c
    if W>H: R(0,0,.17,.62,BR); R(.17,0,.44,.20,(205,36,36)); R(.30,.20,.62,.50,(196,34,35)); R(0,.62,.12,.80,(210,40,38)); R(.36,.5,.55,.74,(150,24,27)); R(.05,.88,.30,1,BR)
    else: R(0,0,.30,.34,BR); R(.30,.10,.78,.24,(205,36,36)); R(.62,.24,1,.42,(150,24,27)); R(0,.34,.22,.46,(210,40,38)); R(.70,0,1,.20,(190,32,34))
    for _ in range(26):
        x,y,w,h=r.random(),r.random(),r.uniform(.04,.22),r.uniform(.01,.07); o[int(y*H):int((y+h)*H),int(x*W):int((x+w)*W)]*=r.uniform(.84,1.13)
    yy,xx=np.mgrid[0:H,0:W].astype(np.float32); d=np.sqrt(((xx-lum[0])/(W*.6))**2+((yy-lum[1])/(H*.7))**2); o*=np.clip(1.16-.38*d**1.6,.35,1.16)[...,None]
    o*=(.92+.16*noise(H,W,3,7))[...,None]; o+=r.normal(0,8,(H,W,1)); return Image.fromarray(np.clip(o,0,255).astype(np.uint8)).convert('RGBA')


def sujet(rgba,face,cible,W,H,bas):
    """face=(cx,cy,h) dans la source ; cible=(cx,cy,h) dans la miniature."""
    s=cible[2]/face[2]; im=rgba.resize((int(rgba.width*s),int(rgba.height*s)),Image.LANCZOS)
    a=np.asarray(im); g=cv2.createCLAHE(1.8,(4,4)).apply(cv2.cvtColor(a[...,:3],cv2.COLOR_RGB2GRAY)).astype(np.float32)
    b=cv2.GaussianBlur(g,(0,0),3); g=np.clip(g+.45*(g-b),0,255); g=255*np.clip((g/255-.03)/.92,0,1)**.95
    c=np.dstack([g*1.0,g*.965,g*.91,a[...,3].astype(np.float32)]); im=Image.fromarray(np.clip(c,0,255).astype(np.uint8),'RGBA')
    L=Image.new('RGBA',(W,H)); L.paste(im,(int(cible[0]-face[0]*s),int(cible[1]-face[1]*s)))
    al=np.asarray(L.getchannel('A')).astype(np.float32); y=np.arange(H,dtype=np.float32); al*=np.clip((bas-y)/(H*.16),0,1)[:,None]; L.putalpha(Image.fromarray(al.astype(np.uint8))); return L


def _lignes(nom: str) -> list[str]:
    """Un nom long passe sur deux lignes équilibrées plutôt qu'en petit."""
    mots = nom.replace(" · ", " ").split()
    if len(nom) <= 13 or len(mots) < 2:
        return [nom]
    k = min(range(1, len(mots)), key=lambda i: max(len(" ".join(mots[:i])), len(" ".join(mots[i:]))))
    return [" ".join(mots[:k]), " ".join(mots[k:])]


def compose(fmt: str, scene: np.ndarray, archive: Image.Image | None, date: str, lignes: list[str],
            visage: tuple[float, float, float] | None = None) -> np.ndarray:
    """La miniature (RGB). `scene` : l'image de la vidéo déjà cadrée (secours) ; `archive` : l'original du portrait ;
    `lignes` : nom, phrase choc, puis une petite ligne facultative ; `visage` : [cx, cy, h] en fractions de l'archive
    quand la silhouette ne suffit pas (`"miniature_visage"`)."""
    sh = fmt == "short"; W, H = (1080, 1920) if sh else (1920, 1080)
    cible = (480, 640, 700) if sh else (500, 450, 720)
    im = blocs(W, H, cible[:2]); decoupe = face = None
    if archive is not None:
        try:
            decoupe = detoure(archive)
        except Exception as e:   # noqa: BLE001 : hors ligne, modèle illisible : la scène suffit
            print(f"   ⚠️ détourage indisponible ({type(e).__name__}) : miniature avec la scène")
    if decoupe is not None:
        face = tuple(v * k for v, k in zip(visage, (decoupe.width, decoupe.height, decoupe.height))) if visage else tete(decoupe)
    if face:
        s = sujet(decoupe, face, cible, W, H, 1330 if sh else 1240)
        halo = Image.new("RGBA", (W, H), (255, 232, 205, 255))
        halo.putalpha(s.getchannel("A").filter(ImageFilter.GaussianBlur(16)).point(lambda v: int(v * 0.42)))
        im.alpha_composite(halo); im.alpha_composite(s)
    else:
        z = Image.fromarray(np.clip(scene, 0, 255).astype(np.uint8)).convert("L")
        g = cv2.createCLAHE(2.0, (8, 8)).apply(np.asarray(z))
        if sh:                                         # la scène remonte : son centre au milieu de la partie haute visible
            g = np.roll(g, -250, 0)
        else:
            g = np.roll(g, -int(W * 0.18), 1)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        a = 1 - np.clip((yy - 980) / 260, 0, 1) if sh else 1 - np.clip((xx - 900) / 330, 0, 1)
        im.alpha_composite(Image.fromarray(np.dstack([g, (g * 0.965).astype(np.uint8), (g * 0.91).astype(np.uint8), (a * 255).astype(np.uint8)])))
        bord = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(bord)      # rappel des blocs de la bannière
        d.rectangle((0, 0, 46 if sh else 40, H), fill=charte.ROUGE + (255,)); im.alpha_composite(bord)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)      # voile brun sous le texte
    v = np.clip((yy - 980) / 330, 0, 1) * 0.90 if sh else np.clip((xx - 760) / 420, 0, 1) * 0.94
    vo = np.zeros((H, W, 4), np.uint8); vo[..., :3] = BRUN; vo[..., 3] = (v * 255).astype(np.uint8)
    im.alpha_composite(Image.fromarray(vo))

    cx, mw = (540, 980) if sh else (1400, 940)
    nom, choc, sous = ([x.upper() for x in lignes] + ["", "", ""])[:3]
    noms = _lignes(nom) if nom else []
    hnom = (200 if sh else 215) if len(noms) < 2 else (148 if sh else 165)
    blocs_txt = ([(date.upper(), CREME, 170, 100, charte.ROUGE, 11, 0.08, 0.74, 16)] if date else [])
    blocs_txt += [(n, CREME, 330, hnom, None, 21 + i, 0.15, 1.0, 20) for i, n in enumerate(noms)]
    blocs_txt += [(choc, FONCE, 190, 104, charte.OR, 31, 0.05, 0.88, 14)] if choc else []
    blocs_txt += [(sous, CREME, 62, 46, None, 41, 0.0, 0.8, 0)] if sous else []
    pieces, total = [], 0
    for t, col, sz, maxh, br, seed, us, marge, ecart in blocs_txt:
        s = texte(t, ajuste(t, mw * marge, sz, 85 if t == sous else 70, maxh), col, us, seed)
        b = brush(int(min(s.width + 190, mw + 150)), int(s.height * 1.62), br, seed) if br else None
        h = b.height if b else s.height; pieces.append((s, b, h)); total += h + ecart
    y = min(1040, 1610 - total) if sh else max(215, min(265, (H - total) // 2 + 40))
    for (s, b, h), bl in zip(pieces, blocs_txt):
        if b is not None:
            pose(im, b, cx, y + h / 2, 2.2)
        pose(im, s, cx, y + h / 2, 2.2, b is None); y += h + bl[-1]
    n = 176 if sh else 168
    lg = Image.open(ASSETS_DIR / charte.LOGO).convert("RGBA").resize((n, n), Image.LANCZOS)
    pose(im, lg, W - 34 - n / 2, (262 if sh else 34) + n / 2)
    return np.asarray(im.convert("RGB"))
