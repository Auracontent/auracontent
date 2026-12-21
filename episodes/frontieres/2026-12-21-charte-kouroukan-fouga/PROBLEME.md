# Voix à relancer : la cause est corrigée dans le moteur (21/12/2026)

Le plan (`plan.json`) est complet : faits sourcés, 6 archives libres (Commons, Cleveland Museum of Art), lint passé.
Ne change pas les phrases.

Cause : `gemini-3.8-flash-tts` lit son champ texte mot pour mot, et le moteur y mettait aussi les consignes de jeu
(prises de 102 à 126 s). Les consignes partent maintenant à part (`speechMetadata.style`), et une prise trop longue
pour son texte est refusée. WhisperX n'était pas en cause : `ctranslate2` et `pyannote` ne servent qu'à la
transcription et à la séparation des voix, pas à l'alignement.

À faire : `fetch`, `voice` (une seule fois), vérifier que la durée est d'environ 40 s, puis `stills`, lire la planche,
et seulement alors cocher « Kouroukan Fouga » dans `episodes/frontieres/sujets.md` et supprimer ce fichier.
Rappel d'angle : la charte est datée de 1236 par la tradition, mise par écrit à Kankan en mars 1998 (UNESCO 2009 :
tradition orale du début du XIIIe siècle ; Simonis : invention de 1998).
