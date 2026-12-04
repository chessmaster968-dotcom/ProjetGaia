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
