# Chantier performance

## Objectifs
- Génération < 3 s, notation < 10 s, anticipation < 30 s, analyse approfondie < 120 s : cibles, pas mesures.
- Préserver les règles et distinguer recherche exhaustive, échantillonnage et interruption.
- Aucun export privé dans le dépôt public.

## Cas de référence
- Dépôt privé ProjetGaia-positions : 2026-12-04, coup 174 (stress, manche 5).
- Coup 107 (régression de la valeur des jetons).
- Positions historiques : varier factions, manche, densité d'alliances, ressources.

## Suivi
| Chantier | État | Preuve |
|---|---|---|
| Benchmark par phase et cProfile | Code ajouté | benchmark_performance.py |
| Paiement direct sans BFS | Code ajouté | conversions.py ; équivalence à tester |
| Mesure comparative sur 174 | À exécuter | aucune mesure encore |
| Cache géométrique | Existant, à mesurer | routes_alliances |
| Transpositions exactes | À approfondir | vérifier les clés et l'historique |
| Dominance des paiements | À démontrer | ne pas confondre stock et bols |
| Évaluation incrémentale | À concevoir | tests d'équivalence |
| Recherche progressive | À concevoir | restaurer progressivement les analyses omises |
| CI sur positions privées | Bloquée sans accès dédié | ne jamais publier le jeton ni les exports |
| Parallélisation / WASM | Après profilage | mesurer avant migration |

## Protocole
Sur une copie locale du moteur et un export privé :
`python benchmark_performance.py CHEMIN_EXPORT.json --mode rapide --profil --sortie mesures.json`.
Utiliser un délai externe (p. ex. timeout 180s sous Linux) : le budget interne est coopératif et ne borne pas une branche bloquée. Comparer à une référence Git sur la même machine, au moins trois répétitions, et vérifier la couverture des coups et les tests de règles. Ne pas considérer une analyse tronquée comme équivalente à une analyse exhaustive. Ne publier que les mesures agrégées anonymes. Avant fusion, vérifier les modifications concurrentes du chantier règles.
