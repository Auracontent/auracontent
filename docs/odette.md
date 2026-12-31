# Mamie Odette (chaîne `odette`)

**En test depuis le 31/12/2026 : 3 épisodes, puis décision du créateur.** Lancement à la main seulement, jamais dans `all`, aucune
publication automatique.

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
uv run python -m auracontent.channels.odette.cli episodes/odette/<slug> voice
uv run python -m auracontent.channels.odette.cli episodes/odette/<slug> stills    # planche à regarder, obligatoire
uv run python -m auracontent.channels.odette.cli episodes/odette/<slug> render    # out/<slug>.mp4
```
Il faut Playwright (`uv pip install playwright`, puis `playwright install chromium`, ou `CHROMIUM=<chemin>`).

Sur GitHub : Actions, « Générateurs de Vidéos IA », `channel` = `odette`, `odette_episode` = le dossier. La vidéo est dans les artefacts du run.

**Voix** : une requête Gemini par personnage (3 pour « La Chaussette »), gardée tant que ses répliques ne changent pas. Clé `GEMINI_API_KEY_ODETTE`
si elle existe, sinon `GEMINI_API_KEY`, dont le quota est partagé avec mystery. Une vraie voix enregistrée remplace Gemini : `voice/main/<id>.wav`.

## 5. Droits
Personnages, histoires, musiques et bruitages : originaux. Le trait (`toon.js`, `lib.js`, `visage.js`) vient de Lemo-Opuscar (LemoLab), licence MIT, texte
dans `page/LICENCE-lemo-opuscar.txt`. Polices Baloo 2, Titan One et VT323 : SIL Open Font License 1.1.

## 6. Bilan du test (deux semaines après chaque épisode)
On continue si plus de la moitié des gens regardent jusqu'au bout et si la vidéo est partagée. S'ils partent avant 3 s, on refait le début. S'ils restent
sans partager, on change l'écriture. Rien après les corrections : on arrête et on supprime la chaîne du dépôt.
