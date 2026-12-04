# Journal de refonte A — politique d'évaluation

## Cadre
- Référence historique immuable : `e6c77d5ba280d909143071d22da6d6f15a6ba371` (main au début de la reprise du 04/12/2026).
- Développement isolé : `refonte-evaluation`. Aucun changement de production ni modification de coefficients dans ce chantier de refactorisation.
- La comparaison avec la référence historique est une preuve d'équivalence, pas une preuve de conformité aux règles ni d'optimalité stratégique.
- Ne pas rendre publics les exports privés, leurs états complets ou les secrets. Les seules positions utilisées par la nouvelle CI sont les deux témoins déjà présents dans le dépôt principal.

## 04/12/2026 — lot A1 et infrastructure
- Commits initiaux : `f550e57`, `90be0ad`, `9208ce8` : poids des objectifs, points du coup, estimation du filtre, composition de la note et différence d'états déplacés dans evaluation.py à calcul constant.
- `81ca1bd`, `880324d` : capture structurée et comparaison de deux worktrees isolés.
- `dd8e5d0`, `1bb5e62` : lecture de phase BGA, capture optionnelle de deux plans complets ordinaires, temps mesuré, diagnostics détaillés réservés aux témoins publics.
- `337956a` : nouveau workflow .github/workflows/refonte-evaluation.yml, indépendant de ProjetGaia-positions.
- Premier run [47388149477](https://github.com/chessmaster968-dotcom/ProjetGaia/actions/runs/47388149477) : 5 scripts ciblés réussis sur les deux versions ; captures échouées sur la sérialisation des dataclasses Bols. Il ne valide pas l'équivalence.
- `8db8975` : sérialisation canonique des dataclasses (type et champs). Second run [47388263842](https://github.com/chessmaster968-dotcom/ProjetGaia/actions/runs/47388263842) : 3 jobs réussis, résultats exécutés :
  - coup61.json : 86 coups, 5 transitions, 2 plans, 0 écart, temps global 0,839 s -> 0,624 s.
  - positions_temoin/briconautes_116.json : 314 coups, 5 transitions, 0 plan (mode rapide), 0 écart, 0,532 s -> 0,495 s.
  - verifier_economie.py, verifier_resilience_puissance.py, verifier_potentiel_flotte.py, verifier_puissance.py, verifier_plans.py : 5/5 scripts réussis avant ET après.
  - Ces temps sont des mesures uniques en CI ; ils ne démontrent pas un gain de performance.
- Le workflow historique reste en échec au checkout des positions privées : [47387588279](https://github.com/chessmaster968-dotcom/ProjetGaia/actions/runs/47387588279). Aucun besoin d'accès supplémentaire pour les tests publics. Git local indisponible (DNS GitHub dans le conteneur) : exécution réalisée dans GitHub Actions.

## 04/12/2026 — lot A2
- `63fadb3`, `5b0a365`, `ea8103c`, `5208924` : centralisation des profils historiques urgence, recherche adverse, anticipation, ouverture, renoncement, initiative et revenu de référence.
- Conservation de l'ordre des opérations flottantes et des coefficients différents selon les profils. Pas de désactivation des modules, pas d'harmonisation numérique prématurée.
- CI intermédiaire [47388509829](https://github.com/chessmaster968-dotcom/ProjetGaia/actions/runs/47388509829) réussie ; contrôle final du lot [47388524140](https://github.com/chessmaster968-dotcom/ProjetGaia/actions/runs/47388524140) à relever.

## Reprise
1. Lire les résultats du dernier run A2 et corriger toute divergence du dispositif de comparaison avant de poursuivre.
2. Étendre le comparateur : mode de notation complet, profils de coûts exacts, cas synthétiques ciblés par manche/faction, anticipation et passage ; distinguer mesures de performance (horloge réelle) et équivalence déterministe. Répéter les mesures sur le même runner.
3. Couvrir les modules report/sequences et le navigateur. Les scripts historiques privés nécessitent toujours un accès distinct ; prévoir une CI publique sur témoins existants.
4. Recenser les fonctions et coefficients restants, puis construire une politique commune de critères sans confondre filtres heuristiques, valeur d'état, gains réglementaires et ajustements stratégiques.
5. Le défaut potentiel KeyError de risque_adverse dans plans.py est connu de la référence : reproduire et traiter par test dédié, dans un correctif séparé du refactoring à comportement constant ; comparer à une nouvelle référence explicitement documentée si nécessaire.
6. Revoir main et conflits à chaque reprise ; ne pas fusionner avant validations conclues.

## 04/12/2026 — validation étendue A1–A3
- A2 : run [47388524140](https://github.com/chessmaster968-dotcom/ProjetGaia/actions/runs/47388524140), 3 jobs réussis. 86 + 314 coups de référence, 10 transitions, 2 plans complets, 0 écart. Mesures uniques 0,877 → 0,803 s et 0,721 → 0,628 s.
- A3 : commits concurrents observés sur la branche `52daab67`, `a669a76e` (delta académie et anticipation) ; contrôles rapides réussis, dont [47388808794](https://github.com/chessmaster968-dotcom/ProjetGaia/actions/runs/47388808794). Lire aussi `bd420e60`, `cd933df6`, `5290a2c8`, `0a7ba93e` (ajustements stratégiques) et vérifier leur CI propre avant toute conclusion sur le HEAD ; ils sont postérieurs au run complet ci-dessous.
- `905a3a46`, `d95adbcc`, `d8b51719`, `5cf1d620` : capture de la notation complète, des recherches chercher/anticiper et de plans ordinaires ; horloges coopératives neutralisées dans le seul processus de capture (plafonds logiques inchangés, délai externe maintenu) ; trois répétitions, alternance de l'ordre base/candidat et médiane des durées. Le workflow public n'est déclenché que par les modifications pertinentes ; annule les runs obsolètes sur sa branche.
- Résultat réellement exécuté [47388966661](https://github.com/chessmaster968-dotcom/ProjetGaia/actions/runs/47388966661), commit `5cf1d620` :
  | Témoin / mode | Coups | Transitions | Plans | Écarts sur 3 répétitions | Médiane référence → candidat |
  |---|---:|---:|---:|---:|---|
  | coup61 rapide | 86 | 5 | 2 | 0 | 0,814 → 0,815 s |
  | coup61 complet (chercher/anticiper inclus) | 86 | 5 | 2 | 0 | 1,453 → 1,456 s |
  | briconautes_116 rapide | 314 | 5 | 2 | 0 | 2,713 → 2,689 s |
- Les 3 jobs d'équivalence réussissent. Ce sont des mesures de charge déterministe sur témoins publics, pas un benchmark navigateur ni une garantie générale de latence.
- 7/8 scripts ciblés réussissent avant **et** après : économie, résilience, flotte, puissance, plans, report, tempo. Le 8e (`verifier_anticipation.py`, ligne 80) échoue sur les deux moteurs, avec `limite=True, sélection=0, coups=0` pour la Planète perdue : référence 15,813 s et candidat 15,679 s. Le job de régressions reste rouge, échec hérité et non résolu. Ne pas supprimer ni masquer ce contrôle. Distinguer à la prochaine reprise le test fonctionnel à horloge neutralisée (avec timeout externe) du respect réel du budget 12 s ; profiler et corriger le goulet d'étranglement dans un lot distinct si possible sans régression de couverture.
- Dernière comparaison main/branche : main toujours à `e6c77d5`, aucun retard ni conflit détecté ; branche 24 commits en avance lors du contrôle, production intacte. Des écritures parallèles sur la branche ont été détectées : toujours relire le HEAD et le SHA du fichier immédiatement avant modification, éviter de refaire les lots déjà livrés.
- Aucun export privé transféré ; pas d'arbitrage utilisateur nécessaire. Suite : relever les runs des commits A3 postérieurs, traiter l'échec hérité du test d'anticipation, étendre les témoins synthétiques et la vérification navigateur, rendre explicites les profils de valeur d'état (six composantes historiques vs huit composantes complètes), puis vérifier les autres divergences de critères avant toute fusion.

## 04/12/2026 — A4, présélection expérimentale et premières mesures A5
- Changements concurrents sur la branche : comparaison des présélections `comparer_preselection.py`, politique dynamique optionnelle (commits `ec04f84`, `c4df626`), comparaison appariée des plans à deux actions (`da545cd`, `779b39b`), passage et horizons distincts (`cb3f4a2`, `f31295b`, `62e733f`). Politique historique conservée par défaut ; la dynamique est un changement stratégique expérimental, pas une refactorisation strictement équivalente par construction.
- Run réellement exécuté [47395018823](https://github.com/chessmaster968-dotcom/ProjetGaia/actions/runs/47395018823), HEAD `23b20d0` : 3 jobs différentiels, contrôles candidat et 2 comparaisons de plans réussis. 21 plans ordinaires et 3 passages comparables, mêmes scores heuristiques, suites et réponses adverses pour les deux politiques. Trois passages supplémentaires non comparables (coup61 : « Revenu ou booster de la prochaine manche inconnu » pour les deux). Ce ne sont ni 27 plans validés ni une preuve de supériorité stratégique. Le score de plan est une estimation, pas des PV acquis. Comparaison ordinaire à premier paiement identique, pas une exploration exhaustive de tous les paiements ou plans.
- Régression d'anticipation toujours en échec sur les deux moteurs : run 47395018823, 13,399 s (référence) et 13,248 s (candidat), limite vraie, sélection 0, aucun coup. Profil instrumenté du même run : 23,419 s ; 133 appels à meilleure_alliance, 132 à chercher_routes ; 23,339 s cumulés dans noter_planete_perdue, 21,873 s dans chercher_routes, 20,838 s dans explorer_compact. Profilage avec surcoût, temps imbriqués non additionnables. Le diagnostic désigne la recherche de réseaux de satellites, pas la notation économique.
- A5, commit `5550768` : dédupliquer les masques de frontière dans un set, calculer le voisinage uniquement des états effectivement retenus et devant être étendus. Même borne, même largeur 2000, même règle de sélection diversifiée, même tri canonique final ; aucun coefficient modifié. Hypothèse d'équivalence à vérifier, pas de gain annoncé.
- `2ff4488`, `5971557` : comparateur dédié de tracés synthétiques (budgets, saturation, obstacles, Ivits, recherche ciblée et générateur pseudo-aléatoire déterministe), référence immédiate avant A5 `23b20d04c98d8624b3146412c6a65cb1909b963a` ; comparaison exacte des routes et de la limite, 3 répétitions à ordre alterné et caches géométriques froids. CI dédiée et exécution de verifier_alliances.py. Tests de cette optimisation **pas encore validés** au moment de ce journal.
- Contrôle main : toujours à `e6c77d5`, aucun retard de branche. Pas de fusion. Aucun export privé ni secret transféré.
- Reprise prioritaire : relever le run du commit `5971557` ; en cas d'écart revenir uniquement sur `5550768`, sinon comparer les temps réels de la planète perdue. Distinguer vérification fonctionnelle sous horloge contrôlée et contrainte réelle de 12 s (ne pas masquer le test rouge). Si le coût reste prohibitif, optimiser couper_frontiere_compacte à sélection identique et comparer les sorties ; envisager seulement ensuite les caches locaux d'évaluations de placements avec clés complètes et tests. Ne pas activer la politique dynamique par défaut sans preuve supplémentaire. Compléter tests de passage sur un témoin dont les revenus futurs sont connus, variantes de paiements et navigateur. 

### A5 — contrôle et retour arrière mesuré
- Commit concurrent `2918c2e` intervenu entre `5550768` et le comparateur : remplacement du tri complet des états secondaires par nlargest et conservation directe du meilleur masque par groupe. Le run [47395523896](https://github.com/chessmaster968-dotcom/ProjetGaia/actions/runs/47395523896) mesure donc les deux optimisations combinées.
- Résultat réellement exécuté : 33 cas synthétiques, 114 tracés, 12 saturations du faisceau, zéro différence exacte (tracés, ordre, limite). Somme des médianes de 3 répétitions : 0,215362 → 0,334899 s (+55,5 %). Test d'anticipation réel : 12,001 s référence contre 20,087 s candidat, tous deux en échec avant sélection. Pas de gain : retour arrière immédiat de notre expérience `5550768` par `75f57ba`, en conservant le changement concurrent `2918c2e` pour l'isoler. Aucune conclusion individuelle sur ce dernier avant mesure.
- Le nouveau job d'alliances échoue également à verifier_alliances.py:136 (station Ivits et suite d'alliance). Les tests de trajets minimaux et ciblés passent avant cet échec. Cause et caractère hérité non établis. Commit `8e36eb5` : même script exécuté avant A5 et après, sans neutraliser l'échec. Ne pas attribuer ce défaut à l'optimisation sans la comparaison.
- Suite immédiate : relever le run du commit `8e36eb5` ; si `2918c2e` isolé régresse aussi, restaurer uniquement cette fonction après coordination/relecture HEAD. Le benchmark et les tests restent conservés. Comparer les échecs Ivits, puis traiter le coût de la planète perdue sans sacrifier les placements. Pas de fusion, pas d'arbitrage indispensable.
