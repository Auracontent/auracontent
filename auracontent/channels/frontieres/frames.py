"""Rendu image par image d'un épisode d'archives à partir de plan.json, 30 i/s : Short vertical (1080x1920) ou
format long horizontal (1920x1080, `"format": "long"` dans le plan ; voir FORMATS).

Types de plans (clé "type", "image" par défaut) :
  image  {"image": clé, "keys": [[u, cx, cy, h], ...], "fx": {"gray": 1, "dark": 0.2, "shake": 1}}
         u : 0..1 dans le plan ; cx, cy : centre du cadre (0..1 de l'image) ; h : hauteur du cadre (0..1)
  fog    brouillard sombre animé (océan, disparition, ellipse)
  split  {"top": {"image", "keys"}, "bottom": {"image", "keys"}, "labels": ["HAUT", "BAS"]}
  map    {"bbox": [lon0, lon1, lat0, lat1], "cam": [[u, cx, cy, h]], "pins": [{"lon", "lat", "label", "at"}],
          "route": {"from": [lon, lat], "to": [lon, lat], "at": réf, "until": réf, "cross": true},
          "names": [{"text", "lon", "lat"}], "fog": [début, fin]}
  sign   plaque de rue : {"lines": ["RUE", "NOM", "« inscription »"], "background": clé}
  card   carton texte : {"title": "9 MAI 1927", "sub": "TERRE-NEUVE", "background": clé (facultatif)}
  journal  page de journal d'époque : {"image": clé (scan de la page), "keys": [[u, cx, cy, h], ...] (la caméra va
         vers l'article), "quote": "extrait mot pour mot", "source": "Le Petit Journal, 20 novembre 1892",
         "quote_at": 0.25 (moment du plan où l'extrait apparaît, 0..1)}
Transitions (clé "transition" sur le plan qui arrive, facultative) : "cut" (coupe franche), "fondu" (enchaîné),
"noir" (passage par le noir, changement de partie), "flash" (éclair blanc, choc). Sans clé : Short = fondu court
(0,22 s) ; format long = choisie selon le contexte (transitions() : noir à chaque repère YouTube, coupe franche sur un
impact musical, fondu plus long autour d'une carte, d'un journal ou d'un film, enchaîné de 0,4 s sinon).
  film   film d'archive libre (films.py) : {"film": clé, "start": secondes dans le film, "speed": 1,
         "keys": [[u, cx, cy, h], ...] (facultatif), "cadre": "plein" | "entier", "fx": {"gray": 1, "dark": 0.2}}
  citation  carton citation (les vrais mots d'une personnalité, quand sa voix n'est pas libre) : {"image": clé (portrait),
         "keys": [...], "text": "ses mots exacts", "qui": "Thomas Sankara", "source": "ONU, 4 octobre 1984"}
  reconstitution  image générée avec sa fiche (reconstitutions.py, plan["reconstitutions"]) : mêmes clés que
         « image » ; l'étiquette « RECONSTITUTION » reste à l'écran tant que le plan dure.
Ambiances (fx.atmo, plans image, reconstitution et film) : "fumee" (fumée qui monte), "braises" (étincelles et
lueur de feu qui vacille), "poussiere" (poussière dans la lumière), "lueur" (lumière chaude qui vacille) ;
fx.atmo_force 0,3 à 1,5 (1 par défaut). Sur une archive, fumée et braises seulement si le document montre déjà un
feu ou une fumée (fx.atmo_source le dit, lint.py) : on n'ajoute pas un incendie à une photo.
  mots   archive floutée et 1 à 3 mots-clés ou un chiffre, l'un après l'autre : {"background": clé,
         "mots": [{"text": "91 %", "at": réf}, ...], "source": "..." (petite ligne, obligatoire avec un chiffre)}
  table, preuves, balayage   scènes documentaires (scenes.py) : la loupe sur la table lumineuse, deux sources face à
         face, le sujet qui sort du noir
  noir   court passage au noir (style documentaire des épisodes longs, documentaire.py)
Look (22/12/2026) : `"grade": "sombre"` (noir et blanc contrasté, grain marqué, bords sombres : archives graves) ;
`"sous_titres": "bandeaux"` (la phrase du narrateur en bandeaux noirs sur blanc, au lieu des mots qui défilent).
Paroles d'archives (paroles.py) : pendant une phrase `parole`, le nom et le titre de la personne en bas, une onde
rouge qui suit sa voix, et ses mots sous-titrés (traduits s'il le faut).
"""
from __future__ import annotations

import math
import re
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from config.settings import ASSETS_DIR

from . import affiche, carte, charte, depth, films, scenes
from .timeline import FPS, H, QUESTION_S, W, Timeline

FONTS = ASSETS_DIR / "frontieres" / "fonts"
ARCHIVO, MONT, SERIF = FONTS / "Archivo-Variable.ttf", FONTS / "Montserrat-Variable.ttf", FONTS / "Caladea-Bold.ttf"
MONO = FONTS / "IBMPlexMono-Medium.ttf"      # étiquettes de sources et « RECONSTITUTION » (charte du 16/12/2026)
PARCHEMIN, ENCRE = (237, 227, 207), (21, 17, 14)
ATMOS = ("fumee", "braises", "poussiere", "lueur")
ARCHIVO_VAR = (900, 75)                      # Archivo : graisse 900, chasse étroite 75 (comme le logo)
RED = (200, 38, 38); WHITE = (255, 255, 255); INK = (20, 14, 12)   # noir, blanc, rouge du médaillon (+ or de la charte, 23/12) : jamais de jaune
# Mise en page par format. Short : sous-titres incrustés (y 1344, au-dessus de la zone basse couverte par les
# plateformes). Long : pas de sous-titres incrustés (fichier .srt pour YouTube), étiquettes en bas à gauche
# (« lower third »), cartons et tampons au centre, en-tête discret en haut.
FORMATS = {
    "short": dict(W=1080, H=1920, CAPTION_Y=1344, HEADER_Y=300, LABEL_Y=420, LABEL_LEFT=False, STAMP_Y=1060,
                  QUOTE_W=900, QUOTE_Y=1020,
                  HOOK_Y=520, CARD_Y=880, SIGN_Y=900, END_Y=880, MAXW=860, GRAD_TOP=420, GRAD_BOTTOM=900,
                  CAPTIONS=True, HEADER_SIZE=60),
    "long": dict(W=1920, H=1080, CAPTION_Y=930, HEADER_Y=72, LABEL_Y=930, LABEL_LEFT=True, STAMP_Y=520,
                 QUOTE_W=1180, QUOTE_Y=760,
                 HOOK_Y=540, CARD_Y=560, SIGN_Y=540, END_Y=600, MAXW=1100, GRAD_TOP=200, GRAD_BOTTOM=380,
                 CAPTIONS=False, HEADER_SIZE=44),
}
L = dict(FORMATS["short"])
CAPTION_Y, HEADER_Y, LABEL_Y, STAMP_Y = L["CAPTION_Y"], L["HEADER_Y"], L["LABEL_Y"], L["STAMP_Y"]


def configure(fmt: str) -> dict:
    """Choisit la mise en page (et la taille d'image) du format ; appelé par chaque Renderer, y compris dans les
    processus de rendu en parallèle."""
    global W, H, L, CAPTION_Y, HEADER_Y, LABEL_Y, STAMP_Y
    if fmt not in FORMATS:
        raise ValueError(f"format inconnu : {fmt!r} (short ou long)")
    L = dict(FORMATS[fmt])
    W, H = L["W"], L["H"]
    CAPTION_Y, HEADER_Y, LABEL_Y, STAMP_Y = L["CAPTION_Y"], L["HEADER_Y"], L["LABEL_Y"], L["STAMP_Y"]
    return L


@lru_cache(maxsize=64)
def font(path: Path, size: int, var: str | tuple | None = None) -> ImageFont.FreeTypeFont:
    """`var` : nom d'une variante (« Black ») ou valeurs des axes de la police variable (ex. graisse, chasse)."""
    f = ImageFont.truetype(str(path), size)
    if isinstance(var, (list, tuple)):
        f.set_variation_by_axes(list(var))
    elif var:
        f.set_variation_by_name(var)
    return f


def ease(x: float) -> float:
    x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)


def paste(fr: np.ndarray, spr: np.ndarray, cx: float, cy: float, alpha: float = 1.0, scale: float = 1.0) -> None:
    if alpha <= 0:
        return
    if scale != 1.0:
        spr = cv2.resize(spr, (max(1, int(spr.shape[1] * scale)), max(1, int(spr.shape[0] * scale))))
    h, w = spr.shape[:2]; x0, y0 = int(cx - w / 2), int(cy - h / 2)
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(fr.shape[1], x0 + w), min(fr.shape[0], y0 + h)
    if xa >= xb or ya >= yb:
        return
    s = spr[ya - y0:yb - y0, xa - x0:xb - x0].astype(np.float32); a = s[..., 3:4] / 255 * alpha
    fr[ya:yb, xa:xb] = fr[ya:yb, xa:xb] * (1 - a) + s[..., :3] * a


def keyed(keys, u):
    keys = [list(k) for k in keys]
    if len(keys) == 1:
        return keys[0][1:]
    for (f0, *a), (f1, *b) in zip(keys, keys[1:]):
        if u <= f1:
            v = ease((u - f0) / max(1e-6, f1 - f0)); return [p + (q - p) * v for p, q in zip(a, b)]
    return keys[-1][1:]


class Renderer:
    doc = False                                   # style documentaire (documentaire.py), fixé par le plan

    def __init__(self, episode: Path, tl: Timeline):
        self.ep, self.tl, self.plan = episode, tl, tl.plan
        self.fmt = self.plan.get("format", "short")
        configure(self.fmt)
        self.size = (W, H)                        # (largeur, hauteur) du format : c'est elle qu'on donne à ffmpeg
        self.doc = self.plan.get("style") == "documentaire"     # documentaire.py : archives seules, rien d'autre
        self.captions = bool(self.plan.get("captions", L["CAPTIONS"]))
        # couleurs et police des titres : celles de la chaîne (section `marque` de config/channels/frontieres.yaml,
        # reprise dans plan["brand"]) ; par défaut rouge, blanc, Archivo étroite, mots clés sur bandeau rouge
        b = self.plan.get("brand", {})
        self.accent = tuple(b.get("accent", RED))
        self.white = tuple(b.get("texte", WHITE))
        self.surligne = bool(b.get("surligne", True))
        self.tfont = ASSETS_DIR / b["titre_font"] if b.get("titre_font") else ARCHIVO
        tv = b.get("titre_var", ARCHIVO_VAR)
        self.tvar = tuple(tv) if isinstance(tv, list) else tv
        self.rng = np.random.default_rng(3)
        self.images: dict[str, np.ndarray] = {}
        self.depths: dict[str, np.ndarray | None] = {}
        self.readers: dict[str, films.Reader] = {}
        self.shots = []
        for s in self.plan["shots"]:
            d = dict(s); d["t0"], d["t1"] = tl.t(s["from"]), tl.t(s["to"]); self.shots.append(d)
        self.shots.sort(key=lambda s: s["t0"])
        self._check_shots()
        self.trans = self.transitions()
        if self.fmt == "long":
            self._ensure_motion()
        self.keywords = {k.lower() for k in self.plan.get("keywords", [])}
        self.stamps = [(self._stamp(s["text"], int(s.get("size", 150))), tl.t(s["at"]), tl.t(s.get("until", "fin")),
                        int(s.get("y", STAMP_Y))) for s in self.plan.get("stamps", [])]
        self.labels = [(self._label(s["text"]), tl.t(s["from"]), tl.t(s["to"]), int(s.get("y", LABEL_Y)))
                       for s in self.plan.get("labels", [])]
        self.plaques = [(self._plaque(str(p["text"]), str(p.get("sub", ""))), tl.t(p["from"]), tl.t(p["to"]))
                        for p in self.plan.get("plaques", [])]
        self.cartes: dict[int, carte.Carte] = {}
        self.scenes = scenes.Scenes(self)
        self.flashes = [tl.t(x) for x in self.plan.get("flash", [])]
        self.net = bool(self.plan.get("net"))       # Short depuis le 31/12/2026 (timeline.short_net)
        hook = [] if self.net else self.plan.get("hook") or []      # l'accroche reste au plan (choix, titre), plus sur l'image
        self.hook = self._hook(hook, str(self.plan.get("hook_date", "")).strip()) if hook else None
        # avec la date en très gros au-dessus, le carton descend : il reste entier dans la bande que YouTube garde
        # pour les miniatures des Shorts (format 3:4, y 240 à 1680) ; sans date, place d'avant
        self.hook_y = L["HOOK_Y"] + (self.hook.shape[0] - 480) / 2 - 25 if hook and self.plan.get("hook_date") else L["HOOK_Y"]
        self.hook_end = float(self.plan.get("hook_seconds", 3.6 if self.fmt == "short" else 5.0)) if hook else 0.0
        hd = str(self.plan.get("header", ""))
        # le nom de la chaîne est déjà dans le filigrane, en haut : jamais répété en en-tête (22/12/2026)
        if re.sub(r"[^a-z]", "", hd.lower().replace("è", "e")) == "avantlesfrontieres":
            hd = ""
        self.header = self._header(hd)
        self.endcard = self._endcard(self.plan.get("end_title", ""), self.plan.get("end_sub", []))
        q = str(self.plan.get("question_ecran") or "").strip() if self.net else ""
        self.question = self._question(q) if q else None
        self.wm = self._watermark()
        self.caps: dict[int, np.ndarray] = {}
        self.sombre = self.plan.get("grade") == "sombre"
        self.bands = self._bands() if self.plan.get("sous_titres") == "bandeaux" and self.captions else []
        self.paroles = self._paroles()
        self.maps: dict[int, tuple] = {}
        yy, xx = np.mgrid[0:H, 0:W]
        # vignette et dégradés plus légers : image moins sombre (« sombre » aussi : l'archive est déjà en noir et blanc
        # dense, une vignette lourde en plus la cachait, Ghana 22/12)
        bright = self.plan.get("grade", "clair") in ("clair", "sombre")
        vig_amt, vig_min, top, bottom = (0.38, 0.55, 0.62, 0.72) if bright else (0.6, 0.3, 0.5, 0.62)
        self.vig = (1 - vig_amt * (((xx - W / 2) / (W / 2)) ** 2 * 0.7 + ((yy - H / 2) / (H / 2)) ** 2) ** 1.4).clip(vig_min, 1)[..., None].astype(np.float32)
        gt, gb = L["GRAD_TOP"], L["GRAD_BOTTOM"]
        g = np.ones((H, 1, 1), np.float32); g[:gt, 0, 0] = np.linspace(top, 1, gt); g[H - gb:, 0, 0] = np.linspace(1, bottom, gb)
        self.grad = g
        if self.doc:                              # l'archive telle quelle : ni bords sombres ni dégradés
            self.vig, self.grad = np.float32(1), np.float32(1)
        self.grain = [cv2.GaussianBlur(self.rng.normal(0, 13 if self.plan.get("grade") == "sombre" else 5 if self.doc else 8, (H, W)).astype(np.float32), (0, 0), 0.8)[..., None] for _ in range(6)]
        fog = cv2.GaussianBlur(self.rng.normal(0, 1, (900, 2400)).astype(np.float32), (0, 0), 40)
        self.fog_tex = (fog - fog.min()) / (fog.max() - fog.min())

    # ---------- montage ----------
    KINDS = {"cut": 0.0, "fondu": 0.4, "noir": 0.9, "flash": 0.25}

    def transitions(self) -> list[tuple[str, float]]:
        """(type, durée) de l'entrée de chaque plan. Format long : un vocabulaire qui suit le récit, pas un fondu
        identique 70 fois (pilote Béhanzin du 12/12 : même fondu et même souffle à chaque plan, effet « gabarit »)."""
        out = [("cut", 0.0)]
        if not self.shots:
            return out
        reperes = [a for (a, _, _), ln in zip(self.tl.lines, self.plan.get("lines", []))
                   if isinstance(ln.get("repere"), str) and ln["repere"].strip()]
        hits = [self.tl.t(h[0]) for h in (self.plan.get("music") or {}).get("hits", []) if float(h[1]) >= 0.7]
        soft = {"map", "journal", "card", "film", "split"}
        for prev, s in zip(self.shots, self.shots[1:]):
            want = s.get("transition")
            if self.doc and want not in self.KINDS:
                from . import documentaire as D
                a, b = prev.get("type", "image"), s.get("type", "image")
                out.append(("noir", D.NOIR) if any(abs(s["t0"] - r) < 0.6 for r in reperes) and "noir" not in (a, b)
                           else ("cut", 0.0) if a == b == "film" and prev.get("film") == s.get("film")
                           else ("fondu", D.FONDU)); continue
            if want in self.KINDS:
                d = float(s.get("transition_s", self.KINDS[want] if self.fmt == "long" else min(0.22, self.KINDS[want])))
                out.append((want, d)); continue
            if self.fmt != "long":
                out.append(("fondu", 0.22)); continue
            if any(abs(s["t0"] - r) < 0.6 for r in reperes):
                out.append(("noir", 0.9))
            elif any(abs(s["t0"] - h) < 0.2 for h in hits):
                out.append(("cut", 0.0))
            elif prev.get("type", "image") in soft or s.get("type", "image") in soft:
                out.append(("fondu", 0.7))
            else:
                out.append(("fondu", 0.4))
        return out

    def swooshes(self) -> list[float] | None:
        """Souffles des bruitages : Short = à chaque plan (comme avant) ; long = seulement aux passages par le noir
        et aux éclairs (ailleurs, le silence entre deux plans fait plus « documentaire »)."""
        if self.fmt != "long":
            return None
        return [s["t0"] for s, (k, _) in zip(self.shots, self.trans) if k in ("noir", "flash")]

    def _ensure_motion(self) -> None:
        """Format long : une image fixe de plus de 5 s doit bouger un peu (une archive figée 10 s fait diaporama).
        Si le cadrage demandé ne bouge presque pas, une lente poussée vers l'avant est ajoutée (6 à 10 %)."""
        for s in self.shots:
            if s.get("type", "image") not in ("image", "reconstitution") or len(s.get("keys") or []) < 2 \
                    or s.get("fx", {}).get("fixe"):
                continue
            d = s["t1"] - s["t0"]
            k0, k1 = s["keys"][0], s["keys"][-1]
            amp = abs(k1[3] - k0[3]) + abs(k1[1] - k0[1]) + abs(k1[2] - k0[2])
            if d >= 5 and amp < 0.05:
                push = 0.9 if d >= 10 else 0.94
                s["keys"] = [list(k) for k in s["keys"]]
                s["keys"][-1][3] = float(k0[3]) * push

    # ---------- vérifications ----------
    def _check_shots(self):
        if not self.shots:
            raise ValueError("plan.json : aucun plan")
        if self.shots[0]["t0"] > 0.01:
            raise ValueError("plan.json : le premier plan doit commencer à 0")
        for a, b in zip(self.shots, self.shots[1:]):
            if abs(a["t1"] - b["t0"]) > 0.05:
                raise ValueError(f"plan.json : trou ou chevauchement entre {a['from']}→{a['to']} et {b['from']}→{b['to']}")
        if self.shots[-1]["t1"] < self.tl.dur - 0.05:
            raise ValueError("plan.json : le dernier plan doit aller jusqu'à \"fin\"")
        for s in self.shots:
            kind = s.get("type", "image")
            if kind == "film":
                seg = self.film_path(s)
                if not seg.exists():
                    raise ValueError(f"plan.json : extrait de film « {seg.name} » absent de film/ (plan film {s['from']}) : "
                                     "lancer fetch")
                need = (s["t1"] - s["t0"]) * float(s.get("speed", 1.0)) + float(s.get("decale", 0))
                have = films.probe_frames(seg) / films.FPS
                if need > have + 0.05:
                    raise ValueError(f"plan.json : le plan film {s['from']} dure {need:.1f} s, l'extrait n'a que "
                                     f"{have:.1f} s (fin du film ?) : avance « start » ou raccourcis le plan")
            for key in [s.get("image"), s.get("background"), (s.get("top") or {}).get("image"), (s.get("bottom") or {}).get("image"),
                        *scenes.images_de(s)]:
                if key and not (self.ep / "img" / f"{key}.jpg").exists():
                    raise ValueError(f"plan.json : image « {key} » absente de img/ (plan {kind} {s['from']})")

    # ---------- sources ----------
    def img(self, key: str) -> np.ndarray:
        if key not in self.images:
            rgb = cv2.imread(str(self.ep / "img" / f"{key}.jpg"), cv2.IMREAD_COLOR)[..., ::-1]
            self.images[key] = self.sourd(rgb) if self.doc and self.realiste(key) else self.grade(rgb)
        return self.images[key]

    def realiste(self, key: str | None) -> bool:
        return ((self.plan.get("reconstitutions") or {}).get(key) or {}).get("style") == "realiste"

    @staticmethod
    def sourd(rgb: np.ndarray) -> np.ndarray:
        """Reconstitution réaliste : couleurs sourdes. L'archive est en noir et blanc : on ne confond pas les deux."""
        a = rgb.astype(np.float32); g = a.mean(axis=2, keepdims=True)
        a = 255 * (np.clip(g + (a - g) * 0.72, 0, 255) / 255) ** 1.12
        return np.clip(a * 0.94 + 4, 0, 255).astype(np.uint8)

    def grade(self, rgb: np.ndarray, stretch: bool = True) -> np.ndarray:
        """Étalonnage de la chaîne, le même pour les images et les films (un film ne doit pas « sauter » à l'œil)."""
        a = rgb.astype(np.float32)
        if self.doc:             # noir et blanc homogène : chaque document étalé sur la même plage de gris
            y = cv2.cvtColor(np.ascontiguousarray(rgb), cv2.COLOR_RGB2GRAY).astype(np.float32)
            lo, hi = np.percentile(y[::4, ::4], (1, 99.3)) if stretch else (0, 255)
            y = 10 + np.clip((y - lo) / max(40.0, hi - lo), 0, 1) ** 1.06 * 222
            return np.repeat(y[..., None], 3, axis=2).astype(np.uint8)
        g = a.mean(axis=2, keepdims=True)
        grade = self.plan.get("grade", "clair")
        if grade == "sepia":     # ancien rendu : sépia marqué, sombre
            a = 0.35 * a + 0.65 * np.concatenate([g * 1.07, g * 0.98, g * 0.84], axis=2)
        elif grade == "sombre":  # 22/12/2026 : noir et blanc dur, noirs denses, comme les archives d'actualités
            g = 255 * (np.clip(g, 0, 255) / 255) ** 0.9      # visages et détails lisibles ; noirs denses quand même
            a = np.concatenate([g, g, g], axis=2)
            a = (a - 122) * 1.2 + 128
        elif grade == "clair":   # défaut (2/12/2026) : teinte chaude légère et image éclaircie, pour le flux Shorts
            a = 0.6 * a + 0.4 * np.concatenate([g * 1.06, g * 1.0, g * 0.9], axis=2)
            a = 255 * (np.clip(a, 0, 255) / 255) ** 0.82
        a = (a - a.mean()) * 1.18 + a.mean()
        return np.clip(a, 0, 255).astype(np.uint8)

    def film_path(self, s: dict) -> Path:
        return self.ep / "film" / films.segment_name(s["film"], films.parse_start(s.get("start", 0)))

    def film_frame(self, s: dict, t: float, u: float) -> np.ndarray:
        """Plan filmé : l'image du film au bon instant, étalonnée comme les archives, cadrée (plein écran par défaut,
        ou film entier sur fond flou), légère poussée de caméra si aucun cadrage n'est donné."""
        seg = self.film_path(s)
        rd = self.readers.get(seg.name)
        if rd is None:
            rd = self.readers[seg.name] = films.Reader(seg)
        idx = int(round(((t - s["t0"]) * float(s.get("speed", 1.0)) + float(s.get("decale", 0))) * films.FPS))
        src = self.grade(rd.frame(idx), stretch=False)       # niveaux fixes : pas de scintillement d'une image à l'autre
        if self.doc:                              # le film entier dans son format, sur noir, sans ses bords abîmés
            ih, iw = src.shape[:2]; my, mx = int(ih * 0.012), int(iw * 0.02)
            return self.fenetre(src[my:ih - my, mx:iw - mx], *(s.get("keys") and keyed(s["keys"], u) or (.5, .5, 1.0)))
        cx, cy, h = keyed(s.get("keys") or [[0, .5, .5, 1.0], [1, .5, .5, .94]], u)
        if s.get("cadre") == "entier":
            ih, iw = src.shape[:2]; sc = min(W / iw, H / ih) * (1 / max(h, 0.5))
            fit = cv2.resize(src, (max(2, int(iw * sc)), max(2, int(ih * sc))), interpolation=cv2.INTER_LINEAR)
            back = cv2.GaussianBlur(self.crop(None, .5, .5, 1.0, src=cv2.resize(src, (iw // 4, ih // 4))), (0, 0), 12)
            fr = back.astype(np.float32) * 0.35
            paste(fr, np.dstack([fit, np.full(fit.shape[:2], 255, np.uint8)]), W / 2, H / 2)
        else:
            fr = self.crop(None, cx, cy, h, src=src).astype(np.float32)
        fx = s.get("fx", {})
        if fx.get("gray"):
            fr[:] = fr.mean(axis=2, keepdims=True)
        if fx.get("dark"):
            fr *= 1 - float(fx["dark"])
        return fr

    def largeur(self, ratio: float) -> int:
        """Largeur de la fenêtre d'un document montré dans son format (style documentaire), pleine à partir de ~16:9."""
        return W if ratio > 1.7 else int(H * ratio) // 2 * 2

    def fenetre(self, src: np.ndarray, cx: float, cy: float, h: float) -> np.ndarray:
        ww = self.largeur(src.shape[1] / src.shape[0]); x0 = (W - ww) // 2
        fr = np.zeros((H, W, 3), np.float32)
        fr[:, x0:x0 + ww] = self.crop(None, cx, cy, h, ww, H, src=src)
        return fr

    def doc_x(self, s: dict) -> int:
        """Bord gauche des légendes : dans l'image quand elle ne remplit pas l'écran, jamais à cheval sur son bord."""
        ratio = 1.78
        if s.get("type") == "film":
            ratio = self.readers[self.film_path(s).name].ratio if self.film_path(s).name in self.readers else 4 / 3
        elif s.get("cadre") == "entier" and s.get("image"):
            a = self.img(s["image"]); ratio = a.shape[1] / a.shape[0]
        ww = self.largeur(ratio)
        return 90 if ww == W or ww < 1000 else (W - ww) // 2 + 44

    def crop(self, key, cx, cy, h, ow=None, oh=None, src: np.ndarray | None = None) -> np.ndarray:
        ow, oh = ow or W, oh or H               # taille du format choisi (pas celle connue au chargement du module)
        a = self.img(key) if src is None else src; ih, iw = a.shape[:2]
        ch = h * ih; cw = ch * ow / oh
        if cw > iw:
            cw = iw; ch = cw * oh / ow
        x0 = min(max(cx * iw - cw / 2, 0), iw - cw); y0 = min(max(cy * ih - ch / 2, 0), ih - ch); s = ow / cw
        return cv2.warpAffine(a, np.float32([[s, 0, -x0 * s], [0, s, -y0 * s]]), (ow, oh), flags=cv2.INTER_CUBIC if self.doc else cv2.INTER_LINEAR,
                              borderMode=cv2.BORDER_REFLECT)

    def depth_of(self, key: str) -> np.ndarray | None:
        """Carte de profondeur de l'archive (depth.py), à la taille de l'image, ou None (plan plat)."""
        if key not in self.depths:
            d = depth.load(self.ep / "img" / f"{key}.jpg")
            ih, iw = self.img(key).shape[:2]
            self.depths[key] = None if d is None else cv2.resize(d, (iw, ih))
        return self.depths[key]

    def depth_strength(self, s: dict) -> float:
        """Relief du plan : `fx.depth` (0 à 1,5) ; par défaut 1 pour le premier plan (il doit bouger dès l'image 0)."""
        fx = s.get("fx", {})
        if self.doc:                            # pas d'effet de relief : l'archive reste une photographie
            ok = self.plan.get("varie") and s.get("type") == "reconstitution" and s.get("cadre") != "entier"
            return min(0.5, float(fx.get("depth", 0.25))) if ok else 0.0      # l'image générée, elle, prend vie
        if s.get("type") == "journal":
            return 0.0                          # une page imprimée reste plate (le relief déformerait le texte)
        if "depth" in fx:
            return float(fx["depth"])
        return 1.0 if self.shots and s is self.shots[0] else 0.0

    def fog(self, t: float) -> np.ndarray:
        x = int(80 + t * 60) % 1200
        f = cv2.resize(self.fog_tex[:, x:x + 506], (W, H))
        return np.array([28, 34, 40], np.float32) + f[..., None] * np.array([63, 70, 76], np.float32)

    def blurred(self, key: str | None) -> np.ndarray:
        if not key:
            return self.fog(0)
        return cv2.GaussianBlur(self.crop(key, 0.5, 0.5, 1.0).astype(np.float32), (0, 0), 18) * 0.35

    # ---------- habillage ----------
    def _stamp(self, text, size):
        f = self.tf(size); bw = f.getbbox(text)[2]; w, h = bw + 90, int(size * 1.55)
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([8, 8, w - 8, h - 8], outline=RED + (240,), width=max(6, size // 13))
        d.text((45, int(size * 0.12)), text, font=f, fill=RED + (240,))
        a = np.asarray(im).astype(np.float32); a[..., 3][self.rng.random(a.shape[:2]) < 0.14] *= 0.2
        out = Image.fromarray(a.astype(np.uint8)).rotate(-8, expand=True, resample=Image.BICUBIC)
        if out.width > L["MAXW"]:
            out = out.resize((L["MAXW"], int(out.height * L["MAXW"] / out.width)))
        return np.asarray(out)

    def _label(self, text, size=42):
        if self.doc:
            return self._legende(text)
        f = font(MONT, size, "ExtraBold"); bw = f.getbbox(text)[2]
        im = Image.new("RGBA", (bw + 56, int(size * 1.9)), (14, 12, 10, 225))
        ImageDraw.Draw(im).text((28, int(size * 0.35)), text, font=f, fill=(245, 238, 222, 255))
        if im.width > L["MAXW"]:
            im = im.resize((L["MAXW"], int(im.height * L["MAXW"] / im.width)))
        return np.asarray(im)

    def _legende(self, text: str, size: int = 30, var: tuple = (400, 100)) -> np.ndarray:
        """Style documentaire : texte fin, sans cadre, avec une ombre douce pour rester lisible sur une image claire."""
        f = font(ARCHIVO, size, var); p = 24
        im = Image.new("RGBA", (int(f.getlength(text)) + 2 * p, int(size * 1.4) + 2 * p), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((p, p), text, font=f, fill=(228, 228, 228, 255))
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(7)).point(lambda v: min(200, int(v * 1.9))))
        sh.alpha_composite(im)
        return np.asarray(sh)

    def _plaque(self, text: str, sub: str = "") -> np.ndarray:
        """Qui, où, quand (29/12/2026) : capitales blanches étroites, petite ligne grise, filet rouge à gauche."""
        size = 66
        while font(ARCHIVO, size, (800, 78)).getlength(text) > W * 0.62 and size > 40:
            size -= 2
        f, fs = font(ARCHIVO, size, (800, 78)), font(ARCHIVO, 32, (450, 100)); p = 30
        h = int(size * 1.12) + (48 if sub else 0); w = int(max(f.getlength(text), fs.getlength(sub))) + 30
        im = Image.new("RGBA", (w + 2 * p, h + 2 * p), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([p, p, p + 6, p + h], fill=self.accent + (255,))
        d.text((p + 28, p + int(size * 0.94)), text, font=f, fill=(246, 246, 244, 255), anchor="ls")
        if sub:
            d.text((p + 28, p + h - 9), sub, font=fs, fill=(205, 205, 202, 255), anchor="ls")
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(11)).point(lambda v: min(210, int(v * 2.0))))
        sh.alpha_composite(im)
        return np.asarray(sh)

    @lru_cache(maxsize=32)
    def _mot(self, text: str, seul: bool) -> np.ndarray:
        size = 190 if seul else 96
        while font(ARCHIVO, size, (820, 78)).getlength(text) > W * 0.78 and size > 44:
            size -= 4
        return self._legende(text, size, (820, 78))

    def mots_frame(self, s: dict, t: float, u: float) -> np.ndarray:
        """Une idée difficile en 1 à 3 mots (ou un chiffre), sur une archive floutée qui avance doucement."""
        q = 4
        a = self.crop(s["background"], .5, .5, 1 - 0.08 * u, W // q, H // q).astype(np.float32)
        fr = cv2.resize(cv2.GaussianBlur(a, (0, 0), 4.5), (W, H), interpolation=cv2.INTER_CUBIC).clip(0, 255) * 0.42
        ms = s.get("mots") or []; seul = len(ms) == 1
        sp = [self._mot(str(m["text"]), seul) for m in ms]; pas = 132
        x0 = int(W * 0.12); y0 = H / 2 - (len(ms) - 1) * pas / 2
        for i, (m, im) in enumerate(zip(ms, sp)):
            ta = self.tl.t(m["at"]) if m.get("at") is not None else s["t0"] + 0.5 + 0.9 * i
            v = ease((t - ta) / 0.5)
            if v <= 0:
                continue
            y = y0 + i * pas
            if seul:
                paste(fr, im, W / 2, y + (1 - v) * 16, v)
                continue
            haut = int(38 * v); fr[int(y) - haut:int(y) + haut, x0 - 8:x0] = self.accent
            paste(fr, im, x0 + 12 + im.shape[1] / 2, y, v)
        if s.get("source"):
            im = self._mot_source(str(s["source"])); paste(fr, im, W / 2 if seul else x0 + im.shape[1] / 2, H - 120, ease(u * 4 - 0.5))
        return fr

    @lru_cache(maxsize=16)
    def _mot_source(self, text: str) -> np.ndarray:
        return self._legende(text, 28)

    def carte_frame(self, s: dict, t: float) -> np.ndarray:
        k = id(s)
        if k not in self.cartes:
            self.cartes[k] = carte.Carte(s, self.tl.t, (W, H))
        return self.cartes[k].frame(t, paste)

    def _hook(self, lines, date: str = ""):
        """Carton d'accroche des 3,6 premières secondes ; `hook_date` (« 1892 », « 1891 · KATANGA ») au-dessus, en très
        gros : la date dit en une demi-seconde qu'il s'agit d'une histoire vraie et situe l'époque (Shorts natifs,
        21/12/2026). Charte du 23/12/2026 : la 1re ligne (la date, sinon la 1re phrase) en blanc sur la bande rouge
        texturée de la bannière, la dernière en or."""
        top = 0
        if date:
            size = 230
            while self.tf(size).getbbox(date)[2] > W - 160 and size > 90:
                size -= 6
            top = size + 70
        im = Image.new("RGBA", (W, 480 + top), (0, 0, 0, 0)); d = ImageDraw.Draw(im)

        def on_band(y, hgt):
            b = Image.fromarray(charte.band(W, hgt)).convert("RGBA"); im.alpha_composite(b, (0, max(0, y)))
        if date:
            f = self.tf(size); x0, y0, x1, y1 = f.getbbox(date)
            on_band(0, size + 50)
            d.text(((W - x1) // 2, 25 + (size - y1 - y0) // 2), date, font=f, fill=self.white + (255,), stroke_width=4,
                   stroke_fill=INK + (255,))
        for i, tx in enumerate(lines[:3]):
            size = 116
            while self.tf(size).getbbox(tx)[2] > W - 140 and size > 60:
                size -= 4
            f = self.tf(size); bw = f.getbbox(tx)[2]
            y = top + 10 + i * 145
            if i == 0 and not date:
                on_band(y - 12, 145)
            c = charte.OR if i == len(lines) - 1 and len(lines) > 1 else self.white
            d.text(((W - bw) // 2, y), tx, font=f, fill=c + (255,), stroke_width=8, stroke_fill=INK + (255,))
        return np.asarray(im)

    def _header(self, tx):
        if not tx:
            return None
        f = self.tf(L["HEADER_SIZE"]); bw = f.getbbox(tx)[2]
        im = Image.new("RGBA", (bw + 60, int(L["HEADER_SIZE"] * 1.75)), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((30, 10), tx, font=f, fill=(250, 246, 236, 255), stroke_width=6, stroke_fill=INK + (255,))
        return np.asarray(im)

    def tf(self, size: int) -> ImageFont.FreeTypeFont:
        """Police des titres de la chaîne (Archivo étroite, comme le logo)."""
        return font(self.tfont, size, self.tvar)

    def _question(self, texte: str) -> np.ndarray:
        """La question des 3 dernières secondes : blanc sur bandes rouges, deux lignes au plus."""
        from .miniatures import _lignes
        rows = _lignes(texte, 2 if len(texte) > 22 else 1); size = 84
        while size > 40 and max(self.tf(size).getlength(r) for r in rows) > W - 200:
            size -= 4
        f = self.tf(size); hl = int(size * 1.42)
        im = Image.new("RGBA", (W, (hl + 8) * len(rows)), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        for i, r in enumerate(rows):
            lg = f.getlength(r); x, y = (W - lg) / 2, i * (hl + 8); b = f.getbbox("H")
            d.rectangle((x - 26, y, x + lg + 26, y + hl), fill=RED + (255,))
            d.text((x, y + (hl - b[3] + b[1]) / 2 - b[1]), r, font=f, fill=WHITE + (255,))
        return np.asarray(im)

    def _endcard(self, title, sub):
        im = Image.new("RGBA", (W, 560), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        size = 150
        while title and self.tf(size).getbbox(title)[2] > W - 120:
            size -= 6
        rows = ([(title, self.tf(size), self.white, 0)] if title else []) + \
               [(s, font(MONT, 54, "Black"), self.accent, 230 + 75 * i) for i, s in enumerate(sub)]
        for tx, f, c, y in rows:
            bw = f.getbbox(tx)[2]; d.text(((W - bw) // 2, y), tx, font=f, fill=c + (255,), stroke_width=7, stroke_fill=INK + (255,))
        return np.asarray(im)

    def _watermark(self):
        b = self.plan.get("brand", {})
        # Shorts (24/12/2026, choix du créateur) : le nom « AVANT LES FRONTIÈRES », jamais le disque « AF » seul (YouTube
        # n'y montre pas le filigrane de la chaîne, ni TikTok ni Facebook)
        # 23/12/2026 (choix du créateur) : sur un épisode long, le nom « AVANT LES FRONTIÈRES » en haut à gauche, avec une
        # ombre douce pour rester lisible sur les ciels clairs (`watermark_long` : chemin de l'image, ou false)
        if self.fmt == "long":
            lw = b.get("watermark_long", False)
            if not lw:
                return None
            path = ASSETS_DIR / (lw if isinstance(lw, str) else b.get("watermark", charte.LOGO))
            w, op = int(b.get("watermark_long_width", 250)), float(b.get("watermark_long_opacity", 0.95))
            x, y = int(b.get("watermark_long_x", 36)), int(b.get("watermark_long_y", 28))
        else:
            path = ASSETS_DIR / b.get("watermark", "frontieres/images/avant_les_frontieres_watermark.png")
            w, op = int(b.get("watermark_width", 230)), float(b.get("watermark_opacity", 0.85))
            x, y = int(b.get("watermark_x", 42)), int(b.get("watermark_y", 56))
        if not path.exists():
            return None
        im = Image.open(path).convert("RGBA")
        im = im.resize((w, int(im.height * w / im.width)), Image.LANCZOS)
        return np.asarray(im), op, x, y

    def caption(self, i: int) -> np.ndarray:
        if i in self.caps:
            return self.caps[i]
        words = self.tl.chunks[i][2]
        toks = [re.sub(r"[,.:;]+$", "", w[2]).replace(" ", " ").upper() for w in words]

        def hot(w):
            parts = re.sub(r"[^\w'’ -]", "", w.lower()).split(" ")
            return any(p in self.keywords for p in parts) or bool(re.search(r"\d", w))
        cols = [self.accent if hot(w[2]) else self.white for w in words]
        f = font(MONT, 94, "Black"); sp = 26; widths = [f.getbbox(t)[2] for t in toks]
        tw = sum(widths) + sp * (len(toks) - 1); pad = 30
        im = Image.new("RGBA", (tw + 2 * pad, 150), (0, 0, 0, 0)); d = ImageDraw.Draw(im); x = pad
        for t, c, wd, w in zip(toks, cols, widths, words):
            if self.surligne and hot(w[2]):
                _, by0, _, by1 = f.getbbox(t)
                d.rectangle([x - 12, 18 + by0 - 10, x + wd + 12, 18 + by1 + 10], fill=self.accent + (255,))
                light = sum(self.accent) > 450                     # bandeau clair : texte noir ; bandeau coloré : blanc
                d.text((x, 18), t, font=f, fill=(INK if light else self.white) + (255,))
            else:
                d.text((x, 18), t, font=f, fill=c + (255,), stroke_width=9, stroke_fill=INK + (255,))
            x += wd + sp
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(10)).point(lambda v: v * 0.6))
        out = Image.new("RGBA", im.size, (0, 0, 0, 0)); out.alpha_composite(sh, (0, 6)); out.alpha_composite(im)
        a = np.asarray(out)
        if a.shape[1] > W - 60:
            a = cv2.resize(a, (W - 60, int(a.shape[0] * (W - 60) / a.shape[1])))
        self.caps[i] = a
        return a

    # ---------- miniature (cover) ----------
    def cover(self, out: Path) -> Path:
        """Miniature YouTube, style « documentaire » (affiche.py, 24/12/2026). Short 9:16 : `"miniature": ["LIGNE CHOC",
        "SOUS-LIGNE"]` (sinon l'accroche) et `"miniature_date": "1957 • ACCRA"` (sinon `hook_date`). Long 16:9 :
        `"miniature": ["TITRE", "ACCROCHE", "Sous-titre"]`, `"miniature_date": "1892 — HISTOIRE DU DAHOMEY"` et
        `"miniature_fond": "<clé>"` (seconde archive dans la brume). `"miniature_image": "<clé>"` : le portrait du héros
        (sinon l'archive d'ouverture) ; `"miniature_visage": [cx, cy, h]` si la tête est mal trouvée, `false` pour un objet."""
        keep = (self.captions, self.bands, self.paroles, self.header, self.shots, self.trans, self.wm, self.hook, self.labels)
        self.captions, self.bands, self.paroles, self.header = False, [], [], None
        self.wm = self.hook = None; self.labels = []
        if self.plan.get("miniature_image"):     # l'archive la plus forte du sujet, même si la vidéo ouvre ailleurs
            self.shots = [{"type": "image", "image": self.plan["miniature_image"], "t0": 0.0, "t1": self.tl.dur,
                           "keys": self.plan.get("miniature_keys") or [[0, 0.5, 0.45, 0.75]]}]
            self.trans = [("cut", 0.0)]
        try:
            s0 = self.shots[0]
            t = min(s0["t1"] - 0.05, s0["t0"] + 0.4 * (s0["t1"] - s0["t0"]))
            scene = self.frame(int(t * FPS))
            key = s0.get("image"); p = self.plan
            src = self.ep / "img" / f"{key}.jpg"
            rows = p.get("miniature") or (p.get("hook") if self.fmt == "short" else None) or [p.get("end_title") or p.get("title", "")]
            date = p.get("miniature_date", p.get("hook_date") or "")
            fond = self.ep / "img" / f"{p.get('miniature_fond')}.jpg"
            k0 = (s0.get("keys") or [None])[0]
            if p.get("miniature_style") and key and src.exists():      # « une idée » (miniatures.py, 30/12/2026)
                from . import miniatures
                ia = p.get("miniature_ia") or {}

                def lit(k):
                    if k in miniatures.DESSINS:
                        return miniatures.dessin(k)
                    if k in ia:
                        im = miniatures.image_ia(self.ep, p, k)
                        if im is None:
                            self.alertes_miniature.append(f"image IA « {k} » indisponible : relance plus tard ou prends une archive")
                        return im
                    f = self.ep / "img" / f"{k}.jpg"
                    return Image.open(f) if f.exists() else None
                arch = lambda ks: [im for k in ks or [] if (im := lit(k)) is not None]     # noqa: E731
                txt = "\n".join(str(x) for x in rows if str(x).strip()); idt = dict(accent=str(p.get("miniature_accent") or ""), lueur=p.get("miniature_lueur", "chaude"),
                    couleurs=p.get("miniature_couleurs"), date=str(p.get("miniature_date") or ""))
                self.alertes_miniature: list[str] = []
                cal = [({"couleur": c["image"] in ia, **c}, im) for c in p.get("miniature_calques") or [] if (im := lit(c["image"])) is not None]; duo = arch(p.get("miniature_images"))
                st = p["miniature_style"]
                if st == "libre" and cal:
                    fr = miniatures.libre(self.fmt, cal, txt, p.get("miniature_texte"), decor_im=miniatures.decor(self.ep, p),
                                          alertes=self.alertes_miniature, **idt)
                elif st == "recit" and len(duo) == 2:
                    fr = miniatures.recit(*duo, txt, tuple(p["miniature_images"]), ia, t=p.get("miniature_texte"), alertes=self.alertes_miniature, **idt)
                else:
                    fr = miniatures.compose(self.fmt, Image.open(src), txt, st, idt["accent"], idt["lueur"], p.get("miniature_visage"),
                                            miniatures.decor(self.ep, p), p.get("miniature_y"), k0[1:4] if k0 else None, duo,
                                            arch(p.get("miniature_photos")))
            else:
                fr = affiche.compose(self.fmt, scene, Image.open(src) if key and src.exists() else None, str(date),
                                     [str(x) for x in rows if x][:3], p.get("miniature_visage"), k0[1:4] if k0 else None,
                                     Image.open(fond) if p.get("miniature_fond") and fond.exists() else None)
        finally:
            self.captions, self.bands, self.paroles, self.header, self.shots, self.trans, self.wm, self.hook, self.labels = keep
        out.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(fr).save(out, quality=88)
        if out.stat().st_size > 1_900_000:
            Image.fromarray(fr).save(out, quality=72)
        return out

    # ---------- sous-titres en bandeaux ----------
    def _band_sprite(self, rows: tuple[str, ...]) -> np.ndarray:
        """Bandeaux noirs sur blanc, un par ligne, alignés à gauche (Archivo, la police de la chaîne)."""
        f = font(self.tfont, 66 if self.fmt == "short" else 48, (700, 90) if self.tfont == ARCHIVO else None)
        pad, gap = 18, 8
        hs = [f.getbbox(r)[3] + 2 * pad for r in rows]; ws = [f.getlength(r) + 2 * pad for r in rows]
        im = Image.new("RGBA", (int(max(ws)) + 4, sum(hs) + gap * (len(rows) - 1)), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        y = 0
        for r, w, h in zip(rows, ws, hs):
            d.rectangle([0, y, w, y + h], fill=(250, 250, 248, 255))
            d.text((pad, y + pad - 4), r, font=f, fill=INK + (255,)); y += h + gap
        return np.asarray(im)

    def _bands(self) -> list[tuple[float, float, np.ndarray]]:
        """Chaque phrase du narrateur en écrans de 4 lignes au plus (26 signes par ligne), au rythme de la voix."""
        from .timeline import split_words
        par = [(a, b) for a, b, _k, _t in self.tl.paroles]
        out = []
        for a, b, text in self.tl.lines:
            if any(abs(a - pa) < 1e-3 for pa, _ in par):
                continue
            words = split_words([(a, b, text)])
            screens, rows, cur, first = [], [], "", None
            for w0, w1, w in words:
                w = re.sub(r"([:;?!»])$", "\u00a0\\1", w)        # « trente-six : », « haine ? » (typographie française)
                first = w0 if first is None else first
                if cur and len(cur) + 1 + len(w) > 26:
                    rows.append(cur); cur = w
                    if len(rows) == 4:
                        screens.append((first, w0, tuple(rows))); rows, first = [], w0
                else:
                    cur = f"{cur} {w}".strip()
            rows.append(cur)
            screens.append((first, b, tuple(r for r in rows if r)))
            for i, (s0, s1, rws) in enumerate(screens):
                end = screens[i + 1][0] if i + 1 < len(screens) else b + 0.25
                out.append((s0, end, self._band_sprite(rws)))
        return out

    # ---------- paroles d'archives ----------
    def _paroles(self) -> list[dict]:
        if not self.tl.paroles:
            return []
        from . import paroles as P
        from .timeline import LEAD_IN, split_words
        wav = self.ep / "voice" / "voice.wav"
        x = None
        if wav.exists():
            import wave as _w
            with _w.open(str(wav)) as w:
                sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        out = []
        for a, b, key, text in self.tl.paroles:
            m = P.meta_for(self.plan, key)
            env = None
            if x is not None:
                seg = x[int((a - LEAD_IN) * sr):int((b - LEAD_IN) * sr)]
                env = P.envelope(seg) if len(seg) else None
            words = split_words([(a, b, text)])
            subs, cur, c0 = [], [], a           # sous-titres : 2 lignes de 30 signes au plus par écran
            for w0, w1, w in words:
                trial = cur + [w]
                if cur and (len(" ".join(trial)) > 56):
                    subs.append((c0, w0, " ".join(cur))); cur, c0 = [w], w0
                else:
                    cur = trial
            if cur:
                subs.append((c0, b, " ".join(cur)))
            out.append({"t0": a, "t1": b, "env": env, "name": self._who(m.get("qui", ""), m.get("titre", "")),
                        "subs": [(s0, s1, self._speech_sub(tx)) for s0, s1, tx in subs]})
        return out

    def _who(self, qui: str, titre: str) -> np.ndarray:
        """Nom (carré rouge, blanc sur noir) et titre (gris sur noir) : qui parle, sans le son."""
        if self.doc:                              # ligne fine : « Thomas Sankara, président de la Haute-Volta »
            return self._legende(", ".join(x for x in (qui, titre) if x))
        fq = font(MONT, 54 if self.fmt == "short" else 40, "ExtraBold"); ft = font(MONT, 42 if self.fmt == "short" else 30, "SemiBold")
        wq = int(fq.getlength(qui)) + 110; wt = int(ft.getlength(titre)) + 50 if titre else 0
        hq, ht = int(fq.size * 1.55), (int(ft.size * 1.55) if titre else 0)
        im = Image.new("RGBA", (max(wq, wt), hq + ht), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([0, 0, wq, hq], fill=(250, 250, 248, 245))
        d.rectangle([22, hq // 2 - fq.size // 3, 22 + int(fq.size * 0.62), hq // 2 + fq.size // 3], fill=self.accent + (255,))
        d.text((44 + int(fq.size * 0.62), int(fq.size * 0.22)), qui, font=fq, fill=INK + (255,))
        if titre:
            d.rectangle([0, hq, wt, hq + ht], fill=(60, 60, 60, 230))
            d.text((22, hq + int(ft.size * 0.2)), titre, font=ft, fill=(245, 245, 245, 255))
        return np.asarray(im)

    def _speech_sub(self, text: str) -> np.ndarray:
        """Les mots de la personne : blanc, italique (Montserrat), centré, ombré ; deux lignes équilibrées."""
        if self.doc:
            f = font(ARCHIVO, 44, (450, 100)); words = text.split(); rows = [text]
            if f.getlength(text) > L["MAXW"]:
                cut = min(range(1, len(words)), key=lambda i: abs(f.getlength(" ".join(words[:i])) - f.getlength(" ".join(words[i:]))))
                rows = [" ".join(words[:cut]), " ".join(words[cut:])]
            sp = [self._legende(r, 44, (450, 100)) for r in rows]
            out = Image.new("RGBA", (max(x.shape[1] for x in sp), 58 * len(sp) + 52), (0, 0, 0, 0))
            for i, x in enumerate(sp):
                out.alpha_composite(Image.fromarray(x).crop((0, 0, x.shape[1], min(x.shape[0], out.height - i * 58))),
                                    ((out.width - x.shape[1]) // 2, i * 58))
            return np.asarray(out)
        f = font(MONT, 60 if self.fmt == "short" else 46, "Bold")       # pas d'italique dans la police : penché ensuite
        words = text.split(); best = [text]
        if f.getlength(text) > L["MAXW"]:
            cut = min(range(1, len(words)), key=lambda i: abs(f.getlength(" ".join(words[:i])) - f.getlength(" ".join(words[i:]))))
            best = [" ".join(words[:cut]), " ".join(words[cut:])]
        lh = int(f.size * 1.25); w = int(max(f.getlength(r) for r in best)) + 60; h = lh * len(best) + 40
        sl = 0.2; w += int(sl * h)
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        for i, r in enumerate(best):
            d.text(((w - f.getlength(r)) / 2, 20 + i * lh), r, font=f, fill=(255, 255, 255, 255),
                   stroke_width=3, stroke_fill=(0, 0, 0, 200))
        im = im.transform(im.size, Image.AFFINE, (1, sl, -sl * h, 0, 1, 0), resample=Image.BICUBIC)   # italique
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(9)).point(lambda v: v * 0.7))
        out = Image.new("RGBA", im.size, (0, 0, 0, 0)); out.alpha_composite(sh, (0, 4)); out.alpha_composite(im)
        a = np.asarray(out)
        if a.shape[1] > W - 60:
            a = cv2.resize(a, (W - 60, int(a.shape[0] * (W - 60) / a.shape[1])))
        return a

    def draw_parole(self, fr: np.ndarray, p: dict, t: float) -> None:
        v = min(1.0, (t - p["t0"] + 0.15) / 0.3, (p["t1"] + 0.25 - t) / 0.3)
        name = p["name"]
        if self.doc:                              # le nom les 5 premières secondes, ses mots en bas ; rien d'autre
            paste(fr, name, W / 2, H - 205, v * min(1.0, max(0.0, (p["t0"] + 5 - t) / 0.6)))
            sub = next((spr for s0, s1, spr in p["subs"] if s0 - 0.05 <= t < s1), None)
            if sub is not None:
                paste(fr, sub, W / 2, H - 130, v)
            return
        ny = CAPTION_Y - 170 if self.fmt == "short" else H - 250
        nx = 70 + name.shape[1] / 2
        # onde rouge : barres verticales qui suivent la voix, de part et d'autre du nom
        env = p["env"]
        if env is not None and len(env) and p["t0"] <= t < p["t1"]:
            k = min(len(env) - 1, int((t - p["t0"]) * FPS))
            bw, gap = 7, 6; n = (W - 120) // (bw + gap)
            y0 = int(ny + name.shape[0] / 2 + 46)
            for j in range(n):
                lv = env[max(0, min(len(env) - 1, k - (n // 2 - j) // 3))]
                hgt = int(6 + 38 * lv * (0.55 + 0.45 * abs(math.sin(j * 1.7 + t * 9))))
                x0 = 60 + j * (bw + gap)
                a = fr[y0 - hgt // 2:y0 + hgt // 2, x0:x0 + bw]
                a[:] = a * (1 - 0.9 * v) + np.array(self.accent, np.float32) * 0.9 * v
        paste(fr, name, nx, ny, v)
        sub = next((spr for s0, s1, spr in p["subs"] if s0 - 0.05 <= t < s1), None)
        if sub is not None:
            paste(fr, sub, W / 2, CAPTION_Y + 90, v)

    # ---------- carton citation ----------
    @lru_cache(maxsize=16)
    def _citation_cached(self, text: str, qui: str, source: str):
        f = font(MONT, 64 if self.fmt == "short" else 50, "ExtraBold"); fq = font(SERIF, 240)
        fs = font(MONT, 36 if self.fmt == "short" else 28, "SemiBold")
        maxw = L["MAXW"] - 40
        rows, cur = [], ""
        for wd in text.split():
            if cur and f.getlength(f"{cur} {wd}") > maxw:
                rows.append(cur); cur = wd
            else:
                cur = f"{cur} {wd}".strip()
        rows.append(cur)
        lh = int(f.size * 1.2); top = 190
        foot = (qui + (" · " + source if source else "")).upper()
        h = top + lh * len(rows) + 140
        im = Image.new("RGBA", (L["MAXW"] + 40, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.text((0, -60), "\u201c", font=fq, fill=self.accent + (255,))
        y = top
        for r in rows:
            d.text((0, y), r, font=f, fill=(255, 255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0, 160)); y += lh
        d.rectangle([0, y + 30, L["MAXW"] * 0.75, y + 34], fill=(255, 255, 255, 220))
        d.text((0, y + 54), foot, font=fs, fill=(225, 225, 225, 255))
        return np.asarray(im)

    def citation_frame(self, s: dict, t: float, u: float) -> np.ndarray:
        """Portrait assombri, guillemet rouge, ses mots en gros, qui et où : on lit la citation sans le son."""
        cx, cy, h = keyed(s.get("keys") or [[0, 0.5, 0.45, 1.0]], u)
        fr = self.crop(s["image"], cx, cy, h).astype(np.float32)
        fr[:] = fr.mean(axis=2, keepdims=True) * 0.42
        card = self._citation_cached(s.get("text", ""), s.get("qui", ""), s.get("source", ""))
        v = ease(min(1.0, u * 5))
        paste(fr, card, 50 + card.shape[1] / 2, H * 0.5 + (1 - v) * 30, v)
        return fr

    # ---------- plans ----------
    def shot_frame(self, s: dict, t: float) -> np.ndarray:
        u = (t - s["t0"]) / max(1e-6, s["t1"] - s["t0"]); kind = s.get("type", "image")
        if kind == "noir":
            return np.zeros((H, W, 3), np.float32)
        if kind == "fog":
            return self.fog(t)
        if kind == "split" and W > H:          # format long : gauche / droite
            left = self.crop(s["top"]["image"], *keyed(s["top"]["keys"], u), W // 2, H)
            right = self.crop(s["bottom"]["image"], *keyed(s["bottom"]["keys"], u), W // 2, H)
            fr = np.concatenate([left, right], 1).astype(np.float32); fr[:, W // 2 - 4:W // 2 + 4] = 245
            for txt, x in zip(s.get("labels", []), (W // 4, 3 * W // 4)):
                paste(fr, self._label_cached(txt), x, H - 150)
            return fr
        if kind == "split":
            top = self.crop(s["top"]["image"], *keyed(s["top"]["keys"], u), W, H // 2)
            bot = self.crop(s["bottom"]["image"], *keyed(s["bottom"]["keys"], u), W, H // 2)
            fr = np.concatenate([top, bot], 0).astype(np.float32); fr[H // 2 - 5:H // 2 + 5] = 245
            for txt, y in zip(s.get("labels", []), (H // 2 - 70, H // 2 + 80)):
                paste(fr, self._label_cached(txt), W / 2, y)
            return fr
        if kind in scenes.TYPES:
            return self.scenes.frame(s, t)
        if kind == "mots":
            return self.mots_frame(s, t, u)
        if kind == "map" and self.plan.get("carte") == "animee":
            return self.carte_frame(s, t)
        if kind == "map" and self.doc:
            m = self.map_frame(s, t, u)
            return np.repeat(m.mean(axis=2, keepdims=True), 3, axis=2).astype(np.float32)
        if kind == "map":
            return self.map_frame(s, t, u)
        if kind == "sign":
            return self.sign_frame(s, u)
        if kind == "journal":
            return self.journal_frame(s, u)
        if kind == "film":
            return self.atmo(self.film_frame(s, t, u), s, t)
        if kind == "citation":
            return self.citation_frame(s, t, u)
        if kind == "card":
            fr = self.blurred(s.get("background")).copy() if s.get("background") else self.fog(t)
            v = ease(u * 4)
            paste(fr, self._card_cached(s.get("title", ""), s.get("sub", "")), W / 2, L["CARD_Y"] - (1 - v) * 60, v, 0.9 + 0.1 * v)
            return fr
        cx, cy, h = keyed(s["keys"], u); fx = s.get("fx", {})
        if fx.get("shake"):
            cx += 0.004 * math.sin(t * 37) + 0.003 * math.sin(t * 23); cy += 0.004 * math.sin(t * 29)
        if self.doc and s.get("cadre") == "entier":
            return self.fenetre(self.img(s["image"]), cx, cy, h)
        if s.get("cadre") == "entier":          # document ou objet en hauteur montré en entier, fond flou sur les côtés
            a = self.img(s["image"]); ih, iw = a.shape[:2]; sc = min(W / iw, H / ih) / max(h, 0.5)
            fit = cv2.resize(a, (max(2, int(iw * sc)), max(2, int(ih * sc))), interpolation=cv2.INTER_AREA)
            fr = self.blurred(s["image"]).copy()
            paste(fr, np.dstack([fit, np.full(fit.shape[:2], 255, np.uint8)]), W / 2, H / 2)
            fr = fr.astype(np.float32)
            if fx.get("gray"):
                fr[:] = fr.mean(axis=2, keepdims=True)
            return fr
        fr = self.crop(s["image"], cx, cy, h)
        k = self.depth_strength(s)
        dmap = self.depth_of(s["image"]) if k > 0 else None
        if dmap is not None:
            dx, dy, dz = depth.motion(u, k)
            fr = depth.warp(fr, self.crop(s["image"], cx, cy, h, src=dmap), dx, dy, dz)
        fr = fr.astype(np.float32)
        if fx.get("gray"):
            fr[:] = fr.mean(axis=2, keepdims=True)
        if fx.get("dark"):
            fr *= 1 - float(fx["dark"])
        return self.atmo(fr, s, t)

    # ---------- ambiances (fx.atmo) ----------
    def atmo(self, fr: np.ndarray, s: dict, t: float) -> np.ndarray:
        """Fumée, braises, poussière ou lueur par-dessus le plan (float32, H x W x 3). Déterministe : la même image à
        chaque rendu. Les calques larges sont calculés au quart de la taille puis agrandis."""
        fx = s.get("fx", {}); kind = fx.get("atmo")
        if kind not in ATMOS:
            return fr
        k = float(fx.get("atmo_force", 1.0))
        if kind == "poussiere" and self.realiste(s.get("image")):
            k *= 0.3                                               # à pleine force, on dirait de la neige (essai du 29/12)
        flick = 0.5 + 0.5 * math.sin(t * 9.1) * math.sin(t * 3.7 + 1.3)          # vacillement d'un feu
        if kind == "lueur":
            warm = self._warm_mask() * (0.10 + 0.08 * flick) * k
            return fr * (1 + warm * np.array([1.0, 0.55, 0.2], np.float32))
        if kind == "fumee":
            sm = np.clip(self._smoke(t) * 0.75 * k, 0, 0.85)                       # plus dense en bas du cadre
            return fr * (1 - sm) + np.array([118, 112, 106], np.float32) * sm
        layer = self._particles(kind, t)                                           # braises / poussière : additif
        if kind == "braises":
            warm = self._warm_mask() * (0.08 + 0.10 * flick) * k
            fr = fr * (1 + warm * np.array([1.0, 0.5, 0.15], np.float32))
            return fr + layer * np.array([255, 150, 60], np.float32) * k
        return fr + layer * np.array([235, 222, 196], np.float32) * 0.6 * k

    def _warm_mask(self) -> np.ndarray:
        if not hasattr(self, "_warm"):
            yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
            self._warm = np.clip((yy - 0.35) / 0.65, 0, 1) ** 1.5                  # chaleur venue du bas du cadre
        return self._warm

    def _smoke(self, t: float) -> np.ndarray:
        """Volutes qui montent et dérivent : la texture de brouillard défile vers le haut, masquée vers le bas."""
        th, tw = self.fog_tex.shape
        y = int(t * 55) % (th - 225); x = int(200 + 30 * math.sin(t * 0.4)) % (tw - 400)
        f = cv2.resize(self.fog_tex[y:y + 225, x:x + 400], (W, H), interpolation=cv2.INTER_LINEAR)
        f = np.clip((f - 0.3) / 0.4, 0, 1) ** 0.8
        yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
        return (f * (0.25 + 0.75 * yy))[..., None]

    def _particles(self, kind: str, t: float) -> np.ndarray:
        """Calque 0..1 (H x W x 1) de braises qui montent ou de poussière qui flotte, dessiné au quart de la taille."""
        if not hasattr(self, "_parts"):
            g = np.random.default_rng(11)
            self._parts = {"braises": g.random((90, 5)), "poussiere": g.random((140, 5))}
        P = self._parts[kind]; qw, qh = W // 4, H // 4
        lay = np.zeros((qh, qw), np.float32)
        for x0, ph, sp, sz, br in P:
            if kind == "braises":
                v = (t * (0.08 + 0.12 * sp) + ph) % 1.0                            # monte du bas vers le haut
                x = (x0 + 0.04 * math.sin(t * (1 + 2 * sp) + ph * 9)) * qw; y = (1.05 - 1.1 * v) * qh
                a = (0.5 + 0.5 * br) * min(1.0, (1 - v) * 3) * (0.6 + 0.4 * math.sin(t * 13 * (0.5 + sp) + ph * 20))
                r = 0.6 + 1.2 * sz
            else:
                x = ((x0 + t * 0.006 * (sp - 0.5)) % 1.0) * qw
                y = ((ph + t * 0.004 * (0.5 + sz) + 0.02 * math.sin(t * 0.5 + x0 * 7)) % 1.0) * qh
                a = 0.25 + 0.35 * br * (0.5 + 0.5 * math.sin(t * 0.8 + ph * 11)); r = 0.5 + 0.9 * sz
            cv2.circle(lay, (int(x * 16), int(y * 16)), max(1, int(r * 16)), float(a), -1, cv2.LINE_AA, 4)
        glow = cv2.GaussianBlur(lay, (0, 0), 2.2 if kind == "braises" else 1.2)
        lay = np.maximum(lay, glow * 1.6)
        return cv2.resize(lay, (W, H), interpolation=cv2.INTER_LINEAR)[..., None]

    @lru_cache(maxsize=2)
    def _recon_badge(self, ia: bool = False) -> np.ndarray:
        """« RECONSTITUTION » : IBM Plex Mono, parchemin sur bandeau encre, en bas à gauche (en haut à gauche en Short,
        le bas étant couvert par l'interface des plateformes)."""
        size = 22 if self.plan.get("varie") else 30 if self.fmt == "long" else 34     # 22 : demande du créateur, 29/12/2026
        f = ImageFont.truetype(str(MONO), size)
        txt = "RECONSTITUTION · IMAGE IA" if ia else "RECONSTITUTION"
        bx, by = (12, 6) if size == 22 else (18, 9)
        bb = f.getbbox(txt); w, h = bb[2] + 2 * bx, bb[3] + 2 * by + 4
        im = Image.new("RGBA", (w, h), ENCRE + (190,)); d = ImageDraw.Draw(im)
        d.text((bx, by), txt, font=f, fill=PARCHEMIN + (255,))
        return np.array(im)

    @lru_cache(maxsize=32)
    def _label_cached(self, txt):
        return self._label(txt)

    @lru_cache(maxsize=16)
    def _card_cached(self, title, sub):
        im = Image.new("RGBA", (W, 420), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        size = 170
        while self.tf(size).getbbox(title)[2] > W - 120:
            size -= 6
        for tx, f, c, y in [(title, self.tf(size), self.white, 0), (sub, font(MONT, 58, "Black"), self.accent, size + 40)]:
            if tx:
                bw = f.getbbox(tx)[2]; d.text(((W - bw) // 2, y), tx, font=f, fill=c + (255,), stroke_width=7, stroke_fill=INK + (255,))
        return np.asarray(im)

    def journal_frame(self, s, u):
        """Page de journal : le papier jauni, la caméra glisse vers l'article, puis l'extrait apparaît encadré avec
        le titre du journal et la date (une source qu'on voit, c'est ce qui fait vrai)."""
        cx, cy, h = keyed(s["keys"], u)
        fr = self.crop(s["image"], cx, cy, h).astype(np.float32)
        g = fr.mean(axis=2, keepdims=True)
        fr = g * 0.55 + fr * 0.15 + np.array([92, 80, 58], np.float32) * 0.3 + g * 0.0   # papier jauni, encre brune
        if s.get("quote"):
            at = float(s.get("quote_at", 0.25)); v = ease((u - at) / 0.12)
            if v > 0:
                fr *= 1 - 0.35 * v                                                        # la page s'efface derrière
                card, shd = self._quote_cached(s["quote"], s.get("source", ""))
                y = L["QUOTE_Y"] + (1 - v) * 40
                paste(fr, shd, W / 2, y + 14, v * 0.9); paste(fr, card, W / 2, y, v)
        return fr

    @lru_cache(maxsize=32)
    def _quote_cached(self, quote: str, source: str):
        """Encadré de citation : papier, caractères à empattement, barre rouge, source en petites capitales."""
        w = L["QUOTE_W"]; pad = 54; size = 50 if self.fmt == "short" else 44
        f = font(SERIF, size)
        words, rows, cur = quote.split(), [], ""
        for wd in words:
            if cur and f.getlength(f"{cur} {wd}") > w - 2 * pad - 20:
                rows.append(cur); cur = wd
            else:
                cur = f"{cur} {wd}".strip()
        rows.append(cur)
        fs = font(MONT, int(size * 0.56), "Bold")
        lh = int(size * 1.32); h = pad + lh * len(rows) + (int(size * 1.4) if source else 0) + pad
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([0, 0, w - 1, h - 1], fill=(243, 235, 216, 250))
        d.rectangle([0, 0, 12, h - 1], fill=RED + (255,))
        y = pad
        for r in rows:
            d.text((pad + 20, y), r, font=f, fill=(34, 28, 22, 255)); y += lh
        if source:
            d.text((pad + 20, y + int(size * 0.35)), "— " + source.upper(), font=fs, fill=(120, 96, 70, 255))
        shd = Image.new("RGBA", (w + 60, h + 60), (0, 0, 0, 0))
        ImageDraw.Draw(shd).rectangle([30, 30, w + 30, h + 30], fill=(0, 0, 0, 170))
        return np.asarray(im), np.asarray(shd.filter(ImageFilter.GaussianBlur(18)))

    def sign_frame(self, s, u):
        fr = self.blurred(s.get("background")).copy()
        key = repr(s["lines"])
        if key not in self.maps:
            lines = s["lines"]; w, h = 940, 160 + 110 * len(lines)
            sg = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(sg)
            d.rounded_rectangle([0, 0, w - 1, h - 1], radius=34, fill=(26, 60, 116, 255), outline=(240, 240, 240, 255), width=12)
            d.rounded_rectangle([26, 26, w - 27, h - 27], radius=22, outline=(240, 240, 240, 255), width=4)
            y = 70
            for i, tx in enumerate(lines):
                size = 84 if i == 1 else (64 if i == 0 else 46)
                while font(SERIF, size).getbbox(tx)[2] > w - 90:
                    size -= 4
                f = font(SERIF, size); bw = f.getbbox(tx)[2]; d.text(((w - bw) // 2, y), tx, font=f, fill=(244, 244, 244, 255))
                y += int(size * 1.35)
            shd = Image.new("RGBA", (w + 80, h + 80), (0, 0, 0, 0))
            ImageDraw.Draw(shd).rounded_rectangle([40, 40, w + 40, h + 40], 34, fill=(0, 0, 0, 200))
            self.maps[key] = (np.asarray(sg), np.asarray(shd.filter(ImageFilter.GaussianBlur(24))))
        sg, shd = self.maps[key]; v = ease(u * 4); sc = 0.86 + 0.14 * v + 0.04 * u
        paste(fr, shd, W / 2, L["SIGN_Y"] + 12, v, sc); paste(fr, sg, W / 2, L["SIGN_Y"] - (1 - v) * 80, v, sc)
        return fr

    # ---------- carte ----------
    def _map(self, s):
        key = repr((s["bbox"], s.get("names")))
        if key in self.maps:
            return self.maps[key]
        from global_land_mask import globe
        lo0, lo1, la0, la1 = s["bbox"]
        kx = math.cos(math.radians((la0 + la1) / 2))
        mw = 1300; mh = int(mw * (la1 - la0) / ((lo1 - lo0) * kx))
        lon = np.linspace(lo0, lo1, mw); lat = np.linspace(la1, la0, mh); LO, LA = np.meshgrid(lon, lat)
        land = globe.is_land(LA, LO).astype(np.uint8)
        sea = np.zeros((mh, mw, 3), np.float32); sea[:] = (190, 180, 150); sea += self.rng.normal(0, 5, (mh, mw, 1))
        img = np.where(land[..., None] > 0, np.array([224, 210, 176], np.float32), sea)
        dist = cv2.distanceTransform((1 - land).astype(np.uint8), cv2.DIST_L2, 3)
        for r in (7, 15, 26):
            ring = (np.abs(dist - r) < 0.9) & (land == 0); img[ring] *= 0.85
        img[cv2.morphologyEx(land, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0] = (70, 58, 46)
        im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(im)
        step = max(1, round((lo1 - lo0) / 5))
        for lo in range(math.ceil(lo0), math.floor(lo1) + 1, step):
            x = (lo - lo0) / (lo1 - lo0) * mw; d.line([(x, 0), (x, mh)], fill=(150, 138, 112), width=2)
        for la in range(math.ceil(la0), math.floor(la1) + 1, step):
            y = (la1 - la) / (la1 - la0) * mh; d.line([(0, y), (mw, y)], fill=(150, 138, 112), width=2)
        for n in s.get("names", []):
            x, y = (n["lon"] - lo0) / (lo1 - lo0) * mw, (la1 - n["lat"]) / (la1 - la0) * mh
            f = font(SERIF, int(n.get("size", 56))); bw = f.getbbox(n["text"])[2]
            d.text((x - bw / 2, y), n["text"], font=f, fill=(105, 92, 72))
        self.maps[key] = (np.asarray(im).astype(np.float32), (lo0, lo1, la0, la1))
        return self.maps[key]

    def map_frame(self, s, t, u):
        M, (lo0, lo1, la0, la1) = self._map(s); mh, mw = M.shape[:2]
        cx, cy, h = keyed(s.get("cam", [[0, 0.5, 0.5, 1.0]]), u)
        ch = h * mh; cw = ch * W / H
        if cw > mw:
            cw = mw; ch = cw * H / W
        x0 = min(max(cx * mw - cw / 2, 0), mw - cw); y0 = min(max(cy * mh - ch / 2, 0), mh - ch); sc = W / cw
        fr = cv2.warpAffine(M, np.float32([[sc, 0, -x0 * sc], [0, sc, -y0 * sc]]), (W, H), flags=cv2.INTER_LINEAR,
                            borderMode=cv2.BORDER_REFLECT)

        def P(lon, lat):
            return (((lon - lo0) / (lo1 - lo0) * mw - x0) * sc, ((la1 - lat) / (la1 - la0) * mh - y0) * sc)
        r = s.get("route")
        if r:
            a, b = P(*r["from"]), P(*r["to"]); ta, tb = self.tl.t(r.get("at", s["from"])), self.tl.t(r.get("until", s["to"]))
            k = min(1.0, max(0.0, (t - ta) / max(0.1, tb - ta)))
            bend = float(r.get("bend", 0.25)) * math.hypot(b[0] - a[0], b[1] - a[1])
            pts = [(a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q - bend * math.sin(math.pi * q)) for q in np.linspace(0, k, 70)]
            for i in range(0, len(pts) - 1, 2):
                cv2.line(fr, tuple(map(int, pts[i])), tuple(map(int, pts[i + 1])), RED, 9, cv2.LINE_AA)
            if r.get("cross") and k >= 1:
                v = min(1.0, (t - tb) / 0.15); x, y = map(int, b); rr = int(46 * v)
                cv2.line(fr, (x - rr, y - rr), (x + rr, y + rr), RED, 14, cv2.LINE_AA)
                cv2.line(fr, (x - rr, y + rr), (x + rr, y - rr), RED, 14, cv2.LINE_AA)
        for p in s.get("pins", []):
            ta = self.tl.t(p.get("at", s["from"]))
            if t < ta:
                continue
            a = min(1.0, (t - ta) / 0.25); x, y = P(p["lon"], p["lat"])
            cv2.circle(fr, (int(x), int(y)), int(22 * (1 + 0.6 * (1 - a))), RED, -1, cv2.LINE_AA)
            cv2.circle(fr, (int(x), int(y)), 30, (240, 236, 226), 4, cv2.LINE_AA)
            if p.get("label"):
                lab = self._label_cached(p["label"])
                lx = min(max(x, lab.shape[1] / 2 + 30), W - lab.shape[1] / 2 - 30)
                paste(fr, lab, lx, y - 80, a)
        fg = s.get("fog")
        if fg:
            amt = fg[0] + (fg[1] - fg[0]) * ease(u)
            fr = fr * (1 - amt) + self.fog(t) * amt
        return fr

    # ---------- image finale ----------
    def frame(self, fi: int) -> np.ndarray:
        t = fi / FPS; tl = self.tl
        cur = next((s for s in self.shots if s["t0"] <= t < s["t1"]), self.shots[-1])
        fr = self.shot_frame(cur, t)
        ci = self.shots.index(cur)
        if ci + 1 < len(self.shots):                    # sortie du plan, selon l'entrée du suivant
            nxt = self.shots[ci + 1]; kind, d = self.trans[ci + 1]; left = nxt["t0"] - t
            if kind == "fondu" and 0 < left < d:
                v = ease(1 - left / d); fr = fr * (1 - v) + self.shot_frame(nxt, nxt["t0"]) * v
            elif kind == "noir" and 0 < left < d / 2:
                fr = fr * ease(left / (d / 2))
        kind, d = self.trans[ci]
        if kind == "noir" and 0 <= t - cur["t0"] < d / 2:   # entrée du plan après le noir
            fr = fr * ease((t - cur["t0"]) / (d / 2))
        elif kind == "flash" and 0 <= t - cur["t0"] < d:
            fr = fr + (255 - fr) * (1 - (t - cur["t0"]) / d) * 0.8
        for fl in self.flashes:
            if fl - 0.05 <= t < fl + 0.2:
                fr = fr + (255 - fr) * (1 - (t - fl + 0.05) / 0.25) * 0.85
        flick = 1 + (0.025 if self.fmt == "short" else 0 if self.doc else 0.008) * math.sin(t * 61) * math.sin(t * 13)   # long : plus discret
        fr = fr * self.vig * self.grad * flick + self.grain[fi % len(self.grain)]
        out = max(0.0, (t - tl.vo_end + 0.4) / 1.4)
        if out > 0 and not self.net:
            fr = fr * (1 - (1.0 if self.doc else 0.7) * min(1.0, out))
        if self.doc and t < 0.9:                  # l'image sort du noir
            fr = fr * (t / 0.9)
        for spr, t0, t1, y in self.stamps:
            if t0 <= t < t1 - 0.1:
                v = min(1.0, (t - t0) / 0.12); paste(fr, spr, W / 2, y, min(1.0, v * 1.2), 1 + 0.5 * (1 - v))
        for spr, a, b, y in self.labels:
            if a <= t < b:
                x = 90 + spr.shape[1] / 2 if L["LABEL_LEFT"] else W / 2
                fade = 0.6 if self.doc else 0.25
                if self.doc:
                    x, y = self.doc_x(cur) - 24 + spr.shape[1] / 2, H - 88
                paste(fr, spr, x, y, min(1.0, (t - a) / fade, (b - t) / fade))
        for spr, a, b in self.plaques:
            if a <= t < b:
                e = ease((t - a) / 0.5)
                n = 330; ombre = np.linspace(0, 0.55 * min(e, (b - t) / 0.4), n, dtype=np.float32)[:, None, None]
                fr[H - n:] *= 1 - ombre * np.linspace(1, 0, W, dtype=np.float32)[None, :, None]     # bas gauche assombri
                haut = 24 if any(s.get("type") == "reconstitution" and s["t0"] < b and s["t1"] > a for s in self.shots) else 0
                paste(fr, spr, 60 + spr.shape[1] / 2 - (1 - e) * 18, H - 60 - haut - spr.shape[0] / 2, min(e, (b - t) / 0.4))
        if self.hook is not None and t < self.hook_end + 0.3:
            v = min(1.0, t / 0.15) * min(1.0, (self.hook_end + 0.3 - t) / 0.3)
            paste(fr, self.hook, W / 2, self.hook_y, v, 1 + 0.03 * (1 - min(1.0, t / 0.3)))
        elif self.question is not None and t >= tl.dur - QUESTION_S:
            v = ease((t - tl.dur + QUESTION_S) / 0.25); paste(fr, self.question, W / 2, HEADER_Y + 20, v, 0.94 + 0.06 * v)
        elif t < tl.vo_end and self.header is not None:
            paste(fr, self.header, W / 2, HEADER_Y, 0.95 if self.net else min(1.0, (t - self.hook_end - 0.3) / 0.4) * 0.95)
        par = next((p for p in self.paroles if p["t0"] - 0.15 <= t < p["t1"] + 0.25), None)
        if par is not None:
            self.draw_parole(fr, par, t)
        elif self.bands and t < tl.vo_end and cur.get("type") != "citation" and (self.net or t >= self.hook_end + 0.3):
            # pendant le carton d'accroche, pas de bandeau : il répétait l'accroche et cachait l'image (Ghana 22/12)
            for a, b, spr in self.bands:
                if a - (0.3 if self.net and spr is self.bands[0][2] else 0.05) <= t < b:      # lisible dès la 1re image
                    v = 1.0 if self.net and t < 0.5 else min(1.0, (t - a + 0.05) / 0.12); paste(fr, spr, 70 + spr.shape[1] / 2, CAPTION_Y - 60, v)
                    break
        elif self.captions and not self.bands and t < tl.vo_end and not cur.get("type") == "citation":
            for i, (a, b, _) in enumerate(tl.chunks):
                if a - 0.03 <= t < b:
                    pop = min(1.0, (t - a + 0.03) / 0.09); paste(fr, self.caption(i), W / 2, CAPTION_Y, 1, 0.86 + 0.14 * pop)
                    break
        if t >= tl.vo_end - 0.1 and not self.doc and not self.net:
            v = min(1.0, (t - tl.vo_end + 0.1) / 0.5); paste(fr, self.endcard, W / 2, L["END_Y"], v, 0.92 + 0.08 * v)
        if cur.get("type") == "reconstitution":     # tant que la reconstitution est à l'écran, sans exception
            b = self._recon_badge(self.realiste(cur.get("image"))); v = min(1.0, (t - cur["t0"]) / 0.2 + 0.5)
            x = 60 + b.shape[1] / 2
            y = H - 40 - b.shape[0] / 2 if self.fmt == "long" else L["HEADER_Y"] + 110
            if self.plan.get("varie"):              # tout en bas à gauche ; la plaque se place au-dessus
                x, y = 90 + b.shape[1] / 2, H - 26 - b.shape[0] / 2
            paste(fr, b, x, y, v)
        if self.wm:
            spr, op, x, y = self.wm; paste(fr, spr, x + spr.shape[1] / 2, y + spr.shape[0] / 2, op)
        return np.clip(fr, 0, 255).astype(np.uint8)
