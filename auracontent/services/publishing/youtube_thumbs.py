"""Miniatures personnalisées des Shorts, posées sur YouTube une fois la vidéo traitée.

    python -m auracontent.services.publishing.youtube_thumbs mystery [autres chaînes]

Zernio envoie la vidéo, mais YouTube n'applique la miniature d'un Short qu'après son traitement (documentation de
`thumbnails.set` : envoyée avant, elle peut ne pas être appliquée). Ce script, lancé par `publisher.yml` juste après
la publication, retrouve sur la chaîne les vidéos des derniers jours dont la miniature (`<vidéo>.jpg`, déposée par
le générateur sur Hugging Face) n'est pas encore posée, attend que YouTube ait fini de les traiter, pose la
miniature et le note (`<vidéo>.miniature`), pour ne jamais la reposer.

Configuration : section `publish.miniatures` de config/channels/<chaîne>.yaml (noms des variables d'environnement
de l'accès YouTube de la chaîne : client OAuth et jeton de rafraîchissement, `scripts/youtube_token.py`). Une chaîne
sans cette section, ou sans les secrets, est ignorée. Il faut une chaîne validée par téléphone (youtube.com/verify).
Rien ici ne bloque la publication : une erreur est affichée, la vidéo reste en ligne.
"""
from __future__ import annotations

import os
import re
import sys
import time
import unicodedata

import requests

from auracontent.channels.config import load_channel_config
from auracontent.services.publishing.hf_storage import mark_cover_done, recent_covers

API = "https://www.googleapis.com/youtube/v3"
UPLOAD = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"


def norm(title: str) -> str:
    """Titre comparable : minuscules, sans accents ni ponctuation (le nom de fichier perd la ponctuation)."""
    t = unicodedata.normalize("NFKD", (title or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


def same_video(hf_title: str, yt_title: str) -> bool:
    """Le titre déposé (complet, ou tiré du nom de fichier : coupé à 50 caractères) correspond-il au titre YouTube ?"""
    a, b = norm(hf_title), norm(yt_title)
    if not a or not b:
        return False
    return a == b or (len(a) >= 20 and b.startswith(a)) or (len(b) >= 20 and a.startswith(b))


def access_token(cfg: dict) -> str | None:
    ids = [os.getenv(cfg.get(k, "")) for k in ("client_id_env", "client_secret_env", "refresh_token_env")]
    if not all(ids):
        return None
    r = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={
        "client_id": ids[0], "client_secret": ids[1], "refresh_token": ids[2], "grant_type": "refresh_token"})
    r.raise_for_status()
    return r.json()["access_token"]


def channel_videos(token: str, n: int = 30) -> list[dict]:
    """Dernières vidéos de la chaîne : [{"id", "title", "status"}] (status : traitement YouTube)."""
    h = {"Authorization": f"Bearer {token}"}
    ch = requests.get(f"{API}/channels", headers=h, timeout=30, params={"part": "contentDetails", "mine": "true"})
    ch.raise_for_status()
    uploads = ch.json()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    pl = requests.get(f"{API}/playlistItems", headers=h, timeout=30,
                      params={"part": "snippet", "playlistId": uploads, "maxResults": n})
    pl.raise_for_status()
    vids = [{"id": i["snippet"]["resourceId"]["videoId"], "title": i["snippet"]["title"]} for i in pl.json().get("items", [])]
    if vids:
        st = requests.get(f"{API}/videos", headers=h, timeout=30,
                          params={"part": "processingDetails", "id": ",".join(v["id"] for v in vids)})
        st.raise_for_status()
        status = {i["id"]: i.get("processingDetails", {}).get("processingStatus") for i in st.json().get("items", [])}
        for v in vids:
            v["status"] = status.get(v["id"])
    return vids


def set_thumbnail(token: str, video_id: str, image: bytes) -> None:
    r = requests.post(UPLOAD, timeout=60, params={"videoId": video_id, "uploadType": "media"}, data=image,
                      headers={"Authorization": f"Bearer {token}", "Content-Type": "image/jpeg"})
    if r.status_code == 403:
        raise RuntimeError("YouTube refuse la miniature (403) : la chaîne est-elle validée par téléphone "
                           f"(youtube.com/verify) ? {r.text[:200]}")
    r.raise_for_status()


def _title(entry: dict) -> str:
    if entry["has_title"]:
        try:
            r = requests.get(entry["title_url"], timeout=15)
            if r.status_code == 200 and r.text.strip():
                return r.text.strip()
        except requests.RequestException:
            pass
    return entry["fallback_title"]


def run_channel(channel: str) -> None:
    pub = load_channel_config(channel).get("publish") or {}
    cfg = pub.get("miniatures")
    if not cfg:
        return
    token = access_token(cfg)
    if not token:
        print(f"⏭️ {channel} : accès YouTube absent (secrets {cfg.get('refresh_token_env')}…), miniatures non posées.")
        return
    pending = recent_covers(pub["hf_repo"], pub.get("hf_folder", channel), int(cfg.get("jours", 4)))
    for e in pending:
        e["title"] = _title(e)
    deadline = time.time() + 60 * float(cfg.get("attente_min", 12))
    while pending:
        vids = channel_videos(token)
        waiting = []
        for e in pending:
            v = next((v for v in vids if same_video(e["title"], v["title"])), None)
            if v is None:
                # publiée à l'instant : on l'attend ; encore dans la file : inutile (24/12/2026 : l'attente des vidéos pas
                # publiées avait épuisé les 40 min du job avant la chaîne suivante)
                if e.get("publiee"):
                    waiting.append(e)
                else:
                    print(f"⏭️ {e['title'][:60]} : pas encore publiée", flush=True)
                continue
            if v["status"] not in (None, "succeeded"):
                print(f"⏳ {e['title'][:60]} : YouTube traite encore la vidéo ({v['status']})")
                waiting.append(e)
                continue
            try:
                image = requests.get(e["cover_url"], timeout=30).content
                set_thumbnail(token, v["id"], image)
                mark_cover_done(pub["hf_repo"], e["path"], v["id"])
                print(f"🖼️ Miniature posée : {e['title'][:60]} ({v['id']})", flush=True)
            except (requests.RequestException, RuntimeError) as err:
                print(f"⚠️ Miniature non posée pour {e['title'][:60]} : {err}")
        pending = waiting
        if not pending or time.time() > deadline:
            break
        time.sleep(90)
    for e in pending:
        print(f"⏭️ {e['title'][:60]} : pas encore prête, reprise à la prochaine publication")


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv
    load_dotenv()
    for channel in dict.fromkeys(argv if argv is not None else sys.argv[1:]):   # sans doublon
        try:
            run_channel(channel)
        except Exception as err:   # jamais bloquant : la vidéo est déjà en ligne
            print(f"⚠️ {channel} : miniatures impossibles ({err})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
