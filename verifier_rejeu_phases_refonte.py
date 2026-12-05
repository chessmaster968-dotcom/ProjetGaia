"""A6: explicit placement-phase replay oracle, independent of timing tests."""
import json
from pathlib import Path
from copy import deepcopy
from analyse import analyze
from sequences import appliquer
from conversions import Reserve

source=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=str(source['gamestate']['active_player'])

def position():
    d=deepcopy(source)
    p=d['players'][pid]
    p.update(raceId=1,knowledge=8,gold=10,ore=6,qic=4,
             research=[0,0,5,0,0,0,0],techs=[],fedTiles=[])
    for j,rival in d['players'].items():
        if j!=pid:
            rival['hasPassed']=1
            rival['research'][2]=0
    return d

d=position()
d['gamestate']['name']='statePlaceLost'
avant=deepcopy(d)
effets={}
analyze(d,effets)
placements=[(g,l,e) for (g,l),e in effets.items() if g=='Planète perdue']
assert placements,'aucune pose de planète perdue'
for g,l,e in placements:
    q,r=map(str,e['construction'][0])
    h=d['map'][q][r]
    assert not h['planetType'] and not h['buildings']
    fin=appliquer(d,g,e)
    assert fin is not None,(g,l)
    etat,_=fin
    assert etat['map'][q][r]['planetType']==10
    assert any(str(b['playerId'])==pid and b['buildingId']==4 for b in etat['map'][q][r]['buildings'])
    assert etat['board']['roundNum']==d['board']['roundNum']
    assert d==avant
print('Planète perdue :',len(placements),'placements rejoués, source intacte',flush=True)

# The mandatory immediate placement must also be resolved when climbing
# navigation from level 4, not treated as an ordinary future action.
d=position()
d['players'][pid]['research'][2]=4
d['players'][pid]['fedTiles']=[{'fedTokenId':4,'isGreen':1}]
avant=deepcopy(d)
effets={}
analyze(d,effets)
g,l=next(cle for cle,e in effets.items() if cle[0]=='Recherche' and e['piste']==2)
e=effets[g,l]
assert 'planète perdue' in e['choix_immediats']
fin=appliquer(d,g,e)
assert fin is not None
etat,trace=fin
assert etat['players'][pid]['research'][2]==5
assert etat['gamestate']['name']=='statePlayerTurn'
assert any(h['planetType']==10 and any(str(b['playerId'])==pid for b in h['buildings'])
           for row in etat['map'].values() for h in row.values())
assert any('Planète perdue' in t for t in trace)
assert d==avant
print('Navigation 5 : placement obligatoire résolu dans la même action',flush=True)

# Bonus mine and technology acquisition are separate immediate phases.
# Exercise every generated construction/technology, with explicit state checks.
d=position()
d['gamestate']['name']='stateExtraMineBuild'
d['board']['lostFleet'].update(extraMineFree=1,extraMineDist=0,extraMineSteps=2,extraMineUnlimited=False)
avant=deepcopy(d)
effets={}
analyze(d,effets)
mines=[(g,l,e) for (g,l),e in effets.items() if g=='Mine bonus' and e.get('construction')]
assert mines,'aucune mine bonus disponible'
for g,l,e in mines:
    q,r=map(str,e['construction'][0])
    fin=appliquer(d,g,e)
    assert fin is not None,(g,l)
    etat,_=fin
    assert any(str(b['playerId'])==pid and b['buildingId']==4 for b in etat['map'][q][r]['buildings'])
    assert etat['board']['roundNum']==d['board']['roundNum']
    assert d==avant
print('Mine bonus :',len(mines),'placements rejoués, source intacte',flush=True)

d=position()
d['players'][pid]['research']=[0]*7
d['gamestate']['name']='stateGainTech'
avant=deepcopy(d)
effets={}
analyze(d,effets)
technos=[(g,l,e) for (g,l),e in effets.items() if g=='Technologie' and e.get('tech')]
assert technos,'aucune technologie disponible'
for g,l,e in technos:
    fin=appliquer(d,g,e)
    assert fin is not None,(g,l)
    etat,_=fin
    assert any(t['techId']==e['tech'] and not t.get('isCovered') for t in etat['players'][pid]['techs'])
    if e['piste']:
        assert etat['players'][pid]['research'][e['piste']]==d['players'][pid]['research'][e['piste']]+1
    assert etat['board']['roundNum']==d['board']['roundNum']
    assert d==avant
print('Technologie :',len(technos),'acquisitions rejouées, recherche et source vérifiées',flush=True)
