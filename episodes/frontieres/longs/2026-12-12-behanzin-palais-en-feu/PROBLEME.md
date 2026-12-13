# À faire : ajouter des films d'archives libres

L'épisode est fini et validé : la voix, les images et le montage sont bons. Il manque seulement des plans filmés.
Les films d'archives libres de Commons sont désormais possibles (`"type": "film"`, docs/frontieres.md section 7).

1. Chercher des films libres :
   `uv run python -m auracontent.channels.frontieres.sources "<mot clé>" --films`.
   Essayer Dahomey, Abomey, Béhanzin, Porto-Novo, Ouidah, Cotonou, Martinique, Blida, Afrique occidentale française,
   « Exposition coloniale 1931 », et les mêmes mots en anglais. Ne garder que les ✅.
2. Placer 3 à 8 plans filmés aux moments forts, chacun entre 2 et 12 s, sans dépasser 30 % de la vidéo. Le passage est
   choisi sur la page Commons : net, sans logo, sans carton de titre. Il doit montrer le lieu et l'époque dont parle
   la phrase ; sinon, une étiquette dit ce qu'on voit (ex. « FILM DE 1931 · PORTO-NOVO »).
   Un film tourné après 1894 ne montre jamais la guerre de 1892 comme si on y était.
3. **Ne pas toucher aux phrases (`"lines"`)** : la voix est en cache et ne doit pas être relue. On ne change que
   `"films"` et les plans (`"shots"`), en remplaçant certains plans d'images par des plans filmés.
4. Lancer `fetch`, puis `stills`, et contrôler la planche (section 10, plans filmés compris).
5. Si aucun film libre et de qualité ne convient, n'en mets pas : un film hors sujet est pire que rien. Note-le dans
   `plan.json` (`"notes_films": "aucun film libre trouvé pour …"`) et termine quand même.

Ensuite, supprime ce fichier et commite.
