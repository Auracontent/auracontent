"""Aperçu : les miniatures de tous les épisodes déposés, sur la branche seulement (rien sur YouTube ni Hugging Face)."""
import json, shutil, sys, time
from pathlib import Path
sys.path.insert(0, ".")
from auracontent.channels.frontieres import commons
from auracontent.channels.frontieres.frames import Renderer
from auracontent.channels.frontieres.timeline import load
out = Path("apercu"); out.mkdir(exist_ok=True); src = Path("apercu/src"); src.mkdir(exist_ok=True)
seul = Path("apercu/seulement.txt").read_text().split() if Path("apercu/seulement.txt").exists() else None
for pub in sorted(Path("episodes/frontieres").glob("**/publication.json")):
    ep = pub.parent
    if seul and ep.name not in seul:
        continue
    plan = json.loads((ep / "plan.json").read_text()); key = plan["miniature_image"]; tmp = Path("/tmp/ap") / ep.name
    (tmp / "voice").mkdir(parents=True, exist_ok=True); (tmp / "voice/timing.json").write_text(json.dumps({"duration": 3.0 * len(plan["lines"]), "lines": [{"t0": 3.0 * i, "t1": 3.0 * i + 2.8, "text": ln.get("text", "")} for i, ln in enumerate(plan["lines"])]}))
    light = {k: v for k, v in plan.items() if k not in ("films", "reconstitutions", "paroles", "shots", "images")}
    light["images"] = {k: plan["images"][k] for k in dict.fromkeys((key, plan.get("miniature_fond"))) if k in plan["images"]}
    light["lines"] = [{k: v for k, v in ln.items() if k != "parole"} for ln in plan["lines"]]
    light["shots"] = [{"from": 0, "to": "fin", "image": key, "keys": plan.get("miniature_keys") or [[0, 0.5, 0.45, 0.75]]}]
    (tmp / "plan.json").write_text(json.dumps(light, ensure_ascii=False))
    for essai in range(3):
        try:
            commons.fetch(tmp); Renderer(tmp, load(tmp)).cover(out / f"{ep.name}.jpg")
            for k in light["images"]:
                from PIL import Image
                im = Image.open(tmp / "img" / f"{k}.jpg").convert("RGB"); im.thumbnail((700, 700)); im.save(src / f"{ep.name}__{k}.jpg", quality=80)
            print("OK", ep.name); break
        except Exception as e:
            print("RATE", ep.name, repr(e)[:200]); time.sleep(20)
