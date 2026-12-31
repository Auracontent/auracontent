"""python -m auracontent.channels.odette.cli episodes/odette/<épisode> check | voice | stills | render"""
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


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("episode", type=Path)
    a.add_argument("etape", choices=["check", "voice", "stills", "render"])
    o = a.parse_args()
    if err := verifier(o.episode):
        raise SystemExit("❌ " + "\n❌ ".join(err))
    if o.etape == "check":
        print("✅ plan bon")
    elif o.etape == "voice":
        voice.build(o.episode)
    elif o.etape == "stills":
        print("✅", rendu.planche(o.episode))
    else:
        print("✅", rendu.video(o.episode, son.mixer(o.episode)))


if __name__ == "__main__":
    main()
