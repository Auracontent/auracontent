# PROBLEME : voix Gemini indisponible (quota journalier atteint)

Épisode ESSAI (futur format histoire de l'Afrique, non publié) : trésors royaux d'Abomey.

## État
- Faits vérifiés et sourcés (voir `sources` dans plan.json), 6 archives Commons téléchargées et regardées (`fetch` OK).
- `plan.json` est complet (voix, plans, habillage, musique, légende) mais la planche `stills.jpg` n'a PAS été faite.

## Blocage
1. 1re voix (119 mots, 48,6 s) : refusée par le contrôle `[longueur]` (max 115 mots, 30 à 40 s).
2. J'ai coupé le texte (lignes 1, 3, 4 de `lines`) et relancé `voice` : Gemini répond
   « Quota journalier atteint » sur gemini-2.5-flash-preview-tts ET gemini-2.5-pro-preview-tts.
   `voice/timing.json` et `voice/voice.wav` correspondent donc à l'ANCIEN texte : ils ne sont pas à jour.

## Pour reprendre (quota rétabli)
1. `uv run python -m auracontent.channels.mystery.cli <dossier> voice` (une seule fois ; le texte de plan.json est le bon).
2. `... stills`, lire stills.jpg, corriger le plan (cadrages à juger sur la planche), relancer jusqu'à planche propre.
3. Ne PAS lancer render/upload avant la planche propre.

Je ne publie pas de short au rabais (CLAUDE.md).

## Reprise du 2026-12-12
`voice` relancé une fois : toujours HTTP 429 « quota journalier atteint » sur flash et pro TTS. Rien n'a changé ;
`stills` non lancé (voice/timing.json périmé). À reprendre quand le quota Gemini est rétabli.
