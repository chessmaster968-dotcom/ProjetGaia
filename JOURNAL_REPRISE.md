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

## 3 décembre 2026 – lot 2 (V35) : signature structurée et rattachement des plans

Base : 79d3c7e64ae25852c12d98d7cc92435a98af84b6. Les commits récents et le référentiel ont été relus. Correctif de présentation exclusivement : la signature d'affichage est calculée dans actions.py, transmise dès les coups disponibles par lecteur.js. Les variantes de technologie d'une même opération et d'une même cible, les choix de booster et les récompenses d'un même tracé sont regroupés. Deux tracés différents, même s'ils coûtent la même chose, restent deux décisions visibles. Sans métadonnées, aucun regroupement par texte. Toutes les cases impliquées, y compris satellites, participent au filtre cartographique ; le repère de la carte reste une case principale. La vue complète reste disponible. Les plans sont mis à jour par la clé exacte (groupe, libellé) du générateur : un identifiant public partagé ne peut plus écraser une autre ligne. Aucun changement de règles de faction, de paiement, de notation ou de recherche bornée.

Contrôles exécutés : 11 contrôles Python isolés sur la fonction copiée ; compilation syntaxique JavaScript des scripts complets modifiés et 6 assertions isolées en V8 sur les fonctions réelles du HTML, dont deux scores distincts pour deux lignes partageant un identifiant. Cas synthétique : 3 variantes, 2 décisions (deux récompenses du même tracé, un autre tracé) ; filtre sur un satellite propre à un tracé : une variante. Ce n'est pas un test de l'application complète. Le clone local échoue encore (DNS). Pas de mesure du classement réel, pas de test Chromium/Pyodide intégré, pas de validation exhaustive des 18 factions. R-220 reste à vérifier.

Reprise : rejouer les exports réels et tests intégrés ; comparer les paiements et transitions, examiner les autres usages d'identifiant public dans plans.py (notamment les suites prolongées), puis mesurer les coûts avant/après. Ne pas réduire des variantes distinctes pour atteindre un objectif de performance.


## 3 décembre 2026 – lot 3 (V36) : rendre les régressions exécutables

Base relue : 47fcd12634ad2fa87a58d0db0bca9878682f5edc (V35), historique V31–V35, référentiel 220 entrées. Le clone local reste impossible (DNS), mais le dépôt public et les 13 exports réels sont accessibles via le connecteur. GitHub Actions accepte désormais le banc ajouté : commits 656672c puis cef6847, exécution [47197169514](https://github.com/chessmaster968-dotcom/ProjetGaia/actions/runs/47197169514) observée en file d'attente. La première exécution 47197039270 précédait l'ajout des scripts et n'est pas le banc complet.

- `verifier_couverture.py` accepte les références de tests multiples séparées par un point-virgule (R-219 et R-220). Contrôle structurel indépendant en JavaScript sur les 220 entrées et le listing GitHub : zéro référence manquante, zéro doublon, zéro erreur de métadonnées. Le script Python lui-même n'a pas encore été exécuté.
- `mesurer_regressions.py` : même environnement pour V33 (5a95ded) et courant ; 13 exports du dépôt positions figé à a2b6b21 ; génération, nombre de coups, alliances, identifiants distincts ; classement complet sur les exports 72 et 160. Délais explicites, échecs non masqués. Sortie agrégée, pas de dump des joueurs.
- `verifier_navigateur.py` : import réel de l'export 72 dans Chromium avec Pyodide, attente du classement terminé, comparaison synthèse/vue exhaustive, contrôle des erreurs JavaScript. Le test ne valide pas l'extension d'import automatique BGA ni l'ensemble des interactions cartographiques.
- CI lance les tests Python existants et Node, en signalant chaque échec/délai, en parallèle des mesures et du navigateur. Les nouvelles fonctions de test sont publiées, pas encore validées en exécution intégrée. Aucun changement de règles, de paiement, de note ni de sélection en production.

**Constat statique à traiter après les premières mesures** : plans.py utilise encore l'identifiant public pour dédupliquer les suites prolongées (vus), rassembler les suites comparées (par_coup) et exclure les alternatives adverses ; il peut donc confondre des effets distincts. La clé de cache de comparer_paiements ne contient pas explicitement le caractère terminal ni le détail de la première transition alors que suites_comparees rapporte son paiement. Vérifier par cas ciblés avant tout changement ; ne pas assimiler deux états cartographiques distincts. Évaluer aussi la fidélité de la vue exhaustive aux variantes non classées (celles sans plan sont actuellement hors tableau). Aucun gain de performance mesuré dans ce lot.

**Reprise prioritaire** : lire les jobs et logs de 47197169514 (ou l'exécution ultérieure du référentiel) ; corriger les échecs effectifs, distinguer échec métier, délai et infrastructure. Comparer les résultats avant/après, puis traiter les collisions de plans et la conservation des paiements. R-219/R-220 restent ouverts. 

**Retour CI immédiat** : les deux dépôts ont été clonés avec succès par GitHub Actions et les jobs moteur/mesures sont en cours. Le job navigateur 144578385507 a échoué avant le test : Playwright 1.51 ne supporte pas Ubuntu 26.04 (`ubuntu-latest`). Le runner navigateur est désormais fixé à Ubuntu 24.04. Aucun résultat navigateur revendiqué ; relire la nouvelle exécution.
