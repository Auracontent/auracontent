# AuraContent 🎬

Fabrique de Shorts d'histoire **sans visage, en français**. Chaque épisode est **réalisé par Claude** dans GitHub
Actions : il choisit l'histoire, vérifie les faits, cherche de vraies archives libres, dirige la voix, écrit le plan de
montage et contrôle la planche. Le moteur rend ensuite la vidéo en code (**aucune image générée par IA**), la dépose sur
**Hugging Face** (`soradata/AIShortvideos`), puis le **Publisher** la publie sur YouTube et TikTok via Zernio.

<p align="center">
  <img src="docs/img/mystery-apercu.gif" width="270" alt="Aperçu animé de C'est arrivé ici">
</p>
<p align="center"><em>Quelques secondes du dernier Short de « C'est arrivé ici », refaites par le workflow après chaque vidéo déposée.</em></p>

## Ce qu'il fabrique

### C'est arrivé ici : une histoire vraie du patrimoine français en moins d'une minute

Chaque image ci-dessous a été rendue par le moteur, à partir des épisodes de `episodes/mystery/` : de vraies archives
libres de Wikimedia Commons, cadrées, étalonnées et habillées en code.

![Huit accroches de Shorts : le pont d'Avignon, la tour Eiffel condamnée, la statue de la Liberté à Paris, les canons de la colonne Vendôme, le maréchal Ney, la Joconde volée, Nostradamus, la chambre de Van Gogh](docs/img/cest-arrive-ici.jpg)

Short vertical (1080 x 1920) : un paradoxe dès la première image, des archives qui bougent (relief Depth Anything),
une carte qui situe le lieu, des sous-titres mot à mot et une voix Gemini dirigée comme un comédien.

### Le Fric en Clair : la finance perso en graphisme suisse

Short vertical : une grille, une police, un seul rouge (l'argent qui part), des chiffres sourcés et une suite
d'épisodes qui s'enchaînent.

## Les chaînes

| Chaîne (nom interne) | Format | Doc | Code | Épisodes |
|---|---|---|---|---|
| **C'est arrivé ici** (`mystery`) | Short d'archives, patrimoine français | `docs/mystery.md` | `auracontent/channels/mystery/` | `episodes/mystery/` |
| **Le Fric en Clair** (`finance`) | Short en graphisme suisse, finance perso | `docs/finance.md` | `auracontent/channels/finance/` | `episodes/finance/` |
| **Mamie Odette** (`odette`) | Dessin animé d'humour vertical, dessiné en code | `docs/odette.md` | `auracontent/channels/odette/` | `episodes/odette/` |

Les moteurs sont **indépendants** : aucune chaîne n'importe le code d'une autre. Consignes pour Claude (règles du dépôt
et de chaque format) : `CLAUDE.md`.

## Le pipeline

```mermaid
flowchart LR
  A[Ce qui marche sur YouTube<br/>services/tendances] --> B[Histoire + faits vérifiés<br/>Claude, plan.json]
  B --> C[Archives libres<br/>Wikimedia Commons]
  C --> D[Voix dirigée<br/>Gemini]
  D --> E[Planche de contrôle<br/>règles lint + relecture]
  E --> F[Rendu en code<br/>caméra, relief, musique,<br/>bruitages, mixage -14 LUFS]
  F --> G[Hugging Face<br/>titre + légende]
  G --> H[YouTube + TikTok<br/>Zernio, publisher.yml]
```

Tout tourne dans GitHub Actions. Les horaires sont réglés sur **cron-job.org**, qui appelle l'API GitHub. Il n'y a
aucun horaire dans les workflows.

| Tâche cron-job | Appel |
|---|---|
| Génération | `generator_video.yml` · `{"ref":"main"}` (`channel` = `all` : C'est arrivé ici + Le Fric en Clair + le Short d'Avant les Frontières + Mamie Odette) |
| Publication | `publisher.yml` · `{"ref":"main"}` (`channels` = `mystery finance frontieres_shorts` : C'est arrivé ici, Le Fric en Clair et le Short d'Avant les Frontières) |
| Avant les Frontières : épisode long | `generator_video.yml` · `{"ref":"main","inputs":{"channel":"frontieres","frontieres_auto":"true"}}` (chaque jour 10 h 17) |
| Avant les Frontières : épisode long publié | `publisher.yml` · `{"ref":"main","inputs":{"channels":"frontieres"}}` (dimanche 17 h 07) |

## Utilisation

Actions → **Générateurs de Vidéos IA** → `Run workflow` :
- `channel` : `all`, `mystery`, `finance`, `frontieres` ou `odette` ;
- `topic` : sujet imposé (vide = le réalisateur choisit) ;
- `archive_upload`, `bonhomme_upload` : décocher pour un **essai**. La vidéo reste dans l'artefact du run, en bas de la
  page, et rien n'est déposé ;
- `mystery_episode`, `bonhomme_episode` : reprendre ou refaire un épisode existant
  (ex. `episodes/finance/essais/inflation-style-casual`).

**Publication** : Actions → **Publisher [Bot]** → `channels` (ex. `mystery`). Le publieur prend la vidéo du jour
déposée sur Hugging Face pour chaque chaîne et la publie avec son titre et sa légende. Ne jamais lancer
`auracontent.cli.publish` ailleurs : il publie publiquement.

## Configuration (une seule fois)

Les secrets se créent dans Settings → Secrets and variables → Actions. Les YAML de `config/channels/` ne contiennent que
leurs **noms**. Pour travailler en local, copie `.env.example` en `.env`.

| Secret | Sert à |
|---|---|
| `CLAUDE_CODE_OAUTH_TOKEN` | le réalisateur (Claude dans Actions, `claude setup-token`) |
| `GEMINI_API_KEY`, `GEMINI_API_KEY_FINANCE` | voix Gemini, une clé par chaîne (quota compté par projet Google) |
| `HF_TOKEN` | dépôt des vidéos sur Hugging Face |
| `WIKIMEDIA_CONTACT` | User-Agent demandé par Wikimedia pour les archives |
| `YOUTUBE_API_KEY` | tendances YouTube lues par le réalisateur |
| `ZERNIO_API_KEY_<CHAÎNE>`, `YOUTUBE_ACCOUNT_ID_<CHAÎNE>`, `TIKTOK_ACCOUNT_ID_<CHAÎNE>` | publication via Zernio (`MYSTERY`, `FINANCE`) |
| `RELEASE_TOKEN` | semantic-release |

## Arborescence

```
auracontent/
  channels/
    config.py            # lit config/channels/<chaîne>.yaml
    mystery/             # Shorts d'archives (plan → voix → planche → rendu)
    finance/             # bonhomme (dessin en code, voix, musique, bruitages)
  services/
    audios/              # voix commune (Gemini, Edge)
    publishing/          # Hugging Face, Zernio, légendes
    tendances/           # ce qui marche sur YouTube
  cli/publish.py         # publication (uniquement via publisher.yml)
config/channels/         # publication, habillage, tendances de chaque chaîne
assets/                  # polices, logos, bannières, filigranes de chaque chaîne
episodes/
  mystery/<date>-<slug>/ # plan.json, stills.jpg, voice/timing.json (le reste est refait au rendu)
  finance/<date>-<slug>/
docs/                    # la méthode complète de chaque chaîne ; img/ (ce README)
scripts/                 # contrôles, aperçus du README
tests/                   # par chaîne, workflow, publication
```

## Workflows

| Workflow | Déclenchement | Rôle |
|---|---|---|
| `generator_video.yml` | cron-job.org / manuel / `repository_dispatch` (`trigger-videos`) | une tâche par chaîne : réalisation, rendu, contrôle du son, dépôt sur Hugging Face |
| `publisher.yml` | cron-job.org / manuel | publie la dernière vidéo de chaque chaîne demandée via Zernio |
| `tests.yml` | push / PR | ruff + pytest |
| `release.yml` | push sur `main` | semantic-release (version, `CHANGELOG.md`) |

## En local

```bash
uv sync --group default --group media --group dev

# C'est arrivé ici
uv run python -m auracontent.channels.mystery.cli episodes/mystery/<épisode> stills      # puis render

# Le Fric en Clair
uv run python -m auracontent.channels.finance.cli episodes/finance/<épisode> check
uv run python -m auracontent.channels.finance.cli episodes/finance/<épisode> voice      # --preview : sans voix
uv run python -m auracontent.channels.finance.cli episodes/finance/<épisode> stills     # puis render

# vérifications avant de pousser
uv run ruff check --select F821,F811,F823 . && uv run pytest -q
```

## Licences des contenus

- **Archives** : uniquement des documents libres (domaine public, CC0, CC BY, CC BY-SA) de Wikimedia Commons, avec leur
  licence vérifiée à chaque téléchargement. Les crédits sont dans `img/credits.json` de chaque épisode.
- **Polices** : SIL OFL, voir `assets/*/fonts/`.
