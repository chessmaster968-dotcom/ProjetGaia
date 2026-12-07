"""R-116/122/123 : génération ET rejeu des douze actions de vaisseau (livret p. 10)."""
from copy import deepcopy
import json
from pathlib import Path
from analyse import analyze, ACTIONS_VAISSEAUX
from sequences import appliquer

source=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=str(source['gamestate']['active_player'])
p=source['players'][pid]
board=source['board']
p.update(gold=15,ore=10,knowledge=8,qic=6,power=[0,0,0,6],numAvailGaiaformers=1,
         fedTiles=[{'fedTokenId':4,'isGreen':0},{'fedTokenId':11,'isGreen':1}],
         techs=[{'techId':30,'coveredTechId':3,'isCovered':0,'isActionUsed':0}])
for ship in board['lostFleet']['ships']:
    ship['playerIds']=[int(pid)]
cases=[h for row in source['map'].values() for h in row.values()]
for typ in (9,11):
    cible=next(h for h in cases if not h['buildings'] and 0<h['planetType']<9)
    cible['planetType']=typ
# Table explicite indépendante du code de production.
attendu={30:18,31:16,32:15,33:17,34:17,35:16,36:15,37:18,38:16,39:18,40:17,41:15}
assert ACTIONS_VAISSEAUX==attendu
for action in attendu:
    board['usedActions'][action]=0
original=deepcopy(source)
offres={}
analyze(source,offres,ignorer_alliances=True)
for action,navire in attendu.items():
    choix=[(g,e) for (g,l),e in offres.items() if e['action']==action]
    assert choix,action
    # Choisir une vraie transition positive et non un effet artificiel.
    valide=None
    for g,e in choix:
        if e['incomplet'] or e.get('tuile') in (11,12,13):
            continue
        resultat=appliquer(source,g,e)
        if resultat:
            valide=(g,e,resultat[0])
            break
    assert valide,action
    g,e,suite=valide
    assert str(suite['board']['usedActions'][action])==pid,action
    # Une case partagée consomme un tour : une offre ancienne ne peut
    # pas être rejouée pendant une réponse ou un choix obligatoire.
    for phase in ('stateChargePwr','stateGainTech','stateExtraMineBuild','statePlaceLost','stateIncome','stateConvert'):
        d=deepcopy(source)
        d['gamestate']['name']=phase
        avant=deepcopy(d)
        assert appliquer(d,g,e) is None,(action,phase)
        assert d==avant
    for motif in ('acces','occupee','extension_absente'):
        d=deepcopy(source)
        ship=next(v for v in d['board']['lostFleet']['ships'] if v['type']==navire)
        if motif=='acces':
            # L'adversaire seul possède une navette ; les autres vaisseaux restent accessibles.
            ship['playerIds']=[int(autre) for autre in d['players'] if autre!=pid]
        elif motif=='occupee':
            d['board']['usedActions'][action]=int(next(autre for autre in d['players'] if autre!=pid))
        else:
            d['board']['config']['lostFleet']=False
        avant=deepcopy(d)
        assert appliquer(d,g,e) is None,(action,motif)
        assert d==avant
        nouveaux={}
        analyze(d,nouveaux,ignorer_alliances=True)
        assert all(v['action']!=action for v in nouveaux.values()),(action,motif)
assert source==original
# Les anciennes actions QIC sont jouables sans extension, pas avec elle.
d=deepcopy(source)
d['board']['config']['lostFleet']=False
for i in (6,7,10):
    d['board']['usedActions'][i]=0
choix={}
analyze(d,choix,ignorer_alliances=True)
for action in (6,7,10):
    possibles=[(g,e) for (g,l),e in choix.items() if e['action']==action]
    assert possibles,action
    for phase in ('stateChargePwr','stateGainTech','stateExtraMineBuild','statePlaceLost','stateIncome','stateConvert'):
        hors_tour=deepcopy(d)
        hors_tour['gamestate']['name']=phase
        avant=deepcopy(hors_tour)
        assert all(appliquer(hors_tour,g,e) is None for g,e in possibles),(action,phase)
        assert hors_tour==avant
    interdit=deepcopy(d)
    interdit['board']['config']['lostFleet']=True
    assert all(appliquer(interdit,g,e) is None for g,e in possibles),action
print('12 actions de vaisseau : accès individuel, occupation, activation de l’extension ; 3 actions QIC de base recouvertes.')

# Les cinq actions de puissance à effet direct, sans choix secondaire.
for action in (1,2,3,4,5):
    etat=deepcopy(source)
    etat['board']['usedActions'][action]=0
    etat['players'][pid]['power']=[0,0,0,8]
    effets={}
    analyze(etat,effets,ignorer_alliances=True)
    g,e=next((g,e) for (g,l),e in effets.items() if e['action']==action)
    assert appliquer(etat,g,e) is not None,action
    for phase in ('stateChargePwr','stateGainTech','stateExtraMineBuild','statePlaceLost','stateIncome','stateConvert'):
        hors_tour=deepcopy(etat)
        hors_tour['gamestate']['name']=phase
        avant=deepcopy(hors_tour)
        assert appliquer(hors_tour,g,e) is None,(action,phase)
        assert hors_tour==avant
print('Phase normale obligatoire pour les 12 actions de vaisseau, 3 QIC de base et 5 actions de puissance.')


# V144 : tarifs et effets immédiats des actions QIC de score et de l'échange.
# Base p.23, extension p.13-14 (appendice II). Oracles indépendants.
erreurs_v144=[]
nominal_v144=0
for extension,bonus in ((False,False),(True,False),(True,True)):
    for race,academie in ((1,False),(4,False),(4,True)):
        d=deepcopy(source)
        d['gamestate']['name']='statePlayerTurn'
        d['board']['config']['lostFleet']=extension
        for action in (6,31,32,33):
            d['board']['usedActions'][action]=0
        j=d['players'][pid]
        j.update(raceId=race,hasPassed=0,gold=10,ore=6,knowledge=8,qic=8,
                 artifacts=[],techs=[{'techId':9,'isCovered':0,'isActionUsed':0}])
        j['buildings']['8']=0 if academie else 1
        if extension:
            j['techs'] += [{'techId':8,'isCovered':1,'isActionUsed':0},
                          {'techId':35 if bonus else 13,'isCovered':0,'isActionUsed':0,'coveredTechId':8}]
        types=len({h['planetType'] for row in d['map'].values() for h in row.values()
                   if any(str(b['playerId'])==pid and b['buildingId']>=4 for b in h['buildings'])})
        pv=(2 if extension else 3)+types
        if bonus:
            pv+=4
        cas=[('Action QIC',32 if extension else 6,(0,0,0,2,0,0,0),pv,{})]
        if extension:
            cas += [('Action QIC via T. F. Mars',31,(0,0,0,2,0,0,0),4+4*int(bonus),{}),
                    ('Échange via Rébellion',33,(0,0,2,0,0,0,0),0,
                     {'credits':2,'minerai' if race==4 and not academie else 'qic':1})]
        choix={}
        analyze(d,choix,ignorer_alliances=True)
        avant=deepcopy(d)
        for g,action,cout,pv,gains in cas:
            e=next(e for (famille,_),e in choix.items() if famille==g)
            assert (e['action'],e['cout'],e['pv'],e['gains'])==(action,cout,pv,gains),(g,race,academie,bonus)
            suite,_=appliquer(d,g,e,indice_paiement=0)
            assert suite['players'][pid]['score']==j['score']+pv
            assert suite['board']['usedActions'][action]==int(pid)
            nominal_v144+=1
            for motif,modif in [('gratuit',{'cout':(0,)*7}),('sans case',{'action':None}),
                    ('autre case',{'action':1}),('PV',{'pv':pv+1}),
                    ('detail PV',{'detail_pv':{'Action':pv+1}}),('prime',{'bonus_manche':99}),
                    ('gains',{'gains':{'minerai':3}}),('charge',{'charge':1}),
                    ('jetons',{'jetons_i':1})]:
                if appliquer(d,g,{**e,**modif},indice_paiement=0) is not None:
                    erreurs_v144.append((g,extension,race,academie,bonus,motif))
            assert d==avant
print('V144 :',nominal_v144,'transitions nominales ;',len(erreurs_v144),'acceptations illicites',erreurs_v144)
assert not erreurs_v144,'V144 récompenses directes QIC / échange'
