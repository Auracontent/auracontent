"""Alignement mot à mot de la voix (auracontent/archive/align.py), sans le modèle : WhisperX est simulé."""
from pathlib import Path

import pytest

from auracontent.archive import align, voice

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
    assert align.clean_for_alignment("En 1795, elle rouvre : « vitraux » brisés…") == "En 1795, elle rouvre vitraux brisés"


def test_without_whisperx_the_silence_split_is_used(monkeypatch, tmp_path):
    monkeypatch.setattr(align, "align_words", lambda wav, texts: None)
    called = {}

    def fake_cut_points(eng, full, total, weights, inner):
        called["silences"] = True
        return [3.0, 6.0]
    monkeypatch.setattr(voice, "cut_points", fake_cut_points)
    assert voice.split_take(None, Path("x.wav"), 9.0, TEXTS, tmp_path) == [3.0, 6.0]
    assert called and not (tmp_path / "words_raw.json").exists()


def test_with_whisperx_the_alignment_wins(monkeypatch, tmp_path):
    al = _aligned([align.clean_for_alignment(t) for t in TEXTS])
    total = al[-1]["end"] + 0.4
    monkeypatch.setattr(align, "align_words",
                        lambda wav, texts: align.map_words(texts, al))
    monkeypatch.setattr(voice, "cut_points", lambda *a: pytest.fail("le découpage par silences ne doit pas servir"))
    cuts = voice.split_take(None, Path("x.wav"), total, TEXTS, tmp_path)
    assert len(cuts) == 2 and (tmp_path / "words_raw.json").exists()
