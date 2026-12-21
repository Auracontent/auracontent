"""Gemini 3.8 lit son champ `text` mot pour mot : consignes dites à voix haute (Kouroukan Fouga, 21/12)."""
import base64
import io
import json
import wave
from pathlib import Path

import numpy as np
import pytest

from auracontent.channels.frontieres import align, voice
from auracontent.services.audios import audio

ROOT = Path(__file__).resolve().parents[2]
PCM = (np.sin(np.arange(24000) / 10) * 3000).astype(np.int16).tobytes()
PLAN = {"voice": {"name": "Orus", "style": "Sober."},
        "lines": [{"text": "Une charte."}, {"text": "Un doute.", "direction": "Slower."}]}
TEXTS = ["Une charte.", "Un doute."]


def _wav(pcm):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
    return b.getvalue()


class Resp:
    def __init__(self, status, data=b""):
        self.status_code, self.text = status, ""
        self._d = {"candidates": [{"content": {"parts": [{"inlineData": {"data": base64.b64encode(data).decode()}}]}}]}

    def json(self):
        return self._d


def _send(monkeypatch, tmp_path, models, answers):
    sent = []
    monkeypatch.setattr(audio.requests, "post", lambda url, json, **k: (sent.append((url, json)), answers.pop(0))[1])
    monkeypatch.setattr(audio.time, "sleep", lambda s: None)
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    eng = audio.AudioEngine({"engines": ["gemini"], "gemini": {}, "gemini_models": models}, output_dir=str(tmp_path))
    prompt, speech = voice.prompt_for(PLAN, TEXTS)
    eng._gemini_request(prompt, speech, tmp_path / "a.wav", script=voice.script_for(PLAN, TEXTS))
    return prompt, [p["contents"][0]["parts"][0] for _, p in sent]


def test_3_8_ne_recoit_que_la_narration(monkeypatch, tmp_path):
    _, (part,) = _send(monkeypatch, tmp_path, ["gemini-3.8-flash-tts"], [Resp(200, _wav(PCM))])
    assert part["text"] == "Une charte.\nUn doute."
    style = part["speechMetadata"]["style"]
    assert "Sober." in style and "Line 2: Slower." in style and "charte" not in style
    with wave.open(str(tmp_path / "a.wav")) as w:                    # en-tête WAV de Gemini jamais lu comme du son
        assert w.readframes(w.getnframes()) == PCM


def test_repli_sur_un_ancien_modele_garde_la_consigne_dans_le_texte(monkeypatch, tmp_path):
    prompt, parts = _send(monkeypatch, tmp_path, ["gemini-3.8-flash-tts", "gemini-2.5-flash-preview-tts"],
                          [Resp(404), Resp(200, PCM)])
    assert "speechMetadata" in parts[0] and parts[1] == {"text": prompt}


@pytest.mark.parametrize("model,expected", [("gemini-3.8-flash-tts", True), ("gemini-4.0-flash-tts", True),
                                            ("gemini-3.1-flash-tts-preview", False), ("gemini-2.5-flash-preview-tts", False)])
def test_modeles_mot_pour_mot(model, expected):
    assert audio.verbatim_model(model) is expected


def test_format_long_sans_chuchotement_et_essai_minimal():
    plan = {"format": "long", "voice": {"style": "Almost a whisper.", "rythme": "vivant"}, "lines": PLAN["lines"]}
    s = voice.script_for(plan, TEXTS)["style"]
    assert "whisper" not in s.lower() and voice.RYTHME_VIVANT in s
    plain = voice.script_for(plan, TEXTS, plain=True)
    assert "Slower" not in plain["style"] and plain["text"] == "\n".join(TEXTS)


@pytest.mark.parametrize("total", [102.0, 124.0, 126.0])
def test_prises_kouroukan_fouga_refusees(total):
    plan = json.loads((ROOT / "episodes/frontieres/2026-12-21-charte-kouroukan-fouga/plan.json").read_text(encoding="utf-8"))
    texts = [ln.get("say") or ln["text"] for ln in plan["lines"]]
    silences = [(10.0 * i, 10.0 * i + 1) for i in range(1, 10)]
    assert voice.extra_speech(total, texts, silences)
    assert voice.extra_speech(45.0, texts, silences[:4]) is None


def test_prises_publiees_acceptees():
    files = list((ROOT / "episodes/frontieres").glob("**/voice/timing.json"))
    assert files
    for f in files:
        lines = json.loads(f.read_text(encoding="utf-8"))["lines"]
        spoken = sum(ln["t1"] - ln["t0"] for ln in lines)
        assert voice.extra_speech(spoken, [ln["text"] for ln in lines], []) is None, f


def _data(name):
    return json.loads((ROOT / "tests/frontieres/data" / name).read_text(encoding="utf-8"))


def _texts(ep):
    plan = json.loads((ROOT / "episodes/frontieres" / ep / "plan.json").read_text(encoding="utf-8"))
    return [align.clean_for_alignment(ln.get("say") or ln["text"]) for ln in plan["lines"]]


def test_derniere_phrase_tassee_par_l_alignement_acceptee():
    """Vraie prise du 21/12 : dernier mot « à » 56,6 s, son jusqu'à ~59 s, mais la phrase entière a un débit normal."""
    words, texts = _data("kouroukan_words.json"), _texts("2026-12-21-charte-kouroukan-fouga")
    assert align.edge_problems(words, texts, 59.1, []) == []
    assert align.edge_problems(words, texts, 75.0, []) == ["18.4 s de paroles après le texte"]


def test_bloc_soundiata_avec_consignes_refuse():
    words, texts = _data("soundiata_bloc1_words.json"), _texts("longs/2026-12-20-soundiata-trois-morts")
    assert align.edge_problems(words, texts, 193.3, []) == ["25.0 s de paroles avant le texte"]
    assert align.edge_problems(words, texts, 193.3, [(0.0, 24.9)]) == []      # du silence, pas des paroles


@pytest.mark.parametrize("n,said", [
    ("0", "zéro"), ("21", "vingtetun"), ("44", "quarantequatre"), ("71", "soixanteetonze"), ("80", "quatrevingts"),
    ("81", "quatrevingtun"), ("99", "quatrevingtdixneuf"), ("1236", "milledeuxcenttrentesix"),
    ("1998", "milleneufcentquatrevingtdixhuit"), ("15 000", "quinzemille"), ("2 000 000", "deuxmillion")])
def test_nombres_en_un_mot(n, said):
    assert align.spell_numbers(f"En {n}, oui.") == f"En {said}, oui."


def test_bloc_lu_avant_la_correction_est_relu(monkeypatch, tmp_path):
    calls = []

    def fake(self, prompt, speech, path, script=None):
        calls.append(script); self.last_model = "gemini-3.8-flash-tts"; path.write_bytes(b"")

    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setattr(audio.AudioEngine, "_gemini_request", fake)
    monkeypatch.setattr(audio, "audio_duration", lambda p: 2.0)
    monkeypatch.setattr(voice, "split_take", lambda *a: [1.0])
    monkeypatch.setattr(voice, "_read", lambda p: np.zeros(48000, np.float32))
    cache = tmp_path / "blocs"; cache.mkdir()
    for i in range(2):
        voice._write(cache / f"00_{i:03d}.wav", np.zeros(24000, np.float32))
    (cache / "00.txt").write_text("\n".join(TEXTS), encoding="utf-8")       # ancien format : consignes dans le son
    voice.generate_lines(PLAN, tmp_path)
    assert len(calls) == 1
    voice.generate_lines(PLAN, tmp_path)                                      # nouveau format : gardé
    assert len(calls) == 1
