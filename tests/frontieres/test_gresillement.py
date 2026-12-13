"""Grésillement en fin de bloc Gemini : la signature C2PA/SynthID collée après l'audio doit être effacée, même longue
et sans silence avant (format long : 40 phrases lues d'un coup), sans toucher à la voix ni créer de faux positifs."""
import numpy as np

from auracontent.services.audios import audio

SR = 24000
RNG = np.random.default_rng(0)


def _voice() -> np.ndarray:
    t = np.arange(int(2.0 * SR)) / SR
    v = (0.25 * np.sin(2 * np.pi * 140 * t) + 0.12 * np.sin(2 * np.pi * 280 * t)) * (0.5 + 0.5 * np.abs(np.sin(6 * np.pi * t)))
    fric = np.diff(RNG.normal(0, 1, int(0.25 * SR)), prepend=0) * 0.04          # « s » aigu
    loud = 0.6 * np.sin(2 * np.pi * 180 * np.arange(int(0.3 * SR)) / SR)       # voyelle très forte
    return np.concatenate([v, fric, loud]).astype(np.float32)


def _as_float(pcm: bytes) -> np.ndarray:
    return np.frombuffer(pcm[: len(pcm) // 2 * 2], np.int16).astype(np.float32) / 32767


def test_voix_seule_sans_faux_positif():
    assert audio.crackles(_voice(), SR) == []


def test_signature_longue_sans_silence_effacee():
    sig = _voice()
    meta = (b"\x00\x00\x2a\x10jumb" + b"c2pa.manifest Created by Google Generative AI " * 120
            + bytes(RNG.integers(0, 256, 30000, dtype=np.uint8)))      # ~0,7 s : l'ancien nettoyage la laissait
    pcm = (sig * 32767).astype(np.int16).tobytes() + meta
    assert audio.crackles(_as_float(pcm), SR)
    out = audio._strip_provenance(pcm)
    assert len(out) == len(pcm) // 2 * 2                                # les timings ne bougent pas
    y = _as_float(out)
    assert audio.crackles(y, SR) == []
    keep = len(sig) - int(0.01 * SR)
    assert np.allclose(y[:keep], _as_float(pcm)[:keep], atol=1e-4)      # la voix reste intacte


def test_sans_marqueur_rien_ne_change():
    pcm = (_voice() * 32767).astype(np.int16).tobytes()
    assert audio._strip_provenance(pcm) == pcm
