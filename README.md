# AuraContent 🎬

Fabrique de vidéos d'histoire **sans visage, en français**, pour trois chaînes YouTube / TikTok. Chaque épisode est
**réalisé par Claude** dans GitHub Actions : il choisit l'histoire, vérifie les faits, cherche de vraies archives libres,
dirige la voix, écrit le plan de montage et contrôle la planche. Le moteur rend ensuite la vidéo en code (**aucune image
générée par IA**), la dépose sur **Hugging Face** (`soradata/AIShortvideos`), puis le **Publisher** la publie via Zernio.

<p align="center">
  <img src="docs/img/banniere-frontieres.jpg" width="820" alt="Bannière d'Avant les Frontières : « Votre Griot présente AVANT LES FRONTIÈRES, histoire de l'Afrique »">
</p>

## Ce qu'il fabrique

Chaque image ci-dessous a été rendue par le moteur, à partir des épisodes de `episodes/` : de vraies archives (Wikimedia
Commons, The Met, Library of Congress), cadrées, étalonnées et habillées en code.
Les aperçus animés sont refaits par le workflow après chaque vidéo déposée : ce sont quelques secondes de la dernière
vidéo de la chaîne (`scripts/apercu_gif.py`).

### C'est arrivé ici : une histoire vraie du patrimoine français en moins d'une minute

<p align="center">
  <img src="docs/img/mystery-apercu.gif" width="260" alt="Aperçu animé de C'est arrivé ici">
</p>

![Huit accroches de Shorts : le pont d'Avignon, la tour Eiffel condamnée, la statue de la Liberté à Paris, les canons de la colonne Vendôme, le maréchal Ney, la Joconde volée, Nostradamus, la chambre de Van Gogh](docs/img/cest-arrive-ici.jpg)

Short vertical (1080 x 1920) : un paradoxe dès la première image, des archives qui bougent (relief Depth Anything),
une carte qui situe le lieu, des sous-titres mot à mot et une voix Gemini dirigée comme un comédien.

### Avant les Frontières : l'histoire de l'Afrique, de 8 à 40 minutes

<p align="center">
  <img src="docs/img/frontieres-apercu.gif" width="560" alt="Aperçu animé d'Avant les Frontières">
</p>

![Neuf images de deux épisodes : la statue mi-homme mi-requin de Béhanzin, son portrait de 1895, le roi face à l'officier Dodds, les portes du palais d'Abomey, la carte des trésors restitués, le titre, l'attaque du laager de Blood River, des guerriers zoulous, « 3 blessés »](docs/img/avant-les-frontieres.jpg)

Documentaire 16:9 raconté d'un bout à l'autre, comme un film, sans cartons de chapitre. Un épisode par semaine, dont
le réalisateur choisit la durée selon la matière disponible. Il comprend des extraits de journaux d'époque, des films
d'archives libres, une musique propre à la région de l'histoire (kora et djembé au Sahel, krar en Éthiopie, mbira en
Afrique australe…), joués par de vrais instruments enregistrés (Freesound, CC0 et CC BY), et des transitions qui
suivent le récit.

### Le Fric en Clair : la finance perso « expliquée par un bonhomme »

Short vertical sur fond blanc : un bonhomme dessiné en code, des objets vivants, des chiffres sourcés et une suite
d'épisodes qui s'enchaînent.

## Les chaînes

| Chaîne (nom interne) | Format | Rythme | Doc | Code | Épisodes |
|---|---|---|---|---|---|
| **C'est arrivé ici** (`mystery`) | Short d'archives, patrimoine français | chaque jour | `docs/mystery.md` | `auracontent/channels/mystery/` | `episodes/mystery/` |
| **Avant les Frontières** (`frontieres`) | Documentaire long 16:9 sur l'histoire de l'Afrique (Shorts possibles) | 1 épisode par semaine, publié le dimanche | `docs/frontieres.md` | `auracontent/channels/frontieres/` | `episodes/frontieres/longs/` |
| **Le Fric en Clair** (`finance`) | Short « bonhomme », finance perso | chaque jour | `docs/finance.md` | `auracontent/channels/finance/` | `episodes/finance/` |

Les trois moteurs sont **indépendants** : aucune chaîne n'importe le code d'une autre. Consignes pour Claude (règles du
dépôt et de chaque format) : `CLAUDE.md`.

## Le pipeline

```mermaid
flowchart LR
  A[Ce qui marche sur YouTube<br/>services/tendances] --> B[Histoire + faits vérifiés<br/>Claude, plan.json]
  B --> C[Archives libres<br/>Commons, The Met, LoC,<br/>films Commons]
  C --> D[Voix dirigée<br/>Gemini Orus / Achird,<br/>secours Chatterbox]
  D --> E[Planche de contrôle<br/>règles lint + relecture]
  E --> F[Rendu en code<br/>caméra, relief, musique,<br/>vrais sons, mixage -14 LUFS]
  F --> G[Hugging Face<br/>titre + description]
  G --> H[YouTube + TikTok<br/>Zernio, publisher.yml]
```

Tout tourne dans GitHub Actions. Les horaires sont réglés sur **cron-job.org**, qui appelle l'API GitHub. Il n'y a
aucun horaire dans les workflows.

| Tâche cron-job | Quand (Paris) | Appel |
|---|---|---|
| Génération C'est arrivé ici + Le Fric en Clair | chaque jour | `generator_video.yml` · `{"ref":"main"}` (`channel` = `all`) |
| Génération Avant les Frontières | chaque jour, 10 h 17 | `generator_video.yml` · `{"ref":"main","inputs":{"channel":"frontieres","frontieres_auto":"true"}}` |
| Publication C'est arrivé ici + Le Fric en Clair | chaque jour | `publisher.yml` · `{"ref":"main"}` |
| Publication Avant les Frontières | dimanche, 17 h 07 | `publisher.yml` · `{"ref":"main","inputs":{"channels":"frontieres"}}` |
| Publication des 2 Shorts tirés de l'épisode | lundi et mardi, 17 h 07 | `publisher.yml` · `{"ref":"main","inputs":{"channels":"frontieres_shorts"}}` |

**Avant les Frontières se construit dans la semaine.** Le lundi, le réalisateur écrit l'épisode. La voix Gemini est
ensuite lue au fil des jours, selon le quota, et reprend chaque matin là où elle s'est arrêtée. Dès qu'elle est
complète, le workflow fait la planche, les sons et le montage, dépose la vidéo, puis la marque `publication.json`.
Le dimanche, elle est publiée. Détails : `docs/frontieres.md`, section 12.

## Utilisation

Actions → **Générateurs de Vidéos IA** → `Run workflow` :
- `channel` : `all` (C'est arrivé ici + Le Fric en Clair), `mystery`, `finance` ou `frontieres` ;
- `topic` : sujet imposé (vide = le réalisateur choisit) ;
- `archive_upload`, `frontieres_upload`, `bonhomme_upload` : décocher pour un **essai**. La vidéo reste dans l'artefact
  du run, en bas de la page, et rien n'est déposé ;
- `mystery_episode`, `frontieres_episode`, `bonhomme_episode` : reprendre ou refaire un épisode existant
  (ex. `episodes/frontieres/longs/2026-12-12-behanzin-palais-en-feu`). Sans `PROBLEME.md`, le workflow refait seul
  archives, voix (blocs déjà lus gardés), planche et rendu ;
- `frontieres_format` : `short` ou `long` ; `frontieres_auto` : le mode quotidien de cron-job.

**Publication** : Actions → **Publisher [Bot]** → `channels` (ex. `frontieres`). Le publieur prend la dernière vidéo
déposée sur Hugging Face pour la chaîne (du jour, ou de 6 jours au plus pour Avant les Frontières) et la publie avec
son titre complet, sa description (chapitres, sources, crédits) et, sur YouTube, la catégorie Éducation et la mention
« contenu synthétique ». Ne jamais lancer `auracontent.cli.publish` ailleurs : il publie publiquement.

## Configuration (une seule fois)

Les secrets se créent dans Settings → Secrets and variables → Actions. Les YAML de `config/channels/` ne contiennent que
leurs **noms**. Pour travailler en local, copie `.env.example` en `.env`.

| Secret | Sert à |
|---|---|
| `CLAUDE_CODE_OAUTH_TOKEN` | le réalisateur (Claude dans Actions, `claude setup-token`) |
| `GEMINI_API_KEY`, `GEMINI_API_KEY_FINANCE`, `GEMINI_API_KEY_FRONTIERES` | voix Gemini, une clé par chaîne (quota compté par projet Google) |
| `HF_TOKEN` | dépôt des vidéos sur Hugging Face |
| `WIKIMEDIA_CONTACT` | User-Agent demandé par Wikimedia pour les archives |
| `FREESOUND_API_KEY` | vrais instruments et bruitages d'Avant les Frontières |
| `YOUTUBE_API_KEY` | tendances YouTube lues par le réalisateur |
| `ZERNIO_API_KEY_<CHAÎNE>`, `YOUTUBE_ACCOUNT_ID_<CHAÎNE>`, `TIKTOK_ACCOUNT_ID_<CHAÎNE>` | publication via Zernio (`MYSTERY`, `FINANCE`, `FRONTIERES`) |
| `RELEASE_TOKEN` | semantic-release |

## Arborescence

```
auracontent/
  channels/
    config.py            # lit config/channels/<chaîne>.yaml
    mystery/             # Shorts d'archives (plan → voix → planche → rendu)
    frontieres/          # documentaires d'Avant les Frontières : archives, films (films.py), voix par blocs,
                         # musique par région (palettes.py, score.py), vrais sons (sons.py), montage long (frames.py),
                         # description YouTube (description.py)
    finance/             # bonhomme (dessin en code, voix, musique, bruitages)
  services/
    audios/              # voix commune (Gemini, Edge)
    publishing/          # Hugging Face, Zernio, légendes
    tendances/           # ce qui marche sur YouTube
  cli/publish.py         # publication (uniquement via publisher.yml)
config/channels/         # mystery.yaml, frontieres.yaml, finance.yaml : publication, habillage, tendances
assets/
  mystery/  frontieres/  finance/   # polices, logos, bannières, filigranes ; frontieres/sons/ = bibliothèque Freesound
episodes/
  mystery/<date>-<slug>/            # plan.json, stills.jpg, voice/timing.json (le reste est refait au rendu)
  frontieres/longs/<date>-<slug>/   # + publication.json une fois déposé
  finance/<date>-<slug>/
docs/                    # mystery.md, frontieres.md, finance.md : la méthode complète de chaque chaîne ; img/ (ce README)
scripts/                 # identité visuelle, contrôles
tests/                   # mystery/, frontieres/, finance/, workflow, publication
```

## Workflows

| Workflow | Déclenchement | Rôle |
|---|---|---|
| `generator_video.yml` | cron-job.org / manuel / `repository_dispatch` (`trigger-videos`) | une tâche par chaîne (`mystery`, `finance`, `frontieres`) : réalisation, rendu, contrôle du son, dépôt sur Hugging Face |
| `publisher.yml` | cron-job.org / manuel | publie la dernière vidéo de chaque chaîne demandée via Zernio |
| `tests.yml` | push / PR | ruff + pytest |
| `release.yml` | push sur `main` | semantic-release (version, `CHANGELOG.md`) |

## En local

```bash
uv sync --group default --group media --group dev

# C'est arrivé ici
uv run python -m auracontent.channels.mystery.cli episodes/mystery/<épisode> stills      # puis render

# Avant les Frontières
uv run python -m auracontent.channels.frontieres.cli episodes/frontieres/longs/<épisode> fetch    # archives + films
uv run python -m auracontent.channels.frontieres.cli episodes/frontieres/longs/<épisode> stills   # puis render
uv run python -m auracontent.channels.frontieres.sources "Dahomey" [--films]                     # chercher des archives libres
uv run python -m auracontent.channels.frontieres.sons liste                                      # bibliothèque de sons

# Le Fric en Clair
uv run python -m auracontent.channels.finance.cli episodes/finance/<épisode> check
uv run python -m auracontent.channels.finance.cli episodes/finance/<épisode> voice      # --preview : sans voix
uv run python -m auracontent.channels.finance.cli episodes/finance/<épisode> stills     # puis render

# vérifications avant de pousser
uv run ruff check --select F821,F811,F823 . && uv run pytest -q
```

## Licences des contenus

- **Archives** : uniquement des documents libres (domaine public, CC0, CC BY, CC BY-SA) de Wikimedia Commons, The Met
  (Open Access) et la Library of Congress (sans restriction connue), avec leur licence vérifiée à chaque téléchargement.
  Les crédits sont dans `img/credits.json` de chaque épisode et dans la description des vidéos. Pas de Gallica : la BnF
  fait payer l'usage commercial.
- **Sons** (Avant les Frontières) : vrais enregistrements Freesound, CC0 ou CC BY seulement, avec les auteurs CC BY
  crédités dans la description. Les autres musiques sont synthétisées en code.
- **Polices** : Archivo, Montserrat, Caladea (SIL OFL), voir `assets/*/fonts/`.
