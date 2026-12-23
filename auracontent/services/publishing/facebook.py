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


def ascii_url(url: str) -> str:
    """Adresse sans accents (« Sélassié » → %C3%A9) : un en-tête HTTP n'accepte que l'ASCII, et Facebook répondait
    400 au Reel dont le nom de fichier avait des accents (23/12/2026)."""
    from urllib.parse import quote
    return quote(url, safe=":/?&=%#+~@!$,;")


def publish_reel(page_id: str, token: str, video_url: str, description: str, wait_s: int = 300) -> str:
    """Reel en trois temps (début, envoi par adresse du fichier, publication) ; renvoie l'identifiant de la vidéo."""
    video_url = ascii_url(video_url)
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
        "file_url": ascii_url(video_url), "description": description, "title": title[:250], "access_token": token}), "Vidéo")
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


# ---------- un épisode au choix, sur Facebook seulement ----------
def _find_episode(name: str):
    """`2026-12-22-haile-selassie-geneve-1936` (dossier d'épisode, n'importe où sous episodes/) → (chemin HF, chaîne)."""
    import json
    from pathlib import Path
    from config.settings import BASE_DIR
    for pub in sorted(Path(BASE_DIR, "episodes").glob(f"**/{name}/publication.json")):
        hf = json.loads(pub.read_text(encoding="utf-8")).get("hf", "")
        if hf:
            return hf
    return None


def channel_for(hf_path: str) -> str:
    """La chaîne dont la section publish sert : d'après le dossier Hugging Face de la vidéo."""
    from auracontent.channels.config import load_channel_config
    folder = hf_path.split("/", 1)[0]
    for ch in ("frontieres_shorts", "frontieres", "mystery", "finance"):
        try:
            pub = load_channel_config(ch).get("publish") or {}
        except Exception:   # noqa: BLE001 : chaîne absente
            continue
        if pub.get("hf_folder", ch) == folder and pub.get("facebook"):
            return ch
    raise FacebookError(f"aucune chaîne avec une page Facebook pour le dossier « {folder} »")


def mark_facebook(repo_id: str, hf_path: str, video_id: str = "") -> None:
    from datetime import datetime, timezone
    from huggingface_hub import HfApi
    from auracontent.services.publishing.hf_storage import _upload_with_retry
    api = HfApi(token=os.getenv("HF_TOKEN"))
    _upload_with_retry(api, f"{datetime.now(timezone.utc).isoformat()} {video_id}".encode(),
                       hf_path.removesuffix(".mp4") + ".facebook", repo_id, f"Facebook: {hf_path}")


def publish_one(target: str) -> bool:
    """Publie sur Facebook SEULEMENT la vidéo d'un épisode (nom du dossier) ou d'un chemin Hugging Face
    (`frontieres-shorts/2026…mp4`) : YouTube et TikTok ne sont pas touchés. Sert à tester la page, ou à y mettre une
    vidéo déjà publiée ailleurs."""
    from auracontent.channels.config import load_channel_config
    from auracontent.services.publishing.hf_storage import _direct_url
    hf = target if target.endswith(".mp4") else _find_episode(target)
    if not hf:
        print(f"❌ Facebook : épisode « {target} » introuvable (pas de publication.json avec la vidéo déposée)")
        return False
    ch = channel_for(hf)
    pub = load_channel_config(ch)["publish"]
    repo = pub["hf_repo"]
    url = _direct_url(repo, hf)
    stem = hf.removesuffix(".mp4")
    def text(suffix: str, fallback: str) -> str:
        try:
            r = requests.get(_direct_url(repo, stem + suffix), timeout=20)
            return r.text.strip() if r.status_code == 200 and r.text.strip() else fallback
        except requests.RequestException:
            return fallback
    title = text(".title", stem.rsplit("/", 1)[-1][16:].replace("_", " "))
    caption = text(".txt", title)
    print(f"📘 Facebook seulement ({ch}) : {title}\n   {url}")
    ok = publish(pub["facebook"], url, title, caption, duration_of(url))
    if ok:
        try:
            mark_facebook(repo, hf)
        except Exception as e:   # noqa: BLE001 : la vidéo est en ligne, le marqueur n'est qu'un repère
            print(f"   ⚠️ marqueur .facebook non déposé ({e})")
    return ok


if __name__ == "__main__":
    import sys
    from dotenv import load_dotenv
    load_dotenv()
    if len(sys.argv) != 2:
        print("usage : python -m auracontent.services.publishing.facebook <dossier d'épisode | chemin Hugging Face .mp4>")
        raise SystemExit(2)
    raise SystemExit(0 if publish_one(sys.argv[1]) else 1)
