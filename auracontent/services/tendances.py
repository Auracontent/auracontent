"""Ce qui marche sur YouTube Shorts dans la niche d'une chaîne, pour que le réalisateur fasse pareil (sans copier).

Avant chaque short, le workflow lance :
    python -m auracontent.services.tendances <chaîne> --out .tendances/<chaîne>
et le réalisateur lit `.tendances/<chaîne>/tendances.md` : les Shorts récents les plus vus de la niche, avec leur
miniature (<id>.jpg) et, quand YouTube la donne, la transcription de la voix (<id>.txt) : accroche exacte, longueur,
rythme, fin. Il en reprend la RECETTE (accroche, première image, durée, fin qui boucle, formule de titre), jamais le
texte, le titre ni les images.

Réglages : section `tendances` de config/channels/<chaîne>.yaml (requêtes, langue, pays, âge, nombre).
Sans clé YOUTUBE_API_KEY ou en cas d'erreur, le rapport le dit et le short se fait quand même.

Méthode (API YouTube Data v3, gratuite, ~100 unités par requête sur 10 000 par jour) :
1. search.list : Shorts récents par requête, triés par vues ;
2. videos.list + channels.list : vues, j'aime, commentaires, durée, abonnés de la chaîne ;
3. classement par vues (le plus populaire d'abord), avec le rapport vues / abonnés (une petite chaîne qui explose
   montre une recette qui plaît, pas une audience déjà acquise) ; une vidéo par chaîne au plus.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

import requests

API = "https://www.googleapis.com/youtube/v3"
DEFAULTS = {
    "requetes": [],
    "langue": "fr",
    "pays": "FR",
    "age_jours": 30,
    "duree_max_s": 90,         # Shorts
    "par_requete": 25,
    "max_requetes": 6,         # 6 x 100 unités : bien sous le quota gratuit quotidien
    "vues_min": 20000,
    "par_chaine": 1,
    "top": 6,
    "transcriptions": 4,       # les N premières : texte exact de la voix (yt-dlp, si YouTube le permet)
}
# mots courants : un titre sans aucun d'eux n'est pas en français (« Saving money #fyp »)
_FR = {"le", "la", "les", "un", "une", "des", "du", "de", "d", "l", "ton", "ta", "tes", "mon", "ma", "mes", "ce",
       "ces", "cette", "et", "ou", "à", "au", "aux", "en", "pour", "pas", "ne", "est", "c", "qui", "que", "qu",
       "comment", "pourquoi", "combien", "avec", "sans", "sur", "dans", "par", "tu", "te", "je", "j", "on", "il",
       "elle", "ils", "ça", "plus", "moins", "argent", "jour", "histoire", "vrai", "vraie", "france"}
# mots anglais courants : « How 400 men carved faces into a mountain » passait (« a ») sans être en français
_EN = {"the", "how", "of", "and", "is", "to", "in", "into", "with", "you", "your", "this", "that", "what", "why",
       "be", "just", "edit", "men", "was", "were", "my", "for"}


@dataclass
class Short:
    video_id: str
    title: str
    channel: str
    views: int
    likes: int
    comments: int
    subscribers: int
    duration_s: int
    published: str
    description: str = ""
    tags: list[str] = field(default_factory=list)

    @property
    def url(self) -> str:
        return f"https://www.youtube.com/shorts/{self.video_id}"

    @property
    def ratio(self) -> float:
        return round(self.views / max(self.subscribers, 1000), 1)


def settings(cfg: dict | None) -> dict:
    return {**DEFAULTS, **(cfg or {})}


def duration_s(iso: str) -> int:
    m = re.fullmatch(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    h, mi, s = (int(x or 0) for x in m.groups())
    return h * 3600 + mi * 60 + s


def clean_title(title: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"#\S*", " ", title or "")).strip(" -|·")


def in_language(title: str, language: str = "fr") -> bool:
    words = re.findall(r"[^\W\d_]+", clean_title(title).lower())
    if len(words) < 3:
        return False
    if language != "fr":
        return True
    fr, en = sum(w in _FR for w in words), sum(w in _EN for w in words)
    return fr >= 1 and fr > en


def _get(session, path: str, params: dict) -> dict:
    r = session.get(f"{API}/{path}", params=params, timeout=20)
    r.raise_for_status()
    return r.json()


def fetch(cfg: dict | None, api_key: str, session=None, now: datetime | None = None) -> list[Short]:
    """Les Shorts récents les plus vus de la niche (une vidéo par chaîne), le plus populaire d'abord."""
    s = settings(cfg)
    queries = [q for q in s["requetes"] if str(q).strip()][: int(s["max_requetes"])]
    if not queries:
        return []
    session = session or requests.Session()
    now = now or datetime.now(UTC)
    after = (now - timedelta(days=int(s["age_jours"]))).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids: list[str] = []
    for q in queries:
        data = _get(session, "search", {"part": "snippet", "q": q, "type": "video", "videoDuration": "short",
                                        "order": "viewCount", "publishedAfter": after,
                                        "relevanceLanguage": s["langue"], "regionCode": s["pays"],
                                        "maxResults": int(s["par_requete"]), "key": api_key})
        ids += [it["id"]["videoId"] for it in data.get("items", []) if it.get("id", {}).get("videoId")]
    ids = list(dict.fromkeys(ids))
    videos = []
    for i in range(0, len(ids), 50):
        videos += _get(session, "videos", {"part": "snippet,statistics,contentDetails",
                                           "id": ",".join(ids[i:i + 50]), "key": api_key}).get("items", [])
    chans = list(dict.fromkeys(v["snippet"]["channelId"] for v in videos))
    subs: dict[str, int] = {}
    for i in range(0, len(chans), 50):
        for c in _get(session, "channels", {"part": "statistics", "id": ",".join(chans[i:i + 50]),
                                            "key": api_key}).get("items", []):
            st = c.get("statistics", {})
            subs[c["id"]] = 0 if st.get("hiddenSubscriberCount") else int(st.get("subscriberCount", 0) or 0)
    out = []
    for v in videos:
        st, sn = v.get("statistics", {}), v["snippet"]
        views = int(st.get("viewCount", 0) or 0)
        dur = duration_s(v.get("contentDetails", {}).get("duration", ""))
        if views < int(s["vues_min"]) or not 0 < dur <= int(s["duree_max_s"]):
            continue
        if not in_language(sn.get("title", ""), s["langue"]):
            continue
        out.append(Short(v["id"], clean_title(sn.get("title", "")), sn.get("channelTitle", ""), views,
                         int(st.get("likeCount", 0) or 0), int(st.get("commentCount", 0) or 0),
                         subs.get(sn["channelId"], 0), dur, sn.get("publishedAt", "")[:10],
                         (sn.get("description") or "")[:300], (sn.get("tags") or [])[:8]))
    out.sort(key=lambda x: -x.views)
    kept, per = [], {}
    for x in out:
        if per.get(x.channel, 0) >= int(s["par_chaine"]):
            continue
        per[x.channel] = per.get(x.channel, 0) + 1
        kept.append(x)
        if len(kept) >= int(s["top"]):
            break
    return kept


def thumbnail(session, short: Short, out: Path) -> Path | None:
    """Miniature du Short (souvent l'image d'ouverture choisie par le créateur)."""
    for name in ("maxresdefault", "sddefault", "hqdefault"):
        try:
            r = session.get(f"https://i.ytimg.com/vi/{short.video_id}/{name}.jpg", timeout=15)
            if r.ok and len(r.content) > 5000:
                p = out / f"{short.video_id}.jpg"
                p.write_bytes(r.content)
                return p
        except requests.RequestException:
            continue
    return None


def vtt_to_text(vtt: str) -> str:
    """Sous-titres WebVTT (automatiques) -> texte suivi, sans horodatage ni répétitions."""
    lines, last = [], ""
    for ln in vtt.splitlines():
        ln = re.sub(r"<[^>]+>", "", ln).strip()
        if not ln or "-->" in ln or ln.startswith(("WEBVTT", "Kind:", "Language:")) or ln.isdigit():
            continue
        if ln != last:
            lines.append(ln)
            last = ln
    return re.sub(r"\s+", " ", " ".join(lines)).strip()


def transcript(short: Short, out: Path, language: str = "fr") -> str:
    """Texte exact de la voix via les sous-titres de YouTube (yt-dlp) ; « » si YouTube refuse."""
    tmp = out / f"{short.video_id}_sub"
    try:
        subprocess.run([sys.executable, "-m", "yt_dlp", "--skip-download", "--write-auto-subs", "--write-subs",
                        "--sub-langs", f"{language}.*,{language}", "--sub-format", "vtt", "-o", str(tmp),
                        short.url], capture_output=True, timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    files = sorted(out.glob(f"{short.video_id}_sub*.vtt"))
    if not files:
        return ""
    text = vtt_to_text(files[0].read_text(errors="ignore"))
    for f in files:
        f.unlink()
    if text:
        (out / f"{short.video_id}.txt").write_text(text + "\n")
    return text


def _fmt(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f} M".replace(".", ",")
    if n >= 1000:
        return f"{n / 1000:.0f} k"
    return str(n)


def report(channel: str, shorts: list[Short], texts: dict[str, str], thumbs: dict[str, Path], note: str = "") -> str:
    head = [f"# Ce qui marche sur YouTube Shorts : niche de « {channel} » ({datetime.now(UTC):%Y-%m-%d})", ""]
    if note:
        head += [note, ""]
    if not shorts:
        return "\n".join([*head, "Aucun Short retenu : fais le short avec la méthode de la doc seule.", ""])
    head += ["Les Shorts récents les plus vus de la niche, le plus populaire d'abord. Pour chacun, regarde la miniature",
             "(Read sur le .jpg) et lis la transcription : reprends la RECETTE, jamais le texte, le titre ni les images.", ""]
    rows = []
    for i, x in enumerate(shorts, 1):
        words = len(texts.get(x.video_id, "").split())
        rows += [f"## {i}. « {x.title} »",
                 f"- {x.url} · chaîne « {x.channel} » ({_fmt(x.subscribers)} abonnés) · publié le {x.published}",
                 f"- **{_fmt(x.views)} vues** (x{x.ratio:g} la taille de la chaîne) · {_fmt(x.likes)} j'aime · "
                 f"{_fmt(x.comments)} commentaires · **{x.duration_s} s**"
                 + (f" · {words} mots, {words / max(x.duration_s, 1):.1f} mots/s" if words else ""),
                 f"- miniature : `{thumbs[x.video_id].name}`" if x.video_id in thumbs else "- miniature : indisponible"]
        if x.video_id in texts:
            t = texts[x.video_id]
            rows += [f"- transcription (`{x.video_id}.txt`) : début « {' '.join(t.split()[:25])}… »,",
                     f"  fin « …{' '.join(t.split()[-15:])} »"]
        else:
            rows.append("- transcription : indisponible (YouTube l'a refusée) ; juge sur le titre et la miniature")
        if x.tags:
            rows.append(f"- mots-clés : {', '.join(x.tags)}")
        rows.append("")
    return "\n".join(head + rows)


def main(argv: list[str] | None = None) -> int:
    from auracontent.channels.config import load_channel_config

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("channel")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    cfg = load_channel_config(a.channel).get("tendances") or {}
    s = settings(cfg)
    key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    note, shorts, texts, thumbs = "", [], {}, {}
    if not key:
        note = ("⚠️ Pas de clé YOUTUBE_API_KEY : pas de classement YouTube. Cherche toi-même (WebSearch) les Shorts les "
                "plus vus de la niche ce mois-ci et applique la même méthode.")
    else:
        try:
            shorts = fetch(cfg, key)
        except Exception as e:  # noqa: BLE001 : l'inspiration ne bloque jamais un short
            note = f"⚠️ API YouTube indisponible ({str(e)[:160]})."
        session = requests.Session()
        for i, x in enumerate(shorts):
            p = thumbnail(session, x, a.out)
            if p:
                thumbs[x.video_id] = p
            if i < int(s["transcriptions"]):
                t = transcript(x, a.out, s["langue"])
                if t:
                    texts[x.video_id] = t
    md = report(a.channel, shorts, texts, thumbs, note)
    (a.out / "tendances.md").write_text(md)
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
