"""Paroles d'archives : la vraie voix d'une personnalité, entendue dans la vidéo sur le sujet qu'elle traite.

Un discours, une déclaration, une interview d'époque : quelques secondes de la personne elle-même, entre deux phrases
du narrateur. À l'écran : son nom et son titre en bas, une onde sonore rouge qui suit sa voix, et ses mots sous-titrés
(traduits en français s'il parle une autre langue).

plan.json :
  "paroles": {
    "<clé>": {"file": "File:Discours.ogg",          Wikimedia Commons (audio ou vidéo avec le son), licence libre
              "qui": "Haïlé Sélassié", "titre": "Empereur d'Éthiopie",
              "quand": "30 juin 1936", "ou": "Société des Nations, Genève"},
    "<clé2>": {"fichier": "paroles/src/onu_1984.wav",  fichier déposé dans l'épisode, pour un enregistrement sous
               "licence": "licence n° … du …",          licence : titulaire, licence et preuve (fichier dans l'épisode)
               "titulaire": "Nations unies", "preuve": "paroles/src/licence.pdf",
               "qui": "…", "titre": "…", "quand": "…", "ou": "…"}
  }
  "lines": [ ..., {"parole": "<clé>", "start": 83.5 | "1:23.5", "end": 91.0,
                   "text": "transcription mot pour mot, dans la langue d'origine",
                   "traduction": "en français, si la langue d'origine n'est pas le français",
                   "pause": 0.4}, ... ]

Une phrase `parole` n'est pas lue par Gemini : c'est l'extrait qui la remplace, à sa place dans la narration
(voice.py). Sortie : paroles/<clé>_<début>_<fin>.wav (24 kHz mono) et les crédits dans img/credits.json
(« parole:<clé> »), versionnés avec l'épisode.

Ce qui est refusé (règles d'or de la chaîne) :
  - un enregistrement qui n'est pas libre (Commons : domaine public, CC0, CC BY, CC BY-SA ; jamais NC, ND, « fair
    use ») et sans licence écrite du titulaire : la plupart des discours filmés après 1950 appartiennent à une
    télévision, à l'INA ou à l'ONU ; la voix ne se « cite » pas sans autorisation, et Content ID la reconnaît ;
  - une voix recréée, clonée ou « restaurée » par IA (titre, description et catégories contrôlés) : on n'invente
    jamais la voix d'une personne réelle. Sans enregistrement libre, ses mots passent en carton `citation`.

    "<clé3>": {"loc": "<identifiant Library of Congress>", "qui": …}   son ou film « no known restrictions »
    "<clé4>": {"nara": "<naId>", "qui": …}   Archives nationales américaines, « Unrestricted » (discours, visites, VOA)
    "<clé5>": {"jfk": "JFKWHA-082-001", "qui": …}   Bibliothèque Kennedy, « Public Domain » (jfk.py)
Témoignages (23/12/2026) : pas seulement les dirigeants. Un témoin, un historien, un chef traditionnel, un griot
enregistré sous licence libre a sa place : "qualite": "témoin" (ou "historien", "chef traditionnel", "griot"),
"langue", et "qui" / "titre" tels qu'affichés (« UN HABITANT D'ACCRA » / « TÉMOIN DE L'INDÉPENDANCE, 1957 »).
Le carnet les garde avec leur qualité : `paroles carnet --qualite témoin --sujet Ghana`.

Trouver une voix, tout automatique (22/12/2026) :
  1. carnet     uv run python -m auracontent.channels.frontieres.paroles carnet
                les voix déjà vérifiées par les épisodes précédents (episodes/frontieres/voix_verifiees.json) ;
  2. chercher   uv run python -m auracontent.channels.frontieres.sources "Haile Selassie" --paroles
                par personne : sa catégorie Commons et ses sous-catégories, des mots-clés en plusieurs langues, et
                les sons et films de la Library of Congress ; licence vérifiée ;
  3. écouter    uv run python -m auracontent.channels.frontieres.paroles ecouter "File:…" [--debut 60 --duree 600]
                transcription horodatée (Whisper) : qui parle vraiment, et à quelle seconde (le commentateur d'une
                actualité filmée n'est pas la personnalité) ; gardée dans le carnet ;
  4. conseil    uv run python -m auracontent.channels.frontieres.paroles conseil
                un Short sur deux cherche une vraie voix (le précédent n'en avait pas) ;
après `fetch`, chaque voix utilisée s'ajoute seule au carnet.
"""
from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path

import numpy as np
import requests

from .commons import API, FREE, PAUSE, UA
from .films import AI, info, parse_start

SR = 24000
MIN_SECONDS = 2.0
MAX_SECONDS = {"short": 15.0, "long": 45.0}   # un extrait : la personne dit UNE idée, le narrateur reprend
MAX_SHARE = {"short": 0.35, "long": 0.25}     # part de la voix totale : la vidéo reste racontée
NOT_FREE = re.compile(r"(?i)fair use|non[- ]free|\bnc\b|non[- ]commercial|\bnd\b|no deriv")
VOICE_AI = re.compile(AI.pattern + r"|voice clon\w*|voix clon\w*|cloned voice|synthetic voice|voix de synthèse|"
                      r"text[- ]to[- ]speech|\btts\b|elevenlabs|voice ?changer", re.I)


class NotUsable(RuntimeError):
    """Extrait refusé : licence, IA ou fichier."""


def lines_of(plan: dict) -> list[dict]:
    return [ln for ln in plan.get("lines", []) if ln.get("parole")]


def bounds(ln: dict) -> tuple[float, float]:
    return parse_start(ln.get("start", 0)), parse_start(ln.get("end", 0))


def segment_path(episode: Path, ln: dict) -> Path:
    a, b = bounds(ln)
    return episode / "paroles" / f"{ln['parole']}_{int(round(a * 10))}_{int(round(b * 10))}.wav"


CARNET = "voix_verifiees.json"          # dans episodes/frontieres/ : la réserve de voix de la chaîne


def carnet_path(root: Path | None = None) -> Path:
    if root is None:
        from config.settings import BASE_DIR
        root = Path(BASE_DIR) / "episodes" / "frontieres"
    return root / CARNET


def carnet_load(root: Path | None = None) -> list[dict]:
    p = carnet_path(root)
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    except ValueError:
        return []


def carnet_save(entries: list[dict], root: Path | None = None) -> None:
    carnet_path(root).write_text(json.dumps(entries, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def _source_of(e: dict) -> str:
    return (e.get("file") or (f"loc:{e['loc']}" if e.get("loc") else "") or (f"nara:{e['nara']}" if e.get("nara") else "")
            or (f"jfk:{e['jfk']}" if e.get("jfk") else "")
            or e.get("fichier", ""))


def nara_media(ident: str) -> dict:
    """Son (sinon film) des Archives nationales américaines, seulement « Unrestricted » (sources_plus.py)."""
    from . import sources_plus
    last = None
    for kind in ("audio", "video"):
        try:
            m = sources_plus.nara_info(str(ident), kind)
        except sources_plus.NotFree as e:
            last = e; continue
        hit = VOICE_AI.search(m.get("text", ""))
        if hit:
            raise NotUsable(f"NARA {ident} : voix recréée par IA (« {hit.group(0)} »)")
        return m
    raise NotUsable(str(last) if last else f"NARA {ident} : ni son ni film")


def jfk_media(ident: str) -> dict:
    """Son (sinon film) de la Bibliothèque Kennedy, seulement « Public Domain » (jfk.py)."""
    from . import jfk
    try:
        m = jfk.info(ident)
    except ValueError as e:
        raise NotUsable(str(e)) from e
    if not m["license"].startswith("Public domain"):
        raise NotUsable(f"Bibliothèque Kennedy {ident} : droits non libres ou inconnus ({m['license']})")
    if not m["audio"]:
        raise NotUsable(f"Bibliothèque Kennedy {ident} : ni son ni film téléchargeable")
    hit = VOICE_AI.search(m["text"])
    if hit:
        raise NotUsable(f"Bibliothèque Kennedy {ident} : voix recréée par IA (« {hit.group(0)} »)")
    return {**m, "url": m["audio"]}


def carnet_note(source: str, root: Path | None = None, **fields) -> dict:
    """Ajoute ou complète l'entrée du carnet pour `source` (File:…, loc:…). Les listes s'additionnent sans doublon."""
    entries = carnet_load(root)
    e = next((x for x in entries if x.get("source") == source), None)
    if e is None:
        e = {"source": source}; entries.append(e)
    for k, v in fields.items():
        if v in (None, "", []):
            continue
        if isinstance(v, list):
            old = e.get(k) or []
            e[k] = old + [x for x in v if x not in old]
        else:
            e[k] = v
    carnet_save(entries, root)
    return e


def licensed(entry: dict) -> bool:
    """Enregistrement sous licence, déposé dans l'épisode (pas sur Commons)."""
    return bool(entry.get("fichier"))


def check_commons(title: str, m: dict) -> list[str]:
    if not m:
        return [f"{title} : introuvable sur Commons"]
    why = []
    if m.get("mediatype") and m["mediatype"] not in ("AUDIO", "VIDEO"):
        why.append(f"{title} : ni un son ni une vidéo ({m['mediatype']})")
    lic = m.get("license", "")
    if not FREE.search(lic) or NOT_FREE.search(lic):
        why.append(f"{title} : licence « {lic or 'inconnue'} » non libre pour une chaîne monétisée")
    hit = VOICE_AI.search(m.get("text", ""))
    if hit:
        why.append(f"{title} : voix recréée ou retouchée par IA (« {hit.group(0)} ») : interdit, seulement la vraie voix")
    return why


def check_licensed(episode: Path, key: str, e: dict) -> list[str]:
    why = [f"parole {key} : champ « {k} » manquant (enregistrement sous licence)"
           for k in ("licence", "titulaire", "preuve") if not str(e.get(k, "")).strip()]
    for k in ("fichier", "preuve"):
        if e.get(k) and not (episode / e[k]).exists():
            why.append(f"parole {key} : {e[k]} absent de l'épisode")
    return why


def _cut(src: str, a: float, b: float, path: Path) -> bool:
    """Extrait [a, b] du son, mono 24 kHz ; `src` peut être une adresse (ffmpeg ne lit que le passage utile)."""
    tmp = path.with_suffix(".part.wav")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-user_agent", UA["User-Agent"], "-ss", f"{max(0.0, a):.3f}",
           "-i", src, "-t", f"{b - a:.3f}", "-vn", "-sn", "-ac", "1", "-ar", str(SR), str(tmp)]
    if not src.startswith("http"):
        cmd.remove("-user_agent"); cmd.remove(UA["User-Agent"])
    try:
        ok = subprocess.run(cmd, timeout=600).returncode == 0
    except subprocess.TimeoutExpired:
        ok = False
    if not (ok and tmp.exists() and tmp.stat().st_size > SR * 2 * MIN_SECONDS) and src.startswith("http"):
        # la recherche dans le flux échoue sur certains .ogg : on télécharge le fichier, puis on coupe en local
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            local = Path(td) / "source"
            try:
                import time
                for essai in range(4):                       # Commons répond parfois 429 : on patiente
                    r = requests.get(src, headers=UA, stream=True, timeout=120)
                    if r.status_code != 429:
                        break
                    r.close(); time.sleep(20 * (essai + 1))
                with r:
                    r.raise_for_status()
                    with open(local, "wb") as fh:
                        for chunk in r.iter_content(1 << 20):
                            fh.write(chunk)
                cmd2 = ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{max(0.0, a):.3f}", "-i", str(local),
                        "-t", f"{b - a:.3f}", "-vn", "-sn", "-ac", "1", "-ar", str(SR), str(tmp)]
                ok = subprocess.run(cmd2, timeout=600).returncode == 0
            except (requests.RequestException, OSError, subprocess.TimeoutExpired):
                ok = False
    if ok and tmp.exists() and tmp.stat().st_size > SR * 2 * MIN_SECONDS:
        tmp.replace(path)
        return True
    tmp.unlink(missing_ok=True)
    return False


def fetch(episode: Path, plan: dict, credits: dict) -> list[str]:
    """Télécharge les extraits des phrases `parole`. Met les crédits dans `credits` ; renvoie les problèmes."""
    entries = plan.get("paroles") or {}
    lns = lines_of(plan)
    if not lns and not entries:
        return []
    problems = [f"phrase parole « {ln['parole']} » : absente de \"paroles\" dans plan.json"
                for ln in lns if ln["parole"] not in entries]
    out = episode / "paroles"; out.mkdir(exist_ok=True)
    titles = {k: (e["file"] if e["file"].startswith("File:") else "File:" + e["file"])
              for k, e in entries.items() if not licensed(e) and e.get("file")}
    loc = {}
    for k, e in entries.items():
        if not licensed(e) and not e.get("file") and (e.get("loc") or e.get("nara") or e.get("jfk")):
            try:
                loc[k] = loc_media(e["loc"]) if e.get("loc") else nara_media(e["nara"]) if e.get("nara") else jfk_media(e["jfk"])
            except (requests.RequestException, NotUsable) as ex:
                problems.append(f"parole {k} : {ex}")
    meta = {}
    if titles:
        try:
            meta = info(list(titles.values()))
        except requests.RequestException as ex:
            return problems + [f"API Commons indisponible ({type(ex).__name__}) : licences des paroles non vérifiables"]
    for key, e in entries.items():
        if licensed(e):
            why = check_licensed(episode, key, e)
            src = str(episode / e["fichier"])
            cred = {"title": e["fichier"], "author": e.get("titulaire"), "license": e.get("licence"), "page": None}
        elif key in titles:
            m = meta.get(titles[key], {})
            why = [f"parole {key} : {w}" for w in check_commons(titles[key], m)]
            src = m.get("url")
            cred = {"title": titles[key], **{k: m.get(k) for k in ("author", "license", "page")}}
        elif key in loc:
            m = loc[key]; why = []; src = m["url"]
            cred = {"title": _source_of(e), **{k: m.get(k) for k in ("author", "license", "page")}}
        elif e.get("loc") or e.get("nara") or e.get("jfk"):
            continue                                   # refusé plus haut (droits, fichier)
        else:
            problems.append(f"parole {key} : ni « file » (Commons) ni « fichier » (sous licence)")
            continue
        if why:
            problems += why
            continue
        for ln in [x for x in lns if x["parole"] == key]:
            a, b = bounds(ln)
            seg = segment_path(episode, ln)
            if seg.exists():
                continue
            if not (src and _cut(src, a, b, seg)):
                problems.append(f"parole {key} : extrait {a:.1f}-{b:.1f} s impossible à lire")
            time.sleep(PAUSE)
        credits[f"parole:{key}"] = {**cred, "qui": e.get("qui"), "quand": e.get("quand"), "ou": e.get("ou"),
                                    "doublage": any(wants_dub(x) for x in lns if x["parole"] == key)}
        if not licensed(e):                            # la réserve de voix de la chaîne grandit à chaque épisode
            try:
                carnet_note(_source_of(e), episode.parent, qui=e.get("qui"), titre=e.get("titre"), quand=e.get("quand"),
                            ou=e.get("ou"), licence=cred.get("license"), page=cred.get("page"),
                            qualite=e.get("qualite") or "personnalité", langue=e.get("langue"),
                            passages=[{k: ln.get(k) for k in ("start", "end", "text", "traduction") if ln.get(k)}
                                      for ln in lns if ln["parole"] == key],
                            utilise_par=[episode.name],
                            notes=[f"{episode.name} : {plan['note_voix_archives']}"] if plan.get("note_voix_archives") else [])
            except OSError:
                pass
    n = len(list(out.glob("*.wav")))
    if n:
        print(f"   paroles d'archives : {n} extrait(s)")
    return problems


# ---------- l'interprète : la traduction dite en français par-dessus la vraie voix ----------
# 23/12/2026 : comme dans les documentaires de télévision, quand la personnalité ne parle pas français, on entend sa
# voix seule une seconde, puis elle baisse et un interprète dit la traduction en français ; les sous-titres restent.
# L'interprète est une voix de synthèse (Gemini), différente du narrateur, signalée dans la description.
# Par phrase : "doublage": false pour garder la voix seule ; "interprete": "Kore" (voix de femme) dans "paroles".
INTERPRETE_VOICE = "Charon"
INTERPRETE_STYLE = ("You are a French simultaneous interpreter in a historical documentary. Speak the translation "
                    "in a calm, neutral, clear voice, slightly behind the original speaker, without acting or emotion "
                    "of your own, at a steady pace.")
DUB_LEAD = 1.0          # secondes de vraie voix seule avant l'interprète
DUB_UNDER = 0.22        # niveau de la vraie voix sous l'interprète (~ -13 dB)


def wants_dub(ln: dict) -> bool:
    return bool(ln.get("traduction")) and ln.get("doublage", True) is not False


def dub_path(episode: Path, ln: dict) -> Path:
    p = segment_path(episode, ln)
    return p.with_name(p.stem + "_fr.wav")


def interprete_max(texte: str) -> float:
    """Durée maximale plausible de la traduction dite (s) : au-delà, la voix a lu autre chose, par exemple sa consigne
    (Mandela, 24/12/2026 : 20,4 s pour 16 mots)."""
    return 2.5 + 0.65 * len(texte.split())


def interpret(episode: Path, ln: dict, read) -> np.ndarray | None:
    """La traduction dite par l'interprète (gardée dans paroles/<…>_fr.wav : relue seulement si le texte change)."""
    if not wants_dub(ln):
        return None
    path = dub_path(episode, ln)
    sig = path.with_suffix(".txt")
    voice_name = (meta_for(json.loads((episode / "plan.json").read_text(encoding="utf-8")), ln["parole"])
                  .get("interprete") or INTERPRETE_VOICE)
    want = f"{voice_name}\n{ln['traduction']}"
    if not (path.exists() and sig.exists() and sig.read_text(encoding="utf-8") == want):
        from auracontent.services.audios.audio import AudioEngine
        from .voice import GEMINI_MODELS
        eng = AudioEngine({"engines": ["gemini"], "gemini_models": list(GEMINI_MODELS),
                           "gemini": {"interprete": {"voice": voice_name, "style": INTERPRETE_STYLE}}},
                          output_dir=str(path.parent))
        if "gemini" not in eng.engines:
            raise RuntimeError("GEMINI_API_KEY absent : pas d'interprète")
        sig.unlink(missing_ok=True)
        for essai in (1, 2):
            eng._gemini(ln["traduction"], "interprete", path)
            d = len(read(path)) / SR; top = interprete_max(ln["traduction"])
            if d <= top:
                break
            print(f"   ⚠️ interprète : {d:.1f} s pour la traduction (au plus {top:.1f} s), consigne lue ? essai {essai}")
        else:                                    # la vraie voix reste, sous-titrée (voice.build)
            path.unlink(missing_ok=True)
            raise RuntimeError("interprète trop long : il a lu autre chose que la traduction")
        sig.write_text(want, encoding="utf-8")
    return read(path)


def mix_dub(orig: np.ndarray, fr: np.ndarray) -> np.ndarray:
    """Vraie voix seule DUB_LEAD s, puis baissée à DUB_UNDER sous l'interprète, remontée après lui."""
    lead = int(DUB_LEAD * SR)
    n = max(len(orig), lead + len(fr) + int(0.35 * SR))
    out = np.zeros(n, np.float32)
    g = np.ones(n, np.float32)
    ramp = int(0.25 * SR)
    a, b = max(0, lead - ramp), lead + len(fr)
    g[a:lead] = np.linspace(1, DUB_UNDER, lead - a)
    g[lead:b] = DUB_UNDER
    g[b:b + ramp] = np.linspace(DUB_UNDER, 1, len(g[b:b + ramp]))
    out[:len(orig)] = orig
    out *= g
    out[lead:lead + len(fr)] += fr
    peak = float(np.abs(out).max()) or 1.0
    return out * min(1.0, 0.89 / peak)


# ---------- dans la voix ----------
def load(episode: Path, ln: dict, read) -> np.ndarray:
    """L'extrait prêt à poser dans la voix : grave parasite et souffle coupés, attaque et fin adoucies. Pas de
    traitement « radio » ni d'effacement de grésillements : c'est un document, on l'entend tel qu'il est."""
    seg = segment_path(episode, ln)
    if not seg.exists():
        raise RuntimeError(f"extrait « {ln['parole']} » absent ({seg.name}) : lancer fetch")
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(seg), "-af",
                        "highpass=f=90,lowpass=f=7500,afftdn=nf=-30", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                       capture_output=True, check=True)
    x = np.frombuffer(p.stdout, np.int16).astype(np.float32) / 32768
    if len(x) < int(MIN_SECONDS * SR):
        x = read(seg)
    f = int(0.06 * SR)
    x = x.copy(); x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
    return x


def level_to(x: np.ndarray, ref: np.ndarray) -> np.ndarray:
    """Même niveau que la narration (moyenne quadratique des passages parlés), sans dépasser -1 dBFS."""
    def rms(v):
        e = np.abs(v); loud = v[e > max(1e-4, np.percentile(e, 70) * 0.3)]
        return float(np.sqrt(np.mean(loud ** 2))) if len(loud) else 1e-4
    y = x * (rms(ref) / max(1e-5, rms(x))) * 0.95
    peak = float(np.abs(y).max()) or 1.0
    return y * min(1.0, 0.89 / peak)


def meta_for(plan: dict, key: str) -> dict:
    return (plan.get("paroles") or {}).get(key, {})


def envelope(x: np.ndarray, fps: int = 30) -> np.ndarray:
    """Niveau de la voix image par image (0..1), pour l'onde rouge à l'écran."""
    n = max(1, int(len(x) / SR * fps))
    hop = max(1, len(x) // n)
    e = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(n)])
    return np.clip(e / (np.percentile(e, 95) + 1e-9), 0, 1)


def credits_text(credits: dict) -> str:
    """« Paroles d'archives : Haïlé Sélassié, Société des Nations, 30 juin 1936 (Wikimedia Commons, domaine public) »."""
    parts = []
    for k, c in credits.items():
        if k.startswith("parole:"):
            where = ", ".join(x for x in (c.get("ou"), c.get("quand")) if x)
            src = "Wikimedia Commons" if str(c.get("title", "")).startswith("File:") else (c.get("author") or "")
            parts.append(f"{c.get('qui') or '?'}{', ' + where if where else ''} ({', '.join(x for x in (src, c.get('license')) if x)})")
    dub = any(c.get("doublage") for k, c in credits.items() if k.startswith("parole:"))
    return (("Paroles d'archives : " + " ; ".join(parts) + ".")
            + (" Traduction dite par une voix de synthèse." if dub else "")) if parts else ""


def dump(plan: dict) -> str:
    return json.dumps({k: meta_for(plan, k) for k in {ln["parole"] for ln in lines_of(plan)}}, ensure_ascii=False)


# ---------- Library of Congress (sons et films) ----------
LOC = "https://www.loc.gov"
MEDIA_EXT = (".ogg", ".oga", ".opus", ".flac", ".wav", ".mp3", ".webm", ".ogv", ".mp4", ".m4a")


def loc_media(item_id: str) -> dict:
    """Son ou film d'une notice de la Library of Congress, seulement « no known restrictions » / domaine public."""
    from .sources import LOC_FREE, _strings
    item_id = str(item_id).strip("/").split("/")[-1]
    r = requests.get(f"{LOC}/item/{item_id}/", params={"fo": "json"}, headers=UA, timeout=60)
    r.raise_for_status()
    d = r.json(); item = d.get("item", {})
    rights = " ".join(_strings(item.get("rights_advisory")) + _strings(item.get("rights")) + _strings(d.get("rights")))
    if not LOC_FREE.search(rights):
        raise NotUsable(f"Library of Congress {item_id} : droits non libres ou inconnus (« {rights[:100] or 'aucune mention'} »)")
    files = []
    for res in d.get("resources", []) or []:
        for group in res.get("files", []) or []:
            for f in (group if isinstance(group, list) else [group]):
                if isinstance(f, dict) and str(f.get("mimetype", "")).startswith(("audio/", "video/")) and f.get("url"):
                    files.append(f)
    if not files:
        raise NotUsable(f"Library of Congress {item_id} : ni son ni film téléchargeable")
    files.sort(key=lambda f: (not str(f["mimetype"]).startswith("audio/mpeg"), -int(f.get("size") or 0)))
    hit = VOICE_AI.search(" ".join([item.get("title", "")] + _strings(item.get("notes"))))
    if hit:
        raise NotUsable(f"Library of Congress {item_id} : voix recréée par IA (« {hit.group(0)} »)")
    who = ", ".join(_strings(item.get("contributor_names"))[:2]) or "Library of Congress"
    return {"url": files[0]["url"], "page": f"{LOC}/item/{item_id}/", "license": "Library of Congress : " + rights[:80],
            "author": who[:120], "title": item.get("title", ""), "mediatype": str(files[0]["mimetype"]).split("/")[0].upper()}


# ---------- écouter : qui parle, et quand ----------
ASR_MODEL = "openai/whisper-small"     # multilingue, tourne sur processeur (dépendances IA du workflow)
# Écoute par Gemini d'abord (23/12/2026 : Whisper small ne sait pas l'amharique, Haïlé Sélassié était illisible) :
# transcription dans la langue d'origine, traduction française et qui parle, segment par segment.
LISTEN_MODELS = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"]
LISTEN_PROMPT = (
    "Tu écoutes une archive sonore (discours, actualité filmée, interview). Pour chaque prise de parole, de 3 à 15 s, "
    "rends un objet JSON : debut et fin (secondes depuis le début de ce fichier, à 0,1 s près, sur des silences), "
    "texte (mot pour mot, dans la langue et l'écriture d'origine), traduction (en français, fidèle), langue, et qui "
    "(la personne si on l'entend vraiment elle-même : sinon « commentateur », « interprète », « foule », « musique »). "
    "N'invente rien : si un passage est inaudible, écris « inaudible ». Réponds par un tableau JSON, rien d'autre.")


def media_url(source: str) -> str:
    if source.startswith("File:"):
        m = info([source]).get(source, {})
        if not m.get("url"):
            raise NotUsable(f"{source} : introuvable sur Commons")
        return m["url"]
    if source.startswith("loc:"):
        return loc_media(source[4:])["url"]
    if source.startswith("nara:"):
        return nara_media(source[5:])["url"]
    if source.startswith("jfk:"):
        return jfk_media(source[4:])["url"]
    return source


def transcribe(wav: Path, offset: float = 0.0) -> list[dict]:
    """Transcription horodatée (Whisper par transformers, langue détectée seule) : [{"t0", "t1", "texte"}]."""
    from transformers import pipeline
    asr = pipeline("automatic-speech-recognition", model=ASR_MODEL, chunk_length_s=30, device="cpu")
    out = asr(str(wav), return_timestamps=True, generate_kwargs={"task": "transcribe"})
    segs = []
    for c in out.get("chunks") or []:
        a, b = (c.get("timestamp") or (None, None))
        if a is None or not c.get("text", "").strip():
            continue
        segs.append({"t0": round(offset + a, 1), "t1": round(offset + (b if b is not None else a + 5), 1),
                     "texte": c["text"].strip()})
    return segs


def gemini_listen(wav: Path, offset: float = 0.0) -> list[dict]:
    """Écoute par Gemini (clé GEMINI_API_KEY_FRONTIERES ou GEMINI_API_KEY) : [{"t0", "t1", "texte", "traduction",
    "langue", "qui"}]. Le son part compressé (Opus 24 kbit/s : 10 min ≈ 2 Mo)."""
    import base64
    import os
    key = os.getenv("GEMINI_API_KEY_FRONTIERES") or os.getenv("GEMINI_API_KEY")
    if not key:
        raise NotUsable("pas de clé Gemini pour écouter")
    ogg = wav.with_suffix(".ogg")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-c:a", "libopus", "-b:a", "24k", str(ogg)],
                   check=True, timeout=300)
    data = base64.b64encode(ogg.read_bytes()).decode()
    body = {"contents": [{"parts": [{"inline_data": {"mime_type": "audio/ogg", "data": data}}, {"text": LISTEN_PROMPT}]}],
            "generationConfig": {"response_mime_type": "application/json", "temperature": 0.1}}
    last = ""
    for model in LISTEN_MODELS:
        try:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                              params={"key": key}, json=body, timeout=600)
        except requests.RequestException as e:
            last = type(e).__name__; continue
        if r.status_code in (404, 400, 429, 503):
            last = f"{model} : {r.status_code}"; continue
        r.raise_for_status()
        try:
            txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            items = json.loads(txt)
        except (KeyError, IndexError, ValueError):
            last = f"{model} : réponse illisible"; continue
        out = []
        for it in items if isinstance(items, list) else []:
            try:
                a, b = float(it["debut"]), float(it["fin"])
            except (KeyError, TypeError, ValueError):
                continue
            out.append({"t0": round(offset + a, 1), "t1": round(offset + b, 1), "texte": str(it.get("texte", "")).strip(),
                        "traduction": str(it.get("traduction", "")).strip(), "langue": it.get("langue"),
                        "qui": it.get("qui"), "par": model})
        return out
    raise NotUsable(f"écoute Gemini impossible ({last})")


def ecouter(source: str, debut: float = 0.0, duree: float = 600.0, root: Path | None = None,
            moteur: str = "auto") -> list[dict]:
    """Télécharge le passage [debut, debut + duree] du son, l'écoute (Gemini d'abord, Whisper en secours ou avec
    `moteur="whisper"`), l'affiche et le garde dans le carnet."""
    import tempfile
    url = media_url(source)
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "ecoute.wav"
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{debut:.2f}", "-i", url, "-t", f"{duree:.2f}", "-vn",
               "-ac", "1", "-ar", "16000", str(wav)]
        if url.startswith("http"):
            cmd[4:4] = ["-user_agent", UA["User-Agent"]]
        if subprocess.run(cmd, timeout=900).returncode != 0 or not wav.exists():
            raise NotUsable(f"{source} : son illisible")
        segs = None
        if moteur in ("auto", "gemini"):
            try:
                segs = gemini_listen(wav, debut)
            except (NotUsable, requests.RequestException, subprocess.SubprocessError) as e:
                if moteur == "gemini":
                    raise
                print(f"   écoute Gemini indisponible ({e}) : Whisper")
        if segs is None:
            segs = transcribe(wav, debut)
    for sg in segs:
        extra = "".join(f"  [{sg[k]}]" for k in ("qui", "langue") if sg.get(k))
        print(f"   [{int(sg['t0'] // 60)}:{sg['t0'] % 60:04.1f} – {int(sg['t1'] // 60)}:{sg['t1'] % 60:04.1f}]{extra} {sg['texte']}")
        if sg.get("traduction") and sg["traduction"] != sg["texte"]:
            print(f"        → {sg['traduction']}")
    if not segs:
        print("   (aucune parole reconnue : musique, silence ou son trop abîmé)")
    try:
        carnet_note(source, root, ecoute={"debut": debut, "duree": duree, "segments": segs})
    except OSError:
        pass
    return segs


# ---------- un Short sur deux avec une vraie voix ----------
def conseil(root: Path | None = None) -> str:
    """« voix » si le dernier Short natif n'avait pas de vraie voix (ni d'essai noté), sinon « libre »."""
    from config.settings import BASE_DIR
    base = root or Path(BASE_DIR) / "episodes" / "frontieres"
    last = None
    for d in sorted(base.glob("[0-9][0-9][0-9][0-9]-*/"), reverse=True):
        try:
            p = json.loads((d / "plan.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if p.get("format", "short") == "short" and not p.get("extrait_de"):
            last = p; break
    if last is None or not any(ln.get("parole") for ln in last.get("lines", [])):
        return "voix"
    return "libre"


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Vraies voix d'archives : carnet, écoute, conseil")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("ecouter"); e.add_argument("source"); e.add_argument("--debut", type=float, default=0.0)
    e.add_argument("--duree", type=float, default=600.0)
    e.add_argument("--moteur", choices=("auto", "gemini", "whisper"), default="auto")
    c = sub.add_parser("carnet"); c.add_argument("--qui", default="")
    c.add_argument("--qualite", default="", help="personnalité, témoin, historien, chef traditionnel, griot…")
    c.add_argument("--sujet", default="", help="mot cherché dans qui, quand, où, la note et les passages")
    sub.add_parser("conseil")
    a = ap.parse_args(argv)
    if a.cmd == "ecouter":
        try:
            ecouter(a.source, a.debut, a.duree, moteur=a.moteur)
        except (NotUsable, requests.RequestException, subprocess.TimeoutExpired) as ex:
            print(f"   ⛔ {ex}"); return 1
        except ImportError as ex:
            print(f"   ⛔ transcription indisponible ({ex}) : dépendances IA du workflow absentes"); return 1
        return 0
    if a.cmd == "carnet":
        entries = [x for x in carnet_load() if a.qui.lower() in str(x.get("qui", "")).lower()
                   and a.qualite.lower() in str(x.get("qualite", "personnalité")).lower()
                   and a.sujet.lower() in json.dumps(x, ensure_ascii=False).lower()]
        for x in entries:
            used = ", ".join(x.get("utilise_par") or []) or "jamais utilisée"
            heard = "écoutée" if x.get("ecoute") else "pas encore écoutée"
            print(f"🎙️ {x.get('qui') or '?'} ({x.get('qualite') or 'personnalité'}, {x.get('langue') or 'langue ?'}) — "
                  f"{x.get('quand') or ''} {x.get('ou') or ''}\n     {x['source']}  "
                  f"({x.get('licence') or 'licence à vérifier'} ; {heard} ; {used})")
            for ps in x.get("passages") or []:
                print(f"       {ps.get('start')} → {ps.get('end')} : {ps.get('traduction') or ps.get('text')}")
        if not entries:
            print("   carnet vide : cherche (sources --paroles), écoute (paroles ecouter), puis utilise")
        return 0
    v = conseil()
    print("voix : ce Short cherche une vraie voix (le précédent n'en avait pas) ; carnet, recherche, écoute ; sans "
          "voix libre trouvée, carton citation et \"note_voix_archives\" dans plan.json" if v == "voix" else
          "libre : le Short précédent avait une vraie voix ; celui-ci peut s'en passer")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
