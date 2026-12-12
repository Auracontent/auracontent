"""Voix Chatterbox Multilingual (Resemble AI, licence MIT, https://github.com/resemble-ai/chatterbox), phrase par phrase.

Ce script tourne dans SON environnement Python (Chatterbox impose torch 2.6, le moteur utilise torch 2.8 pour
WhisperX) : il n'importe rien du dépôt. Le moteur (voice.py) l'appelle avec l'interpréteur de cet environnement :

    $CHATTERBOX_PYTHON auracontent/channels/frontieres/chatterbox_tts.py job.json

job.json : {"texts": [...], "out_dir": "...", "language": "fr", "reference": "ref.wav" | null,
            "exaggeration": 0.4, "cfg_weight": 0.35, "temperature": 0.7, "seed": 7}
Écrit out_dir/00.wav, 01.wav... (24 kHz mono), une phrase par fichier. Le modèle (~500 Mo) se télécharge depuis
Hugging Face au premier lancement. Chatterbox ajoute à chaque fichier un filigrane audio inaudible (Perth).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path


def main(job_path: str) -> None:
    import perth
    import torch
    import torchaudio as ta
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS

    if perth.PerthImplicitWatermarker is None:   # import raté en silence (pkg_resources absent : setuptools >= 81)
        raise SystemExit("filigrane audio Perth indisponible : installer setuptools<81 dans l'environnement Chatterbox")

    job = json.loads(Path(job_path).read_text(encoding="utf-8"))
    out = Path(job["out_dir"])
    out.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(max(1, torch.get_num_threads()))
    t0 = time.time()
    model = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    ref = job.get("reference")
    if ref:
        model.prepare_conditionals(ref, exaggeration=float(job.get("exaggeration", 0.4)))
    print(f"   chatterbox prêt en {time.time() - t0:.0f} s (référence : {ref or 'voix intégrée'})", flush=True)
    for i, text in enumerate(job["texts"]):
        torch.manual_seed(int(job.get("seed", 7)) + i)
        t = time.time()
        wav = model.generate(text, language_id=job.get("language", "fr"),
                             exaggeration=float(job.get("exaggeration", 0.4)),
                             cfg_weight=float(job.get("cfg_weight", 0.35)),
                             temperature=float(job.get("temperature", 0.7)))
        ta.save(str(out / f"{i:02d}.wav"), wav, model.sr)
        print(f"   phrase {i + 1}/{len(job['texts'])} : {wav.shape[-1] / model.sr:.1f} s audio en {time.time() - t:.0f} s",
              flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
