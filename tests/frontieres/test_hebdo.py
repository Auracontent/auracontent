"""Publication hebdomadaire d'Avant les Frontières : vidéo du jeudi publiée le dimanche, titre complet, description."""
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

from auracontent.channels.config import load_channel_config
from auracontent.channels.frontieres import description
from auracontent.services.publishing import hf_storage

ROOT = Path(__file__).resolve().parents[2]
BEHANZIN = ROOT / "episodes/frontieres/longs/2026-12-12-behanzin-palais-en-feu"


class _Api:
    def __init__(self, files):
        self.files = files

    def list_repo_files(self, **kw):
        return self.files


def _with_video(monkeypatch, days_ago):
    d = (datetime.now(timezone.utc) - timedelta(days=days_ago)).strftime("%Y%m%d")
    monkeypatch.setattr(hf_storage, "HfApi", lambda token=None: _Api([f"frontieres/{d}_091700_Behanzin.mp4"]))


def test_video_du_jeudi_publiee_le_dimanche(monkeypatch):
    _with_video(monkeypatch, 3)
    v = hf_storage.get_latest_video("r", "frontieres", max_age_days=4)
    assert v.title_url.endswith("_Behanzin.title")
    with pytest.raises(RuntimeError, match="échoué"):
        hf_storage.get_latest_video("r", "frontieres")              # autres chaînes : vidéo du jour, inchangé
    _with_video(monkeypatch, 6)
    with pytest.raises(RuntimeError):
        hf_storage.get_latest_video("r", "frontieres", max_age_days=4)   # générateur en échec cette semaine


def test_config_hebdo():
    cfg = load_channel_config("frontieres")
    assert cfg["enabled"] is True
    pub = cfg["publish"]
    assert [p["platform"] for p in pub["platforms"]] == ["youtube"]
    assert pub["youtube"] == {"categoryId": "27", "containsSyntheticMedia": True} and pub["age_max_jours"] == 6
    gen = yaml.safe_load((ROOT / ".github/workflows/generator_video.yml").read_text())
    pub_wf = yaml.safe_load((ROOT / ".github/workflows/publisher.yml").read_text())
    assert gen[True]["schedule"] == [{"cron": "17 9 * * *"}]          # chaque jour
    assert pub_wf[True]["schedule"] == [{"cron": "7 16 * * 0"}]       # dimanche
    assert "github.event_name != 'schedule'" in gen["jobs"]["mystery"]["if"]
    assert "github.event_name != 'schedule'" in gen["jobs"]["finance"]["if"]


def test_description_longue(tmp_path):
    ep = tmp_path / "ep"
    shutil.copytree(BEHANZIN, ep, ignore=shutil.ignore_patterns("voice"))
    (ep / "out").mkdir(exist_ok=True)
    (ep / "out" / "chapitres.txt").write_text("0:00 La nuit où Abomey brûle\n0:47 Le royaume du Danxomè\n")
    txt = description.build(ep, "#histoire #afrique")
    assert txt.startswith("Il y a 120 ans") and "\n0:00 La nuit où Abomey brûle\n" in txt
    assert "Wikipédia (Béhanzin" in txt and "http" not in txt
    assert "Ji-Elle (CC BY-SA 3.0, CC BY-SA 4.0)" in txt and "Karalyn Monteil (CC BY-SA 3.0 IGO)" in txt
    assert "null" not in txt and "AnonymousUnknown" not in txt
    assert txt.count("#histoire") == 1 and "#afrique" in txt
    assert len(txt) < 2500
