# Analyseur Projet Gaia

Sur la page du simulateur, utiliser **Analyser mon export BGA** pour lire le joueur actif, la phase et les coups calculés sur le fichier importé. Le navigateur charge Python (Pyodide) puis analyse le JSON localement. Une phase inconnue affiche un message et ne reprend pas les coups de l’exemple.

En phase de conversions de fin de tour, chaque ligne présente une première conversion et ses réserves résultantes. On peut également terminer le tour. Pour explorer les chaînes de conversions, utiliser l’option `--conversions`.

Ouvrir coups.md pour la liste calculée du coup 61. Le couple (q, r) identifie une case de la carte BGA. Chaque ligne regroupe les préparations qui conduisent à la même action, sur la même cible, par le même mode. Les différentes actions spéciales de mine sont comptées séparément.

Le fichier analyse.py est la source modifiable en Python 3.10 ou supérieur, sans dépendance. Le fichier coup61.json permet de reproduire les calculs.

    python analyse.py coup61.json > coups.md
    python verifier.py

## Couverture de cette version

Le moteur sélectionne la faction avec le champ BGA `raceId`. La commande accepte les exports bruts ; le cas témoin anonymisé reste fourni. Les tests couvrent les dix-huit factions sur des positions construites, et la régression des 86 choix du coup 61. Lancer aussi `python verifier_factions.py`.

| Faction | Calculs spécifiques |
|---|---|
| Terraniens | Conversions de puissance Gaia et retour en bol II lors de leur décision de phase Gaia |
| Lantides | Cohabitation, coût et connaissance de l’institut selon l’extension et le nombre de joueurs |
| Xenos | Placement initial à la demande de BGA, seuil d’alliance de six avec institut, conversion du minerai en jeton III avec extension |
| Gleens | Coût des planètes Gaia, gain de PV, conversion de QIC limitée par l’académie, tuile Alliance de l’institut et action de portée |
| Taklons | Valeur de dépense de la pierre-esprit, charge passive et ordre d’ajout du jeton avec institut |
| Ambas | Échange de l’institut avec une mine |
| Hadsch Hallas | Paiement des conversions en crédits avec institut |
| Ivits | Institut initial, station spatiale comme origine de portée et placement de station |
| Géodens | Gain de connaissances sur un nouveau type après construction de l’institut |
| Bal T’aks | Conversion de gaiaformeur, verrou de navigation avant institut, coût d’exploration et académie |
| Firaks | Rétrogradation du laboratoire, disponibilité du comptoir et progression de recherche |
| Bescods | Action de recherche au plus bas niveau, arbre des améliorations et puissance sur planète natale |
| Nevlas | Conversion d’un jeton III en connaissance, pouvoir de dépense doublé avec institut |
| Itars | Sacrifice vers Gaia et décision de technologie pour quatre jetons Gaia avec institut |
| Tinkéroïdes | Institut initial, plateau de terraformation personnel, choix de période et action de la tuile active |
| Darkaniens | Coût des planètes et prime de premier établissement dans un secteur avec institut |
| Moweyds | Plateau de terraformation personnel, navette initiale lue dans l’export, anneau et valeur de bâtiment |
| Géants de l’espace | Deux étapes sur les planètes standard, action spéciale de construction, technologie lors de la construction de l’institut |

La sortie énumère des choix à un coup, avec un témoin de paiement. L’export fournit déjà les positions initiales, les revenus et les actions utilisées. Les phases d’installation suivent le joueur actif désigné par BGA. Le moteur propose les alliances déjà connectées et recherche les trajets selon les satellites en réserve et les paiements possibles (la recherche s’arrête avant une profondeur dépassant 2 000 configurations). Les Ivits peuvent étendre leur alliance existante et paient les nouveaux satellites en QIC. Les transformations de ressources, les interactions avec les vaisseaux, l’Automa, les revenus futurs et les décisions consécutives ne constituent pas un moteur de partie intégral.

Pour cette position, les structures valent ensemble 6 pour une fédération (1 + 2 + 3), le minimum est 7. Aucun gaiaformeur disponible. Zéro PV pour une nouvelle exploration qui en demande 5. L’action de laboratoire du Crépuscule est occupée et son action de réactivation demande une tuile Alliance déjà acquise. Le booster 5, les plateaux et les technologies personnelles n’ajoutent aucune autre action spéciale active. Le coup de passage prévoit trois boosters disponibles.

L'identification des pièces et des actions suit les modules publics BGA gpj-actions.js, gpj-map.js, gpj-ui.js, gpj-bonusTiles.js et gpj-factions.js de la version 260921-2211. La correspondance avec les choix acceptés par le serveur reste à vérifier.

## Références

- Jeu de base : https://www.feuerland-spiele.de/fileadmin/game/Gaia_Project/GAIA_PROJECT_EN_rules_Web.pdf
- Extension : https://www.boardgamehelpers.com/GaiaProject/Images/GP_Exp_Rule_EN_V1_Web.pdf
- Adaptation BGA : https://x.boardgamearena.net/data/themereleases/current/games/gaiaproject/260921-2211/modules/gpj-actions.js

## Objectifs et technologies

La page lit également objectifs.json. Après une modification des règles ou de la position témoin, régénérer les deux sorties et exécuter les tests.

    python analyse.py coup61.json > coups.md
    python objectifs.py coup61.json > objectifs.json
    python verifier.py

Le module objectifs.py lit les 13 objectifs de manche, les 9 objectifs finaux et les technologies avancées du jeu de base et de La Flotte perdue. La projection de classement utilise les compteurs actuels des joueurs humains. Les PV indiqués sur les coups couvrent les bonus de manche et de technologie. Les conditions affichées concernent un joueur déjà autorisé à gagner une technologie. Une action de laboratoire fournit cette occasion dans le générateur de coups. La simulation d'une partie complète, l'Automa et l'énumération des alliances restent hors du périmètre testé.

## Charge de puissance

Le rapport indique les bols après la charge du joueur actif et, pour chaque voisin humain d’une construction, la charge qu’il peut accepter, la quantité offerte et le coût maximal en PV. Un voisin peut toujours décliner. Les offres se calculent à distance deux en prenant son bâtiment de valeur maximale. Les stations spatiales et satellites sont exclus.

Le module `puissance.py` conserve les bols, la zone Gaia et la position de la pierre-esprit. `Bols.charger` renvoie l’état obtenu et la charge effective. `reactions` énumère les choix et leur coût. `appliquer_reaction` renvoie le nouvel état du joueur avec ses PV. `revenus` énumère les résultats distincts des ordres de perception des lots. Les phases de décision utilisent en priorité les lots encore proposés par BGA.

Le générateur applique la charge après la préparation du paiement retenue. Il traite les paliers de recherche, l’action de la technologie standard 9, les Tinkéroïdes, les Lantides, les navettes et les phases de revenus. Les constructions ordinaires, les améliorations, la rétrogradation Firaks et les placements de mine bonus ou de planète perdue utilisent le même calcul de voisinage. Les gains de jetons et les sacrifices sont des opérations distinctes de la charge.

En Python, `analyze(export, projections)` remplit un dictionnaire initialement vide, indexé par famille et libellé du coup. Le champ `bols` contient les issues calculées pour la charge, et `offres` les montants proposés par adversaire. Pour une réaction, appliquer le choix retenu avec `appliquer_reaction`. Les effets en plusieurs décisions sont calculés dans la phase correspondante (par exemple au choix de la case de la planète perdue). Les revenus futurs nécessitent les lots de la nouvelle position.

    python verifier_puissance.py


## Comparer les conversions

Sur la page, « Comparer les paiements » affiche jusqu’à trois réserves possibles pour le coup sélectionné. Chaque exemple donne une suite de conversions et les crédits, minerais, connaissances, QIC, bols et gaiaformeurs disponibles après paiement. Les effets du coup interviennent ensuite.

Pour énumérer les soldes distincts d’un coup, reprendre son numéro dans le rapport généré à partir du même export. Le numéro dépend de la position.

    python analyse.py coup61.json --paiements 1

Pour explorer toutes les conversions libres à partir des réserves de la position, y compris lors de la phase de conversion BGA :

    python analyse.py coup61.json --conversions

Le parcours regroupe les chemins qui atteignent le même état et conserve une préparation par solde. Il peut inclure des échanges facultatifs pour préparer un tour futur. Il garde les lots de puissance des Nevlas et de la pierre-esprit pendant les conversions, puis efface leur reliquat à la fin du paiement. Les conversions de phase Gaia des Terraniens utilisent leur traitement spécifique. Pour étudier les conversions après une action, il faut fournir les réserves mises à jour avec ses gains. La liste détaillée peut devenir volumineuse sur une position riche.

    python verifier_conversions.py

### Comparer deux versions de la notation

Depuis chaque version, exécuter `python comparer_positions.py export1.json export2.json` avec les mêmes exports. Le comparateur et le navigateur appellent `plans_complets` avec les mêmes effets générés. Chaque ligne conserve l’identité de l’action, le paiement joué, les réponses, la suite, les variations du score et la réserve finale. Les trois premières familles à deux points du meilleur plan sont testées avec une autre réponse adverse à un point au plus du choix principal, lorsqu’elle existe. Les anciens résultats de notation dans `references_notation.jsonl` appartiennent au moteur 42d191f.

La notation du cycle est une estimation en équivalents PV. Elle combine le coût de remplacement des jetons, leur position dans les bols et une capacité de dépense estimée aux manches restantes à revenus constants, hors booster actuel. Les tests de positions jumelles dans `verifier.py` contrôlent le sens de ces variations. La dernière manche conserve la valorisation des ressources de fin de partie. Les réponses adverses et les suites sont sélectives.


## Référentiel de couverture

[Tableau de bord](coverage.html) · [Données](rules_coverage.json). Inventaire initial provisoire : les statuts distinguent code repéré, test repéré, écart et validation démontrée. Aucun statut validé sans référence précise, test et preuve d'exécution. À chaque changement de règle, mettre à jour les entrées concernées, sans écraser leurs identifiants. Exécuter `python verifier_couverture.py` pour contrôler la structure. Ce contrôle ne remplace pas l'exécution des tests métier.

**Clôture d’un écart de règle.** Dans le même lot : répertorier l’ID et la référence exacte du livret, corriger la génération et le rejeu concernés, puis ajouter un test ciblé. Lorsque l’écart est reproductible, vérifier que le test échoue avant la correction et passe après. Consigner le scénario couvert, le résultat et le commit ou lien CI dans `rules_coverage.json`. Mettre la ligne à `valide` uniquement si tout son périmètre est démontré ; sinon noter ce qui a réussi et ce qui reste ouvert. Une position construite suffit pour tester une règle. Réserver les exports BGA aux écarts observés en partie ou aux contrôles d’import de bout en bout.


## Valorisation marginale des ressources

Hors dernière manche, Evaluation.ressources intègre une valeur décroissante par unité de stock, bornée entre 60 % et 165 % des coefficients fixes. Les seuils de référence sont 10 crédits, 5 minerais, 4 connaissances et 2 QIC. La moitié du revenu de plateau annoncé atténue la rareté, avec horizon réduit en manche 5. Les boosters futurs inconnus ne sont pas supposés. En l’absence de revenus exportés, un revenu de référence égal au seuil est utilisé. Le score utilise la variation dynamique une seule fois ; l’ajustement affiché est une décomposition, pas un bonus supplémentaire. Les suites utilisent la même fonction de valeur. Le décompte de manche 6 et les revenus de technologies restent inchangés. Les coefficients sont heuristiques, à calibrer sur positions indépendantes. `Evaluation(..., dynamique=False)` conserve la valeur fixe de référence. L’urgence et le préclassement des suites restent des approximations fixes. Exécuter `python verifier_economie.py` puis les tests de régression.

### Essai de départage par les possibilités d’expansion

`python comparer_positions.py --budget-secondes 10 export.json` donne le classement historique. Avec `--expansion`, le comparateur peut départager deux à quatre plans à 0,25 PV ou moins du meilleur, à condition qu’ils laissent tous le joueur en jeu dans la même manche, de la manche 2 à la manche 4. Le JSON indique le rang historique et les options mesurées pour chaque plan comparé.

Le moteur part du plateau effectivement simulé. Il compte les cases de mine ordinaire payables et rejouables, estime la meilleure mine et teste le repli si un adversaire actif prend cette cible avec une mine légale. Chaque prise est jouée séparément sur le même état de départ. Le classement expérimental privilégie la qualité du repli, puis le nombre de mines disponibles. Les notes en PV équivalents restent celles du classement historique.

Le budget commence après la notation initiale et couvre la recherche des plans et le départage. Le moteur achève le calcul en cours à un point d’arrêt coopératif. Le groupe de plans conserve son ordre historique si le temps restant ne suffit pas à comparer tous ses membres. Le témoin `python verifier_expansion.py` vérifie les paiements, les ripostes, le départage et l’immutabilité de l’export.

## Coût de renoncement avant passage
La priorité du passage est réduite par la meilleure combinaison identifiée d'une ou deux actions expirantes rentables (faction, académie, technologie, booster, action partagée). Les constructions ordinaires restent reportables hors dernière manche ; le comparateur de report existant continue de traiter les bonus de manche plus favorables. En dernière manche, les autres actions rentables sont également candidates. Une seule variante par source pour les premières branches ; le second coup est régénéré sur l'état après paiement et consommation du premier. Pas de cumul des actions incompatibles dans la séquence retenue. Réduction prudente de la pénalité par la renonciation déjà incluse dans delta_suite ; priorité corrigée après comparaison des reports. Pour les anneaux, petit proxy de potentiel structurel hors alliance existante, ou bonus de suite déjà calculé. Risque du deuxième coup partagé pondéré à 50 % si contesté. Recherche sélective (4 premières branches, 6 secondes, budget indicatif 2 s), sans réponse adverse complète. Les combinaisons nécessitant une préparation non expirante, les décisions incomplètes et le tempo global restent à approfondir. Exécuter python verifier_tempo.py.

Lorsque le passage arrive en tête (égalité comprise) dans la recherche à deux actions, le classement compare tous les premiers coups jusqu’à la première action personnelle de la manche suivante, ou jusqu’à la clôture en manche 6. Pour chaque autre premier coup, le simulateur joue les réponses adverses, essaie chaque booster encore disponible au passage puis recalcule l’ouverture selon l’ordre réel simulé. Le classement retient le meilleur passage différé pour ce coup. Le classement explore jusqu’aux quatre premiers paiements légaux distincts pour chaque premier coup hors passage. Pour les six premières familles, il prolonge également leur meilleur candidat par une action supplémentaire avant le passage. Il teste la meilleure continuation immédiate parmi les candidats et les actions de la famille Puissance disponibles. Chaque branche comprend les réactions adverses, le choix du booster et l’ouverture. Le détail du plan indique le premier paiement et les suites comparées.

### Tracés d’une alliance

Dans le détail d’une alliance, « Comparer les tracés » cherche toutes les liaisons minimales et payables entre ses bâtiments. Sous la carte, « Explorer les tracés d’une alliance » permet aussi de sélectionner des bâtiments absents des propositions du classement. Les groupes directement adjacents et le réseau existant des Ivits sont inclus automatiquement. Le résultat indique le nombre de variantes et permet de les afficher une par une sur la carte. La recherche utilise un worker distinct et peut être annulée. Les réseaux étendus peuvent demander beaucoup de temps et de mémoire.

### Largeur de recherche des suites

Le classement examine tous les premiers coups générés. Le sélecteur « Actions personnelles en fin de plan » règle la comparaison du dernier coup du joueur dans chaque branche. La sélection rapide reste le réglage initial. Le mode élargi essaie chaque action générée à cet endroit, y compris à l’ouverture après passage, et conserve le même ordre de priorité en cas d’égalité. Les détails indiquent combien de variantes ont été générées, essayées et simulées. Les réponses adverses, les paiements, les placements complémentaires et le tour supplémentaire avant passage conservent leurs recherches bornées. Pour le même calcul en ligne de commande : `python comparer_positions.py --toutes-suites export.json`.

## Contrôler une transition BGA

Le détail d’un plan indique les charges passives offertes et la réaction simulée de chaque voisin. Au changement de manche, le moteur perçoit les revenus des joueurs avant de résoudre leurs décisions Gaia dans l’ordre du tour. Les Itars peuvent prendre plusieurs technologies. Chaque acquisition facultative est comparée à la conservation des jetons, selon la valeur estimée à cette étape.

`python auditer_export.py avant.json` compare les boosters initiaux ou les options de passage aux choix observables dans l’export. Avec `--apres apres.json`, le script compare les champs de jeu après le rejeu des décisions indiquées. Donner les conversions dans leur ordre avec une option `--conversion` par étape et, le cas échéant, l’identifiant du coup avec `--action` et l’indice `--paiement`. Le rapport signale aussi les changements de joueur actif, de phase et d’ordre de jeu. Les compteurs visuels, les horloges et les notifications sont exclus.

`python auditer_export.py export.json --client dossier` contrôle les quatre modules publics BGA de la version 260921-2211 (actions, bonusTiles, factions et research). Node.js exécute localement les calculs du client de référence pour les pistes accessibles et les technologies sélectionnables de chaque joueur. Le contrôle vérifie aussi la correspondance des trois actions de booster. La liste BGA `possibleactions` décrit les commandes de la phase. Une comparaison exhaustive de toutes les cibles et de tous les paiements d’un tour nécessite une référence plus détaillée.

## Banc de décisions · minerai et académie

Le témoin `positions_temoin/briconautes_116.json` reprend les données de jeu de l’export 13 (Briconautes, manche 4, coup BGA 116), avec les joueurs renumérotés. La première mesure utilise le moteur `0081e2d`. Lancer `python comparer_minerai_academie.py` pour les traces et `python verifier_duel.py` pour les contrôles de régression.

Le duel fixe l’académie 8 en (4, −2), la technologie 3 et Navigation. L’action publique coûte 4 puissances et rapporte 2 minerais. Le joueur commence avec 5 minerais et 1 QIC. Avec les réponses adverses du mode rapide, le classement des plans imposés est le suivant.

| Plan | Note après deux actions | Meilleure troisième action examinée | Note après trois actions |
|---|---:|---|---:|
| Minerai puis académie | +5,70 | Bricolage en (8, −6) | +10,46 |
| Académie puis minerai | +5,015 | — | — |
| Académie puis Bricolage en (8, −6) | +9,50 | Artefact du Crépuscule, mine virtuelle sur astéroïde | +11,70 |

Les notes expriment la variation en PV équivalents depuis le départ. Les deux ordres du duel donnent 9 PV immédiats. Minerai d’abord conserve le QIC et laisse 17 cases de mine accessibles, contre 7 dans l’ordre inverse, grâce au Bricolage et aux actions de vaisseau. Ce comptage porte sur l’état après le deuxième coup, avant une nouvelle réponse adverse. En forçant la prise légale de la case de puissance par un rival, la suite académie puis minerai devient indisponible. Lorsque les deux rivaux sont considérés comme déjà passés, les deux ordres valent respectivement +5,87 et +5,18.

Pour les actions imposées, le banc choisit le meilleur résultat parmi les paiements proposés par le moteur (jusqu’à quatre par coup). Pour une dernière action libre, il examine toutes les actions générées avec leur paiement sélectionné par le moteur. Les réponses adverses sont simulées entre les tours personnels. Les résultats décrivent cette position et ces hypothèses.

Dans le classement du simulateur, cliquer sur **Comparer l’ordre de deux actions** pour chacune des deux actions à examiner. Les deux colonnes montrent ce que donne chaque ordre dans la manche en cours, avec les paiements, les réserves et les suites accessibles. Si le premier coup ou une réponse adverse empêche le second, la colonne indique pourquoi.
