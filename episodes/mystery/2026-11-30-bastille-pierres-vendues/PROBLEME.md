# Problème : voix Gemini indisponible

Affaire : « La Bastille vendue en souvenirs » (Palloy, pierres de la Bastille, pont de la Concorde).
Faits vérifiés (Wikipédia FR : Palloy, Prise de la Bastille, Pont de la Concorde ; Wikipédia EN : Palloy) ; plan.json complet ; 9 archives Commons téléchargées (`fetch` OK).

- 1er essai `voice` : Gemini a répondu mais le découpage aux silences a échoué deux fois
  (« la voix Gemini ne se découpe pas en phrases »). Piste : la phrase très courte « Sauf que… » ; envisager de la fusionner
  avec la suivante (« Sauf que… la plupart des pierres prennent une autre route. ») ou de lui donner un `pause` plus long.
- 2e essai : quota journalier atteint sur gemini-2.5-flash-preview-tts et gemini-2.5-pro-preview-tts (429).

Reste à faire : `voice` (quand le quota est revenu), `stills`, contrôle de `stills.jpg` (section 9), puis render/upload.
Pas de voix de secours : le short n'est pas publié au rabais.
