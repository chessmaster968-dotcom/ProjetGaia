"""Placement contrôlé : secteur inédit, alliance à portée, satellite économisé."""
import json
from pathlib import Path
from notation import noter

position = json.loads(Path(__file__).with_name('coup61.json').read_text())
pid = str(position['gamestate']['active_player'])
position['gamestate']['name'] = 'statePlaceLost'
joueur = position['players'][pid]
joueur.update(raceId=1, techs=[], fedTiles=[], power=[0,5,0,0], qic=0)
joueur['research'][2] = 5
board = position['board']
board['availFedTokens'] = [0,1,0,0,0,0,0]
board['lostFleet']['ships'] = []
board['endGameBonus'] = [1,5]
board['roundBonus'][board['roundNum']] = 11
carte = {}
for q in range(7):
    pieces = [{'playerId':int(pid), 'buildingId':9 if q==0 else 7,
               'isPartOfFed':0}] if q in (0,2) else []
    carte[str(q)] = {'0':dict(q=q,r=0,planetType=int(bool(pieces)),tileNum=2 if q==1 else 1,buildings=pieces)}
position['map'] = carte
coups, notes = noter(position, [])
poses = notes['Planète perdue']
assert len(poses) == len(coups['Planète perdue']) == 5
def case(q):
    return next(v for k,v in poses.items() if k.startswith(f'Mine ({q}, 0)'))
pont = case(1)
assert pont['perdue']['manche'] == 3 and case(4)['perdue']['manche'] == 0
assert pont['perdue']['objectifs'][1]['compteur'] == [1,2]
assert pont['perdue']['alliance']['satellites'] == 0
assert pont['score'] > case(4)['score']
assert not carte['1']['0']['buildings']
print('Cinq poses classées, bonus de secteur, alliance sans satellite et position initiale vérifiés.')

# À gains immédiats identiques, seule l’alliance départage les cases.
from analyse import analyze
from sequences import appliquer
position['map'] = dict(reversed(carte.items()))
carte['1']['0']['tileNum'] = 1
_, notes = noter(position, [])
poses = notes['Planète perdue']
assert case(1)['score'] > case(4)['score']
assert case(1)['perdue']['manche'] == case(4)['perdue']['manche']
position['gamestate']['name'] = 'statePlayerTurn'
joueur['research'][2] = 4
joueur['knowledge'] = 4
joueur['fedTiles'] = [dict(tileId=1,isGreen=1)]
effets = {}
analyze(position, effets)
groupe, label = next(k for k,e in effets.items() if k[0]=='Recherche' and e['piste']==2)
for limite in (1, None):
    fin, chemin = appliquer(position,groupe,effets[groupe,label],limite)
    assert fin['map']['1']['0']['planetType']==10 and fin['players'][pid]['research'][2]==5
    assert len(fin['players'][pid]['fedTiles'])==1 and fin['board']['availFedTokens']==board['availFedTokens']
    assert not fin['map']['1']['0']['buildings'][0]['isPartOfFed']
print('Navigation 4 → 5 : même case avec les deux limites, alliance encore à jouer.')
