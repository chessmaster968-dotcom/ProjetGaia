"""Regression of fleet option value, independent of private exports."""
from copy import deepcopy
from pathlib import Path
import json
from evaluation import potentiel_flotte
d=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=str(d['gamestate']['active_player'])
p=d['players'][pid]
d['board']['config']['lostFleet']=1
d['board']['roundNum']=1
p.update(qic=3,gold=10,ore=6,knowledge=4,power=[0,2,4,3],artifacts=[])
d['board']['usedActions']=[0]*46
d['board']['lostFleet']={'scoreBoard':1,'ships':[{'type':18,'playerIds':[],'availFedTokenId':12,'availArtifacts':[8,12,13]},{'type':15,'playerIds':[],'availFedTokenId':13,'availTech':42}]}
assert potentiel_flotte(d,pid)==0
crepuscule=potentiel_flotte(d,pid,explorer=18)
assert crepuscule>0
assert potentiel_flotte(d,pid,explorer=15)>0
assert not d['board']['lostFleet']['ships'][0]['playerIds']
e=deepcopy(d)
e['board']['lostFleet']['ships'][0]['playerIds']=[int(pid)]
assert abs(potentiel_flotte(e,pid)-crepuscule)<1e-8
assert potentiel_flotte(e,pid,explorer=18)==potentiel_flotte(e,pid)
e['board']['lostFleet']['ships'][0]['availArtifacts']=[]
assert potentiel_flotte(e,pid)<crepuscule
f=deepcopy(d)
f['board']['lostFleet']['ships'][0]['playerIds']=[int(pid)+100]
assert potentiel_flotte(f,pid,explorer=18)<crepuscule
valeurs=[]
for m in range(1,7):
    d['board']['roundNum']=m
    valeurs.append(potentiel_flotte(d,pid,explorer=18))
assert all(a>b for a,b in zip(valeurs,valeurs[1:]))
assert valeurs[-1]==0
print('Flotte : accès marginal, récompenses disponibles, concurrence, horizon, absence de double accès OK.')
