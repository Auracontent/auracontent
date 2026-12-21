"""Voix Chatterbox contrôlée, Gemini (Orus) en secours : sans le modèle, avec un faux Chatterbox."""
import json
import sys
import wave
from pathlib import Path

import numpy as np
import pytest

from auracontent.channels.frontieres import voice
from auracontent.channels.frontieres import voix_chatterbox as cbx

SR = cbx.SR
FAKE = '''
import json, sys, wave
import numpy as np
from pathlib import Path
job = json.loads(Path(sys.argv[1]).read_text())
mode = Path(job["out_dir"]).parents[1].joinpath("mode.txt").read_text().strip()
out = Path(job["out_dir"]); out.mkdir(parents=True, exist_ok=True)
for i, t in enumerate(job["texts"]):
    n = len([c for c in t if c.isalpha()]) + 6 * len([c for c in t if c.isdigit()])   # un chiffre dit ~6 lettres
    d = n / 14.0 * (3.0 if mode == "babil" else 1.0)
    tt = np.arange(int(d * 24000)) / 24000
    rng = np.random.default_rng(job["seed"] + i)
    x = rng.normal(0, 0.2, len(tt)) * (0.35 + 0.65 * np.abs(np.sin(2 * np.pi * 2.2 * tt)))
    if mode == "silence":
        m = len(x) // 2; x[m:m + 24000] = 0
    x = np.concatenate([np.zeros(2400), x, np.zeros(2400)])
    with wave.open(str(out / f"{i:02d}.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
'''

PLAN = {"voice": {"name": "Orus"}, "lines": [
    {"text": "Un roi mi-homme, mi-requin est resté cent vingt-neuf ans à Paris."},
    {"text": "En 1892, une colonne française entre dans Abomey."},
    {"text": "Le roi met le feu à son propre palais."}]}


def speech(seconds, gap=0.0, clip=False):
    t = np.arange(int(seconds * SR)) / SR
    x = np.random.default_rng(1).normal(0, 0.2, len(t)) * (0.35 + 0.65 * np.abs(np.sin(2 * np.pi * 2.2 * t)))
    if gap:
        m = len(x) // 2; x[m:m + int(gap * SR)] = 0
    if clip:
        x = x * 20
    return np.clip(x, -1, 1).astype(np.float32)


@pytest.fixture
def fake(tmp_path, monkeypatch):
    script = tmp_path / "fake_chatterbox.py"
    script.write_text(FAKE)
    monkeypatch.setattr(cbx, "SCRIPT", script)
    monkeypatch.setenv("CHATTERBOX_PYTHON", sys.executable)
    monkeypatch.setattr(cbx, "alignment_check", lambda wav, text, cfg: ([], None, None))   # pas de WhisperX ici
    ep = tmp_path / "ep"; (ep / "voice").mkdir(parents=True)
    (ep / "plan.json").write_text(json.dumps(PLAN), encoding="utf-8")
    assets = tmp_path / "assets"
    monkeypatch.setattr("config.settings.ASSETS_DIR", assets)
    ref = assets / "frontieres" / "voix" / "orus_reference.wav"
    ref.parent.mkdir(parents=True)
    voice._write(ref, speech(10))

    def mode(m, gemini_ok=False, with_ref=True):
        (ep / "voice" / "mode.txt").write_text(m)
        if not with_ref:
            ref.unlink(missing_ok=True)

        def gemini(plan, out):
            if not gemini_ok:
                raise RuntimeError("Gemini gemini-3.8-flash-tts HTTP 429: quota du jour")
            voice.generate_lines.model = "gemini-3.8-flash-tts"
            return [speech(cbx.spoken_chars(ln["text"]) / 14) for ln in plan["lines"]]
        monkeypatch.setattr(voice, "generate_lines", gemini)
        return ep
    return mode


def report(ep):
    return json.loads((ep / "voice" / "moteur.json").read_text())


def test_controle_acoustique():
    cfg = cbx.DEFAULTS
    text = "En 1892, une colonne française entre dans Abomey."
    n = cbx.spoken_chars(text)
    assert cbx.acoustic_problems(speech(n / 14), text, cfg) == []
    assert any("babillage" in p for p in cbx.acoustic_problems(speech(n / 4), text, cfg))
    assert any("coupée" in p for p in cbx.acoustic_problems(speech(n / 40), text, cfg))
    assert any("silence" in p for p in cbx.acoustic_problems(speech(n / 14 + 1.2, gap=1.2), text, cfg))
    assert "saturation" in cbx.acoustic_problems(speech(n / 14, clip=True), text, cfg)


def test_reglages_chaine_puis_plan():
    cfg = cbx.settings({"voice": {"chatterbox": {"prises": 3}}})
    assert cfg["moteur"] == "gemini" and cfg["secours"] == "chatterbox" and cfg["prises"] == 3
    assert cbx.settings({"voice": {"engine": "chatterbox"}})["moteur"] == "chatterbox"


def test_gemini_principal(fake):
    ep = fake("babil", gemini_ok=True)                  # Chatterbox ne doit même pas servir
    timing = voice.build(ep)
    rep = report(ep)
    assert rep["moteur"] == "gemini" and rep["voix"] == "Orus" and rep["modele"] == "gemini-3.8-flash-tts"
    assert len(timing["lines"]) == 3 and not (ep / "voice" / "chatterbox").exists()


def test_reference_du_secours_gardee_apres_gemini(fake):
    ep = fake("propre", gemini_ok=True, with_ref=False)
    voice.build(ep)
    from config import settings
    ref = settings.ASSETS_DIR / "frontieres" / "voix" / "orus_reference.wav"
    with wave.open(str(ref)) as w:
        assert 5 <= w.getnframes() / w.getframerate() <= 13


def test_gemini_en_panne_chatterbox_propre(fake):
    ep = fake("propre")
    timing = voice.build(ep)
    rep = report(ep)
    assert rep["moteur"] == "chatterbox" and "quota" in rep["echecs_avant"][0]
    assert len(rep["phrases_gardees"]) == 3 and all(len(v) == 2 for v in rep["phrases"].values())
    with wave.open(str(ep / "voice" / "voice.wav")) as w:
        assert w.getframerate() == SR and w.getnframes() / SR == pytest.approx(timing["duration"], abs=0.05)


@pytest.mark.parametrize("mode", ["babil", "silence"])
def test_secours_mauvais_arret(fake, mode):
    ep = fake(mode)
    with pytest.raises(RuntimeError, match="aucune voix propre"):
        voice.build(ep)
    refus = json.loads((ep / "voice" / "moteur.json").read_text())["refus"]
    assert refus                                         # 3 tours tentés, raisons écrites


def test_secours_sans_voix_a_cloner(fake):
    ep = fake("propre", with_ref=False)
    with pytest.raises(RuntimeError, match="pas de voix à cloner"):
        voice.build(ep)


def test_silence_de_piece():
    y = voice.polish(np.concatenate([speech(1.0), np.zeros(SR, np.float32)]))
    quiet = y[int(1.3 * SR):]
    db = 20 * np.log10(np.sqrt(np.mean(quiet ** 2)))
    assert -70 < db < -55                                # jamais de silence numérique, jamais audible


def test_consigne_continue():
    prompt, speech_cfg = voice.prompt_for({"voice": {"name": "Orus", "style": "Grave."},
                                           "lines": [{"text": "Une."}, {"text": "Deux.", "direction": "slower"}]},
                                          ["Une.", "Deux."])
    assert "AUDIO PROFILE" in prompt and "DIRECTOR'S NOTES" in prompt and "Grave." in prompt
    assert prompt.endswith("TRANSCRIPT:\nUne.\nDeux.") and "1." not in prompt.split("TRANSCRIPT:")[1]
    assert speech_cfg["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"] == "Orus"


def test_ponctuation_pas_un_mot_inaudible(monkeypatch, tmp_path):
    """Essai long du 13/12 : « mot(s) inaudible(s) : . » refusait une phrase propre."""
    from auracontent.channels.frontieres import align
    monkeypatch.setattr(align, "align_words", lambda wav, texts: [
        {"word": "Le", "score": 0.9, "end": 0.3}, {"word": "roi", "score": 0.8, "end": 0.7},
        {"word": ".", "score": 0.01, "end": 0.8}])
    probs, mean, last = cbx.alignment_check(tmp_path / "x.wav", "Le roi.", cbx.DEFAULTS)
    assert probs == [] and mean > 0.8 and last == 0.7
