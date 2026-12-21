# Voix à relancer (21/12/2026)

Le plan (`plan.json`) est complet : faits sourcés, archives libres, inspiration et rareté notées. Ne change pas les phrases.

2e essai du 21/12 : Gemini ne lit plus ses consignes. Ses 3 prises ont été refusées pour « 2,4 s de paroles après le
texte », très probablement à tort : l'alignement ne lisait pas les nombres en chiffres (1236, 1998) et tassait la dernière
phrase. Même cause pour une partie des refus de Chatterbox. Corrigé dans le moteur (`align.spell_numbers`, `edge_problems`).

À faire, quand le quota Gemini du jour est remis à zéro (vers 9 h) : `fetch`, `voice` (une seule fois), vérifier que la
durée est d'environ 45 à 60 s et que rien n'est dit en trop, puis `stills`, lire la planche, et seulement alors cocher
« Kouroukan Fouga » dans `episodes/frontieres/sujets.md` et supprimer ce fichier.
Rappel d'angle : la charte est datée de 1236 par la tradition, mise par écrit à Kankan en mars 1998 (UNESCO 2009 :
tradition orale du début du XIIIe siècle ; Simonis : invention de 1998).
