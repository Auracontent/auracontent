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


def test_archives_deja_vues_dans_un_episode_long():
    from auracontent.channels.frontieres import lint
    prev = {"slug": "soumaoro", "images": {f"x{i}": f"File:X{i}.jpg" for i in range(10)}}
    plan = {"format": "long", "images": {f"k{i}": f"File:X{i}.jpg" if i < 3 else f"File:N{i}.jpg" for i in range(10)}}
    shots = [{"image": f"k{i}"} for i in range(10)]
    E, W = [], []
    lint.deja_vu(plan, shots, [prev], lambda r, m: E.append(m), W)
    assert E and "3 archives sur 10" in E[0] and "k0 (soumaoro)" in E[0]          # 30 % > 15 % : refusé
    plan["images"] = {f"k{i}": f"File:X{i}.jpg" if i < 1 else f"File:N{i}.jpg" for i in range(10)}
    E, W = [], []
    lint.deja_vu(plan, shots, [prev], lambda r, m: E.append(m), W)
    assert not E and W and W[0].startswith("[deja_vu] 1 archives")                # 10 % : averti seulement


def test_archives_trop_petites(tmp_path):
    from types import SimpleNamespace
    from PIL import Image
    from auracontent.channels.frontieres import cli
    ep = tmp_path / "2026-12-28-x"; (ep / "img").mkdir(parents=True)
    Image.new("RGB", (800, 600)).save(ep / "img" / "petite.jpg")
    Image.new("RGB", (1400, 900)).save(ep / "img" / "moyenne.jpg")
    Image.new("RGB", (3000, 2000)).save(ep / "img" / "grande.jpg")
    shots = [{"image": k} for k in ("petite", "moyenne", "grande")] + [{"image": "petite", "cadre": "entier"}]
    r = SimpleNamespace(ep=ep, fmt="long", shots=shots)
    w = []
    e = cli.sharpness(r, w)
    assert e and "petite (800 px)" in e[0] and "grande (3000" not in e[0] and w and "moyenne" in w[0]
    r.ep = tmp_path / "2026-12-20-x"; (r.ep / "img").mkdir(parents=True)           # épisode d'avant la règle
    assert cli.sharpness(r, []) == []


def test_image_rechargee_quand_l_archive_change(tmp_path, monkeypatch):
    """Clé gardée, archive changée (images refaites) : l'ancienne photo ne reste pas sous la nouvelle légende."""
    import json
    from PIL import Image
    from auracontent.channels.frontieres import commons
    ep = tmp_path / "ep"; (ep / "img").mkdir(parents=True)
    (ep / "plan.json").write_text(json.dumps({"images": {"forge": "File:Nouvelle.jpg"}}))
    Image.new("RGB", (50, 50), (255, 0, 0)).save(ep / "img" / "forge.jpg")                  # ancienne archive
    (ep / "img" / "credits.json").write_text(json.dumps({"forge": {"title": "File:Ancienne.jpg"}}))
    got = []
    monkeypatch.setattr(commons, "info", lambda titles: {t: {"url": "u", "license": "CC BY-SA 4.0"} for t in titles})
    monkeypatch.setattr(commons, "_download", lambda key, urls, path: (got.append(key), Image.new("RGB", (50, 50), (0, 0, 255)).save(path)))
    monkeypatch.setattr(commons, "PAUSE", 0)
    import auracontent.channels.frontieres.films as films, auracontent.channels.frontieres.paroles as paroles
    monkeypatch.setattr(films, "fetch", lambda *a: []); monkeypatch.setattr(paroles, "fetch", lambda *a: [])
    cred = commons.fetch(ep)
    assert got == ["forge"] and cred["forge"]["title"] == "File:Nouvelle.jpg"
    assert Image.open(ep / "img" / "forge.jpg").getpixel((1, 1))[2] > 200        # la nouvelle (bleue)
    got.clear(); commons.fetch(ep)
    assert got == []                                                                         # rien à refaire ensuite
