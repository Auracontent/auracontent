"""Ce sujet a-t-il déjà été raconté sur YouTube en français ? (choix du sujet, docs/frontieres.md section 1)

La chaîne gagne à raconter ce que YouTube n'a pas encore raconté (le Mandé avant l'empire, la charte du Manden,
Soumaoro Kanté…) plutôt que le dixième Mansa Moussa. Avant de choisir, le réalisateur cherche son sujet :

    uv run python -m auracontent.channels.frontieres.rarete "Soundiata Keïta bataille de Kirina"

Toutes durées, en français, les plus vues d'abord (API YouTube Data, clé YOUTUBE_API_KEY ; ~101 unités de quota).
Verdict :
  - « rare »        : aucune vidéo française au-dessus de 50 000 vues : le sujet est à prendre ;
  - « traité »      : 1 ou 2 vidéos au-dessus de 50 000 vues : un AUTRE ANGLE (personnage, objet, source peu connue) ;
  - « saturé »      : 3 vidéos ou plus au-dessus de 50 000 vues : autre sujet, sauf angle vraiment neuf.
Le résultat se note dans plan.json, champ "rarete" (recherche, verdict, vidéos trouvées, angle choisi).
"""
from __future__ import annotations

import argparse
import json
import os
import re

import requests

API = "https://www.googleapis.com/youtube/v3"
SEUIL = 50_000


def search(query: str, api_key: str, n: int = 15, session=None) -> list[dict]:
    s = session or requests
    r = s.get(f"{API}/search", params={"part": "snippet", "q": query, "type": "video", "maxResults": n,
                                        "relevanceLanguage": "fr", "order": "relevance", "key": api_key}, timeout=30)
    r.raise_for_status()
    ids = [it["id"]["videoId"] for it in r.json().get("items", [])]
    if not ids:
        return []
    r = s.get(f"{API}/videos", params={"part": "snippet,statistics,contentDetails", "id": ",".join(ids), "key": api_key},
              timeout=30)
    r.raise_for_status()
    out = []
    for v in r.json().get("items", []):
        sn = v["snippet"]
        lang = (sn.get("defaultAudioLanguage") or sn.get("defaultLanguage") or "").lower()
        title = sn.get("title", "")
        french = lang.startswith("fr") or (not lang and bool(re.search(r"[éèêàçù]|\b(le|la|les|des|du|et|un|une)\b", title, re.I)))
        if not french:
            continue
        d = v.get("contentDetails", {}).get("duration", "")
        out.append({"titre": title, "chaine": sn.get("channelTitle", ""), "vues": int(v.get("statistics", {}).get("viewCount", 0)),
                    "duree": d, "date": sn.get("publishedAt", "")[:10], "url": f"https://www.youtube.com/watch?v={v['id']}"})
    return sorted(out, key=lambda x: -x["vues"])


def verdict(videos: list[dict]) -> str:
    big = sum(v["vues"] >= SEUIL for v in videos)
    return "rare" if big == 0 else ("traité" if big <= 2 else "saturé")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Ce sujet est-il déjà raconté sur YouTube en français ?")
    ap.add_argument("sujet")
    a = ap.parse_args(argv)
    key = os.getenv("YOUTUBE_API_KEY", "")
    if not key:
        print("YOUTUBE_API_KEY absent : cherche à la main (WebSearch « <sujet> site:youtube.com ») et note ce que tu trouves.")
        return 0
    try:
        vids = search(a.sujet, key)
    except requests.RequestException as e:
        print(f"API YouTube indisponible ({type(e).__name__}) : cherche à la main (WebSearch).")
        return 0
    v = verdict(vids)
    print(f"Sujet : {a.sujet}\nVerdict : {v.upper()}  ({sum(x['vues'] >= SEUIL for x in vids)} vidéo(s) française(s) au-dessus de {SEUIL:,} vues)\n".replace(",", " "))
    for x in vids[:10]:
        print(f"  {x['vues']:>10,} vues  {x['date']}  {x['chaine'][:28]:28}  {x['titre'][:80]}".replace(",", " "))
    print("\nÀ noter dans plan.json :")
    print(json.dumps({"rarete": {"recherche": a.sujet, "verdict": v, "videos": [x["url"] for x in vids[:3]],
                                  "angle": "<ce que tu racontes que ces vidéos ne racontent pas>"}}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
