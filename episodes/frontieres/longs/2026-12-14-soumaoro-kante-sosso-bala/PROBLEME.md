# Images à revoir avant de remplacer la version déposée (revue du créateur, 16/12/2026)

La voix est lue et bonne : **ne change aucune phrase** (`lines`), seulement `images` et `shots`. Puis `fetch`,
`stills`, relis la planche, et supprime ce fichier quand elle est propre (docs/frontieres.md, section 6).

1. **Chaque archive ne passe qu'une fois** (nouvelle règle `[repetition]` du format long). 29 archives reviennent
   deux fois : ur_balafon, balafon_sacre, bala_met, balafon_danse, griots, mamadou_diabate, griot_soussou, kangaba,
   donsos, susu_balafon, balafon_griot, gen_niane, kirina_bataille, gen_laye, baton, komo, forge_dogon, kurukan,
   sogolon, sundiata, guerriers, balafon_aly, kirina_danse, sido, koulikoro_view, koulikoro2, nianan, koulikoro3,
   balafon2. Remplace chaque second passage par un **nouveau document** trouvé avec
   `uv run python -m auracontent.channels.frontieres.sources "<mots>"` (cinq sources, dont Cleveland `cma:` et
   Chicago `aic:`, très riches en objets bamana, malinké, sénoufo) : forge et fer (soufflets, outils, lingots),
   instruments mandingues (kora, ngoni, balafon), chasseurs donso (tuniques, sifflets), Niger et Koulikoro (cartes
   postales anciennes), manuscrits ouest-africains, poids et bijoux en or. Varie les mots (français et anglais :
   « Bamana », « Malinke », « Mande », « blacksmith Mali », « hunter's shirt », « Koulikoro »). Si rien de juste
   n'existe pour un passage, allonge plutôt le plan voisin (jamais plus de 12 s sur une même image).
2. **Cartes en anglais ou d'un autre style** : retire `ancient_map` (« ANCIENT GHANA », « MAURITANIA »),
   `mali_map2` (« ATLANTIC OCEAN »), `ghana_map` et `mali_carte` (cartes vertes ou orange). Remplace-les par des plans
   `map` du moteur, noms en français, avec des `pins` sur les lieux dont parle la voix (Koumbi Saleh, Niagassola,
   Kangaba, Kirina, Koulikoro, Niani selon la phrase).
3. **Généalogies coupées** (`gen_niane`, `gen_laye`) : le texte déborde du cadre. Cadre-les en entier (`h` ≥ 0,9,
   sans zoom) le temps qu'on les lise, une seule fois chacune.
4. **Illustrations de style bande dessinée** : retire `sundiata` (« Soundiata · illustration moderne ») et
   `kirina_bataille` (« Illustration moderne · Kirina »). Garde les œuvres réelles et situées. Si aucune archive ne
   montre la bataille de Kirina ou Soundiata, une **reconstitution** avec sa fiche (docs section 7, « Les
   reconstitutions ») : Soundiata en `"personnage"` (de dos ou en silhouette), sources de la fiche = celles de
   l'épisode (Niane, épopée orale), au plus 25 % de la durée.
5. L'ouverture (Niagassola, le Sosso-Bala) reste telle quelle : elle montre ce que dit la voix.
