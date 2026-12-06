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

# Gaia: use the actual round-transition resolver, not appliquer(), whose
# ordinary-action protocol does not support standalone Gaia choices.
from report import resoudre_gaia
from puissance import Bols
from factions import conversions_gaia_terraniens
from itertools import product

nombre=0
for pool,ip,plafonds in product((0,3,4,8),(False,True),(False,True)):
    d=position()
    p=d['players'][pid]
    p.update(raceId=1,power=[pool,2,1,1],race5brainstonePos=-1,
             gold=29 if plafonds else 2,ore=14 if plafonds else 2,
             knowledge=14 if plafonds else 2,qic=0)
    p['buildings']['9']=0 if ip else 1
    d['gamestate']['name']='stateGaiaRace1'
    avant=deepcopy(d)
    budget=pool if ip else 0
    oracle={(c,o,k,q) for c,o,k,q in product(range(min(budget,30-p['gold'])+1),
                range(min(budget//3,15-p['ore'])+1),range(min(budget//4,15-p['knowledge'])+1),
                range(budget//4+1)) if c+3*o+4*k+4*q<=budget}
    gains=list(conversions_gaia_terraniens(p))
    assert {tuple(g.get(k,0) for k in ('credits','minerai','connaissance','qic')) for g in gains}==oracle
    fin=resoudre_gaia(d,pid)
    apres=fin['players'][pid]
    assert apres['power']==[0,2,1+pool,1]
    assert tuple(apres[k]-p[k] for k in ('gold','ore','knowledge','qic')) in oracle
    assert fin['board']==d['board'] and fin['map']==d['map'] and d==avant
    nombre+=1
print('Terraniens :',nombre,'scénarios Gaia, conversions et plafonds contrôlés',flush=True)

nombre=0
for pool,ip in product((0,3,4,8),(False,True)):
    d=position()
    p=d['players'][pid]
    p.update(raceId=14,power=[pool,2,1,1],race5brainstonePos=-1,research=[0]*7,techs=[])
    p['buildings']['9']=0 if ip else 1
    d['gamestate']['name']='stateGaiaRace14'
    avant=deepcopy(d)
    effets={}
    analyze(d,effets)
    acquisitions=[e for (g,l),e in effets.items() if g=='Phase Gaia' and e.get('tech')]
    assert bool(acquisitions)==bool(ip and pool>=4)
    fin=resoudre_gaia(d,pid)
    apres=fin['players'][pid]
    n=len(apres['techs'])-len(p['techs'])
    assert 0<=n<=pool//4 and (ip or n==0)
    assert apres['power'][0]==0
    # Technology/research can grant new tokens, but cannot undo the four-token
    # cost in Gaia. With no acquisition the return is exact.
    if n==0:
        assert apres['power']==[0,2+pool,1,1]
    assert fin['board']['roundNum']==d['board']['roundNum'] and d==avant
    nombre+=1
print('Itars :',nombre,'scénarios Gaia, seuils et retour contrôlés',flush=True)

# Passive charges: check every enumerated state and actual application,
# including passed players, score limits and Taklons' institute.
from puissance import appliquer_reaction,reactions,revenus
nombre=0
for race,ip,score,offre,passe in product((1,5),(False,True),(0,2,10),(1,3,5),(0,1)):
    d=position()
    p=d['players'][pid]
    p.update(raceId=race,power=[0,2,2,1],race5brainstonePos=2 if race==5 else -1,
             score=score,hasPassed=passe)
    p['buildings']['9']=0 if ip else 1
    d['gamestate'].update(name='stateChargePwr',args=[offre])
    avant=deepcopy(d)
    effets={}
    analyze(d,effets)
    oracle=list(reactions(p,offre))
    attendus={b for _,b,_ in oracle}
    assert {b for (g,l),e in effets.items() if g=='Charge passive' for b in e['bols']}==attendus
    for nom,b,cout in oracle:
        fin=appliquer_reaction(p,offre,nom,b)
        assert fin['score']==score-cout>=0 and fin['hasPassed']==passe
        assert fin['power']==[b.gaia,b.i,b.ii,b.iii]
        assert d==avant
    nombre+=1
print('Charges passives :',nombre,'scénarios et toutes réactions proposées contrôlés',flush=True)

# Income lots: compare phase generation to the dedicated resolver,
# preserve every legal order and source state.
nombre=0
for race,charges,jetons in product((1,5),([1],[1,1],[2,3]),([1],[1,2],[])):
    d=position()
    p=d['players'][pid]
    p.update(raceId=race,power=[0,1,1,0],race5brainstonePos=2 if race==5 else -1)
    d['gamestate'].update(name='stateIncomeChoice',args=[charges,jetons])
    avant=deepcopy(d)
    effets={}
    analyze(d,effets)
    assert {b for (g,l),e in effets.items() if g=='Revenus' for b in e['bols']}==set(revenus(Bols.joueur(p),charges,jetons))
    assert d==avant
    nombre+=1
print('Revenus :',nombre,'scénarios de lots, ordre et états contrôlés',flush=True)

# Setup exposes individual choices (V78 also replays these decisions).
# Compare generated choices to independent fixture expectations.
from factions import HOME
import re
nombre=0
for race in (1,3,5,8,9,10,12,13,14,15,16,17,18):
    d=position()
    p=d['players'][pid]
    p.update(raceId=race,race5brainstonePos=1 if race==5 else -1)
    p['buildings']['9']=1  # Le témoin de tour contient déjà un institut.
    d['gamestate']['name']='stateSetupPlacePI' if race in (8,15) else 'stateSetupPlaceMine'
    avant=deepcopy(d)
    effets={}
    analyze(d,effets)
    attendu={(h['q'],h['r']) for row in d['map'].values() for h in row.values()
             if h['planetType']==HOME[race] and not h['buildings']}
    obtenu=set()
    for (g,l),e in effets.items():
        assert g=='Placement initial'
        m=re.search(r'\((-?\d+),\s*(-?\d+)\)',l)
        assert m
        obtenu.add(tuple(map(int,m.groups())))
        assert not any(e['cout']) and not e['offres']
    assert obtenu==attendu and d==avant,(race,obtenu,attendu)
    nombre+=1
print('Placements initiaux :',nombre,'profils, exhaustivité des sites et gratuité contrôlées',flush=True)

for disponibles in ([1,3,7],[4],[2,9,13]):
    d=position()
    d['board']['availBoosters']=disponibles[:]
    d['players'][pid]['boosterId']=0
    d['gamestate']['name']='stateSetupChooseBooster'
    avant=deepcopy(d)
    effets={}
    analyze(d,effets)
    assert {e['booster_suivant'] for (g,l),e in effets.items() if g=='Booster initial'}==set(disponibles)
    assert all(g=='Booster initial' and not any(e['cout']) for (g,l),e in effets.items())
    assert d==avant
print('Boosters initiaux : 3 scénarios de disponibilité et gratuité contrôlés',flush=True)

nombre=0
for race,ip,verte in product((1,10),(False,True),(False,True)):
    d=position()
    p=d['players'][pid]
    p.update(raceId=race,research=[0,4,0,4,5,2,1],
             fedTiles=[{'fedTokenId':4,'isGreen':int(verte)}])
    p['buildings']['9']=0 if ip else 1
    for j,rival in d['players'].items():
        if j!=pid:
            rival['research']=[0]*7
    rival=next(j for j in d['players'] if j!=pid)
    d['players'][rival]['research'][3]=5
    d['gamestate']['name']='stateResearchAdv'
    avant=deepcopy(d)
    effets={}
    analyze(d,effets)
    attendu={5,6}
    if race!=10 or ip:
        attendu.add(2)
    if verte:
        attendu.add(1)
    assert {e['piste'] for e in effets.values() if e['piste']}==attendu
    assert any(not e['piste'] and l.startswith('Renoncer') for (g,l),e in effets.items())
    assert all(g=='Recherche offerte' and not any(e['cout']) for (g,l),e in effets.items())
    assert d==avant
    nombre+=1
print('Recherche offerte :',nombre,'scénarios de pistes, verrouillage et gratuité contrôlés',flush=True)
