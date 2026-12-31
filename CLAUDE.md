# AuraContent : consignes pour Claude

Shorts / TikTok sans visage, en français, réalisés par Claude. Trois chaînes : `mystery` (« C'est arrivé ici », patrimoine
français), `finance` (« Le Fric en Clair », ex-« Capital Simple ») et `frontieres` (« Avant les Frontières », histoire de l'Afrique,
un épisode long par semaine, de 8 à ~60 min selon la matière : écrit le lundi, voix lue au fil des jours,
publié sur YouTube le dimanche). Voir README.md pour l'architecture.

## Rangement : tout est classé par chaîne
- Code : un moteur par chaîne, **indépendants** (aucune chaîne n'importe le code d'une autre ; si une chaîne a besoin
  de ce qu'une autre sait faire, on le copie chez elle) : `auracontent/channels/mystery/`,
  `auracontent/channels/frontieres/`, `auracontent/channels/finance/` ; commun : `auracontent/services/`
  (voix, publication, tendances YouTube) et `auracontent/cli/publish.py`.
- Épisodes : `episodes/mystery/`, `episodes/finance/`, `episodes/frontieres/` (essais hors série : `essais/` dans chacun).
- Config : `config/channels/<chaîne>.yaml` (publication, tendances YouTube, habillage `marque`) ; doc : `docs/mystery.md`,
  `docs/finance.md`, `docs/frontieres.md` (chacune complète à elle seule).
- Workflow `generator_video.yml` : une tâche par chaîne (`mystery`, `finance`, `frontieres`). Rien d'autre : du code, un fichier
  ou une tâche qui ne sert à aucune chaîne se supprime (l'historique Git le garde).

## Mamie Odette (chaîne odette, EN TEST depuis le 31/12/2026)
Dessin animé d'humour en vertical, 100 % original, moteur à elle (`auracontent/channels/odette/`, CLI `python -m auracontent.channels.odette.cli`),
épisodes dans `episodes/odette/` : suis **docs/odette.md**. Test de 3 épisodes : la tâche `odette` se lance à la main (`channel` = `odette`),
n'est jamais dans `all` ; sans `odette_episode`, elle écrit elle-même la première idée libre de `episodes/odette/idees.md`. Publication
(31/12/2026, demande du créateur) : `config/channels/odette.yaml`, YouTube et TikTok, une vidéo de la file par passage du Publisher (case `odette_publier`).

## Règles du dépôt
- Messages de commit au format **conventional commits** (`feat(mystery): …`, `fix(finance): …`, `chore: …`, `docs: …`) :
  semantic-release s'en sert pour les versions. Description en français ou en anglais, courte.
- Avant de pousser : `uv run ruff check --select F821,F811,F823 .` et `uv run pytest -q`.
- Les YAML de `config/channels/` ne contiennent que des NOMS de variables d'environnement, jamais de secret.
- Ne jamais lancer `auracontent.cli.publish` hors du workflow `publisher.yml` : il publie publiquement.

## Shorts d'archives réalisés (chaîne mystery)
Avant d'écrire un short, quelle que soit la chaîne : regarde ce qui marche sur YouTube (section 0 de la doc de la chaîne).

Quand on te demande de réaliser un short (tâche `mystery` du workflow `generator_video.yml`, ou à la main), suis **docs/mystery.md** à la lettre :
choix de l'affaire, vérification des faits, voix dirigée, archives Commons, plans, habillage, musique, contrôle de la planche.
Modèle : `episodes/mystery/_exemple/plan.json`. Moteur : `auracontent/channels/mystery/` (CLI `python -m auracontent.channels.mystery.cli`).

- Tout fait (date, chiffre, nom, lieu) est vérifié dans une source citée dans `plan.json` ; une légende est dite « on raconte que ».
- Uniquement des archives libres de Wikimedia Commons : jamais d'image générée par IA ni de banque d'images dans ce format.
- Ce qui retient (22/12/2026, docs/mystery.md sections 1, 3 et 6) : un personnage ou monument célèbre et un choc concret
  dès la phrase 0 ; guerres, Napoléon, Révolution, rois, condamnés plutôt que lieux pittoresques ; carte seulement
  quand le récit dit le lieu, jamais avant 3 s ni 3 épisodes de suite.
- Depuis le 29/12/2026 : série « 101 départements, 101 histoires » (docs/mystery.md, section 1 bis ; liste `episodes/mystery/departements.md`) :
  accroche de 8 mots, retournement tardif, lieu aujourd'hui, promesse de l'épisode suivant. Test de 15 épisodes, bilan par le créateur.
- Depuis le 31/12/2026, en test : style « enquête » (`"style": "enquete"`, `enquete.py`, docs/mystery.md section 8 bis) pour les affaires qui tiennent sur au moins
  3 vraies preuves à montrer ; jamais deux épisodes de suite, le style habituel reste la règle.
- Le contrôle de la planche `stills.jpg` est obligatoire : lis-la, corrige le plan, recommence jusqu'à ce qu'elle soit propre.
- Si quelque chose bloque (pas assez d'archives, voix Gemini indisponible, faits invérifiables), écris le problème dans
  `PROBLEME.md` dans le dossier de l'épisode, commite et arrête-toi : ne publie jamais un short au rabais.

## Avant les Frontières (chaîne frontieres)
Shorts d'archives, moteur à elle (`auracontent/channels/frontieres/`, CLI `python -m auracontent.channels.frontieres.cli`) :
suis **docs/frontieres.md** à la lettre (complet à lui seul). Mêmes règles d'or que mystery (faits sourcés,
archives libres seulement : Commons, The Met, Library of Congress, Cleveland Museum of Art, Art Institute of Chicago, Smithsonian (CC0), Flickr Commons, Archives nationales américaines, Bibliothèque Kennedy (jfk.py), Voice of America (sources_plus.py), jamais Gallica ; films d'archives libres (Commons, Internet Archive en collections libres, Library of Congress, Europeana ;
jamais générés ou retouchés par IA, toujours montés avec notre récit, section 7 de la doc ; interprète français sur les
vraies voix étrangères, section 14) ; planche obligatoire, PROBLEME.md si ça bloque). Modèle : `episodes/frontieres/essais/abomey-tresors-royaux/plan.json`. L'habillage
(filigrane, noir, blanc et rouge, médaillon de l'Afrique, titres en Archivo ; carton final sans « abonne-toi » ; charte propre en cours, sans référence à une autre chaîne) vient de `config/channels/frontieres.yaml`.
Épisodes longs (depuis le 25/12/2026) : **style documentaire** (docs/frontieres.md, début de la section 12) : archives seules en noir et
blanc, lent, voix Charon, vraies voix, musique instrumentale discrète de la région de l'histoire (27/12/2026 ; `"music": {"region": "…"}`,
placée par le moteur), ni bruitage.
Depuis le 30/12/2026 (demande du créateur) : **images variées** (doc section 12) : `"nature"` de chaque image, jamais plus de 4 plans de même
nature de suite, reconstitutions réalistes d'objets et de lieux (en couleur, étiquette « IMAGE IA » obligatoire, ni visage ni personne réelle), 1er plan sur une preuve, adversaire dans la 1re minute, `plaques`, `citation`, `mots`, reconstitutions signalées ;
**carte animée** (`carte.py`, longs et Shorts), qui remplace la carte « papier ».
À partir du 01/01/2027 (demande du créateur) : **scènes documentaires** (`scenes.py`, doc section 7) : `table` (loupe sur la table lumineuse), `preuves`
(sources face à face), `balayage` (le sujet sort du noir) : 1 ou 2 par Short, 4 à 14 par long, coordonnées écrites après avoir ouvert l'archive.
Depuis le 28/12/2026 : champ `"recit"` écrit avant les phrases (une seule question, un point de vue, 4 à 6 scènes, 3 voix de 2 camps, un
doute dit) et contrôle image / voix obligatoire (doc section 12).
Depuis le 31/12/2026 (demande du créateur) : **miniatures « une idée »** (`miniatures.py`, doc section 11 : long : 2 à 4 mots ; Short : 1 à 3 lignes, 8 mots au plus, l'histoire comprise en voyant la miniature seule (`miniature_idee`) ; `miniature_style` différent
du long précédent et des 3 Shorts précédents (sept formats) ou `libre` (le réalisateur compose ses calques), plusieurs photos de la vidéo sur les longs, `miniature.jpg` regardée comme la planche, images créées par IA (`miniature_ia`, Cloudflare) encouragées quand l'archive ne raconte pas assez, visage d'une personne réelle toujours celui de l'archive) ; **Shorts** (doc section 14) : aucun carton au début, la
phrase dite s'affiche dès la 1re image ; fin sur un fait nouveau, coupe nette, `question_ecran` ; `videos_liees` dans la description des longs, leur question avant le 60e mot.
Ne pousse jamais ton travail sur `main` depuis une conversation : branche et demande de fusion (les tâches automatiques du dépôt ne changent pas).
Voix : Gemini Orus (modèle 3.8, dirigé comme un comédien, souffle de pièce), Chatterbox contrôlé en secours pour tout
l'épisode si Gemini ne répond pas (`voice/moteur.json`).
Positionnement validé le 16/12/2026 (section « Positionnement » de la doc, prime sur le reste) : un seul épisode
long publié par semaine, trois signatures (la scène d'abord, les preuves à l'écran, la carte d'avant sur celle
d'aujourd'hui), quatre collections.
Images : archives d'abord ; reconstitutions générées (personnages sans portrait authentique, lieux, scènes) permises
seulement avec une fiche de reconstitution sourcée, toujours signalées « RECONSTITUTION », jamais présentées comme
des archives (section « Positionnement » de la doc). Elles sont générées pendant `fetch` par Cloudflare Workers AI
(FLUX.1 schnell, gratuit, style gravure ; `reconstitutions.py`, plan `"type": "reconstitution"`, doc section 7) ;
les archives s'animent avec le relief et les ambiances `fx.atmo` (fumée, braises, poussière, lueur).
Format long : un récit continu sans cartons de chapitre, voix très grave et proche (doc section 12) ; deux vidéos ne se
ressemblent jamais (`"structure"` différente des 2 précédentes, musique qui change, doc section 13).
Format long, ce qui retient (21/12/2026, doc section 12) : une question avant le 110e mot, aucune annonce dans la 1re
minute, pas de détour par le présent dans l'ouverture, titre, miniature et 1re image sur la même scène, voix
`"rythme": "vivant"`. Shorts : écrits pour être des Shorts (`frontieres_format` = `short`, doc section 14), plus
d'extraits automatiques de l'épisode long ; déposés dans la file `frontieres_shorts`. Depuis le 27/12/2026 : 10 `"accroches"` avant
de choisir le `hook`, une légende qui finit sur une question qui se discute, et la `"serie"` du sujet, prise dans `sujets.md` (jamais inventée). Le sujet de la semaine choisi par le créateur
(`episodes/frontieres/shorts_choisis.md`, commande `choisis`) passe avant le choix du réalisateur. Tous les Shorts (depuis le 23/12/2026) : archives sombres (`"grade": "sombre"`, `"sous_titres": "bandeaux"`), cartons
`citation` et vraie voix des personnalités (`"parole"`, paroles.py : libre ou sous licence prouvée, jamais clonée par IA ;
un Short sur deux, trouvée automatiquement : `paroles conseil`, carnet `voix_verifiees.json`, `sources --paroles`, `paroles ecouter`),
doc section 14. Publication séparée (22/12/2026) :
Short écrit par le générateur quotidien (`channel` = `all`, ou `frontieres_short_auto`), publié par le publisher quotidien (`publisher.yml`, `channels` par défaut =
`mystery finance frontieres_shorts`) ; épisode long publié le dimanche (`channels` = `frontieres`). Doc section 14, « Rythme ».

## Shorts « expliqué par un bonhomme » (chaîne finance)
Quand on te demande un short « bonhomme » pour Le Fric en Clair (tâche `finance` du workflow `generator_video.yml`,
ou à la main), suis **docs/finance.md** à la lettre.
Modèle : `episodes/finance/essais/inflation-style-casual/plan.json` (style de la section 8). Moteur : `auracontent/channels/finance/` (CLI `python -m auracontent.channels.finance.cli`).

- **Depuis le 01/01/2027 (demande du créateur) : style « suisse »** (`"theme": "suisse"`, `suisse.py`, docs/finance.md section 9 ; modèle
  `episodes/finance/essais/frais-bancaires-suisse/plan.json`) : grille, une police, un seul rouge, **ni bonhomme ni personnages** ;
  trois natures d'image mélangées : chiffres, objets du quotidien (`dessins.py`), preuves (texte exact d'une source). Vidéos longues 16:9 :
  `finance_format` = `long`, `episodes/finance/longs/`, file `finance_longs`, docs/finance.md section 10.
- Chaque chiffre de la voix porte `source`, `calc` ou `exemple` (montant fictif dit comme un exemple) ; jamais d'ordre
  d'investir, de produit recommandé ni d'« abonne-toi ».
- Chaque épisode tient la suite annoncée par le précédent (`cli episodes/finance suite`, champ `suite_de`) ;
  un sujet imposé est `hors_suite` et réannonce la même suite.
- Épisodes d'avant : le bonhomme est celui du logo de Le Fric en Clair (blanc, corps plein, pièce d'or, « ?! ») ; ton franc, « sans langue
  de bois ». Ne copie jamais le personnage d'une autre chaîne.
- Le contrôle de la planche `stills.jpg` est obligatoire, comme pour les autres formats réalisés.
- Ce format ne touche à rien des autres chaînes (ni leur moteur, ni leurs épisodes, ni leur config) ; son moteur a sa
  propre copie de la timeline, de la voix Gemini et de l'alignement (`timeline.py`, `voix_base.py`, `align.py`).
