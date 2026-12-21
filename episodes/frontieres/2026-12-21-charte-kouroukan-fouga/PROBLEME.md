# Voix impossible le 21/12/2026 : fetch fait, voice échoue (Gemini et Chatterbox)

Plan complet (faits sourcés, archives libres, inspiration et rareté notées), `fetch` réussi (5 archives). `stills` NON lancé :
la planche demande la voix complète. « Kouroukan Fouga » reste non coché dans `sujets.md`.

`voice` lancé une seule fois :
- Gemini : `gemini-3.8-flash-tts` lit 2,4 à 2,5 s de paroles après la fin du texte (3 essais, « la prise ne suit pas le
  texte ») ; le quota journalier de ce modèle a ensuite été atteint ; `gemini-3.1-flash-tts-preview` répond
  `finishReason=SAFETY` (sans audio).
- Chatterbox (secours) : 5 phrases sur 9 sans prise propre après 3 tours (phrases 0, 3, 4, 6, 8 : son parasite après le
  dernier mot, mot inaudible, babillage sur la dernière phrase). Détail dans `voice/moteur.json`.

Les seuils de contrôle n'ont pas été modifiés. À faire : relancer `voice` quand le quota Gemini est remis à zéro ; si
Gemini lit encore au-delà du texte, vérifier le texte envoyé (la dernière phrase en particulier), puis `stills`, lire la
planche, cocher la ligne dans `sujets.md` et supprimer ce fichier. Ne change pas les phrases sans relancer la voix.
