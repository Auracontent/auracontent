# Shorts « expliqué par un bonhomme » réalisés (Le Fric en Clair)

> **Style des épisodes datés du 01/01/2027 et après : section 9, « suisse »** (demande du créateur, 30/12/2026) : une grille, une police,
> un seul rouge, **ni bonhomme ni personnages**. Modèle : `episodes/finance/essais/frais-bancaires-suisse/plan.json`. Les sections 0 à 4
> et 7 restent valables ; les sections 5, 5 bis et 8 (bonhomme) ne servent plus qu'aux épisodes d'avant.
>
> **Style du 11/12/2026 au 31/12/2026 : section 8** (fond blanc, sous-titres mot à mot, voix Gemini dirigée,
> casting de personnages, objets vivants, ouverture directe sur les objets). Modèle :
> `episodes/finance/essais/inflation-style-casual/plan.json`. Le fond noir ne sert plus qu'aux anciens épisodes.

Format inspiré des chaînes d'explication à bonhomme : **un problème d'argent du quotidien que tout le monde vit,
expliqué par un bonhomme blanc sur fond noir**, avec une accroche qui pique, le mécanisme (souvent psychologique)
et une astuce concrète. 45 à 60 s en Short vertical ; le même plan peut sortir en vidéo longue 16:9 (`"format": "paysage"`).

**La chaîne s'appelle « Le Fric en Clair » : « L'argent, sans langue de bois. »** Le personnage est celui du logo :
bonhomme blanc à grosse tête ronde, corps plein, sourcils qui parlent, « ?! » au-dessus de la tête quand il ne comprend
pas, **la pièce d'or** qu'il brandit quand il a compris. Les couleurs : noir, blanc, **or**. Le lettrage du logo (Anton,
majuscules, blanc puis or) sert à l'accroche, aux chiffres et à la carte de fin ; l'écriture à la main au reste.
Ne jamais reprendre le personnage, les miniatures ni les titres d'une autre chaîne : on reprend un format, pas une identité.

**Le ton : sans langue de bois.** Franc, direct, un peu insolent, jamais méprisant : on dit les choses comme elles sont
(« Ta banque se gave sur ton découvert. »), on tutoie, on ne fait pas la leçon. Pas de jargon, pas de « il convient de ».

Le réalisateur (Claude, dans la tâche `finance` du workflow `generator_video.yml`) choisit le sujet, vérifie
les faits et écrit `plan.json` ; le moteur `auracontent/channels/finance` fait le reste (voix Gemini dirigée, dessin, musique).

```
episodes/finance/<AAAA-MM-JJ>-<slug>/
  plan.json            écrit par le réalisateur (versionné)
  voice/timing.json    minutage de la voix (versionné) ; voice/voice.wav non versionné
  stills.jpg           planche de contrôle (versionnée)
  out/<slug>.mp4       vidéo finale (non versionnée, envoyée sur Hugging Face)
```

Commandes (depuis la racine) :

```bash
uv run python -m auracontent.channels.finance.cli episodes/finance/<épisode> check     # contrôle bloquant (plan + repères)
uv run python -m auracontent.channels.finance.cli episodes/finance/<épisode> voice     # voix de Rémy (Edge TTS)
uv run python -m auracontent.channels.finance.cli episodes/finance/<épisode> stills    # planche stills.jpg
uv run python -m auracontent.channels.finance.cli episodes/finance/<épisode> render    # vidéo
uv run python -m auracontent.channels.finance.cli episodes/finance/<épisode> upload    # Hugging Face -> publisher
```

`voice --preview` donne un minutage estimé sans réseau ; une vidéo faite ainsi n'a pas de voix et `upload` la refuse.
Une voix enregistrée à la main remplace Rémy : `voice/lines/00.wav`, `01.wav`... (une par phrase).
Modèle complet : `episodes/finance/_exemple/plan.json`.

---

## 0. Regarder ce qui marche sur YouTube (avant d'écrire)

Le workflow prépare `.tendances/finance/tendances.md` : les Shorts récents les plus vus de la niche (requêtes dans
`config/channels/finance.yaml`, section `tendances`), le plus populaire d'abord, avec vues, durée, mots par seconde,
la miniature (`<id>.jpg`) et, quand YouTube la donne, la transcription de la voix (`<id>.txt`). À la main :
`uv run python -m auracontent.services.tendances finance --out .tendances/finance` (clé `YOUTUBE_API_KEY`).

1. Lis le rapport, **regarde chaque miniature** (Read sur le .jpg) et **lis chaque transcription**.
2. Relève ce que font les 3 plus vus : les mots et l'image des **2 premières secondes**, la **durée** et le nombre de
   mots par seconde, la question qu'ils ouvrent et quand ils y répondent, la **fin** (boucle, chute, appel), la
   **formule du titre** (longueur, mot connu en tête, paradoxe).
3. **Fais pareil** sur ton sujet : même type d'accroche, même longueur, même rythme, même fin. Si la recette des plus
   vus contredit une règle de cette doc (durée, structure), suis les plus vus et dis-le dans `"inspiration"`, sauf pour
   les règles qui protègent la chaîne (chiffres sourcés, jamais d'ordre d'investir, ton bonhomme et ton style fond blanc, la suite promise).
4. Écris ce que tu reprends dans `plan.json` :
   `"inspiration": [{"url": "https://www.youtube.com/shorts/…", "vues": 1200000, "reprend": "accroche en question
   au présent sur le visage, 32 s, fin qui boucle sur la 1re phrase"}]`.
5. **Ne copie jamais** leur texte, leur titre, leurs images ni leurs personnages : c'est la recette qu'on reprend.

Sans clé YouTube ou si l'API échoue, le rapport le dit : cherche alors toi-même (WebSearch) les Shorts les plus vus
de la niche ce mois-ci, et fais de même avec ce que tu trouves.

## 1. Choisir le sujet

**D'abord, la suite promise.** Chaque épisode finit en annonçant le suivant (« la suite : comment tenir jusqu'au 30 »).
Cette promesse est tenue : lance `uv run python -m auracontent.channels.finance.cli episodes/finance suite`.
- S'il affiche une suite promise, **c'est le sujet de l'épisode**, et `plan.json` porte `"suite_de": "<dossier qui l'a annoncée>"`.
- Si un sujet est imposé (tâche lancée avec un sujet), l'épisode est hors suite : `"hors_suite": "sujet imposé"`, et sa
  carte de fin **réannonce la même suite** (même `next`, même dernière phrase de voix) ; elle reste due à l'épisode suivant.
- Un épisode en échec (`PROBLEME.md`) ou un essai non publié (`ESSAI.md`, posé par le workflow) ne compte pas :
  sa promesse n'existe pas.
- `check` refuse un plan qui ne respecte pas ces règles. La suite que tu annonces à ton tour doit être un sujet que tu
  sais pouvoir traiter et sourcer demain (pas de promesse vague comme « un secret incroyable »).

S'il n'y a aucune suite promise (premier épisode), choisis librement :

- **Un problème d'argent que le spectateur vit lui-même** : être à découvert, ne pas arriver à épargner, les
  abonnements oubliés, les achats d'impulsion, le paiement en plusieurs fois, les soldes, la carte sans contact,
  le crédit renouvelable, la comparaison aux autres, l'argent et le stress, les frais bancaires...
- Le cœur de la vidéo est **un mécanisme** qu'on peut dessiner : un biais (biais du présent, ancrage, aversion
  à la perte, effet de dotation...), une technique commerciale, un calcul qui surprend.
- Pas de doublon : lis les `plan.json` de `episodes/finance/` et évite le même sujet que les 10 derniers
  (la suite promise n'est pas un doublon : elle prolonge l'épisode d'avant sous un autre angle).

## 2. Vérifier les faits

- Un fait (une étude, un biais, une loi, un taux, un frais bancaire) est vérifié dans une source fiable :
  Banque de France, AMF, Insee, INC / 60 Millions de consommateurs, service-public.fr, institut de la finance
  comportementale, articles scientifiques (HAL, revues). Chaque source va dans `"sources"` (`name` + `url`).
- **Chaque phrase qui contient un chiffre porte `source`, `calc` ou `exemple`** :
  - `source` : la clé d'une source (fait réel) ;
  - `calc` : un calcul fait à partir de chiffres sourcés ;
  - `exemple: true` : un **montant fictif présenté comme un exemple** (« Imagine : ton salaire de 1 850 € »).
    La phrase doit le faire comprendre (« imagine », « disons », « par exemple »).
- `check` refuse un plan qui ne le fait pas, et tout chiffre sans `say`.

## 3. Règles de la chaîne

- On explique et on donne des **habitudes** de budget (mettre de côté le jour de la paie, attendre 48 h avant un achat,
  couper les abonnements inutiles). **Jamais de produit financier recommandé, jamais d'ordre d'investir**
  (achète, investis, place, vends, emprunte, souscris...), jamais de promesse (rendement garanti, sans risque, devenir
  riche) : `check` les refuse.
- Pas de moquerie du spectateur : le bonhomme vit le problème avec lui (« t'es à découvert » est un constat, pas un reproche).
- **Pas d'« abonne-toi »** ni à l'écran ni dans la voix : la fin annonce le prochain sujet, c'est elle qui donne
  envie de revenir. `check` refuse « abonne » dans un titre ou une carte de fin.
- La carte de fin affiche d'office « Contenu pédagogique, pas un conseil en investissement. »

## 4. Écrire la voix (`"lines"`)

- **Short vertical : 110 à 150 mots prononcés** (le contrôle accepte 90 à 165), soit 45 à 60 s.
  Vidéo longue (`paysage`) : 400 à 1 700 mots.
- Une entrée = une phrase de 3 à 15 mots, tutoiement, ton de grand frère, un peu d'humour, aucun jargon.
- Structure :
  1. **accroche** (phrase 0, **10 mots au plus**, `check` le vérifie) : une vérité qui pique, dite cash, adressée au
     spectateur, qui donne envie de savoir pourquoi (« Tu paies des trucs que tu n'utilises plus. », « Ta banque gagne
     de l'argent quand t'es à découvert. »). Jamais d'introduction (« Aujourd'hui on parle de… »), jamais de question molle ;
  2. **la situation** en 3 à 5 phrases, avec un exemple chiffré qu'on voit (salaire, dépenses) ;
  3. **le retournement** : « Le problème, ce n'est pas X. C'est Y. » puis le mécanisme en 2 ou 3 phrases ;
  4. **l'astuce** : une habitude concrète, montrée ;
  5. **la suite** : le sujet du prochain épisode (« La suite : comment tenir jusqu'au 30 sans te priver. »), le même que
     le `next` de la carte de fin. Ce sera le sujet obligatoire de l'épisode suivant (section 1).
- Chiffres en chiffres dans `text`, **`say` obligatoire dès qu'il y a un chiffre** (la phrase telle que Rémy la lit).
- `"pause"` : silence après la phrase (défaut 0,3 s) ; 0,5 à 0,6 s après l'accroche, avant le retournement et avant la suite.

## 5. Les scènes (`"scenes"`)

Chaque scène commence à `"from"` (références de temps : `0`, `"L3"`, `"L3@0.5"`, `"L3.end"`, `"w:mot@L3"`, `"L3+0.4"`)
et dure jusqu'à la suivante. La première est une `accroche` à `0`, la dernière une `fin`.

Champs communs :
- `title` : la phrase clé écrite à la main en haut (60 caractères au plus ; c'est aussi ce que lit un spectateur sans
  le son, donc elle résume la voix) ; `title_color` (`blanc`, `rouge`, `jaune`, `vert`, `or`, `gris`) ; `title_at`.
- `title2` : une 2e ligne qui arrive plus tard (jaune par défaut), `title2_at`, `title2_color`.
- `bonhomme` : `expr` (`neutre`, `content`, `triste`, `choc`, `stresse`, `pense`, `fier`, `malin`, `colere`), `arms`
  (`bas`, `haut`, `tete`, `montre`, `pouce`, `salut`, `menton`, `piece` (il brandit la pièce d'or du logo), `hanches`),
  `pos` (`gauche`, `centre`, `droite` ; vertical seulement), `cache`, et **`reactions`** :
  `[{"at": "L5", "expr": "stresse"}, {"at": "L6@0.5", "arms": "tete", "hop": true}]`.
  `choc` affiche « ! », `pense` « ? », `stresse` « ?! » et une goutte de sueur. `hop` le fait sauter ; `choc`, `colere`,
  `hop` ou `"zoom": true` donnent un coup de zoom et un tremblement de caméra avec un impact sonore.
- `pluie` : pluie grise sur toute l'image (coup dur ; pas dans l'accroche, qu'elle rend triste au lieu de choquante).

| Type | Champs | Usage |
|---|---|---|
| `accroche` | `title` (30 caractères au plus : 2 lignes énormes, blanc puis or), `chiffre` (un montant qui claque en or, avec `chiffre_at`), `carte` (« -312 € » sur une carte bancaire), `carte_at`, `sous_titre`, `sous_titre_at` | la 1re image : le problème |
| `compteur` | `value`, `start`, `format` (« {n} € »), `count_at`, `count_seconds`, `color`, `legende`, `pieces` (`pile` ou `fuite`) | un montant qui monte ou qui fond |
| `notifications` | `items` (1 à 5, « Livraison -24 € »), `at` (une référence par notification), `compteur` {`start`, `value`, `format`, `fuite`} | les petites dépenses qui s'accumulent |
| `choix` | `left` / `right` {`label`, `value`, `at`, `couleur`}, `cerveau` (bulle avec un cerveau, oui par défaut), `pick` (0 ou 1), `pick_at`, `pick_label` | deux options, le cerveau choisit |
| `repartition` | `source_label` (« salaire »), `parts` (1 à 3) {`label`, `at`, `couleur`, `bocal`, `fill`} | où part l'argent (épargne d'abord) |
| `liste` | `items` (1 à 3 phrases courtes), `at` | 2 ou 3 conseils ou conséquences |
| `fin` | `kicker` (« la suite : »), `next` (le prochain sujet) | carte de fin, le bonhomme salue |

- **Une scène par idée, 4 à 12 s**, et l'image suit la voix : chaque élément arrive quand la voix le dit (`at`, `count_at`,
  `pick_at` sur le mot exact avec `w:mot@Lx`). Le bonhomme **réagit** au moins une fois par scène.
- Un montant affiché (carte, compteur, notifications, boîtes) est le même que celui dit dans la voix.
- `"mood"` : `calme` ou `tension` (musique) ; `"format"` : `vertical` (défaut) ou `paysage`.

## 5 bis. Une accroche explosive (les 2 premières secondes décident de tout)

Le moteur fait déjà sa part : à l'image 0 le titre est **déjà écrit en entier** (énorme, au lettrage du logo), la caméra
arrive en coup de zoom avec un tremblement, des rayons dorés jaillissent, un impact sonore part, et chaque scène suivante
entre avec un whoosh et un petit coup de zoom. À toi de faire le reste :
- le titre de l'accroche dit le problème en 2 à 5 mots, au présent, à la 2e personne (« TU PAIES POUR RIEN »,
  « T'ES À DÉCOUVERT »), et la voix le dit en même temps (phrase 0 de 10 mots au plus) ;
- le bonhomme est en `choc` ou `stresse`, bras `tete`, dès l'image 0 (jamais `neutre`) ;
- s'il y a un chiffre choc vrai et sourcé, mets-le en `chiffre` avec `chiffre_at` sur le mot exact ;
- **une scène nouvelle toutes les 3 à 6 s** et au moins une réaction forte (`choc`, `hop`, `zoom`) par scène :
  quand rien ne bouge, le pouce swipe ;
- la première image doit faire une bonne miniature : lis l'image 0 de la planche comme si c'était une miniature.

## 6. Contrôle de la planche (obligatoire)

Après `voice` puis `stills`, lis `stills.jpg` (temps dans `stills_times.json`), corrige le plan et relance `stills` tant qu'il reste :
- un texte coupé, trop petit pour un téléphone, ou qui chevauche le bonhomme ou un autre texte ;
- un élément qui arrive avant ou après ce que dit la voix ;
- un montant affiché différent du montant dit ;
- une scène où le bonhomme ne réagit pas, ou qui ne montre pas ce que dit la voix.

`check` puis `stills` doivent passer sans erreur. Ne relance `voice` que si tu as changé le texte d'une phrase.

## 7. Légende et métadonnées

- `"title"` : 70 caractères au plus, franc et direct (« Pourquoi t'es toujours à découvert (expliqué par un bonhomme) »).
- `"caption"` : 1 ou 2 phrases, puis 4 à 6 hashtags (`#finance #argent` + le sujet). Les sources, la mention
  « pas un conseil » et `#lefricenclair` sont ajoutées à l'upload.
- `"commentaire"` (facultatif) : le 1er commentaire YouTube, écrit pour cette vidéo : une question précise sur le sujet,
  jamais un conseil. Sans ce champ, aucun commentaire n'est publié.

## 8. Variante « fond blanc » (objets dessinés, sous-titres mot à mot)

Deux champs du plan, l'un sans l'autre possible :
- `"theme": "blanc"` : fond blanc, encre noire, bonhomme blanc cerné de noir (défaut : `"noir"`).
- `"sous_titres": true` : la voix s'affiche par groupes de 1 à 3 mots sous l'image ; le bonhomme rapetisse pour leur laisser la place.

Scène `objets` : `items` (1 à 6) {`objet`, `at`, `prix` (`true` = « €€€ », ou un texte court comme « +6,8 % »), `pos` [x, y] et
`taille` dans le cadre 1000 x 560, `label`}, `fleches` {`at`, `n`, `sens` (`haut` / `bas`), `pos`, `hauteur`, `couleur`},
`chiffre` (+ `chiffre_at`, `chiffre_pos`). Objets : maison, voiture, courses, essence, billets, factures, ordi, tirelire,
cafe, salaire, telephone, baril. `"bonhomme": {"cache": true}` laisse toute la place aux objets.
`compteur` accepte `decimals` (« 5,2 % »). Essai : `episodes/finance/essais/inflation-style-casual/`.

Voix plus naturelle : `"voice": {"engine": "gemini", "name": "Achird", "style": "<consigne en anglais>", "tempo": 1.03}`.
Gemini lit tout le texte d'une seule prise (intonation de conversation), découpée ensuite aux silences ; `"direction"` sur
1 à 3 phrases clés. Clé `GEMINI_API_KEY_FINANCE` ; si Gemini échoue, l'étape échoue (pas de repli silencieux sur Rémy).
Une voix enregistrée à la main (`voice/lines/00.wav`...) reste la plus naturelle.

### Casting, objets vivants, carte source (fond blanc)

- `"persos"` (toute scène) : d'autres personnages entrent selon la voix : `narrateur`, `banquier`, `patron`, `vendeuse`,
  `mamie`, `etudiant`, `robot`, `etat`. Champs : `perso`, `at`, `pos` [x, y des pieds dans le cadre 1000 x 560], `taille`
  (0,5 à 0,65), `expr`, `arms`, `flip`, `bulle` + `bulle_at` (bulle de dialogue courte), `reactions` (`expr`, `arms`,
  `hop`, `bulle`). Tous gardent la grosse tête ronde du logo ; jamais le personnage d'une autre chaîne.
- Scène `objets` avec sous-titres : le bonhomme joue dans l'image, à gauche (`bonhomme.taille`, `bonhomme.at_xy`) ;
  `"cache": true` laisse la place aux autres personnages.
- Objets vivants : `"yeux"` (`neutre`, `content`, `choc`, `triste`, `mechant`) et `reactions` [{`at`, `yeux`}].
- `monstre` : le monstre « Inflation » (méchant récurrent, il mâche des pièces) ; `bureau` (`"devant": true` : posé devant
  le bonhomme) ; `tableau` (`texte` écrit à la craie, `texte_at`).
- `"citation"` : {`texte` (une phrase exacte de la source, 25 mots au plus), `surligne` (le morceau surligné au fil de la
  voix), `surligne_at`, `source`, `at`, `y`} : la carte « source » tapée, surlignée en jaune.
- Rythme : une image nouvelle toutes les 1 à 3 s ; un personnage ou un objet qui réagit à chaque idée.

## 9. Style « suisse » (à partir du 01/01/2027)

`"theme": "suisse"`, obligatoire (`check`). Moteur : `suisse.py`. Du papier, du noir, une seule police, et **un rouge : l'argent qui part**.
Le rouge glisse tout seul d'une scène à la suivante, c'est lui qu'on suit. La phrase dite est écrite sous l'image, mot à mot : pas de
`sous_titres`. Ni bonhomme, ni personnages, ni emoji : l'humour est dans les mots et dans la taille des chiffres. Musique : pulsation sèche, posée seule.

Dans le plan : `"sujet"` (24 signes, en haut de l'image), voix Gemini dirigée (section 8 ; ton sec, franc, un peu d'ironie).
Champs communs des scènes : `from`, `fond` (`papier` par défaut, `blanc`, `noir`), `at` (un repère par élément, sur le mot exact), `source`.

| Type | Champs | Usage |
|---|---|---|
| `barres` | `valeurs` (2 à 12 nombres, négatifs permis), `titre` (1 ou 2 lignes de 18 signes), `rouge` (n° de la barre), `montre` (montants écrits), `noms`, `seuil` + `seuil_nom` + `seuil_at` | un compte qui descend, une comparaison, une alerte |
| `mots` | `mots` (1 à 3 lignes de 18 signes), `rouge` (n° de la ligne), `debout` (2 lignes à la verticale et un carré rouge) | nommer le mécanisme, le retournement |
| `chiffre` | `valeur` (6 signes), `unite`, `note`, `valeur_at`, `note_at`, `plein` (`false` : sur papier, sinon sur rouge) | LE montant |
| `carres` | `n` (2 à 120), `vaut` (« 8 € »), `total`, `total_at` | une petite somme qui se répète ; `check` refait la multiplication |
| `tableau` | `titre`, `lignes` (2 à 6), `valeurs`, `rouge`, `rouge_at` | une facture, un contrat, une liste de tarifs |
| `face` | `gauche` / `droite` {`valeur`, `nom`}, `rouge` (0 ou 1) | deux montants face à face |
| `objets` | `objets` (1 à 3) {`objet`, `montant`, `nom`, `rouge`}, `titre` (1 à 3 lignes de 14 signes, à côté d'un seul objet), `at` | la situation : ce que le spectateur vit |
| `preuve` | `texte` (45 mots, mot pour mot, coupes « […] »), `surligne`, `source`, `source_nom`, `reference` (article, page, date), `zoom_at`, `surligne_at`, `surligne_seconds` | la source sur sa feuille, on s'approche, la phrase s'éclaire |
| `citation` | `texte` (25 mots, exact), `surligne`, `surligne_at`, `source`, `source_nom` | la preuve : loi, brochure, Banque de France |
| `fin` | `rappel` (3 {`valeur`, `note`} au plus), `next`, `kicker` | l'affiche à retenir et la suite |

- **L'idée visuelle d'abord** : avant d'écrire les scènes, trouve ce que le rouge représente dans CE sujet (un carré = 8 € ; une barre = un mois ;
  une ligne = la clause cachée) et fais-le grandir. Une scène qui ne montre que des mots ne suffit pas.
- **Trois natures d'image, toujours mélangées** (validé par le créateur, 30/12/2026) : les **chiffres** (barres, chiffre, carrés, face), les **objets**
  du quotidien, les **preuves**. Un Short a au moins une scène `objets` (`check`), et une `preuve` dès qu'un texte officiel dit la règle.
- **Objets** (`dessins.py`) : telephone, ticket, carte, cafe, courses, abonnement, essence, banque, maison, voiture, billets, contrat, colis, calendrier.
  Le téléphone fait défiler un solde (`"de": 140, "a": -200, "compte_at"`) et passe au rouge sous zéro. Le ticket s'imprime ligne à ligne (`lignes`
  [[nom, montant]], `lignes_at`, `total`, `total_at` ; `check` refait l'addition). Un objet montre ce que dit la voix, jamais un décor.
- **Preuve** : ouvre la source (WebFetch) et recopie son texte **mot pour mot** ; vérifie qu'il est en vigueur. Jamais une phrase résumée, traduite ou
  retrouvée de mémoire. Source illisible : pas de scène `preuve`, la voix dit la règle avec sa source.
- **1re image** : le problème en 2 à 5 mots, énormes (`barres` avec `titre`, ou `mots`, ou `chiffre`). Lis-la comme une miniature.
- **Une scène toutes les 3 à 6 s, jamais deux du même type de suite** (`check`). Un fond noir au retournement, une ou deux fois au plus.
- **Barres sans `montre`** = un dessin : la voix ne les présente pas comme des données. Avec `montre`, la hauteur est le vrai montant (`check`).
- Le premier élément d'une scène ouvre toujours la scène. Coupe donc la scène sur le mot qui l'amène (`"from": "w:960@L5-0.1"`).
- **16:9** (`"format": "paysage"`, 400 à 1 700 mots) : mêmes scènes, mises en page seules.
- Planche : refuse un texte trop petit au téléphone, une scène presque vide, un rouge qui ne veut rien dire.

## 10. La vidéo longue (16:9, 6 à 11 minutes ; demande du créateur, 30/12/2026)

Lancement : `generator_video.yml`, `channel` = `finance`, `finance_format` = `long` (`topic` pour imposer le sujet). Dossier :
`episodes/finance/longs/<AAAA-MM-JJ>-<slug>/`. `"format": "paysage"`, `"theme": "suisse"`, mêmes scènes que la section 9. Modèle de ton, de rythme et de
mélange d'images : `episodes/finance/essais/decouvert-ouverture-longue/plan.json` (une ouverture de 70 s ; son champ `"extrait": true` ne sert qu'à ce
modèle : jamais dans un épisode). Déposée dans une file à part (`finance_longs`), publiée sur YouTube seulement. Elle ne compte pas dans la suite des
Shorts ; son `next` est une question que l'épisode laisse ouverte.

**Une enquête, pas une liste de conseils** (`check` vérifie les points en gras) :
1. **0 à 30 s** : une situation que tout le monde vit, avec un montant (« Imagine : tu es à découvert de 200 €. »), le montant qui surprend, puis
   **LA question de l'épisode, avant le 90e mot**. Une seule question pour toute la vidéo.
2. **3 à 5 parties** : ce que tout le monde croit ; ce qui se passe vraiment (qui gagne de l'argent, comment) ; où c'est écrit (la preuve) ; ce que
   ça fait sur un an ; ce que tu peux faire. Chaque partie finit sur un fait qui ouvre la suivante, une relance toutes les 60 à 90 s.
3. **La réponse** à la question du début, dite clairement, avec le chiffre, puis un geste concret (une habitude, une ligne à chercher, une question à
   poser). Jamais un produit ni un ordre d'investir (section 3).

- **850 à 1 700 mots** ; vise 1 100. **`"repere"`** (titre de chapitre YouTube, 50 signes) sur la 1re phrase et au début de chaque partie, **3 à 7 en tout**.
- **Au moins une scène pour 24 mots, 6 scènes `objets`, 3 scènes `preuve` ou `citation`**. En gros : 40 % de chiffres, 30 % d'objets, 30 % de preuves.
- Le même exemple chiffré du début à la fin : ses montants restent cohérents d'une scène à l'autre (recalcule tout avant la voix).
- Fond noir : la question, le retournement, la preuve ; pas ailleurs.
- Un silence (`pause` de 0,8 à 1,2 s) après chaque grand chiffre et avant chaque nouvelle partie.
- La voix est lue en prises de ~340 mots, coupées de préférence aux `repere`. Si une prise échoue, relance `voice` : les prises réussies sont gardées.
- Sujets : un mécanisme qui se creuse (le vrai prix d'un découvert, comment une banque gagne de l'argent, ce que coûte un crédit sur 25 ans, pourquoi les
  petits prélèvements ruinent un budget). Jamais un sujet déjà fait dans `longs/`.
- `out/cover.jpg` : la 1re scène complète, à poser comme miniature sur YouTube. Écris cette scène comme une miniature.
