"""Shorts tirés d'un épisode long : 2 au plus, voix découpée (pas de Gemini), plans recalés, file de publication."""
import json
import shutil
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from auracontent.channels.frontieres import frames, lint, shorts, timeline, voice
from auracontent.services.publishing import hf_storage

ROOT = Path(__file__).resolve().parents[2]
BEHANZIN = ROOT / "episodes/frontieres/longs/2026-12-12-behanzin-palais-en-feu"
PASSAGES = [{"de": "L70", "a": "L77", "accroche": ["LE REQUIN EST RESTÉ", "129 ANS À PARIS"], "titre": "Le requin rentre"},
            {"de": "L34", "a": "L40", "accroche": ["IL BRÛLE SON PALAIS", "AVANT L'ENNEMI"], "titre": "Le palais brûle"}]


@pytest.fixture(autouse=True)
def _short_after():
    yield
    frames.configure("short")


@pytest.fixture
def long_ep(tmp_path):
    ep = tmp_path / "longs" / BEHANZIN.name
    shutil.copytree(BEHANZIN, ep)
    t = json.loads((ep / "voice/timing.json").read_text())
    n = int(t["duration"] * voice.SR)
    voice._write(ep / "voice/voice.wav", (0.1 * np.sin(np.arange(n) / 20)).astype(np.float32))
    plan = json.loads((ep / "plan.json").read_text())
    for k in plan["images"]:
        Image.new("RGB", (1200, 900), (120, 90, 60)).save(ep / "img" / f"{k}.jpg")
    plan["shorts"] = PASSAGES
    (ep / "plan.json").write_text(json.dumps(plan, ensure_ascii=False))
    return ep


def test_deux_shorts_recales_sans_nouvelle_voix(long_ep):
    outs = shorts.make(long_ep)
    assert len(outs) == 2 and all(d.parent.name == "shorts" for d in outs)
    for d in outs:
        plan = json.loads((d / "plan.json").read_text())
        assert plan["format"] == "short" and plan["extrait_de"] and plan["hook"]
        assert json.loads((d / "voice/moteur.json").read_text())["moteur"] == "extrait"   # aucune requête Gemini
        tl = timeline.load(d); r = frames.Renderer(d, tl)                 # plans continus de 0 à « fin »
        assert 30 <= tl.vo_end <= 65 and r.shots[-1]["type"] == "fog"
        errors, _ = lint.check(r.plan, r.shots, None)
        assert errors == []
        fr = r.frame(int(1.0 * timeline.FPS))
        assert fr.shape == (1920, 1080, 3)
        assert "L'histoire complète" in plan["caption"] and "#shorts" in plan["caption"]
        assert not [lb for lb in plan["labels"] if lb["from"] in (0, "0")]           # rien sous l'accroche


def test_au_plus_deux_et_durees(long_ep):
    plan = json.loads((long_ep / "plan.json").read_text())
    tl = timeline.load(long_ep)
    assert shorts.problems(plan, tl) == []
    plan["shorts"] = PASSAGES + [PASSAGES[0]]
    assert any("2 au plus" in m for m in shorts.problems(plan, tl))
    plan["shorts"] = [{"de": "L0", "a": "L30", "accroche": ["X"]}]
    assert any("de 30 à 62 s" in m for m in shorts.problems(plan, tl))


def test_repli_sur_l_ouverture(long_ep):
    plan = json.loads((long_ep / "plan.json").read_text()); plan.pop("shorts")
    (long_ep / "plan.json").write_text(json.dumps(plan, ensure_ascii=False))
    outs = shorts.make(long_ep)
    assert len(outs) == 1 and json.loads((outs[0] / "voice/timing.json").read_text())["lines"][0]["t0"] < 0.1


class _Api:
    def __init__(self, files):
        self.files = files

    def list_repo_files(self, **kw):
        return self.files


def test_file_de_publication(monkeypatch):
    from datetime import datetime, timezone
    d = datetime.now(timezone.utc).strftime("%Y%m%d")
    files = [f"frontieres-shorts/{d}_090000_A.mp4", f"frontieres-shorts/{d}_090000_A.publie", f"frontieres-shorts/{d}_090100_B.mp4"]
    monkeypatch.setattr(hf_storage, "HfApi", lambda token=None: _Api(files))
    assert hf_storage.get_next_waiting("r", "frontieres-shorts").path_in_repo.endswith("_B.mp4")   # A est déjà publié
    files.append(f"frontieres-shorts/{d}_090100_B.publie")
    with pytest.raises(RuntimeError, match="Aucune vidéo en attente"):
        hf_storage.get_next_waiting("r", "frontieres-shorts")


def test_la_plus_recente_jamais_un_doublon(monkeypatch):
    """24/12/2026 : la dernière vidéo déposée d'abord ; une vidéo d'avant la marque `.publie` ne repart jamais (Ghana)."""
    from datetime import datetime, timedelta, timezone
    now = datetime.now(timezone.utc); j = lambda n: (now - timedelta(days=n)).strftime("%Y%m%d")     # noqa: E731
    files = [f"frontieres/{j(5)}_101539_Ghana.mp4", f"frontieres/{j(2)}_100000_Lumumba.mp4", f"frontieres/{j(1)}_100000_Nkrumah.mp4"]
    monkeypatch.setattr(hf_storage, "HfApi", lambda token=None: _Api(files))
    suivante = lambda: hf_storage.get_next_waiting("r", "frontieres", 10, recente=True, depuis=j(3)).path_in_repo      # noqa: E731
    assert "Nkrumah" in suivante()
    files.append(f"frontieres/{j(1)}_100000_Nkrumah.publie")
    assert "Lumumba" in suivante()
    files.append(f"frontieres/{j(2)}_100000_Lumumba.publie")
    with pytest.raises(RuntimeError, match="Aucune vidéo en attente"):
        suivante()
    from auracontent.channels.config import load_channel_config
    for c in ("frontieres", "frontieres_shorts"):
        cfg = load_channel_config(c)["publish"]
        assert cfg["ordre"] == "recente" and str(cfg["depuis"]) == "20261223"


def test_shorts_sur_youtube_et_tiktok_long_sur_youtube():
    from auracontent.channels.config import load_channel_config
    import yaml
    shorts_cfg = load_channel_config("frontieres_shorts")["publish"]
    assert [x["platform"] for x in shorts_cfg["platforms"]] == ["youtube", "tiktok"]
    assert [x["platform"] for x in load_channel_config("frontieres")["publish"]["platforms"]] == ["youtube"]
    wf = yaml.safe_load((ROOT / ".github/workflows/publisher.yml").read_text())
    env = next(s for s in wf["jobs"]["publier_video"]["steps"] if s.get("name", "").endswith("Publier"))["env"]
    assert "TIKTOK_ACCOUNT_ID_FRONTIERES" in env


def test_file_vide_rien_a_publier_sans_erreur(monkeypatch):
    from auracontent.cli import publish
    monkeypatch.setattr(hf_storage, "HfApi", lambda token=None: _Api([]))
    monkeypatch.setattr(publish, "check_audio_loudness", lambda *a, **k: (_ for _ in ()).throw(AssertionError("rien à vérifier")))
    assert publish.publish_channel("frontieres_shorts") is True


def test_behanzin_a_ses_deux_shorts_et_mode_shorts_seuls():
    import yaml
    plan = json.loads((BEHANZIN / "plan.json").read_text())
    assert shorts.problems(plan, timeline.load(BEHANZIN)) == []                     # 2 passages valides
    wf = yaml.safe_load((ROOT / ".github/workflows/generator_video.yml").read_text())
    assert "shorts" in wf[True]["workflow_dispatch"]["inputs"]["frontieres_format"]["options"]
    rendu = next(s for s in wf["jobs"]["frontieres"]["steps"] if s.get("name") == "Rendu")
    assert "action != 'shorts'" in rendu["if"]                                       # la vidéo longue n'est pas refaite


def test_short_deja_depose_pas_refait(long_ep):
    first = shorts.make(long_ep)
    (first[0] / "publication.json").write_text("{}")
    again = shorts.make(long_ep)
    assert first[0] not in again and (first[0] / "publication.json").exists() and len(again) == 1
