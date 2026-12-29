"""Stockage des vidéos sur un dataset Hugging Face.

Le générateur y dépose `<dossier>/<YYYYMMDD_HHMMSS>_<sujet>.mp4` (+ `.txt` pour la légende),
le publisher y récupère la vidéo du jour et transmet son URL publique à Zernio.

Upload manuel / depuis la CI :
    python -m auracontent.services.publishing.hf_storage mystery output/final_video.mp4 "Sujet" [caption.txt]
"""
from __future__ import annotations

import os
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone

from huggingface_hub import HfApi

TIMESTAMP_FORMAT = "%Y%m%d_%H%M%S"
TIMESTAMP_LENGTH = len("YYYYMMDD_HHMMSS_")


@dataclass
class StoredVideo:
    path_in_repo: str
    url: str
    caption_url: str

    @property
    def title(self) -> str:
        """`20261110_183000_Le_tresor_perdu.mp4` -> `Le tresor perdu`."""
        filename = self.path_in_repo.rsplit("/", 1)[-1]
        return filename.removesuffix(".mp4")[TIMESTAMP_LENGTH:].replace("_", " ")

    @property
    def title_url(self) -> str:
        return self.url.removesuffix(".mp4") + ".title"

    @property
    def playlist_url(self) -> str:
        """Playlist choisie par l'épisode (`.playlist`, une ligne), quand la chaîne la décide à l'upload."""
        return self.url.removesuffix(".mp4") + ".playlist"

    @property
    def comment_url(self) -> str:
        """1er commentaire YouTube écrit pour cette vidéo (`.comment`, champ `"commentaire"` du plan)."""
        return self.url.removesuffix(".mp4") + ".comment"

    @property
    def date(self) -> str:
        return self.path_in_repo.rsplit("/", 1)[-1][:8]


def _direct_url(repo_id: str, path_in_repo: str) -> str:
    return f"https://huggingface.co/datasets/{repo_id}/resolve/main/{path_in_repo}"


def upload_video(
    video_path: str,
    topic: str,
    repo_id: str,
    folder: str,
    caption: str | None = None,
    title: str | None = None,
    cover: str | None = None,
    playlist: str | None = None,
    comment: str | None = None,
) -> str:
    """Envoie la vidéo (et sa légende, son titre, sa miniature `cover` en JPEG) sur le dataset. Retourne le chemin
    dans le dépôt. La miniature (`<vidéo>.jpg`) est posée sur YouTube après la publication (youtube_thumbs.py)."""
    token = os.getenv("HF_TOKEN")
    if not token:
        raise RuntimeError("HF_TOKEN manquant : upload Hugging Face impossible.")
    if not os.path.exists(video_path):
        raise FileNotFoundError(video_path)

    api = HfApi(token=token)
    timestamp = datetime.now(timezone.utc).strftime(TIMESTAMP_FORMAT)
    safe_topic = "".join(c if c.isalnum() else "_" for c in topic)[:50] or "video"
    path_in_repo = f"{folder}/{timestamp}_{safe_topic}.mp4"

    _upload_with_retry(api, video_path, path_in_repo, repo_id, f"Add generated short: {safe_topic}")
    print(f"✅ Vidéo uploadée sur Hugging Face : {repo_id}/{path_in_repo}")
    if title:   # titre complet (le nom de fichier est coupé à 50 caractères, sans ponctuation)
        _upload_with_retry(api, title.strip().encode("utf-8"), path_in_repo.removesuffix(".mp4") + ".title",
                           repo_id, f"Add title for: {safe_topic}")
    if cover and os.path.exists(cover):
        _upload_with_retry(api, cover, path_in_repo.removesuffix(".mp4") + ".jpg", repo_id, f"Add cover for: {safe_topic}")
        print(f"✅ Miniature uploadée : {repo_id}/{path_in_repo.removesuffix('.mp4')}.jpg")
    if playlist:   # playlist YouTube décidée par l'épisode (collection ou série), lue par cli/publish.py
        _upload_with_retry(api, playlist.strip().encode("utf-8"), path_in_repo.removesuffix(".mp4") + ".playlist",
                           repo_id, f"Add playlist for: {safe_topic}")
    if comment and comment.strip():   # 1er commentaire YouTube propre à la vidéo, lu par cli/publish.py
        _upload_with_retry(api, comment.strip().encode("utf-8"), path_in_repo.removesuffix(".mp4") + ".comment",
                           repo_id, f"Add comment for: {safe_topic}")
    if caption:
        caption_path = path_in_repo.removesuffix(".mp4") + ".txt"
        _upload_with_retry(api, caption.encode("utf-8"), caption_path, repo_id, f"Add caption for: {safe_topic}")
        print(f"✅ Légende uploadée : {repo_id}/{caption_path}")
    return path_in_repo


def _upload_with_retry(api: HfApi, content, path_in_repo: str, repo_id: str, message: str, max_retries: int = 5):
    """Upload avec backoff exponentiel sur les 429 (rate limit Hugging Face)."""
    for attempt in range(1, max_retries + 1):
        try:
            api.upload_file(
                path_or_fileobj=content,
                path_in_repo=path_in_repo,
                repo_id=repo_id,
                repo_type="dataset",
                commit_message=message,
            )
            return
        except Exception as e:
            if "429" in str(e) and attempt < max_retries:
                wait_s = min(2**attempt, 20)
                print(f"⏳ Rate limit HF (tentative {attempt}/{max_retries}), nouvel essai dans {wait_s}s...")
                time.sleep(wait_s)
                continue
            raise


def get_latest_video(repo_id: str, folder: str, require_today: bool = True, max_age_days: int = 0) -> StoredVideo:
    """Dernière vidéo du dossier. Refuse une vidéo trop ancienne (générateur en échec) : du jour par défaut, ou d'au
    plus `max_age_days` jours (chaîne hebdomadaire : générée le jeudi, publiée le dimanche)."""
    api = HfApi(token=os.getenv("HF_TOKEN"))
    files = api.list_repo_files(repo_id=repo_id, repo_type="dataset")
    videos = sorted(f for f in files if f.startswith(f"{folder}/") and f.endswith(".mp4"))
    if not videos:
        raise RuntimeError(f"❌ Aucune vidéo dans {repo_id}/{folder}.")

    latest = videos[-1]
    video = StoredVideo(
        path_in_repo=latest,
        url=_direct_url(repo_id, latest),
        caption_url=_direct_url(repo_id, latest.removesuffix(".mp4") + ".txt"),
    )

    now = datetime.now(timezone.utc)
    today = now.strftime("%Y%m%d")
    age = (now.date() - datetime.strptime(video.date, "%Y%m%d").date()).days
    if require_today and age > max_age_days:
        raise RuntimeError(
            f"🛑 La dernière vidéo date du {video.date}, nous sommes le {today} (au plus {max_age_days} jour(s) d'écart). "
            "Le générateur a probablement échoué : publication annulée."
        )
    print(f"🎯 Vidéo du jour : {latest}")
    return video


def get_named(repo_id: str, folder: str, fragment: str) -> StoredVideo:
    """Vidéo choisie à la main (publisher.yml, champ `video`) : la plus récente du dossier dont le nom contient
    `fragment` (accents et casse ignorés, « Soundiata » trouve « 20261223_…_Soundiata_Keïta_… »), jamais une déjà publiée."""
    import unicodedata

    def norm(t: str) -> str:
        return "".join(c for c in unicodedata.normalize("NFKD", t.lower()) if not unicodedata.combining(c)).replace(" ", "_")
    api = HfApi(token=os.getenv("HF_TOKEN"))
    files = set(api.list_repo_files(repo_id=repo_id, repo_type="dataset"))
    hits = sorted(f for f in files if f.startswith(f"{folder}/") and f.endswith(".mp4") and norm(fragment) in norm(f)
                  and f.removesuffix(".mp4") + ".publie" not in files)
    if not hits:
        raise RuntimeError(f"🛑 Aucune vidéo non publiée dont le nom contient « {fragment} » dans {repo_id}/{folder}.")
    f = hits[-1]
    print(f"🎯 Vidéo choisie : {f}")
    return StoredVideo(path_in_repo=f, url=_direct_url(repo_id, f), caption_url=_direct_url(repo_id, f.removesuffix(".mp4") + ".txt"))


def get_next_waiting(repo_id: str, folder: str, max_age_days: int = 14, recente: bool = False,
                     depuis: str = "") -> StoredVideo:
    """File d'attente : la PLUS ANCIENNE vidéo du dossier pas encore publiée, ou la PLUS RÉCENTE avec `recente`.
    `depuis` (AAAAMMJJ) : rien de déposé avant ce jour, publié avant que la marque existe (ce serait un doublon)
    (pas de `<vidéo>.publie` à côté), déposée il y a `max_age_days` jours au plus."""
    api = HfApi(token=os.getenv("HF_TOKEN"))
    files = set(api.list_repo_files(repo_id=repo_id, repo_type="dataset"))
    now = datetime.now(timezone.utc).date()
    for f in sorted((x for x in files if x.startswith(f"{folder}/") and x.endswith(".mp4")), reverse=recente):
        if f.removesuffix(".mp4") + ".publie" in files:
            continue
        v = StoredVideo(path_in_repo=f, url=_direct_url(repo_id, f), caption_url=_direct_url(repo_id, f.removesuffix(".mp4") + ".txt"))
        if depuis and v.date < depuis:
            continue
        if (now - datetime.strptime(v.date, "%Y%m%d").date()).days > max_age_days:
            continue
        print(f"🎯 Prochaine vidéo de la file : {f}")
        return v
    raise RuntimeError(f"🛑 Aucune vidéo en attente dans {repo_id}/{folder} : rien à publier.")


def mark_published(repo_id: str, video: StoredVideo, note: str = "") -> None:
    """Marque la vidéo publiée (`<vidéo>.publie`) : la file passe à la suivante, jamais deux fois la même."""
    api = HfApi(token=os.getenv("HF_TOKEN"))
    stamp = datetime.now(timezone.utc).isoformat() + (f" {note}" if note else "")
    _upload_with_retry(api, stamp.encode("utf-8"), video.path_in_repo.removesuffix(".mp4") + ".publie", repo_id,
                       f"Published: {video.path_in_repo}")


def is_published(repo_id: str, path_in_repo: str) -> bool:
    """La vidéo a-t-elle déjà été publiée (marque `.publie` à côté) ?"""
    files = HfApi(token=os.getenv("HF_TOKEN")).list_repo_files(repo_id=repo_id, repo_type="dataset")
    return path_in_repo.removesuffix(".mp4") + ".publie" in files


def withdraw_video(repo_id: str, path_in_repo: str) -> bool:
    """Retire une vidéo déposée mais PAS encore publiée (vidéo, légende, titre) : un épisode raté ne doit jamais
    partir sur YouTube. False si elle est déjà publiée (marque `.publie`) ou absente : rien n'est supprimé."""
    api = HfApi(token=os.getenv("HF_TOKEN"))
    files = set(api.list_repo_files(repo_id=repo_id, repo_type="dataset"))
    stem = path_in_repo.removesuffix(".mp4")
    if stem + ".publie" in files:
        print(f"⚠️ {path_in_repo} est déjà publiée : laissée en place")
        return False
    gone = [f for f in (path_in_repo, stem + ".txt", stem + ".title", stem + ".jpg", stem + ".playlist",
                        stem + ".comment") if f in files]
    for f in gone:
        api.delete_file(f, repo_id=repo_id, repo_type="dataset", commit_message=f"Withdraw: {f}")
    print(f"🗑️ retiré de Hugging Face : {', '.join(gone) or 'rien (déjà absent)'}")
    return bool(gone)


if __name__ == "__main__":
    from auracontent.channels.config import load_channel_config

    if len(sys.argv) < 4:
        sys.exit(__doc__)
    channel, video, topic = sys.argv[1:4]
    caption_text = None
    if len(sys.argv) > 4 and os.path.exists(sys.argv[4]):
        with open(sys.argv[4], encoding="utf-8") as f:
            caption_text = f.read().strip()

    cfg = load_channel_config(channel).get("publish", {})
    upload_video(video, topic, cfg["hf_repo"], cfg.get("hf_folder", channel), caption_text)


def recent_covers(repo_id: str, folder: str, days: int = 4) -> list[dict]:
    """Vidéos du dossier déposées depuis `days` jours qui ont une miniature (`.jpg`) pas encore posée sur YouTube
    (pas de `.miniature` à côté) : [{"path", "title_url", "cover_url"}], les plus récentes d'abord."""
    api = HfApi(token=os.getenv("HF_TOKEN"))
    files = set(api.list_repo_files(repo_id=repo_id, repo_type="dataset"))
    today = datetime.now(timezone.utc).date()
    out = []
    for f in sorted((x for x in files if x.startswith(f"{folder}/") and x.endswith(".mp4")), reverse=True):
        stem = f.removesuffix(".mp4")
        if stem + ".jpg" not in files or stem + ".miniature" in files:
            continue
        try:
            age = (today - datetime.strptime(f.rsplit("/", 1)[-1][:8], "%Y%m%d").date()).days
        except ValueError:
            continue
        if age <= days:
            out.append({"path": f, "title_url": _direct_url(repo_id, stem + ".title"),
                        "cover_url": _direct_url(repo_id, stem + ".jpg"),
                        "fallback_title": StoredVideo(f, "", "").title, "has_title": stem + ".title" in files,
                        "publiee": stem + ".publie" in files})
    return out


def mark_cover_done(repo_id: str, path_in_repo: str, video_id: str) -> None:
    """Marque la miniature posée (`<vidéo>.miniature`, avec l'identifiant YouTube) : jamais deux fois la même."""
    api = HfApi(token=os.getenv("HF_TOKEN"))
    _upload_with_retry(api, f"{datetime.now(timezone.utc).isoformat()} {video_id}".encode("utf-8"),
                       path_in_repo.removesuffix(".mp4") + ".miniature", repo_id, f"Thumbnail set: {path_in_repo}")
