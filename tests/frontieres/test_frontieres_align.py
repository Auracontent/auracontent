"""Alignement mot à mot de la voix (auracontent/channels/frontieres/align.py), sans le modèle : WhisperX est simulé."""
from pathlib import Path

import pytest

from auracontent.channels.frontieres import align, voice

TEXTS = ["Napoléon se couronne empereur dans une cathédrale mise en vente.",
         "Sauf qu'en juillet 1794, Robespierre tombe.",
         "Et la vente de la cathédrale est annulée."]


def _aligned(texts, rate=0.32, gap=1.2, start=0.4):
    """Ce que renvoie WhisperX : un dict par mot, dans l'ordre, avec des temps."""
    out, t = [], start
    for i, line in enumerate(texts):
        for w in line.split(" "):
            out.append({"word": w, "start": round(t, 3), "end": round(t + rate * 0.8, 3), "score": 0.9}); t += rate
        t += gap
    return out


def test_cuts_fall_between_the_last_and_first_word():
    words = align.map_words(TEXTS, _aligned(TEXTS))
    cuts = align.cuts_from_words(words, len(TEXTS))
    n0, n1 = (len(t.split(" ")) for t in TEXTS[:2])
    end0 = 0.4 + 0.32 * (n0 - 1) + 0.256; start1 = 0.4 + 0.32 * n0 + 1.2
    assert cuts[0] == pytest.approx((end0 + start1) / 2, abs=0.002)
    assert cuts[0] < cuts[1]


def test_words_are_matched_even_when_counts_differ():
    al = _aligned(TEXTS)
    del al[3]                                  # un mot sans temps renvoyé (chiffre, signe)
    al[5]["word"] = al[5]["word"].upper() + ","  # casse et ponctuation différentes
    words = align.map_words(TEXTS, al)
    assert words is not None and {w["line"] for w in words} == {0, 1, 2}
    assert align.cuts_from_words(words, 3) is not None


def test_too_few_matched_words_is_refused():
    al = [{"word": "zzz", "start": 0.1 * i, "end": 0.1 * i + 0.05} for i in range(20)]
    assert align.map_words(TEXTS, al) is None


def test_overlapping_lines_are_refused():
    words = [{"line": 0, "start": 0.0, "end": 3.0}, {"line": 1, "start": 2.0, "end": 4.0}]
    assert align.cuts_from_words(words, 2) is None


def test_clean_for_alignment_drops_signs_the_model_cannot_read():
    assert align.clean_for_alignment("En 1795, elle rouvre : « vitraux » brisés…") == "En milleseptcentquatrevingtquinze, elle rouvre vitraux brisés"


def _take_wav(path, lines_words=(9, 7, 8), word=0.25, inner=0.08, gap=1.0):
    """Prise synthétique : chaque « mot » est un son de 0,25 s, 0,08 s entre deux mots, 1 s entre deux phrases.
    Renvoie (durée, vraies frontières = milieux des pauses entre phrases)."""
    import numpy as np
    sr = voice.SR; parts, t, true = [], 0.0, []
    for i, n in enumerate(lines_words):
        for k in range(n):
            tt = np.arange(int(word * sr)) / sr
            parts.append(0.4 * np.sin(2 * np.pi * (180 + 20 * k) * tt) * np.minimum(1, tt / 0.02)); t += word
            if k < n - 1:
                parts.append(np.zeros(int(inner * sr))); t += inner
        if i < len(lines_words) - 1:
            parts.append(np.zeros(int(gap * sr))); true.append(t + gap / 2); t += gap
    voice._write(path, np.concatenate(parts).astype(np.float32))
    return t, true


class _Eng:
    """Moteur audio minimal : la vraie détection de silences (ffmpeg) sur le fichier synthétique."""
    def detect_silences(self, path, noise_db=-35, min_silence=0.3):
        from auracontent.services.audios.audio import AudioEngine
        return AudioEngine.detect_silences(path, noise_db=noise_db, min_silence=min_silence)

    def split_points(self, total, weights, silences):
        from auracontent.services.audios.audio import AudioEngine
        return AudioEngine.split_points(total, weights, silences)


def test_a_wrong_alignment_is_snapped_to_the_real_silence(monkeypatch, tmp_path):
    wav = tmp_path / "take.wav"; total, true = _take_wav(wav)
    # WhisperX se trompe : la 1re frontière tombe 0,6 s trop tôt, AU MILIEU d'un mot de la phrase 1
    monkeypatch.setattr(align, "cuts", lambda w, t: ([true[0] - 0.6, true[1] + 0.3], []))
    cuts = voice.split_take(_Eng(), wav, total, TEXTS, tmp_path)
    assert cuts == pytest.approx(true, abs=0.08)


def test_cuts_on_words_are_refused(monkeypatch, tmp_path):
    import numpy as np
    wav = tmp_path / "take.wav"
    tt = np.arange(int(9.0 * voice.SR)) / voice.SR
    voice._write(wav, (0.4 * np.sin(2 * np.pi * 200 * tt)).astype(np.float32))      # aucun silence nulle part
    monkeypatch.setattr(align, "cuts", lambda w, t: ([3.0, 6.0], []))
    monkeypatch.setattr(voice, "cut_points", lambda *a: [3.0, 6.0])
    assert voice.split_take(_Eng(), wav, 9.0, TEXTS, tmp_path) is None


def test_without_whisperx_the_silence_split_is_snapped_too(monkeypatch, tmp_path):
    wav = tmp_path / "take.wav"; total, true = _take_wav(wav)
    monkeypatch.setattr(align, "cuts", lambda w, t: None)
    monkeypatch.setattr(voice, "cut_points", lambda *a: [true[0] + 0.35, true[1] - 0.3])
    assert voice.split_take(_Eng(), wav, total, TEXTS, tmp_path) == pytest.approx(true, abs=0.08)
