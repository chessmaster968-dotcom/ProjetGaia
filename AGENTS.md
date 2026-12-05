# Consignes obligatoires pour les agents

Lire ARCHITECTURE.md, rules_coverage.json et JOURNAL_REPRISE.md avant toute modification. Appliquer le contrat d'architecture à chaque lot, y compris les tâches autonomes.

- Créer une branche candidate depuis main ; ne jamais pousser directement sur main.
- Ne pas modifier les coefficients, politiques par défaut, budgets ni couverture dans un lot réglementaire. Ne pas dupliquer une règle entre génération et rejeu : préférer une primitive commune.
- Ajouter des tests ciblés avec preuve avant/après, préserver les tests existants, exécuter les contrôles d'architecture et de non-régression pertinents. Comparer les classements et effets aux témoins contemporains ; documenter les écarts attendus.
- Ne jamais fusionner tant que le contrôle Architecture sur le SHA candidat ou les preuves indispensables manquent. Relire main et vérifier le SHA exact avant fusion. Ne pas contourner les contrôles en modifiant leur configuration.
- Ne publier aucun export privé. Documenter les limites et les tests non exécutés. Vérifier la publication après fusion.
- Si une nouvelle dépendance ou une hausse de complexité est nécessaire, isoler et justifier le changement d'architecture ; demander une décision avant de relâcher un garde-fou.
