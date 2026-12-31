# Shorts d'archives réalisés (« C'est arrivé ici »)

Un short d'archives est **réalisé**, pas assemblé : une histoire forte, une archive choisie pour chaque phrase,
une caméra qui va vers ce dont parle la voix, des tampons posés sur le mot, une voix dirigée avec de vrais silences.
Le réalisateur (Claude, dans la tâche `mystery` du workflow `generator_video.yml`) écrit `plan.json` ; le moteur `auracontent/channels/mystery` fait le reste.

```
episodes/mystery/<AAAA-MM-JJ>-<slug>/
  plan.json            écrit par le réalisateur (versionné)
  img/<clé>.jpg        archives Commons (téléchargées, non versionnées) + img/credits.json (versionné)
  voice/voice.wav      voix recomposée (non versionnée) + voice/timing.json (versionné)
  stills.jpg           planche de contrôle (versionnée)
  out/<slug>.mp4       vidéo finale (non versionnée, envoyée sur Hugging Face)
```

Commandes (depuis la racine) :

```bash
uv run python -m auracontent.channels.mystery.cli episodes/mystery/<épisode> fetch    # archives
uv run python -m auracontent.channels.mystery.cli episodes/mystery/<épisode> voice    # voix Gemini dirigée
uv run python -m auracontent.channels.mystery.cli episodes/mystery/<épisode> stills   # planche stills.jpg
uv run python -m auracontent.channels.mystery.cli episodes/mystery/<épisode> render   # vidéo
uv run python -m auracontent.channels.mystery.cli episodes/mystery/<épisode> upload   # Hugging Face -> publisher
```

Modèle complet : `episodes/mystery/_exemple/plan.json`.

---

## 0. Regarder ce qui marche sur YouTube (avant d'écrire)

Le workflow prépare `.tendances/mystery/tendances.md` : les Shorts récents les plus vus de la niche (requêtes dans
`config/channels/mystery.yaml`, section `tendances`), le plus populaire d'abord, avec vues, durée, mots par seconde,
la miniature (`<id>.jpg`) et, quand YouTube la donne, la transcription de la voix (`<id>.txt`). À la main :
`uv run python -m auracontent.services.tendances mystery --out .tendances/mystery` (clé `YOUTUBE_API_KEY`).

1. Lis le rapport, **regarde chaque miniature** (Read sur le .jpg) et **lis chaque transcription**.
2. Relève ce que font les 3 plus vus : les mots et l'image des **2 premières secondes**, la **durée** et le nombre de
   mots par seconde, la question qu'ils ouvrent et quand ils y répondent, la **fin** (boucle, chute, appel), la
   **formule du titre** (longueur, mot connu en tête, paradoxe).
3. **Fais pareil** sur ton sujet : même type d'accroche, même longueur, même rythme, même fin. Si la recette des plus
   vus contredit une règle de cette doc (durée, structure), suis les plus vus et dis-le dans `"inspiration"`, sauf pour
   les règles qui protègent la chaîne (faits vérifiés et sourcés, archives libres de Commons, aucune image d'IA, pas de tic d'écriture).
4. Écris ce que tu reprends dans `plan.json` :
   `"inspiration": [{"url": "https://www.youtube.com/shorts/…", "vues": 1200000, "reprend": "accroche en question
   au présent sur le visage, 32 s, fin qui boucle sur la 1re phrase"}]`.
5. **Ne copie jamais** leur texte, leur titre, leurs images ni leurs personnages : c'est la recette qu'on reprend.

Sans clé YouTube ou si l'API échoue, le rapport le dit : cherche alors toi-même (WebSearch) les Shorts les plus vus
de la niche ce mois-ci, et fais de même avec ce que tu trouves.

## 1. Choisir l'affaire

- **Jour pour jour d'abord.** Lis la date du jour (`date +%F` ; si aucune affaire n'est imposée). Cherche d'abord une affaire de la ligne de la chaîne
  dont **l'anniversaire tombe aujourd'hui** (même jour, même mois, n'importe quelle année) : c'est le jour où les gens en
  parlent et où YouTube pousse le sujet. Sinon, dans les 3 jours qui viennent. Sinon seulement, une affaire hors calendrier.
  Écris-le dans `plan.json` : `"anniversaire": "MM-JJ"` (et l'année de l'événement dans `sources` comme d'habitude).
  Le jour même, la légende peut commencer par « Il y a 108 ans jour pour jour… » ; jamais dans la 1re phrase de la voix
  (pas de date en ouverture, section 3). Exemple raté : le dernier poilu mort le 11 novembre, publié le 30 novembre.
- Ligne de la chaîne : un **lieu ou un objet du patrimoine français** réel, nommable et montrable (trésor perdu, monument à
  l'histoire cachée, édifice au destin improbable, loi absurde liée à un lieu, découverte archéologique, disparition,
  exploit oublié). Outre-mer compris. Pas de fait divers criminel, pas de science générale.
- **Priorité à ce que tout le monde connaît** : l'affaire s'accroche à un personnage célèbre (Napoléon, Jeanne d'Arc,
  Louis XIV, Marie Curie…), un grand événement (Révolution, Grande Guerre…) ou un monument connu ; un lieu local est
  le décor, pas l'accroche. Mesuré sur la chaîne : « 11 novembre 1918, 10 h 45 » (Grande Guerre + un village) part bien,
  un village inconnu seul ne retient pas dans le flux.
  Vues au 12/12/2026 : Joconde 986 (11,8 fois la moyenne), mètre trop court 818, Déclaration des droits 774,
  contre 7 pour la Fête des lumières de Lyon (fête locale, accroche moins nette). Un objet ou un monument que
  **tout le monde connaît** + un paradoxe dessus, c'est ce qui marche ; un sujet local reste un décor.
- **Ce que notre public regarde (YouTube Studio, 28 jours au 22/12/2026)** : 58 % des vues ont plus de 55 ans, 82 %
  sont des hommes, 62 % en France. Les Shorts qui retiennent le mieux (67 à 70 % ont continué de regarder) ont tous
  **un personnage ou un monument célèbre et un choc concret** : Richelieu a perdu sa tête 178 ans dans la chapelle
  (69,7 %), les droits de l'homme votés dans un palais (68,9 %), la gare de 1900 condamnée par ses quais (67,9 %), le
  maréchal Ney fusillé et peut-être pas mort (67,6 %), le mètre trop court (67,0 %). Les plus balayés n'ont pas de
  drame clair : Van Gogh et sa chambre (41,4 %), le fort de Verdun (50,3 %), la statue de la Liberté à Paris (51,6 %).
  Les spectateurs qui reviennent viennent de la Grande Guerre (Trébuchon, 11 novembre 1918 : 31 % des nouveaux
  revenus) ; un titre à émojis attire des curieux qui ne reviennent pas (Champtoceaux : 2 088 vues, 6 % revenus).
  Donc : **guerres, Napoléon, Révolution, rois, condamnés, grands personnages**, avec une mort, une condamnation, une
  destruction, un vol ou une injustice ; un lieu pittoresque sans drame (une vallée, un village) ne passe pas.
- Il faut une **vraie histoire** : un paradoxe ou un retournement qu'on peut dire en une phrase
  (« La France a fêté une victoire qui n'a jamais eu lieu »). Une simple curiosité ne suffit pas.
- Il faut **au moins 6 archives libres** sur Wikimedia Commons : photos anciennes, cartes postales, gravures, unes de journaux,
  plans, cartes. Vérifie-le AVANT d'écrire (recherche Commons). Sans archives, change de sujet : pas d'image IA, pas de banque d'images.
- Pas de doublon : lis les `plan.json` de `episodes/mystery/` (titres et sources) et évite le même sujet, le même lieu
  ou la même époque que les 3 derniers épisodes.

## 1 bis. La série « 101 départements, 101 histoires » (validée par le créateur le 29/12/2026)

**Prime sur les sections 1, 3 et 10 en cas de contradiction.** Pourquoi : les Shorts récents retiennent bien (Lumière : 68 % ont continué),
mais presque personne ne s'abonne (1 pour 790 vues, 0 % de spectateurs réguliers). La série donne une raison de revenir.

- **Un épisode = un département**, le premier non fait de `episodes/mystery/departements.md`, ou celui que l'épisode précédent a promis.
  Liste épuisée : choisis un département et ajoute sa ligne. Le jour pour jour devient un bonus pour choisir le `suivant`. Une affaire
  imposée au lancement (`topic`) garde la série : trouve son département.
- **Le département n'est jamais l'accroche** : un nom ou un monument que tout le monde connaît, et un choc (section 1). Un village
  inconnu seul ne marche pas. Trois épisodes de suite ne portent pas sur le même personnage ni la même époque ; Napoléon, une fois par semaine au plus.
- **0-2 s, accroche** (`[accroche]`) : 8 mots au plus, le choc est déjà à l'image. **2-10 s** : un deuxième fait encore plus fort, pas de
  contexte (Noël 1914 y a perdu la moitié des gens).
- **Retournement** (`"retournement"` : numéro de la phrase) : après la moitié du récit, jamais annoncé avant. Il change ce qu'on
  croyait, il n'ajoute pas un détail. Vrai et sourcé, sinon change d'affaire. Pas deux épisodes de suite avec la même mécanique.
- **Le lieu aujourd'hui** : dans la 2e moitié, un plan du lieu tel qu'il est (photo libre récente de Commons), avec `"aujourdhui": true`.
- **Le bandeau** (`"header"`) porte le département : « OISE · 60 ». Pas de carte de France à chaque épisode (section 6 : même carte, impression
  de chaîne automatique).
- **La promesse** (`[promesse]`) : la dernière phrase annonce l'épisode suivant, « Prochain épisode, à Paris : l'homme qui a vendu la tour
  Eiffel. », jamais « demain » (la date de sortie peut bouger). `"suivant": {"code": "75", "accroche": "l'homme qui a vendu la tour Eiffel"}`.
  Vérifie avant que le suivant est faisable (faits et 6 archives libres) : la promesse sera tenue. Elle remplace la fin qui boucle.
- **La fin montre le prochain épisode** (à partir du 30/12/2026) : ajoute `"nom": "Paris"` dans `suivant`. Le carton s'écrit seul : « PROCHAIN
  ÉPISODE · PARIS », l'accroche, « ABONNE-TOI POUR NE PAS LE RATER » (`end_title` n'est plus affiché). Le dernier plan, avec
  `"prochain": true` (`[prochain]`), montre le lieu ou le personnage du suivant, dans une archive libre pas encore vue, dès que la voix
  dit « Prochain épisode ». Il ne dévoile pas le retournement du suivant.
- `"departement": {"code": "60", "nom": "Oise"}`. La légende finit par une question : « Quel département ensuite ? », ou un choix de
  l'histoire à discuter ; jamais « Tu connaissais cette histoire ? ».
- Épisode fait : dans le même commit, `[x]` et ` → <dossier>` dans `departements.md`, et la ligne du suivant s'il n'y est pas.
- **Au 15e épisode**, signale dans le message de commit que le test est fini : le créateur fait le bilan et décide.

## 2. Vérifier les faits

- Source principale : l'article Wikipédia FR, plus au moins une autre source (Wikipédia EN, musée, archives, presse).
- Chaque date, chiffre, nom et lieu de la voix est vérifié dans une source. Une légende se dit « on raconte que ».
- Les URL vont dans `"sources"`.

## 3. Écrire la voix (`"lines"`)

- **90 à 115 mots, 30 à 40 s** (refusé au-delà de 115 : `[longueur]`). Mesuré sur la chaîne : la Joconde (49 s,
  1 100 vues, la meilleure) n'était regardée que **12 s en moyenne**, 47 % balayaient dès le début, et YouTube a
  cessé de la proposer au bout de 12 h. Un Short court est vu jusqu'au bout et revu : c'est ce qui le fait pousser.
  Une entrée de `lines` = une phrase de 6 à 15 mots (une phrase très courte est permise
  quand elle porte un fait : « Rien. », « Personne ne bouge. », « Le pont tient. »).
- **Une info nouvelle toutes les 2 à 3 s.** Rien qui plante seulement le décor (« le lundi, le Louvre est fermé ; un
  vitrier entre… ») : chaque phrase apporte un fait qui fait avancer l'histoire ou monter la question.
- **Une question ouverte dès l'accroche, résolue à la fin seulement** : le spectateur reste pour la réponse
  (« Pourquoi le voleur l'a-t-il gardée deux ans sous son lit ? »). Elle peut être posée par l'accroche elle-même
  ou par la phrase 1, jamais résolue avant la chute.
- **Fin qui boucle** (refusée sinon : `[boucle]`) : la dernière archive est celle du début, et la dernière phrase
  renvoie à la première, si bien qu'on enchaîne sur le début sans s'en rendre compte.
- **La phrase 0 nomme le personnage ou le monument connu et le choc**, dans les 5 premiers mots si possible :
  « Le maréchal Ney est fusillé… et il serait mort ailleurs. », « Richelieu a perdu sa tête pendant 178 ans. ». Jamais
  une curiosité douce (« Van Gogh a peint 74 tableaux dans une chambre… » : 41 % seulement ont continué).
- **La phrase 0 ne commence jamais par une date** (« Le 11 novembre 1918, … », « En 1420, … ») : mesuré sur la chaîne,
  l'ouverture datée garde 60 % des gens, le paradoxe 73 %. Elle dit le paradoxe en 9 à 14 mots, au présent
  (« Il meurt quinze minutes avant la fin de la guerre. Et l'armée change sa date. ») ; la date vient en phrase 1 ou 2.
- Structure : **accroche** paradoxale qui ouvre la question (phrase 0) → 2 ou 3 faits qui montent →
  **retournement** sur sa propre ligne → **chute** courte qui répond à la question et renvoie à la 1re phrase.
- **Le retournement n'a pas de formule.** « Sauf que… » revenait dans 16 épisodes sur 19 : le public entend venir le
  même script d'une vidéo à l'autre, et ça sonne « écrit par une IA ». Le retournement est un **fait**, dit sec, que le
  silence d'avant (`pause` 0,6 à 0,9 s) suffit à annoncer : une date qui tombe (« Trois jours plus tard, le pont
  s'effondre. »), un chiffre (« Coût final : six fois le devis. »), un nom (« Le coupable ? Le gardien lui-même. »),
  une action (« Le préfet signe quand même. »), une citation courte d'époque, une question du spectateur. Change de
  procédé d'un épisode à l'autre : relis les retournements des 3 derniers épisodes avant d'écrire le tien.
- Formules refusées par `check` / `stills` (`[tic]`) : « Sauf que », « Et pourtant », « Mais ce n'est pas tout »,
  « Mais attendez », « Accrochez-vous », « Le plus fou », « Et c'est là que », « Mais voilà », « Le problème »…
  Une phrase courte (4 mots au plus) déjà dite dans 2 des 8 épisodes précédents est refusée aussi : c'est un tic de la
  chaîne. Lis-toi à voix haute : si une phrase pourrait servir telle quelle dans une autre vidéo, réécris-la avec un
  détail qui n'appartient qu'à cette histoire.
- Dates et nombres en chiffres dans `text` (« le 10 mai 1927 ») : les sous-titres les montrent en jaune. Si la lecture peut
  hésiter (« 25 000 $ », « 5 h 17 », chiffres romains, sigles), écris aussi `"say"` : la phrase telle qu'elle doit être
  prononcée (« vingt-cinq mille dollars »). `say` sert à la voix, `text` aux sous-titres.
- Aucune phrase ne décrit ce qu'on voit déjà. Pas d'adjectifs creux (majestueux, fascinant, emblématique…).
- `"pause"` : silence après la phrase (défaut `voice.pause`, 0,35 s). 0,6 à 0,9 s avant le retournement et après une
  révélation. C'est ce qui fait le ton documentaire.
- `"direction"` : seulement sur 1 à 3 phrases clés (« Almost whispered, one word, final. »).

## 4. Diriger la voix (`"voice"`)

- `"name"` : la voix de la chaîne est **Orus** (ferme, un peu incrédule : le ton du paradoxe révélé), pour **toutes** les vidéos :
  une voix toujours identique fait reconnaître la chaîne. Une histoire grave se joue avec la même voix, plus lente et plus
  basse (`style`, `tempo`), jamais avec une autre voix (Charon, l'ancienne voix, n'est plus utilisée).
- `"style"` : une consigne en anglais **propre à l'histoire** : ton (grave pour une disparition, amusé pour une loi absurde,
  admiratif pour un exploit), rythme, où ralentir. Jamais la même consigne d'un épisode à l'autre.
- `"tempo"` (facultatif, 0,9 à 1,05) : ralentit ou accélère la voix sans changer sa hauteur.
- Si Gemini échoue, l'étape échoue : aucune voix de secours robotique n'est publiée.

## 5. Choisir et cadrer les archives

- `"images"` : `{"<clé>": "File:<nom exact sur Commons>"}`. Licences libres uniquement (le téléchargement vérifie).
- Après `fetch`, **regarde chaque image** (Read sur `img/<clé>.jpg`) et note où sont les visages, l'objet, le détail utile :
  ces coordonnées (0 à 1) servent aux cadrages.
- Une même archive sert **deux fois au plus** (variée par le cadrage) : cherche une archive de plus plutôt que de
  reprendre le même portrait quatre fois. Le héros en gros plan (visage, objet) sert pour l'ouverture.
- `"grade"` : `"clair"` par défaut (teinte chaude légère, image éclaircie, vignette douce) : dans le flux, une vidéo grise
  et sombre passe pour terne. `"sepia"` (ancien rendu, sombre) seulement si l'histoire est vraiment nocturne ou funèbre.
- Une archive par idée : chaque phrase montre ce qu'elle dit. Une étiquette ne nomme que ce qui est vraiment sur la photo
  (si la photo montre le fils, l'étiquette ne dit pas « sa mère »).

## 6. Les plans (`"shots"`)

Bornes en références de temps : `0`, `"L3"`, `"L3@0.5"`, `"L3.end"`, `"w:mot@L3"`, `"end"`, `"fin"`, avec décalage `"L3+0.4"`.
Les plans se suivent sans trou, du `0` à `"fin"` (carton final compris).

| Type | Usage |
|---|---|
| `image` | `keys: [[u, cx, cy, h], ...]` : la caméra va vers le sujet de la phrase. `h` 1,0 = image entière, 0,35 = détail. `fx`: `gray` (le faux, le passé), `dark`, `shake` (décollage, explosion), `depth` (relief 2.5D, 0 à 1,5 : voir plus bas) |
| `split` | deux personnes ou avant/après : `top`, `bottom`, `labels` |
| `map` | carte ancienne : `bbox`, `cam`, `pins` (apparaissent sur un mot), `route` (trajet, croix à l'arrivée), `names`, `fog` |
| `fog` | brouillard : disparition, océan, ellipse |
| `sign` | plaque de rue ou inscription : `lines` |
| `card` | carton daté : `title`, `sub` |

Règles :
- Un plan par phrase en général, deux pour une phrase longue. Jamais plus de 4 s d'image sans mouvement.
- Le premier plan est l'archive la plus forte, sous l'accroche. **Règle des chaînes d'histoire qui font des centaines de milliers
  de vues** (relevé du 2/12/2026 sur « histoire de France ») : on comprend le sujet **sans le son, en moins d'une seconde**.
  - Plan 0 : **l'objet ou le visage lui-même** (la Joconde, le portrait du personnage, le monument), compris en une
    demi-seconde sur un téléphone ; une une de journal chargée (Joconde, 11/12 : 47 % ont balayé) seulement si son gros
    titre se lit d'un coup d'œil. Le sujet remplit
    **au moins la moitié de l'écran** (`h` ≤ 0,6 sur le sujet) et **bouge dès la première image** (`keys` qui partent tout de suite).
    Jamais un paysage large, un village vu de loin ou une façade inconnue en ouverture.
  - **La carte n'est plus imposée (22/12/2026)** : la même carte de France qui zoome dans chaque vidéo donnait
    l'impression d'une chaîne automatique. Une carte vient **quand le récit dit le lieu** (jamais dans les 3 premières
    secondes : `[map]`) et **pas plus de 2 épisodes de suite** (`[map]` : lis les `shots` des 2 derniers épisodes).
    Les autres fois, situe le lieu autrement : un `label` (« REIMS · MARNE »), une plaque de rue (`sign`), une vue
    du monument, une une de journal, une carte postale d'époque. Varie aussi la carte elle-même quand elle revient :
    carte ancienne de la région, plan de la ville, trajet (`route`), plutôt que toujours la France entière.
  - L'accroche (`hook`) dit le paradoxe, pas le lieu : « UNE VICTOIRE / QUI N'A JAMAIS EU LIEU ».
- **Relief (`fx.depth`)** : une carte de profondeur (Depth Anything) fait glisser le premier plan de la photo un peu plus
  que le fond : l'archive prend du relief sans qu'on y invente rien. Le **premier plan l'a d'office** (1) ; ajoute
  `"depth": 1` aux plans de personnes, de bâtiments, de paysages, jamais aux documents plats (journaux, lettres, plans,
  cartes postales de texte) où le relief déforme l'écrit (`"depth": 0` pour l'enlever du premier plan si c'en est un).
  **Sur un plan en relief, cadrage presque fixe** : `h` varie de 0,1 au plus entre les clés (0,55 → 0,48), sans grand
  déplacement de `cx`/`cy`. Un fort zoom de cadrage (0,6 → 0,4) écrase le relief : on ne voit plus qu'un zoom
  (Colonne Vendôme, 2/12). C'est le glissement du premier plan devant le fond qui doit faire le mouvement.
  **Et cadrage large** (sauf le 1er plan) : `h` ≥ 0,85, par exemple 0,95 → 0,88, pour que le fond se voie autour du
  sujet. Un visage plein cadre (h = 0,65) ne montre presque pas de fond : le relief passe pour un simple panoramique
  (maréchal Ney, 5/12). Pour un gros plan sur un visage, mets `"depth": 0`.
- Une image ne revient pas deux fois de suite. Une même image peut revenir plus tard avec un autre cadrage.
- Les cadrages extrêmes (`h` < 0,35) floutent les petites images : vérifie sur la planche.

## 7. L'habillage

- `"hook"` : 2 ou 3 lignes de 22 caractères au plus, affichées 3,6 s ; la dernière (en jaune) est le retournement.
  Le carton est placé dans la bande que YouTube garde pour les miniatures des Shorts (y 240 à 1680) : la question se
  lit en entier sur la page de la chaîne (avant le 22/12, la 1re ligne y était coupée).
- `"header"` : le sujet et l'année (« L'OISEAU BLANC · 1927 »), affiché ensuite en haut. Si l'affaire entre dans une
  **série récurrente**, le header porte le nom de la série (« NAPOLÉON EST PASSÉ PAR LÀ · 1815 ») et la légende son hashtag :
  c'est ce qui fait reconnaître la chaîne d'une vidéo à l'autre. Séries : « NAPOLÉON EST PASSÉ PAR LÀ » (#napoleonicietla),
  « LA GRANDE GUERRE PRÈS DE CHEZ TOI » (#grandeguerreici), « LE PARIS QU'ON NE VOIT PLUS » (#parisdisparu),
  « LES ROIS ONT DORMI ICI » (#roisici). Une affaire hors série garde le header simple. Vise une vidéo de série sur deux.
- `"stamps"` : 1 à 3 tampons rouges au plus (`FAUX`, `DISPARUS`, `43 VICTOIRES`), posés sur le mot (`"at": "w:Rien@L6"`),
  jamais sur un visage : `"y"` (défaut 1060) se règle d'après la planche.
- `"labels"` : noms, lieux, dates (30 caractères au plus), le temps du plan.
- `"flash"` : flash blanc sur le retournement (`["L5"]`).
- `"keywords"` : noms propres et mots forts, en jaune dans les sous-titres (les chiffres le sont d'office).
- `"end_title"` : le nom de l'affaire sur le carton final (au-dessus de « abonne-toi : la prochaine est peut-être chez toi »).
- Zones sûres de la chaîne : rien d'important au-dessus de y = 200, sous y = 1440 ni à droite de x = 930. Le moteur les respecte
  (filigrane en haut à gauche, sous-titres à y = 1344).

**La miniature** (23/12/2026, validée par le créateur, sur le modèle des chaînes d'histoire qui font des centaines de
milliers de vues) : ce n'est plus une image de la vidéo, c'est une affiche faite par le moteur (`miniature.py`) :
- **le personnage en buste** (tête et épaules, pas un gros plan du visage) dans la moitié haute ; choisis pour elle un
  portrait net, de face ou de trois quarts : `"image"` (une clé de `"images"`, ajoutée exprès si besoin) et, si le
  visage n'est pas au centre, `"cadre": [x, y, zoom]` (fractions de l'image, zoom 1 = le plus large) ;
- **une phrase-choc en 2 ou 3 lignes** de 16 caractères au plus, qui contredit ce qu'on croit ou dit le geste
  incroyable, sans donner la réponse (« IL N'A *JAMAIS* VU / SON DOSSIER », « IL A FAIT / *RASER* LA / PRISON DU
  ROI ») ; **un seul mot en jaune**, entre deux étoiles ; jamais le titre recopié ;
- le logo « ICI » en haut à droite, ni sous-titre ni bandeau (le moteur s'en charge).
`"miniature": {"texte": ["IL A FAIT", "*RASER* LA", "PRISON DU ROI"], "image": "napoleon_buste"}` ; `lint` refuse un
épisode sans elle (`[miniature]`).

## 8. La musique (`"music"`)

`sections` (nappes + piano : `Dm` grave, `Am` mystère, `Dmaj` résolution), `pulse` (battement pendant la tension),
`rise` (montée jusqu'au choc), `drone` (bourdon après un choc), `hits` (impacts : retournement, révélation).
Le moteur ajoute un impact sur chaque tampon, un souffle à chaque coupe et un impact final, puis mixe à -14 LUFS.

## 8 bis. Le style « enquête » (`"style": "enquete"`, en test depuis le 31/12/2026)

Demande du créateur, d'après le style « Visual Investigation ». **Ce n'est pas le style de toutes les vidéos** : le style habituel reste la règle.

**Quand le prendre** : l'affaire tient sur des preuves qu'on peut MONTRER (une photo, un document, un objet, un trajet, une heure) et la chute vient
de leur rapprochement : vols, procès, disparitions, escroqueries, erreurs judiciaires. Au moins **3 archives réelles** qui prouvent quelque chose.
**Quand ne pas le prendre** : batailles, sacres, monuments, portraits, légendes, ou s'il faut remplir avec des schémas. **Jamais deux épisodes de suite**
(`[style]`), et au plus 2 sur 5. Bilan par le créateur après 3 épisodes publiés dans ce style.

- Les règles des sections 1 à 4 et 10 (série, faits, 85 à 115 mots, retournement, promesse) s'appliquent. `hook`, `keywords`, `stamps`, `labels` et `music` ne servent
  pas : le moteur affiche la phrase dite, et compose le son d'après ce qui apparaît à l'image.
- Types de plans et champs : en tête de `auracontent/channels/mystery/enquete.py`. Modèle : `episodes/mystery/essais/joconde-empreinte/plan.json`.
- **1er plan** : `preuves` ou `photo`, les pièces décisives côte à côte. Puis `titre`. Ensuite **une découverte par plan**, au moins 5 mises en page différentes. Vers la fin,
  `reunion` : toutes les pièces reliées à celle qui compte. Avec la série : un `photo` avec `"aujourdhui": true`, et un `photo` final avec `"prochain": true`.
- **Le rouge ne sert qu'à montrer.** Un cercle entoure ce que dit la voix, au moment où elle le dit. Place `x`, `y` en regardant l'archive (fractions de l'image entière).
- **Peu de mots à l'écran** : jamais la phrase du sous-titre recopiée. `source` dit ce que c'est (« photo de police »), en 30 caractères au plus.
- **Honnêteté** : un dessin s'appelle « schéma » ; une heure ou une durée approchée porte `≈` ; ce qui est discuté va dans `bilan`, colonne « non résolu ». `citation` montre
  un vrai document, et seulement son texte exact. Un nombre a sa source, deux si elle n'est pas officielle. Pas d'effet sur les morts.

## 9. Contrôle de la planche (obligatoire)

`stills` vérifie d'abord les règles de la chaîne (`auracontent/channels/mystery/lint.py`) et **refuse de faire la planche** si
la 1re phrase ouvre sur une date, si le 1er plan est trop large (`h` > 0,65), si une `map` arrive avant 3 s ou fait la 3e de suite, si une
archive revient plus de 2 fois, si un plan en relief zoome trop (écart de `h` > 0,12)
ou est cadré trop serré (`h` < 0,85, sauf le 1er plan), ou si le titre contient une date
en tête, « secret », un emoji ou un hashtag. Corrige
`plan.json`. Une exception vraiment justifiée s'écrit `"lint_ok": {"<règle>": "raison"}`. Depuis le 12/12/2026, aussi refusés : une voix de plus de 115 mots
(`longueur`), une fin qui ne revient pas à la 1re archive (`boucle`), un tic d'écriture (`tic`).
Les avertissements (`bandeau`) sont à juger, pas à ignorer.

Après `stills`, lis `stills.jpg` (temps des images dans `stills_times.json`) et corrige le plan puis recommence, tant qu'il reste :
- un tampon, une étiquette ou un sous-titre sur un visage ;
- une étiquette qui ne correspond pas à la photo ;
- une image floue (cadrage trop serré sur une petite image) ou sans rapport avec la phrase ;
- un texte coupé au bord, une carte dont le repère sort de l'écran ;
- deux images de suite presque identiques.

## 10. Légende et métadonnées

- `"title"` : 70 caractères au plus, un **paradoxe affirmé** qui commence par l'élément connu de tous (personnage,
  événement, monument) ; le lieu suit, avec son département s'il n'est pas célèbre. Modèle mesuré sur la chaîne :
  « La France a fêté une victoire qui n'a jamais existé » (72,8 % ont continué de regarder). Jamais « Découvrez le
  secret… », « mystère », « caché » seuls (36 % : nos pires), pas d'emoji, pas de majuscules d'emphase, pas de hashtag.
- `"caption"` : 1 ou 2 phrases qui donnent envie, puis **une question courte** qui appelle un commentaire (« Tu
  aurais pris quoi ? », « Il est passé par chez toi ? » ; jamais « Tu connaissais cette histoire ? », la même partout), puis **2 ou 3 hashtags** au plus : `#histoire` + le
  sujet + la série s'il y en a une (au-delà de 3, les hashtags n'aident plus). Le hashtag de marque `#cestarriveici` est
  ajouté à l'upload.
- `"commentaire"` : le 1er commentaire YouTube, **écrit pour cette vidéo** (28/12/2026), 200 caractères au plus. Un choix
  précis où chaque réponse se défend, avec les noms de l'histoire (« 30 francs par jour ou 20 % de la recette : tu aurais pris quoi ? »), jamais une phrase qui irait sous n'importe quelle
  vidéo, ni un fait absent de la voix. Sans ce champ, la question de la légende part, suivie d'une relance de la chaîne
  (`publish.first_comment`). Il reste à épingler à la main.
- **Miniature personnalisée** (22/12/2026 ; affiche composée depuis le 23/12, section 7) : `upload` dépose avec la vidéo
  `out/cover.jpg` (l'affiche de `miniature.py`, sinon l'image à 1,2 s) et le titre complet (`.title`, sinon YouTube reçoit le nom de fichier coupé à
  50 caractères). Après chaque publication, `publisher.yml` attend que YouTube ait traité la vidéo et pose la miniature
  (`auracontent/services/publishing/youtube_thumbs.py`, section `publish.miniatures` du YAML). Il faut une chaîne
  validée par téléphone et l'accès YouTube de la chaîne (secrets `YT_CLIENT_ID_MYSTERY`, `YT_CLIENT_SECRET_MYSTERY`,
  `YT_REFRESH_TOKEN_MYSTERY`, obtenus une fois avec `scripts/youtube_token.py`). Sans eux, la vidéo part sans miniature.
  L'accroche doit donc se lire en image fixe : sujet net, question dans le cadre 3:4 (section 7).
- **Playlist** : à la publication, chaque Short entre tout seul dans la playlist YouTube de son sujet (Napoléon,
  Grande Guerre, Révolution, condamnés et procès, rois, Paris disparu, sinon « Toutes les histoires »), créée si elle
  n'existe pas (`publish.playlists` de `config/channels/mystery.yaml`). Le hashtag de série dans la légende décide en
  premier : mets-le quand l'affaire entre dans une série (section 7).
