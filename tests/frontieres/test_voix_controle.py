"""Contrôle du contenu d'une prise Gemini : Soumaoro (14/12), voix qui dérive au bloc 2 et sous-titres décalés."""
import json
from pathlib import Path

import numpy as np
import pytest

from auracontent.channels.frontieres import align, cli, voice

DATA = Path(__file__).parent / "data"
ROOT = Path(__file__).resolve().parents[2]


def test_prise_soumaoro_refusee():
    words = json.loads((DATA / "soumaoro_bloc2_words.json").read_text(encoding="utf-8"))
    pb = align.take_problems(words, [])
    assert any("« Soumaoro » dure 9.7 s" in p for p in pb)
    assert any("« mille » dure 4.2 s" in p for p in pb)


@pytest.mark.parametrize("ep", ["longs/2026-12-12-behanzin-palais-en-feu", "longs/2026-12-13-blood-river",
                                "longs/2026-12-14-ghana-wagadou-al-bakri", "essais/abomey-tresors-royaux"])
def test_prises_correctes_acceptees(ep):
    f = ROOT / "episodes/frontieres" / ep / "voice/words_raw.json"
    if not f.exists():
        pytest.skip("prise absente")
    assert align.take_problems(json.loads(f.read_text(encoding="utf-8")), []) == []


def test_silence_au_milieu_d_une_phrase():
    words = [{"line": 0, "word": "Il", "start": 0.0, "end": 0.2}, {"line": 0, "word": "part", "start": 3.5, "end": 3.8}]
    assert any("silence" in p for p in align.take_problems(words, ["Il part"]))


def _piece(sec):
    return np.zeros(int(sec * voice.SR), np.float32)


def test_debit_anormal_apres_decoupage():
    texts = ["x" * 140] * 6
    pieces = [_piece(10)] * 4 + [_piece(25), _piece(4)]        # 14 car./s, puis 5,6 et 35 : texte décalé
    assert voice.odd_pieces(pieces, texts) == [4, 5]


def test_phrase_lente_voulue_acceptee():
    texts = ["x" * 140] * 5
    pieces = [_piece(10)] * 4 + [_piece(30)]
    lines = [{}] * 4 + [{"direction": "Slower and lower. A silence before the last words."}]
    assert voice.odd_pieces(pieces, texts, lines) == []
    assert voice.odd_pieces(pieces, texts) == [4]


def test_prise_refusee_puis_relue(monkeypatch, tmp_path):
    """Une prise qui ne suit pas le texte n'est jamais découpée : split_take renvoie None, generate_lines relit."""
    monkeypatch.setattr(align, "cuts", lambda wav, texts: ([1.0], [
        {"line": 0, "word": "Bonjour", "start": 0.0, "end": 6.0}, {"line": 1, "word": "Fin", "start": 6.1, "end": 6.4}]))
    wav = tmp_path / "p.wav"
    voice._write(wav, np.zeros(int(7 * voice.SR), np.float32))
    assert voice.split_take(None, wav, 7.0, ["Bonjour", "Fin"], tmp_path) is None


def test_retrait_garde_ce_qui_est_publie(monkeypatch, tmp_path):
    ep = tmp_path / "longs" / "2026-12-14-x"
    (ep / "voice" / "blocs").mkdir(parents=True)
    (ep / "plan.json").write_text("{}")
    (ep / "voice" / "voice.wav").write_bytes(b"x")
    (ep / "voice" / "blocs" / "00_000.wav").write_bytes(b"x")
    (ep / "publication.json").write_text(json.dumps({"hf": "frontieres/a.mp4"}))
    for k, hf in ((1, "frontieres-shorts/s1.mp4"), (2, "frontieres-shorts/s2.mp4")):
        d = tmp_path / "shorts" / f"2026-12-14-x-short-{k}"
        d.mkdir(parents=True)
        (d / "publication.json").write_text(json.dumps({"hf": hf}))
    published = {"frontieres-shorts/s1.mp4"}
    gone = []
    import auracontent.services.publishing.hf_storage as hf
    monkeypatch.setattr(hf, "is_published", lambda repo, p: p in published)
    monkeypatch.setattr(hf, "withdraw_video", lambda repo, p: gone.append(p) or True)
    cli.withdraw(ep)
    assert gone == ["frontieres/a.mp4", "frontieres-shorts/s2.mp4"]
    assert not (ep / "publication.json").exists() and not (ep / "voice" / "voice.wav").exists()
    assert not (ep / "voice" / "blocs").exists() and (ep / "plan.json").exists()
    assert (tmp_path / "shorts/2026-12-14-x-short-1").exists()          # déjà publié : gardé
    assert not (tmp_path / "shorts/2026-12-14-x-short-2").exists()


def test_retrait_refuse_si_deja_publie(monkeypatch, tmp_path):
    ep = tmp_path / "longs" / "2026-12-14-x"
    ep.mkdir(parents=True)
    (ep / "publication.json").write_text(json.dumps({"hf": "frontieres/a.mp4"}))
    import auracontent.services.publishing.hf_storage as hf
    monkeypatch.setattr(hf, "is_published", lambda repo, p: True)
    with pytest.raises(SystemExit):
        cli.withdraw(ep)
    assert (ep / "publication.json").exists()
