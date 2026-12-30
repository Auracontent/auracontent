# Avant les Frontières : shorts d'archives sur l'histoire de l'Afrique (chaîne `frontieres`)

Un short d'archives est **réalisé**, pas assemblé : une histoire forte, une archive choisie pour chaque phrase,
une caméra qui va vers ce dont parle la voix, des tampons posés sur le mot, une voix dirigée avec de vrais silences.
Le réalisateur (Claude, dans la tâche `frontieres` du workflow `generator_video.yml`) écrit `plan.json` ; le moteur
de la chaîne, `auracontent/channels/frontieres/`, fait le reste. Cette chaîne a son propre moteur, ses polices, son
habillage et ses épisodes : elle ne dépend d'aucune autre chaîne, et aucune autre ne dépend d'elle.

```
episodes/frontieres/<AAAA-MM-JJ>-<slug>/          (essais hors série : episodes/frontieres/essais/<slug>/)
  plan.json            écrit par le réalisateur (versionné)
  img/<clé>.jpg        archives (Commons, The Met, Library of Congress ; non versionnées) + img/credits.json
  voice/voice.wav      voix recomposée (non versionnée) + voice/timing.json (versionné)
  stills.jpg           planche de contrôle (versionnée)
  out/<slug>.mp4       vidéo finale (non versionnée, envoyée sur Hugging Face)
```

Commandes (depuis la racine) :

```bash
uv run python -m auracontent.channels.frontieres.cli episodes/frontieres/<épisode> fetch    # archives
uv run python -m auracontent.channels.frontieres.cli episodes/frontieres/<épisode> voice    # voix Gemini dirigée
uv run python -m auracontent.channels.frontieres.cli episodes/frontieres/<épisode> stills   # planche stills.jpg
uv run python -m auracontent.channels.frontieres.cli episodes/frontieres/<épisode> render   # vidéo
uv run python -m auracontent.channels.frontieres.cli episodes/frontieres/<épisode> upload   # Hugging Face -> publisher
```

Modèle complet : `episodes/frontieres/essais/abomey-tresors-royaux/plan.json` (le roi-requin d'Abomey, l'essai qui a
lancé la chaîne).

## Positionnement de la chaîne (validé par le créateur le 16/12/2026 ; prime sur le reste de ce document)

- **Positionnement** : Avant les Frontières raconte l'Afrique d'avant le découpage actuel, à travers un roi, un objet
  ou un royaume, et montre à chaque fois **ce qu'on en sait, comment on le sait, et ce qu'il en reste sur la carte
  d'aujourd'hui**. Devise : « Un roi, un objet, un royaume ».
- **Promesse** : chaque dimanche, une histoire vraie de l'Afrique, racontée comme un documentaire, avec ses preuves.
- **Rythme** : **un seul épisode long publié par semaine**, même quand un épisode est lancé à la main : la qualité
  (recherche, ouverture, titre, miniature) passe avant le nombre. Les Shorts sont **écrits pour être des Shorts**
  (section 14, décidé le 21/12/2026) : plus d'extraits automatiques de l'épisode long ; ils mènent à la chaîne
  (« Vidéo associée » réglée à la main dans YouTube Studio quand un épisode long raconte la même histoire).
- **Trois signatures**, présentes dans chaque épisode sous une forme différente :
  1. **on entre par la scène** : la 1re phrase et la 1re image montrent ce que promet le titre (section 12) ;
  2. **les preuves à l'écran** : à chaque fait clé, on voit d'où il vient (chroniqueur, griot, archive coloniale,
     objet de musée, fouille), et on dit quand les sources se contredisent ;
  3. **la carte d'avant sur la carte d'aujourd'hui** : une fois par épisode, le territoire du royaume dessiné sur les
     frontières actuelles, au moment où le récit en a besoin, jamais dans l'accroche.
- **Ce qui change d'un épisode à l'autre** : la construction du récit (`"structure"`, section 13), la musique, le
  rythme. Les signatures sont la marque ; la forme est propre à chaque histoire (règle YouTube sur les contenus
  « produits en série » : aucune vidéo ne doit sembler faite avec le même gabarit que la précédente).
- **Ce que la chaîne n'est pas** : ni l'« Afrique glorieuse » mythifiée (on dit aussi ce qui dérange, comme la traite
  pratiquée par le Dahomey), ni une chaîne d'opinion ou d'actualité, ni une fiche Wikipédia (jamais « né en…,
  règne de…, mort en… » comme fil du récit).
- **Public** : francophones de 18 à 45 ans de la diaspora africaine (France, Belgique, Canada) et d'Afrique
  francophone, puis les amateurs d'histoire qui connaissent peu l'Afrique. Ils attendent des noms **bien
  prononcés**, des archives authentiques et des reconstitutions **toujours signalées comme telles**, du respect sans misérabilisme et des sources vérifiables.
- **Collections** (playlists) : **Empires et royaumes**, **Souverains**, **Batailles et résistances**, **Ce que
  disent les sources** (la collection signature : Ghana d'après al-Bakri, Soumaoro raconté par ses ennemis), plus une
  série suivie quand un fil s'y prête (« Le Mali, du Mandé à l'empire »). « La naissance de l'Afrique contemporaine »
  viendra quand les quatre premières seront remplies. Chaque épisode note sa collection dans `plan.json`
  (`"collection"`). **Les playlists se font seules** (23/12/2026) : à la publication, un épisode long d'une série va
  dans la playlist de la série, les autres épisodes et les Shorts dans celle de leur collection (créée au besoin) ;
  sans collection, « Tous les documentaires » ou « Toutes les histoires en une minute ».
- **Images : archives et reconstitutions** (validé le 16/12/2026). Quatre familles, toujours distinguées :
  1. **Archives authentiques** (photographies, portraits, gravures, manuscrits, objets de musée, lieux) : en priorité
     dès qu'elles existent et sont pertinentes. Chacune a sa fiche : institution et numéro d'inventaire, auteur,
     date, **ce qu'elle représente vraiment** (« photographie de 1894 », « vision européenne de 1836 », « figure
     symbolique de l'Atlas catalan »), licence compatible avec un usage commercial (domaine public, CC0, CC BY,
     CC BY-SA ; jamais NC ni ND), crédit à citer.
  2. **Reconstitutions de personnages** (ex. Mansa Moussa, Soundiata Keïta : aucun portrait authentique) : images
     générées autorisées **seulement avec une fiche de reconstitution** qui source chaque élément (vêtements,
     coiffe, bijoux, armes, objets tenus, architecture, paysage) dans des textes, des fouilles ou des objets
     conservés, et note ce qui est incertain. Rien d'inventé arbitrairement : un élément sans source est retiré,
     rendu générique ou laissé dans l'ombre. Quand presque rien n'est connu (Soundiata : seulement l'épopée orale),
     le personnage est montré de dos, en silhouette ou dans la pénombre plutôt qu'avec un visage inventé. Jamais
     de caricature, jamais d'exotisme décoratif. **Jamais présentées comme des portraits authentiques.**
  3. **Reconstitutions de lieux et de scènes** : autorisées si elles suivent l'état des connaissances (fouilles,
     descriptions d'époque) ; même fiche, mêmes règles.
  4. **Cartes et documents** : dessinés à partir de sources vérifiables (tracés Natural Earth pour les frontières
     actuelles, cartes anciennes et travaux d'historiens pour les territoires anciens, citées dans la fiche).
  - **Fabrication** : générées pendant `fetch` par Cloudflare Workers AI (FLUX.1 schnell, gratuit), en style
    gravure, à partir de la fiche (section 7, « Les reconstitutions »).
  - **Signalement** : dans la vidéo, toute reconstitution porte l'étiquette « RECONSTITUTION » (IBM Plex Mono, en
    bas à gauche) tant qu'elle est à l'écran ; la description a une rubrique « Images » qui sépare archives et
    reconstitutions ; dès qu'une reconstitution réaliste apparaît (vidéo ou miniature), la case YouTube « contenu
    modifié ou synthétique » est cochée (elle l'est déjà pour la voix). Miniature avec un décor généré : la description
    le dit (30/12/2026 : plus de petite mention sur l'image, illisible sur téléphone).
  - **Jamais** : retoucher ou « améliorer » une archive par IA (un visage agrandi par IA invente des traits), ni
    mélanger archive et éléments générés dans une même image sans le dire.
  - **Miniatures** : deux variantes en 1280 x 720 par épisode (pour « Tester et comparer »), avec leurs fiches,
    les crédits pour la description et, si possible, une version modifiable dans Canva.
- **Nouveau logo et bannière (26/12/2026, choix du créateur)** : `assets/frontieres/images/charte_grand_a/` :
  `logo_rond.png` (photo de profil), `banniere_v1_centree.png` (en ligne sur YouTube), `banniere_v2_visages.png`
  (l'autre version). Grand A avec l'Afrique, fond graphite, rouge en petite touche. **Le filigrane des vidéos ne change
  pas** pour l'instant (`avant_les_frontieres_watermark*.png`).
- **Charte de la chaîne (23/12/2026, choisie par le créateur, prime sur la suite de ce point)** : rouge #C82626
  texturé en bandes, noir chaud #1C1410, filet or #C9A24A, titres en Archivo ; logo rond « AF » (Afrique blanche sur
  disque rouge) ; bannière au grand nom blanc sur bandeau rouge (`scripts/frontieres_banniere_rouge.py`) ; pas de « ! »,
  pas de diagonale (signatures d'Historique !). Miniature longue : l'archive en noir et blanc à gauche fondue dans le
  noir, 1re ligne blanche sur la bande rouge, la suivante en or, filet or, disque AF en haut à droite. Carton d'accroche
  et couverture des Shorts : la date (sinon la 1re ligne) sur la bande rouge, la dernière ligne en or. Filigrane :
  le nom « AVANT LES FRONTIÈRES » en haut à gauche, sur les Shorts (jamais le disque AF seul : choix du créateur,
  24/12/2026) et sur l'épisode long, avec une ombre douce (23/12/2026), en plus du filigrane YouTube. Miniature des Shorts : la page
  de la chaîne n'en montre que le 3:4 central (y 240 à 1680) ; tout y tient, sans logo (24/12/2026).
- Ancienne charte (16/12/2026) : encre #15110E, parchemin #EDE3CF, latérite #B4432A (un seul élément par
  image), bronze #C6953F (discret : repères de sources), indigo #2A3A5E (le présent : frontières
  actuelles) ; **logo, photo de profil et filigrane : les originaux gardés** (choix du créateur, 16/12/2026 : disque
  rouge, Afrique blanche, « AVANT LES / FRONTIÈRES » en Archivo, l'Afrique dans le O ; `scripts/frontieres_identite.py`) ;
  Fraunces (titres, bannière), Archivo étroite (mots des miniatures, noms à l'écran), IBM Plex Mono
  (étiquettes de sources, « RECONSTITUTION ») ; les documents gardent leurs couleurs d'origine, les photos actuelles
  sont réglées image par image ; un seul motif graphique, le trait de frontière en pointillé. Miniatures : sujet
  dominant à droite et texte à gauche comme base, mais la mise en page s'adapte au sujet (portrait, objet, carte,
  face-à-face) pour être reconnaissable sans être répétitive.
- **Description de la chaîne** (validée le 16/12/2026) : `assets/frontieres/description_chaine.txt`, à coller dans
  YouTube Studio (Personnalisation → Profil). Elle dit que la narration utilise une voix de synthèse.
- **Identité** : la chaîne a sa propre identité visuelle (charte en cours de définition) ; elle ne reprend plus les
  codes d'une autre chaîne et ne se présente pas comme un griot (la voix est synthétique et déclarée comme telle).

---

## 0. Regarder ce qui marche sur YouTube (avant d'écrire)

Le workflow prépare `.tendances/frontieres/tendances.md` : les Shorts récents les plus vus de la niche (requêtes dans
`config/channels/frontieres.yaml`, section `tendances`), le plus populaire d'abord, avec vues, durée, mots par
seconde, la miniature (`<id>.jpg`) et, quand YouTube la donne, la transcription de la voix (`<id>.txt`). À la main :
`uv run python -m auracontent.services.tendances frontieres --out .tendances/frontieres` (clé `YOUTUBE_API_KEY`).

1. Lis le rapport, **regarde chaque miniature** (Read sur le .jpg) et **lis chaque transcription**.
2. Relève ce que font les 3 plus vus : les mots et l'image des **2 premières secondes**, la **durée** et le nombre de
   mots par seconde, la question qu'ils ouvrent et quand ils y répondent, la **fin** (boucle, chute, appel), la
   **formule du titre** (longueur, mot connu en tête, paradoxe).
3. **Fais pareil** sur ton sujet : même type d'accroche, même longueur, même rythme, même fin. Si la recette des plus
   vus contredit une règle de cette doc (durée, structure), suis les plus vus et dis-le dans `"inspiration"`, sauf pour
   les règles qui protègent la chaîne (faits vérifiés et sourcés, archives libres (section 6), aucune image d'IA présentée comme une archive, ton
   de la section 2, pas de tic d'écriture).
4. Écris ce que tu reprends dans `plan.json` :
   `"inspiration": [{"url": "https://www.youtube.com/shorts/…", "vues": 1200000, "reprend": "accroche en question
   au présent sur le visage, 32 s, fin qui boucle sur la 1re phrase"}]`.
5. **Ne copie jamais** leur texte, leur titre, leurs images ni leurs personnages : c'est la recette qu'on reprend.

Sans clé YouTube ou si l'API échoue, le rapport le dit : cherche alors toi-même (WebSearch) les Shorts les plus vus
de la niche ce mois-ci, et fais de même avec ce que tu trouves.

## 1. Choisir l'histoire

**Nos chiffres d'abord** : `.stats/frontieres/stats.md` (écrit avant chaque lancement par `stats.py`) classe nos
vidéos par vues, % regardé et abonnés gagnés, avec ce que chacune avait (voix, objet, date, série). Il ne change pas
le sujet d'un épisode long (la liste décide), mais son angle, son titre et sa miniature ; pour un Short, il pèse sur
le choix de la scène (section 14).

**Dans cet ordre :**
1. **Un sujet imposé** au lancement (`topic`) passe avant tout.
2. Sinon, **le premier sujet non coché de `episodes/frontieres/sujets.md`** (la liste du créateur ; les séries s'y
   suivent dans l'ordre). **La liste est celle des épisodes longs** (23/12/2026) : seul l'épisode long du lundi la coche ;
   un Short y puise une scène sans jamais cocher (section 14, « Le sujet du Short »), sinon les Shorts quotidiens
   videraient la série et l'épisode annoncé à la fin du précédent (`serie.suivant`) serait sauté.
   **Alternance (23/12/2026)** : une semaine la série en cours, l'autre un sujet du XXe siècle riche en films et en
   vraies voix (40 à 60 min possibles), selon le dernier épisode long ; la promesse d'un épisode annoncé passe avant.
   Les règles exactes (ligne « ▶ prochain XXe », annonces « dans deux semaines ») sont en tête de `sujets.md`. Après le commit de l'épisode, coche la ligne et note le dossier :
   `- [x] Soundiata Keïta … → 2026-12-21-soundiata-kirina`. Si le sujet est impossible (pas assez d'archives,
   faits invérifiables), écris pourquoi sous la ligne (`  - reporté : …`) et prends le suivant. Lis aussi l'angle
   après le tiret long et les lignes ↳ en dessous (recoupement, doublon : coche alors les deux lignes avec le même
   dossier), et respecte les **principes** écrits en tête de `sujets.md`.
3. Sinon, choisis toi-même, avec les règles ci-dessous.

**Raconter ce que YouTube n'a pas encore raconté, ou le raconter autrement.** Les règles de lecture de la liste
(un sujet = une histoire concrète, angles à vérifier, lignes ↳, sujets sensibles, sujets proposés) sont en tête de
`sujets.md`. Avant de te décider, cherche le sujet :
`uv run python -m auracontent.channels.frontieres.rarete "<sujet>"` (vidéos françaises, toutes durées, les plus vues
d'abord). Verdict « rare » : fonce. « Traité » ou « saturé » : **garde le sujet** (un sujet de `sujets.md` ne
s'écarte jamais parce que des documentaires existent déjà), mais prends **un angle neuf** : un autre personnage,
un objet, un témoin, une source peu connue (un récit d'al-Umari plutôt que l'histoire de Mansa Moussa que tout le
monde a vue), un fait que les vidéos existantes ne disent pas. Hors liste, un sujet « saturé » sans angle neuf se
remplace. Note-le dans `plan.json` :
`"rarete": {"recherche": "…", "verdict": "rare", "videos": ["https://…"], "angle": "ce que les autres ne racontent pas"}`
(`lint` le demande pour chaque nouvel épisode long). Un sujet rare se mérite par ses sources : traditions orales et
épopées se disent comme telles (« selon l'épopée de Soundiata », « les griots racontent »), jamais comme des faits.

**Séries.** Un sujet d'une série de `sujets.md` porte `"serie": {"nom": "Le Mali, du Mandé à l'empire", "numero": 2,
"suivant": "Soundiata Keïta et la bataille de Kirina"}`. L'épisode se comprend seul (on ne suppose jamais que le
spectateur a vu le précédent : une phrase de rappel suffit) et **l'avant-dernière phrase annonce le suivant** sans en
dévoiler la fin (« La semaine prochaine : l'enfant qui ne marchait pas, et qui allait battre le roi forgeron. » ; avec l'alternance,
« Dans deux semaines : … », et un épisode du XXe siècle annonce celui de la semaine suivante) ; la
description le rappelle. Pour les périodes anciennes, peu d'images d'époque : cartes anciennes, objets de musée,
manuscrits, lieux d'aujourd'hui, gravures plus tardives présentées comme telles (étiquette « GRAVURE DE 1890 ») ; la
durée suit la matière.


- **La promesse du nom** : l'Afrique d'avant les frontières tracées en 1884-1885 à Berlin (royaumes, empires, cités,
  routes, savoirs). Ce qui s'est passé après (conquête, objets emportés, objets rendus, indépendances) a sa place
  quand il part de ce monde d'avant. Le spectateur doit sentir qu'il découvre ce que l'école ne lui a pas appris.
- **Un roi, un objet, un royaume, une femme ou un homme réel**, avec un paradoxe qu'on comprend en une phrase :
  « Un roi mi-homme, mi-requin est resté 129 ans à Paris » (Abomey), « L'homme le plus riche de l'histoire a fait
  chuter le prix de l'or au Caire » (Mansa Moussa), « Une armée de femmes a fait reculer la France » (les Agojié du
  Dahomey). Une simple curiosité ne suffit pas : il faut un retournement.
- **Priorité à ce que les gens connaissent déjà un peu** : un nom célèbre (Mansa Moussa, Soundiata, Chaka, Ménélik,
  la reine Nzinga, Tombouctou, les pyramides de Méroé), un objet de musée connu, un lien avec la France, la Belgique
  ou le Canada (objets rendus, personnages passés par Paris, batailles contre une armée européenne). C'est là que la
  vue rapporte, et c'est l'audience qui partage.
- **Ce qui touche (21/12/2026, mesuré sur nos vidéos et sur la niche).** Notre meilleure vidéo longue, Blood River, a
  un affrontement, des chiffres et un enjeu ; nos deux plus faibles (Ghana d'après al-Bakri, Soumaoro raconté par ses
  ennemis) parlent de sources. Dans la même niche, les Shorts à 100 000 vues et plus d'une chaîne créée en novembre 2026
  ont tous la même mécanique : **un peuple ou un souverain africain qui tient tête** (un refus, une ruse, une victoire
  improbable, une résistance qui dure), face à un adversaire nommé. Choisis donc d'abord une histoire avec **un
  conflit et un enjeu qu'on ressent** (bataille, siège, trahison, trésor, fuite, survie, refus) ; l'angle « ce que
  disent les sources » reste notre signature, mais **à l'intérieur du récit** (« et on le sait grâce à… »), jamais
  comme sujet. On reprend cette mécanique, jamais les histoires, les titres ni les images d'une autre chaîne.
- **Jour pour jour d'abord.** Lis la date du jour (`date +%F`, si aucune histoire n'est imposée). Cherche d'abord une
  histoire dont **l'anniversaire tombe aujourd'hui** (même jour, même mois, n'importe quelle année), sinon dans les 3
  jours qui viennent, sinon une histoire hors calendrier. Écris-le dans `plan.json` : `"anniversaire": "MM-JJ"`. Le
  jour même, la légende peut commencer par « Il y a 132 ans jour pour jour… » ; jamais la 1re phrase de la voix.
- Il faut **au moins 6 archives libres** (section 6 : Commons, The Met, Library of Congress) (photos d'objets de musée, gravures, portraits,
  photos anciennes des lieux, cartes anciennes). Vérifie-le AVANT d'écrire. Sans archives, change de sujet : une
  reconstitution (section « Images ») complète des archives, elle ne les remplace pas ; pas de banque d'images.
- **Varie** les régions (Afrique de l'Ouest, du Nord, de l'Est, centrale, australe) et les époques (de l'Égypte et
  Koush aux indépendances) : lis les `plan.json` de `episodes/frontieres/` et ne reprends ni le même royaume, ni la
  même région, ni la même époque que les 3 derniers épisodes.

## 2. Le ton

- **Les faits, rien que les faits** : ni misérabilisme, ni discours militant, ni « on vous a menti ». Une histoire
  coloniale se raconte par ce qui s'est passé (dates, ordres, chiffres, lois), sans adjectif qui juge à la place du
  spectateur. Un fait disputé se dit disputé, avec la source de chaque version.
- **Jamais de cliché** : pas de « tribus », pas de « continent mystérieux », pas d'Afrique vue comme un seul pays. On
  nomme le royaume, le peuple, la ville, le pays d'aujourd'hui.
- **Les noms se disent juste** : écris dans `"say"` la prononciation d'un nom difficile (« Béhanzin » :
  « Bé-han-zine »), et vérifie l'orthographe française usuelle (Wikipédia en français).

## 3. Vérifier les faits

- Source principale : l'article Wikipédia FR, plus au moins une autre source (Wikipédia EN, musée, archives,
  ouvrage d'historien, presse). Pour les objets : la fiche du musée qui les conserve.
- Chaque date, chiffre, nom et lieu de la voix est vérifié dans une source. Une légende se dit « on raconte que » ;
  une tradition orale se dit telle (« selon la tradition des griots »).
- Les URL vont dans `"sources"`.

## 4. Écrire la voix (`"lines"`)

- **La durée suit l'histoire** (22/12/2026 : plus de limite à 40 s). Au moins 85 mots ; au plus ce que l'histoire
  tient sans phrase de remplissage, et **toujours un Short** : 420 mots au plus avant la voix, puis 170 s au plus,
  carton final compris, mesurées sur la voix lue avant la planche (au-delà de 3 min, YouTube n'en fait plus un Short ;
  `[longueur]` puis `[duree]`, sans exception possible). Chaque phrase en plus doit apporter un fait nouveau : c'est ce qui fait regarder jusqu'au bout. Une entrée de `lines` = une phrase de 6 à 15 mots (une phrase très courte est permise
  quand elle porte un fait : « Refusé. », « Personne ne revient. »).
- **Une info nouvelle toutes les 2 à 3 s** : chaque phrase apporte un fait qui fait avancer l'histoire ou monter la
  question. Rien qui plante seulement le décor.
- **Une question ouverte dès l'accroche, résolue à la fin seulement** : le spectateur reste pour la réponse.
- **Fin nette, boucle par l'image** (30/12/2026, conseils de YouTube Studio ; 11 de nos 17 fins redisaient l'accroche) : la
  dernière archive est celle du début (`[boucle]`), mais la dernière phrase est **un fait nouveau ou une citation**, jamais un
  résumé ni l'accroche redite (`[chute]`). La voix ne finit pas sur une question : elle est à l'écran (`"question_ecran"`).
- **La phrase 0 ne commence jamais par une date** : elle dit le paradoxe en 9 à 14 mots, au présent ; la date vient
  en phrase 1 ou 2.
- Structure : **accroche** paradoxale qui ouvre la question (phrase 0) → 2 ou 3 faits qui montent →
  **retournement** sur sa propre ligne → **chute** : le dernier fait, qui répond à la question. Puis plus rien.
- **Le retournement n'a pas de formule** : c'est un **fait**, dit sec, que le silence d'avant (`pause` 0,6 à 0,9 s)
  suffit à annoncer : une date qui tombe, un chiffre, un nom, une action, une citation courte d'époque. Change de
  procédé d'un épisode à l'autre : relis les retournements des 3 derniers épisodes avant d'écrire le tien.
- Formules refusées par `check` / `stills` (`[tic]`) : « Sauf que », « Et pourtant », « Mais ce n'est pas tout »,
  « Mais attendez », « Accrochez-vous », « Le plus fou », « Et c'est là que », « Mais voilà », « Le problème »…
  Une phrase courte (4 mots au plus) déjà dite dans 2 des 8 épisodes précédents est refusée aussi. Lis-toi à voix
  haute : si une phrase pourrait servir telle quelle dans une autre vidéo, réécris-la avec un détail de cette histoire.
- Dates et nombres en chiffres dans `text` (« le 17 novembre 1892 ») : les sous-titres les montrent sur un bandeau
  rouge. Si la lecture peut hésiter (sigles, chiffres romains, noms difficiles), écris aussi `"say"` : la phrase telle
  qu'elle doit être prononcée. `say` sert à la voix, `text` aux sous-titres.
- Aucune phrase ne décrit ce qu'on voit déjà. Pas d'adjectifs creux (majestueux, fascinant, mystérieux…).
- `"pause"` : silence après la phrase (défaut `voice.pause`, 0,35 s). 0,6 à 0,9 s avant le retournement et après une
  révélation.
- `"direction"` : seulement sur 1 à 3 phrases clés (« Almost whispered, one word, final. »).

## 5. La voix (`"voice"`)

**Gemini, voix Orus, modèle 3.8 (gratuit) en principal ; Chatterbox en secours** (`voice.py`, réglages dans la
section `voix` de `config/channels/frontieres.yaml`). `voice/moteur.json` dit quelle voix a parlé, avec quel modèle,
et pourquoi le principal a échoué s'il a échoué.

Ce qui rend la voix humaine (le moteur le fait seul) :
- **Dirigée comme un comédien** : un personnage (un historien qui raconte à un ami, le soir, à son bureau), une
  scène, des notes du réalisateur ; pas une liste d'adjectifs.
- **Le texte est lu d'une traite**, une phrase par ligne, sans numéros ni silences imposés (une liste numérotée
  donnait un rythme récité) ; les phrases sont recoupées ensuite par l'alignement mot à mot.
- **Traitement « voix radio »** identique sur toute la narration, et **souffle de pièce** sous tout : jamais de silence
  numérique absolu entre les phrases.

- **Texte et direction séparés** : Gemini 3.8 lit tout le champ texte mot pour mot. Le moteur y met la narration seule
  et envoie la direction à part (`speechMetadata.style`). Une prise trop longue pour son texte est refusée.

Ce que tu écris dans le plan :
- (Épisodes longs : Charon, réglé par le moteur, section 12.)
- `"name"` : **Orus**, toujours la même voix : elle fait reconnaître la chaîne.
- `"style"` : une ou deux notes de jeu en anglais **propres à l'histoire**, dans le ton de la section 2 (« sober, no
  pity, just the facts; slower and lower on the refusal »). Courtes : laisser de la marge au modèle sonne plus naturel
  que tout régler.
- `"direction"` sur 1 à 3 phrases clés seulement (« almost whispered »). La ponctuation fait le reste : virgules et
  points sont les respirations du narrateur.
- `"tempo"` : à éviter (1 par défaut) ; ralentir le fichier abîme un peu la voix. Demande plutôt un débit plus posé
  dans `style`.

Secours : si Gemini ne répond pas (quota du jour, panne), **Chatterbox Multilingual** (gratuit, licence MIT) lit tout
l'épisode en clonant la même voix : 10 s d'Orus gardées automatiquement après la première voix Gemini réussie
(`assets/frontieres/voix/orus_reference.wav`), ou une vraie voix de la chaîne si un jour elle en a une
(`reference.wav`, avec l'accord de la personne). Chaque phrase y est lue en 2 prises, contrôlées (durée, silence
parasite, saturation, niveau, alignement mot à mot) ; la meilleure est gardée, 3 tours au plus. Jamais deux voix dans
une vidéo : si le secours échoue aussi, l'étape échoue (PROBLEME.md).

Clé Gemini : pour l'épisode long, `GEMINI_API_KEY_FRONTIERES_LONGS` si elle existe (23/12/2026 : quota à lui seul,
les Shorts n'y touchent plus ; clé d'un autre projet Google AI Studio) ; sinon `GEMINI_API_KEY_FRONTIERES` (quota à part
des autres chaînes), sinon `GEMINI_API_KEY`.

## 6. Choisir et cadrer les archives

- **Cinq sources d'archives, toutes utilisables sur une chaîne monétisée** (la licence est vérifiée au
  téléchargement ; un document non libre bloque l'épisode) :
  - **Wikimedia Commons** : `"File:<nom exact>"` (domaine public, CC0, CC BY, CC BY-SA) ;
  - **The Met** (Metropolitan Museum of Art, Open Access, CC0) : `"met:<numéro de l'objet>"` ; le meilleur fonds
    pour les objets royaux, sculptures, bronzes et tissus africains ;
  - **Library of Congress** : `"loc:<identifiant>"` (seulement « No known restrictions » ou domaine public) ;
    photos anciennes, gravures, cartes, presse illustrée ;
  - **Cleveland Museum of Art** (Open Access, CC0 seulement) : `"cma:<numéro>"` ; très riche en art africain
    (objets royaux, textiles, sculptures, poids à peser l'or) ;
  - **Art Institute of Chicago** (domaine public, images CC0) : `"aic:<numéro>"`.
- **Cherche dans les cinq d'un coup** : `uv run python -m auracontent.channels.frontieres.sources "Dahomey"`
  (identifiant, titre, licence, aperçu ; ⛔ = pas libre, interdit). Essaie plusieurs mots (français et anglais : « Dahomey »,
  « Fon », « Abomey », « Behanzin »).
- **Jamais directement depuis Gallica** (BnF) ni Retronews : la BnF fait payer toute utilisation commerciale, même d'un
  document du domaine public. Un scan de Gallica repris sur Commons y est classé domaine public, mais la BnF revendique
  quand même une redevance : quand une autre version existe (autre scan, The Met, Library of Congress), prends-la.
- `"images"` : `{"<clé>": "File:…" | "met:…" | "loc:…" | "cma:…" | "aic:…"}`.
- **Format long : chaque document ne passe qu'une fois** (`lint` : `[repetition]`). Deux cadrages qui se suivent du
  même document comptent pour un passage ; seule l'image d'ouverture peut revenir à la fin. Soumaoro (16/12) montrait
  29 archives deux fois en 7 minutes : le spectateur le voit. Manque de documents ? Cherche dans les cinq sources, en
  français et en anglais, des objets, des lieux, des gravures, des photos anciennes ; sinon raccourcis le passage.
- **Cartes : seulement le plan `map` du moteur** (carte animée sombre depuis le 30/12/2026, noms en français, pins, trajets). Pas de carte moderne
  téléchargée : leurs styles se mélangent et beaucoup sont en anglais (« ANCIENT GHANA », « ATLANTIC OCEAN »).
- **Un document qu'on doit lire se montre en entier** (cadrage `h` ≥ 0,9, sans zoom qui coupe le texte) ; un arbre
  généalogique ou un texte trop dense se recompose plutôt en carton (`card`) qui cite sa source.
- **Pas d'illustration moderne de style bande dessinée** (portraits imaginaires dessinés, affiches) : elles cassent le
  ton documentaire. Quand aucune archive n'existe, une **reconstitution** avec sa fiche (section 7), pas une image
  trouvée sur le web. Une œuvre réelle et située (fresque de Kouroukan Fouga, peinture d'un musée) reste possible, avec
  son étiquette.
  Les meilleures sources : photos d'objets de musée (statues, trônes, masques, manuscrits, souvent CC BY-SA),
  gravures de presse du XIXe siècle, portraits, photos anciennes des lieux, cartes anciennes.
- Après `fetch`, **regarde chaque image** (Read sur `img/<clé>.jpg`) et note où sont les visages, l'objet, le détail
  utile : ces coordonnées (0 à 1) servent aux cadrages.
- **Respect des personnes photographiées** : pas de photo humiliante (zoos humains, corps exposés, prisonniers
  enchaînés montrés comme un spectacle) pour faire de l'effet. Si l'histoire en parle, on le dit, et on montre un
  document, un lieu, un objet.
- Une même archive sert **deux fois au plus** (variée par le cadrage). Le héros en gros plan (visage, objet) sert
  pour l'ouverture.
- `"grade"` : Short : ne l'écris pas, le look des Shorts est `"sombre"` avec `"sous_titres": "bandeaux"` (section 14,
  depuis le 23/12/2026 ; `lint` : `[look]`). Format long : `"clair"` par défaut, `"sepia"` si l'histoire est vraiment
  nocturne ou funèbre.
- Une archive par idée : chaque phrase montre ce qu'elle dit. Une étiquette ne nomme que ce qui est vraiment sur la
  photo.

## 7. Les plans (`"shots"`)

**Plus de sources libres pour chaque épisode (23/12/2026)**, cherchées par `sources "<sujet>"` (images),
`--films` et `--paroles` en même temps que Commons, sans rien à faire de plus :
- **Smithsonian Open Access** (`si:`) : Musée national d'art africain, photos d'Eliot Elisofon, objets en haute
  définition ; seulement CC0 (`SMITHSONIAN_API_KEY`, sinon DEMO_KEY).
- **Flickr, dont Flickr Commons** (`flickr:`) : « Africa Through a Lens » des Archives nationales britanniques
  (1860-1970) ; seulement « No known copyright restrictions », « US Government Work », CC0, domaine public, CC BY,
  CC BY-SA (`FLICKR_API_KEY`).
- **Archives nationales américaines** (`nara:`) : photos, films de l'USIA et de la Maison-Blanche (visites de
  Nkrumah, Sélassié, Sékou Touré, Lumumba…), sons ; seulement « Unrestricted » (`NARA_API_KEY`).
- **Bibliothèque Kennedy** (`jfk:`, 29/12/2026) : films et sons des visites de dirigeants africains (1961-1963), seulement les
  notices « Copyright Status : Public Domain ». `"films": {"visite": "jfk:USG-01-L"}`, `"paroles": {"k": {"jfk": "JFKWHA-082-001", …}}`.
  Écoute d'abord : `paroles ecouter "jfk:…"` (la notice ne dit pas toujours qui parle). Pas de recherche automatique : cherche
  l'identifiant (« Digital Identifier ») sur jfklibrary.org. Olympio, mars 1962 : `USG-01-L` (film de la visite, sonore, en
  couleur) et `JFKWHA-082-001` (Kennedy l'accueille).
- **Voice of America** : ses propres vidéos et sons sont dans le domaine public ; on les prend sur Commons
  (licence « PD-USGov-VOA »), jamais ce qu'elle diffuse sous licence d'agence (AP, AFP, Reuters).
Une clé absente fait seulement sauter la source. Pour les époques sans photo, ces sources servent surtout pour les
objets et les lieux ; pour le XXe siècle, pour les films et les voix. Pour les recherches seulement (jamais dans
l'image) : Endangered Archives (CC BY-NC), Africa Media Program, Digital Benin (droits de chaque musée), NFB, AfriDocs,
TV5MONDE+, INA, Pathé, archives de l'ONU.

Bornes en références de temps : `0`, `"L3"`, `"L3@0.5"`, `"L3.end"`, `"w:mot@L3"`, `"end"`, `"fin"`, avec décalage
`"L3+0.4"`. Les plans se suivent sans trou, du `0` à `"fin"` (carton final compris).

| Type | Usage |
|---|---|
| `image` | `keys: [[u, cx, cy, h], ...]` : la caméra va vers le sujet de la phrase. `h` 1,0 = image entière, 0,35 = détail. `fx`: `gray` (le passé), `dark`, `shake`, `depth` (relief 2.5D, 0 à 1,5 : voir plus bas) |
| `split` | deux personnes ou avant/après : `top`, `bottom`, `labels` |
| `map` | carte animée (30/12/2026, `carte.py`) : `zones` (territoire en rouge : `pays` `["COD"]`, `provinces` `["COD:Katanga"]` ou `points` avec leur `source` ; `label`, `at`), `pins`, `route` (trajet, croix à l'arrivée), `names`, `frontieres: false` (cache les frontières d'aujourd'hui). Sans `bbox` ni `cam`, la caméra part de l'Afrique entière et va seule au territoire |
| `mots` | archive floutée (`background`, elle peut avoir déjà servi) et 1 à 3 `mots` (`text`, `at`), ou un seul chiffre en grand avec sa `source` |
| `fog` | brouillard : disparition, océan, ellipse |
| `sign` | plaque ou inscription : `lines` |
| `card` | carton daté : `title`, `sub` |
| `table`, `preuves`, `balayage` | **scènes documentaires** (« Les scènes documentaires » ci-dessous) : la loupe sur la table lumineuse, deux sources face à face, le sujet qui sort du noir |
| `reconstitution` | image générée avec sa fiche (« Les reconstitutions » ci-dessous) : mêmes clés que `image` ; l'étiquette « RECONSTITUTION » s'affiche seule tant que le plan dure |

Règles :
- Un plan par phrase en général, deux pour une phrase longue. Jamais plus de 4 s d'image sans mouvement.
- **On comprend le sujet sans le son, en moins d'une seconde.** Plan 0 : **l'objet ou le visage lui-même** (la statue
  du roi-requin a ouvert l'essai Abomey), qui remplit **au moins la moitié de l'écran** (`h` ≤ 0,6 sur le sujet) et
  **bouge dès la première image**, et **reste à l'écran au moins 1,5 s** (Short) ou **4 s** (format long) : `lint`
  refuse un 1er plan plus court (`[ouverture]`).
  Jamais un paysage large ou une façade inconnue en ouverture.
- **La carte, seulement quand le récit dit le lieu** (22/12/2026 : plus obligatoire ; une carte dans chaque vidéo fait
  « automatique »). Quand il y en a une : un plan `map` qui **part de l'Afrique entière et zoome sur le pays
  d'aujourd'hui**, avec un `pin` sur la ville et, dans `names`, le pays, les voisins et la mer ou le fleuve : une carte
  sans nom paraît vide (essai Abomey, 12/12 : seulement « Bénin » et « golfe de Guinée »). Le spectateur doit pouvoir
  dire « c'est au Bénin, à côté du Nigeria ». En format long, la carte vient **après l'accroche** (section 12).
- L'accroche (`hook`) dit le paradoxe, pas le lieu.
- **Relief (`fx.depth`)** : une carte de profondeur fait glisser le premier plan de la photo un peu plus que le fond.
  Le **premier plan l'a d'office** (1) ; ajoute `"depth": 1` aux plans de personnes, d'objets en volume, de
  bâtiments, de paysages, jamais aux documents plats (gravures de presse, lettres, cartes) où le relief déforme
  l'écrit. **Sur un plan en relief, cadrage presque fixe** (`h` varie de 0,1 au plus) **et large** (`h` ≥ 0,85, sauf
  le 1er plan). Pour un gros plan sur un visage, mets `"depth": 0`.
- Une image ne revient pas deux fois de suite. Les cadrages extrêmes (`h` < 0,35) floutent les petites images.
- **Ambiances (`fx.atmo`)**, pour que les archives vivent sans rien inventer dedans : `"lueur"` (lumière chaude qui
  vacille : intérieur, nuit, feu hors champ), `"poussiere"` (poussière dans la lumière : palais, salle, désert),
  `"fumee"` (volutes qui montent), `"braises"` (étincelles et lueur de feu) ; `"atmo_force"` de 0,3 à 1,5. Avec le
  relief (`depth`), une gravure prend de la profondeur et de l'air. **Fumée et braises sur une archive seulement si le
  document montre déjà un feu ou une fumée**, dit dans `"atmo_source"` (« la gravure montre le palais en flammes ») :
  on n'ajoute pas un incendie à une photo d'un lieu intact (`lint` : `[atmo]`). Sur une reconstitution, libre.
  Une ou deux ambiances par minute au plus : c'est un accent, pas un filtre.

### Les scènes documentaires (`table`, `preuves`, `balayage` ; demande du créateur, 30/12/2026)

« Pas juste la carte : la qualité des films de démonstration dans mes documentaires, Shorts et longs. » L'archive n'est plus seulement
montrée, elle est **examinée** devant le spectateur. Moteur : `scenes.py`. `lint` : `[scene]`, attendu pour les épisodes datés du
**01/01/2027 et après** : **1 ou 2 par Short, 4 à 14 par épisode long** (dont au moins une `table` et une `preuves`), jamais deux de suite.
Ce sont des temps forts : entre deux scènes, des archives simples et des films.

- **`table`** (Short 3 s au moins, long 6 s) : l'archive est posée sur une table lumineuse parmi d'autres, une loupe se pose sur le détail.
  `{"type": "table", "image": "lettre", "avec": ["photo2", "carte"], "loupe": [0.31, 0.48, 0.2], "etiquette": "Négatif de Matson, 8 mai 1936",
  "source": "Bibliothèque du Congrès, matpc.20219"}`. `loupe` : centre et **hauteur** de la zone lue (0 à 1 de l'image). `avec` : 1 à 3 autres
  archives de l'épisode (elles peuvent déjà avoir servi). Puis au choix : `"ligne": [x0, y0, x1, y1]` souligne en rouge le mot ou la
  phrase que dit la voix (lettre, traité, journal), ou `"entre": [cx, cy, h]` ouvre la loupe et l'image remplit l'écran (photo).
  **Ouvre l'archive (Read) avant d'écrire les coordonnées** : la loupe montre exactement ce que nomme la voix. `[nettete]` refuse un détail trop
  petit : prends la plus haute définition. Garde les bords du négatif ou de la feuille, ils prouvent que c'est un vrai document.
- **`preuves`** (3,5 s / 6 s) : 2 sources différentes (3 au plus en long) côte à côte. La 1re est là tout de suite, les autres arrivent quand la voix
  les nomme (`"at": "w:gare@L4-0.2"`). Chaque panneau : `image`, `cadre` [cx, cy, h], `titre` (34 signes), `source` (60), `cercle`
  [x, y, rayon] sur le détail commun ; un trait rouge relie les cercles. `"verdict"` (long) : ce que les sources établissent ensemble. Elles
  peuvent aussi **se contredire** : deux versions d'un même fait, c'est souvent la meilleure scène. Jamais une reconstitution comme preuve.
- **`balayage`** (2 s / 4 s) : un trait de lumière révèle le sujet en suivant ses formes. Pour un personnage, un objet ou un lieu qui entre
  dans le récit. `keys` comme `image`, `sens` : `droite`, `gauche`, `haut`, `bas`. Jamais en ouverture d'un Short (sujet visible dès la 1re image).
- **Honnêteté** : ne nomme une personne dans un cercle ou une loupe que si le catalogue la nomme ; reprends ses doutes (« sans doute »,
  « à Haïfa ou à Jérusalem »). La source affichée est la vraie cote.

### Les reconstitutions (`"type": "reconstitution"`)

Quand **aucune archive ne montre ce que dit la voix** (le palais d'Abomey en feu en 1892, la bataille de Kirina, une
caravane de sel sans gravure d'époque), une image est **générée automatiquement** par Cloudflare Workers AI (modèle
FLUX.1 schnell, Apache-2.0, quota gratuit d'environ 100 images par jour ; secrets `CLOUDFLARE_ACCOUNT_ID` et
`CLOUDFLARE_API_TOKEN`) pendant `fetch`, à partir d'une fiche (`reconstitutions.py`) :

```json
"reconstitutions": {
  "abomey_feu": {
    "sujet": "Le palais d'Abomey incendié, nuit du 16 au 17 novembre 1892",
    "prompt": "the royal palace compound of Abomey burning at night, long low walls of red earth with bas-reliefs, thatched roofs on fire, smoke rising over the town, small figures in the distance",
    "connu": "Béhanzin fait incendier les palais avant de quitter Abomey (sources : …) ; murs de terre rouge, toits de chaume, bas-reliefs (UNESCO)",
    "invente": "l'angle de vue, la nuit, les silhouettes, l'étendue exacte du feu",
    "sources": ["https://whc.unesco.org/fr/list/323/", "…"]
  }
}
```
puis le plan `{"type": "reconstitution", "image": "abomey_feu", "keys": […], "fx": {"atmo": "braises", "depth": 1}}`.

- **D'abord les archives** : une reconstitution complète les documents, elle ne les remplace pas (au plus **25 %** de
  la durée, `lint` : `[reconstitution]`). Cherche toujours dans les cinq sources avant d'en écrire une.
- **Le prompt en anglais**, concret et sourcé : matériaux, architecture, vêtements, objets, paysage, lumière, tels que
  les décrivent les sources de la fiche. Ce qui n'est pas attesté reste générique ou dans l'ombre. **Jamais** « photo »,
  « realistic », « cinematic » (sauf `"style": "realiste"`, épisodes longs, section 12) : le style **gravure du XIXe siècle** (traits croisés, ocres, latérite, sépia) est ajouté
  seul, pour qu'aucune reconstitution ne passe pour une photographie d'archive.
- **Une personne réelle sans portrait authentique** (Soundiata, Soumaoro, Mansa Moussa) : `"personnage": "Soundiata"` ;
  elle est montrée de dos, en silhouette ou dans l'ombre (ajouté seul au prompt), jamais un visage inventé en gros
  plan. Jamais de caricature ni d'exotisme décoratif.
- **Fiche complète obligatoire** : `sujet`, `prompt`, `connu`, `invente`, `sources` (au moins une). `lint` refuse une
  fiche incomplète, une reconstitution montrée sans l'étiquette, une clé qui est aussi une archive.
- **Regarde chaque image générée** (Read sur `img/<clé>.jpg`) puis la planche : une image fausse (anachronisme,
  architecture d'ailleurs, texte inventé, mains ou visages ratés, scène gênante) se refait en changeant le prompt ou la
  graine (`"seed": 2`, `3`…) ; supprime `img/<clé>.jpg` et relance `fetch`. Trois tirages ratés : garde une archive.
- Si Cloudflare ne répond pas ou si le quota du jour est épuisé, `fetch` s'arrête et le dit : remplace ces plans par
  des archives (avec une ambiance) ou relance le lendemain ; jamais d'image d'une autre source.
- La description reçoit seule une rubrique « Reconstitutions » séparée des crédits d'archives
  (`img/reconstitutions.json`). Reconstitution réaliste dans la vidéo ou la miniature : case YouTube « contenu
  modifié ou synthétique » cochée (elle l'est déjà pour la voix).

### Les extraits de journaux (`"type": "journal"`)

Ce qui fait « vrai » : montrer ce que la presse écrivait **le jour même**. La presse française illustrée de
1880-1910 a couvert les guerres coloniales (Dahomey, Madagascar, Soudan, Maroc) ; ses pages sont dans le domaine
public sur Commons (catégories « Le Petit Journal Supplément illustré », « Le Petit Parisien. Supplément littéraire
illustré », « L'Illustration », « Le Journal illustré »). Un ou deux extraits par Short, trois à six par épisode long.

- `{"type": "journal", "image": "<scan de la page>", "keys": [[0, cx, cy, 0.9], [1, cx, cy, 0.5]], "quote": "…",
  "source": "Le Petit Journal, 20 novembre 1892", "quote_at": 0.25}` : la caméra glisse vers l'article, puis
  l'extrait apparaît dans un encadré avec le journal et la date.
- **L'extrait est recopié mot pour mot** depuis le scan (Read sur l'image, ou la transcription de Gallica/Retronews
  citée dans `sources`) ; 30 mots au plus ; jamais un extrait inventé ou résumé. `source` : le titre et la date.
- **Presse coloniale** : elle parle souvent avec les mots du racisme de l'époque. Ces mots ne s'affichent jamais
  (`lint` les refuse) : choisis un autre passage, ou dis dans la voix « la presse de l'époque le décrit comme un
  tyran sanguinaire » pour montrer comment on le voyait, sans le reprendre à ton compte (section 2).
- Pas de tampon, d'étiquette ni de sous-titre par-dessus l'extrait.

### Les films d'archives (`"type": "film"`)

Quelques secondes de vrai film d'époque (une colonne en marche, un port, une cérémonie filmée en 1930) font plus vrai
que n'importe quelle image fixe. **Seulement des films libres et de qualité professionnelle** :
- **Sources** (23/12/2026, `films.py` et `films_libres.py`) : Wikimedia Commons (`"File:…"` ; catégories « Films of
  Africa », « Documentary films », fonds NARA versés sur Commons…) ; **Internet Archive** (`"ia:<notice>"`) dans les
  collections libres seulement (Prelinger, Universal Newsreels, FedFlix…) ou avec une licence CC libre écrite dans la
  notice ; **Library of Congress** (`"loc:<notice>"`, « no known restrictions ») ; **Europeana** (`"europeana:<notice>"`,
  réutilisation libre, clé gratuite `EUROPEANA_API_KEY`). C'est là que sont les actualités et films d'information
  sur l'Afrique du XXe siècle (indépendances, visites officielles, Congo 1960). Jamais YouTube, British Pathé,
  Reuters, INA, ECPAD, Gaumont Pathé ni une télévision : licence payante. Toujours de la **matière brute montée avec
  notre récit** : un film remis en ligne tel quel est du « contenu réutilisé » que YouTube refuse de monétiser.
- Chercher : `uv run python -m auracontent.channels.frontieres.sources "Dahomey" --films` (✅ = libre, réel et net ;
  ⛔ = refusé, avec la raison). `fetch` vérifie à nouveau la licence (domaine public, CC0, CC BY, CC BY-SA), refuse
  toute vidéo **générée, recolorisée ou « améliorée » par IA** et toute source de moins de 360 lignes.
- Dans `plan.json` : `"films": {"colonne": "File:Nom du film.webm"}` puis le plan
  `{"type": "film", "film": "colonne", "start": "1:23.5", "from": …, "to": …}`. Facultatif : `"speed": 0.7`
  (ralenti, de 0,5 à 1 ; jamais accéléré), `"keys"` (cadrage dans le film, comme une image), `"cadre": "entier"`
  (film entier sur fond flou, si le plein cadre coupe le sujet), `"fx": {"gray": 1}`.
- **Le passage se choisit en regardant le film** (sa page Commons) : un plan stable, net, sans carton de titre, sans
  logo ni texte incrusté, qui montre ce que dit la phrase. Un film tourné ailleurs ou plus tard ne sert jamais
  d'« illustration » : il montre le lieu et l'époque dont parle la voix, sinon une étiquette dit ce qu'on voit
  (« FILM DE 1931 · PORTO-NOVO »).
- 2 à 12 s par plan, au plus 30 % de la vidéo en films (`lint`), chaque passage une seule fois. Short : 0 à 2 plans
  filmés ; épisode long : 3 à 8, aux moments forts. Le son du film n'est jamais repris (la voix et la musique restent).
- Les crédits (titre, auteur, licence, page) vont dans `img/credits.json` (clé `film:<clé>`) : les citer dans la
  description comme les images.

## 8. L'habillage

Couleurs, polices et filigrane sont ceux de la chaîne (moteur, et section `marque` de
`config/channels/frontieres.yaml`) : rien à écrire dans `plan.json`. Noir, blanc, rouge et or (jamais de
jaune ; charte du 23/12/2026, voir « Positionnement ») : mots clés en blanc sur bandeau rouge, titres en Archivo étroite comme le logo, disque « AF »
en haut à gauche des Shorts ; sur un épisode long, le nom « AVANT LES FRONTIÈRES » (avec une ombre douce) en haut à gauche. Le carton final ne montre que le titre de l'histoire (`end_title`), sans « abonne-toi ».

- Shorts datés du 31/12/2026 et après : `hook`, `hook_date` et `end_title` ne s'affichent plus (section 14) ; mets `"question_ecran"`.
- `"hook"` : 2 ou 3 lignes de 22 caractères au plus, affichées 3,6 s ; la dernière (en or) est le retournement ; la 1re (ou la date) est sur la bande rouge.
- `"header"` : le sujet et l'année (« LE ROI REQUIN D'ABOMEY · 1892 »), affiché ensuite en haut ; jamais le nom de la chaîne (déjà dans le filigrane : ignoré).
- `"stamps"` : 1 à 3 tampons rouges au plus (`RENDU`, `129 ANS`), posés sur le mot, jamais sur un visage.
- `"labels"` : noms, lieux, dates (30 caractères au plus), le temps du plan.
- `"flash"` : flash blanc sur le retournement (`["L5"]`).
- `"keywords"` : noms propres et mots forts, sur bandeau rouge dans les sous-titres (les chiffres le sont d'office).
- `"end_title"` : le nom de l'histoire sur le carton final (« LES TRÉSORS D'ABOMEY »).
- Zones sûres : rien d'important au-dessus de y = 200, sous y = 1440 ni à droite de x = 930.

Identité de la chaîne (« AVANT LES » petit et espacé, « FRONTIÈRES » en Archivo étroite très grasse, dont le O est un
médaillon rouge avec l'Afrique sans aucune frontière ; le médaillon seul est l'avatar) : `assets/frontieres/images/`,
refaite par `uv run python scripts/frontieres_identite.py`. Palette : noir #111111, blanc, rouge #C82626.

## 9. La musique (`"music"`)

Une musique à la chaîne, **inspirée des musiques d'Afrique de l'Ouest et entièrement synthétisée par le moteur**
(`score.py` : aucun enregistrement, aucun droit d'auteur), rien de la musique de « C'est arrivé ici » :
kora en ostinato (le cœur), shekere, djembé sur une mesure à 12/8, balafon et tama (tambour parlant) aux moments forts,
basse grave en bourdon. Elle est adoucie et creusée autour de 2,8 kHz pour laisser la place à la voix.

- `sections` : `[début, fin, mode, pas_s, intensité]`.
  - `mode` : `"mineur"` (tension, enquête), `"majeur"` (fierté, victoire), `"sauta"` (couleur lumineuse des koras
    mandingues : la résolution, le retour).
  - `pas_s` : durée d'un cycle de kora (3,5 à 4,5 s ; plus court = plus pressant).
  - `intensité` : 0 kora seule, douce ; 1 + shekere ; 2 + djembé ; 3 + balafon et tama. Monte avec l'histoire :
    1 à l'accroche, 2 pendant les faits qui montent, 3 au retournement, 1 à la chute.
- **Hors des sections, pas de musique** (la voix et le souffle de pièce seuls), avec des fondus d'entrée et de sortie.
  Un Short couvre toute la vidéo de sections. Le **format long** n'en met qu'aux moments forts : l'ouverture, les
  changements de chapitre, le sommet de l'histoire, la fin ; l'exposé se raconte sans musique.
- `pulse` : battement grave de tama ; `rise` : kora qui monte et s'accélère, shekere qui roule (jusqu'au choc) ;
  `drone` : bourdon grave après un choc ; `hits` : impacts (retournement, révélation), doublés d'un coup de tama.
- Le moteur ajoute un coup de tama sur chaque tampon, un souffle à chaque coupe (Short ; format long : seulement aux
  passages par le noir) et un impact final, puis mixe à -14 LUFS, la musique compressée par la voix.
- **La palette suit la région de l'histoire** (`palettes.py`) : une vidéo sur le Mali ne sonne pas comme une vidéo
  sur l'Éthiopie. Région devinée d'après le titre et le texte, ou imposée par `"music": {"region": "…"}` :
  - `sahel` (Mali, Songhaï, Ghana ancien, Sénégal) : kora, ngoni, djembé, balafon, 12/8 ;
  - `golfe` (Dahomey, Yoruba, Ashanti) : cloche gankogui qui tient le cycle, tambours, marimba, gamme pentatonique ;
  - `ethiopie` (Aksoum, Abyssinie) : krar, masenqo (vièle), kebero, gammes qenet (tezeta, ambassel, anchihoye) ;
  - `australe` (Grand Zimbabwe, Mutapa, Zoulous, Ndongo) : mbira en figures imbriquées, marimba, hosho ;
  - `madagascar` : valiha (cithare en bambou), hochets, ternaire ;
  - `nord` (Carthage, Maghreb, Égypte, Nubie) : oud, vièle, bendir et darbuka en maqsum, gamme hijaz, 4/4 ;
  - `centre` (Kongo, Kuba, Luba, Bamoun) : likembe, tambours à fente, 3 contre 2 ;
  - `swahili` (Kilwa, Zanzibar, Buganda) : oud, arpèges de cithare, ngoma, 4/4.
  Les modes `mineur`, `majeur`, `sauta` prennent la gamme propre à la région. La tonalité et les figures changent
  aussi d'un épisode à l'autre : deux vidéos ne jouent jamais la même musique.
- Musique en **stéréo** (pouce à gauche, index à droite, 2e voix et percussions placées) avec une acoustique de salle.
- **Vrais instruments enregistrés** (`sons.py`, Freesound) : les frappes de djembé, doundoun, shekere, cloche, tambour
  parlant, darbuka, bendir et les notes de kora, balafon, mbira, oud, marimba, ngoni, krar, valiha sont de vrais
  enregistrements libres (CC0 ou CC BY, jamais « non commercial »), accordés à la note voulue ; le son calculé ne sert
  plus que si un instrument manque. La bibliothèque est remplie par le workflow (secret `FREESOUND_API_KEY`) et
  versionnée dans `assets/frontieres/sons/` ; `choix.json` y impose des sons précis. Les auteurs CC BY sont crédités
  tout seuls dans la description.
- **Bruitages** (`"bruitages"`) : de vrais sons d'ambiance sous la voix, aux moments où ils racontent quelque chose
  (le palais qui brûle, l'armée en marche, le port) ; jamais en continu. Au choix : `feu`, `foule`, `chevaux`,
  `canon`, `fusils`, `vent`, `pluie`, `mer`, `marche` (marché), `nuit`, `pas` (troupes), `bateau`.
  `[{"son": "feu", "de": "L71", "a": "L73", "niveau": 0.25}]` (niveau 0,15 à 0,35 : on le sent plus qu'on ne l'entend).

## 10. Contrôle de la planche (obligatoire)

`stills` vérifie d'abord les règles de la chaîne (`auracontent/channels/frontieres/lint.py`) et **refuse de faire la
planche** si la 1re phrase ouvre sur une date, si le 1er plan est trop large (`h` > 0,65), si une archive revient plus de 2 fois, si un plan en relief zoome trop ou est cadré trop serré, si le
titre contient une date en tête, « secret », un emoji ou un hashtag, si la voix dépasse 3 min (`longueur`), si la
fin ne revient pas à la 1re archive (`boucle`) ou s'il y a un tic d'écriture (`tic`). Corrige `plan.json`. Une
exception vraiment justifiée s'écrit `"lint_ok": {"map": "raison"}`. Les avertissements sont à juger, pas à ignorer.

Après `stills`, lis `stills.jpg` (temps des images dans `stills_times.json`) et corrige le plan puis recommence, tant
qu'il reste :
- un tampon, une étiquette ou un sous-titre sur un visage ;
- une étiquette qui ne correspond pas à la photo ;
- une image floue ou sans rapport avec la phrase ;
- un texte coupé au bord, une carte dont le repère sort de l'écran ;
- deux images de suite presque identiques ;
- une image qui contredit la section 2 (photo humiliante, cliché).
- un plan filmé avec un logo, un texte incrusté, un carton de titre, une image floue ou noire, ou qui montre autre
  chose que la phrase (change `start` ou retire le film).

Si quelque chose bloque (pas assez d'archives, voix Gemini indisponible, faits invérifiables), écris le problème dans
`PROBLEME.md` dans le dossier de l'épisode, commite et arrête-toi : ne publie jamais un short au rabais.

## 11. Légende et métadonnées

- `"title"` : 70 caractères au plus, un **paradoxe affirmé** qui commence par l'élément connu (personnage, objet,
  royaume) : « Un roi mi-homme mi-requin est resté 129 ans à Paris ». Il se comprend **sans connaître le nom** et
  promet un choc concret (des chiffres, un contraste, un affrontement) : « Blood River : 3 blessés d'un côté, des
  milliers de morts de l'autre » (notre meilleure vidéo longue) plutôt que « Soumaoro Kanté n'a jamais parlé » (il
  faut savoir qui il est). Forme qui marche en Short : « <date> : <qui> a <fait quoi> contre <qui> » (section 14). Jamais « Découvrez le secret… », « mystère »,
  « caché » seuls, pas d'emoji, pas de majuscules d'emphase, pas de hashtag.
- `"caption"` : 1 ou 2 phrases qui donnent envie, puis **une question courte** qui appelle un commentaire (« Ménélik devait-il faire
  la guerre pour un seul mot ? », jamais « Tu connaissais cette histoire ? »), puis **2 ou 3 hashtags** au plus :
  `#histoire` + le royaume ou le pays. Le hashtag de marque `#avantlesfrontieres` est ajouté à l'upload.
- **Sources et crédits d'un Short** (30/12/2026) : le moteur les ajoute seul sous la légende (`description.build_short`) : sources, auteurs
  des images sous licence, voix, sons. N'écris rien de tout ça dans `"caption"`.
- `"commentaire"` : le 1er commentaire YouTube, **écrit pour cette vidéo** (28/12/2026), 200 caractères au plus. Un choix
  précis où chaque réponse se défend, avec les noms de l'histoire (« Cetshwayo : mort naturelle ou empoisonné ? Dis pourquoi »), jamais une phrase qui irait sous n'importe quelle
  vidéo, ni un fait absent de la voix. Sans ce champ, la question de la légende part, suivie d'une relance de la chaîne
  (`publish.first_comment`). Il reste à épingler à la main.
- **Miniature personnalisée** (22/12/2026, automatique) : `upload` fabrique `out/cover.jpg` (`Renderer.cover`) et la
  dépose avec la vidéo ; après la publication, `publisher.yml` la pose sur YouTube une fois la vidéo traitée
  (`youtube_thumbs.py`, section `publish.miniatures` des deux YAML ; reprise chaque jour tant que YouTube traite
  encore). Style « une idée » (`miniatures.py`, 30/12/2026, demande du créateur d'après YouTube Studio ; obligatoire pour les épisodes datés du
  31/12/2026 et après, `[miniature]`) : **un sujet, un seul texte de 2 à 4 mots, une lumière**. Plus de date, de sous-ligne ni de
  phrase grise. **Short : on comprend l'histoire en regardant la miniature seule**, sans le titre ni la voix
  (créateur, 30/12/2026) : qui, quoi, et la question ou le choc, en 1 à 3 lignes et 8 mots au plus. Écris d'abord `"miniature_idee"`, la
  phrase qu'un inconnu dirait en la voyant ; si elle ne raconte pas l'histoire, change d'images ou de texte. « PLUTÔT LA CENDRE » ne dit
  rien à qui ne connaît pas Béhanzin ; « CE ROI A BRÛLÉ / SON PROPRE PALAIS » se comprend. Et **jamais la même recette d'une vidéo à
  l'autre** : change les images, la place du texte, la police et les couleurs. **Tu es libre de la composition** (créateur, 30/12/2026) : pars de l'histoire (qui, contre qui, quel objet, quel lieu) et
  propose la miniature la plus pertinente ; les formats ci-dessous sont des points de départ, `libre` va plus loin. Seule l'identité est
  fixe : noir et blanc chaud, crème, brique et or, polices, ombres (le moteur s'en charge). Le texte ne répète pas le titre : il ouvre une tension (« PLUTÔT LA CENDRE », « QUI CROIRE ? »). Jamais de texte sur un
  visage, jamais une affirmation fausse. À écrire dans `plan.json` à chaque épisode, puis **regarder
  `miniature.jpg`** (écrite par `stills`, à côté de la planche ; Read) et corriger jusqu'à ce qu'elle soit lisible en petit, sans texte sur un
  visage ; `stills` signale les gênes (`❌ [miniature]`) :
  - `"miniature": ["QUI CROIRE ?"]`, `"miniature_accent": "CROIRE"` (facultatif, le mot en couleur) ;
  - `"miniature_style"` : long `affiche` (sujet au centre, texte en haut), `droite` (sujet à droite), `gauche` ; **jamais celle de
    l'épisode long précédent**. **Un long montre plusieurs photos de sa vidéo** : `"miniature_photos": ["foule", "palais"]` (1 à 3 archives,
    autres que le sujet : l'adversaire, le lieu, la bataille), fondues derrière le héros ;
  - `"miniature_style": "libre"` (Short ou long) : tes calques et ton texte, sans limite de répétition :
    `"miniature_calques": [{"image": "foule", "plein": true, "ombre": 0.5, "lumiere": "rouge"}, {"image": "roi", "x": 0.7, "y": 0.4, "taille": 0.45}]`
    (du fond vers l'avant ; x, y, taille en fractions ; sujet détouré d'office, `"detoure": false` pour poser une photo entière) et
    `"miniature_texte": {"x": 0.5, "y": 0.62, "taille": 0.09, "lignes": 2, "aligne": "centre", "police": "sans", "trait": true}` ; **Short : sept formats, jamais un de ceux des 3 Shorts précédents** (30/12/2026, demande du créateur) : `visage` (gros plan, texte
    dessous), `scene` (l'archive entière, foule, bataille, carte ; `"miniature_y"` place le texte hors des visages), `geant` (mots
    géants derrière la tête), `bord` (demi-visage au bord, mots empilés), `trio` (2 ou 3 personnes en colonnes,
    `"miniature_images": ["a", "b", "c"]`), `objet` (statue, couronne, lettre),
    `recit` (deux images qui racontent, l'une au-dessus du texte, l'autre au-dessous : `"miniature_images": ["conference", "@carte"]`).
    `@carte` : l'Afrique en papier, ses frontières et une règle, dessinée par le moteur ; `@afrique` : sans la règle. Ce sont les frontières
    d'aujourd'hui : pour l'époque d'avant, prends une carte ancienne. Pour `recit` et `libre` : `"miniature_couleurs": ["blanc", "bande",
    "or"]` (une par ligne) et `"miniature_date": "1884"`, facultatifs, pas à chaque fois. Choisis celui que l'histoire appelle, change aussi la
    lueur et le mot en couleur. Le texte et la date restent entre y 340 et 1500 (sur 1920) : plus haut, YouTube
    recadre ou couvre ; plus bas, il pose son titre. La date se colle au titre, jamais en haut de l'image ;
  - **Essayer une miniature** (30/12/2026), sans voix, sans montage, sans rien publier : GitHub, onglet Actions, « Essai de miniature »
    (`miniature.yml`) : le dossier de l'épisode, et au choix un texte ou une image IA ; l'image est en bas de la page du lancement
    (Artifacts). À la main : `cli <épisode> miniature --texte "QUI A TRACÉ / LES FRONTIÈRES ?" --ia "…" --seed 2` ;
  - **Images créées par IA** (créateur, 30/12/2026 : gratuit, Cloudflare) : `"miniature_ia": {"salle": {"prompt": "diplomats around a long
    table, huge map of Africa without borders on the wall, 1880s", "seed": 3, "format": "carre"}}`, puis `salle` s'emploie comme une archive
    (calques, `miniature_images`, `miniature_photos`). Sers-t'en dès qu'aucune archive ne raconte l'histoire aussi clairement : scène, foule,
    bataille, trésor, ville disparue. Une image pas claire : change le `seed` ou le prompt, relance `stills`. Limites (`[miniature]`) : pas de
    personne nommée ni de gros plan de visage (le héros vient de l'archive, l'IA fait la scène autour), pas de fausse archive, pas de
    violence. La description des longs le dit ;
  - `"miniature_lueur"` : `chaude`, `rouge` ou `feu` (braises : seulement si l'histoire parle d'un feu) ;
  - `"miniature_decor": {"prompt": "earthen palace walls at night, smoke", "seed": 3}` : **décor généré par IA** (gratuit, Cloudflare ;
    permis par le créateur le 30/12/2026) : un lieu, une matière, un ciel, sans personne. Facultatif ; sans réponse du service, le
    moteur peint le fond. Une reconstitution (objet, lieu) peut aussi être le sujet (`miniature_image`). Le visage d'une personne
    réelle, lui, vient toujours de l'archive : détouré et éclairé, jamais redessiné ;
  - `"miniature_image": "<clé>"` : un portrait net **du héros lui-même**, tête entière, 500 px au moins. Pas de portrait
    connu : un objet ou une scène avec `"miniature_visage": false` et `"miniature_keys"`, jamais le portrait d'un autre ;
    **jamais une photo où il y a plusieurs personnes** (Olympio, 29/12/2026 : l'outil a pris le visage de Kennedy), sauf si
    `"miniature_visage"` désigne la tête du héros, vérifiée à l'œil ;
  - `"miniature_visage": [cx, cy, h]`
    en fractions de l'archive si la tête est mal placée. Le visage vient toujours de l'archive, jamais d'une IA. Il faut l'accès YouTube
  de la chaîne une fois (secrets `YT_CLIENT_ID_FRONTIERES`, `YT_CLIENT_SECRET_FRONTIERES`, `YT_REFRESH_TOKEN_FRONTIERES`,
  `scripts/youtube_token.py`) et une chaîne validée par téléphone ; sans eux, la vidéo part sans miniature.
  Les épisodes déposés sans miniature (avant le 23/12/2026, ou ratée à l'upload) sont rattrapés seuls par
  `publisher.yml` (`cli episodes/frontieres miniatures` : l'image d'ouverture seule est retéléchargée, une fois).
- **Facebook** (23/12/2026, page facebook.com/avantlesfrontieres) : publiée en direct par l'API Graph
  (`auracontent/services/publishing/facebook.py`, section `publish.facebook` des deux YAML), sans Zernio. Short = Reel
  (jusqu'à 90 s ; au-delà, vidéo de page), épisode long = vidéo de page ; la légende finit par le lien de la chaîne
  YouTube. Jamais bloquant : une erreur Facebook n'empêche ni YouTube ni TikTok, ni ne fait republier le lendemain.
  Secrets `FB_PAGE_ID_FRONTIERES` et `FB_PAGE_TOKEN_FRONTIERES` (jeton de PAGE qui n'expire pas), obtenus une fois :
  1. developers.facebook.com → Mes apps → Créer une app (cas d'usage « Gérer tout sur votre Page »), laissée en mode
     développement (suffit pour publier sur sa propre page).
  2. Outils → Explorateur de l'API Graph : choisir l'app, « Obtenir un jeton d'utilisateur » avec `pages_show_list`,
     `pages_read_engagement`, `pages_manage_posts`.
  3. Outils → Débogueur de token d'accès : coller ce jeton → « Prolonger le token d'accès » (jeton de 60 jours).
  4. Dans l'explorateur, avec le jeton prolongé : `GET me/accounts` → l'`access_token` de la page (il n'expire pas) et
     son `id`. Les deux vont dans les secrets GitHub, jamais ailleurs.

## 12. Le format long (8 à ~60 min, 16:9) : un récit continu

**Style documentaire (25/12/2026, choisi par le créateur sur l'extrait test Lumumba ; prime sur tout le reste de cette
section et du document pour les épisodes longs datés du 25/12/2026 et après).** Référence : un documentaire d'Arte. Le
moteur l'applique seul (`documentaire.py`), `lint` refuse ce qui en sort. Les Shorts ne changent pas.
- **Images variées (30/12/2026, demande du créateur ; prime sur les points ci-dessous pour les épisodes longs datés du
  30/12/2026 et après).** On regarde un film, pas un diaporama. Le noir et blanc, la lenteur, la voix, la musique et les
  faits sourcés ne changent pas.
  - **Une preuve d'abord** (`[preuve]`) : le 1er plan montre un objet, un document ou un film de la scène.
  - **L'adversaire dans la première minute** (`[adversaire]`) : une des `"voix"` du `recit` porte `"adversaire": true` et ses
    mots exacts, sourcés, viennent avant le 110e mot.
  - **Changer de nature d'image** (`[nature]`, `[variete]`) : chaque plan image dit sa `"nature"` (`portrait`, `photo`,
    `document`, `objet`, `lieu`, `gravure`) ; jamais plus de 4 plans de même nature de suite, 2 ou 3 de préférence.
  - **`plaques`** (`[plaque]`, 4 au moins) : `{"text": "LÉOPOLDVILLE", "sub": "30 juin 1960", "from": "L4", "to": "L4+4"}`,
    à chaque nouvelle scène (lieu, date) et à chaque nouveau personnage (nom, fonction, âge) ; 2,5 à 7 s, jamais par-dessus une
    légende, une citation, une carte ou une vraie voix.
  - **Scènes documentaires** (`[scene]`, à partir du 01/01/2027) : 4 à 14 plans `table`, `preuves` ou `balayage` (section 7), sur les
    documents et les moments qui prouvent quelque chose. `table` et `preuves` comptent comme une preuve pour le 1er plan.
  - **Phrases et chiffres forts à l'écran** (`[ecrits]`, `[mots]`) : 3 à 12 plans `citation` (les mots exacts, « qui » et
    « source ») ou `mots` (1 à 3 mots-clés sur une archive floutée pour une idée difficile, ou un chiffre avec sa source).
  - **Carte animée** (`[carte]`) quand un territoire est en jeu : 4 au plus, avec `"pourquoi"`. Les frontières dessinées sont
    celles d'aujourd'hui : dis-le, ou mets `"frontieres": false` pour une époque ancienne. Un royaume ou une frontière disparue
    se trace avec `points`, d'après un atlas ou un historien cité.
  - **Reconstitutions, trois styles** (`"style"` dans la fiche, section 7), quand l'archive manque ; 12 fiches et 25 % du temps
    au plus ; elles prennent du relief (`fx.depth`, 0,25 par défaut, 0,5 au plus : au-delà les objets se tordent) et une ambiance si besoin (`fx.atmo`), jamais les archives :
    - `"realiste"` (demande du créateur) : comme une scène filmée. Un objet, un lieu, des mains, une silhouette (une lettre qu'on
      signe, un bureau vide la nuit, une valise, un poste de radio, une piste d'aérodrome). **En couleurs sourdes, avec
      « RECONSTITUTION · IMAGE IA » à l'écran** (posé par le moteur) : l'archive est en noir et blanc, le public ne doit jamais
      confondre. Jamais de personne réelle, de visage, de foule, de violence ni d'enfant ; jamais « vintage », « archive »,
      « black and white » dans le prompt ; jamais en miniature.
    - `"encre"` : fusain, pour une scène du XXe siècle avec un personnage réel (de dos, `"personnage"`).
    - `"gravure"` (par défaut) : avant 1900.
    - **Choisir le tirage** : sans `"seed"`, `fetch` fait 3 tirages et la planche `build/reconstitutions.jpg`. Lis-la, écris dans
      chaque fiche le `"seed"` du plus juste (objets d'époque, mains, architecture), relance `fetch`. Trois ratés : change le prompt.
  - **Interviews** (historien, université) : seulement en CC BY vérifiée ou avec un accord écrit. « À titre éducatif » n'est pas
    une autorisation. Sinon le narrateur cite l'historien, nommé et sourcé.
- **Seulement des archives de qualité** : photographies et films d'époque d'abord ; pour un sujet ancien, manuscrits,
  gravures, objets de musée. Jamais d'image générée (pas de reconstitution), pas de photo d'aujourd'hui au milieu d'une
  scène du passé (seulement à la fin). Tout passe en noir et blanc homogène. Une archive ne revient jamais. Un film ou
  une photo en hauteur se montre dans son format, sur noir (`"cadre": "entier"` pour une image). Un portrait pris à un
  autre moment que la scène racontée est permis si sa légende dit le vrai lieu et la vraie date.
- **Rien d'ajouté à l'écran** : pas de carton de date, de plaque de rue, de carton citation, de fausse page de journal
  (montre le vrai journal en image), d'écran partagé, de tampon, d'accroche, de flash, de fumée ni de relief
  (`[sobriete]`). La voix dit les dates et les citations. `labels` : une légende fine, en minuscules, seulement pour
  situer (« Léopoldville, juillet 1960 »), 4 à 5 s (`[legende]`).
- **Pas de carte par défaut** : une seule, si le récit est incompréhensible sans elle, avec la raison dans
  `"pourquoi"` (`[carte]`).
- **Lent** : 6 à 12 s par document (`[lenteur]`), un seul mouvement doux par plan, fondus enchaînés ; coupe franche entre
  deux passages du même film. Passage au noir : automatique à chaque `repere`, ou un plan `"type": "noir"` de 1 à 2 s.
- **Voix** : Gemini **Charon**, grave, basse, posée (réglée par le moteur : n'écris ni `name` ni `rythme`). Phrases
  courtes. **De vrais silences** : `pause` de 1 à 2 s d'ordinaire, 2,5 à 6 s après un moment fort, pendant que l'archive ou
  le film continue.
- **Musique instrumentale de la région de l'histoire** (27/12/2026, demande du créateur ; remplace « ni musique »).
  Principe : le pays du récit choisit les instruments (section 9 : kora et ngoni pour le Mali ou le Burkina, oud et bendir
  pour l'Égypte, krar pour l'Éthiopie, mbira pour l'Afrique australe…). Écris toujours `"music": {"region": "…"}` ; sinon le
  moteur la devine d'après le texte. C'est la région **où se passe l'histoire**, pas celle du personnage en visite.
  - Le moteur place la musique seul : l'ouverture, chaque `repere`, la fin. Pour décider toi-même : `sections`
    (`[début, fin, mode, pas_s, intensité]`, intensité 0 ou 1), pas plus de la moitié de l'épisode.
  - Très douce sous la voix, elle remonte dans les silences et **se tait sous les vraies voix d'archives**.
  - `"music": false` : épisode sans musique (sujet qui le demande). `hits`, `rise` et `pulse` sont ignorés.
- **Pas de bruitage** (`bruitages` est ignoré).
- **Les vraies voix d'abord** : cherche-les avant d'écrire (carnet, `sources --paroles`, `ecouter`) et construis le récit
  autour : plusieurs passages de 10 à 25 s si les archives existent. Le narrateur se tait. Voix en français : seule,
  sous-titrée. Autre langue : l'interprète français par-dessus (voix `Orus`, puisque Charon raconte). `"qui"` et
  `"titre"` en minuscules. Sans voix libre : `"note_voix_archives"` dit ce qui a été écouté (`[voix]`). Jamais une voix
  sans licence (INA, RTBF, ONU…), jamais une voix recréée.
- **Durée : 15 à 30 minutes**, soit 1 500 à 3 300 mots (~110 mots par minute, silences compris ; `lint` refuse sous
  1 500), avec une archive différente pour ~22 mots. C'est la matière qui décide : peu d'archives nettes = un autre
  sujet, pas des images répétées.
- **Le récit** (`"recit"`, 27/12/2026, demande du créateur ; épisodes datés du 28/12/2026 et après ; `lint`, vérifié avant la
  voix). **Écris-le avant les phrases.** Raconter moins de choses, mais mieux :
  - `"question"` : UNE question pour tout l'épisode (« Que coûte un non à la France ? »), dite mot pour mot dans les 12
    premières phrases ; la fin y répond. `"parties"` : pour chaque `repere`, en quoi il y répond. Un fait intéressant qui
    n'y répond pas sort du texte.
  - `"point_de_vue"` : une phrase, depuis qui on raconte et ce que l'épisode veut montrer. Un point de vue n'est pas un parti
    pris : les faits gênants pour lui sont dits aussi.
  - `"scenes"` (`[scenes]`) : 4 à 6 moments précis (`ligne`, `ou`, `qui`, `decision`), pas un résumé chronologique. On entre
    dans la scène, on laisse vivre l'image, puis on explique.
  - `"voix"` (`[temoins]`) : au moins 3 personnes de 2 camps (`ligne`, `qui`, `camp`). D'abord de vrais enregistrements libres
    (dirigeants, témoins, historiens : deux au moins, sinon `"note_voix_archives"`) ; à défaut, le narrateur lit leurs mots
    exacts entre « », en les nommant (lettre, journal, mémoires, historien), avec `"source"`. Jamais une citation
    reconstituée ni un témoin inventé.
  - `"doute"` (`[doute]`) : la `ligne` où l'on dit ce qu'on ne sait pas ou ce que les historiens discutent, et la `source`.
  - **L'image est une preuve** : si l'archive de la chose dite n'existe pas, on change la phrase, pas l'image.
- **Contrôle image / voix obligatoire** (`concordance.py`, mêmes épisodes) : 90 % des plans jugés, au plus 8 % de « non ». Sans
  réponse de Gemini, `stills` sort avec le code 75 et laisse `images_a_verifier.json` : l'épisode attend le lancement suivant,
  qui ne redemande que les plans manquants. Après 3 lancements, c'est au réalisateur de regarder ces plans et de remplir
  `concordance.json` (`"par": "realisateur"`), honnêtement.
- Restent vrais : l'ouverture sur la scène la plus forte, la question avant ~40 s, l'image qui montre ce que dit la voix,
  la netteté, les faits sourcés, le filigrane de la chaîne en haut à gauche, la fin qui revient à l'ouverture (fondu au
  noir, sans carton de titre).

Lancé avec `frontieres_format: long` : dossier `episodes/frontieres/longs/<date>-<slug>/`, `"format": "long"` dans
`plan.json`. La référence, ce sont les grandes chaînes d'histoire racontée de YouTube (millions d'abonnés) : **une
seule histoire racontée d'un bout à l'autre, comme un film**, sans sommaire, sans cartons « chapitre 1 », sans
« dans cette vidéo nous allons voir ». Même méthode que le Short pour le reste (faits sourcés, archives libres,
planche contrôlée, ton de la section 2).

**La durée, c'est toi qui la choisis, selon la matière** (1 100 à 9 000 mots, soit ~6 à ~60 min, la voix lit ~150 mots par
minute ; `lint` refuse hors de ces bornes ; 23/12/2026 : plafond porté de 40 à 60 min par le créateur). Un sujet riche (sources nombreuses, beaucoup d'archives, des films d'époque, plusieurs
personnages et retournements) peut aller jusqu'à 60 minutes ; au-delà de ~6 000 mots, la voix met plus de jours à être lue
(quota Gemini) : écris l'épisode tôt le lundi ; un sujet ancien, avec peu d'images, reste court
(6 à 10 minutes) : **la qualité passe avant la durée**, une vidéo courte et dense vaut mieux qu'une longue qui
tourne en rond. Jamais de remplissage : une longue vidéo qui répète les mêmes images décroche le public.
`lint` vérifie la densité (`[densite]`) : au moins une archive différente pour ~32 mots de voix (9 000 mots demandent
~280 archives). **L'image suit la voix** (23/12/2026) : à la planche, Gemini regarde chaque plan avec la phrase dite pendant ce plan
(`concordance.py`) ; un plan « non » (la voix parle d'une bataille, on voit un marché) s'affiche avec ce qu'on voit, et
au-delà de 15 % de plans « non » la planche refuse (`[concordance]`, liste dans `concordance.json`) : change l'image
(une archive de la chose dite) ou cale le plan sur la phrase qui en parle. **Des images nettes** (23/12/2026) : une archive plein écran fait au moins 1 200 px de côté (1 600 conseillés)
en format long, 900 (1 200) en Short (`[nettete]`) ; même pour les époques lointaines, prends la meilleure version
(musées en haute définition : The Met, Cleveland, Art Institute ; fichiers Commons de grande taille), sinon montre
l'objet en entier (`"cadre": "entier"`). **Pas d'archive déjà vue** (23/12/2026) : au plus 15 % des archives d'un épisode long ont déjà servi
dans un épisode long précédent (`[deja_vu]`, la liste est donnée) ; une série sur un même lieu cherche d'autres photos
du lieu, d'autres objets, d'autres gravures. Refaire les images d'un épisode déposé, voix gardée :
`frontieres_refaire_images` avec `frontieres_episode`. Remonter un épisode déposé sans rien
réécrire (musique, moteur) : `frontieres_refaire_montage` avec `frontieres_episode` et `frontieres_format` = `long`. Avant d'écrire long, cherche d'abord les archives ; écris ensuite à leur mesure.

**Écriture** :
- **Ouverture (30 à 60 s)** : on entre au milieu de la scène la plus forte, au présent (« La nuit du 16 novembre 1892,
  le palais d'Abomey brûle. Et c'est le roi lui-même qui a donné l'ordre. »), puis on remonte le temps. Pas de
  présentation, pas de promesse en liste.
- **Un fil, des relances** : chaque partie se termine sur un fait qui ouvre la suivante ; les passages se font par
  l'image, la musique ou une phrase-pont, jamais par un titre à l'écran.
- **La construction** change à chaque vidéo (`"structure"`, section ci-dessous).
- **Fin** : retour sur l'image et la scène d'ouverture, ce que l'histoire dit aujourd'hui, puis une question simple.
- **Repères YouTube invisibles** : sur la 1re phrase de chaque grande partie, `"repere": "Le palais brûle"`. Rien ne
  s'affiche ; le moteur en fait `out/chapitres.txt` (à coller dans la description) et coupe la voix en blocs à ces
  endroits. `lint` refuse les cartons `"chapitre": true` à l'écran.

**Ouverture à l'image (mesuré sur Béhanzin, 12/12)** : pendant que la voix dit la scène la plus forte, l'écran **montre
cette scène** : le personnage, l'objet, le lieu de l'action, comme la miniature l'a promis. Béhanzin s'ouvrait sur
« le roi fait mettre le feu à son propre palais » avec 5 s de statue puis 15 s de cartes, puis une rue d'Abomey
d'aujourd'hui : il restait 58 % des spectateurs à 0:15 et 35 % à 0:31 (durée moyenne 1 min 14 sur 8 min 28), alors que
ceux qui passaient la 1re minute restaient jusqu'au bout. Donc :
- **pas de carte avant 15 s** (`lint` : `[map]`) ; elle arrive quand le récit situe le lieu (« Ce royaume s'appelle le
  Danxomè… dans le sud de l'actuel Bénin ») ;
- **pas de photo d'aujourd'hui** (ruines, rue, musée) pendant une scène du passé : elles servent à la fin, pour « ce
  qu'il en reste » ;
- **pas d'annonce** dans la 1re minute (« il faut remonter le temps », « faisons connaissance avec… », « pour comprendre
  cette nuit… ») : on entre dans le passé par un fait ou une image (`lint` : avertissement `[annonce]`).

**Ce qui retient (21/12/2026 : Blood River contre Béhanzin, Soumaoro et Ghana)** :
- **Une question dans les ~40 premières secondes** (avant le 110e mot ; `lint` : `[question]`, erreur vérifiée avant
  la voix) : l'enjeu dit comme une question (« Comment une telle armée a-t-elle pu se briser en une seule matinée ? »,
  Blood River, mot 88). Béhanzin posait la sienne au mot 1 409, Soumaoro au 907.
- **Aucune annonce dans la 1re minute** (« il faut remonter le temps », « pour comprendre… » : `[annonce]`, erreur).
- **Pas de détour par le présent dans l'ouverture** (Ghana s'ouvrait sur Accra en 1957, titre sur un empire du
  Moyen Âge ; Soumaoro sur un balafon joué aujourd'hui, titre sur un roi : `[detour]`, avertissement).
- **La description** (30/12/2026, créateur) est montée par le moteur : l'accroche (`"caption"` : 2 ou 3 phrases, l'image forte, le paradoxe, puis
  une question précise ; les deux premières lignes portent le nom, le lieu ou l'année, ce sont les seules visibles), l'abonnement, les
  chapitres, les vidéos proches, les sources, les hashtags, et les crédits tout en bas après un filet.
  `"videos_liees": [{"titre": "…", "url": "https://www.youtube.com/watch?v=…"}]` : 1 à 3 de nos vidéos longues sur un thème proche, copiées de
  `.stats/frontieres/stats.md` (jamais une adresse de mémoire).
- **L'enjeu dans les 30 premières secondes** (épisodes datés du 31/12/2026 et après) : la question avant le **60e mot** (`[question]`), sans
  présentation ni contexte avant elle.
- **Le titre, la miniature et la 1re image racontent la même scène.** La miniature : un sujet fort (visage d'archive,
  objet, lieu) et **2 à 4 mots en très gros** qui posent la question ; jamais une étiquette d'archive
  (« BALAFON · CONCERT ») comme texte principal, jamais un sujet absent de l'ouverture.
- **Une relance au moins tous les ~400 mots** : une menace, un doute, « mais ce qu'il ignore… » (`[relance]`,
  avertissement).
- **La voix suit le récit** : `"voice": {"rythme": "vivant"}` dans chaque nouvel épisode long (toujours grave et
  proche, mais plus vive dans l'action, plus lente avant une révélation ; huit minutes au même débit lassent).
Ces règles valent pour les épisodes datés du 22/12/2026 et après (`lint.LONG_RULES_SINCE`) et pour les essais.

**Image** : une archive toutes les 5 à 10 s (80 à 150 plans pour 12 min) ; une carte quand le récit situe le lieu (jamais avant
15 s), qui part de l'Afrique entière, et une autre quand le lieu change vraiment ; `labels` (nom, titre, date) en bas à gauche quand
une personne ou un lieu apparaît ; 3 à 6 extraits de journaux (section 7) ; `stamps` très rares. Pas de `hook` ni de
sous-titres incrustés : le moteur écrit `out/<slug>.srt` pour YouTube.

**Voix** : Orus, **très grave, très basse, tout près du micro** (le moteur la dirige ainsi d'office en format long) ;
ton posé de conteur, jamais d'emphase. Phrases de 8 à 25 mots, plus amples que dans un Short ; des silences
(`pause` 0,8 à 1,5 s) avant une révélation. Lue par blocs d'environ 400 mots (~2 min 30, 4 requêtes Gemini pour
10 min) : au-delà, Gemini dérive (autre langue, phrases sautées, arrêt). Chaque prise est contrôlée avant d'être
découpée : un mot étiré sur des secondes, un long silence dans une phrase ou une phrase au débit anormal la font
refuser et relire (3 essais). Ne jamais « réparer » une prise refusée en changeant les seuils.

**Musique** : seulement aux moments forts (l'ouverture, les grands tournants, le sommet de l'histoire, la fin) ;
l'exposé se raconte sur la voix seule et le souffle de pièce. Pas plus de la moitié de l'épisode sous musique.

**Sorties** (artefact du workflow) : `out/<slug>.mp4` (1920 x 1080), `out/<slug>.srt`, `out/chapitres.txt`,
`stills.jpg`.

### Les Shorts tirés de l'épisode long (à la demande seulement)

Depuis le 21/12/2026, **les Shorts de la chaîne sont des Shorts natifs (section 14)**. Un extrait d'épisode long
commence au milieu d'un récit, avec la voix lente du format long : les nôtres plafonnaient à 200-350 vues, quand les
Shorts écrits pour la verticale de la même niche passent 100 000. Les extraits ne se font plus d'office ; ils restent
possibles à la main (`frontieres_format` = `shorts` avec `frontieres_episode`). Rien à lire en plus : la voix est
découpée dans celle de l'épisode, les archives sont les mêmes.
C'est **toi qui choisis les passages**, dans `plan.json` de l'épisode long :

```json
"shorts": [
  {"de": "L34", "a": "L40", "accroche": ["IL BRÛLE SON PALAIS", "AVANT L'ENNEMI"],
   "titre": "Pourquoi ce roi a brûlé son propre palais"},
  {"de": "L70", "a": "L77", "accroche": ["LE REQUIN EST RESTÉ", "129 ANS À PARIS"],
   "titre": "Le roi requin d'Abomey rentre au Bénin"}
]
```

- **30 à 62 s**, des phrases entières (`de` : 1re phrase, `a` : dernière), un passage qui **se comprend seul** : la
  première phrase pose la situation sans renvoyer à ce qui précède (« il », « ce jour-là » sans nom : non), la
  dernière est une révélation ou une chute, pas une transition.
- Les meilleurs : l'ouverture, le grand retournement, une révélation chiffrée, un personnage étonnant ; pas deux
  passages qui racontent la même chose.
- `accroche` : 2 ou 3 lignes courtes en capitales, affichées les 3 premières secondes (le paradoxe du passage, comme
  l'accroche d'un Short) ; `titre` : le titre YouTube du Short (100 caractères au plus).
- Le Short se termine sur « L'histoire complète sur la chaîne » ; sa légende renvoie vers la vidéo longue et crédite
  les archives du passage. Sans `"shorts"`, l'ouverture de l'épisode sert d'extrait.
- `stills` vérifie les passages (`[shorts]`) : 2 au plus, durée, accroche.

### Le montage du format long

- **Transitions** (le moteur les choisit, `"transition"` sur un plan pour forcer `cut`, `fondu`, `noir`, `flash`) :
  passage par le noir à chaque repère YouTube (changement de partie), coupe franche sur un impact musical, fondu de
  0,7 s autour d'une carte, d'un journal ou d'un film, enchaîné de 0,4 s entre deux archives. Jamais le même effet
  70 fois de suite.
- **Aucune image figée** : une archive de plus de 5 s dont le cadrage ne bouge presque pas reçoit une lente poussée
  vers l'avant (6 à 10 %) ; `"fx": {"fixe": 1}` l'empêche (document à lire, par exemple). Au-delà de 12 s, `lint`
  avertit (`[rythme]`) : coupe en deux cadrages du même document, ou change de document.
- Grain de film discret (le scintillement « vieux film » des Shorts fatiguerait sur 10 minutes).

### Le rythme : un épisode par semaine, construit jour après jour

- **Chaque jour à 10 h 17** (Paris, après la remise à zéro du quota Gemini) : cron-job lance `generator_video.yml`
  avec `channel=frontieres` et `frontieres_auto=true` (les horaires sont sur cron-job, pas dans les workflows), qui
  avance l'épisode de la semaine.
  - **Lundi** : le réalisateur choisit l'histoire, sa durée, écrit tout le plan, cherche archives et films et lance
    la voix. Si le quota gratuit du jour ne suffit pas : `voice` s'arrête alors avec « voix lue à
    k/n blocs » (code 75). Ce n'est pas un problème : on commite, sans PROBLEME.md.
  - **Jours suivants** : sans réalisateur, la voix reprend là où elle s'était arrêtée (mêmes blocs gardés, même
    modèle, même timbre).
  - **Dès que la voix est complète** : planche (règles vérifiées ; si elles refusent le plan, un PROBLEME.md est
    écrit et le réalisateur corrige au lancement suivant), sons, montage, dépôt sur Hugging Face avec le titre et la
    description (`description.py`), puis `publication.json` dans le dossier : l'épisode est prêt, les lancements
    suivants ne font plus rien jusqu'au lundi.
- **Dimanche 17 h 07** : cron-job lance `publisher.yml` avec `channels=frontieres`, qui le publie sur YouTube (catégorie Éducation, voix déclarée « contenu
  synthétique »). Une vidéo de plus de 6 jours n'est jamais publiée : si la semaine a échoué, rien ne part.
- Entre les deux, l'épisode peut être regardé (artifact du run). **Voix ratée** : relancer `generator_video.yml`
  avec `channel=frontieres`, `frontieres_episode=<dossier>` et `frontieres_refaire_voix` coché. La vidéo et ses
  Shorts pas encore publiés sont retirés de Hugging Face, la voix est effacée puis relue, et l'épisode est remonté
  et redéposé (étape `retirer` de `cli.py` ; refusé si la vidéo longue est déjà en ligne).

## 13. Deux vidéos ne se ressemblent jamais

Une chaîne dont toutes les vidéos ont la même forme lasse vite. Pour chaque épisode (Short ou long) :
- **`"structure"`** : la construction du récit, différente des **2 épisodes précédents** (`lint` : `[ressemble]`) :
  - `enquête` : on part d'une énigme, on remonte les indices ;
  - `portrait` : une vie, de la naissance à la trace laissée ;
  - `objet` : un objet raconte son histoire (Abomey) ;
  - `bataille` : avant, pendant, après un affrontement ;
  - `trajet` : un voyage (Mansa Moussa vers La Mecque), étape par étape sur la carte ;
  - `procès` : une accusation, des témoins, un verdict ;
  - `compte à rebours` : les jours ou heures qui mènent à un basculement ;
  - `double destin` : deux personnes que l'histoire oppose ou relie ;
  - `lettre` : une lettre ou un discours d'époque, lu et remis dans son contexte ;
  - `lieu` : une ville ou un monument à travers les siècles.
- **Musique** : le moteur change d'office la tonalité et les mélodies de kora d'un épisode à l'autre ; varie aussi
  les modes et les intensités (`lint` refuse la même suite que l'épisode précédent). `music.tonique` (« ré », « mi »,
  « fa », « sol », « la », « do ») force une tonalité.
- **Ouverture** : ne reprends pas le même type d'ouverture que l'épisode précédent (un visage, un objet, une carte,
  un document, un lieu vide…), ni la même formule de première phrase.
- **Image** : alterne les rythmes (lent et contemplatif, ou serré), la place des cartes et des journaux.

## 14. Les Shorts natifs (`frontieres_format` = `short`, décidé le 21/12/2026)

Un Short de la chaîne est **écrit pour être un Short**, jamais découpé dans un épisode long. Il se lance avec
`generator_video.yml` (`channel` = `frontieres`, `frontieres_format` = `short`), à la main ou par une tâche cron-job à
part ; il est déposé dans la file des Shorts (`config/channels/frontieres_shorts.yaml` : YouTube Shorts + TikTok, le
plus récent pas encore publié d'abord) et ne prend jamais le créneau de l'épisode long du dimanche. Voix : la même clé Gemini que
l'épisode long (`GEMINI_API_KEY_FRONTIERES`) ; un Short coûte une seule requête, mais le jour où le quota est épuisé,
la voix de l'épisode long reprend le lendemain (rien d'anormal, section 12 « Le rythme »).

**Le sujet choisi par le créateur passe d'abord** (28/12/2026) : lance `uv run python -m auracontent.channels.frontieres.choisis`. S'il
donne un sujet, c'est celui du jour, avant la règle « un Short sur deux avec une vraie voix » (cherche quand même sa voix) ; ses
notes sont des pistes à vérifier. Un seul par semaine : la commande répond « libre » ensuite. Quand le Short est fait, remplace dans
`episodes/frontieres/shorts_choisis.md` son `[ ]` par `[x]` et ajoute ` → <dossier>` au bout de la ligne, dans le même commit (et la ligne
`  - short :` dans `sujets.md` si le sujet y est). Si les archives libres ou les faits ne suffisent pas : `[-]`, la raison en dessous, et
prends le suivant. Note le choix dans `choix_short` (« choisi par le créateur »). Un sujet imposé au lancement (`topic`) reste prioritaire.

**Sinon, le sujet du Short** (23/12/2026) : une scène tirée de `sujets.md`, **sans jamais cocher la ligne** (la liste est
celle des épisodes longs, section 1). **La force de la scène passe avant tout le reste** : lis d'abord
`.stats/frontieres/stats.md` (« Nos chiffres », écrit par `stats.py` avant chaque lancement : vues, × médiane, % regardé,
abonnés gagnés de nos vidéos, et ce que chacune avait), puis compare **au moins 3 scènes candidates** : une du sujet
de l'**épisode long de la semaine** (un bonus : le Short donne envie de voir le dimanche), une d'un **autre sujet** de
la liste, une **personnalité dont la vraie voix est libre** (`paroles conseil`, carnet ; un Short sur deux en a une).
Prends la plus forte : reconnue en 2 secondes (un objet, un roi, un trésor, une personne célèbre), un choc concret
qu'on comprend sans le son, et proche de ce qui retient dans nos chiffres (23/12 : le balafon et le roi forgeron,
deux objets mystérieux, devant la charte et Genève). Note-le dans `plan.json` :
`"choix_short": {"candidates": ["…", "…", "…"], "pris": "…", "pourquoi": "…"}`. Jamais une scène déjà faite en Short (dossiers de `episodes/frontieres/` et lignes
« short : »). Note le Short sous la ligne du sujet (`  - short : 2026-12-21-charte-kouroukan-fouga`), ou dans « Déjà
faits hors liste » pour un sujet hors liste, dans le même commit. Un épisode long peut ensuite raconter en entier un
sujet déjà effleuré par un Short.

**La scène** : la mécanique de la section 1, « Ce qui touche », en une seule scène qu'on comprend en 2 secondes : un
refus, une ruse, une victoire improbable, un trésor, un défi lancé à plus fort que soi. Un nom propre au plus dans la
1re phrase, et seulement s'il est connu ; sinon « un roi », « une reine », « un forgeron ». Même rigueur que le reste :
faits sourcés, archives d'abord, reconstitutions signalées, jamais une image générée présentée comme une archive.

**Le texte** (`lines`, au moins 85 mots, durée selon l'histoire : les règles du Short de ce document s'appliquent) :
- phrase 1 (9 à 14 mots) : la scène et le paradoxe, au présent, sans date ;
- phrase 2 ou 3 : l'enjeu, avec un chiffre (« douze ans », « 400 fusils contre des lances ») ;
- une relance au milieu (« Sauf que… ») ;
- l'explication en 2 ou 3 phrases courtes, avec la source dite (« selon le récit du capitaine… ») ;
- la dernière phrase : le dernier fait ou une citation (Kaunda : sa phrase de 2017, et on coupe). Rien après.

**L'ouverture et la fin à l'écran** (30/12/2026, demande du créateur : « la vidéo commence toujours par la miniature alors que les
paroles sont dans l'autre image » ; `timeline.short_net`, posé par le moteur) :
- **Début** : aucun carton par-dessus l'image. La phrase 0 s'affiche en bandeaux dès la 1re image, avec l'en-tête (`"header"` : nom et
  année). La 1re image montre donc **ce que dit la phrase 0**. `"hook"` et `"accroches"` restent obligatoires : ils servent à
  choisir l'accroche, à écrire la phrase 0 et le titre.
- **Fin** : coupe nette 0,5 s après la dernière syllabe, sans carton, sans impact ni musique seule.
- `"question_ecran"` : une question de 9 mots et 48 signes au plus, affichée les 3 dernières secondes, sur cette histoire et avec un de ses
  mots (« Kaunda avait-il le choix ? »), jamais « Quel dirigeant voulez-vous voir ? » (`[ecran]`). Elle peut reprendre, en plus
  court, celle de la légende. Laisse le haut de la dernière archive libre (la question est à y 190 à 450).

**La 1re image** : le sujet remplit le cadre et **bouge déjà** (relief, mouvement de caméra, `fx.atmo` honnête), en
lumière chaude ; jamais une carte, un texte d'archive à lire ou un paysage vide.

**Le titre** (`"title"`, 70 caractères au plus ; vise 50, le reste est souvent coupé dans le fil des Shorts) : « <date> : <qui> a <fait quoi> contre <qui> » ou le paradoxe affirmé
de la section 11 : « 1892 : le roi qui a brûlé son palais plutôt que de le livrer ». La légende (`"caption"`) s'ouvre sur
le paradoxe en une phrase courte (la seule visible sans ouvrir la description) et finit sur une question qui appelle un
commentaire. Le 1er commentaire (`"commentaire"`) est propre à chaque Short, section 11.

**Accroche, question, série** (27/12/2026, demande du créateur ; `lint`, vérifié avant la voix) :
- **Dix accroches avant de choisir** (`[accroche]`) : écris dans `"accroches"` 10 propositions vraiment différentes, de
  9 mots au plus chacune (un refus, un chiffre, un objet, une conséquence, un paradoxe…). Garde pour `"hook"` la plus
  claire et la plus surprenante **parmi celles que les sources prouvent**, mot pour mot. Un visiteur qui ne connaît ni la
  personne ni le pays doit comprendre. Jamais une opinion choquante ni une exagération pour faire réagir.
- **Une vraie question** (`[reaction]`) : jamais « Tu connaissais cette histoire ? ». Demande de prendre parti sur un choix
  de l'histoire, sans supposer un fait non prouvé et sans pousser une réponse : « Ménélik devait-il faire la guerre pour un
  seul mot ? ». Une question différente à chaque Short.
- **La série du créateur** (`[serie]`) : `"serie": {"nom": "…"}`, le titre exact de la série de `sujets.md` où se trouve
  le sujet (séries 1 à 11, ou hors série). **N'invente jamais de série.** Écris-la dans la légende, avant la question :
  « Série : La colonisation et les résistances africaines. ». Pas de numéro d'épisode ni de `suivant` : l'ordre des séries
  reste celui des épisodes longs. `stats.py` compare les séries ; à force égale, prends celle qui retient le mieux.
  La playlist du Short reste sa `collection`.

**Archives sombres, citations et vraies voix** (22/12/2026 ; témoins, historiens, chefs traditionnels et griots aussi,
le 23/12, s'ils sont enregistrés sous licence libre : `"qualite"` dans `"paroles"`, carnet `paroles carnet --qualite`). Pour les sujets graves (un discours, une guerre, une
indépendance), et pour **tous les Shorts natifs depuis le 23/12/2026** (look imposé : `marque.short` de
`config/channels/frontieres.yaml`, `lint` : `[look]`), le ton des actualités d'époque :
- `"grade": "sombre"` : noir et blanc dur, noirs denses, grain marqué, bords sombres (images et films).
- `"sous_titres": "bandeaux"` : la phrase du narrateur posée en bandeaux noirs sur blanc, alignés à gauche, quatre
  lignes au plus (au lieu des mots qui défilent). On lit l'histoire sans le son.
- **Une ou deux scènes documentaires** (`[scene]`, à partir du 01/01/2027 ; section 7) : la loupe sur la pièce qui prouve l'histoire
  (`table`), ou deux sources face à face (`preuves`). Jamais au plan 0.
- **Carton citation** (plan `"type": "citation"`) : portrait assombri, guillemet rouge, ses mots exacts en gros, puis
  « QUI · OÙ, QUAND ». Deux phrases et 45 mots au plus, `qui`, `source` et `image` obligatoires (`lint` : `[citation]`).
  C'est la forme à prendre quand la voix de la personne n'est pas libre.
- **Paroles d'archives : sa vraie voix** (`auracontent/channels/frontieres/paroles.py`). Une phrase de `"lines"` peut être
  `{"parole": "<clé>", "start": …, "end": …, "text": "transcription mot pour mot", "traduction": "en français"}` :
  Gemini ne la lit pas, l'extrait prend sa place entre deux phrases du narrateur. À l'écran : nom et titre en bas
  (carré rouge), onde rouge qui suit sa voix, ses mots sous-titrés en blanc penché (la traduction s'il parle une autre
  langue). Déclaration dans `"paroles"` : `{"file": "File:…", "qui", "titre", "quand", "ou"}`.
  - **Seulement une voix libre** : Wikimedia Commons, domaine public, CC0, CC BY, CC BY-SA, vérifiés à chaque `fetch`
    (`sources … --paroles` pour chercher). Surtout les actualités filmées et discours anciens (souvent avant 1960).
  - **Ou sous licence écrite** : `{"fichier": "paroles/src/….wav", "licence", "titulaire", "preuve": "paroles/src/….pdf"}`,
    fichiers dans l'épisode. Les discours filmés après 1960 appartiennent presque toujours à une télévision, à l'INA ou à
    l'ONU (Sankara à l'ONU, Lumumba, Mandela…) : sans licence, Content ID les reconnaît dès quelques secondes. Dans ce cas,
    ses mots passent en carton citation.
  - **Jamais une voix recréée, clonée ou « restaurée » par IA** : on ne fait pas parler une personne réelle.
  - De 2 à 15 s par extrait (45 s en format long), au plus 35 % de la voix d'un Short (25 % en long), jamais la 1re
    phrase : l'accroche reste au narrateur (`lint` : `[parole]`). Les crédits vont seuls dans la description.

**L'interprète** (23/12/2026). Quand la personnalité ne parle pas français, on entend sa vraie voix seule une
seconde, puis elle baisse et un interprète dit la traduction en français, comme dans les documentaires de
télévision ; les sous-titres en français restent. L'interprète est une voix de synthèse Gemini (`Charon` ; `"interprete":
"Kore"` dans `"paroles"` pour une voix de femme), jamais celle du narrateur, signalée dans la description
(« Traduction dite par une voix de synthèse »). Automatique dès que la phrase `parole` a une `traduction` ;
`"doublage": false` pour garder la voix seule. Si Gemini ne répond pas, la vraie voix reste, sous-titrée.

**Trouver une voix, tout automatique** (22/12/2026). Une actualité filmée parle souvent *de* la personne sans qu'on
l'entende (Ghana 1957 : seul le commentateur américain). On n'écrit donc jamais une phrase `parole` sans avoir écouté :
1. `uv run python -m auracontent.channels.frontieres.paroles conseil` : **un Short sur deux fait entendre une vraie
   voix** (le précédent n'en avait pas : `lint` `[voix]`, vérifié avant la voix Gemini).
2. `… paroles carnet` : les voix déjà vérifiées de la chaîne (`episodes/frontieres/voix_verifiees.json`). Chaque voix
   utilisée s'y ajoute seule au `fetch` (fichier, qui, passages, épisodes) ; chaque écoute aussi.
3. `… sources "<nom>" --paroles` : la catégorie Commons de la personne et ses sous-catégories (« Speeches by… »,
   « Videos of… »), des mots-clés en plusieurs langues (speech, discours, address, interview), et les sons et films de
   la Library of Congress (`"loc": "<identifiant>"` dans `"paroles"`, seulement « no known restrictions »).
4. `… paroles ecouter "File:…" [--debut 60 --duree 600]` : chaque fichier libre est écouté par Gemini (toutes les
   langues, amharique compris : 23/12/2026), Whisper en secours. Pour chaque prise de parole : début, fin, texte
   d'origine, traduction française et qui parle (la personne, ou « commentateur », « interprète ») ; `start`, `end`,
   `text` et `traduction` en viennent. Vérifie aussi ce qu'est vraiment l'enregistrement (Sélassié 1968 : un message
   à son peuple pour la Journée des Nations unies, pas un discours à New York) et dis-le juste dans le récit.
5. Le jour « voix », si le sujet prévu n'a aucune voix libre, prends un sujet du carnet ou une personnalité dont une
   voix libre existe. Sans voix trouvée, carton citation et `"note_voix_archives"` : les fichiers écoutés et ce qu'on y
   entend. Personne n'est sollicité : tout se fait dans la tâche du jour.

**Rythme : les Shorts et l'épisode long sont publiés à part** (22/12/2026). Le Short part avec le générateur et le publisher quotidiens des autres chaînes ; l'épisode long a ses deux tâches cron-job :

| Tâche | Appel | Quand |
|---|---|---|
| Écrire et monter le Short | `generator_video.yml`, `channel` = `all` (le générateur quotidien de C'est arrivé ici et Le Fric en Clair : il lance aussi le Short, comme `frontieres_short_auto`) | chaque jour, avec les autres chaînes |
| Publier le Short (YouTube Shorts + TikTok) | `publisher.yml` sans paramètre (le publisher quotidien des autres chaînes, `channels` = `mystery finance frontieres_shorts`) | chaque jour, avec les autres chaînes (18 h) |
| Avancer l'épisode long | `generator_video.yml`, `channel` = `frontieres`, `frontieres_auto` = `true` | chaque jour 10 h 17 |
| Publier l'épisode long (YouTube) | `publisher.yml`, `channels` = `frontieres` | dimanche 17 h 07 |

- La file des Shorts publie à chaque appel **le Short déposé le plus récemment et pas encore publié** depuis moins de 14 jours ; file vide : rien
  n'est publié, sans erreur. Le Short écrit dans l'après-midi est donc publié le soir même à 18 h (le lendemain s'il
  n'était pas prêt à temps).
- `channel` = `all` (ou `frontieres` + `frontieres_short_auto`, à la main) écrit un Short natif (cette section) ; si le Short de la veille n'a pas été déposé (quota
  Gemini épuisé, planche refusée), il est **repris d'abord**, une fois ; au-delà d'un jour, un nouveau Short est écrit.
- **Quota Gemini** (même clé que l'épisode long, `GEMINI_API_KEY_FRONTIERES` si elle existe) : il repart à zéro vers
  9 h à Paris (minuit en Californie). Les jours où l'épisode long lit sa voix (lundi à mercredi en général), il peut ne
  rien rester pour le Short : il est alors repris au lancement suivant. Si l'épisode long tourne encore quand le
  générateur quotidien démarre, le Short attend la fin de l'épisode (même file `director-frontieres`).
- On regarde « Ont continué de regarder » contre « Ont balayé » dans YouTube Studio, Short par Short.