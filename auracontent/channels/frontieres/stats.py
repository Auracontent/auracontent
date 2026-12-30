"""Nos chiffres (23/12/2026) : ce que le public d'Avant les Frontières regarde vraiment, lu par le réalisateur avant
de choisir le sujet d'un Short ou d'un épisode long (docs/frontieres.md, sections 1 et 14).

    python -m auracontent.channels.frontieres.stats [--out .stats/frontieres/stats.md]

Pour chaque vidéo de la chaîne de plus de 48 h : vues, rapport à la médiane de son format (Short ou long), j'aime et
commentaires (YouTube Data API) ; et, si le jeton le permet, % regardé et abonnés gagnés (YouTube Analytics). Chaque
vidéo est reliée à son dossier d'épisode (titre du plan) pour dire ce qu'elle avait : vraie voix, objet ou personnage,
date de l'accroche, série. Accès : les mêmes secrets que les miniatures (`publish.miniatures` de
config/channels/frontieres_shorts.yaml). Sans accès, le rapport le dit et le réalisateur choisit comme avant.
Rien ici ne bloque : une erreur donne un rapport court."""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics
from datetime import date, datetime, timezone
from pathlib import Path

import requests

from auracontent.channels.config import load_channel_config
from auracontent.services.publishing.youtube_thumbs import API, access_token, same_video

ANALYTICS = "https://youtubeanalytics.googleapis.com/v2/reports"
ROOT = Path(__file__).resolve().parents[3]
MIN_AGE_H = 48


def _dur(iso: str) -> int:
    m = re.fullmatch(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    return 0 if not m else int(m[1] or 0) * 3600 + int(m[2] or 0) * 60 + int(m[3] or 0)


def channel_stats(token: str, n: int = 50) -> list[dict]:
    """Vidéos de la chaîne (les n dernières) : id, titre, date, durée (s), vues, j'aime, commentaires."""
    h = {"Authorization": f"Bearer {token}"}
    ch = requests.get(f"{API}/channels", headers=h, timeout=30, params={"part": "contentDetails", "mine": "true"})
    ch.raise_for_status()
    up = ch.json()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    pl = requests.get(f"{API}/playlistItems", headers=h, timeout=30,
                      params={"part": "contentDetails", "playlistId": up, "maxResults": n})
    pl.raise_for_status()
    ids = [i["contentDetails"]["videoId"] for i in pl.json().get("items", [])]
    if not ids:
        return []
    v = requests.get(f"{API}/videos", headers=h, timeout=30,
                     params={"part": "snippet,statistics,contentDetails", "id": ",".join(ids)})
    v.raise_for_status()
    out = []
    for it in v.json().get("items", []):
        st = it.get("statistics", {})
        out.append({"id": it["id"], "title": it["snippet"]["title"], "published": it["snippet"]["publishedAt"],
                    "seconds": _dur(it["contentDetails"].get("duration", "")), "views": int(st.get("viewCount", 0)),
                    "likes": int(st.get("likeCount", 0)), "comments": int(st.get("commentCount", 0))})
    return out


def analytics(token: str, ids: list[str]) -> dict[str, dict]:
    """% regardé et abonnés gagnés par vidéo ; {} si le jeton n'a pas le droit « yt-analytics.readonly »."""
    if not ids:
        return {}
    r = requests.get(ANALYTICS, timeout=30, headers={"Authorization": f"Bearer {token}"}, params={
        "ids": "channel==MINE", "startDate": "2020-01-01", "endDate": date.today().isoformat(),
        "metrics": "views,averageViewPercentage,subscribersGained", "dimensions": "video",
        "filters": "video==" + ",".join(ids), "maxResults": 200, "sort": "-views"})
    if r.status_code in (401, 403):
        return {}
    r.raise_for_status()
    cols = [c["name"] for c in r.json().get("columnHeaders", [])]
    return {row[0]: dict(zip(cols, row)) for row in r.json().get("rows", [])}


def episodes(root: Path) -> list[tuple[Path, dict]]:
    out = []
    for p in sorted(root.glob("**/plan.json")):
        if "essais" in p.parts:
            continue
        try:
            out.append((p.parent, json.loads(p.read_text(encoding="utf-8"))))
        except (OSError, ValueError):
            continue
    return out


def traits(plan: dict) -> str:
    """Ce que la vidéo avait, en quelques mots (pour repérer ce qui marche)."""
    t = []
    if any(ln.get("parole") for ln in plan.get("lines", [])):
        t.append("vraie voix")
    if any(s.get("type") == "citation" for s in plan.get("shots", [])):
        t.append("citation")
    if plan.get("hook_date"):
        t.append(f"date « {plan['hook_date']} »")
    if plan.get("hook"):
        t.append("accroche « " + " / ".join(plan["hook"]) + " »")
    if plan.get("serie"):
        t.append(f"série {plan['serie'].get('nom', '')}")
    return ", ".join(t) or "—"


PONT_MIN = 1.5             # un Short au-dessus de 1,5 fois la médiane mérite un épisode long, ou le lien vers celui qui existe
COMMUNS = {"histoire", "afrique", "africain", "africaine", "africains", "africaines", "royaume", "empire", "guerre", "contre", "entre",
           "avant", "apres", "trois", "premier", "president", "pouvoir", "mort", "jamais", "discours", "devant", "france", "independance"}


def _noms(t: str) -> set[str]:
    import unicodedata
    t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))
    return {w.lower() for w in re.findall(r"\b[A-Z][A-Za-z]{4,}", t)} - COMMUNS


def ponts(rows: list[dict]) -> list[str]:
    """Shorts forts à relier à un épisode long (« Vidéo associée » : à la main dans YouTube Studio, l'API ne le permet pas), ou à
    prolonger par un épisode long. Un nom propre en commun dans les titres fait le lien ; à vérifier."""
    shorts = [r for r in rows if r["fmt"] == "short"]
    if not shorts:
        return []
    med = statistics.median(r["views"] for r in shorts) or 1
    out = []
    for r in sorted(shorts, key=lambda r: -r["views"]):
        long = max((x for x in rows if x["fmt"] == "long" and _noms(x["title"]) & _noms(r["title"])), key=lambda x: x["views"], default=None)
        lien = f"« {r['title'][:70]} » (https://www.youtube.com/shorts/{r['id']})"
        if long:
            out.append(f"- **Relier** {lien} → « {long['title'][:70]} » (https://www.youtube.com/watch?v={long['id']})")
        elif r["views"] >= PONT_MIN * med:
            out.append(f"- **Prolonger** {lien}, {r['views'] / med:.1f} × la médiane, sans épisode long : à proposer dans sujets.md")
    return ["## Des Shorts vers les épisodes longs", "", "« Relier » : YouTube Studio, le Short, « Vidéo associée ». Rapprochement par les "
            "noms propres des titres : à vérifier.", "", *out, ""] if out else []


def themes(rows: list[dict]) -> list[str]:
    """Séries et collections qui portent la chaîne : vues médianes et abonnés gagnés, dès 2 vidéos."""
    gr: dict[tuple, list[dict]] = {}
    for r in rows:
        for t in filter(None, (r.get("serie"), r.get("collection"))):
            gr.setdefault((r["fmt"], t), []).append(r)
    ls = sorted(((f, t, rs) for (f, t), rs in gr.items() if len(rs) > 1), key=lambda x: -statistics.median(r["views"] for r in x[2]))
    if not ls:
        return []
    return ["## Les thèmes qui portent", "", "Un thème fort mérite 2 ou 3 vidéos de plus sur la même époque ou le même pays. Moins de 4 vidéos : signal faible.", "",
            "| Thème | Format | Vidéos | Vues médianes | Abonnés |", "|---|---|---|---|---|",
            *(f"| {t} | {f} | {len(rs)} | {statistics.median(r['views'] for r in rs):g} | "
              f"{int(sum(r['subscribersGained'] for r in rs if 'subscribersGained' in r)) if any('subscribersGained' in r for r in rs) else '—'} |"
              for f, t, rs in ls), ""]


def report(vids: list[dict], an: dict[str, dict], eps: list[tuple[Path, dict]], now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    rows = []
    for v in vids:
        age = (now - datetime.fromisoformat(v["published"].replace("Z", "+00:00"))).total_seconds() / 3600
        if age < MIN_AGE_H:
            continue
        ep = next(((d, p) for d, p in eps if same_video(p.get("title", ""), v["title"])), (None, {}))
        rows.append({**v, "age_j": int(age // 24), "fmt": "long" if v["seconds"] > 180 else "short",
                     "dir": ep[0].name if ep[0] else "", "serie": (ep[1].get("serie") or {}).get("nom"), "collection": ep[1].get("collection"), "traits": traits(ep[1]), **an.get(v["id"], {})})
    lines = [f"# Nos chiffres : Avant les Frontières ({now:%d/%m/%Y})", "",
             "Vidéos de plus de 48 h. « × méd. » : vues rapportées à la médiane du même format. Le % regardé et les "
             "abonnés gagnés comptent plus que les vues. Moins de 6 vidéos d'un format : signal faible.", ""]
    if not rows:
        return "\n".join(lines + ["Aucune vidéo de plus de 48 h."]) + "\n"
    has_an = any("averageViewPercentage" in r for r in rows)
    if not has_an:
        lines += ["_% regardé et abonnés indisponibles : le jeton YouTube n'a pas le droit Analytics "
                  "(scripts/youtube_token.py, à refaire une fois)._", ""]
    for fmt, label in (("short", "Shorts"), ("long", "Épisodes longs")):
        sub = sorted((r for r in rows if r["fmt"] == fmt), key=lambda r: -r["views"])
        if not sub:
            continue
        med = statistics.median(r["views"] for r in sub) or 1
        lines += [f"## {label} ({len(sub)}, médiane {med:g} vues)", "",
                  "| # | Titre | Vues | × méd. | % regardé | Abonnés | J'aime + comm. | Durée | Dossier | Ce qu'elle avait | Lien |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"]
        for i, r in enumerate(sub, 1):
            pct = f"{r['averageViewPercentage']:.0f} %" if "averageViewPercentage" in r else "—"
            subs = str(int(r["subscribersGained"])) if "subscribersGained" in r else "—"
            lines.append(f"| {i} | {r['title'][:70]} | {r['views']} | {r['views'] / med:.1f} | {pct} | {subs} | "
                         f"{r['likes'] + r['comments']} | {r['seconds'] // 60}:{r['seconds'] % 60:02d} | {r['dir']} | {r['traits']} | https://www.youtube.com/watch?v={r['id']} |")
        lines.append("")
    lines += themes(rows) + ponts(rows)
    lines += ["**Méthode** : repère ce que les 3 premières ont en commun (objet, personnage, voix, date, type de choc) et ce "
              "qui manque aux 3 dernières ; penche le choix vers ce qui retient, sans refaire le même sujet."]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=Path(".stats/frontieres/stats.md"))
    a = ap.parse_args(argv)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    cfg = (load_channel_config("frontieres_shorts").get("publish") or {}).get("miniatures") or {}
    try:
        token = access_token(cfg) if cfg else None
        if not token:
            text = "# Nos chiffres : indisponibles (accès YouTube absent : secrets YT_*_FRONTIERES).\n"
        else:
            vids = channel_stats(token)
            try:
                an = analytics(token, [v["id"] for v in vids])
            except requests.RequestException:
                an = {}
            text = report(vids, an, episodes(ROOT / "episodes" / "frontieres"))
    except requests.RequestException as e:
        text = f"# Nos chiffres : indisponibles ({type(e).__name__}).\n"
    a.out.write_text(text, encoding="utf-8")
    print(text)
    if os.getenv("GITHUB_STEP_SUMMARY"):          # visible sur la page du lancement, sans ouvrir le journal
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
