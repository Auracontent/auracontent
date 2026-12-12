# AuraContent : consignes pour Claude

Shorts / TikTok sans visage, en français, réalisés par Claude. Trois chaînes : `mystery` (« C'est arrivé ici », patrimoine
français), `finance` (« Le Fric en Clair », ex-« Capital Simple ») et `frontieres` (« Avant les Frontières », histoire de l'Afrique,
pas encore ouverte : `enabled: false`). Voir README.md pour l'architecture.

## Rangement : tout est classé par chaîne
- Code : `auracontent/channels/mystery/` (moteur d'archives, aussi utilisé par `frontieres`) et `auracontent/channels/finance/` ;
  commun : `auracontent/services/`
  (voix, publication, tendances YouTube) et `auracontent/cli/publish.py`.
- Épisodes : `episodes/mystery/`, `episodes/finance/`, `episodes/frontieres/` (essais hors série : `essais/` dans chacun).
- Config : `config/channels/<chaîne>.yaml` (publication, tendances YouTube, habillage `marque`) ; doc : `docs/mystery.md`,
  `docs/finance.md`, `docs/frontieres.md` (ce qui change par rapport à mystery).
- Workflow `generator_video.yml` : une tâche par chaîne (`mystery`, `finance`, `frontieres`). Rien d'autre : du code, un fichier
  ou une tâche qui ne sert à aucune chaîne se supprime (l'historique Git le garde).

## Règles du dépôt
- Messages de commit au format **conventional commits** (`feat(mystery): …`, `fix(finance): …`, `chore: …`, `docs: …`) :
  semantic-release s'en sert pour les versions. Description en français ou en anglais, courte.
- Avant de pousser : `uv run ruff check --select F821,F811,F823 .` et `uv run pytest -q`.
- Les YAML de `config/channels/` ne contiennent que des NOMS de variables d'environnement, jamais de secret.
- Ne jamais lancer `auracontent.cli.publish` hors du workflow `publisher.yml` : il publie publiquement.

## Shorts d'archives réalisés (chaîne mystery)
Avant d'écrire un short, des deux chaînes : regarde ce qui marche sur YouTube (section 0 de la doc de la chaîne).

Quand on te demande de réaliser un short (tâche `mystery` du workflow `generator_video.yml`, ou à la main), suis **docs/mystery.md** à la lettre :
choix de l'affaire, vérification des faits, voix dirigée, archives Commons, plans, habillage, musique, contrôle de la planche.
Modèle : `episodes/mystery/_exemple/plan.json`. Moteur : `auracontent/channels/mystery/` (CLI `python -m auracontent.channels.mystery.cli`).

- Tout fait (date, chiffre, nom, lieu) est vérifié dans une source citée dans `plan.json` ; une légende est dite « on raconte que ».
- Uniquement des archives libres de Wikimedia Commons : jamais d'image générée par IA ni de banque d'images dans ce format.
- Le contrôle de la planche `stills.jpg` est obligatoire : lis-la, corrige le plan, recommence jusqu'à ce qu'elle soit propre.
- Si quelque chose bloque (pas assez d'archives, voix Gemini indisponible, faits invérifiables), écris le problème dans
  `PROBLEME.md` dans le dossier de l'épisode, commite et arrête-toi : ne publie jamais un short au rabais.

## Avant les Frontières (chaîne frontieres)
Même format et même moteur que mystery : suis **docs/frontieres.md** (ce qui change : sujets africains, ton, carte de
l'Afrique) puis **docs/mystery.md**. Modèle : `episodes/frontieres/essais/abomey-tresors-royaux/plan.json`. L'habillage
(filigrane, noir, blanc et rouge façon Nota Bene, médaillon de l'Afrique, titres en Archivo, phrase de fin) vient de `config/channels/frontieres.yaml`.

## Shorts « expliqué par un bonhomme » (chaîne finance)
Quand on te demande un short « bonhomme » pour Le Fric en Clair (tâche `finance` du workflow `generator_video.yml`,
ou à la main), suis **docs/finance.md** à la lettre.
Modèle : `episodes/finance/essais/inflation-style-casual/plan.json` (style de la section 8). Moteur : `auracontent/channels/finance/` (CLI `python -m auracontent.channels.finance.cli`).

- Chaque chiffre de la voix porte `source`, `calc` ou `exemple` (montant fictif dit comme un exemple) ; jamais d'ordre
  d'investir, de produit recommandé ni d'« abonne-toi ».
- Chaque épisode tient la suite annoncée par le précédent (`cli episodes/finance suite`, champ `suite_de`) ;
  un sujet imposé est `hors_suite` et réannonce la même suite.
- Le bonhomme est celui du logo de Le Fric en Clair (blanc, corps plein, pièce d'or, « ?! ») ; ton franc, « sans langue
  de bois ». Ne copie jamais le personnage d'une autre chaîne.
- Le contrôle de la planche `stills.jpg` est obligatoire, comme pour les autres formats réalisés.
- Ce format ne touche à rien de la chaîne mystery (ni `auracontent/channels/mystery/`, ni `episodes/mystery/`, ni `config/channels/mystery.yaml`).
