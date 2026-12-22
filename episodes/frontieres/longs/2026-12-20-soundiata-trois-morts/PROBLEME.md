# La planche refuse le plan (voix complète, montage en attente)

```
plan.json ne respecte pas les règles de la chaîne (docs/frontieres.md) :
   ❌ [ouverture] 1er plan de 3.6 s (minimum 4 s) : le sujet de la 1re phrase reste à l'écran le temps qu'on le voie
Corrige plan.json et relance stills (exception justifiée : "lint_ok": {"<règle>": "raison"}).
▶ stills
```

Corrige plan.json sans toucher aux phrases (la voix est lue), relance stills jusqu'à une planche propre, supprime ce fichier.
