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

# Revenu propre de chaque booster, isolé du revenu du plateau.
from report import prochaine_manche
from actions import ZERO
base=json.loads(Path(__file__).with_name('coup61.json').read_text())
j=base['players'][pid]
j.update(raceId=1, gold=0, ore=0, knowledge=3, qic=0, power=[0,0,6,0], boosterId=0)
base['income']={pid:[0,0,0,0,[],[],[]]}
attendus=[
    (2,0,0,0,0,0),(0,0,0,0,2,0),(0,1,1,0,0,0),(0,1,0,0,0,2),
    (2,0,0,1,0,0),(0,1,0,0,0,0),(0,1,0,0,0,0),(0,0,1,0,0,0),
    (0,0,0,0,4,0),(4,0,0,0,0,0),(0,1,0,0,0,0),(0,1,0,0,0,0),
    (3,0,0,0,0,0),(0,0,0,0,2,0)]
for numero, attendu in enumerate(attendus,1):
    futur=prochaine_manche(base,pid,numero,ZERO)
    j2=futur['players'][pid]
    assert (j2['gold'],j2['ore'],j2['knowledge']-3,j2['qic'],j2['power'][3],j2['power'][1])==attendu,numero
    if numero==3:
        assert any(prep=='direct' for _,_,prep in analyze(futur,ignorer_alliances=True)['Recherche'])
assert j['knowledge']==3
print('Revenus des 14 boosters et recherche payable au premier tour vérifiés.')

# Une tuile réservée expire même si son action personnelle est encore libre.
brico=json.loads((Path(__file__).parent/'positions_temoin/briconautes_116.json').read_text())
jbr=str(brico['gamestate']['active_player'])
brico['board']['roundNum']=3
brico['players'][jbr].update(activeTinkerTokenId=3,remainingTinkerTokens=[3,4,5,6],hasUsedPiAction=0)
for differer in (False,True):
    futur=prochaine_manche(brico,jbr,3,ZERO,differer_gaia=differer)
    joueur=futur['players'][jbr]
    assert joueur['activeTinkerTokenId']==0 and joueur['remainingTinkerTokens']==[4,5,6]
    assert not analyze(futur,ignorer_alliances=True).get('Bricolage')
assert brico['players'][jbr]['activeTinkerTokenId']==3

# R-096 : le passage implicite et le passage effectivement joué donnent le même score.
from boosters import points_passage
temoin=deepcopy(base)
joueur=temoin['players'][pid]
joueur.update(boosterId=6,hasPassed=0,techs=[
    dict(techId=21,isCovered=0,isActionUsed=0),
    dict(techId=20,isCovered=1,isActionUsed=0)])
temoin['board'].update(roundNum=3,availBoosters=[7])
temoin['income'][pid]=[0,0,0,0,[],[],[],2]
effets={}
analyze(temoin,effets,ignorer_alliances=True)
action=next(e for (g,_),e in effets.items() if g=='Passer')
bonus=points_passage(temoin,pid)
assert bonus==action['pv'] and action['pv_tech_passage']>0 and bonus>action['pv_tech_passage']
passe,_=appliquer(temoin,'Passer',action)
attendu=joueur['score']+bonus+2
assert prochaine_manche(temoin,pid,7,ZERO)['players'][pid]['score']==attendu
for marque in (1,True,'1','true'):
    passe['players'][pid]['hasPassed']=marque
    assert points_passage(passe,pid)>0
    assert prochaine_manche(passe,pid,7,ZERO)['players'][pid]['score']==attendu
print('Passage implicite ou déjà payé : même score à l’ouverture, revenus en PV inclus.')

# R-176/R-217 : cycle complet, choix obligatoire, retrait même sans utilisation.
from factions import tuiles_bricolage, choisir_bricolage
from plans import meilleure_action
cycle=deepcopy(brico)
cycle['board']['roundNum']=1
cycle['gamestate']['name']='statePlayerTurn'
cycle['players'][jbr].update(activeTinkerTokenId=0,remainingTinkerTokens=list(range(1,7)),hasUsedPiAction=0)
initial=deepcopy(cycle)
for manche,tuile in enumerate((2,1,3,6,4,5),1):
    p=cycle['players'][jbr]
    assert cycle['board']['roundNum']==manche
    attendues=set(range(1,4) if manche<=3 else range(4,7)).intersection(p['remainingTinkerTokens'])
    assert set(tuiles_bricolage(p,cycle['board']))==attendues and tuile in attendues
    phase={**cycle,'gamestate':{**cycle['gamestate'],'name':'stateIncomeChoice'}}
    lignes=analyze(phase,ignorer_alliances=True)['Bricolage']
    assert {int(label.split('Choisir la tuile ')[1].split(' ')[0]) for label,_,_ in lignes}==attendues
    for t in range(1,7):
        assert (choisir_bricolage(p,cycle['board'],t) is not None)==(t in attendues)
    selection=choisir_bricolage(p,cycle['board'],tuile)
    assert p['activeTinkerTokenId']==0 and tuile in p['remainingTinkerTokens']
    assert selection['activeTinkerTokenId']==tuile and tuile not in selection['remainingTinkerTokens']
    assert not tuiles_bricolage(selection,cycle['board'])
    assert choisir_bricolage(selection,cycle['board'],tuile) is None
    # Représentation BGA alternative : la tuile active peut encore figurer dans le stock.
    selection['remainingTinkerTokens']=list(p['remainingTinkerTokens'])
    selection['hasUsedPiAction']=int(manche%2==0)
    cycle={**cycle,'players':{**cycle['players'],jbr:selection}}
    if manche<6:
        cycle=prochaine_manche(cycle,jbr,3,ZERO,differer_gaia=True)
        assert cycle['players'][jbr]['activeTinkerTokenId']==0
        assert cycle['players'][jbr]['hasUsedPiAction']==0
        assert tuile not in cycle['players'][jbr]['remainingTinkerTokens']
incomplet=deepcopy(initial)
incomplet['players'][jbr]['remainingTinkerTokens']=[4,5,6]
assert meilleure_action(incomplet,jbr) is None
hors_extension=deepcopy(initial)
hors_extension['board']['config']['lostFleet']=False
assert not tuiles_bricolage(hors_extension['players'][jbr],hors_extension['board'])
assert initial['players'][jbr]['remainingTinkerTokens']==list(range(1,7))
print('R-176/R-217 : cycle de six manches, choix et retraits, refus des choix périmés et état incomplet.')


# R-089/R-194 : les actions personnelles occupent le tour normal.
# Les sous-choix légitimes ne permettent pas de déclencher une autre action.
interdites=('stateChargePwr','stateGainTech','stateExtraMineBuild','statePlaceLost',
            'stateIncomeChoice','stateFreeAction')
def verifier_personnelle(source,groupe,effet):
    avant=deepcopy(source)
    res=appliquer(source,groupe,effet)
    assert res is not None, (groupe,'transition nominale')
    assert appliquer(res[0],groupe,effet) is None, (groupe,'déjà utilisée')
    for phase in interdites:
        bloque=deepcopy(source)
        bloque['gamestate']['name']=phase
        copie=deepcopy(bloque)
        assert appliquer(bloque,groupe,effet) is None, (groupe,phase)
        assert bloque==copie
    assert source==avant

perso=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid_p=str(perso['gamestate']['active_player'])
jp=perso['players'][pid_p]
perso['gamestate']['name']='statePlayerTurn'
jp.update(raceId=1,hasPassed=0,hasUsedAcademyAction=0,gold=15,ore=10,knowledge=8,qic=8,
          techs=[dict(techId=t,isActionUsed=0,isCovered=0) for t in (9,10,11,12)])
jp['buildings']['8']=0
effets={}
analyze(perso,effets,ignorer_alliances=True)
acad=next(e for (g,_),e in effets.items() if g=='Académie' and not e['construction'])
verifier_personnelle(perso,'Académie',acad)
absente=deepcopy(perso)
absente['players'][pid_p]['buildings']['8']=1
assert appliquer(absente,'Académie',acad) is None, 'académie non construite'
for (g,_),e in effets.items():
    if g=='Action technologique':
        verifier_personnelle(perso,g,e)
        cumule={**e,'action':13}
        test=deepcopy(perso)
        test['players'][pid_p]['boosterId']=1
        test['board']['usedActions'][13]=0
        assert appliquer(test,g,cumule) is None, ('cumul',e['tech_utilisee'])
assert len([e for (g,_),e in effets.items() if g=='Action technologique'])==4
for race,numero,action,famille in [
    (4,1,13,'Booster terraformation'),(4,2,14,'Booster portée'),
    (4,2,16,'Exploration Gleens'),(18,2,17,'Exploration des Géants'),
    (1,14,15,'Booster Projet Gaia'),
]:
    source=deepcopy(perso)
    j=source['players'][pid_p]
    j.update(raceId=race,boosterId=numero,ore=15,gold=30,qic=10,numAvailGaiaformers=1)
    source['board']['usedActions'][action]=0
    effets={}
    analyze(source,effets,ignorer_alliances=True)
    e=next(e for (g,_),e in effets.items() if g==famille)
    verifier_personnelle(source,famille,e)
    if action in (16,17):
        # Extension p. 11 : pouvoir réservé à la faction, une action unique.
        avant=deepcopy(source)
        autre=deepcopy(source)
        autre['players'][pid_p]['raceId']=1
        copie=deepcopy(autre)
        assert appliquer(autre,famille,e) is None, (famille,'autre faction')
        assert autre==copie
        sans_extension=deepcopy(source)
        sans_extension['board']['config']['lostFleet']=False
        copie=deepcopy(sans_extension)
        assert appliquer(sans_extension,famille,e) is None, (famille,'sans extension')
        assert sans_extension==copie
        assert appliquer(source,famille,{**e,'action':0}) is None, (famille,'jeton absent')
        assert appliquer(source,'Mine ordinaire',e) is None, (famille,'groupe incompatible')
        assert appliquer(source,famille,{**e,'construction':None}) is None, (famille,'mine absente')
        assert source==avant
print('Gleens et Géants : deux transitions et dix rejets de préconditions de faction.')
print('10 actions personnelles : transitions, consommation, 60 rejets hors phase et immutabilité.')

# V110 : le passage est gratuit et exclusif (base p.16, actions 6-9).
# Le paiement d'une autre action, son jeton et sa construction ne sont pas
# des conversions libres. Les gains de puissance du passage sont nuls.
acceptes_v110=[]
for manche_v110 in (3,6):
    etat_v110=json.loads(Path(__file__).with_name('coup61.json').read_text())
    pid_v110=str(etat_v110['gamestate']['active_player'])
    j_v110=etat_v110['players'][pid_v110]
    etat_v110['gamestate'].update(name='statePlayerTurn',args=[])
    etat_v110['board'].update(roundNum=manche_v110,availBoosters=[3,9,13])
    etat_v110['board']['usedActions'][1]=0
    j_v110.update(raceId=1,boosterId=7,hasPassed=0,research=[0]*7,techs=[],
                  gold=10,ore=6,knowledge=4,qic=4,power=[0,2,2,0])
    effets_v110={}
    analyze(etat_v110,effets_v110,ignorer_alliances=True)
    passer_v110=next(e for (g,_),e in effets_v110.items() if g=='Passer')
    mine_v110=next(h for row in etat_v110['map'].values() for h in row.values()
                   if any(str(b['playerId'])==pid_v110 and b['buildingId']==4 for b in h['buildings']))
    avant_v110=deepcopy(etat_v110)
    nominal_v110=appliquer(etat_v110,'Passer',passer_v110,indice_paiement=0)
    assert nominal_v110 is not None
    apres_v110=nominal_v110[0]['players'][pid_v110]
    assert apres_v110['hasPassed'] and apres_v110['gold']==10 and apres_v110['power']==j_v110['power']
    for nom_v110,modif_v110 in (
        ('jeton gratuit bol III',{'jetons_iii':1}),
        ('paiement indû',{'cout':(1,0,0,0,0,0,0)}),
        ('consommation case commune',{'action':1}),
        ('amélioration gratuite',{'construction':((mine_v110['q'],mine_v110['r']),5)}),
    ):
        res_v110=appliquer(etat_v110,'Passer',{**passer_v110,**modif_v110},indice_paiement=0)
        if res_v110 is not None:
            etat_apres_v110=res_v110[0]
            apres_v110=etat_apres_v110['players'][pid_v110]
            assert apres_v110['hasPassed']
            if nom_v110=='jeton gratuit bol III':
                assert apres_v110['power'][3]==j_v110['power'][3]+1
            elif nom_v110=='paiement indû':
                assert apres_v110['gold']==9
            elif nom_v110=='consommation case commune':
                assert etat_apres_v110['board']['usedActions'][1]==int(pid_v110)
            else:
                h=etat_apres_v110['map'][str(mine_v110['q'])][str(mine_v110['r'])]
                assert any(str(b['playerId'])==pid_v110 and b['buildingId']==5 for b in h['buildings'])
            acceptes_v110.append((manche_v110,nom_v110))
        assert etat_v110==avant_v110
assert not acceptes_v110,('V110 effets illégaux lors du passage',acceptes_v110)
print('V110 : deux passages nominaux, huit refus de cumul, immutabilite.')
