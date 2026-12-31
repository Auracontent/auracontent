"""Image : la page `page/` dessine le film dans Chromium (Playwright), image par image, puis ffmpeg assemble."""
from __future__ import annotations

import json
import os
import subprocess
import threading
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

L, H, IPS = 1080, 1920, 24
PAGE = Path(__file__).parent / "page"


class _Fichiers(SimpleHTTPRequestHandler):
    """/ : la page du moteur ; /episode/ : le dossier de l'épisode."""

    def __init__(self, *a, episode: Path, **k):
        self.episode = episode
        super().__init__(*a, directory=str(PAGE), **k)

    def translate_path(self, path):
        p = path.split("?")[0]
        if p.startswith("/episode/"):
            cible = (self.episode / p[len("/episode/"):]).resolve()
            return str(cible) if cible.is_relative_to(self.episode) else str(self.episode / "interdit")
        return super().translate_path(path)

    def log_message(self, *a):
        pass


@contextmanager
def page_ouverte(episode: Path):
    from playwright.sync_api import sync_playwright

    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(_Fichiers, episode=episode.resolve()))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
            page = nav.new_page(viewport={"width": L, "height": H})
            erreurs: list[str] = []
            page.on("pageerror", lambda e: erreurs.append(str(e)))
            page.goto(f"http://127.0.0.1:{srv.server_address[1]}/index.html")
            try:
                page.wait_for_function("window.READY === true", timeout=30000)
            except Exception as e:
                raise RuntimeError("la page ne démarre pas : " + (" ; ".join(erreurs) or str(e))) from e
            yield page
            nav.close()
    finally:
        srv.shutdown()


def _temps(episode: Path) -> dict:
    return json.loads((episode / "voice" / "temps.json").read_text(encoding="utf-8"))


def planche(episode: Path) -> Path:
    """stills.jpg : chaque plan au tiers et vers la fin."""
    from io import BytesIO

    from PIL import Image

    ims = []
    with page_ouverte(episode) as page:
        for p in _temps(episode)["plans"]:
            for u in (.35, .85):
                page.evaluate("t => window.render(t)", p["t0"] + (p["t1"] - p["t0"]) * u)
                ims.append(Image.open(BytesIO(page.screenshot(type="jpeg", quality=88))).resize((270, 480)))
    col = 10
    out = Image.new("RGB", (col * 276, -(-len(ims) // col) * 486), "black")
    for i, im in enumerate(ims):
        out.paste(im, (i % col * 276, i // col * 486))
    out.save(episode / "stills.jpg", quality=86)
    return episode / "stills.jpg"


def agrandir(episode: Path, nom: str) -> Path:
    """build/plan_<nom>.jpg : un seul plan, quatre instants en grand, pour juger un dessin."""
    from io import BytesIO

    from PIL import Image

    p = next((p for p in _temps(episode)["plans"] if p["id"] == nom), None)
    if p is None:
        raise SystemExit(f"❌ plan inconnu : {nom}")
    out = Image.new("RGB", (4 * 546, 960), "black")
    with page_ouverte(episode) as page:
        for i, u in enumerate((.08, .35, .65, .95)):
            page.evaluate("t => window.render(t)", p["t0"] + (p["t1"] - p["t0"]) * u)
            out.paste(Image.open(BytesIO(page.screenshot(type="jpeg", quality=90))).resize((540, 960)), (i * 546, 0))
    (episode / "build").mkdir(exist_ok=True)
    out.save(episode / "build" / f"plan_{nom}.jpg", quality=88)
    return episode / "build" / f"plan_{nom}.jpg"


def _troncon(episode: Path, k: int, a: int, b: int) -> Path:
    sortie = episode / "build" / f"troncon_{k}.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(IPS), "-c:v", "mjpeg", "-i", "-",
                           "-vf", "scale=out_range=tv,format=yuv420p", "-color_range", "tv", "-c:v", "libx264", "-preset", "medium",
                           "-crf", "17", str(sortie)], stdin=subprocess.PIPE)
    with page_ouverte(episode) as page:
        for f in range(a, b):
            page.evaluate("t => window.render(t)", f / IPS)
            ff.stdin.write(page.screenshot(type="jpeg", quality=95))
    ff.stdin.close()
    if ff.wait():
        raise RuntimeError(f"ffmpeg a échoué sur le tronçon {k}")
    return sortie


def video(episode: Path, mix: Path) -> Path:
    if _temps(episode).get("essai"):
        raise SystemExit("❌ minutage d'essai : lancer « voice » avant « render »")
    n = round(_temps(episode)["duree"] * IPS); w = max(1, min(4, (os.cpu_count() or 2)))
    bornes = [round(i * n / w) for i in range(w + 1)]
    (episode / "out").mkdir(exist_ok=True)
    with ProcessPoolExecutor(w) as ex:
        parts = list(ex.map(partial(_troncon, episode), range(w), bornes[:-1], bornes[1:]))
    liste = episode / "build" / "liste.txt"
    liste.write_text("".join(f"file '{p.name}'\n" for p in parts))
    sortie = episode / "out" / f"{episode.name}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-i", str(liste), "-i", str(mix), "-map", "0:v", "-map", "1:a",
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", "-shortest", str(sortie)], check=True)
    return sortie
