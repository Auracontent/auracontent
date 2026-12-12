"""Moteur de voix commun : la même voix Edge réessayée 3 fois, jamais une autre."""
import asyncio

import pytest

from auracontent.services.audios.audio import AudioEngine

EDGE_CFG = {"engines": ["edge"], "retries": 3, "retry_pause": [3, 5],
            "edge": {"narrator": {"voice": "fr-FR-RemyMultilingualNeural", "rate": "-8%", "pitch": "+0Hz"}}}


def _engine(tmp_path, monkeypatch, outcomes, cfg=None):
    engine = AudioEngine(cfg or EDGE_CFG, output_dir=str(tmp_path))
    calls, sleeps = [], []

    async def edge(self, text, role, path):
        calls.append(1)
        outcome = outcomes[len(calls) - 1]
        if isinstance(outcome, Exception):
            raise outcome
        path.write_bytes(b"x")

    async def fake_sleep(s):
        sleeps.append(s)

    monkeypatch.setattr(AudioEngine, "_edge", edge)
    monkeypatch.setattr("auracontent.services.audios.audio.audio_duration", lambda p: 2.0)
    monkeypatch.setattr("auracontent.services.audios.audio.asyncio.sleep", fake_sleep)
    return engine, calls, sleeps


def test_edge_is_retried_then_succeeds(tmp_path, monkeypatch):
    engine, calls, sleeps = _engine(tmp_path, monkeypatch, [ConnectionError("1"), ConnectionError("2"), "ok"])
    _path, used = asyncio.run(engine.generate("Bonjour.", "s1"))
    assert used == "edge" and len(calls) == 3 and len(sleeps) == 2 and all(3 <= s <= 5 for s in sleeps)


def test_edge_fails_after_three_tries(tmp_path, monkeypatch):
    engine, calls, _ = _engine(tmp_path, monkeypatch, [ConnectionError("x")] * 3)
    with pytest.raises(RuntimeError, match="Aucun moteur TTS"):
        asyncio.run(engine.generate("Bonjour.", "s1"))
    assert len(calls) == 3


def test_without_retries_option_single_try(tmp_path, monkeypatch):
    cfg = {"engines": ["edge"], "edge": {"narrator": {"voice": "fr-FR-HenriNeural"}}}
    engine, calls, sleeps = _engine(tmp_path, monkeypatch, [ConnectionError("x")], cfg)
    with pytest.raises(RuntimeError):
        asyncio.run(engine.generate("Bonjour.", "s1"))
    assert len(calls) == 1 and sleeps == []
