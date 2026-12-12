"""Conditions RÉELLES du workflow generator_video.yml : une tâche par chaîne (mystery, finance)."""
import pytest

def _workflow():
    from pathlib import Path

    import yaml

    return yaml.safe_load(Path(".github/workflows/generator_video.yml").read_text(encoding="utf-8"))


FUNCS = {"contains": lambda seq, x: x in seq, "fromJSON": lambda s: __import__("json").loads(s)}


def _gh_eval(expr: str, ctx: dict):
    """Évalue une expression GitHub Actions simple (||, &&, !, ==, !=, chaînes, true/false, contextes pointés),
    pour vérifier les conditions RÉELLES du workflow ; un contexte absent vaut None (comme sur GitHub)."""
    import re

    body = expr.strip()
    if body.startswith("${{"):
        body = body[3:-2]
    body = " ".join(body.split())

    def lookup(path: str):
        cur = ctx
        for part in path.split("."):
            cur = cur.get(part) if isinstance(cur, dict) else None
        return cur

    names = {}

    def ident(m):
        word = m.group(0)
        if word in FUNCS:
            key = f"_f{len(names)}"
            names[key] = FUNCS[word]
            return key
        if word in ("true", "false"):
            return "True" if word == "true" else "False"
        key = f"_v{len(names)}"
        names[key] = lookup(word)
        return key

    out, i = [], 0
    for m in re.finditer(r"'(?:[^']|'')*'", body):                 # chaînes protégées, le reste traduit
        code = body[i:m.start()]
        code = re.sub(r"[A-Za-z_][A-Za-z0-9_\-]*(?:\.[A-Za-z_][A-Za-z0-9_\-]*)*", ident, code)
        out.append(code.replace("||", " or ").replace("&&", " and ").replace("!=", " _NE_ ")
                   .replace("!", " not ").replace(" _NE_ ", " != "))
        out.append(repr(m.group(0)[1:-1].replace("''", "'")))
        i = m.end()
    code = body[i:]
    code = re.sub(r"[A-Za-z_][A-Za-z0-9_\-]*(?:\.[A-Za-z_][A-Za-z0-9_\-]*)*", ident, code)
    out.append(code.replace("||", " or ").replace("&&", " and ").replace("!=", " _NE_ ")
               .replace("!", " not ").replace(" _NE_ ", " != "))
    return eval("".join(out), {"__builtins__": {}}, names)      # noqa: S307 (expression du workflow du dépôt)


def _ctx(event, channel=None, archive_upload=True, bonhomme_upload=True, episode="", payload_channel=None):
    inputs = {}
    if event == "workflow_dispatch":                              # GitHub applique les valeurs par défaut
        inputs = {"channel": channel or "all", "archive_upload": archive_upload, "bonhomme_upload": bonhomme_upload,
                  "bonhomme_episode": episode}
    return {"github": {"event_name": event,
                       "event": {"inputs": {k: str(v).lower() if isinstance(v, bool) else v for k, v in inputs.items()}
                                 if inputs else None,
                                 "client_payload": {"channel": payload_channel} if payload_channel else None}},
            "inputs": inputs, "vars": {}}


def test_une_tache_par_chaine():
    wf = _workflow()
    assert set(wf["jobs"]) == {"mystery", "trone", "finance"}             # plus d'ancien pipeline (generate)
    assert "trigger-videos" in wf[True]["repository_dispatch"]["types"]    # `on:` lu comme True par PyYAML
    groups = {wf["jobs"][j]["concurrency"]["group"] for j in ("mystery", "trone", "finance")}
    assert len(groups) == 3


@pytest.mark.parametrize("ctx, mystery, finance", [
    (_ctx("workflow_dispatch"), True, True),                                   # cron : les deux chaînes
    (_ctx("repository_dispatch"), True, True),
    (_ctx("repository_dispatch", payload_channel="finance"), False, True),
    (_ctx("workflow_dispatch", "mystery"), True, False),
    (_ctx("workflow_dispatch", "finance"), False, True),
    (_ctx("workflow_dispatch", episode="essais/inflation-style-casual"), False, True),   # nouveau rendu finance seul
])
def test_quelle_chaine_tourne(ctx, mystery, finance):
    jobs = _workflow()["jobs"]
    assert bool(_gh_eval(jobs["mystery"]["if"], ctx)) is mystery
    assert bool(_gh_eval(jobs["finance"]["if"], ctx)) is finance


@pytest.mark.parametrize("job, ctx, upload", [
    ("mystery", _ctx("workflow_dispatch"), True),                              # le cron dépose toujours
    ("mystery", _ctx("repository_dispatch"), True),
    ("mystery", _ctx("workflow_dispatch", "mystery", archive_upload=False), False),   # essai manuel
    ("finance", _ctx("workflow_dispatch", "finance", bonhomme_upload=False), False),
    ("finance", _ctx("repository_dispatch"), True),
])
def test_depot_sauf_essai_manuel(job, ctx, upload):
    step = next(s for s in _workflow()["jobs"][job]["steps"] if s.get("name") == "Déposer sur Hugging Face")
    assert bool(_gh_eval(step["if"], ctx)) is upload


@pytest.mark.parametrize("ctx, trone", [
    (_ctx("workflow_dispatch"), False),                       # le cron (all) ne lance pas une chaîne pas encore ouverte
    (_ctx("repository_dispatch"), False),
    (_ctx("workflow_dispatch", "trone"), True),
    (_ctx("repository_dispatch", payload_channel="trone"), True),
    (_ctx("workflow_dispatch", "mystery"), False),
])
def test_trone_seulement_sur_demande(ctx, trone):
    jobs = _workflow()["jobs"]
    assert bool(_gh_eval(jobs["trone"]["if"], ctx)) is trone
    if trone:
        assert not _gh_eval(jobs["mystery"]["if"], ctx) and not _gh_eval(jobs["finance"]["if"], ctx)


def test_trone_ecrit_dans_ses_dossiers():
    job = yaml_dump(_workflow()["jobs"]["trone"])
    assert "episodes/trone/" in job and "docs/trone.md" in job and "upload --channel trone" in job
    assert "episodes/mystery/" not in job


def yaml_dump(x):
    import yaml
    return yaml.safe_dump(x, allow_unicode=True)
