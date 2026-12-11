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
| Validation des offres composites | Réutilisation sur un état actif identique | rejeux appariés et invalidation sur changement d’état |
| Recherche progressive | Activée dans le candidat navigateur | décisions distinctes d’abord, paiements supplémentaires entre les vagues |
| CI sur positions privées | Bloquée sans accès dédié | ne jamais publier le jeton ni les exports |
| Parallélisation / WASM | Après profilage | mesurer avant migration |

## Protocole
Sur une copie locale du moteur et un export privé :
`python benchmark_performance.py CHEMIN_EXPORT.json --mode rapide --profil --sortie mesures.json`.
Utiliser un délai externe (p. ex. timeout 180s sous Linux) : le budget interne est coopératif et ne borne pas une branche bloquée. Comparer à une référence Git sur la même machine, au moins trois répétitions, et vérifier la couverture des coups et les tests de règles. Ne pas considérer une analyse tronquée comme équivalente à une analyse exhaustive. Ne publier que les mesures agrégées anonymes. Avant fusion, vérifier les modifications concurrentes du chantier règles.

## Recherche progressive sur le coup 212

Lancer `benchmark_performance.py` avec `--progressif` pour utiliser le parcours du navigateur. Les deux modes conservent les 226 variantes légales du témoin. La sélection rapide examine jusqu’à dix décisions. En mode complet, les représentants des décisions distinctes passent en premier. Après une vague de dix candidats, jusqu’à trois paiements supplémentaires sont testés sur les plans en tête. L’anticipation garde son budget de 75 s, avec une coupure navigateur à 120 s. Une opération Python indivisible peut dépasser l’échéance interne.

Rejeu local dans Chromium sur la même machine avec le témoin `219a78f` et des contextes neufs. Les temps partent de l’import et incluent la génération et la notation.

| Mode | Premier plan | Fin du calcul | Plans classés |
|---|---:|---:|---:|
| Sélection rapide | 6,79 → 5,82 s | 33,87 → 35,75 s | 10 → 10 |
| Toutes les actions générées | 31,04 → 8,61 s | 85,60 → 81,80 s | 4 → 47 |

Trois paires alternées sous CPython à budget nominal de 12 s, après la notation et avec le cache dans les deux variantes. En mode complet, la médiane du premier plan passe de 3,227 à 0,814 s et la médiane des plans classés de 5 à 16. Ce test isole l’ordonnancement avec un budget court. Il n’établit pas l’exhaustivité du classement.

L’arrêt manuel dans Chromium conserve les plans et leurs guides. Le test de la Planète perdue a rejoué une suite légale en 5,31 s dans Chromium et 4,63 s dans le témoin Python, tous deux sous le budget de 12 s.

## Départage progressif à la demande
Le classement tactique est conservé. Dans son top 10 non filtré, l’utilisateur
peut comparer deux coups déjà classés avec leur paiement retenu. Un worker
distinct démarre seulement au clic. Le budget de calcul est de 30 s après
chargement. Un résultat n’est publié que si les deux lignes atteignent la même
profondeur. Dès le palier à deux actions terminé, les deux lignes sont affichées
et prolongées sans recalcul. En cas d’arrêt, délai ou absence de suite à trois
actions, le palier complet à deux est conservé s’il existe.
Chaque ouverture est rejouée avec deux continuations et une réponse estimée
par rival actif à chaque tour intermédiaire. Pas de franchissement de manche :
le passage comme premier coup n’est pas proposé. La note compare les deux
fins simulées, pas le score initial, et ne prétend pas couvrir les autres réponses.
`python verifier_departage.py` vérifie le témoin public, les deux horizons complets,
les paiements, l’ordre des entrées, les coupures avant et après le premier
palier, et la conservation du classement. Aucun budget du classement normal
n’est modifié.
