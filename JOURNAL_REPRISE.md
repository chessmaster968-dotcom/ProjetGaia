# Journal de reprise – chantier V32/V34

## 3 décembre 2026 – lot 1 : sécurité de la réduction des variantes

Base inspectée : 846da3bee24d45f11d3cf8c1b62bad2607d357ce. Les commits récents V31–V33 et import BGA ont été lus ; les changements d'import BGA sont laissés intacts.

**Constat** : le regroupement V31 identifiait les alliances par bâtiments et nombre de satellites. Or deux tracés de même prix peuvent occuper des cases différentes et donner deux états cartographiques distincts (notamment pour une liaison future, la Planète perdue ou le réseau Ivits). Les deux recherches bornées de sequences.py utilisaient par ailleurs une clé partielle qui omettait par exemple le booster de passage, les coûts, les gains et les choix immédiats.

**Correctif** :
- analyse.py : clé canonique des bâtiments ET des satellites ; seules les permutations exactes disparaissent. Aucune nouvelle élimination pour domination.
- sequences.py : même clé stricte de l'effet projeté complet dans les deux sélections, sans changer l'identifiant public actions.identifiant ni les règles des factions.
- Tests mis à jour dans verifier_alliances.py ; nouveaux cas dans verifier_strategie.py.
- Vue complète et limites historiques du générateur inchangées. Ce correctif restaure des candidats auparavant perdus ; il peut donc augmenter le temps de calcul. Il ne prétend pas rendre la génération exhaustive.

**Mesures effectivement exécutées** : Python 3.13 local, fonctions copiées du dépôt et correctifs isolés ; pas d'exécution de l'arbre complet.
- Cas synthétique ciblé : 12 870 tracés de 15 satellites ; ancien regroupement 1, nouveau 12 870. Les permutations exactes restent dédoublonnées.
- Export BGA réel `ProjetGaia-positions/2026-11-29/coup-72.json` : géométrie du joueur actif Taklons, puissance de bâtiments 7, budget fixé à 8 satellites pour isoler le générateur. 3 tracés générés, 1 retenu avant, 3 après. Recherche géométrique locale ~0,04 s, aucune coupe à 8. Avec budgets d'essai 10 et 15 : 3 tracés trouvés, coupe signalée à partir de la profondeur 4, ~0,33 et ~1,64 s ; ce ne sont pas des chronométrages du classement.
- Signature stricte : ordre des dictionnaires neutralisé, 14 différences de champs conservées dans le test isolé.
- Le dépôt positions a 13 fichiers JSON accessibles ; lecture de leurs métadonnées et cartes effectuée, pas de rejeu intégral.

**Limites** : clone Git impossible depuis l'environnement local (résolution DNS GitHub indisponible). Le connecteur GitHub permet de lire et publier les sources. Les tests intégrés, le rejeu de paiements, le classement sur exports complets, la validation navigateur complète, la couverture 18 factions et les mesures de temps de simulation restent à réaliser. R-219/R-220 non clos. Aucune réussite de test intégré revendiquée.

**Reprise prioritaire** : chercher un moyen d'exécuter l'arbre complet, puis vérifier les tests V29–V34 (R-114, R-218, R-219, R-220 notamment). Distinguer identité stricte (effet/état) et signature de décision pour la présentation, transmettre une signature structurée du moteur vers l'interface, conserver les variantes et comparer la géographie. Mesurer la hausse éventuelle des simulations due à la restauration des tracés ; optimiser via réutilisation d'états réellement identiques, sans éliminer de cartes distinctes. Vérifier les filtres par case et les rangs, et les paiements distincts. 
