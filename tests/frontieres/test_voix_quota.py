"""Voix Gemini : réponse sans audio réessayée, épisode long lu par un seul modèle, blocs gardés après un quota épuisé."""
import base64
import json

import numpy as np
import pytest

from auracontent.channels.frontieres import voice
from auracontent.services.audios import audio


class Resp:
    def __init__(self, status, data=None, text=""):
        self.status_code, self._d, self.text = status, data, text

    def json(self):
        return self._d


def _audio():
    pcm = (np.sin(np.arange(24000) / 10) * 3000).astype(np.int16).tobytes()
    return {"candidates": [{"content": {"parts": [{"inlineData": {"data": base64.b64encode(pcm).decode()}}]}}]}


def test_reponse_sans_audio_reessayee(tmp_path, monkeypatch):
    answers = [Resp(200, {"candidates": [{"finishReason": "OTHER"}]}), Resp(200, _audio())]
    monkeypatch.setattr(audio.requests, "post", lambda *a, **k: answers.pop(0))
    monkeypatch.setattr(audio.time, "sleep", lambda s: None)
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    eng = audio.AudioEngine({"engines": ["gemini"], "gemini": {}, "gemini_models": ["m1"]}, output_dir=str(tmp_path))
    eng._gemini_request("p", {}, tmp_path / "a.wav")              # avant : KeyError 'content'
    assert (tmp_path / "a.wav").exists() and eng.last_model == "m1"


def test_episode_long_un_seul_modele_et_blocs_gardes(tmp_path, monkeypatch):
    monkeypatch.setattr(voice, "BLOCK_WORDS", 380); monkeypatch.setattr(voice, "BLOCK_LINES", 28)
    plan = {"format": "long", "voice": {"name": "Orus"},
            "lines": [{"text": " ".join(["mot"] * 30) + " fin.", **({"repere": "x"} if i % 10 == 0 else {})}
                      for i in range(40)]}
    out = tmp_path / "voice"; out.mkdir()
    calls = []

    def fake_request(self, prompt, speech, path, script=None):
        calls.append(list(self.gemini_models))
        if len(calls) == 3:
            raise RuntimeError("Gemini m1 HTTP 429: quota PerDay")
        self.last_model = self.gemini_models[0]
        path.write_bytes(b"")

    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setattr(audio.AudioEngine, "_gemini_request", fake_request)
    monkeypatch.setattr(voice, "split_take", lambda eng, full, total, texts, out: [60.0 * (i + 1) / len(texts) for i in range(len(texts) - 1)])
    monkeypatch.setattr(audio, "audio_duration", lambda p: 60.0)
    monkeypatch.setattr(voice, "_read", lambda p: np.zeros(24000 * 60, np.float32))
    with pytest.raises(voice.VoixIncomplete, match="voix lue à 2/4 blocs"):           # quota : la suite demain
        voice.generate_lines(plan, out)
    assert calls[1] == [calls[0][0]]                                # 2e bloc : le modèle du 1er, et lui seul
    assert (out / "blocs" / "modele.txt").read_text() == voice.GEMINI_MODELS[0]
    saved = sorted(p.name for p in (out / "blocs").glob("*.wav"))
    assert saved and all(n.startswith(("00_", "01_")) for n in saved)   # les 2 blocs lus sont gardés
    calls.clear()
    monkeypatch.setattr(audio.AudioEngine, "_gemini_request",
                        lambda self, p, s, path, script=None: (calls.append(list(self.gemini_models)), setattr(self, "last_model",
                                                  self.gemini_models[0]), path.write_bytes(b"")))
    pieces = voice.generate_lines(plan, out)                         # relance : seulement les blocs manquants
    assert len(pieces) == 40 and len(calls) == len(voice.blocks(plan, [ln["text"] for ln in plan["lines"]])) - 2
