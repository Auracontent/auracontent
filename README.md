# AuraContent

Shorts YouTube / TikTok sans visage, en français, **réalisés par Claude** dans GitHub Actions, puis rendus en code
(aucune image générée par IA). Trois chaînes :

| Chaîne (nom interne) | Format | Doc | Code | Épisodes |
|---|---|---|---|---|
| **C'est arrivé ici** (`mystery`) | short d'archives : une histoire vraie du patrimoine français, archives libres de Wikimedia Commons, voix Gemini dirigée (Orus) | `docs/mystery.md` | `auracontent/channels/mystery/` | `episodes/mystery/` |
| **Avant les Frontières** (`frontieres`, pas encore ouverte) | short d'archives sur l'histoire de l'Afrique, même moteur que mystery, habillage noir, blanc et rouge | `docs/frontieres.md` | `auracontent/channels/mystery/` | `episodes/frontieres/` |
| **Le Fric en Clair** (`finance`) | « expliqué par un bonhomme » : fond blanc, casting de personnages, objets vivants, sous-titres mot à mot, voix Gemini dirigée (Achird) | `docs/finance.md` | `auracontent/channels/finance/` | `episodes/finance/` (essais : `episodes/finance/essais/`) |

Consignes pour Claude (règles du dépôt, de chaque format) : `CLAUDE.md`.

## Arborescence

```
auracontent/
  channels/
    config.py          # lit config/channels/<chaîne>.yaml
    mystery/           # moteur des shorts d'archives (plan → voix → planche → rendu)
    finance/           # moteur du bonhomme (dessin en code, voix, musique, bruitages)
  services/
    audios/            # moteur de voix commun (Gemini, Edge)
    publishing/        # Hugging Face, Zernio, légendes
  cli/publish.py       # publication (uniquement via le workflow publisher.yml)
config/
  channels/            # mystery.yaml, finance.yaml : publication seulement (noms de variables, jamais de secret)
  settings.py
assets/
  mystery/             # polices, filigrane, image de profil
  finance/             # polices, bruitages, avatar et bannière de la chaîne
episodes/
  mystery/<date>-<slug>/   # plan.json, stills.jpg, voice/timing.json (le reste est refait au rendu)
  finance/<date>-<slug>/
  finance/essais/<slug>/   # essais hors série (jamais dans la suite des épisodes)
docs/                  # mystery.md, finance.md : la méthode de chaque format
scripts/               # relief_check.py (mystery), finance_sfx.py (régénère les bruitages)
tests/                 # mystery/, finance/, workflow, publication
```

## Workflows

| Workflow | Déclenchement | Rôle |
|---|---|---|
| `generator_video.yml` | cron / manuel (`workflow_dispatch`), `repository_dispatch` (`trigger-videos`) | tâche `mystery` et tâche `finance` : Claude réalise le short, puis rendu, contrôle du son, dépôt sur Hugging Face. `channel` = `all`, `mystery` ou `finance`. |
| `publisher.yml` | manuel / cron | publie la dernière vidéo de chaque chaîne via Zernio |
| `tests.yml` | push / PR | ruff + pytest |
| `release.yml` | push sur `main` | semantic-release (version, `CHANGELOG.md`) |

Options du lancement manuel de `generator_video.yml` :
- `topic` : sujet imposé ;
- `archive_upload` / `bonhomme_upload` : décocher pour un **essai** (la vidéo reste dans l'artefact du run, rien n'est publié) ;
- `bonhomme_episode` : refaire le rendu d'un épisode finance existant (ex. `episodes/finance/essais/inflation-style-casual`).
  La vidéo se télécharge dans l'artefact `finance-<run>` (zip) en bas de la page du run.

Secrets : voir `.env.example` (+ `CLAUDE_CODE_OAUTH_TOKEN` pour le réalisateur, `RELEASE_TOKEN` pour la release).

## En local

```bash
uv sync --group default --group media --group dev

# mystery
uv run python -m auracontent.channels.mystery.cli episodes/mystery/<épisode> stills   # puis render

# finance
uv run python -m auracontent.channels.finance.cli episodes/finance/<épisode> check
uv run python -m auracontent.channels.finance.cli episodes/finance/<épisode> voice    # --preview : sans voix
uv run python -m auracontent.channels.finance.cli episodes/finance/<épisode> stills   # puis render

# vérifications avant de pousser
uv run ruff check --select F821,F811,F823 . && uv run pytest -q
```
