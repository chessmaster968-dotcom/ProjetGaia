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
