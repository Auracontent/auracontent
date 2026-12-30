# Problème : quota Gemini TTS épuisé (30/12/2026)

`plan.json` est complet et `check` le valide (105 phrases, ~1 066 mots, 57 scènes, 3 preuves/citations, 15 objets, 7 repères ; faits sourcés
Banque de France et Service-Public). La voix n'a pas pu être refaite : HTTP 429, « Quota journalier atteint » sur gemini-2.5-flash-preview-tts
et gemini-2.5-pro-preview-tts.

Historique : une première version du plan (91 phrases, 909 mots) a été lue avec succès (297 s, soit moins de 5 min, sous les 6 à 11 min
de la section 10). Je l'ai donc rallongée (le même découvert avec 1, 3 et 10 paiements, une question à poser à la banque, l'extrait
Service-Public sur les 3 mois), ce qui a changé le texte et demandé une nouvelle voix, bloquée par le quota. J'ai supprimé le `timing.json`
et la planche périmés : ils ne correspondaient plus au plan.

À faire quand le quota est revenu : `cli <dossier> voice`, puis `stills`, lecture de `stills.jpg` (la planche de la 1re version était propre :
textes lisibles, rouge qui suit le propos), puis supprimer ce fichier. Ne pas publier avant : jamais de vidéo au rabais.
Génération du plan : sujet « le vrai prix d'un découvert », fil rouge = 200 € de découvert pendant 10 jours, 0,99 € d'agios contre 3 x 8 € de commissions.
