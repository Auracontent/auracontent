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
    n = len([c for c in t if c.isalnum()])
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
    ref = tmp_path / "ref.wav"
    voice._write(ref, speech(10))
    monkeypatch.setattr(cbx, "reference", lambda cfg, out, make: ref)

    def mode(m):
        (ep / "voice" / "mode.txt").write_text(m)
        return ep
    return mode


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
    assert cfg["moteur"] == "chatterbox" and cfg["secours"] == "gemini" and cfg["prises"] == 3
    assert cbx.settings({"voice": {"engine": "gemini"}})["moteur"] == "gemini"


def test_chatterbox_propre_garde(fake, monkeypatch):
    ep = fake("propre")
    monkeypatch.setattr(voice, "generate_lines", lambda plan, out: pytest.fail("Gemini ne doit pas servir"))
    timing = voice.build(ep)
    rep = json.loads((ep / "voice" / "moteur.json").read_text())
    assert rep["moteur"] == "chatterbox" and len(timing["lines"]) == 3 and len(rep["phrases_gardees"]) == 3
    assert all(len(v) == 2 for v in rep["phrases"].values())          # 2 prises par phrase, 1 seul tour
    with wave.open(str(ep / "voice" / "voice.wav")) as w:
        assert w.getframerate() == SR and w.getnframes() > SR * 5


@pytest.mark.parametrize("mode", ["babil", "silence"])
def test_mauvaise_voix_passe_en_gemini(fake, monkeypatch, mode):
    ep = fake(mode)
    called = []

    def gemini(plan, out):
        called.append(1)
        return [speech(cbx.spoken_chars(ln["text"]) / 14) for ln in plan["lines"]]
    monkeypatch.setattr(voice, "generate_lines", gemini)
    voice.build(ep)
    rep = json.loads((ep / "voice" / "moteur.json").read_text())
    assert called and rep["moteur"] == "gemini" and rep["voix"] == "Orus"
    assert "sans prise propre" in rep["raison"] and rep["chatterbox"]["refus"]   # 3 tours tentés, refus détaillés
    assert len(next(iter(rep["chatterbox"]["phrases"].values()))) == 3 * 2


def test_sans_chatterbox_installe_gemini(fake, monkeypatch):
    ep = fake("propre")
    monkeypatch.delenv("CHATTERBOX_PYTHON")
    monkeypatch.setattr(voice, "generate_lines", lambda plan, out: [speech(2) for _ in plan["lines"]])
    voice.build(ep)
    rep = json.loads((ep / "voice" / "moteur.json").read_text())
    assert rep["moteur"] == "gemini" and "pas installé" in rep["raison"]
