"""Oracles ciblés de score, indépendants du catalogue et du calcul de classement."""
from copy import deepcopy
import json
from pathlib import Path

from analyse import analyze
from objectifs import bonus_manche, compteurs, objectifs_fin
from plans import jouer, simuler

# Barèmes attendus, dans l’ordre des identifiants de l’export.
baremes = {
    1: ('étape', 2), 2: ('recherche', 2), 3: ('mine', 2),
    4: ('alliance', 5), 5: ('comptoir', 3), 6: ('comptoir', 4),
    7: ('mine Gaia', 3), 8: ('mine Gaia', 4), 9: ('académie ou institut', 5),
    10: ('académie ou institut', 5), 11: ('nouveau secteur', 3),
    12: ('nouveau type', 3), 13: ('laboratoire', 4),
}
for identifiant, (evenement, taux) in baremes.items():
    autres = {e: 7 for e, _ in baremes.values() if e != evenement}
    for manche in (1, 3, 6):
        board = {'roundNum': manche, 'roundBonus': [None]+[identifiant]*6}
        assert bonus_manche(board, autres) == 0
        assert bonus_manche(board, {**autres, evenement: 2}) == taux*2, identifiant
    assert bonus_manche({**board, 'roundNum': 7}, {evenement: 2}) == 0

d = json.loads(Path(__file__).with_name('coup61.json').read_text())
a = str(d['gamestate']['active_player'])
b, c = [j for j in d['players'] if j != a]
d['board']['config']['lostFleet'] = True
d['board']['endGameBonus'] = list(range(1,10))
d['map'] = {}
for j,p in d['players'].items():
    p.update(raceId=1, artifacts=[], fedTiles=[], techs=[], research=[0]*7, hasPassed=int(j!=a))


def ajouter(q, planete, secteur, *pieces):
    d['map'][str(q)] = {'0': {'q': q, 'r': 0, 'planetType': planete, 'tileNum': secteur,
                          'buildings': [dict(playerId=int(j), buildingId=bat, isPartOfFed=fed)
                                        for j,bat,fed in pieces]}}


ajouter(0, 1, 1, (a,9,1))
ajouter(1, 1, 1, (a,6,1))
ajouter(2, 8, 2, (a,4,0))
ajouter(3, 11, 201, (a,4,0))
ajouter(4, 12, 201, (a,8,0))
ajouter(6, 10, 101, (a,4,1))
ajouter(7, 0, 101, (a,1,1))
ajouter(8, 0, 101, (a,1,1),(b,1,0))
ajouter(9, 0, 204, (a,3,1))
ajouter(10, 8, 1, (b,9,0))
ajouter(11, 8, 1, (b,7,0))
ajouter(12, 5, 202, (b,4,0))
ajouter(13, 5, 203, (b,4,0))
ajouter(14, 6, 4, (c,4,0))

# Les artefacts-mine contribuent aux types et bâtiments, mais pas aux secteurs.
p = d['players'][a]
p['raceId'] = 8  # Les Ivits possèdent la station spatiale.
p['artifacts'] = [1,2]
attendu_a = [3,8,5,1,2,3,2,4,1]
attendu_b = [0,4,2,2,1,1,0,1,2]
assert compteurs(d,a)[0][1:] == attendu_a
assert compteurs(d,b)[0][1:] == attendu_b
assert compteurs(d,a)[1]['mines'] == 5
p['artifacts'] = []
assert compteurs(d,a)[0][1:] == [3,6,5,1,2,3,1,4,1]
p['artifacts'] = [1,2]
sans_types_physiques = deepcopy(d)
for q in ('3','4'):
    del sans_types_physiques['map'][q]
assert compteurs(sans_types_physiques,a)[0][3] == 5
sans_types_physiques['players'][a]['artifacts'] = []
assert compteurs(sans_types_physiques,a)[0][3] == 3
resultats = objectifs_fin(d)
assert [o['id'] for o in resultats] == list(range(1,10))
assert [o['compteurs'][a] for o in resultats] == attendu_a
assert [o['pv'][a] for o in resultats] == [18,18,18,12,18,18,18,18,12]
assert resultats[7]['pv'][c] == 0
# Le bâtiment partagé des Lantides est compté comme structure mais non comme colonisation.
lantides = deepcopy(d)
lantides['players'][a]['raceId'] = 2
lantides['map']['2']['0']['buildings'].append(dict(playerId=int(b), buildingId=4, isPartOfFed=0))
assert compteurs(lantides,a)[0][1:5] == [3,8,4,0]

# Un dernier passage, sans réponses restantes : résultat de chaque composante.
d['board'].update(roundNum=6, endGameBonus=[4,9])
d['gamestate']['name'] = 'statePlayerTurn'
d['passOrder'] = [int(b),int(c)]
p.update(score=47, boosterId=8, gold=3, ore=2, knowledge=1, qic=0, power=[0]*4,
         research=[0,3,4,0,0,0,0])
options = {}
analyze(d,options,ignorer_alliances=True)
passe = next(e for (g,_),e in options.items() if g=='Passer')
fin = jouer(d,'Passer',passe)
bilan = simuler(d,a,fin,True)
assert bilan['suite'] == 'Fin de partie'
assert not bilan['reponses']
pv = bilan['decompte_final']
assert [pv[k] for k in ('pv','recherche','objectifs','ressources')] == [50,12,24,2]
assert sum(pv[k] for k in ('pv','recherche','objectifs','ressources')) == 88
assert [x['pv'] for x in pv['detail_objectifs']] == [12,12]
assert d['players'][a]['score'] == 47
print('Treize bonus de manche, neuf objectifs finaux, compteurs et décompte indépendant vérifiés.')


# V119 : oracles du partage des rangs (base p.18), du joueur neutre
# (base p.7) et de l'inéligibilité sans institut/ académie (extension p.15).
from itertools import permutations
from objectifs import classement
cas_rangs = (
    ((9, 6), (18, 12)), ((9, 9), (15, 15)),
    ((9, 6, 3), (18, 12, 6)), ((9, 9, 3), (15, 15, 6)),
    ((9, 3, 3), (18, 9, 9)), ((3, 3, 3), (12, 12, 12)),
    ((9, 6, 3, 0), (18, 12, 6, 0)), ((9, 9, 3, 0), (15, 15, 6, 0)),
    ((9, 6, 6, 0), (18, 9, 9, 0)), ((9, 6, 0, 0), (18, 12, 3, 3)),
    ((9, 9, 3, 3), (15, 15, 3, 3)), ((9, 9, 9, 0), (12, 12, 12, 0)),
    ((9, 3, 3, 3), (18, 6, 6, 6)), ((3, 3, 3, 3), (9, 9, 9, 9)),
)
n = 0
for valeurs, prix in cas_rangs:
    for ordre in permutations(range(len(valeurs))):
        scores = {str(i): valeurs[i] for i in ordre}
        attendu = {str(i): prix[i] for i in ordre}
        assert classement(scores) == attendu, (scores, attendu)
        n += 1
assert classement({'a': 9, 'b': 0, 'c': 0}, 8) == {'a':18,'b':0,'c':0}
assert classement({'a': 0, 'b': 0, 'c': 0}, 8) == {'a':0,'b':0,'c':0}
assert classement({'a': 9, 'b': 0, 'c': 0}, 4) == {'a':18,'b':9,'c':9}

# Un objectif officiel illustré p.7 : satellite neutre à 8.
# Position vide : deux humains à égalité derrière le neutre.
for taille in (2,3,4):
    etat = deepcopy(d)
    etat['map'] = {}
    etat['board']['endGameBonus'] = [6]
    etat['players'] = {j: deepcopy(d['players'][j]) for j in (a,b,c)[:taille]}
    if taille == 4:
        etat['players']['999'] = deepcopy(d['players'][c])
    for j in etat['players'].values():
        j.update(raceId=1, artifacts=[])
    avant = deepcopy(etat)
    objectif, = objectifs_fin(etat)
    assert etat == avant
    if taille == 2:
        assert objectif['compteurs'] == {a:0,b:0,'neutre':8}
        assert objectif['pv'] == {a:9,b:9,'neutre':18}
    else:
        assert set(objectif['compteurs']) == set(etat['players'])
        assert set(objectif['pv'].values()) == {12 if taille==3 else 9}
print(f'V119 : {n} permutations de rangs, 3 cas distance/objectif ordinaire et neutre à 2/3/4 joueurs.')


# V120 : objectifs indépendants et cumulables, recherche et ressources
# en fin de partie (livret de base p.18). Pas de projection de conversions :
# réserve volontairement sans QIC ni puissance disponible.
from evaluation import composantes_detaillees

terminal = deepcopy(fin)
terminal['board']['endGameBonus'] = [2, 4]
avant_terminal = deepcopy(terminal)
bats, gaia = objectifs_fin(terminal)
assert bats['pv'] == {a:18, b:12, c:6}
assert gaia['pv'] == {a:12, b:18, c:6}
for j, total in ((a,30),(b,30),(c,12)):
    assert composantes_detaillees(terminal,j,[bats,gaia])['objectifs'] == total
terminal['board']['endGameBonus'].reverse()
assert objectifs_fin(terminal) == [gaia,bats]
assert terminal['players'] == avant_terminal['players']
assert terminal['map'] == avant_terminal['map']
terminal['board']['endGameBonus'].reverse()
assert terminal == avant_terminal

# Rejoindre le rival sur Gaia sans changer les rangs de bâtiments.
perturbe = deepcopy(terminal)
perturbe['map']['20'] = {'0': dict(q=20,r=0,planetType=8,tileNum=2,
    buildings=[dict(playerId=int(a),buildingId=4,isPartOfFed=0)])}
bats2, gaia2 = objectifs_fin(perturbe)
assert bats2['pv'] == bats['pv']
assert gaia2['pv'] == {a:15,b:15,c:6}
assert composantes_detaillees(perturbe,a,[bats2,gaia2])['objectifs'] == 33
assert terminal == avant_terminal

# Un oracle indépendant par niveau et par piste, puis par reliquat mixte.
joueur_final = terminal['players'][a]
joueur_final.update(gold=0,ore=0,knowledge=0,qic=0,power=[0]*4)
niveaux_pv = (0,0,0,4,8,12)
for piste in range(1,7):
    for niveau, pv_attendu in enumerate(niveaux_pv):
        joueur_final['research'] = [0]*7
        joueur_final['research'][piste] = niveau
        avant = deepcopy(terminal)
        score = composantes_detaillees(terminal,a,[bats,gaia])
        assert score['recherche'] == pv_attendu, (piste,niveau,score)
        assert score['ressources'] == 0
        assert terminal == avant
joueur_final['research'] = [0,0,1,2,3,4,5]
for cr in range(3):
    for ore in range(3):
        for k in range(3):
            joueur_final.update(gold=cr,ore=ore,knowledge=k)
            avant = deepcopy(terminal)
            score = composantes_detaillees(terminal,a,[bats,gaia])
            assert score['recherche'] == 24
            assert score['ressources'] == (cr+ore+k)//3, (cr,ore,k,score)
            assert score['objectifs'] == 30
            assert terminal == avant
print('V120 : deux objectifs independants et cumulables, 36 cas recherche et 27 reliquats mixtes sans conversion.')
