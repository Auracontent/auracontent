# Mamie Odette (chaîne `odette`)

**Depuis le 31/12/2026 (demande du créateur) : un épisode par jour**, avec les autres chaînes (`channel` = `all`), publié au passage suivant du Publisher.
Bilan après deux semaines (section 8). Sans épisode donné, la tâche écrit elle-même la première idée libre de `episodes/odette/idees.md`.

## 1. L'idée
Un petit agacement de la maison (une chaussette, un couvercle, un chargeur). Mamie Odette tape sur sa machine à laver, un passage s'ouvre,
et elle traverse des mondes absurdes avec son petit-fils Basile, comme si elle allait chercher le pain.

- **Mamie Odette** : 80 ans, bigoudis roses, blouse jaune. Blasée, sèche, jamais surprise. Peu de mots. C'est elle qui fait la chute.
- **Basile** : son petit-fils, très grand, sweat corail, une seule chaussette. Il panique pour deux.
- **Le passage** : toujours le hublot de la machine (violet et cyan). C'est le seul objet qui brille.

## 2. Ce qui fait un épisode
- 35 à 45 s, vertical (1080 x 1920), 24 images par seconde. Le problème est dit dès la 1re image, le passage s'ouvre avant 4 s.
- 3 ou 4 mondes, chacun avec **une seule** idée drôle, sa couleur, sa musique et son étiquette « PROGRAMME … ».
- Répliques de 8 mots au plus. Après chaque image absurde, un gros plan sur Odette qui ne réagit pas.
- Un vrai silence avant l'avant-dernière chute. La dernière réplique change le sens de l'histoire.
- Tout est original : jamais le personnage, la silhouette, une réplique ou un décor d'une série existante ; aucune personne réelle ni marque.
- Pas d'humour sur l'origine, le corps ou l'âge : on rit des situations. Odette et Basile sont de la même famille et se ressemblent.
- Humour pour ados et adultes : la chaîne n'est pas déclarée « pour enfants ».

## 3. Les fichiers d'un épisode
`episodes/odette/<slug>/` (modèle : `episodes/odette/la-chaussette/`)
- `plan.json` : `personnages` (voix Gemini et consigne de jeu ; `comme` : même voix qu'un autre), `lignes` (`id`, `qui`, `texte`, et au besoin
  `dit` : ce que la voix doit lire, `direction` : le jeu, `effet` : `hublot`), `plans`.
- Un plan dure `duree` secondes, ou jusqu'à la fin de sa dernière réplique + `fin`. `lignes` : `[["a1", 0.1]]` = la réplique a1 commence 0,1 s
  après le début du plan (après la réplique précédente pour les suivantes). `jusqua` : le plan coupe à la fin d'une réplique commencée avant.
  `saut` : passage tourbillon à l'entrée. `musique` et `sons` : noms de `son.py`. `etiquette` : titre, sous-titre, couleur.
- `film.js` : un dessin par plan, `nom(u, c)`, `u` = secondes depuis le début du plan. **Tout se cale sur les voix** : ne jamais écrire un temps absolu.
- Personnages et objets : `page/acteurs.js` ; décors : `page/decors.js`. Un objet qui sert à un seul épisode reste dans son `film.js`.

## 4. Fabriquer
```
uv run python -m auracontent.channels.odette.cli episodes/odette/<slug> check
uv run python -m auracontent.channels.odette.cli episodes/odette/<slug> minutage  # temps estimés, sans voix ni quota
uv run python -m auracontent.channels.odette.cli episodes/odette/<slug> voice
uv run python -m auracontent.channels.odette.cli episodes/odette/<slug> stills    # planche à regarder, obligatoire
uv run python -m auracontent.channels.odette.cli episodes/odette/<slug> render    # out/<slug>.mp4
```
Il faut Playwright (`uv pip install playwright`, puis `playwright install chromium`, ou `CHROMIUM=<chemin>`).

Sur GitHub : Actions, « Générateurs de Vidéos IA », `channel` = `odette`. Sans rien d'autre : un nouvel épisode est écrit, dessiné et fabriqué (`topic` = sujet imposé).
Avec `odette_episode` = un dossier : cet épisode est refait sans être réécrit. La vidéo est dans les artefacts du run, le titre et la description dans son résumé.

**Voix** : une requête Gemini par personnage (3 pour « La Chaussette »), gardée tant que ses répliques ne changent pas. Clé `GEMINI_API_KEY_ODETTE`
seulement, jamais la clé commune. Quatre modèles
essayés dans l'ordre (`MODELES`, `voix_base.py`), chacun avec son quota du jour. Le quota est celui du projet Google de la clé : la créer dans un projet à part. Une vraie voix enregistrée remplace Gemini : `voice/main/<id>.wav`.

**Publication** (`config/channels/odette.yaml`, YouTube et TikTok par Zernio) : case `odette_publier` cochée, la vidéo est déposée sur Hugging Face et part
au prochain passage du Publisher, une par passage, la plus ancienne d'abord. Décochée : la vidéo reste dans les artefacts ; pour la publier ensuite,
relancer avec `odette_episode` = le dossier et la case cochée (les voix déjà lues sont reprises, sans quota). `"deja_en_ligne": true` dans `publication` :
épisode publié à la main, jamais déposé en double. Secrets : `ZERNIO_API_KEY_ODETTE`, `YOUTUBE_ACCOUNT_ID_ODETTE`, `TIKTOK_ACCOUNT_ID_ODETTE`.
**Épisode bloqué** (quota Gemini, rendu) : le fichier `A_REPRENDRE` est posé dans son dossier, et le lancement suivant le reprend avant d'écrire un nouvel épisode
(trois essais au plus, puis on passe à la suite).
Le 1er commentaire part tout seul sur YouTube ; il reste à l'épingler à la main.

## 5. Écrire un épisode (réalisateur automatique ou conversation)
1. **Le sujet** : celui qui est imposé, sinon la première ligne non cochée de `episodes/odette/idees.md`. Lire les `plan.json` des 3 derniers épisodes :
   ni un monde, ni une structure de chute déjà vus.
2. **Trois chutes, puis une.** Avant tout, écrire dans `plan.json` (champ `"chutes"`) trois fins différentes en une phrase, puis choisir celle qui fait
   relire l'histoire autrement. Si l'on devine la fin au milieu du film, en prendre une autre.
3. **Les mondes** : 3 ou 4. Chacun prend une règle banale au sérieux et la pousse trop loin. Une idée, une image, une réplique, on sort.
4. **Les répliques** : Basile pose la question que tout le monde se pose ; Odette répond à côté, en moins de mots. Supprimer toute réplique qui explique
   la blague ou décrit l'image. Lire à voix haute : un mot qu'on ne dirait pas à table se remplace.
5. **`"idee"` et `"chute"`** en une phrase chacune ; `"publication"` : `titre` (70 caractères au plus, ne dévoile pas la fin), `description` (finit sur une
   question), `commentaire` à épingler, `miniature` (quel plan choisir, jamais la chute).
6. **Dessiner sans quota** : `minutage` estime les temps d'après les textes, puis `stills` sort la planche, `stills --plan <nom>` montre un plan en grand.
   Regarder CHAQUE plan : on comprend le lieu en une seconde, personne n'est coupé, les sous-titres (vers y = 1350 à 1620) ne couvrent
   ni visage ni texte, l'étiquette (y = 170 à 304) ne couvre rien, aucun écran vide. Corriger et recommencer.

7. **La réserve d'idées** : s'il reste moins de 4 lignes libres dans `idees.md`, en ajouter 4. Un agacement que tout le monde a vécu cette semaine, dit en une phrase,
   deux ou trois mondes et une chute. Rien qui ressemble à un épisode fait ; ni maladie, ni politique, ni religion, ni personne réelle, ni marque.

## 6. Boîte à dessin (`film.js`)
Copier la structure de `episodes/odette/la-chaussette/film.js`. Un plan : `nom(u,{t,d,O,B,L,parle}){ cam(...); décor; personnages }`, écrit en début de
ligne. `u` : temps du plan ; `d` : sa durée ; `t` : temps du film ; `L('a1')` : début d'une réplique dans le plan.
- **Caméra** `cam(x, y, zoom, secousse, t)` : `x, y` = point du décor au centre. Le sol est à 850, les pieds entre 930 et 1000. Plan large : zoom 1.13 à 1.45,
  `y` 560 à 620 (on voit 750 à 950 de large) ; gros plan d'Odette : zoom 2.35, `y` 600 ; de Basile : zoom 2, `y` 540.
- **Personnages** : `odette(O({...}))` (480 de haut), `basile(B({...}))` (650 de haut). Réglages : `x`, `y`, `face` (1 à droite, -1 à gauche), `look` [x, y], `lid` (paupières 0 à 1),
  `sm` (sourire -1 à 1), `brow`, `lean`, `tete`, `bG` / `bD` (main gauche / droite, décalage [x, y, pli] depuis l'épaule), `tG` / `tD` (`'chaussette'` ou, pour Odette, `'tasse'`),
  `nerv`, `eyeS`, `pupil`, `bouche` pour Basile, `robe: 'bleu'` et `pull: 'bleu'` pour leurs doubles. La bouche suit la voix toute seule.
- **Mouvements** : `tombe(P, q(u), a, b, x, y)` arrive par le hublot, `aspire(P, u, a, b, x, y)` y repart, `pas(t, marche)` marche, `back`, `ss`, `eo`, `ei`, `seg`, `lerp` pour les courbes.
- **Formes** (`/toon.js`) : `shape(points, {fill, lw, shade})` avec trait, `fillOnly(points, couleur)`, `stroke(points, épaisseur, {line})`, `text(mot, x, y, {font, fill, outlineW})`, `dot` ;
  points : `ell(cx, cy, rx, ry)`, `rr(x, y, l, h, r)`, `rect`, `spline([...])`, `noodle(a, b, pli, l0, l1)`, `arc`. Toujours `push()` / `pop()` autour de `translate`, `rotate`, `scale`.
  `shade` : l'ombre, un aplat plus foncé découpé dans la forme. Pas de dégradé, pas de flou.
- **Objets vivants** : `eye(cx, cy, rx, ry, {lid, look, skin})` et `mouth(cx, cy, largeur, {o, sm})` (`/visage.js`) sur n'importe quel objet ; `o: parle('NOM').o` fait bouger sa bouche.
- **Décors prêts** (`/decors.js`) : `buanderie`, `plage`, `guichet`, `lundi`. Un nouveau monde se dessine dans `film.js` : 3 ou 4 couleurs, un sol, un fond, un seul
  grand objet qui dit où l'on est ; remplir de -1500 à 3500 en largeur et de -1500 à 2300 en hauteur avec `bande`. La machine à laver y est, pour rentrer.
- **Musiques** : `maison`, `maison_bleue`, `titre`, `portail`, `surf` (vacances), `admin` (bureau), `gris` (triste), `salon` (feutré), `marche` (tribunal, roi), `arcade`
  (numérique), `tictac`, `silence`. **Bruitages** : `arrivee`, `souffle`, `bulles`, `boum`, `grosboum`, `plop`, `clic`, `ding`, `dingdong`, `sonnerie`, `reveil`, `marteau`,
  `agrafe`, `tapes`, `gorgee`, `vagues`, `pluie`.
- **Voix** : Odette `Gacrux`, Basile `Puck`, avec les mêmes consignes que « La Chaussette » (ce sont les personnages). Un ou deux autres rôles au plus, chacun avec une
  voix Gemini différente, `nom`, `couleur` et `style` en anglais (âge, humeur, débit) : une requête de plus par rôle.

## 7. Droits
Personnages, histoires, musiques et bruitages : originaux. Le trait (`toon.js`, `lib.js`, `visage.js`) vient de Lemo-Opuscar (LemoLab), licence MIT, texte
dans `page/LICENCE-lemo-opuscar.txt`. Polices Baloo 2, Titan One et VT323 : SIL Open Font License 1.1.

## 8. Bilan du test (deux semaines après chaque épisode)
On continue si plus de la moitié des gens regardent jusqu'au bout et si la vidéo est partagée. S'ils partent avant 3 s, on refait le début. S'ils restent
sans partager, on change l'écriture. Rien après les corrections : on arrête et on supprime la chaîne du dépôt.
