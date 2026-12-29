"""Publie la vidéo du jour d'une chaîne via Zernio. À lancer depuis la racine du dépôt :

    python -m auracontent.cli.publish mystery
    python -m auracontent.cli.publish mystery finance

Tout est configuré dans la section `publish:` de config/channels/<chaîne>.yaml.
Seuls les NOMS des variables d'environnement y figurent ; les valeurs viennent
des Secrets GitHub, de Vault (Onyxia) ou du .env.
"""
import argparse
import os
import sys
import time

import requests
from dotenv import load_dotenv

from auracontent.channels.config import channel_enabled, load_channel_config
from auracontent.services.publishing.caption import (
    apply_caption_footer,
    apply_hashtag_rules,
    build_first_comment,
    choose_playlist,
)
from auracontent.services.publishing.hf_storage import get_latest_video
from auracontent.services.publishing.zernio import check_audio_loudness, ensure_playlist, publish_to_platform


def _require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise ValueError(f"❌ Variable d'environnement manquante : {name}")
    return value


def _fetch_caption(caption_url: str, fallback: str) -> str:
    try:
        r = requests.get(caption_url, timeout=15)
        if r.status_code == 200 and r.text.strip():
            print("✅ Légende IA récupérée depuis Hugging Face.")
            return r.text.strip()
        print(f"⚠️ Légende introuvable sur HF (code {r.status_code}), légende de secours.")
    except requests.RequestException as e:
        print(f"⚠️ Téléchargement de la légende impossible ({e}), légende de secours.")
    return fallback


def _fetch_title(title_url: str, fallback: str) -> str:
    """Titre complet déposé à côté de la vidéo (`.title`) ; sinon celui tiré du nom de fichier (coupé, sans ponctuation)."""
    try:
        r = requests.get(title_url, timeout=15)
        if r.status_code == 200 and r.text.strip():
            return r.text.strip()[:100]
    except requests.RequestException:
        pass
    return fallback


def _fetch_comment(comment_url: str) -> str:
    """1er commentaire écrit pour cette vidéo (`.comment` à côté) ; "" s'il n'y en a pas."""
    try:
        r = requests.get(comment_url, timeout=15)
        if r.status_code == 200:
            return r.content.decode("utf-8", errors="replace").strip()
    except requests.RequestException:
        pass
    return ""


def publish_channel(channel: str) -> bool:
    if not channel_enabled(channel):
        print(f"⏭️ {channel} : désactivée (`enabled: false` dans config/channels/{channel}.yaml), rien n'est publié.")
        return True
    cfg = load_channel_config(channel).get("publish")
    if not cfg:
        print(f"⏭️ {channel} : pas de section `publish` dans le YAML, ignorée.")
        return True

    print(f"\n📣 Publication de la chaîne : {channel.upper()}")
    # une vidéo pas encore publiée par lancement : "recente" = la dernière déposée, "file" = la plus ancienne d'abord
    queue = cfg.get("ordre") in ("file", "recente")
    named = os.getenv("PUBLISH_VIDEO", "").strip()   # vidéo choisie à la main (publisher.yml, champ `video`)
    if named:
        from auracontent.services.publishing.hf_storage import get_named
        video = get_named(cfg["hf_repo"], cfg.get("hf_folder", channel), named)
    elif queue:
        from auracontent.services.publishing.hf_storage import get_next_waiting
        try:
            video = get_next_waiting(cfg["hf_repo"], cfg.get("hf_folder", channel), int(cfg.get("age_max_jours", 14)),
                                     recente=cfg["ordre"] == "recente", depuis=str(cfg.get("depuis", "")))
        except RuntimeError as e:                 # file vide (Shorts pas encore faits cette semaine) : pas une panne
            print(f"⏭️ {channel} : {e}")
            return True
    else:
        video = get_latest_video(cfg["hf_repo"], cfg.get("hf_folder", channel), max_age_days=int(cfg.get("age_max_jours", 0)))
    check_audio_loudness(video.url, report_path=f"loudness_report_{channel}.txt")

    api_key = _require_env(cfg["zernio_key_env"])
    platforms = [(p["platform"], _require_env(p["account_env"])) for p in cfg["platforms"]]
    title = _fetch_title(video.title_url, video.title)
    caption = _fetch_caption(video.caption_url, f"{title} {cfg.get('fallback_hashtags', '')}".strip())
    # légende générée avant le changement de nom : on retire l'ancien hashtag au moment de publier
    caption = apply_hashtag_rules(apply_caption_footer(caption, cfg.get("caption_footer")),
                                  cfg.get("brand_hashtag"), cfg.get("banned_hashtags", ()))
    print(f"📝 Légende :\n{caption}")

    delay = cfg.get("delay_between_platforms", 15)
    # YouTube seulement (à épingler à la main : l'API ne sait pas épingler)
    first_comment = build_first_comment(_fetch_comment(video.comment_url), caption, cfg.get("first_comment"), title)
    if first_comment:
        print(f"💬 1er commentaire :\n{first_comment}")
    all_ok = True
    for i, (platform, account_id) in enumerate(platforms):
        if i:
            print(f"⏳ Pause de {delay}s...")
            time.sleep(delay)
        youtube = dict(cfg.get("youtube") or {})
        if platform == "youtube" and (cfg.get("playlists") or cfg.get("playlist_par_episode")):
            # playlist choisie par l'épisode (`.playlist` à côté de la vidéo : collection ou série d'Avant les
            # Frontières), sinon selon le sujet (publish.playlists du YAML)
            name = _fetch_title(video.playlist_url, "") if cfg.get("playlist_par_episode") else ""
            name = name or (choose_playlist(cfg["playlists"], title, caption) if cfg.get("playlists") else None)
            pid = ensure_playlist(name, account_id, api_key) if name else None
            if pid:
                youtube["playlistId"] = pid
                print(f"📂 Playlist : {name}")
        ok = publish_to_platform(platform, account_id, video.url, title, caption, api_key,
                                 first_comment=first_comment, youtube=youtube or None)
        if not ok and platform == "tiktok":
            time.sleep(10)
            ok = publish_to_platform(platform, account_id, video.url, title, caption, api_key, draft=True)
        all_ok &= ok

    if cfg.get("facebook"):                     # page Facebook en direct (facebook.py) : jamais bloquant, ne compte
        from auracontent.services.publishing import facebook   # pas dans all_ok (sinon tout repartirait demain)
        if facebook.publish(cfg["facebook"], video.url, title, caption, facebook.duration_of(video.url)):
            try:
                facebook.mark_facebook(cfg["hf_repo"], video.path_in_repo)
            except Exception as e:   # noqa: BLE001 : repère seulement
                print(f"   ⚠️ marqueur .facebook non déposé ({e})")

    if (queue or named) and all_ok:                 # une vidéo choisie à la main sort aussi de la file
        from auracontent.services.publishing.hf_storage import mark_published
        mark_published(cfg["hf_repo"], video)
    print(f"\n🏁 {channel} : publication terminée.")
    return all_ok


def main(argv: list[str]) -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Publie la vidéo du jour via Zernio")
    parser.add_argument("channels", nargs="+", help="chaînes à publier (ex : mystery)")
    args = parser.parse_args(argv)
    results = {}
    for channel in args.channels:
        try:
            results[channel] = publish_channel(channel)
        except Exception as e:
            print(f"❌ {channel} : {e}")
            results[channel] = False
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
