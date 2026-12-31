"""python -m auracontent.channels.odette.cli episodes/odette/<épisode> check | minutage | stills [--plan nom] | voice | render | publication | upload"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import rendu, son, temps, voice


def verifier(episode: Path) -> list[str]:
    plan = json.loads((episode / "plan.json").read_text(encoding="utf-8"))
    film = (episode / "film.js").read_text(encoding="utf-8")
    err = temps.verifier(plan) + son.verifier(plan)
    return err + [f"plan {p['id']} : pas dessiné dans film.js" for p in plan["plans"] if f"\n{p['id']}(" not in film]


def upload(episode: Path) -> str | None:
    """Dépose la vidéo sur Hugging Face : elle attend le prochain passage de publisher.yml (config/channels/odette.yaml)."""
    from auracontent.channels.config import load_channel_config
    from auracontent.services.publishing.caption import apply_hashtag_rules
    from auracontent.services.publishing.hf_storage import upload_video

    p = json.loads((episode / "plan.json").read_text(encoding="utf-8"))["publication"]
    if p.get("deja_en_ligne"):                       # publié à la main par le créateur : jamais en double
        print("⏭️ épisode déjà en ligne (« deja_en_ligne » dans plan.json) : pas déposé")
        return None
    video = episode / "out" / f"{episode.name}.mp4"
    if not video.exists():
        raise SystemExit("❌ aucune vidéo : lancer « render » d'abord")
    cfg = load_channel_config("odette")["publish"]
    legende = apply_hashtag_rules(p["description"], cfg.get("brand_hashtag"))
    return upload_video(str(video), p["titre"], cfg["hf_repo"], cfg["hf_folder"], legende, title=p["titre"], comment=p["commentaire"])


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("episode", type=Path)
    a.add_argument("etape", choices=["check", "minutage", "voice", "stills", "render", "publication", "upload"])
    a.add_argument("--plan", help="stills : un seul plan, en grand")
    o = a.parse_args()
    if err := verifier(o.episode):
        raise SystemExit("❌ " + "\n❌ ".join(err))
    if o.etape == "check":
        print("✅ plan bon")
    elif o.etape == "publication":
        p = json.loads((o.episode / "plan.json").read_text(encoding="utf-8"))["publication"]
        print(f"## Quoi écrire en publiant\n\n**Titre**\n\n{p['titre']}\n\n**Description**\n\n{p['description']}\n\n"
              f"**Commentaire à épingler**\n\n{p['commentaire']}\n\n**Miniature**\n\n{p['miniature']}\n\n"
              "Public : « pas pour les enfants ». Regarder et écouter la vidéo en entier avant de publier.")
    elif o.etape == "upload":
        upload(o.episode)
    elif o.etape == "voice":
        voice.build(o.episode)
    elif o.etape == "minutage":
        plan = json.loads((o.episode / "plan.json").read_text(encoding="utf-8"))
        t = temps.estimer(plan)
        (o.episode / "voice").mkdir(exist_ok=True)
        (o.episode / "voice" / "temps.json").write_text(json.dumps(t, ensure_ascii=False), encoding="utf-8")
        premier = next((p["t0"] for p in t["plans"] if p["saut"]), 0)
        print(f"✅ minutage d'essai : {t['duree']:.0f} s (viser 35 à 45), premier autre monde à {premier:.1f} s")
    elif o.etape == "stills" and o.plan:
        print("✅", rendu.agrandir(o.episode, o.plan))
    elif o.etape == "stills":
        print("✅", rendu.planche(o.episode))
    else:
        print("✅", rendu.video(o.episode, son.mixer(o.episode)))


if __name__ == "__main__":
    main()
