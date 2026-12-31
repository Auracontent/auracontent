"""Short d'archives, de plan.json à la vidéo finale.

    uv run python -m auracontent.channels.mystery.cli <épisode> fetch     # archives Commons -> img/
    uv run python -m auracontent.channels.mystery.cli <épisode> voice     # voix Gemini dirigée -> voice/
    uv run python -m auracontent.channels.mystery.cli <épisode> stills    # planche de contrôle -> stills.jpg
    uv run python -m auracontent.channels.mystery.cli <épisode> render    # vidéo -> out/<slug>.mp4
    uv run python -m auracontent.channels.mystery.cli <épisode> all       # fetch + voice + stills + render
    uv run python -m auracontent.channels.mystery.cli <épisode> upload    # vidéo + légende -> Hugging Face (publisher)

<épisode> est un dossier contenant plan.json (voir docs/mystery.md et episodes/mystery/_exemple/).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image

from . import commons, depth, enquete, lint, score, voice
from .frames import Renderer
from .timeline import FPS, H, W, load


def dessinateur(episode: Path, tl) -> Renderer:
    """Le moteur d'images du plan : style habituel, ou "style": "enquete" (enquete.py)."""
    return (enquete.Enquete if tl.plan.get("style") == "enquete" else Renderer)(episode, tl)


def _render_part(args):
    episode, a, b, path = args
    tl = load(Path(episode)); r = dessinateur(Path(episode), tl)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                          "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for fi in range(a, min(b, tl.nframes)):
        p.stdin.write(r.frame(fi).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError(f"ffmpeg a échoué sur {path}")
    return path


def prepare_depth(r: Renderer) -> None:
    """Cartes de profondeur des archives qui ont du relief (1er plan, `fx.depth`), calculées une fois avant le rendu."""
    keys = sorted({s["image"] for s in r.shots if s.get("image") and r.depth_strength(s) > 0})
    depth.estimate([r.ep / "img" / f"{k}.jpg" for k in keys])
    ok = [k for k in keys if depth.path_for(r.ep / "img" / f"{k}.jpg").exists()]
    print(f"   relief : {len(ok)}/{len(keys)} archive(s) avec carte de profondeur ({', '.join(ok) or 'aucune'})")


TICS_SINCE = "2026-12-12"   # les épisodes plus anciens (rendus à nouveau) ne sont pas contrôlés sur les tics


def _history(ep: Path) -> list[dict] | None:
    """Plans des épisodes précédents (dossiers datés avant celui-ci), pour repérer les tics d'écriture."""
    essai = ep.parent.name == "essais"               # essai : comparé à tous les épisodes de la chaîne
    if not essai and (not re.match(r"\d{4}-\d{2}-\d{2}-", ep.name) or ep.name[:10] < TICS_SINCE):
        return None
    root = ep.parent.parent if essai else ep.parent
    out = []
    for d in sorted(root.glob("[0-9][0-9][0-9][0-9]-*/")):
        if (d / "PROBLEME.md").exists():             # essai arrêté, jamais publié : ni tic, ni département fait, ni promesse
            continue
        if (essai or d.name < ep.name) and (d / "plan.json").exists():
            try:
                out.append(json.loads((d / "plan.json").read_text()))
            except (OSError, ValueError):
                pass
    return out


def check_plan(r: Renderer) -> None:
    """Règles éditoriales (lint.py) : les avertissements s'affichent, les erreurs bloquent la planche."""
    errors, warnings = lint.check(r.plan, r.shots, _history(r.ep), r.ep.name[:10])
    for w in warnings:
        print(f"   ⚠️ {w}")
    if errors:
        raise SystemExit("plan.json ne respecte pas les règles de la chaîne (docs/mystery.md) :\n"
                         + "\n".join(f"   ❌ {e}" for e in errors)
                         + "\nCorrige plan.json et relance stills (exception justifiée : \"lint_ok\": {\"<règle>\": \"raison\"}).")


def stills(episode: Path) -> Path:
    tl = load(episode); r = dessinateur(episode, tl)
    check_plan(r)
    prepare_depth(r)
    if isinstance(r, enquete.Enquete):       # presque la fin de chaque plan : tout ce qui apparaît est là
        return _planche(episode, r, [s["t0"] + (min(s["t1"], tl.vo_end + .2) - s["t0"]) * k for s in r.shots for k in (.45, .93)] + [tl.dur - .3])
    ts = [1.5] + [(s["t0"] + min(s["t1"], tl.dur)) / 2 for s in r.shots] + [x[1] + 0.3 for x in r.stamps] + [tl.dur - 1]
    return _planche(episode, r, sorted(min(tl.dur - 0.05, x) for x in ts))


def _planche(episode: Path, r: Renderer, ts: list[float]) -> Path:
    ims = [Image.fromarray(r.frame(int(t * FPS))).resize((270, 480)) for t in ts]
    sheet = Image.new("RGB", (270 * 8, 480 * ((len(ims) + 7) // 8)))
    for i, im in enumerate(ims):
        sheet.paste(im, ((i % 8) * 270, (i // 8) * 480))
    out = episode / "stills.jpg"; sheet.save(out, quality=82)
    (episode / "stills_times.json").write_text(json.dumps([round(t, 2) for t in ts]))
    print(f"   planche : {out} ({len(ims)} images, temps dans stills_times.json)")
    return out


def render(episode: Path, workers: int | None = None) -> Path:
    tl = load(episode); r = dessinateur(episode, tl)
    prepare_depth(r)          # déjà faites par `stills` en général : seules les cartes manquantes sont calculées
    work = episode / "build"; work.mkdir(exist_ok=True)
    mix = score.build(episode, tl, [s["t0"] for s in r.shots], [x[1] for x in r.stamps],
                      enquete.musique(tl, r.shots, r.sons, score.SR) if isinstance(r, enquete.Enquete) else None)
    workers = workers or max(1, min(4, (os.cpu_count() or 2)))
    n = tl.nframes; q = (n + workers - 1) // workers
    jobs = [(str(episode), i * q, (i + 1) * q, str(work / f"part{i}.mp4")) for i in range(workers)]
    with ProcessPoolExecutor(workers) as ex:
        parts = list(ex.map(_render_part, jobs))
    (work / "parts.txt").write_text("".join(f"file '{Path(p).name}'\n" for p in parts))
    slug = re.sub(r"[^\w-]+", "-", tl.plan.get("slug") or episode.name).strip("-")
    out = episode / "out"; out.mkdir(exist_ok=True); final = out / f"{slug}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(work / "parts.txt"), "-i", str(mix),
                    "-map", "0:v", "-map", "1:a", "-af", "apad", "-t", f"{n / FPS:.3f}", "-c:v", "libx264", "-preset", "slow",
                    "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(final)],
                   check=True)
    frames = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v", "-show_entries",
                             "stream=nb_read_packets", "-of", "csv=p=0", str(final)], capture_output=True, text=True).stdout.strip()
    if not frames.isdigit() or abs(int(frames) - n) > 2:
        raise RuntimeError(f"vidéo incomplète : {frames} images sur {n}")
    for p in parts:
        Path(p).unlink(missing_ok=True)
    print(f"   vidéo : {final} ({tl.dur:.1f} s, {frames} images)")
    return final


def upload(episode: Path, channel: str) -> str:
    from auracontent.channels.config import load_channel_config
    from auracontent.services.publishing.caption import apply_hashtag_rules
    from auracontent.services.publishing.hf_storage import upload_video

    plan = json.loads((episode / "plan.json").read_text(encoding="utf-8"))
    videos = sorted((episode / "out").glob("*.mp4"))
    if not videos:
        raise RuntimeError("aucune vidéo dans out/ : lancer render d'abord")
    cfg = load_channel_config(channel).get("publish", {})
    caption = plan.get("caption") or f"{plan.get('title', '')} {cfg.get('fallback_hashtags', '')}".strip()
    caption = apply_hashtag_rules(caption, cfg.get("brand_hashtag"), cfg.get("banned_hashtags", ()))
    title = plan.get("title") or episode.name
    # titre complet (22/12/2026 : sans lui, YouTube recevait le nom de fichier, coupé à 50 caractères et sans
    # ponctuation : « Le maréchal Ney a été fusillé et il serait mort e ») et miniature (l'accroche, posée sur YouTube
    # une fois la vidéo traitée : youtube_thumbs.py)
    return upload_video(str(videos[-1]), title, cfg["hf_repo"], cfg.get("hf_folder", channel), caption, title=title,
                        cover=str(make_cover(videos[-1], episode)), comment=plan.get("commentaire"))


COVER_AT = 1.2   # s : le carton d'accroche est entier (plein dès 0,15 s, jusqu'à hook_seconds, 3,6 s par défaut)


def make_cover(video: Path, episode: Path | None = None) -> Path:
    """Miniature des Shorts (23/12/2026) : portrait en buste + phrase-choc (miniature.py, champ "miniature" du plan) ;
    sinon l'image à 1,2 s (le sujet et la question de l'accroche). JPEG 1080 x 1920 de moins de 2 Mo (YouTube)."""
    out = video.parent / "cover.jpg"
    if episode is not None:
        from . import miniature
        try:
            if miniature.build(episode, out):
                return out
        except (OSError, ValueError) as e:
            print(f"   miniature composée impossible ({e}) : image de la vidéo à {COVER_AT} s")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(COVER_AT), "-i", str(video), "-frames:v", "1",
                    "-q:v", "3", str(out)], check=True)
    return out


AFFICHE_DEPUIS = "20261224"   # vidéos déposées à partir de ce jour : miniature déjà en affiche (miniature.py)


def rattraper_miniatures(root: Path, channel: str = "mystery", max_n: int = 6, budget_s: float = 600.0) -> int:
    """Anciens Shorts (déposés avant le 24/12/2026, miniature = image de la vidéo à 1,2 s) : leur affiche est faite une
    fois (portrait + phrase-choc ; sans champ "miniature" : l'accroche sur l'image du premier plan), déposée à la place
    de l'ancienne sur Hugging Face, et son `.miniature` retiré pour que publisher.yml la pose sur YouTube. L'épisode
    est retrouvé par son titre (nom du fichier vidéo). Seule l'image de l'affiche est retéléchargée. Marqueur :
    `<vidéo>.affiche`. Au plus `max_n` vidéos et `budget_s` secondes par passage."""
    import os
    import shutil
    import tempfile
    import time
    from huggingface_hub import HfApi
    from auracontent.channels.config import load_channel_config
    from auracontent.services.publishing.hf_storage import _upload_with_retry
    from . import miniature
    cfg = load_channel_config(channel).get("publish", {})
    repo, folder = cfg["hf_repo"], cfg.get("hf_folder", channel)
    api = HfApi(token=os.getenv("HF_TOKEN"))
    files = set(api.list_repo_files(repo_id=repo, repo_type="dataset"))
    by_name = {}
    for f in files:
        if f.startswith(folder + "/") and f.endswith(".mp4"):
            stem = f.rsplit("/", 1)[-1].removesuffix(".mp4")
            by_name.setdefault(stem.split("_", 2)[-1], []).append(f)
    done, t0 = 0, time.monotonic()
    for ep in sorted((p for p in root.iterdir() if (p / "plan.json").exists() and p.name[:4].isdigit()), reverse=True):
        if time.monotonic() - t0 > budget_s:
            print(f"   ⏸️ temps écoulé ({budget_s / 60:.0f} min) : la suite au prochain passage"); break
        plan = json.loads((ep / "plan.json").read_text(encoding="utf-8"))
        title = plan.get("title") or ep.name
        safe = "".join(c if c.isalnum() else "_" for c in title)[:50] or "video"
        for hf in sorted(by_name.get(safe, [])):
            if hf.rsplit("/", 1)[-1][:8] >= AFFICHE_DEPUIS or hf.removesuffix(".mp4") + ".affiche" in files:
                continue
            _, key, _ = miniature.spec(plan)
            if not key or key not in (plan.get("images") or {}):
                print(f"   ⏭️ {ep.name} : pas d'image pour l'affiche"); continue
            with tempfile.TemporaryDirectory() as td:
                tmp = Path(td) / ep.name; tmp.mkdir()
                light = dict(plan, images={key: plan["images"][key]})
                (tmp / "plan.json").write_text(json.dumps(light, ensure_ascii=False), encoding="utf-8")
                try:
                    commons.fetch(tmp)
                    cover = miniature.build(tmp)
                    if not cover:
                        raise RuntimeError("image introuvable")
                    jpg = hf.removesuffix(".mp4") + ".jpg"
                    _upload_with_retry(api, str(cover), jpg, repo, f"Affiche: {ep.name}")
                    _upload_with_retry(api, AFFICHE_DEPUIS.encode(), hf.removesuffix(".mp4") + ".affiche", repo,
                                       f"Affiche faite: {ep.name}")
                    mark = hf.removesuffix(".mp4") + ".miniature"
                    if mark in files:          # ancienne miniature déjà posée : publisher.yml posera l'affiche
                        api.delete_file(mark, repo_id=repo, repo_type="dataset", commit_message=f"Repose: {ep.name}")
                    print(f"   🖼️ {ep.name} : affiche déposée ({jpg})"); done += 1
                except Exception as e:   # noqa: BLE001 : un épisode raté n'empêche pas les autres
                    print(f"   ⚠️ {ep.name} : affiche impossible ({type(e).__name__}: {str(e)[:120]})")
            if done >= max_n:
                return done
    return done


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("episode", type=Path)
    ap.add_argument("step", choices=["fetch", "voice", "stills", "render", "all", "upload", "miniatures"])
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--channel", default="mystery", help="chaîne dont la section publish sert à l'upload")
    a = ap.parse_args(argv)
    ep = a.episode.resolve()
    if a.step == "miniatures":            # cli episodes/mystery miniatures : rattrapage des affiches (publisher.yml)
        print(f"   {rattraper_miniatures(ep, a.channel)} affiche(s) déposée(s)"); return 0
    if not (ep / "plan.json").exists():
        print(f"plan.json introuvable dans {ep}", file=sys.stderr); return 2
    steps = ["fetch", "voice", "stills", "render"] if a.step == "all" else [a.step]
    for s in steps:
        print(f"▶ {s}")
        if s == "fetch":
            commons.fetch(ep)
        elif s == "voice":
            plan = json.loads((ep / "plan.json").read_text(encoding="utf-8"))
            errs = lint.text_errors(plan, _history(ep), ep.name[:10])
            errs += enquete.verifier(plan) if plan.get("style") == "enquete" else []
            if errs:                                # avant Gemini : une voix refusée ensuite gâche le quota du jour
                raise SystemExit("texte refusé avant la voix (docs/mystery.md) :\n" + "\n".join(f"   ❌ {e}" for e in errs)
                                 + "\nCorrige les phrases de plan.json et relance voice.")
            voice.build(ep)
        elif s == "stills":
            stills(ep)
        elif s == "upload":
            upload(ep, a.channel)
        else:
            render(ep, a.workers)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
