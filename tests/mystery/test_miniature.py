"""Miniature de C'est arrivé ici (miniature.py) : affiche portrait + phrase-choc, et sa règle de lint."""
import json

from PIL import Image

from auracontent.channels.mystery import lint, miniature


def test_affiche(tmp_path):
    (tmp_path / "img").mkdir()
    Image.new("RGB", (1200, 1500), (120, 90, 60)).save(tmp_path / "img" / "buste.jpg")
    (tmp_path / "plan.json").write_text(json.dumps({"miniature": {"texte": ["IL A FAIT", "*RASER* LA", "PRISON DU ROI"],
                                                                  "image": "buste"}}), encoding="utf-8")
    out = miniature.build(tmp_path)
    im = Image.open(out).convert("RGB")
    assert im.size == (1080, 1920)
    px = list(im.resize((54, 96)).getdata())
    assert any(r > 200 and g > 150 and b < 80 for r, g, b in px)          # le mot en jaune est là


def test_repli_sur_l_accroche(tmp_path):
    lines, key, _ = miniature.spec({"hook": ["NAPOLÉON A RASÉ", "LA TOUR", "POURQUOI ?"], "shots": [{"image": "a"}]})
    assert lines == ["NAPOLÉON A RASÉ", "LA TOUR", "*POURQUOI ?*"] and key == "a"


def test_lint_miniature():
    plan = {"slug": "2026-12-28-x", "images": {"b": "File:B.jpg"}, "lines": [], "shots": []}
    msg = [e for e in lint.check(plan, [])[0] if e.startswith("[miniature]")]
    assert msg
    plan["miniature"] = {"texte": ["IL A FAIT", "*RASER* LA", "PRISON DU ROI"], "image": "b"}
    assert not [e for e in lint.check(plan, [])[0] if e.startswith("[miniature]")]
    plan["miniature"]["texte"] = ["IL A FAIT", "RASER LA", "PRISON DU ROI"]
    assert [e for e in lint.check(plan, [])[0] if "un seul mot en jaune" in e]
    assert not [e for e in lint.check({"slug": "2026-12-20-x", "lines": [], "shots": []}, [])[0] if e.startswith("[miniature]")]


def test_rattrapage_des_affiches(tmp_path, monkeypatch):
    from auracontent.channels.mystery import cli
    ep = tmp_path / "2026-12-20-dreyfus"; ep.mkdir()
    (ep / "plan.json").write_text(json.dumps({"title": "Dreyfus : le dossier secret", "hook": ["UN CAPITAINE", "CONDAMNÉ"],
                                              "images": {"a": "File:A.jpg"}, "shots": [{"image": "a"}]}), encoding="utf-8")
    hf = "videos/20261220_120000_Dreyfus___le_dossier_secret.mp4"
    have = {hf, hf.replace(".mp4", ".jpg"), hf.replace(".mp4", ".miniature")}
    up, deleted = [], []

    class Api:
        def __init__(self, token=None): pass
        def list_repo_files(self, **k): return sorted(have)
        def delete_file(self, path, **k): deleted.append(path); have.discard(path)
    import huggingface_hub
    monkeypatch.setattr(huggingface_hub, "HfApi", Api)
    import auracontent.services.publishing.hf_storage as hfs
    monkeypatch.setattr(hfs, "_upload_with_retry", lambda api, content, path, repo, msg, **k: (up.append(path), have.add(path)))
    monkeypatch.setattr(cli.commons, "fetch", lambda d: Image.new("RGB", (900, 1200)).save((d / "img").mkdir() or d / "img" / "a.jpg"))
    monkeypatch.setattr(cli, "load_channel_config", None, raising=False)
    import auracontent.channels.config as cfg
    monkeypatch.setattr(cfg, "load_channel_config", lambda c: {"publish": {"hf_repo": "r", "hf_folder": "videos"}})
    assert cli.rattraper_miniatures(tmp_path) == 1
    assert up == [hf.replace(".mp4", ".jpg"), hf.replace(".mp4", ".affiche")] and deleted == [hf.replace(".mp4", ".miniature")]
    assert cli.rattraper_miniatures(tmp_path) == 0                       # marqueur .affiche : une seule fois
