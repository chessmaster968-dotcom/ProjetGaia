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
