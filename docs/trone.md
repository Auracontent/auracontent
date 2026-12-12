# Le Trône Vide : shorts d'archives sur l'histoire de l'Afrique (chaîne `trone`)

**Même format, même moteur et même méthode que « C'est arrivé ici »** : suis `docs/mystery.md` à la lettre (section 0
les tendances, faits sourcés, archives libres de Commons, voix dirigée, 90 à 115 mots, question ouverte, fin qui
boucle, planche contrôlée, pas de tic d'écriture). Ce fichier ne dit que ce qui change.

- Moteur : `auracontent/channels/mystery/` (CLI `python -m auracontent.channels.mystery.cli <épisode> …`).
- Épisodes : `episodes/trone/<date>-<slug>/` ; essais hors série : `episodes/trone/essais/<slug>/`.
- Modèle : `episodes/trone/essais/abomey-tresors-royaux/plan.json` (le roi-requin d'Abomey, l'essai qui a lancé la
  chaîne).
- Tendances : `.tendances/trone/tendances.md` (requêtes dans `config/channels/trone.yaml`).

## 1. Choisir l'histoire

- **Un roi, un objet, un royaume, une femme ou un homme réel** de l'histoire africaine, avec un paradoxe qu'on comprend
  en une phrase : « Un roi mi-homme, mi-requin est resté 129 ans à Paris » (Abomey), « L'homme le plus riche de
  l'histoire a fait chuter le prix de l'or au Caire » (Mansa Moussa), « Une armée de femmes a fait reculer la France »
  (les Agojié du Dahomey).
- **Le nom du titre** : la chaîne dit qu'un trône est vide, chaque vidéo dit à qui il était. Le spectateur doit sentir
  qu'il découvre quelque chose que l'école ne lui a pas appris.
- **Priorité aux histoires qui touchent aussi la France, la Belgique ou le Canada** (objets rendus, personnages passés
  par Paris, batailles contre une armée européenne, inventions reprises ailleurs) : c'est là que la vue rapporte, et
  c'est l'audience qui partage.
- Varie les régions (Afrique de l'Ouest, du Nord, de l'Est, centrale, australe) et les époques (de l'Égypte et Koush
  aux indépendances) : jamais deux épisodes de suite sur le même royaume.

## 2. Le ton

- **Les faits, rien que les faits** : ni misérabilisme, ni discours militant, ni « on vous a menti ». Une histoire
  coloniale se raconte par ce qui s'est passé (dates, ordres, chiffres, lois), sans adjectif qui juge à la place du
  spectateur. Un fait disputé se dit disputé, avec la source de chaque version.
- **Jamais de cliché** : pas de « tribus », pas de « continent mystérieux », pas d'Afrique vue comme un seul pays. On
  nomme le royaume, le peuple, la ville, le pays d'aujourd'hui.
- **Les noms se disent juste** : écris dans `"say"` la prononciation d'un nom difficile (« Béhanzin » :
  « Bé-han-zine »), et vérifie l'orthographe française usuelle (Wikipédia en français).

## 3. Les archives

- Les mêmes règles que mystery (Commons, licence libre, regarder chaque image). Les meilleures sources : photos
  d'objets de musée (statues, trônes, masques, manuscrits, souvent CC BY-SA), gravures de presse du XIXe siècle,
  portraits, photos anciennes des lieux.
- **Respect des personnes photographiées** : pas de photo humiliante (zoos humains, corps exposés, prisonniers
  enchaînés montrés comme un spectacle) pour faire de l'effet. Si l'histoire en parle, on le dit, et on montre un
  document, un lieu, un objet.
- **Plan 0** : l'objet ou le visage lui-même, plein cadre (la statue du roi-requin a ouvert l'essai Abomey).

## 4. La carte (remplace la carte de France de mystery)

- Dans les 4 premières secondes : un plan `map` qui **part de l'Afrique entière et zoome sur le pays d'aujourd'hui**,
  avec un `pin` sur la ville et, dans `names`, le pays, les voisins et la mer ou le fleuve : une carte sans nom paraît
  vide (essai Abomey, 12/12 : seulement « Bénin » et « golfe de Guinée »).
- Le spectateur doit pouvoir dire « c'est au Bénin, à côté du Nigeria » : c'est la promesse de la chaîne.

## 5. L'habillage

Tout l'habillage vient de `config/channels/trone.yaml` (section `marque`), rien à écrire dans `plan.json` :
filigrane « le trône vide », mots clés et bandeau en **terre cuite** (jamais le jaune de « C'est arrivé ici »), texte
**ivoire**, titres en **Outfit Black**, phrase de fin « Abonne-toi : un royaume oublié chaque jour ». `header` et
`end_title` restent ceux de l'histoire (« LE ROI REQUIN D'ABOMEY · 1892 », « LES TRÉSORS D'ABOMEY »).

Identité de la chaîne (à plat, sans dégradé : pictogramme du trône vide, logotype dont l'accent du « ô » est une
couronne ; avatar, bannière, filigrane) : `assets/trone/images/`, refaite par
`uv run --with cairosvg python scripts/trone_identite.py`. Palette : indigo nuit #141B2E, terre cuite #D0573A,
ivoire #F2E6CF.
