# Contrat d'architecture — Projet Gaia

Référence immuable de la refonte livrée : [9982a4c](https://github.com/chessmaster968-dotcom/ProjetGaia/commit/9982a4c57504b049d79bc240fb3f774593aa18ed). Ce SHA est un point de retour et non une preuve de conformité exhaustive. La référence de chaque changement est en outre son parent main contemporain.

## Responsabilités
- analyse.py : génération des actions et projections légales ; factions.py, conversions.py, puissance.py, objectifs.py, boosters.py : règles et primitives du domaine.
- sequences.py : transitions et orchestration historique de l'anticipation ; report.py : changement de manche ; actions.py : contrat des actions.
- evaluation.py : politique de valeur et coefficients stratégiques ; notation.py : orchestration de la notation ; plans.py : exploration et comparaison des plans.
- bga.py, index.html, lecteur.js : import et présentation. L'interface ne doit pas devenir une seconde source de règles ou de notation.

Les dépendances historiques ne sont pas toutes idéales : ne pas les étendre vers les couches supérieures. Ne pas introduire de dépendance de la génération ou des primitives de règles vers evaluation, notation, sequences, plans ou report. evaluation ne doit pas dépendre de l'orchestration de recherche ou de l'interface.

## Politique de changement
1. Un lot isolé par branche et PR, main contemporain vérifié avant fusion. Pas de push direct ni de fusion concurrente non contrôlée.
2. Distinguer correction réglementaire, refactorisation à comportement constant, changement stratégique et optimisation. Ne pas mélanger ces catégories. Les coefficients, budgets, largeurs, politiques par défaut et variantes légales ne changent pas implicitement.
3. Toute règle nouvelle : référence officielle précise, reproduction, oracle positif/négatif, immutabilité, tests exécutés et référentiel/journal mis à jour. Mutualiser la règle entre génération et rejeu quand possible ; aucune duplication nouvelle sans justification.
4. Refactorisation : comparaison exacte des actions, effets, transitions, scores, ordre et plans sur les témoins publics et les cas concernés. Correction réglementaire : expliquer les différences attendues, conserver les autres. Changement stratégique : décision explicite et comparaison appariée.
5. Mesurer les performances à charge identique, caches et horloge explicités, trois répétitions alternées au minimum sur les cas coûteux. Ne pas réduire la couverture pour gagner du temps. Le défaut historique de 12 s reste ouvert ; ne pas le masquer.
6. Tests privés dans le dépôt privé, sans export ni artifact public. Une CI inaccessible n'est pas une validation. Vérifier les tests navigateur si l'interface ou le moteur est modifié.
7. Avant fusion, vérifier les résultats sur le SHA candidat, le diff final et le parent main ; après fusion, vérifier publication et régressions. Aucun contournement du garde-fou, aucune suppression de test pour obtenir du vert.

## Contrôles
Le workflow Architecture vérifie les dépendances statiques des modules principaux, l'absence de nouvelles dépendances internes de ces modules par rapport au parent, la croissance des fonctions, la compilation et les scripts publics ciblés. Il ne prouve ni l'absence de duplication sémantique ni l'équivalence stratégique. Les exceptions et changements de seuils exigent une PR d'architecture explicitement justifiée. Une protection de branche GitHub est nécessaire pour rendre le contrôle obligatoire côté serveur.
