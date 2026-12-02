"""Comparer deux IP avec le même laboratoire à quatre ou huit hexagones."""
from copy import deepcopy
import json
from pathlib import Path
from notation import noter

position=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=position['gamestate']['active_player']
p=position['players'][pid]
p.update(raceId=1,ore=6,gold=10)
p['buildings'].update({'9':1,'7':1,'8':1})
position['board'].update(roundNum=2,endGameBonus=[8])
def case(q,bat):
    pieces=[{'playerId':pid,'buildingId':bat,'isPartOfFed':False}] if bat else []
    return {'q':q,'r':0,'planetType':2,'tileNum':1,'buildings':pieces}
position['map']={str(q):{'0':case(q,bat)} for q,bat in [(0,5),(4,5),(8,6)]}
source=deepcopy(position)
_,notes=noter(position,[])
ip=list(notes['Institut'].values())
assert [n['potentiel_ip']['distance'] for n in ip]==[8,4]
assert [n['potentiel_ip']['bonus'] for n in ip]==[4,2]
assert all(n['pv_fin']==0 for n in ip) and ip[0]['score']>ip[1]['score']
assert source==position
position['map']['8']['0']['buildings'][0]['buildingId']=7
_,notes=noter(position,[])
assert all('potentiel_ip' not in n and n['pv_fin']>0 for n in notes['Institut'].values())
position=deepcopy(source)
position['board']['endGameBonus']=[1]
assert all('potentiel_ip' not in n for n in noter(position,[])[1]['Institut'].values())
position=deepcopy(source)
position['gamestate']['name']='stateSetupPlacePI'
position['players'][pid]['raceId']=8
for q in ('0','4'):
    position['map'][q]['0']['buildings']=[]
position['map']['8']['0']['planetType']=3
position['map']['8']['0']['buildings']=[]
_,notes=noter(position,[])
choix={l.split(' · ')[0]:n for l,n in notes['Placement initial'].items()}
assert all(n['placement_initial'] for n in choix.values())
assert choix['Institut (0, 0)']['score']>choix['Institut (4, 0)']['score']
assert choix['Institut (0, 0)']['potentiel_ip']['batiment']=='planète à coloniser'
print('Distance IP : placement initial, préparation en manche 2, académie existante et objectif absent vérifiés.')

from objectifs import distribution_distance, valeur_distance

# Un laboratoire à portée 1 et une mine à portée 4 avant le coup.
position=deepcopy(source)
position['board']['roundNum']=4
position['map']={str(q):{'0':case(q,bat)} for q,bat in [(0,9),(1,6),(4,4)]}
avant=distribution_distance(position,pid)
assert dict(avant).keys()=={0,1,4}
position['map']['1']['0']['buildings'][0]['buildingId']=7
apres=distribution_distance(position,pid)
assert dict(apres).keys()=={1,4}
def gain(rival):
    adversaires={'rival':((rival,1),),'neutre':((8,1),)}
    return valeur_distance({pid:apres,**adversaires},pid)-valeur_distance({pid:avant,**adversaires},pid)
assert 0 < gain(4) < gain(1) < 12
assert valeur_distance({pid:((8,1),),'neutre':((8,1),),'rival':((9,1),)},pid)==9
position['board']['roundNum']=6
position['players'][pid]['hasPassed']=1
assert distribution_distance(position,pid)==((1,1),)
print('Potentiel propre, progression adverse, égalité avec le neutre et distance acquise après passage final vérifiés.')
