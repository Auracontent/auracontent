"""Nos chiffres (stats.py) : rapport par format, relié aux épisodes, sans Analytics si le jeton ne le permet pas."""
import json
from datetime import datetime, timezone

from auracontent.channels.frontieres import stats


def _v(i, title, views, sec, days):
    return {"id": i, "title": title, "views": views, "likes": 3, "comments": 1, "seconds": sec,
            "published": f"2026-12-{23 - days:02d}T10:00:00Z"}


def test_rapport(tmp_path):
    ep = tmp_path / "2026-12-20-balafon"; ep.mkdir()
    (ep / "plan.json").write_text(json.dumps({"title": "Ce balafon aurait appartenu à un roi",
                                              "lines": [{"parole": "x"}], "hook_date": "1235"}, ensure_ascii=False))
    vids = [_v("a", "Ce balafon aurait appartenu à un roi", 610, 50, 3), _v("b", "La charte de Soundiata", 112, 45, 2),
            _v("c", "Tout neuf", 10, 40, 0), _v("d", "Béhanzin a brûlé son palais", 300, 520, 9)]
    an = {"a": {"averageViewPercentage": 81.2, "subscribersGained": 4}}
    md = stats.report(vids, an, stats.episodes(tmp_path), now=datetime(2026, 12, 23, 12, tzinfo=timezone.utc))
    assert "## Shorts (2," in md and "## Épisodes longs (1," in md and "Tout neuf" not in md   # moins de 48 h : écartée
    row = next(ln for ln in md.splitlines() if "balafon" in ln)
    assert "81 %" in row and "| 4 |" in row and "2026-12-20-balafon" in row and "vraie voix" in row
    assert "Analytics" not in md                                  # il y a des données Analytics
    assert "Analytics" in stats.report(vids, {}, [], now=datetime(2026, 12, 23, 12, tzinfo=timezone.utc))
    assert stats._dur("PT1H2M3S") == 3723 and stats._dur("PT45S") == 45
