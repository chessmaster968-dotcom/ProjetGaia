# Moteur indépendant de choix des factions

Pondération validée : géographie 25, économie 20, objectifs 20, recherche 15, concurrence 10, flotte et alliances 10.

F1 : reconnaissance des phases de sélection, liste des candidats. F2 partiel : sites natals libres et densité brute à distance 2. Aucun score global ni enchère à ce stade. Cas de référence : export 16, draft 17/2/14, trois joueurs, extension active. À compléter : coûts de terraformation propres aux factions, placements spéciaux et légalité, puis F3–F10. Tests : `node --test evaluation-factions.test.mjs`. Ne pas fusionner avant validation. Le moteur tactique n'est pas modifié.

## Périmètre réduit validé par Christian
Un bouton, un tableau, six notes justifiées et un classement pondéré. Pas de simulation, d'arbre, de projection sur six manches ni d'enchères. Première interface multicritère ajoutée ; profils qualitatifs provisoires pour 2, 14, 17. Notes partielles, pas de classement si données manquantes. Restent notamment les coûts spéciaux Moweyds, les profils des autres factions, l'exploitation des technologies et artefacts réels et la validation du barème. Tests de structure ajoutés ; exécution CI à vérifier.

## Ajustement validé : enchère indicative
Ajout d’une seule ligne au tableau, pour la faction première en phase de draft. Barème heuristique non calibré : 5 PV par point de note d’écart sur la deuxième faction, arrondi inférieur, plafond volontaire 8 PV (pas une règle BGA). Aucun supplément en cas d’égalité ; aucune recommandation si comparaison incomplète. Aucun calcul des enchères adverses. Export 16 : 3 PV pour les Itars selon les notes témoins. Tests ciblés ajoutés ; vérifier CI avant déploiement.

## Comparatif de départs et préparation des enchères

Les phases de choix, d’ajout et de bannissement filtrent les couleurs réservées
dans le lot, les couleurs des joueurs déjà attribués et les factions bannies
selon le client BGA. En phase d’enchères, un lot complet et des données
comparables permettent de saisir un plafond personnel par faction. L’écart
entre notes reste exprimé sur 10. Le test de sensibilité répartit les poids
à ±5 points de pourcentage avec un total de 100.

La géographie prend en compte les ensembles de départ complets et le nombre de
mines ordinaires payables sous les hypothèses indiquées. La carte montre la
première cible et son repli comme deux achats indépendants. Les budgets
utilisent les crédits et minerais imprimés, avec des scénarios à zéro ou
un QIC selon la faction. Les placements restent conditionnels aux sites libres
de l’export. L’ordre de placement, les revenus, les boosters et les conversions
restent hors de cette comparaison. Un coût de terraformation inconnu laisse
les placements localisables et interrompt le calcul des mines concernées.

Sources pour les placements et paiements. Livret de base p. 7, 11 et 19,
La Flotte perdue p. 8, 11 et 13, et tableaux des réserves et filtres du
[client BGA 260921-2211](https://x.boardgamearena.net/data/themereleases/current/games/gaiaproject/260921-2211/modules/gpj-factions.js).

Vérifications locales sur la projection publique de l’export 16 et sur des cas
synthétiques. Node valide les phases, les données manquantes, les plafonds,
les coûts directs et la distinction entre cible et repli. Chromium vérifie
l’entrée commune, la carte illustrée et le retour à l’analyse du coup 61.
Les 18 factions avant attribution restent un comparatif indicatif sur 10.

## Affichage de la note pondérée

La note sur 10 figure en tête du tableau. Si un critère manque, la ligne
affiche une note provisoire calculée avec les seuls poids renseignés et
indique la couverture. Le classement, les poids et les garde-fous sur les
enchères restent inchangés. Le test d'import vérifie les notes complètes et
le cas où les technologies manquent (85 % des poids renseignés).

## Technologies avancées à action

Valider les identifiants BGA 10 à 12 déjà pris en charge dans
`objectifs.py` : une de ces tuiles dans un lot complet ne doit pas faire
disparaître le critère Recherche. Les identifiants inconnus restent
refusés. Le test public utilise le témoin synthétique et couvre les trois
identifiants ainsi qu’un identifiant invalide. Barèmes inchangés.
