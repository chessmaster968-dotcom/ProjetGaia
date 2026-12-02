"""Régression des 14 identifiants BGA, du choix initial au passage final."""
import json
from pathlib import Path
from analyse import analyze

d = json.loads(Path(__file__).with_name('coup61.json').read_text())
pid = d['gamestate']['active_player']
p = d['players'][pid]
cases = [h for row in d['map'].values() for h in row.values()]
mine = next(h for h in cases if any(str(b['playerId']) == pid and b['buildingId'] == 4 for b in h['buildings']))
mine.update(planetType=8, tileNum=201)
p.update(numAvailGaiaformers=1, numGaiaformersInGaiaArea=1, artifacts=[1])
vide = next(h for h in cases if h['planetType'] == 9 and not h['buildings'])
vide['buildings'].append({'playerId':pid, 'buildingId':2, 'isPartOfFed':0})
lab = next(h for h in cases if h['planetType'] == 1 and not h['buildings'])
lab['buildings'].append({'playerId':pid, 'buildingId':6, 'isPartOfFed':0})
d['board']['availBoosters'] = list(range(1, 15))
d['gamestate']['name'] = 'stateSetupChooseBooster'
choix = analyze(d)['Booster initial']
assert len(choix) == 14 and all('revenu :' in label for label,_,_ in choix)
d['gamestate']['name'] = 'statePlayerTurn'
d['board']['roundNum'] = 6
# Mine Gaia et mine virtuelle, trois gaiaformeurs, quatre types, un secteur lointain.
for numero, pv in enumerate([0,0,0,0,0,2,2,3,4,1,9,4,2,0], 1):
    p['boosterId'] = numero
    lignes = analyze(d)['Passer']
    assert len(lignes) == 1 and f'passage : +{pv} PV' in lignes[0][0], (numero,lignes)
p['boosterId'] = 7
p['techs'] = [{'techId':20,'isCovered':0,'isActionUsed':0}]
d['board'].update(roundNum=2, availBoosters=[6,9,14])
assert all('passage : +5 PV (dont 2 du booster 7 rendu)' in ligne for ligne,_,_ in analyze(d)['Passer'])
print('14 boosters, cumul avec les technologies, sélection initiale et dernière manche vérifiés.')

for numero, action, famille in [(1,13,'Booster terraformation'),(2,14,'Booster portée'),(14,15,'Booster Projet Gaia')]:
    p.update(boosterId=numero, qic=8)
    vide['buildings'].clear()
    d['board']['usedActions'][action] = 0
    assert analyze(d).get(famille), numero
    d['board']['usedActions'][action] = 1
    assert not analyze(d).get(famille), numero

# Deux branches issues du même export doivent chacune disposer de leur action.
from sequences import appliquer
for race, numero, action, famille in [
    (4,1,13,'Booster terraformation'), (4,2,14,'Booster portée'),
    (4,2,16,'Exploration Gleens'), (18,2,17,'Exploration des Géants'),
]:
    p.update(raceId=race, boosterId=numero, ore=15, gold=30, qic=10)
    d['board']['usedActions'][action] = 0
    effets = {}
    analyze(d, effets, ignorer_alliances=True)
    mine = next(e for (g,_),e in effets.items() if g==famille)
    assert mine['action']==action and ('action',action) not in mine['conflits']
    suite, _ = appliquer(d, famille, mine)
    assert suite and suite['board']['usedActions'][action]
    assert appliquer(suite, famille, mine) is None
    assert not analyze(suite, ignorer_alliances=True).get(famille)
    assert d['board']['usedActions'][action]==0

# Au dernier passage, le booster et les technologies paient leur bonus une fois.
from sequences import valeur
d['board']['roundNum']=6
p.update(boosterId=7,hasPassed=0)
effets={}
analyze(d,effets,ignorer_alliances=True)
fin=next(e for (g,_),e in effets.items() if g=='Passer')
suite,_=appliquer(d,'Passer',fin)
assert fin['pv']>fin['pv_tech_passage']>0
assert suite['players'][pid]['score']==p['score']+fin['pv']
assert valeur(suite,pid)[0]==valeur(d,pid)[0]

# Le passage échange les boosters dans cet ordre. Il clôt les tours actifs,
# et la charge passive reste accessible dans sa phase propre.
from copy import deepcopy
for manche in (3,6):
    d['board'].update(roundNum=manche,availBoosters=[3,9,13])
    p.update(boosterId=7,hasPassed=0,power=[0,2,0,0])
    avant=deepcopy(d)
    effets={}
    analyze(d,effets,ignorer_alliances=True)
    passer=next(e for (g,_),e in effets.items() if g=='Passer')
    suite,_=appliquer(d,'Passer',passer)
    autre=passer['booster_suivant']
    assert suite['players'][pid]['boosterId']==(autre or 0)
    assert suite['board']['availBoosters']==[n for n in [3,9,13] if n!=autre]+[7]
    assert suite['passOrder'][-1]==int(pid) and d==avant
    assert suite['players'][pid]['score']==p['score']+passer['pv']
    assert appliquer(suite,'Passer',passer) is None and not analyze(suite)
    suite['gamestate']={**suite['gamestate'],'name':'stateChargePwr','args':[1]}
    assert any(label.startswith('Charger 1') for label,_,_ in analyze(suite)['Charge passive'])

# Un projet préparé avec le booster Gaia ne reste jouable qu’avec ce booster.
d=deepcopy(avant)
d['board']['roundNum']=4
p=d['players'][pid]
p.update(boosterId=14,numAvailGaiaformers=1,qic=8,hasPassed=0)
d['board']['usedActions'][15]=0
effets={}
analyze(d,effets,ignorer_alliances=True)
effet=next(e for (g,_),e in effets.items() if g=='Booster Projet Gaia')
suite,_=appliquer(d,'Booster Projet Gaia',effet)
assert suite['board']['usedActions'][15] and not appliquer(suite,'Booster Projet Gaia',effet)
p['boosterId']=2
assert appliquer(d,'Booster Projet Gaia',effet) is None
