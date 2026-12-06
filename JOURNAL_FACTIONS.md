# Moteur indépendant de choix des factions

Pondération validée : géographie 25, économie 20, objectifs 20, recherche 15, concurrence 10, flotte et alliances 10.

F1 : reconnaissance des phases de sélection, liste des candidats. F2 partiel : sites natals libres et densité brute à distance 2. Aucun score global ni enchère à ce stade. Cas de référence : export 16, draft 17/2/14, trois joueurs, extension active. À compléter : coûts de terraformation propres aux factions, placements spéciaux et légalité, puis F3–F10. Tests : `node --test evaluation-factions.test.mjs`. Ne pas fusionner avant validation. Le moteur tactique n'est pas modifié.

## Périmètre réduit validé par Christian
Un bouton, un tableau, six notes justifiées et un classement pondéré. Pas de simulation, d'arbre, de projection sur six manches ni d'enchères. Première interface multicritère ajoutée ; profils qualitatifs provisoires pour 2, 14, 17. Notes partielles, pas de classement si données manquantes. Restent notamment les coûts spéciaux Moweyds, les profils des autres factions, l'exploitation des technologies et artefacts réels et la validation du barème. Tests de structure ajoutés ; exécution CI à vérifier.

## Ajustement validé : enchère indicative
Ajout d’une seule ligne au tableau, pour la faction première en phase de draft. Barème heuristique non calibré : 5 PV par point de note d’écart sur la deuxième faction, arrondi inférieur, plafond volontaire 8 PV (pas une règle BGA). Aucun supplément en cas d’égalité ; aucune recommandation si comparaison incomplète. Aucun calcul des enchères adverses. Export 16 : 3 PV pour les Itars selon les notes témoins. Tests ciblés ajoutés ; vérifier CI avant déploiement.
