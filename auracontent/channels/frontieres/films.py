"""Films d'archives libres : de vrais plans filmés d'époque, en plus des images fixes.

plan.json :
  "films": {"<clé>": "File:Nom du film.webm"}        Wikimedia Commons (vidéo), licence libre vérifiée
  plan    {"type": "film", "film": "<clé>", "start": 83.5 | "1:23.5", "from": ..., "to": ...,
           "speed": 1.0 (0.5 à 1 : ralenti possible, jamais accéléré),
           "keys": [[u, cx, cy, h], ...] (cadrage dans le film, comme une image ; plein cadre par défaut),
           "cadre": "plein" (défaut : remplit l'écran) | "entier" (film entier, fond flou sur les côtés),
           "fx": {"gray": 1, "dark": 0.2}}
Sortie : film/<clé>_<début en dixièmes>.mp4 (un extrait de SEGMENT secondes par plan, 30 i/s, sans le son)
et les crédits dans img/credits.json (clé « film:<clé> »), versionnés avec l'épisode.

Seulement des films LIBRES et de qualité professionnelle (QUALITE ci-dessous) :
  - licence libre (domaine public, CC0, CC BY, CC BY-SA), vérifiée sur Commons à chaque téléchargement ;
  - aucune vidéo générée, recolorisée ou « améliorée » par IA (titre, description et catégories contrôlés) ;
  - au moins MIN_HEIGHT lignes à la source, et un extrait qui existe vraiment dans le film.
Hors Commons (films_libres.py, 23/12/2026) : "ia:<notice>" (Internet Archive, collections libres seulement),
"loc:<notice>" (Library of Congress), "europeana:<notice>" (réutilisation libre), mêmes contrôles.
Jamais YouTube, British Pathé, Reuters, l'INA, l'ECPAD ni une télévision : licence commerciale.
Les logos incrustés (chaîne de télévision, site) ne se détectent pas seuls : la planche (stills) les montre,
un film avec un logo est refusé à la relecture.

Chercher :  uv run python -m auracontent.channels.frontieres.sources "Dahomey" --films
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
from pathlib import Path

import requests

from .commons import API, FREE, PAUSE, UA, _strip

SEGMENT = 14.0          # secondes extraites par plan (un plan film dure au plus MAX_SECONDS à vitesse 1)
MAX_SECONDS = 12.0
MIN_SECONDS = 2.0
MIN_HEIGHT = 360        # en dessous, l'image fait « copie de copie » sur un écran 1080p
GOOD_HEIGHT = 480
TARGET_HEIGHT = 1080
MAX_SHARE = 0.3         # au plus 30 % de la vidéo en films : ils ponctuent, les archives fixes racontent
MAX_DOWNLOAD = 900 * 2 ** 20
FPS = 30
AI = re.compile(r"\bAI[- ]?(generated|upscal\w*|coloriz\w*|enhanced|restored)|généré par (l')?IA|"
                r"intelligence artificielle|artificial intelligence|stable diffusion|midjourney|dall-?e\b|"
                r"\bsora\b|runway|deepfake|upscal|coloriz|colouriz|recolori|colorisé|video ?enhance|topaz", re.I)


class NotUsable(RuntimeError):
    """Film refusé : licence, IA ou qualité."""


def parse_start(x) -> float:
    """83.5, "83.5", "1:23.5" ou "0:01:23" -> secondes."""
    if isinstance(x, (int, float)):
        return float(x)
    parts = [float(p) for p in str(x).strip().split(":")]
    s = 0.0
    for p in parts:
        s = s * 60 + p
    return s


def segment_name(key: str, start: float) -> str:
    return f"{key}_{int(round(start * 10))}.mp4"


def film_shots(plan: dict) -> list[dict]:
    return [s for s in plan.get("shots", []) if s.get("type") == "film"]


# ---------- métadonnées et contrôles ----------
def info(titles: list[str]) -> dict[str, dict]:
    """Métadonnées Commons des vidéos : licence, auteur, taille, durée, versions transcodées."""
    out = {}
    for i in range(0, len(titles), 20):
        r = requests.get(API, headers=UA, timeout=60, params={
            "action": "query", "format": "json", "prop": "videoinfo|categories", "titles": "|".join(titles[i:i + 20]),
            "viprop": "url|size|mediatype|extmetadata|derivatives", "cllimit": "max"})
        r.raise_for_status()
        q = r.json()["query"]
        norm = {n["to"]: n["from"] for n in q.get("normalized", [])}
        for p in q["pages"].values():
            vi = (p.get("videoinfo") or [None])[0]
            if not vi:
                continue
            md = vi.get("extmetadata", {})
            cats = " ".join(c["title"] for c in p.get("categories", []))
            out[norm.get(p["title"], p["title"])] = {
                "url": vi.get("url"), "page": vi.get("descriptionurl"), "mediatype": vi.get("mediatype", ""),
                "width": vi.get("width"), "height": vi.get("height"), "duration": vi.get("duration"),
                "size": vi.get("size"), "derivatives": vi.get("derivatives") or [],
                "license": _strip(md.get("LicenseShortName", {}).get("value", "")),
                "author": re.sub(r"^(.+?)\1$", r"\1", _strip(md.get("Artist", {}).get("value", "")))[:120],
                "text": " ".join([p["title"], _strip(md.get("ImageDescription", {}).get("value", "")),
                                  _strip(md.get("Categories", {}).get("value", "")), cats])}
    return out


def check(title: str, m: dict) -> list[str]:
    """Raisons de refuser ce film (vide : utilisable)."""
    why = []
    if not m:
        return [f"{title} : introuvable ({'Commons' if title.startswith('File:') else title.split(':')[0]})"]
    if m.get("mediatype") and m["mediatype"] != "VIDEO":
        why.append(f"{title} : ce n'est pas une vidéo ({m['mediatype']})")
    lic = m.get("license", "")
    if not FREE.search(lic) or re.search(r"(?i)fair use|non[- ]free|nc\b|non[- ]commercial|\bnd\b", lic):
        why.append(f"{title} : licence « {lic or 'inconnue'} » non libre pour une chaîne monétisée")
    hit = AI.search(m.get("text", ""))
    if hit:
        why.append(f"{title} : vidéo générée ou retouchée par IA (« {hit.group(0)} ») : interdit, seulement de vraies archives")
    h = best_height(m)
    if h and h < MIN_HEIGHT:
        why.append(f"{title} : {h} lignes seulement (minimum {MIN_HEIGHT}) : qualité insuffisante")
    if m.get("duration") is not None and float(m["duration"]) < MIN_SECONDS + 1:
        why.append(f"{title} : film de {float(m['duration']):.1f} s, trop court")
    return why


def best_height(m: dict) -> int:
    hs = [int(d.get("height") or 0) for d in m.get("derivatives", [])] + [int(m.get("height") or 0)]
    return max(hs) if hs else 0


def sources_for(m: dict) -> list[str]:
    """Adresses à essayer, de la meilleure à la moins bonne : version transcodée la plus proche de 1080p (sans la
    dépasser inutilement), puis l'original."""
    # un manifeste DASH (.mpd) n'est pas un fichier vidéo : ffmpeg y choisit la plus petite qualité (240 lignes)
    ds = [d for d in m.get("derivatives", []) if d.get("src") and int(d.get("height") or 0) >= MIN_HEIGHT
          and not str(d["src"]).endswith(".mpd") and "dash" not in str(d.get("type", ""))]
    ds.sort(key=lambda d: (int(d.get("height") or 0) > TARGET_HEIGHT, -int(d.get("height") or 0)))
    urls = [d["src"] for d in ds]
    if m.get("url") and (not m.get("size") or m["size"] <= MAX_DOWNLOAD):
        urls.append(m["url"])
    return list(dict.fromkeys(urls))


# ---------- extraits ----------
def _ffmpeg_cut(src: str, start: float, path: Path) -> bool:
    """Extrait SEGMENT s à partir de `start`, désentrelacé, 30 i/s, 1080 lignes au plus, sans le son. `src` peut
    être une adresse : ffmpeg ne télécharge alors que le passage utile."""
    tmp = path.with_suffix(".part.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-user_agent", UA["User-Agent"], "-ss", f"{max(0.0, start):.3f}",
           "-i", src, "-t", f"{SEGMENT:.3f}", "-an", "-sn",
           "-vf", f"bwdif=deint=interlaced,fps={FPS},scale=-2:'min({TARGET_HEIGHT},ih)':flags=lanczos,setsar=1",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-g", "15", "-pix_fmt", "yuv420p", str(tmp)]
    if not src.startswith("http"):
        cmd.remove("-user_agent"); cmd.remove(UA["User-Agent"])
    try:
        ok = subprocess.run(cmd, timeout=900).returncode == 0
    except subprocess.TimeoutExpired:
        ok = False
    if ok and probe_frames(tmp) >= FPS * MIN_SECONDS:
        tmp.replace(path)
        return True
    tmp.unlink(missing_ok=True)
    return False


def probe(path: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,nb_frames:format=duration", "-of", "json", str(path)],
                       capture_output=True, text=True)
    try:
        d = json.loads(r.stdout or "{}")
    except ValueError:
        return {}
    st = (d.get("streams") or [{}])[0]
    return {"width": st.get("width"), "height": st.get("height"), "frames": int(st.get("nb_frames") or 0),
            "duration": float((d.get("format") or {}).get("duration") or 0)}


def probe_frames(path: Path) -> int:
    return probe(path).get("frames", 0) if path.exists() else 0


def _download_full(urls: list[str], path: Path) -> bool:
    """Repli quand la lecture à distance échoue : téléchargement complet (débit limité : attentes comme les images)."""
    from .commons import RETRIES
    for url in urls:
        for wait in (*RETRIES, None):
            try:
                with requests.get(url, headers=UA, timeout=120, stream=True) as r:
                    if r.status_code in (429, 503) and wait is not None:
                        ra = r.headers.get("Retry-After", "")
                        time.sleep(min(180, int(ra)) if ra.isdigit() else wait)
                        continue
                    if r.status_code != 200 or not r.headers.get("content-type", "").startswith(("video/", "application/ogg")):
                        break
                    tmp = path.with_suffix(".part")
                    n = 0
                    with open(tmp, "wb") as f:
                        for chunk in r.iter_content(1 << 20):
                            n += len(chunk)
                            if n > MAX_DOWNLOAD:
                                break
                            f.write(chunk)
                    if n > MAX_DOWNLOAD:
                        tmp.unlink(missing_ok=True); break
                    tmp.replace(path)
                    return True
            except requests.RequestException:
                break
    return False


def fetch(episode: Path, plan: dict, credits: dict) -> list[str]:
    """Télécharge les extraits de films du plan. Met les crédits dans `credits` ; renvoie les problèmes."""
    from . import films_libres
    films = {k: (v if v.startswith("File:") or films_libres.is_external(v) else "File:" + v)
             for k, v in (plan.get("films") or {}).items()}
    shots = film_shots(plan)
    if not shots and not films:
        return []
    problems = []
    for s in shots:
        if s.get("film") not in films:
            problems.append(f"plan film « {s.get('film')} » : absent de \"films\" dans plan.json")
    if not films:
        return problems
    out = episode / "film"; out.mkdir(exist_ok=True)
    try:
        meta = info([t for t in films.values() if t.startswith("File:")])
    except requests.RequestException as e:
        return problems + [f"API Commons indisponible ({type(e).__name__}) : licences des films non vérifiables"]
    for t in [t for t in films.values() if films_libres.is_external(t)]:
        try:
            meta[t] = films_libres.info(t)
        except (requests.RequestException, ValueError, KeyError) as e:
            problems.append(f"film {t} : source indisponible ({type(e).__name__}: {str(e)[:80]})")
            meta[t] = {}
    for key, title in films.items():
        m = meta.get(title, {})
        why = check(title, m)
        if why:
            problems += [f"film {key} : {w}" for w in why]
            continue
        starts = sorted({parse_start(s.get("start", 0)) for s in shots if s.get("film") == key})
        dur = float(m.get("duration") or 0)
        suffix = Path(title).suffix.lower() if title.startswith("File:") else Path(str(m.get("url") or "")).suffix.lower()
        full = out / "src" / f"{key}{suffix or '.mp4'}"
        for st in starts:
            if dur and st + MIN_SECONDS > dur:
                problems.append(f"film {key} : début {st:.1f} s au-delà de la fin du film ({dur:.1f} s)")
                continue
            seg = out / segment_name(key, st)
            if seg.exists() and probe_frames(seg) >= FPS * MIN_SECONDS:
                continue
            ok = any(_ffmpeg_cut(u, st, seg) for u in sources_for(m))
            if not ok:                                # lecture à distance refusée : film complet, puis découpe
                full.parent.mkdir(exist_ok=True)
                ok = (full.exists() or _download_full(sources_for(m), full)) and _ffmpeg_cut(str(full), st, seg)
            if not ok:
                problems.append(f"film {key} : extrait à {st:.1f} s impossible à télécharger")
                continue
            time.sleep(PAUSE)
            h = probe(seg).get("height") or 0
            if h < MIN_HEIGHT:
                seg.unlink(missing_ok=True)
                problems.append(f"film {key} : extrait de {h} lignes (minimum {MIN_HEIGHT})")
            elif h < GOOD_HEIGHT:
                print(f"   ⚠️ film {key} : {h} lignes, à regarder sur la planche (net ou flou ?)")
        credits[f"film:{key}"] = {"title": title, **{k: m.get(k) for k in ("author", "license", "page")},
                                  "height": best_height(m), "duration": m.get("duration")}
    if (out / "src").exists():
        shutil.rmtree(out / "src", ignore_errors=True)     # films complets : inutiles une fois les extraits faits
    n = len(list(out.glob("*.mp4")))
    print(f"   films d'archives : {n} extrait(s) de {len(films)} film(s)")
    return problems


# ---------- lecture au rendu ----------
class Reader:
    """Lit un extrait image par image (accès surtout séquentiel pendant le rendu ; saut si besoin)."""

    def __init__(self, path: Path):
        import cv2
        self.cv2, self.path = cv2, path
        self.cap = cv2.VideoCapture(str(path))
        self.n = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT)) or probe_frames(path)
        self.pos, self.last = 0, None
        w, h = self.cap.get(cv2.CAP_PROP_FRAME_WIDTH), self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
        self.ratio = w / h if w and h else 4 / 3

    def frame(self, idx: int):
        cv2 = self.cv2
        idx = max(0, min(idx, self.n - 1))
        if self.last is not None and idx == self.pos - 1:
            return self.last
        if idx < self.pos - 1 or idx > self.pos + 45:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, idx); self.pos = idx
        while self.pos <= idx:
            ok, fr = self.cap.read()
            if not ok:
                break
            self.last = fr[..., ::-1]; self.pos += 1
        if self.last is None:
            raise RuntimeError(f"film illisible : {self.path.name}")
        return self.last
