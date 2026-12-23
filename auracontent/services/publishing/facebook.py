"""Publication directe sur une page Facebook (Reels), sans Zernio, par l'API Graph de Meta.

Section `publish.facebook` du YAML de la chaîne (uniquement des NOMS de variables d'environnement) :

    facebook:
      page_id_env: FB_PAGE_ID_FRONTIERES
      token_env: FB_PAGE_TOKEN_FRONTIERES       # jeton de PAGE qui n'expire pas (docs : « Facebook »)
      format: reel                              # reel (Short vertical) ou video (épisode long)
      lien: "🎬 Toutes les histoires sur YouTube : https://www.youtube.com/@avantlesfrontières"

Un Reel Facebook dure de 3 à 90 s : au-delà (ou si le Reel est refusé), la vidéo part en vidéo de page classique.
Jamais bloquant : une erreur Facebook est affichée, la publication YouTube / TikTok n'en dépend pas.
"""
from __future__ import annotations

import os
import time

import requests

GRAPH_VERSION = os.getenv("FB_GRAPH_VERSION", "v27.0")   # version de l'API Graph au 23/12/2026
GRAPH = "https://graph.facebook.com"
RUPLOAD = "https://rupload.facebook.com/video-upload"
REEL_MAX_SECONDS = 90


class FacebookError(RuntimeError):
    pass


def _check(r: requests.Response, what: str) -> dict:
    try:
        d = r.json()
    except ValueError:
        d = {}
    if r.status_code >= 400 or "error" in d:
        err = d.get("error", {}) if isinstance(d, dict) else {}
        raise FacebookError(f"{what} : {err.get('message') or r.text[:200]} (code {err.get('code', r.status_code)})")
    return d


def publish_reel(page_id: str, token: str, video_url: str, description: str, wait_s: int = 300) -> str:
    """Reel en trois temps (début, envoi par adresse du fichier, publication) ; renvoie l'identifiant de la vidéo."""
    base = f"{GRAPH}/{GRAPH_VERSION}/{page_id}/video_reels"
    start = _check(requests.post(base, params={"upload_phase": "start", "access_token": token}, timeout=60), "Reel (début)")
    vid = start["video_id"]
    up = requests.post(start.get("upload_url") or f"{RUPLOAD}/{GRAPH_VERSION}/{vid}", timeout=300,
                       headers={"Authorization": f"OAuth {token}", "file_url": video_url})
    _check(up, "Reel (envoi)")
    _check(requests.post(base, timeout=60, params={"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
                                                   "description": description, "access_token": token}), "Reel (publication)")
    deadline = time.time() + wait_s
    while time.time() < deadline:                    # Facebook traite la vidéo : on vérifie qu'elle n'est pas refusée
        st = _check(requests.get(f"{GRAPH}/{GRAPH_VERSION}/{vid}", timeout=30,
                                 params={"fields": "status", "access_token": token}), "Reel (état)").get("status", {})
        if st.get("video_status") in ("ready", "published") or (st.get("publishing_phase") or {}).get("status") == "complete":
            return vid
        if st.get("video_status") == "error" or (st.get("processing_phase") or {}).get("status") == "error":
            raise FacebookError(f"Reel refusé par Facebook : {st}")
        time.sleep(15)
    return vid                                       # encore en traitement : il sortira seul


def publish_video(page_id: str, token: str, video_url: str, description: str, title: str = "") -> str:
    """Vidéo de page classique (format long, ou Reel impossible) : Facebook télécharge le fichier lui-même."""
    d = _check(requests.post(f"{GRAPH}/{GRAPH_VERSION}/{page_id}/videos", timeout=300, data={
        "file_url": video_url, "description": description, "title": title[:250], "access_token": token}), "Vidéo")
    return d.get("id", "")


def publish(cfg: dict, video_url: str, title: str, caption: str, duration: float | None = None) -> bool:
    """Publie sur la page si `cfg` (section publish.facebook) et ses secrets sont là. Ne lève jamais."""
    if not cfg:
        return True
    page_id, token = os.getenv(cfg.get("page_id_env", "")), os.getenv(cfg.get("token_env", ""))
    if not (page_id and token):
        print(f"⏭️ Facebook : secrets {cfg.get('page_id_env')} / {cfg.get('token_env')} absents, pas de publication.")
        return False
    text = caption.strip()
    if cfg.get("lien"):
        text = f"{text}\n\n{cfg['lien']}"
    try:
        if cfg.get("format", "reel") == "reel" and (duration is None or duration <= REEL_MAX_SECONDS):
            try:
                vid = publish_reel(page_id, token, video_url, text)
                print(f"✅ Facebook : Reel publié ({vid})")
                return True
            except FacebookError as e:
                print(f"⚠️ Facebook : Reel impossible ({e}) : publication en vidéo de page")
        vid = publish_video(page_id, token, video_url, text, title)
        print(f"✅ Facebook : vidéo publiée ({vid})")
        return True
    except (FacebookError, requests.RequestException, KeyError) as e:
        print(f"❌ Facebook : {e}")
        return False


def duration_of(url: str) -> float | None:
    """Durée de la vidéo (ffprobe lit seulement l'en-tête) ; None si inconnue."""
    import subprocess
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", url],
                             capture_output=True, text=True, timeout=60).stdout.strip()
        return float(out) if out else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
