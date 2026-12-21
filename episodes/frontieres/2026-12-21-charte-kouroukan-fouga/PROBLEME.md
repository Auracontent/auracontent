# Problème : voix Gemini inutilisable (21/12/2026)

Le plan (`plan.json`) est complet : faits sourcés, 6 archives libres (Commons, Cleveland Museum of Art), lint passé.
L'étape `voice` a été lancée 3 fois, avec des consignes de style différentes (longues, courtes, aucune) :
chaque prise de Gemini (`gemini-3.8-flash-tts`, Orus) **lit à voix haute ses propres consignes** (« Read the French
transcript below exactly as written… », notes du réalisateur) pendant 33 à 83 s avant le texte, ce que j'ai vérifié
en transcrivant la prise brute avec faster-whisper. Durées obtenues : 126 s, 124 s, 102 s pour un Short de 40 s au plus.
Le contrôle automatique ne l'a pas vu : WhisperX n'est pas utilisable sur ce runner (`ctranslate2` puis `pyannote`
absents), l'alignement mot à mot est donc faux. Le dossier `voice/` a été supprimé pour ne rien rendre avec une voix
fautive ; le plan n'est pas à changer.

À faire : relancer `voice` sur un runner où WhisperX fonctionne (ou quand le modèle Gemini ne lit plus ses consignes,
éventuellement en mode `plain`), puis `stills`, lire la planche, et seulement alors cocher la ligne
« Kouroukan Fouga » de `episodes/frontieres/sujets.md` (pas cochée : l'épisode n'est pas terminé).
Rappel d'angle : la charte est datée de 1236 par la tradition, mise par écrit à Kankan en mars 1998 (UNESCO 2009 :
tradition orale du début du XIIIe siècle ; Simonis : invention de 1998).
