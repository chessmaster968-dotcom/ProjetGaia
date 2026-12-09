"""Tests de règles par faction sur des variantes construites du coup témoin."""
import json
from copy import deepcopy
from pathlib import Path
from analyse import analyze
from factions import HOME, payment_solver, structure_power, terraforming

sample=json.loads(Path(__file__).with_name('coup61.json').read_text())
def position(race):
    d=deepcopy(sample)
    p=d['players']['1']
    p.update(raceId=race,terraBoard=[1,2,3],activeTinkerTokenId=2,remainingTinkerTokens=[1,4,5],
             race5brainstonePos=3 if race==5 else -1)
    return d,p

def phase(d,name):
    d['gamestate']['name']=name
    return analyze(d)

for race in range(1,19):
    d,p=position(race)
    assert 'Passer' in analyze(d),race
    p['buildings']['9']=1  # Le témoin de tour avait déjà construit son institut.
    setup=phase(d,'stateSetupPlaceMine')['Placement initial']
    assert all(label.startswith('Institut' if race in (8,15) else 'Mine') for label,*_ in setup)
    assert terraforming(p,HOME[race])==0 if race<=14 else True

d,p=position(1);p['power'][0]=4
assert any('1 crédits, 1 minerais' in a for a,_,_ in phase(d,'stateGaiaRace1')['Phase Gaia'])
d,p=position(2)
assert any('connaissances' in a for a,_,_ in analyze(d)['Mine ordinaire'])
d,p=position(3);p.update(power=[0,0,0,0],ore=4,qic=0,knowledge=0)
assert payment_solver(p,True)(0,0,0,0,4,0) and payment_solver(p,False)(0,0,0,0,4,0) is None
d,p=position(4)
assert 'Exploration Gleens' in analyze(d)
p.update(power=[0,0,0,4],qic=0)
assert payment_solver(p,True)(0,0,0,1,0,0) is None
d,p=position(5);p['power']=[0,0,0,0]
assert payment_solver(p,True)(0,0,0,0,3,0)==()
d['gamestate']['args']=[2];p['score']=5
assert any('avant' in x for x,_,_ in phase(d,'stateChargePwr')['Charge passive'])
for race,group in [(6,'Institut Ambas'),(8,'Institut Ivits'),(11,'Institut Firaks'),
                   (12,'Bescods'),(15,'Bricolage'),(17,'Institut Moweyds')]:
    d,p=position(race)
    if race==11:
        mine=next(h for row in d['map'].values() for h in row.values()
                  if any(b['playerId']==1 and b['buildingId']==4 for b in h['buildings']))
        mine['buildings'][0]['buildingId']=6
    assert group in analyze(d),race
    p['hasUsedPiAction']=1
    assert group not in analyze(d),race

d,p=position(7);p.update(power=[0]*4,qic=0,ore=0,knowledge=0,gold=4)
assert payment_solver(p,True)(0,0,0,1,0,0)
d,p=position(9);assert any('3 connaissances' in row[0] for row in analyze(d)['Mine ordinaire'])
for race, institut_restant, gain in [(9,0,3),(9,1,0),(3,0,0)]:
    d,p=position(race)
    p['buildings']['9']=institut_restant
    p['research'][2]=5
    d['gamestate']['name']='statePlaceLost'
    projections={}
    placements=analyze(d,projections)['Planète perdue']
    assert placements
    for label,_,_ in placements:
        assert projections['Planète perdue',label]['gains'].get('connaissance',0)==gain
        assert ('+3 connaissances' in label)==bool(gain)
d,p=position(10);p.update(numAvailGaiaformers=1,qic=0,power=[0]*4)
assert payment_solver(p,True)(0,0,0,1,0,0)
d,p=position(12);assert structure_power(p,{'planetType':6},{'buildingId':9})==4
d,p=position(13);assert payment_solver(p,True)(0,0,0,0,4,0)==()
d,p=position(14);p['power'][0]=4
assert len(phase(d,'stateGaiaRace14')['Phase Gaia'])>1
d,p=position(15);assert terraforming(p,2)==3 and terraforming(p,4)==1
p['activeTinkerTokenId']=0
assert len(phase(d,'stateIncomeChoice')['Bricolage'])==1
d,p=position(16);assert terraforming(p,7)==1
d,p=position(17);assert structure_power(p,{'planetType':12},{'buildingId':4,'hasRing':1})==3
d,p=position(18);assert 'Exploration des Géants' in analyze(d)
d['board']['usedActions'][17]=1
assert 'Exploration des Géants' not in analyze(d)
print('18 factions, phases, pouvoirs et indisponibilités vérifiés sur positions construites.')

d,p=position(6)
mine=next(h for row in d['map'].values() for h in row.values()
          if any(b['playerId']==1 and b['buildingId']==4 for b in h['buildings']))
xy=f"({mine['q']}, {mine['r']})"
assert any(xy in label for label,_,_ in analyze(d)['Institut Ambas'])
mine['planetType']=10
assert all(xy not in label for label,_,_ in analyze(d).get('Institut Ambas',[]))

d,p=position(2)
p['power']=[0,2,0,0]
assert len(d['players'])==3
for joueurs in (3,4):
    if joueurs==4:
        d['players']['4']=deepcopy(d['players']['2'])
    cohabitations=[label for label,_,_ in analyze(d)['Mine ordinaire'] if '+2 connaissances' in label]
    assert cohabitations and all(('charger 1 puissance' in label)==(joueurs==3) for label in cohabitations)

d,p=position(4)
p.update(gold=15,ore=8,qic=8)
cible=next(h for row in d['map'].values() for h in row.values() if h['planetType']==8 and not h['buildings'])
xy=f"({cible['q']}, {cible['r']})"
assert any(xy in label and '2 pour l’action' in label for label,_,_ in analyze(d)['Mine ordinaire'])
p['buildings']['9']=1
assert any('1 minerai, 1 connaissance et 2 crédits' in label for label,_,_ in analyze(d)['Institut'])

# Même emplacement, seul le secteur, l'institut ou la faction change.
for race,institut_restant,secteur,attendu in [
        (16,0,4,True),(16,0,204,True),(16,0,104,False),
        (16,0,None,False),(16,1,4,False),(3,0,4,False)]:
    d,p=position(race)
    p.update(qic=5)
    p['buildings']['9']=institut_restant
    p['research'][2]=5
    d['gamestate']['name']='statePlaceLost'
    cible=d['map']['0']['0']
    if secteur is None:
        secteur=next(h['tileNum'] for row in d['map'].values() for h in row.values()
                     if any(str(b['playerId'])=='1' and b['buildingId']>=4 for b in h['buildings']))
    cible['tileNum']=secteur
    effets={}
    analyze(d,effets)
    label,coup=next((l,c) for (_,l),c in effets.items() if (0,0) in c['lieux'])
    assert coup['gains']==({'credits':2,'connaissance':1} if attendu else {})
    assert ('institut des Darkaniens' in label)==attendu

# Les effets numériques correspondent aux choix annoncés dans chaque phase.
d,p=position(1)
p.update(power=[4,1,2,0],score=10)
p['buildings']['9']=0
d['gamestate']['name']='stateGaiaRace1'
effets={}
analyze(d,effets)
assert any(c['gains']=={'qic':1} for c in effets.values())
assert any(c['gains']=={'credits':1,'minerai':1} for c in effets.values())
assert all(c['bols'][0].ii==6 and c['bols'][0].gaia==0 for c in effets.values())
d['gamestate'].update(name='stateChargePwr',args=[3])
p['power']=[0,0,4,0]
effets={}
analyze(d,effets)
assert {c['pv'] for c in effets.values()}=={0,-2}
assert any(c['pv']==-2 and c['bols'][0].iii==3 for c in effets.values())

d,p=position(13)
p.update(techs=[],gold=20,ore=15,qic=8)
for tuile,pv in [(4,6),(3,8)]:
    d['board']['roundBonus'][d['board']['roundNum']]=tuile
    effets={}
    analyze(d,effets,ignorer_alliances=True)
    mines=[c for (g,l),c in effets.items() if g=='Mine ordinaire' and 'protoplanète' in l]
    assert mines and all(c['pv']==pv for c in mines)

# L'artefact compte comme une colonisation pour les prochaines mines.
for artefact in (1,2):
    d,p=position(9)
    p.update(gold=20,ore=15,qic=8,numAvailGaiaformers=2)
    cible=next(h for row in d['map'].values() for h in row.values() if not h['buildings'] and h['planetType']==0)
    cible['planetType']=artefact+10
    for h in (h for row in d['map'].values() for h in row.values()):
        if h is not cible and h['planetType']==artefact+10:
            h['planetType']=3
    d['board']['roundBonus'][d['board']['roundNum']]=12
    for possede in (False,True):
        p['artifacts']=[artefact] if possede else []
        effets={}
        analyze(d,effets,ignorer_alliances=True)
        mine=next(e for (g,_),e in effets.items() if g=='Mine ordinaire' and e['cible']==(cible['q'],cible['r']))
        assert mine['gains'].get('connaissance',0)==(0 if possede else 3)
        assert mine['bonus_manche']==(0 if possede else 3)

d,p=position(15)
for tuile, gain in [(2,{}),(3,{'qic':1}),(5,{'connaissance':3}),(6,{'qic':2})]:
    p['activeTinkerTokenId']=tuile
    d['board']['roundNum']=2 if tuile<=3 else 4
    effets={}
    analyze(d,effets,ignorer_alliances=True)
    action=next(e for (g,_),e in effets.items() if g=='Bricolage')
    assert action['gains']==gain and action['charge']==4*int(tuile==2)

d,p=position(14)
p['power'][0]=6
d['gamestate']['name']='stateGaiaRace14'
effets={}
analyze(d,effets)
options=[e for e in effets.values() if e['tech']]
assert options and all(e['bols'] and all(b.gaia==2 for b in e['bols']) for e in options)

# Les actions personnelles sont consommées sur la branche simulée uniquement.
from sequences import appliquer
for race,g in [(6,'Institut Ambas'),(8,'Institut Ivits'),(11,'Institut Firaks'),(12,'Bescods')]:
    d,p=position(race)
    if race==11:
        case=next(h for row in d['map'].values() for h in row.values()
                  if any(b['playerId']==1 and b['buildingId']==4 for b in h['buildings']))
        case['buildings'][0]['buildingId']=6
    avant=deepcopy(d)
    choix={}
    analyze(d,choix,ignorer_alliances=True)
    coup=next(e for (famille,_),e in choix.items() if famille==g and not e['incomplet'])
    suite,_=appliquer(d,g,coup)
    apres=suite['players']['1']
    assert apres['hasUsedPiAction'] and appliquer(suite,g,coup) is None and d==avant
    if race==6:
        for q,r in coup['lieux']:
            def bat(etat):
                return next(b for b in etat['map'][str(q)][str(r)]['buildings'] if b['playerId']==1)
            assert {bat(d)['buildingId'],bat(suite)['buildingId']}=={4,9}
            assert bat(d)['isPartOfFed']==bat(suite)['isPartOfFed']
        assert apres['buildings']==p['buildings'] and not coup['offres']
    elif race==8:
        q,r=next(iter(coup['lieux']))
        assert any(b['buildingId']==3 for b in suite['map'][str(q)][str(r)]['buildings'])
        assert not coup['offres']
    else:
        assert apres['research'][coup['piste']]==p['research'][coup['piste']]+1
        if race==11:
            assert apres['buildings']['5']==p['buildings']['5']-1 and apres['buildings']['6']==p['buildings']['6']+1

# Gratuité de la mine et coût spécifique d'un astéroïde sont distincts.
d,p=position(9)
d['gamestate']['name']='stateExtraMineBuild'
d['board']['lostFleet'].update(extraMineFree=1,extraMineSteps=2)
cible=next(h for row in d['map'].values() for h in row.values() if not h['buildings'] and h['planetType']==0)
cible['planetType']=11
p['qic']=8
for stock in (0,1):
    p['numAvailGaiaformers']=stock
    choix={}
    analyze(d,choix)
    options=[e for e in choix.values() if e['construction']==((cible['q'],cible['r']),4)]
    assert bool(options)==bool(stock)
    if stock:
        assert options[0]['cout'][:2]==(0,0) and options[0]['cout'][6]==1

# R-159 : à proximité des plafonds, chaque option indique le gain réel.
from report import resoudre_gaia
d,p=position(1)
d['gamestate']['name']='stateGaiaRace1'
p.update(power=[4,2,1,3],gold=29,ore=14,knowledge=15,qic=0)
for institut_restant in (0,'0',1,'1'):
    p['buildings']['9']=institut_restant
    offres={}
    analyze(d,offres)
    attendus=[{}]
    if int(institut_restant)==0:
        attendus.extend([{'credits':1},{'minerai':1},{'credits':1,'minerai':1},{'qic':1}])
    gains=[c['gains'] for c in offres.values()]
    assert len(gains)==len(attendus) and all(a in gains for a in attendus)
    assert all(c['bols'][0].appliquer(p)['power']==[0,2,5,3] for c in offres.values())
    j=resoudre_gaia(d,'1')['players']['1']
    assert j['power']==[0,2,5,3] and p['power']==[4,2,1,3]
    assert (j['gold'],j['ore'],j['knowledge'],j['qic']) in (
        [(30,15,15,0),(29,14,15,1)] if int(institut_restant)==0 else [(29,14,15,0)])


# R-179 : la pose d'un anneau ne peut pas rejouer une offre devenue illégale.
d,p=position(17)
p['buildings']['9']=0
p['hasUsedPiAction']=0
effets={}
analyze(d,effets,ignorer_alliances=True)
offre=next(e for (g,_),e in effets.items() if g=='Institut Moweyds')
q,r=map(str,offre['anneau'])
def personnel(etat):
    return next(b for b in etat['map'][q][r]['buildings']
                if str(b['playerId'])=='1' and b['buildingId']>=4)
avant=deepcopy(d)
suite,_=appliquer(d,'Institut Moweyds',offre)
assert personnel(suite)['hasRing'] and suite['players']['1']['hasUsedPiAction']
assert structure_power(p,d['map'][q][r],personnel(suite))==structure_power(p,d['map'][q][r],personnel(d))+2
assert d==avant
for motif in ('deja_equipe','sans_batiment','sans_institut','autre_faction','six_anneaux','deja_utilise','sans_extension'):
    invalide=deepcopy(d)
    j=invalide['players']['1']
    case=invalide['map'][q][r]
    if motif=='deja_equipe':
        personnel(invalide)['hasRing']=1
    elif motif=='sans_batiment':
        case['buildings']=[b for b in case['buildings'] if str(b['playerId'])!='1']
    elif motif=='sans_institut':
        j['buildings']['9']=1
    elif motif=='autre_faction':
        j['raceId']=1
    elif motif=='six_anneaux':
        cases=[h for row in invalide['map'].values() for h in row.values()
               if h is not case and h['planetType'] and not h['buildings']][:6]
        assert len(cases)==6
        for h in cases:
            h['buildings']=[{'playerId':1,'buildingId':4,'isPartOfFed':0,'hasRing':1}]
    elif motif=='deja_utilise':
        j['hasUsedPiAction']=1
    else:
        invalide['board']['config']['lostFleet']=False
    avant=deepcopy(invalide)
    assert appliquer(invalide,'Institut Moweyds',offre) is None,motif
    assert invalide==avant,motif
print('R-179 : pose valide, puissance +2, 7 rejets et immutabilité.')

# Rejeu des pouvoirs de faction sur un état qui a changé depuis la génération.
for race,g in [(6,'Institut Ambas'),(8,'Institut Ivits'),(11,'Institut Firaks'),(12,'Bescods')]:
    d,p=position(race)
    if race==11:
        case=next(h for row in d['map'].values() for h in row.values()
                  if any(b['playerId']==1 and b['buildingId']==4 for b in h['buildings']))
        case['buildings'][0]['buildingId']=6
    effets={}
    analyze(d,effets,ignorer_alliances=True)
    offre=next(e for (famille,_),e in effets.items() if famille==g and not e['incomplet'])
    avant=deepcopy(d)
    assert appliquer(d,g,offre) is not None,g
    assert d==avant,g
    motifs=['autre_faction','deja_utilise']
    if race!=12:
        motifs.append('sans_institut')
    if race==6:
        motifs.extend(['mine_perdue','mine_absente','institut_absent'])
    elif race==8:
        motifs.extend(['six_stations','portee_perimee'])
    elif race==11:
        motifs.extend(['sans_comptoir','laboratoire_absent'])
    else:
        motifs.append('piste_non_minimale')
    for motif in motifs:
        invalide=deepcopy(d)
        j=invalide['players']['1']
        if motif=='autre_faction':
            j['raceId']=3
        elif motif=='deja_utilise':
            j['hasUsedPiAction']=1
        elif motif=='sans_institut':
            j['buildings']['9']=1
        elif race==6:
            type_cible=9 if motif=='institut_absent' else 4
            cible=next(invalide['map'][str(q)][str(r)] for q,r in offre['lieux']
                       if any(b['playerId']==1 and b['buildingId']==type_cible
                              for b in invalide['map'][str(q)][str(r)]['buildings']))
            if motif=='mine_perdue':
                cible['planetType']=10
            else:
                cible['buildings']=[b for b in cible['buildings'] if b['playerId']!=1]
        elif motif=='six_stations':
            q,r=next(iter(offre['lieux']))
            cible=invalide['map'][str(q)][str(r)]
            cases=[h for row in invalide['map'].values() for h in row.values()
                   if h is not cible and h['planetType']==0 and not h['buildings']][:6]
            assert len(cases)==6
            for h in cases:
                h['buildings']=[{'playerId':1,'buildingId':3,'isPartOfFed':0}]
        elif motif=='portee_perimee':
            # Offre générée alors qu'une origine était proche ; les origines
            # sont maintenant toutes absentes, donc la cible est inaccessible.
            for row in invalide['map'].values():
                for h in row.values():
                    h['buildings']=[b for b in h['buildings'] if b['playerId']!=1]
        elif motif=='sans_comptoir':
            j['buildings']['5']=0
        elif motif=='laboratoire_absent':
            q,r=map(str,offre['construction'][0])
            invalide['map'][q][r]['buildings']=[]
        elif motif=='piste_non_minimale':
            j['research'][offre['piste']]+=1
        avant=deepcopy(invalide)
        assert appliquer(invalide,g,offre) is None,(g,motif)
        assert invalide==avant,(g,motif)
    if race==12:
        p['buildings']['9']=1
        assert appliquer(d,g,offre) is not None,'Bescods : pouvoir indépendant de l’institut'
print('R-165/167/171/172 : quatre transitions, 19 rejets et immutabilité.')


# R-177 : les six tuiles de bricolage, et les offres périmées au rejeu.
for tuile in range(1,7):
    d,p=position(15)
    p.update(activeTinkerTokenId=tuile,hasUsedPiAction=0,gold=20,ore=10,knowledge=8,qic=8,power=[4,4,0,0])
    d['board']['roundNum']=2 if tuile<=3 else 4
    p['remainingTinkerTokens']=[t for t in range(1,7) if t!=tuile]
    offres={}
    analyze(d,offres,ignorer_alliances=True)
    variantes=[e for (g,_),e in offres.items() if g=='Bricolage']
    assert variantes,tuile
    assert all(e['tuile_bricolage']==tuile and e['action']==45 for e in variantes)
    offre=variantes[0]
    avant=deepcopy(d)
    suite,_=appliquer(d,'Bricolage',offre)
    assert suite['players']['1']['hasUsedPiAction'] and d==avant,tuile
    assert appliquer(suite,'Bricolage',offre) is None
    if tuile in (1,4):
        assert offre['construction'] and offre['construction'][1]==4
        assert suite['players']['1']['buildings']['4']==p['buildings']['4']-1
    else:
        assert not offre['construction']
    for motif in ('autre_faction','sans_institut','sans_tuile','autre_tuile','mauvaise_moitie','deja_utilise','sans_extension'):
        invalide=deepcopy(d)
        j=invalide['players']['1']
        if motif=='autre_faction':
            j['raceId']=3
        elif motif=='sans_institut':
            j['buildings']['9']=1
        elif motif=='sans_tuile':
            j['activeTinkerTokenId']=0
        elif motif=='autre_tuile':
            j['activeTinkerTokenId']=next(t for t in (range(1,4) if tuile<=3 else range(4,7)) if t!=tuile)
        elif motif=='mauvaise_moitie':
            invalide['board']['roundNum']=4 if tuile<=3 else 2
        elif motif=='deja_utilise':
            j['hasUsedPiAction']=1
        else:
            invalide['board']['config']['lostFleet']=False
        avant=deepcopy(invalide)
        assert appliquer(invalide,'Bricolage',offre) is None,(tuile,motif)
        assert invalide==avant,(tuile,motif)
        if motif!='autre_tuile':
            assert 'Bricolage' not in analyze(invalide,ignorer_alliances=True),(tuile,motif)
print('R-177 : six tuiles, six transitions, 42 refus au rejeu et immutabilité.')


# R-167 : portée payante, coexistence des satellites et phase de rejeu.
# Livret de base p. 11, 16, 20 ; FAQ officielle 14/11/2017 p. 1.
from analyse import distance
from objectifs import compteurs
d,p=position(8)
p.update(gold=0,ore=0,knowledge=0,qic=1,power=[0,0,0,0],techs=[],hasUsedPiAction=0)
p['research'][2]=0
cases=[h for row in d['map'].values() for h in row.values()]
origines=[h for h in cases if any(b['playerId']==1 and b['buildingId']>=3 for b in h['buildings'])]
vides=[h for h in cases if not h['planetType'] and not h['buildings']]
def dist_orig(h):
    return min(distance(h,a) for a in origines)
cible, relais=next((h,a) for h in vides if dist_orig(h)==2
                  for a in vides if dist_orig(a)==1 and distance(h,a)==1)
xy=(cible['q'],cible['r'])
satellite={'playerId':2,'buildingId':1,'isPartOfFed':1}
cible['buildings']=[satellite]
def offre_station(etat,coord):
    effets={}
    analyze(etat,effets,ignorer_alliances=True)
    return next((e for (famille,_),e in effets.items() if famille=='Institut Ivits'
                 and e['lieux']==frozenset({coord})),None)
offre=offre_station(d,xy)
assert offre and offre['cout']==(0,0,0,1,0,0,0) and not offre['offres']
avant=deepcopy(d)
suite,_=appliquer(d,'Institut Ivits',offre)
assert d==avant and suite['players']['1']['qic']==0
assert suite['players']['1']['hasUsedPiAction'] and suite['players']['2']==d['players']['2']
pieces=suite['map'][str(xy[0])][str(xy[1])]['buildings']
assert satellite in pieces and sum(b['playerId']==1 and b['buildingId']==3 for b in pieces)==1
station=next(b for b in pieces if b['playerId']==1)
assert structure_power(p,cible,station)==1
a,b=compteurs(d,'1')[0],compteurs(suite,'1')[0]
assert b[6]==a[6]+1 and b[2]==a[2] and b[3]==a[3] and b[5]==a[5]
for phase_illegale in ('stateChargePwr','stateExtraMineBuild','statePlaceLost','stateConvert'):
    invalide=deepcopy(d)
    invalide['gamestate']['name']=phase_illegale
    avant=deepcopy(invalide)
    assert appliquer(invalide,'Institut Ivits',offre) is None,phase_illegale
    assert invalide==avant
# Une autre action spéciale ne peut pas être combinée à celle de l'institut.
invalide=deepcopy(d)
assert appliquer(invalide,'Institut Ivits',{**offre,'action':14}) is None
assert invalide==d
# Pas de crédit fictif en QIC, ni de prix ancien après amélioration de portée.
sans=deepcopy(d);sans['players']['1']['qic']=0
assert offre_station(sans,xy) is None
assert appliquer(sans,'Institut Ivits',offre) is None
plus=deepcopy(d);plus['players']['1']['research'][2]=2
assert offre_station(plus,xy)['cout']==(0,)*7
assert appliquer(plus,'Institut Ivits',offre) is None
# Une station existante sert d'origine de navigation.
avec=deepcopy(sans)
avec['map'][str(relais['q'])][str(relais['r'])]['buildings']=[{'playerId':1,'buildingId':3,'isPartOfFed':0}]
offre_relais=offre_station(avec,xy)
assert offre_relais and offre_relais['cout']==(0,)*7
assert appliquer(avec,'Institut Ivits',offre_relais) is not None
# La case occupée par une station ne peut pas accueillir une seconde station.
occupe=deepcopy(d)
occupe['map'][str(xy[0])][str(xy[1])]['buildings'].append({'playerId':1,'buildingId':3,'isPartOfFed':0})
assert offre_station(occupe,xy) is None
assert appliquer(occupe,'Institut Ivits',offre) is None
print('R-167 : QIC payé, satellite adverse conservé, puissance 1, compteurs, origine station, rejets de phase, cumul et prix périmé.')

# R-167 : FAQ v1.0 p. 1 et extension p. 15, tech +1 de portée.
propre=deepcopy(d)
satellite_propre={'playerId':1,'buildingId':1,'isPartOfFed':1}
propre['map'][str(xy[0])][str(xy[1])]['buildings']=[satellite_propre]
offre_propre=offre_station(propre,xy)
assert offre_propre and offre_propre['cout']==(0,0,0,1,0,0,0)
avant=deepcopy(propre)
apres,_=appliquer(propre,'Institut Ivits',offre_propre)
assert propre==avant
assert satellite_propre in apres['map'][str(xy[0])][str(xy[1])]['buildings']
assert compteurs(apres,'1')[0][6]==compteurs(propre,'1')[0][6]+1
assert apres['players']['1']['qic']==0

tech=deepcopy(sans)
tech['players']['1']['techs']=[{'techId':41,'isCovered':0,'isActionUsed':0}]
offre_tech=offre_station(tech,xy)
assert offre_tech and offre_tech['cout']==(0,)*7
avant=deepcopy(tech)
assert appliquer(tech,'Institut Ivits',offre_tech) is not None
assert tech==avant
for tuiles in ([{'techId':41,'isCovered':1,'isActionUsed':0}],
               [{'techId':13,'coveredTechId':41,'isCovered':0,'isActionUsed':0}]):
    recouverte=deepcopy(tech)
    recouverte['players']['1']['techs']=tuiles
    assert offre_station(recouverte,xy) is None
    avant=deepcopy(recouverte)
    assert appliquer(recouverte,'Institut Ivits',offre_tech) is None
    assert recouverte==avant
    recouverte['players']['1']['qic']=1
    offre_payante=offre_station(recouverte,xy)
    assert offre_payante and offre_payante['cout']==(0,0,0,1,0,0,0)
    suite,_=appliquer(recouverte,'Institut Ivits',offre_payante)
    assert suite['players']['1']['qic']==0
print('R-167 complément : satellite propre, technologie de portée active et recouverte (deux représentations).')

# Base p. 10 et 16 ; appendice I p. 20-21 ; extension p. 13.
# Les actions personnelles sont des actions du tour, sans cumul de case partagée.
for race,g in [(6,'Institut Ambas'),(11,'Institut Firaks'),(12,'Bescods'),(17,'Institut Moweyds')]:
    etat,j=position(race)
    if race==11:
        case=next(h for row in etat['map'].values() for h in row.values()
                  if any(b['playerId']==1 and b['buildingId']==4 for b in h['buildings']))
        case['buildings'][0]['buildingId']=6
    effets={}
    analyze(etat,effets,ignorer_alliances=True)
    offre=next(e for (famille,_),e in effets.items() if famille==g and not e['incomplet'])
    assert not offre['action'],g
    avant=deepcopy(etat)
    assert appliquer(etat,g,offre) is not None,g
    assert etat==avant,g
    for phase_illegale in ('stateChargePwr','stateExtraMineBuild','statePlaceLost','stateConvert'):
        invalide=deepcopy(etat)
        invalide['gamestate']['name']=phase_illegale
        avant=deepcopy(invalide)
        assert appliquer(invalide,g,offre) is None,(g,phase_illegale)
        assert invalide==avant,(g,phase_illegale)
    assert not etat['board']['usedActions'][1]
    avant=deepcopy(etat)
    assert appliquer(etat,g,{**offre,'action':1}) is None,(g,'cumul action de puissance')
    assert etat==avant,g
print('R-165/171/172/179 : 4 transitions légales, 20 rejets de phase/cumul et immutabilité.')


# R-171 : la rétrogradation Firaks ne coûte aucune ressource.
etat,j=position(11)
j.update(gold=20,ore=10,knowledge=8,qic=8,hasUsedPiAction=0)
case=next(h for row in etat['map'].values() for h in row.values()
          if any(b['playerId']==1 and b['buildingId']==4 for b in h['buildings']))
next(b for b in case['buildings'] if b['playerId']==1 and b['buildingId']==4)['buildingId']=6
effets={}
analyze(etat,effets,ignorer_alliances=True)
offre=next(e for (g,_),e in effets.items() if g=='Institut Firaks' and not e['incomplet'])
assert tuple(offre['cout'])==(0,)*7
avant=deepcopy(etat)
assert appliquer(etat,'Institut Firaks',offre) is not None
assert etat==avant
for i in range(7):
    cout=[0]*7
    cout[i]=1
    assert appliquer(etat,'Institut Firaks',{**offre,'cout':tuple(cout)}) is None,('V74 Firaks tarif falsifié',i)
    assert etat==avant
print('R-171 V74 : gratuité nominale, sept coûts falsifiés refusés, immutabilité.')

# V74 : le tarif Firaks est nul et la recherche obligatoire si possible.
for extension in (False, True):
    etat,j=position(11)
    etat['board']['config']['lostFleet']=extension
    case=next(h for row in etat['map'].values() for h in row.values()
              if any(b['playerId']==1 and b['buildingId']==4 for b in h['buildings']))
    case['buildings'][0]['buildingId']=6
    choix={}
    analyze(etat,choix,ignorer_alliances=True)
    coup=next(e for (g,_),e in choix.items() if g=='Institut Firaks' and e['piste'] and not e['incomplet'])
    avant=deepcopy(etat)
    assert appliquer(etat,'Institut Firaks',coup) is not None
    for cout in ((1,0,0,0,0,0,0),(0,0,1,0,0,0,0)):
        assert appliquer(etat,'Institut Firaks',{**coup,'cout':cout}) is None, 'V74 tarif Firaks'
    assert appliquer(etat,'Institut Firaks',{**coup,'piste':0}) is None, 'V74 recherche omise'
    assert appliquer(etat,'Institut Firaks',{**coup,'piste':7}) is None, 'V74 piste invalide'
    assert etat==avant
print('V74 Firaks : tarif, choix de recherche et immutabilité.')

# V76 : Terraniens et Itars, choix importés de Gaia.
for race in (1,14):
    d,p=position(race)
    p.update(power=[8,2,1,3],gold=10,ore=5,knowledge=4,hasPassed=0)
    p['buildings']['9']=0
    d['gamestate'].update(name=f'stateGaiaRace{race}',args=[])
    offres={}
    analyze(d,offres,ignorer_alliances=True)
    avant=deepcopy(d)
    e=next(e for (g,_),e in offres.items() if g=='Phase Gaia' and not e['tech'])
    resultat=appliquer(d,'Phase Gaia',e)
    assert resultat is not None, ('V76 fin Gaia non rejouable',race)
    fin,_=resultat
    assert fin['players']['1']['power']==e['bols'][0].appliquer(p)['power']
    assert appliquer(fin,'Phase Gaia',e) is None
    assert appliquer(d,'Phase Gaia',{**e,'gains':{'minerai':99}}) is None
    assert d==avant
    if race==1:
        gain=next(e for (g,_),e in offres.items() if g=='Phase Gaia' and e['gains']=={'qic':1})
        fin,_=appliquer(d,'Phase Gaia',gain)
        assert fin['players']['1']['qic']==p['qic']+1
        assert fin['players']['1']['power']==[0,2,9,3]
    else:
        for i in range(2):
            offres={}
            analyze(d,offres,ignorer_alliances=True)
            achat=next(e for (g,_),e in offres.items() if g=='Phase Gaia' and e['tech'] and not e['incomplet'])
            avant=deepcopy(d)
            suite,_=appliquer(d,'Phase Gaia',achat)
            j=suite['players']['1']
            assert j['power'][0]==d['players']['1']['power'][0]-4
            assert any(t['techId']==achat['tech'] for t in j['techs'])
            assert appliquer(suite,'Phase Gaia',achat) is None
            assert d==avant
            d=suite
        assert d['players']['1']['power'][0]==0
print('V76 : Terraniens, retour Gaia, deux acquisitions Itars et immutabilité.')

# V78 témoin : choix individuel d'installation, distinct du tour normal (base p.7, extension p.7-8).
for race,phase_setup,piece in [(1,'stateSetupPlaceMine',4),(8,'stateSetupPlacePI',9),(15,'stateSetupPlacePI',9)]:
    d,p=position(race)
    p['buildings'][str(piece)]=max(1,p['buildings'][str(piece)])
    p['hasPassed']=0
    d['gamestate'].update(name=phase_setup,args=[])
    offres={}
    analyze(d,offres,ignorer_alliances=True)
    avant=deepcopy(d)
    choix=[e for (g,_),e in offres.items() if g=='Placement initial']
    assert choix, ('V78 choix initial absent',race)
    assert all(e['construction'] is not None for e in choix), ('V78 cible initiale absente',race)
    e=choix[0]
    assert appliquer(d,'Placement initial',e) is not None, ('V78 placement initial non rejouable',race)
    assert d==avant

# V78 complément : 18 factions, pose individuelle gratuite et consommation unique.
for race in range(1,19):
    d,p=position(race)
    piece=9 if race in (8,15) else 4
    p['buildings'][str(piece)]=1 if piece==9 else 8
    phase_setup='stateSetupPlacePI' if piece==9 else 'stateSetupPlaceMine'
    d['gamestate'].update(name=phase_setup,args=[])
    d['map']={'0':{'0':{'q':0,'r':0,'planetType':HOME[race],'tileNum':1,'buildings':[]}},
              '1':{'0':{'q':1,'r':0,'planetType':1 if HOME[race]!=1 else 2,'tileNum':1,'buildings':[]}},
              '2':{'0':{'q':2,'r':0,'planetType':HOME[race],'tileNum':1,'buildings':[
                  {'playerId':2,'buildingId':4,'isPartOfFed':0}]}}}
    d['income']={'1':[0,0,0,0,[],[],[],0]}
    avant=deepcopy(d)
    offres={}
    analyze(d,offres,ignorer_alliances=True)
    e,=offres.values()
    assert e['construction']==((0,0),piece) and not any(e['cout']) and not e['offres']
    suite,trace=appliquer(d,'Placement initial',e)
    assert suite['map']['0']['0']['buildings']==[{'playerId':1,'buildingId':piece,'isPartOfFed':0}]
    j=suite['players']['1']
    assert j['buildings'][str(piece)]==p['buildings'][str(piece)]-1
    assert all(j[k]==p[k] for k in ('gold','ore','knowledge','qic','score','power','techs','research'))
    assert suite['players']['2']==d['players']['2'] and suite['board']==d['board']
    assert suite['income']['1'][1]==int(piece==4)
    assert appliquer(suite,'Placement initial',e) is None
    for faux in ({**e,'cout':(1,0,0,0,0,0,0)},{**e,'construction':((1,0),piece)},{**e,'construction':((2,0),piece)}):
        assert appliquer(d,'Placement initial',faux) is None
    assert d==avant
    p['buildings'][str(piece)]=0
    assert not analyze(d).get('Placement initial') and appliquer(d,'Placement initial',e) is None
print('V78 : 18 poses individuelles, stocks, revenus, gratuité, refus et immutabilité.')


# V80 — base p. 10, 13, 14 et 16 : un tour normal est requis.
# Réutiliser des offres nominales sur un état dont seule la phase change.
phases_hors_tour=('stateChargePwr','stateGainTech','stateResearchAdv',
                  'stateIncomeChoice','stateGaiaRace1','stateExtraMineBuild',
                  'statePlaceLost','stateConvert')
acceptes=[]
def verifier_phase_principale(etat,groupe,offre):
    avant=deepcopy(etat)
    assert appliquer(etat,groupe,offre) is not None, ('V80 offre nominale',groupe)
    assert etat==avant
    for phase in phases_hors_tour:
        autre={**etat,'gamestate':{**etat['gamestate'],'name':phase}}
        copie=deepcopy(autre)
        if appliquer(autre,groupe,offre) is not None:
            acceptes.append((groupe,phase))
        assert autre==copie, ('V80 mutation',groupe,phase)

def carte_v80(batiments):
    return {str(q):{'0':dict(q=q,r=0,tileNum=1,planetType=int(bool(b)),
                buildings=[dict(playerId=1,buildingId=b,isPartOfFed=0)] if b else [])}
            for q,b in enumerate(batiments)}

etat,j=position(1)
j.update(gold=30,ore=15,knowledge=4,qic=4,hasPassed=0,techs=[],fedTiles=[],
         research=[0]*7,buildings={'4':7,'5':3,'6':2,'7':1,'8':1,'9':1})
etat['map']=carte_v80([4,5,6])
etat['board']['lostFleet']['ships']=[]
choix={}
analyze(etat,choix,ignorer_alliances=True)
for groupe in ('Amélioration','Laboratoire','Institut','Académie','Passer'):
    e=next(e for (g,_),e in choix.items() if g==groupe and not e['incomplet']
           and e['tech']!=40 and (g=='Passer' or e['construction']))
    verifier_phase_principale(etat,groupe,e)

j.update(power=[0,14,0,0],buildings={'4':7,'5':4,'6':3,'7':0,'8':1,'9':0})
etat['board']['availFedTokens']=[0,0,1,0,0,0,0]
for groupe,batiments in [('Alliance sans satellite',[9,7,4]),
                         ('Alliance avec satellites',[9,7,0,4])]:
    etat['map']=carte_v80(batiments)
    choix={}
    analyze(etat,choix,alliances_seules=True)
    e=next(e for (g,_),e in choix.items() if g==groupe and not e['incomplet'])
    verifier_phase_principale(etat,groupe,e)
# Ivits : une extension d'alliance constitue également une action principale.
j.update(raceId=8,qic=1,fedTiles=[{'fedTokenId':1,'isGreen':0}],
         buildings={'4':8,'5':2,'6':3,'7':0,'8':0,'9':0})
etat['map']=carte_v80([9,7,8,5,5,3])
etat['map']['5']['0']['planetType']=0
for colonne in etat['map'].values():
    for piece in colonne['0']['buildings']:
        piece['isPartOfFed']=1
choix={}
analyze(etat,choix,alliances_seules=True)
e=next(e for (g,_),e in choix.items() if g=='Agrandir l’alliance Ivits' and not e['incomplet'])
verifier_phase_principale(etat,'Agrandir l’alliance Ivits',e)
assert not acceptes, ('V80 actions principales hors tour acceptées',acceptes)
print('V80 : 8 actions principales nominales, 64 refus hors tour, immutabilité.')

# V81 : pouvoirs gratuits des Ambas et Bescods (base, appendice I p. 20-21).
# Les offres sont générées avec un tarif nul et ne doivent pas être payantes
# lorsqu'elles sont rejouées sur un état qui dispose des ressources.
erreurs_v81=[]
for race,g in ((6,'Institut Ambas'),(12,'Bescods')):
    d,p=position(race)
    d['board']['config']['lostFleet']=True
    p.update(gold=20,ore=10,knowledge=8,qic=8,hasUsedPiAction=0)
    offres={}
    analyze(d,offres,ignorer_alliances=True)
    offre=next(e for (famille,_),e in offres.items() if famille==g and not e['incomplet'])
    avant=deepcopy(d)
    assert tuple(offre['cout'])==(0,)*7 and appliquer(d,g,offre) is not None,g
    for i in range(4):
        cout=[0]*7
        cout[i]=1
        if appliquer(d,g,{**offre,'cout':tuple(cout)}) is not None:
            erreurs_v81.append((g,i))
        assert d==avant,g
assert not erreurs_v81,('V81 coûts illicites',erreurs_v81)
print('V81 : deux transitions gratuites, huit rejets de coût et immutabilité.')

# V82 : extension p.13, anneau et actions de gain de bricolage sans coût.
indus=[]
for race,g,tuile in [(17,'Institut Moweyds',0)]+[(15,'Bricolage',t) for t in (2,3,5,6)]:
    etat,j=position(race)
    j.update(activeTinkerTokenId=tuile,hasUsedPiAction=0,gold=10,ore=6,knowledge=4,qic=4,power=[4,4,0,0])
    j['buildings']['9']=0
    etat['board']['config']['lostFleet']=True
    etat['board']['roundNum']=2 if tuile<=3 else 4
    choix={}
    analyze(etat,choix,ignorer_alliances=True)
    offre=next(e for (famille,_),e in choix.items() if famille==g and not e['incomplet'])
    avant=deepcopy(etat)
    assert tuple(offre['cout'])==(0,)*7 and appliquer(etat,g,offre) is not None,(g,tuile)
    for i in range(4):
        cout=[0]*7
        cout[i]=1
        if appliquer(etat,g,{**offre,'cout':tuple(cout)}) is not None:
            indus.append((g,tuile,i))
        assert etat==avant,(g,tuile,i)
assert not indus,('V82 coûts indus',indus)
print('V82 : cinq pouvoirs gratuits, vingt refus de coûts et immutabilité.')


# V84 : échange Ambas (base p.20) et anneau Moweyds (extension p.13).
# Les effets sur la carte ne sont ni une construction ni une récompense immédiate.
falsifications = []
for race, famille in ((6,'Institut Ambas'),(17,'Institut Moweyds')):
    etat,j = position(race)
    etat['board']['config']['lostFleet']=True
    j.update(gold=15,ore=6,knowledge=4,qic=4,power=[0,5,0,0],hasUsedPiAction=0)
    offres = {}
    analyze(etat,offres,ignorer_alliances=True)
    offre = next(e for (g,_),e in offres.items() if g==famille and not e['incomplet'])
    avant=deepcopy(etat)
    suite,trace=appliquer(etat,famille,offre,indice_paiement=0)
    assert not trace
    assert suite['players']['1']['score']==j['score']
    assert suite['players']['1']['power']==j['power']
    assert all(suite['players'][k]==etat['players'][k] for k in etat['players'] if k!='1')
    for champ, valeur in (('pv',7),('gains',{'credits':4}),('charge',2),
                          ('jetons_i',1),('jetons_iii',1),('offres',{'2':3})):
        if appliquer(etat,famille,{**offre,champ:valeur},indice_paiement=0) is not None:
            falsifications.append((famille,champ))
        assert etat==avant
assert not falsifications, ('V84 effets illicites', falsifications)
print('V84 : deux pouvoirs sans gain direct, douze effets falsifiés rejetés, immutabilité.')


# V86 : une station Ivits n'est pas une structure (base p.20).
# Elle peut coûter des QIC de portée, mais ne déclenche pas de charge adverse.
etat,j=position(8)
etat['board']['config']['lostFleet']=True
j.update(gold=15,ore=6,knowledge=4,qic=4,power=[0,5,0,0],techs=[],hasUsedPiAction=0)
j['research'][2]=0
offres={}
analyze(etat,offres,ignorer_alliances=True)
offre=next(e for (g,_),e in offres.items() if g=='Institut Ivits'
           and e['cout']==(0,0,0,1,0,0,0) and not e['incomplet'])
avant=deepcopy(etat)
assert not offre['pv'] and not offre['gains'] and not offre['offres']
suite,trace=appliquer(etat,'Institut Ivits',offre,indice_paiement=0)
assert suite['players']['1']['qic']==j['qic']-1 and not trace
assert suite['players']['1']['score']==j['score']
assert suite['players']['1']['power']==j['power']
assert all(suite['players'][k]==etat['players'][k] for k in etat['players'] if k!='1')
indus_v86=[]
for champ,valeur in (('pv',7),('gains',{'credits':4}),('charge',2),
                     ('jetons_i',1),('jetons_iii',1),('offres',{'2':3})):
    if appliquer(etat,'Institut Ivits',{**offre,champ:valeur},indice_paiement=0) is not None:
        indus_v86.append(champ)
    assert etat==avant
assert not indus_v86,('V86 effets illicites station Ivits',indus_v86)
print('V86 : station avec portée payante, six effets illicites refusés, immutabilité.')

# V88 — base p. 21 : avancer en recherche n'est pas gagner une technologie.
from objectifs import technologies
for race,groupe in ((11,'Institut Firaks'),(12,'Bescods')):
    d,p=position(race)
    p.update(research=[0]*7,techs=[],hasUsedPiAction=0,gold=20,ore=10,knowledge=8,qic=8)
    d['board']['config']['lostFleet']=True
    if race==11:
        case=next(h for row in d['map'].values() for h in row.values()
                  if any(b['playerId']==1 and b['buildingId']==4 for b in h['buildings']))
        next(b for b in case['buildings'] if b['playerId']==1 and b['buildingId']==4)['buildingId']=6
    offres={}
    analyze(d,offres,ignorer_alliances=True)
    tuiles=technologies(d,'1')[0]
    offre,tuile=next((e,t) for (g,_),e in offres.items() if g==groupe and e['piste'] and not e['incomplet']
                     for t,c,tracks in tuiles if c is None and e['piste'] in tracks and t!=40)
    avant=deepcopy(d)
    nominal=appliquer(d,groupe,offre,indice_paiement=0)
    assert nominal is not None and nominal[0]['players']['1']['techs']==[]
    assert nominal[0]['players']['1']['research'][offre['piste']]==1
    assert appliquer(d,groupe,{**offre,'tech':tuile},indice_paiement=0) is None, ('V88 technologie non autorisée',groupe,tuile)
    assert d==avant
print('V88 : deux progressions de faction sans acquisition de technologie, immutabilité.')

# V90 — base p. 21 : Bescods, une progression sans construction ;
# base p. 20 / extension p. 13 : échange et anneau sans progression scientifique.
erreurs_v90=[]
for race,groupe in ((12,'Bescods'),(6,'Institut Ambas'),(17,'Institut Moweyds')):
    d,p=position(race)
    d['board']['config']['lostFleet']=True
    p.update(research=[0]*7,techs=[],hasUsedPiAction=0,gold=20,ore=10,knowledge=8,qic=8)
    offres={}
    analyze(d,offres,ignorer_alliances=True)
    offre=next(e for (g,_),e in offres.items() if g==groupe and not e['incomplet'])
    avant=deepcopy(d)
    nominal=appliquer(d,groupe,offre,indice_paiement=0)
    assert nominal is not None, ('V90 offre nominale',groupe)
    if race==12:
        mine=next(h for row in d['map'].values() for h in row.values()
                  if h['planetType']!=10 and any(b['playerId']==1 and b['buildingId']==4 for b in h['buildings']))
        modifie={**offre,'construction':((mine['q'],mine['r']),5)}
    else:
        modifie={**offre,'piste':1}
    if appliquer(d,groupe,modifie,indice_paiement=0) is not None:
        erreurs_v90.append(groupe)
    assert d==avant,groupe
assert not erreurs_v90,('V90 cumul interdit accepté',erreurs_v90)
print('V90 : trois actions nominales, refus des cumuls interdits, immutabilité.')

# V92 — extension p. 2/13 : une action de tuile de bricolage octroie uniquement
# la récompense imprimée, sans gain ou charge supplémentaire.
indus_v92=[]
for tuile,charge,gains in ((2,4,{}),(3,0,{'qic':1}),(5,0,{'connaissance':3}),(6,0,{'qic':2})):
    etat,j=position(15)
    etat['board']['config']['lostFleet']=True
    etat['board']['roundNum']=2 if tuile<=3 else 4
    j.update(activeTinkerTokenId=tuile,hasUsedPiAction=0,gold=10,ore=6,knowledge=4,qic=4,power=[4,4,0,0])
    j['buildings']['9']=0
    offres={}
    analyze(etat,offres,ignorer_alliances=True)
    offre=next(e for (g,_),e in offres.items() if g=='Bricolage' and not e['incomplet'])
    avant=deepcopy(etat)
    assert offre['charge']==charge and offre['gains']==gains
    suite,trace=appliquer(etat,'Bricolage',offre,indice_paiement=0)
    assert not trace and suite['players']['1']['score']==j['score']
    assert suite['players']['1']['qic']==j['qic']+gains.get('qic',0)
    assert suite['players']['1']['knowledge']==j['knowledge']+gains.get('connaissance',0)
    assert suite['players']['1']['power']==offre['bols'][0].appliquer(j)['power'] if charge else suite['players']['1']['power']==j['power']
    for champ,valeur in (('charge',charge+1),('gains',{**gains,'credits':1}),('pv',7),
                         ('jetons_i',1),('jetons_iii',1),('offres',{'2':3})):
        if appliquer(etat,'Bricolage',{**offre,champ:valeur},indice_paiement=0) is not None:
            indus_v92.append((tuile,champ))
        assert etat==avant
assert not indus_v92,('V92 effets de bricolage indus',indus_v92)
print('V92 : quatre récompenses nominales de bricolage, 24 effets indus refusés, immutabilité.')

# V94 — base p. 20 : une station spatiale est une action personnelle distincte.
d,p=position(8)
p['buildings']['9']=0
p['buildings']['5']=max(1,p['buildings']['5'])
p.update(hasUsedPiAction=0,hasPassed=0,research=[0,0,1,0,0,0,0],qic=8)
d['gamestate'].update(name='statePlayerTurn',args=[])
offres={}
analyze(d,offres,ignorer_alliances=True)
station=next(e for (g,_),e in offres.items() if g=='Institut Ivits')
avant=deepcopy(d)
nominal=appliquer(d,'Institut Ivits',station)
assert nominal is not None and nominal[0]['players']['1']['research']==p['research']
mine=next(h for row in d['map'].values() for h in row.values()
          if h['planetType']!=10 and any(str(b['playerId'])=='1' and b['buildingId']==4 for b in h['buildings']))
variantes={'recherche':{**station,'piste':1},
           'construction':{**station,'construction':((mine['q'],mine['r']),5)}}
acceptes=[nom for nom,coup in variantes.items() if appliquer(d,'Institut Ivits',coup) is not None]
assert d==avant
assert not acceptes, ('V94 station Ivits avec action supplémentaire',acceptes)
print('V94 : station Ivits nominale, deux cumuls refusés et immutabilité.')


# V96, extension p. 2 et 13 : une tuile de bricolage ne fournit
# jamais de progression de recherche ni de technologie.
from objectifs import technologies
acceptes=[]
for tuile in range(1,7):
    d,p=position(15)
    p.update(activeTinkerTokenId=tuile,hasUsedPiAction=0,gold=20,ore=10,knowledge=8,qic=8,power=[4,4,0,0])
    d['board']['roundNum']=2 if tuile<=3 else 4
    p['remainingTinkerTokens']=[t for t in range(1,7) if t!=tuile]
    offres={}
    analyze(d,offres,ignorer_alliances=True)
    e=next(e for (g,_),e in offres.items() if g=='Bricolage' and not e['incomplet'])
    avant=deepcopy(d)
    assert appliquer(d,'Bricolage',e) is not None,tuile
    piste=next(i for i in range(1,7) if p['research'][i]<4)
    t,c,tracks=next((t,c,tracks) for t,c,tracks in technologies(d,'1')[0] if not c and tracks)
    mutations={'recherche':{'piste':piste},
               'technologie':{'tech':t,'cover':c,'piste':next(iter(tracks))}}
    for nom,modif in mutations.items():
        if appliquer(d,'Bricolage',{**e,**modif}) is not None:
            acceptes.append((tuile,nom))
        assert d==avant,tuile
assert not acceptes, ('V96 bricolage, effets cumules acceptes',acceptes)
print('V96 : six offres nominales, douze cumuls recherche/technologie refuses, immutabilite.')

# V98 — base p.20 / extension p.13 : les trois actions personnelles
# n'autorisent aucune acquisition de technologie, même sans recherche.
from objectifs import technologies
acceptes_v98=[]
for race,groupe in ((6,'Institut Ambas'),(8,'Institut Ivits'),(17,'Institut Moweyds')):
    d,p=position(race)
    d['board']['config']['lostFleet']=True
    d['gamestate'].update(name='statePlayerTurn',args=[])
    p.update(research=[0]*7,techs=[],hasUsedPiAction=0,hasPassed=0,gold=20,ore=10,knowledge=8,qic=8)
    p['buildings']['9']=0
    offres={}
    analyze(d,offres,ignorer_alliances=True)
    offre=next(e for (g,_),e in offres.items() if g==groupe and not e['incomplet'])
    avant=deepcopy(d)
    nominal=appliquer(d,groupe,offre,indice_paiement=0)
    assert nominal is not None and nominal[0]['players']['1']['techs']==[],groupe
    tech=next(t for t,c,tracks in technologies(d,'1')[0] if not c and 0 in tracks and t!=40)
    resultat=appliquer(d,groupe,{**offre,'tech':tech,'cover':None,'piste':0},indice_paiement=0)
    if resultat is not None:
        assert any(t['techId']==tech for t in resultat[0]['players']['1']['techs']),groupe
        acceptes_v98.append(groupe)
    assert d==avant,groupe
assert not acceptes_v98,('V98 acquisitions indues sans recherche',acceptes_v98)
print('V98 : trois actions nominales, trois acquisitions indues refusées, immutabilité.')


# V104 — base p.20 / extension p.13 : l'échange et l'anneau
# ne sont pas une amélioration gratuite sur un autre hexagone.
acceptes_v104=[]
for race,groupe in ((6,'Institut Ambas'),(17,'Institut Moweyds')):
    d,p=position(race)
    d['board']['config']['lostFleet']=True
    d['gamestate'].update(name='statePlayerTurn',args=[])
    p.update(research=[0]*7,techs=[],hasUsedPiAction=0,hasPassed=0,gold=20,ore=10,knowledge=8,qic=8)
    p['buildings']['9']=0
    p['buildings']['6']=max(1,p['buildings']['6'])
    comptoir=next(h for row in d['map'].values() for h in row.values()
                  if h['planetType']!=10 and any(str(b['playerId'])=='1' and b['buildingId']==5 for b in h['buildings']))
    coord=(comptoir['q'],comptoir['r'])
    offres={}
    analyze(d,offres,ignorer_alliances=True)
    offre=next(e for (g,_),e in offres.items() if g==groupe and not e['incomplet']
               and e.get('anneau')!=coord and coord not in e['lieux'])
    avant=deepcopy(d)
    nominal=appliquer(d,groupe,offre,indice_paiement=0)
    assert nominal is not None,('V104 action nominale',groupe)
    assert nominal[0]['players']['1']['buildings']==p['buildings']
    modifie={**offre,'construction':(coord,6)}
    resultat=appliquer(d,groupe,modifie,indice_paiement=0)
    if resultat is not None:
        case=resultat[0]['map'][str(coord[0])][str(coord[1])]
        assert any(str(b['playerId'])=='1' and b['buildingId']==6 for b in case['buildings']),groupe
        acceptes_v104.append(groupe)
    assert d==avant,groupe
assert not acceptes_v104,('V104 ameliorations gratuites cumulees',acceptes_v104)
print('V104 : deux pouvoirs nominaux, deux ameliorations gratuites refusees, immutabilite.')

# V114 : extension p.13, Moweyds ; base p.16, action 7.
# Un anneau ne peut être greffé sur une recherche ou un passage,
# même si le joueur dispose de son pouvoir, ni par une autre faction.
acceptes_v114=[]
for race_v114 in (1,17):
    d_v114,p_v114=position(race_v114)
    d_v114['gamestate'].update(name='statePlayerTurn',args=[])
    d_v114['board'].update(roundNum=3,availBoosters=[3,9,13])
    p_v114.update(hasPassed=0,hasUsedPiAction=0,boosterId=7,knowledge=15)
    p_v114['buildings']['9']=0
    cible_v114=next(h for row in d_v114['map'].values() for h in row.values()
                    if h['planetType'] and any(str(b['playerId'])=='1' and b['buildingId']>=4
                       and not b.get('hasRing') for b in h['buildings']))
    xy_v114=(cible_v114['q'],cible_v114['r'])
    effets_v114={}
    analyze(d_v114,effets_v114,ignorer_alliances=True)
    avant_v114=deepcopy(d_v114)
    for groupe_v114 in ('Passer','Recherche'):
        e_v114=next(e for (g,_),e in effets_v114.items() if g==groupe_v114)
        assert not e_v114['anneau']
        assert appliquer(d_v114,groupe_v114,e_v114,indice_paiement=0) is not None, (race_v114,groupe_v114,'nominal')
        res_v114=appliquer(d_v114,groupe_v114,{**e_v114,'anneau':xy_v114},indice_paiement=0)
        if res_v114 is not None:
            case_v114=res_v114[0]['map'][str(xy_v114[0])][str(xy_v114[1])]
            assert any(b.get('hasRing') for b in case_v114['buildings'] if str(b['playerId'])=='1')
            acceptes_v114.append((race_v114,groupe_v114))
        assert d_v114==avant_v114
assert not acceptes_v114, ('V114 anneaux hors action Moweyds',acceptes_v114)
print('V114 : quatre actions nominales, quatre refus de pose parasite, immutabilite.')


# V121 : diagnostic de l'assertion historique verifier_transitions.py:72.
# Base p.10,21 : le choix Itars est facultatif, répétable pour 4 jetons.
# Séparer les transitions légales de la sélection heuristique de report.py.
from report import resoudre_gaia
from evaluation import evaluation

historique=deepcopy(sample)
pid_h=str(historique['gamestate']['active_player'])
joueur_h=historique['players'][pid_h]
joueur_h.update(raceId=14,power=[8,0,0,0],knowledge=0,gold=0,qic=0,ore=0,
                 techs=[],score=0,research=[0,3,3,3,3,3,3])
joueur_h['buildings']['9']=0
avant_h=deepcopy(historique)
importe=deepcopy(historique)
importe['gamestate'].update(name='stateGaiaRace14',args=[])
for restant in (8,4):
    choix={}
    analyze(importe,choix,ignorer_alliances=True)
    avant=deepcopy(importe)
    fin_offre=next(e for (g,_),e in choix.items() if g=='Phase Gaia' and not e['tech'])
    fin,_=appliquer(importe,'Phase Gaia',fin_offre)
    assert fin['players'][pid_h]['power'][0]==0
    assert fin['players'][pid_h]['power'][1]==importe['players'][pid_h]['power'][1]+restant
    achats=[e for (g,_),e in choix.items() if g=='Phase Gaia' and e['tech'] and not e['incomplet']]
    valides=[]
    for e in achats:
        resultat=appliquer(importe,'Phase Gaia',e)
        if resultat is None:
            continue
        suite,_=resultat
        assert suite['players'][pid_h]['power'][0]==restant-4
        assert len(suite['players'][pid_h]['techs'])==len(importe['players'][pid_h]['techs'])+1
        valides.append(suite)
    assert valides, ('V121 aucune technologie légale',restant)
    assert importe==avant
    print('V121 Itars',restant,'jetons :',len(achats),'offres,',len(valides),'rejeux légaux ; arrêt facultatif légal.',flush=True)
    # Comparer la même convention que report.py : rendre les jetons non dépensés.
    from dataclasses import replace
    from puissance import Bols
    def valeur_retour(etat):
        j=etat['players'][pid_h]
        b=Bols.joueur(j)
        rendu=replace(b,gaia=0,i=b.i+b.gaia).appliquer(j)
        return evaluation({**etat,'players':{**etat['players'],pid_h:rendu}},pid_h)
    stop=evaluation(fin,pid_h)
    meilleur=max(valeur_retour(s) for s in valides)
    print('V121 valeur',restant,'jetons : arrêt=',round(stop,6),
          'meilleur achat=',round(meilleur,6),'delta=',round(meilleur-stop,6),flush=True)
    importe=max(valides,key=valeur_retour)
assert len(importe['players'][pid_h]['techs'])==2
assert importe['players'][pid_h]['power'][0]==0
assert historique==avant_h
projection=resoudre_gaia(historique,pid_h)
print('V121 report historique :',len(projection['players'][pid_h]['techs']),
      'technologies retenues, power=',projection['players'][pid_h]['power'],
      'note=',evaluation(projection,pid_h),' ; deux acquisitions manuelles légales.',
      flush=True)
assert historique==avant_h

# V125 : base p. 21, institut des Géodens : +3 connaissances uniquement
# au premier type colonisé, pas pour un type déjà acquis avant l'institut.
d,p=position(9)
d['board']['config']['lostFleet']=True
d['gamestate'].update(name='statePlayerTurn',active_player='1',args=[])
p.update(gold=30,ore=15,knowledge=0,qic=8,hasPassed=0,techs=[],artifacts=[],power=[0,0,0,0])
p['buildings']['9']=0
p['buildings']['4']=5
p['research'][1]=3
d['map']={str(x):{'0':{'q':x,'r':0,'planetType':pt,'tileNum':1,'buildings':pieces}}
          for x,pt,pieces in ((0,3,[{'playerId':1,'buildingId':9,'isPartOfFed':0}]),
                              (1,2,[]),(2,2,[]),(3,3,[]))}
def mine_v125(etat,x):
    effets={}
    analyze(etat,effets,ignorer_alliances=True)
    return next(e for (g,_),e in effets.items() if g=='Mine ordinaire'
                and e['construction']==((x,0),4))
avant=deepcopy(d)
premiere=mine_v125(d,1)
assert premiere['gains'].get('connaissance',0)==3
assert mine_v125(d,3)['gains'].get('connaissance',0)==0
ancienne=mine_v125(d,2)
assert ancienne['gains'].get('connaissance',0)==3
# Le coût de portée pourrait changer : rendre la portée suffisante avant
# la génération, de sorte que le seul écart soit le gain conditionnel.
p['research'][2]=4
ancienne=mine_v125(d,2)
premiere=mine_v125(d,1)
avant=deepcopy(d)
suite,_=appliquer(d,'Mine ordinaire',premiere,indice_paiement=0)
assert suite['players']['1']['knowledge']==3 and d==avant
fraiche=mine_v125(suite,2)
assert fraiche['gains'].get('connaissance',0)==0 and ancienne['cout']==fraiche['cout']
avant_suite=deepcopy(suite)
nominal=appliquer(suite,'Mine ordinaire',fraiche,indice_paiement=0)
assert nominal is not None and nominal[0]['players']['1']['knowledge']==3
perime=appliquer(suite,'Mine ordinaire',ancienne,indice_paiement=0)
assert perime is None or perime==nominal, ('V125 bonus Géodens répété',None if perime is None else perime[0]['players']['1']['knowledge'])
assert suite==avant_suite
print('V125 : premier type Géodens, type préexistant, offre périmée et immutabilité.',flush=True)

# Un gain omis ou falsifié n'est pas non plus une offre valide.
assert appliquer(d,'Mine ordinaire',{**premiere,'gains':{}},indice_paiement=0) is None
sans=deepcopy(d)
sans['players']['1']['buildings']['9']=1
sans['map']['0']['0']['buildings'][0]['buildingId']=5
sans_avant=deepcopy(sans)
sans_gain=mine_v125(sans,1)
assert sans_gain['gains'].get('connaissance',0)==0
assert appliquer(sans,'Mine ordinaire',premiere,indice_paiement=0) is None
assert appliquer(sans,'Mine ordinaire',sans_gain,indice_paiement=0) is not None
assert sans==sans_avant and d==avant
print('V125 : gain omis, institut absent, mine valide sans bonus.',flush=True)


# V128 : extension p. 13, institut des Darkaniens, premier secteur uniquement.
erreurs_v128=[]
for secteur in (2,204,104):
    d,p=position(16)
    d['board']['config']['lostFleet']=True
    d['gamestate'].update(name='statePlayerTurn',active_player='1',args=[])
    p.update(gold=20,ore=15,knowledge=0,qic=8,hasPassed=0,techs=[],artifacts=[],power=[0,0,0,0])
    p['buildings']['9']=0
    p['buildings']['4']=5
    p['research'][1]=3
    p['research'][2]=4
    d['board']['roundBonus'][d['board']['roundNum']]=4
    d['map']={str(x):{'0':{'q':x,'r':0,'planetType':pt,'tileNum':sec,'buildings':pieces}}
              for x,pt,sec,pieces in ((0,11,1,[{'playerId':1,'buildingId':9,'isPartOfFed':0}]),
                                      (1,2,secteur,[]),(2,2,secteur,[]))}
    def mine_v128(etat,x):
        effets={}
        analyze(etat,effets,ignorer_alliances=True)
        return next(e for (g,_),e in effets.items() if g=='Mine ordinaire'
                    and e['construction']==((x,0),4))
    attendu={'credits':2,'connaissance':1} if secteur!=104 else {}
    premiere=mine_v128(d,1)
    ancienne=mine_v128(d,2)
    assert premiere['gains']==ancienne['gains']==attendu
    avant=deepcopy(d)
    nominal=appliquer(d,'Mine ordinaire',premiere,indice_paiement=0)
    assert nominal is not None and d==avant
    suite,_=nominal
    fraiche=mine_v128(suite,2)
    assert fraiche['gains']=={} and ancienne['cout']==fraiche['cout']
    avant_suite=deepcopy(suite)
    normal=appliquer(suite,'Mine ordinaire',fraiche,indice_paiement=0)
    assert normal is not None
    perime=appliquer(suite,'Mine ordinaire',ancienne,indice_paiement=0)
    if secteur!=104 and perime is not None and perime!=normal:
        erreurs_v128.append(('secteur déjà colonisé',secteur,perime[0]['players']['1']['knowledge']))
    if secteur==104:
        assert perime==normal
    falsifie={**premiere,'gains':{} if attendu else {'credits':2,'connaissance':1}}
    if appliquer(d,'Mine ordinaire',falsifie,indice_paiement=0) is not None:
        erreurs_v128.append(('gain falsifié',secteur))
    assert d==avant and suite==avant_suite
assert not erreurs_v128, ('V128',erreurs_v128)
print('V128 : six mines nominales, secteurs ordinaires/lointains/intercalaires, cinq contrôles de rejeu et immutabilité.',flush=True)


# V129 : extension p. 15, appendice VII et base p. 21 : les artefacts
# 1/2 comptent comme une mine, sans secteur ni prime proto de 6 PV.
erreurs_v129=[]
for art in (1,2):
    for race in (9,16):
        d,p=position(race)
        d['board']['config']['lostFleet']=True
        d['gamestate'].update(name='statePlayerTurn',active_player='1',args=[])
        p.update(gold=20,ore=15,knowledge=0,qic=8,hasPassed=0,techs=[],artifacts=[],power=[0,0,0,10])
        p['buildings']['9']=0
        p['buildings']['4']=5
        p['numAvailGaiaformers']=2
        p['research'][1]=3
        p['research'][2]=4
        d['board']['roundBonus'][d['board']['roundNum']]=12
        navire=next(v for v in d['board']['lostFleet']['ships'] if v['type']==18)
        navire.update(playerIds=[1],availArtifacts=[art])
        d['map']={str(x):{'0':{'q':x,'r':0,'planetType':pt,'tileNum':sec,'buildings':pieces}}
                  for x,pt,sec,pieces in ((0,3,1,[{'playerId':1,'buildingId':9,'isPartOfFed':0}]),
                                          (1,art+10,2,[]),(2,18,104,[]))}
        def offres_v129(etat):
            effets={}
            analyze(etat,effets,ignorer_alliances=True)
            return effets
        effets=offres_v129(d)
        artefact=next(e for (g,_),e in effets.items() if g=='Artefact' and e['artefact']==art)
        mine=next(e for (g,_),e in effets.items() if g=='Mine ordinaire' and e['construction']==((1,0),4))
        attendu={'connaissance':3} if race==9 else {}
        assert artefact['gains']==attendu and artefact['pv']==10, (race,art,artefact['gains'],artefact['pv'])
        avant=deepcopy(d)
        resultat=appliquer(d,'Artefact',artefact,indice_paiement=0)
        assert resultat is not None and d==avant
        suite,_=resultat
        assert art in suite['players']['1']['artifacts']
        assert suite['map']==d['map']
        assert suite['players']['1']['knowledge']==(3 if race==9 else 0)
        assert suite['players']['1']['gold']==p['gold']
        assert appliquer(suite,'Artefact',artefact,indice_paiement=0) is None
        if race!=9:
            continue
        # Le choix artefact reste disponible après une mine du même type,
        # mais la prime Géodens et la prime de manche ne sont plus dues.
        apres_mine,_=appliquer(d,'Mine ordinaire',mine,indice_paiement=0)
        fraiche=next(e for (g,_),e in offres_v129(apres_mine).items() if g=='Artefact' and e['artefact']==art)
        assert fraiche['gains']=={} and fraiche['pv']==7
        correct=appliquer(apres_mine,'Artefact',fraiche,indice_paiement=0)
        assert correct is not None
        ancien=appliquer(apres_mine,'Artefact',artefact,indice_paiement=0)
        if ancien is not None and ancien!=correct:
            erreurs_v129.append(('artefact après mine',art))
        falsifie={**artefact,'gains':{}}
        if appliquer(d,'Artefact',falsifie,indice_paiement=0) is not None:
            erreurs_v129.append(('gain artefact omis',art))
        assert d==avant
assert not erreurs_v129, ('V129',erreurs_v129)
print('V129 : artefacts astéroïde et proto, Géodens/Darkaniens, prime de type et absence de secteur.',flush=True)


# V138 : base p. 21-24, points de comptoir et de recherche cumulables.
# Les niveaux 5 de Terraforming/Navigation/Gaia ont des effets composites
# distincts ; ce lot teste les niveaux 1-4 et les sommets IA/Économie/Science.
erreurs_v138=[]
nominales_v138=0
for extension in (False,True):
    for race,groupe in ((11,'Institut Firaks'),(12,'Bescods')):
        for piste,niveau,tuile_manche in ((3,0,2),(6,2,5),(3,4,6),(5,4,2),(6,4,5)):
            d,p=position(race)
            d['board']['config']['lostFleet']=extension
            d['board']['roundBonus'][d['board']['roundNum']]=tuile_manche
            p.update(research=[0]+[niveau]*6, fedTiles=[{'fedTokenId':4,'isGreen':1}],
                     techs=[{'techId':22,'isCovered':0,'isActionUsed':0},
                            {'techId':24,'isCovered':0,'isActionUsed':0}],
                     hasUsedPiAction=0)
            for autre,j in d['players'].items():
                if autre!='1':
                    j['research']=[0]*7
            if race==11:
                case=next(h for row in d['map'].values() for h in row.values()
                          if any(b['playerId']==1 and b['buildingId']==4 for b in h['buildings']))
                next(b for b in case['buildings'] if b['playerId']==1)['buildingId']=6
                p['buildings']['6']-=1
                p['buildings']['4']+=1
            choix={}
            analyze(d,choix,ignorer_alliances=True)
            e=next(e for (g,_),e in choix.items() if g==groupe and e['piste']==piste)
            prime=(2 if tuile_manche==2 else (tuile_manche-2 if race==11 else 0))
            detail={'Technologie 22':2}
            if race==11:
                detail['Technologie 24']=3
            if prime:
                detail['Manche']=prime
            assert e['detail_pv']==detail and e['pv']==sum(detail.values())
            avant=deepcopy(d)
            suite,_=appliquer(d,groupe,e,indice_paiement=0)
            assert suite['players']['1']['score']-p['score']==sum(detail.values())
            assert suite['players']['1']['research'][piste]==niveau+1
            nominales_v138+=1
            variantes=[('PV',{**e,'pv':e['pv']+1}),
                       ('detail',{**e,'detail_pv':{**detail,'Action':1}}),
                       ('manche',{**e,'bonus_manche':prime+1}),
                       ('total constant',{**e,'detail_pv':{'Action':e['pv']}})]
            for motif,invalide in variantes:
                if appliquer(d,groupe,invalide,indice_paiement=0) is not None:
                    erreurs_v138.append((extension,race,piste,niveau,motif))
            assert d==avant
assert not erreurs_v138, ('V138',len(erreurs_v138),erreurs_v138)
print(f'V138 : {nominales_v138} transitions nominales et {nominales_v138*4} refus PV Firaks/Bescods, immutabilite.',flush=True)

# V139 : sommets Terraformation et Gaia des actions Firaks/Bescods.
# Base p.22 et 24 : jeton de fédération / 4 PV + structures Gaia (pas de gaiaformeur).
erreurs_v139=[]
nominales_v139=0
for extension in (False,True):
    for race,groupe in ((11,'Institut Firaks'),(12,'Bescods')):
        for piste,tuile_manche,tuile in ((1,4,4),(1,2,6),(4,2,4),(4,5,4)):
            d,p=position(race)
            d['board']['config']['lostFleet']=extension
            d['board']['bonusFedToken']=tuile
            d['board']['roundBonus'][d['board']['roundNum']]=tuile_manche
            p.update(research=[0]+[4]*6, fedTiles=[{'fedTokenId':5,'isGreen':1}],
                     techs=[{'techId':22,'isCovered':0,'isActionUsed':0},
                            {'techId':24,'isCovered':0,'isActionUsed':0}],
                     hasUsedPiAction=0)
            for autre,j in d['players'].items():
                if autre!='1':
                    j['research']=[0]*7
            cases=[h for row in d['map'].values() for h in row.values()]
            mines=[h for h in cases if any(b['playerId']==1 and b['buildingId']==4 for b in h['buildings'])]
            for h in cases:
                if h['planetType']==8:
                    h['planetType']=1
            mines[0]['planetType']=8
            vide=next(h for h in cases if h['planetType'] and not h['buildings'])
            vide['planetType']=8
            vide['buildings']=[{'playerId':1,'buildingId':2,'isPartOfFed':0}]
            if race==11:
                next(b for b in mines[0]['buildings'] if b['playerId']==1)['buildingId']=6
                p['buildings']['6']-=1
                p['buildings']['4']+=1
            choix={}
            analyze(d,choix,ignorer_alliances=True)
            e=next(e for (g,_),e in choix.items() if g==groupe and e['piste']==piste)
            prime={4:5,2:2,5:3 if race==11 else 0}[tuile_manche]
            detail={'Technologie 22':2,'Action':{4:7,6:6}[tuile] if piste==1 else 5}
            if race==11:
                detail['Technologie 24']=3
            if prime:
                detail['Manche']=prime
            assert e['detail_pv']==detail and e['pv']==sum(detail.values()), (race,piste,e['detail_pv'],detail)
            avant=deepcopy(d)
            suite,_=appliquer(d,groupe,e,indice_paiement=0)
            assert suite['players']['1']['score']-p['score']==sum(detail.values())
            assert suite['players']['1']['research'][piste]==5
            assert suite['players']['1']['fedTiles'][0]['isGreen']==0
            nominales_v139+=1
            variantes=[('PV',{**e,'pv':e['pv']+1}),
                       ('detail',{**e,'detail_pv':{**detail,'Action':detail['Action']+1}}),
                       ('manche',{**e,'bonus_manche':prime+1}),
                       ('total constant',{**e,'detail_pv':{'Action':e['pv']}}),
                       ('tuile',{**e,'tuile':None if piste==1 else 4})]
            for motif,invalide in variantes:
                if appliquer(d,groupe,invalide,indice_paiement=0) is not None:
                    erreurs_v139.append((extension,race,piste,tuile_manche,motif))
            assert d==avant
assert not erreurs_v139, ('V139',len(erreurs_v139),erreurs_v139)
print(f'V139 : {nominales_v139} transitions nominales et {nominales_v139*5} refus sommets Terraformation/Gaia, immutabilite.',flush=True)


# V140 : base p.15,21,22 : gains uniques, charge et déblocages sur les six pistes.
# Les oracles sont indépendants du barème de génération, les mutations
# conservent le coût et la cible. La navigation 5 déclenche une mine distincte.
erreurs_v140=[]
nominales_v140=0
cas_v140=[
    (1,0,{'minerai':2},0,0,0),(1,1,{},0,0,0),
    (1,2,{},3,0,0),(1,3,{'minerai':2},0,0,0),
    (1,4,{'minerai':2},0,0,0),
    (2,0,{'qic':1},0,0,0),(2,2,{'qic':1},3,0,0),(2,4,{},0,0,0),
    (3,1,{'qic':1},0,0,0),(3,2,{'qic':2},3,0,0),(3,4,{'qic':4},0,0,0),
    (4,0,{},0,0,1),(4,1,{},0,3,0),(4,2,{},3,0,1),(4,3,{},0,0,1),
    (5,4,{'minerai':3,'credits':6},6,0,0),(6,4,{'connaissance':9},0,0,0)]
for extension in (False,True):
    for race,groupe in ((11,'Institut Firaks'),(12,'Bescods')):
        for piste,niveau,gains,charge,jetons,formers in cas_v140:
            d,p=position(race)
            d['board']['config']['lostFleet']=extension
            d['board']['bonusFedToken']=4
            d['board']['roundBonus'][d['board']['roundNum']]=2
            p.update(research=[0]+[niveau]*6, fedTiles=[{'fedTokenId':5,'isGreen':1}],
                     techs=[], hasUsedPiAction=0, gold=2,ore=1,knowledge=1,qic=1,
                     power=[0,8,0,0],numAvailGaiaformers=0)
            for autre,j in d['players'].items():
                if autre!='1':
                    j['research']=[0]*7
            if race==11:
                case=next(h for row in d['map'].values() for h in row.values()
                          if any(b['playerId']==1 and b['buildingId']==4 for b in h['buildings']))
                next(b for b in case['buildings'] if b['playerId']==1)['buildingId']=6
                p['buildings']['6']-=1
                p['buildings']['4']+=1
            choix={}
            analyze(d,choix,ignorer_alliances=True)
            e=next(e for (g,_),e in choix.items() if g==groupe and e['piste']==piste)
            assert e['gains']==gains and e['charge']==charge and e['jetons_i']==jetons and e['jetons_iii']==0, (race,piste,niveau,e)
            avant=deepcopy(d)
            suite,_=appliquer(d,groupe,e,indice_paiement=0)
            j=suite['players']['1']
            for cle,champ in (('minerai','ore'),('credits','gold'),('connaissance','knowledge'),('qic','qic')):
                assert j[champ]-p[champ]==gains.get(cle,0)
            assert j['research'][piste]==niveau+1 and j['numAvailGaiaformers']==formers
            assert j['power']==[0,8-charge+jetons,charge,0]
            nominales_v140+=1
            variantes=[('gains',{**e,'gains':{**gains,'credits':gains.get('credits',0)+1}}),
                       ('charge',{**e,'charge':charge+1}),
                       ('jetons I',{**e,'jetons_i':jetons+1}),
                       ('jetons III',{**e,'jetons_iii':1})]
            if piste==2 and niveau==4:
                variantes.extend([('PV navigation',{**e,'pv':e['pv']+1}),
                                  ('tuile navigation',{**e,'tuile':4})])
            for motif,invalide in variantes:
                if appliquer(d,groupe,invalide,indice_paiement=0) is not None:
                    erreurs_v140.append((extension,race,piste,niveau,motif))
            assert d==avant
assert not erreurs_v140, ('V140',len(erreurs_v140),erreurs_v140)
print(f'V140 : {nominales_v140} transitions nominales et rejets des gains, charges, jetons et PV Navigation, immutabilite.',flush=True)


# V150 : récompense et paiement lors de la formation, hors géométrie.
# Base p.14/20/24 ; extension p.15 (nouvelle tuile verte 12 PV).
erreurs_v150=[]
nominal_v150=0
for extension in (False,True):
    for race in (1,4):
        for groupe,batiments in [('Alliance sans satellite',[9,7,4]),
                                 ('Alliance avec satellites',[9,7,0,4])]:
            d,j=position(race)
            d['gamestate']['name']='statePlayerTurn'
            d['board']['config']['lostFleet']=extension
            d['board']['lostFleet']['ships']=[]
            d['board']['roundBonus'][d['board']['roundNum']]=4
            d['board']['availFedTokens']=[0]*18
            for t in (2,3,10 if extension else 1):
                d['board']['availFedTokens'][t]=1
            j.update(gold=15,ore=6,knowledge=4,qic=4,hasPassed=0,techs=[],fedTiles=[],
                     research=[0]*7,power=[0,14,0,0],
                     buildings={'4':7,'5':4,'6':3,'7':0,'8':1,'9':0})
            d['map']=carte_v80(batiments)
            choix={}
            analyze(d,choix,alliances_seules=True)
            avant=deepcopy(d)
            for t in (2,3,10 if extension else 1):
                e=next(e for (g,_),e in choix.items() if g==groupe and e['tuile']==t)
                pv={2:8,3:8,1:12,10:12}[t]+5
                gains=({'minerai' if race==4 else 'qic':1} if t==2 else {})
                cout=(0,0,0,0,0,len(e['satellites']),0)
                assert (e['pv'],e['gains'],e['cout'],e['jetons_i'],e['jetons_iii'])==(pv,gains,cout,2*int(t==3),0)
                suite,_=appliquer(d,groupe,e,indice_paiement=0)
                assert suite['players']['1']['score']==j['score']+pv
                assert suite['players']['1']['fedTiles']==[{'fedTokenId':t,'isGreen':int(t!=1)}]
                assert suite['board']['availFedTokens'][t]==0
                nominal_v150+=1
                mutations=[('PV',{'pv':pv+1}),('detail',{'detail_pv':{'Action':99}}),
                           ('prime',{'bonus_manche':99}),('gains',{'credits':99}),
                           ('charge',{'charge':1}),('jetons I',{'jetons_i':e['jetons_i']+1}),
                           ('jetons III',{'jetons_iii':1}),('sans alliance',{'alliance':False}),
                           ('tarif',{'cout':(1,*cout[1:])})]
                mutations[3]=('gains',{'gains':{'credits':99}})
                if cout[5]:
                    mutations.append(('satellite gratuit',{'cout':(0,)*7}))
                for motif,modif in mutations:
                    if appliquer(d,groupe,{**e,**modif},indice_paiement=0) is not None:
                        erreurs_v150.append((extension,race,groupe,t,motif))
                assert d==avant
print('V150 :',nominal_v150,'transitions nominales ;',len(erreurs_v150),'acceptations illicites',erreurs_v150)
assert not erreurs_v150,'V150 effets et coût des alliances'

# V151 : géométrie des offres périmées, indépendamment du prix (base p.14/20,
# extension p.10). Ne pas confondre connexité et minimalité globale.
def contexte_v151(race,batiments,ancien=False):
    d,j=position(race)
    d['gamestate']['name']='statePlayerTurn'
    d['board']['config']['lostFleet']=True
    d['board']['lostFleet']['ships']=[]
    d['board']['roundBonus'][d['board']['roundNum']]=4
    d['board']['availFedTokens']=[0,0,1]+[0]*15
    j.update(gold=15,ore=6,knowledge=4,qic=4,hasPassed=0,techs=[],fedTiles=[],
             research=[0]*7,power=[0,14,0,0],
             buildings={'4':7,'5':4,'6':3,'7':0,'8':1,'9':0})
    d['map']=carte_v80(batiments)
    if ancien:
        j['fedTiles']=[{'fedTokenId':1,'isGreen':0}]
        for q in range(5):
            d['map'][str(q)]['0']['buildings'][0]['isPartOfFed']=1
    choix={}
    analyze(d,choix,alliances_seules=True)
    return d,next((g,e) for (g,_),e in choix.items() if e['alliance'] and e['satellites'])

def piece_v151(joueur,bat,ancien=0):
    return {'playerId':joueur,'buildingId':bat,'isPartOfFed':ancien}

def replay_v151(d,g,e):
    avant=deepcopy(d)
    try:
        resultat=appliquer(d,g,e,indice_paiement=0)
        return 'accepte' if resultat is not None else 'refuse'
    except (KeyError,IndexError):
        return 'exception'
    finally:
        assert d==avant,'V151 immutabilite'

d,(g,e)=contexte_v151(1,[9,7,0,4,0])
assert e['satellites']==((2,0),) and e['lieux']==frozenset({(0,0),(1,0),(2,0),(3,0)})
assert replay_v151(d,g,e)=='accepte'
cas_v151=[]
for terrain in (1,8,9,11,12,15,16,17,18):
    variante=deepcopy(d)
    variante['map']['2']['0']['planetType']=terrain
    cas_v151.append((f'terrain {terrain}',variante,g,e))
for nom,piece in (
    ('satellite propre',piece_v151(1,1,1)),
    ('structure adverse',piece_v151(2,4)),
    ('station propre',piece_v151(1,3)),
):
    variante=deepcopy(d)
    variante['map']['2']['0']['buildings']=[piece]
    cas_v151.append((nom,variante,g,e))
variante=deepcopy(d)
variante['map']['3']['0']['buildings']=[]
cas_v151.append(('structure disparue',variante,g,e))
variante=deepcopy(d)
variante['map']['1']['0']['buildings']=[piece_v151(1,4)]
cas_v151.append(('puissance insuffisante',variante,g,e))
for ancien in (0,1):
    variante=deepcopy(d)
    variante['map']['4']['0'].update(planetType=1,buildings=[piece_v151(1,4,ancien)])
    cas_v151.append(('structure adjacente'+str(ancien),variante,g,e))
cas_v151.extend([
    ('structure manquante',d,g,{**e,'lieux':e['lieux']-{(1,0)}}),
    ('satellite hors lieux',d,g,{**e,'lieux':e['lieux']-{(2,0)}}),
    ('satellite double',d,g,{**e,'satellites':((2,0),(2,0)),'cout':(0,0,0,0,0,2,0)}),
    ('coord hors carte',d,g,{**e,'lieux':e['lieux']|{(99,0)}}),
    ('case vide non satellite',d,g,{**e,'lieux':e['lieux']|{(4,0)}}),
])
for bat in (1,3):
    partage=deepcopy(d)
    partage['map']['2']['0']['buildings']=[piece_v151(2,bat)]
    assert replay_v151(partage,g,e)=='accepte',('V151 partage legal',bat)
# Xenos avec institut : six suffisent. Ivits : réseau existant de 13
# et une nouvelle mine, un QIC pour le nouveau satellite.
x,(gx,ex)=contexte_v151(3,[9,0,7])
assert replay_v151(x,gx,ex)=='accepte'
iv,(gi,ei)=contexte_v151(8,[9,7,8,5,5,0,4],True)
assert gi=='Agrandir l’alliance Ivits' and ei['satellites']==((5,0),)
assert replay_v151(iv,gi,ei)=='accepte'
invalide=deepcopy(iv)
invalide['map']['6']['0']['buildings']=[]
cas_v151.append(('Ivits extension insuffisante',invalide,gi,ei))
invalide=deepcopy(iv)
invalide['map']['5']['0']['planetType']=15
cas_v151.append(('Ivits vaisseau obstacle',invalide,gi,ei))
erreurs_v151=[(nom,statut) for nom,etat,famille,coup in cas_v151
             if (statut:=replay_v151(etat,famille,coup))!='refuse']
print('V151 : 5 transitions nominales ;',len(cas_v151),'mutations ;',len(erreurs_v151),
      'acceptations illicites ou exceptions',erreurs_v151,flush=True)
assert not erreurs_v151,'V151 geometrie et offres perimees'

# V152 : preuve de non-minimalité sur le même groupe (base p.14/20).
# Un trajet de même coût et une autre sélection de structures restent distincts.
def offre_v152(e, satellites, structures=None, ivits=False):
    sat=tuple(sorted(satellites))
    bat=e['lieux']-set(e['satellites']) if structures is None else frozenset(structures)
    cout=list(e['cout'])
    cout[3 if ivits else 5]=len(sat)
    return {**e,'satellites':sat,'lieux':frozenset(bat)|frozenset(sat),'cout':tuple(cout)}

def vide_v152(d,q,r):
    d['map'].setdefault(str(q),{})[str(r)]=dict(q=q,r=r,tileNum=1,planetType=0,buildings=[])

d152,(g152,e152)=contexte_v151(1,[9,7,0,4,0])
x152,(gx152,ex152)=contexte_v151(3,[9,0,7])
iv152,(gi152,ei152)=contexte_v151(8,[9,7,8,5,5,0,4],True)
vide_v152(x152,1,1)
vide_v152(iv152,5,1)
for q,r in ((1,1),(2,1)):
    vide_v152(d152,q,r)
negatifs152=[
    ('satellite terminal',d152,g152,offre_v152(e152,[(2,0),(4,0)])),
    ('triangle Xenos',x152,gx152,offre_v152(ex152,[(1,0),(1,1)])),
    ('satellite Ivits',iv152,gi152,offre_v152(ei152,[(5,0),(5,1)],ivits=True)),
    ('detour a deux groupes',d152,g152,offre_v152(e152,[(1,1),(2,1)])),
]
# Deux chemins d'un satellite vers la même mine, tous deux minimaux.
egal152=deepcopy(d152)
egal152['map']['2']['1']=deepcopy(egal152['map']['3']['0'])
egal152['map']['2']['1'].update(q=2,r=1)
vide_v152(egal152,3,0)
bat152={(0,0),(1,0),(2,1)}
positifs152=[
    ('trajet direct',d152,g152,e152),('Xenos direct',x152,gx152,ex152),
    ('Ivits direct',iv152,gi152,ei152),
    ('egal A',egal152,g152,offre_v152(e152,[(2,0)],bat152)),
    ('egal B',egal152,g152,offre_v152(e152,[(1,1)],bat152)),
]
# L'obstacle rend le détour à deux satellites minimal.
obstacle152=deepcopy(d152)
obstacle152['map']['2']['0']['planetType']=15
positifs152.append(('detour obligatoire',obstacle152,g152,
                    offre_v152(e152,[(1,1),(2,1)])))
for nom,etat,groupe,offre in positifs152:
    assert replay_v151(etat,groupe,offre)=='accepte',('V152 legal',nom)
erreurs152=[(nom,statut) for nom,etat,groupe,offre in negatifs152
            if (statut:=replay_v151(etat,groupe,offre))!='refuse']
print('V152 :',len(positifs152),'transitions nominales ;',len(negatifs152),
      'mutations ;',len(erreurs152),'acceptations illicites ou exceptions',erreurs152,flush=True)
assert not erreurs152,'V152 minimalite prouvable du meme groupe'

# V153 : base p.14/20 : une planète ET un satellite en moins.
# La fermeture des structures voisines et le réseau Ivits sont obligatoires.
from factions import geometrie_formation_valide
from analyse import distance
def verifier_geometrie_v153(d,structures,satellites):
    avant=deepcopy(d)
    s=tuple(satellites)
    resultat=geometrie_formation_valide(d,'1',distance,frozenset(structures)|frozenset(s),s)
    assert d==avant,'V153 immutabilite'
    return resultat

cas153=[]
for ext in (False,True):
    d,_=contexte_v151(1,[9,7,0,4,0,4])
    d['board']['config']['lostFleet']=ext
    # 7 points avec une mine et un satellite en moins ; le groupe complet
    # est connecté et chaque satellite est indispensable pour CE groupe.
    cas153.extend([
        ('groupe excessif',d,[(0,0),(1,0),(3,0),(5,0)],[(2,0),(4,0)],False),
        ('groupe suffisant',d,[(0,0),(1,0),(3,0)],[(2,0)],True),
    ])
    # Deux mines contiguës, toutes deux obligatoirement rattachées.
    c=deepcopy(d)
    c['map']['4']['0'].update(planetType=1,buildings=[piece_v151(1,4)])
    c['map']['5']['0'].update(planetType=0,buildings=[])
    cas153.append(('fermeture obligatoire',c,[(0,0),(1,0),(3,0),(4,0)],[(2,0)],True))
    # Les Xenos avec institut ont un seuil de six.
    x=deepcopy(d)
    x['players']['1']['raceId']=3
    # 9 et 7 sont académie et institut, chacun vaut trois.
    cas153.extend([
        ('Xenos groupe excessif',x,[(0,0),(1,0),(3,0)],[(2,0)],False),
        ('Xenos groupe suffisant',x,[(0,0),(1,0)],[],True),
    ])
    # L'autre groupe comporte exactement sept points : le satellite est nécessaire.
    n=deepcopy(d)
    n['map']['5']['0'].update(planetType=0,buildings=[])
    cas153.append(('pas de reduction possible',n,[(0,0),(1,0),(3,0)],[(2,0)],True))
iv,_=contexte_v151(8,[9,7,8,5,5,0,4],True)
vide_v152(iv,7,0)
iv['map']['8']={'0':dict(q=8,r=0,tileNum=1,planetType=1,buildings=[piece_v151(1,4)])}
cas153.extend([
    ('Ivits surplus',iv,[(q,0) for q in (0,1,2,3,4,6,8)],[(5,0),(7,0)],False),
    ('Ivits seuil cumulatif',iv,[(q,0) for q in (0,1,2,3,4,6)],[(5,0)],True),
])
erreurs153=[nom for nom,d,structures,satellites,attendu in cas153
            if verifier_geometrie_v153(d,structures,satellites)!=attendu]
print('V153 :',len(cas153),'oracles ;',len(erreurs153),'ecarts',erreurs153,flush=True)
assert not erreurs153,'V153 reduction simultanee'

# V154 : oracle indépendant par énumération de toutes les cases libres sur
# une petite carte, trois groupes isolés, obstacles de La Flotte perdue.
from itertools import combinations as combinaisons_v154

def connexe_v154(cases):
    cases=set(cases)
    vues={next(iter(cases))}
    while True:
        suite=vues|{b for a in vues for b in cases
                    if max(abs(a[0]-b[0]),abs(a[1]-b[1]),
                           abs(a[0]+a[1]-b[0]-b[1]))==1}
        if suite==vues:
            return vues==cases
        vues=suite

def oracles_v154():
    terminaux={(0,0),(0,2),(2,0)}
    carte={(q,r) for q in range(4) for r in range(3)}
    masques=(set(),{(0,1)},{(1,0)},{(1,1)},{(0,1),(1,0)})
    for race in (1,3):
        for obstacles in masques:
            d,_=contexte_v151(1,[9,7,0,4,0])
            d['players']['1']['raceId']=race
            d['map']={}
            for q,r in carte:
                vide_v152(d,q,r)
            for q,r in obstacles:
                d['map'][str(q)][str(r)]['planetType']=15
            for (q,r),bat in zip(sorted(terminaux),(9,7 if race==1 else 5,4)):
                d['map'][str(q)][str(r)].update(planetType=1,buildings=[piece_v151(1,bat)])
            libres=carte-terminaux-obstacles
            routes=[s for n in range(len(libres)+1)
                    for s in combinaisons_v154(sorted(libres),n)
                    if connexe_v154(terminaux|set(s))]
            if not routes:
                continue
            minimum=min(map(len,routes))
            for s in routes:
                yield race,obstacles,d,terminaux,s,len(s)==minimum

n154=0
positifs154=0
erreurs154=[]
for race,obstacles,d,structures,satellites,attendu in oracles_v154():
    n154+=1
    positifs154+=attendu
    obtenu=verifier_geometrie_v153(d,structures,satellites)
    if obtenu!=attendu:
        erreurs154.append((race,sorted(obstacles),satellites,attendu,obtenu))
print('V154 :',n154,'oracles exhaustifs locaux ;',positifs154,'trajets minimaux ;',
      len(erreurs154),'ecarts',erreurs154[:8],flush=True)
assert n154 and positifs154 and not erreurs154,'V154 minimalite trois composantes'


# V155 : quatre composantes ; oracle indépendant, toutes les routes connexes.
def oracles_v155():
    terminaux={(0,0),(0,2),(3,0),(3,2)}
    carte={(q,r) for q in range(4) for r in range(3)}
    masques=(set(),{(1,1)},{(2,1)},{(1,0)},{(1,1),(2,1)})
    for race in (1,3):
        for obstacles in masques:
            d,_=contexte_v151(1,[9,7,0,4,0])
            d['players']['1']['raceId']=race
            d['map']={}
            for q,r in carte:
                vide_v152(d,q,r)
            for q,r in obstacles:
                d['map'][str(q)][str(r)]['planetType']=15
            for (q,r),bat in zip(sorted(terminaux),(9,5 if race==1 else 4,4,4)):
                d['map'][str(q)][str(r)].update(planetType=1,buildings=[piece_v151(1,bat)])
            libres=carte-terminaux-obstacles
            routes=[s for n in range(len(libres)+1)
                    for s in combinaisons_v154(sorted(libres),n)
                    if connexe_v154(terminaux|set(s))]
            if not routes:
                continue
            minimum=min(map(len,routes))
            for s in routes:
                yield race,obstacles,d,terminaux,s,len(s)==minimum

n155=positifs155=0
erreurs155=[]
for race,obstacles,d,structures,satellites,attendu in oracles_v155():
    n155+=1
    positifs155+=attendu
    obtenu=verifier_geometrie_v153(d,structures,satellites)
    if obtenu!=attendu:
        erreurs155.append((race,sorted(obstacles),satellites,attendu,obtenu))
print('V155 :',n155,'oracles exhaustifs locaux ;',positifs155,'trajets minimaux ;',
      len(erreurs155),'ecarts',erreurs155[:8],flush=True)
assert n155 and positifs155 and not erreurs155,'V155 minimalite quatre composantes'


# V156 : cinq composantes isolées, seuil exactement atteint, oracle exhaustif local.
def oracles_v156():
    terminaux={(0,0),(0,3),(2,0),(2,2),(3,3)}
    carte={(q,r) for q in range(4) for r in range(4)}
    masques=(set(),{(1,1)},{(2,1)},{(1,2)},{(1,1),(2,1)})
    for race in (1,3):
        for obstacles in masques:
            d,_=contexte_v151(1,[9,7,0,4,0])
            d['players']['1']['raceId']=race
            d['map']={}
            for q,r in carte:
                vide_v152(d,q,r)
            for q,r in obstacles:
                d['map'][str(q)][str(r)]['planetType']=15
            for (q,r),bat in zip(sorted(terminaux),(9 if race==1 else 5,4,4,4,4)):
                d['map'][str(q)][str(r)].update(planetType=1,buildings=[piece_v151(1,bat)])
            libres=carte-terminaux-obstacles
            routes=[s for n in range(len(libres)+1)
                    for s in combinaisons_v154(sorted(libres),n)
                    if connexe_v154(terminaux|set(s))]
            if not routes:
                continue
            minimum=min(map(len,routes))
            for s in routes:
                yield race,obstacles,d,terminaux,s,len(s)==minimum

n156=positifs156=0
erreurs156=[]
for race,obstacles,d,structures,satellites,attendu in oracles_v156():
    n156+=1
    positifs156+=attendu
    obtenu=verifier_geometrie_v153(d,structures,satellites)
    if obtenu!=attendu:
        erreurs156.append((race,sorted(obstacles),satellites,attendu,obtenu))
print('V156 :',n156,'oracles exhaustifs locaux ;',positifs156,'trajets minimaux ;',
      len(erreurs156),'ecarts',erreurs156[:8],flush=True)
assert n156 and positifs156 and not erreurs156,'V156 minimalite cinq composantes'


# V157 : six et sept composantes, oracle indépendant par énumération locale.
# Tester tous les minimums et tous les détours irréductibles par suppression
# d'une seule case (les détours avec feuille sont déjà couverts par V152).
def oracles_v157():
    carte={(q,r) for q in range(5) for r in range(4)}
    configs=(
        (1, {(0,0),(0,3),(1,1),(2,2),(3,0),(3,3)}, (5,4,4,4,4,4)),
        (3, {(0,0),(0,3),(1,1),(2,2),(3,0),(3,3)}, (4,4,4,4,4,4)),
        (1, {(0,0),(0,3),(1,1),(2,2),(3,0),(3,3),(4,1)}, (4,4,4,4,4,4,4)),
    )
    for race,terminaux,bats in configs:
        for obstacles in (set(),{(2,1)},{(1,2),(3,1)}):
            d,_=contexte_v151(1,[9,7,0,4,0])
            d['players']['1']['raceId']=race
            d['map']={}
            for q,r in carte:
                vide_v152(d,q,r)
            for q,r in obstacles:
                d['map'][str(q)][str(r)]['planetType']=15
            for (q,r),bat in zip(sorted(terminaux),bats):
                d['map'][str(q)][str(r)].update(planetType=1,buildings=[piece_v151(1,bat)])
            libres=carte-terminaux-obstacles
            routes=[s for n in range(len(libres)+1)
                    for s in combinaisons_v154(sorted(libres),n)
                    if connexe_v154(terminaux|set(s))]
            if not routes:
                continue
            minimum=min(map(len,routes))
            for s in routes:
                if len(s)==minimum or all(not connexe_v154(terminaux|(set(s)-{x})) for x in s):
                    yield race,obstacles,d,terminaux,s,len(s)==minimum

n157=positifs157=0
erreurs157=[]
for race,obstacles,d,structures,satellites,attendu in oracles_v157():
    n157+=1
    positifs157+=attendu
    obtenu=verifier_geometrie_v153(d,structures,satellites)
    if obtenu!=attendu:
        erreurs157.append((race,sorted(obstacles),satellites,attendu,obtenu))
print('V157 :',n157,'oracles locaux ;',positifs157,'trajets minimaux ;',
      len(erreurs157),'ecarts',erreurs157[:8],flush=True)
assert n157 and positifs157 and not erreurs157,'V157 minimalite six et sept composantes'


# V164 : une action de faction ne peut pas contenir un second effet.
# Base p.16,20-21 ; extension p.13. Un champ parasite est refusé même
# lorsqu'il n'a pas d'effet matériel sur la réserve de cette fixture.
erreurs164=[]
n164=0
for race,g in ((6,'Institut Ambas'),(8,'Institut Ivits'),(11,'Institut Firaks'),
               (12,'Bescods'),(17,'Institut Moweyds'),(15,'Bricolage')):
    d,p=position(race)
    d['gamestate']['name']='statePlayerTurn'
    d['board']['config']['lostFleet']=True
    d['board']['roundNum']=2
    p.update(gold=20,ore=10,knowledge=8,qic=8,hasUsedPiAction=0,
             techs=[dict(techId=9,isCovered=0,isActionUsed=0)])
    p['buildings']['9']=0
    if race==11:
        case=next(h for row in d['map'].values() for h in row.values()
                  if any(b['playerId']==1 and b['buildingId']==4 for b in h['buildings']))
        next(b for b in case['buildings'] if b['playerId']==1 and b['buildingId']==4)['buildingId']=6
    offres={}
    analyze(d,offres,ignorer_alliances=True)
    coup=next(e for (famille,_),e in offres.items() if famille==g and not e['incomplet'])
    avant=deepcopy(d)
    nominal=appliquer(d,g,coup,indice_paiement=0)
    assert nominal is not None,(g,'nominal')
    assert d==avant and nominal[0]['players']['1']['techs']==p['techs']
    n164+=1
    mutations={'tech_utilisee':9,'vaisseau':18,'cible':(0,0),'booster_suivant':1,
               'pierre_gaia':True,'vers_gaia':True}
    if race in (6,8,17,15):
        mutations['tuile']=2
    for champ,val in mutations.items():
        resultat=appliquer(d,g,{**coup,champ:val},indice_paiement=0)
        if resultat is not None:
            erreurs164.append((g,champ))
        assert d==avant,(g,champ,'mutation source')
print('V164 :',n164,'transitions nominales ;',len(erreurs164),'acceptations illicites :',erreurs164,flush=True)
assert not erreurs164,'V164 exclusivite des pouvoirs'


# V171 — Extension p.9, action 12 et p.15, appendice VII ;
# base p.16/20 : préparation en actions libres et paiement exact.
def situation_v171(race, institut, credits, bols, art):
    d,p=position(race)
    d['board']['config']['lostFleet']=True
    d['gamestate'].update(name='statePlayerTurn',active_player='1',args=[])
    p.update(gold=credits,ore=0,knowledge=0,qic=0,hasPassed=0,
             techs=[],artifacts=[],power=list(bols),numAvailGaiaformers=0)
    p['buildings']['9']=0 if institut else 1
    p['research']=[0,1,2,3,4,0,3]
    navire=next(v for v in d['board']['lostFleet']['ships'] if v['type']==18)
    navire.update(playerIds=[1],availArtifacts=[art])
    return d,p

def offres_artefact_v171(d, art):
    effets={}
    analyze(d,effets,ignorer_alliances=True)
    return [e for (g,_),e in effets.items() if g=='Artefact' and e['artefact']==art]

# Les trois primes de recherche sont acquises une seule fois.
# Les deux niveaux >= 3 supplémentaires sont comptés sans achat de niveau.
cas_v171=0
for art,pv in ((3,12),(4,9),(5,9)):
    for race,ip,credits,bols in ((7,True,18,[0,0,0,0]),
                                  (1,False,0,[2,1,2,3]),
                                  (13,True,0,[2,3,3,0])):
        d,p=situation_v171(race,ip,credits,bols,art)
        avant=deepcopy(d)
        offres=offres_artefact_v171(d,art)
        assert offres,(race,art,'offre absente')
        e=offres[0]
        assert tuple(e['cout'])==(0,0,0,0,0,6,0)
        assert e['pv']==pv,(race,art,e['pv'])
        journal={}
        resultat=appliquer(d,'Artefact',e,indice_paiement=0,journal=journal)
        assert resultat is not None,(race,art,'rejeu refuse')
        suite,_=resultat
        q=suite['players']['1']
        assert q['score']==p['score']+pv and q['research']==p['research']
        assert q['power']==[bols[0],0,0,0],(race,art,q['power'])
        assert q['gold']==q['ore']==q['knowledge']==q['qic']==0
        assert q['artifacts']==[art]
        assert suite['map']==d['map'] and q['buildings']==p['buildings']
        navire=next(v for v in suite['board']['lostFleet']['ships'] if v['type']==18)
        assert art not in navire['availArtifacts']
        assert appliquer(suite,'Artefact',e,indice_paiement=0) is None
        if race==7:
            assert journal['paiement'].count('3 crédits → 1 minerai')==6
            assert journal['paiement'].count('1 minerai → 1 jeton I')==6
        for ip2,credits2,bols2 in ((True,17,[0]*4),(False,18,[0]*4),(True,0,[6,0,0,0])):
            insuffisant,_=situation_v171(7,ip2,credits2,bols2,art)
            copie=deepcopy(insuffisant)
            assert not offres_artefact_v171(insuffisant,art)
            assert appliquer(insuffisant,'Artefact',e,indice_paiement=0) is None
            assert insuffisant==copie
        assert d==avant
        cas_v171+=1
print(f'V171 : {cas_v171} acquisitions reelles de transition (synthetiques), 27 refus de paiement, PV, stock, immutabilite.',flush=True)


# V173 — Base p.10/13/20-21 : revenus des bâtiments et rétrogradation Firaks.
# Les rangs sont ceux de pièces exposées, et non l'identité de la case.
from actions import variation_revenu, actualiser_revenu, ZERO
from report import prochaine_manche
for rang in range(1,5):
    for race in (1,12):
        d,p=position(race)
        d['board']['config']['lostFleet']=True
        p['buildings']['5']=5-rang
        mine=next(h for row in d['map'].values() for h in row.values()
                  if any(b['playerId']==1 and b['buildingId']==4 for b in h['buildings']))
        e=dict(construction=((mine['q'],mine['r']),5),piste=None,tech=None,cover=None)
        avant=deepcopy(d)
        cr,o,k,q,ch,j,pv=variation_revenu(d,p,e)
        assert (cr,k)==(((3,4,4,5)[rang-1],0) if race==1 else (0,1)),(race,rang,cr,k)
        assert d==avant
for rang in range(1,4):
    for race in (1,12):
        d,p=position(race)
        d['board']['config']['lostFleet']=True
        p['buildings']['5']=3
        p['buildings']['6']=4-rang
        comptoir=next(h for row in d['map'].values() for h in row.values()
                     if any(b['playerId']==1 and b['buildingId']==5 for b in h['buildings']))
        e=dict(construction=((comptoir['q'],comptoir['r']),6),piste=None,tech=None,cover=None)
        avant=deepcopy(d)
        cr,o,k,q,ch,j,pv=variation_revenu(d,p,e)
        assert (cr,k)==((-3,1) if race==1 else ((3,4,5)[rang-1],-1)),(race,rang,cr,k)
        assert d==avant

# Institut Xenos : QIC de revenu au lieu d'un jeton, pas les deux.
for race in (1,3):
    d,p=position(race)
    d['board']['config']['lostFleet']=True
    p['buildings']['9']=1
    p['buildings']['5']=3
    d['income']={'1':[5,2,2,0,[1],[1],[],0]}
    comptoir=next(h for row in d['map'].values() for h in row.values()
                 if any(b['playerId']==1 and b['buildingId']==5 for b in h['buildings']))
    e=dict(construction=((comptoir['q'],comptoir['r']),9),piste=None,tech=None,cover=None)
    avant=deepcopy(d)
    apres=actualiser_revenu(d,d,'1',e)
    assert apres['income']['1']==[2,2,2,int(race==3),[1,4],[1] if race==3 else [1,1],[],0]
    assert d==avant

# Firaks : rétrogradation réelle (génération, paiement, carte, stock, revenu).
# L'avancée scientifique compense la connaissance perdue du laboratoire ;
# une avancée en navigation ne la compense pas. Pas de perception immédiate.
for piste in (2,6):
    d,p=position(11)
    d['gamestate']['name']='statePlayerTurn'
    d['board']['config']['lostFleet']=True
    d['board']['roundNum']=2
    p.update(research=[0]*7,techs=[],hasUsedPiAction=0,hasPassed=0,
             gold=5,ore=3,knowledge=2,qic=1,power=[0,0,0,0])
    p['buildings'].update({'4':8,'5':3,'6':2,'9':0})
    d['income']={'1':[3,1,3,0,[4],[1],[],0]}
    mine=next(h for row in d['map'].values() for h in row.values()
              if any(b['playerId']==1 and b['buildingId']==4 for b in h['buildings']))
    next(b for b in mine['buildings'] if b['playerId']==1)['buildingId']=6
    offres={}
    analyze(d,offres,ignorer_alliances=True)
    e=next(e for (g,_),e in offres.items() if g=='Institut Firaks' and e['piste']==piste)
    avant=deepcopy(d)
    suite,_=appliquer(d,'Institut Firaks',e,indice_paiement=0)
    j=suite['players']['1']
    assert (j['gold'],j['ore'],j['knowledge'])==(5,3,2)
    assert (j['buildings']['5'],j['buildings']['6'])==(2,3)
    assert j['research'][piste]==1
    assert suite['income']['1']==[7,1,2+int(piste==6),0,[4],[1],[],0],suite['income']['1']
    acquis=deepcopy(suite)
    futur=prochaine_manche(suite,'1',0,ZERO)
    j=futur['players']['1']
    assert futur['board']['roundNum']==3
    assert (j['gold'],j['ore'],j['knowledge'])==(12,4,4+int(piste==6))
    assert d==avant and suite==acquis
print('V173 : 14 deltas de batiments, 2 revenus institut Xenos/standard, 2 replays Firaks et revenus futurs.',flush=True)


# V173 complément — extension p.16, récapitulatif imprimé des 18 instituts.
# Le jeton Lantide de la planche Exploration (p.8) préexiste à l'institut.
# Les Ivits et Tinkéroïdes posent l'institut à l'installation : ici seulement
# la primitive d'actualisation du revenu, sans prétendre rejouer l'ordre BGA.
instituts_v173={
    1:(4,1,0,0), 2:(4,0,0,0), 3:(4,0,1,0), 4:(4,0,0,1),
    5:(4,1,0,0), 6:(4,2,0,0), 7:(4,1,0,0), 8:(4,1,0,0),
    9:(4,1,0,0), 10:(4,1,0,0), 11:(4,1,0,0), 12:(4,2,0,0),
    13:(4,1,0,0), 14:(4,1,0,0), 15:(4,1,0,0), 16:(4,1,0,0),
    17:(4,1,0,0), 18:(6,1,0,0),
}
for race,(charge,jetons,qic,minerai) in instituts_v173.items():
    d,p=position(race)
    d['board']['config']['lostFleet']=True
    p['buildings'].update({'5':3,'6':2,'9':1})
    comptoir=next(h for row in d['map'].values() for h in row.values()
                 if any(b['playerId']==1 and b['buildingId']==5 for b in h['buildings']))
    b=next(b for b in comptoir['buildings'] if b['playerId']==1)
    if race in (8,15):
        comptoir['buildings'].remove(b)
    elif race==12:
        b['buildingId']=6
    d['income']={'1':[10,2,2,0,[1],[1],[],0]}
    e=dict(construction=((comptoir['q'],comptoir['r']),9),piste=None,tech=None,cover=None)
    avant=deepcopy(d)
    apres=actualiser_revenu(d,d,'1',e)
    assert apres['income']['1']==[10 if race in (8,15) else 7,2+minerai,2,qic,
                                  [1,charge],[1]+([jetons] if jetons else []),[],0],(race,apres['income']['1'])
    assert d==avant
print('V173 complement : revenus imprimes des 18 instituts, lots preservés et immutabilite.',flush=True)
