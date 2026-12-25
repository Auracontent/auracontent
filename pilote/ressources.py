import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, ".")
from auracontent.channels.frontieres import commons, films, films_libres, voice
P = Path("pilote"); T = Path("/tmp/pil"); T.mkdir(exist_ok=True)
src = json.loads(Path("episodes/frontieres/longs/2026-12-23-lumumba-discours-30-juin/plan.json").read_text())
K = "lum_sign congopresse3 congopresse4 radio_lisanga lum_pl bx_a congopresse5 bx_b bx36 bx37 congopresse1 bx33 rt93 rt95 gouv1 parl1 lopo_view congopresse7 janssens anc_cc burnt smold refug14 refug17 refug22 congopresse6 tsh_rt un_glob lum_ny mob_press mob_ileo anc_jeep1 anc_sold lum_arrest2 mob_phone kasa_band".split()
STYLE = ("French history documentary narrator for a cultural television channel. Very deep, low, warm chest voice, close to the microphone. "
         "Slow and composed, sober, never theatrical, never advertising. Lets each sentence land. Falling intonation at the end of sentences.")
def voix():
    for nom in ("Charon", "Algieba"):
        try:
            plan = json.loads((P / "plan.json").read_text()); plan["voice"] = {"name": nom, "style": STYLE, "pause": 1.0}
            out = T / nom; out.mkdir(exist_ok=True); d = P / "voix" / nom; d.mkdir(parents=True, exist_ok=True)
            for i, x in enumerate(voice.generate_lines(plan, out)): voice._write(d / f"{i:02d}.wav", x)
            print("VOIX OK", nom, voice.generate_lines.model)
        except Exception as e: print("VOIX RATE", nom, repr(e)[:300])
def film():
    (P / "film").mkdir(exist_ok=True)
    for k in ("congo", "seized"):
        try:
            m = films_libres.info(src["films"][k]); print("FILM licence", k, m.get("license"), films.check(src["films"][k], m))
            f = T / f"{k}.mp4"; assert films._download_full(films.sources_for(m), f)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(f), "-an", "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", str(P / "film" / f"{k}.mp4")], check=True); print("FILM OK", k, films.probe(P / "film" / f"{k}.mp4"))
        except Exception as e: print("FILM RATE", k, repr(e)[:200])
def images():
    (P / "img").mkdir(exist_ok=True)
    for k in K:
        t = T / "im" / k; t.mkdir(parents=True, exist_ok=True)
        (t / "plan.json").write_text(json.dumps({"images": {k: src["images"][k]}, "lines": [], "shots": []}))
        try: commons.fetch(t); (P / "img" / f"{k}.jpg").write_bytes((t / "img" / f"{k}.jpg").read_bytes()); print("IMG OK", k)
        except (Exception, SystemExit) as e: print("IMG RATE", k, repr(e)[:160])
voix(); film(); images()
