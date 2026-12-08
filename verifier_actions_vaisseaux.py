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


# V145 : acquisitions QIC et réactivation de tuiles possédées.
# Base p.13/23, extension p.13/15. Aucun changement de stratégie.
erreurs_v145=[]
nominal_v145=0
for extension in (False,True):
    for race in (1,4,5):
        d=deepcopy(source)
        d['gamestate']['name']='statePlayerTurn'
        d['board']['config']['lostFleet']=extension
        d['board']['techs']=[1,2,5,4,3,6,7,8,9]
        d['board']['advTechs']=[0]*len(d['board']['advTechs'])
        d['board']['roundBonus'][d['board']['roundNum']]=3
        for action in (7,10,30,34):
            d['board']['usedActions'][action]=0
        j=d['players'][pid]
        j.update(raceId=race,hasPassed=0,gold=10,ore=6,knowledge=8,qic=8,
                 research=[0,0,0,0,0,0,0],techs=[],artifacts=[],
                 fedTiles=[{'fedTokenId':4,'isGreen':0},{'fedTokenId':3,'isGreen':1}])
        j['buildings']['8']=0
        if extension:
            j['fedTiles'].append({'fedTokenId':17,'isGreen':0})
        choix={}
        analyze(d,choix,ignorer_alliances=True)
        gt='Technologie via Rébellion' if extension else 'Technologie QIC'
        ga='Alliance via Crépuscule' if extension else 'Alliance via QIC'
        cas=[(gt,next(e for (g,_),e in choix.items() if g==gt and e['tech']==3),34 if extension else 10,3 if extension else 4)]
        cas.extend((ga,next(e for (g,_),e in choix.items() if g==ga and e['tuile']==t),30 if extension else 7,3)
                   for t in ((3,4,17) if extension else (3,4)))
        avant=deepcopy(d)
        for g,e,action,prix in cas:
            assert e['action']==action and e['cout']==(0,0,0,prix,0,0,0)
            suite,_=appliquer(d,g,e,indice_paiement=0)
            p=suite['players'][pid]
            assert suite['board']['usedActions'][action]==int(pid)
            assert p['qic']==j['qic']-prix
            assert p['fedTiles']==j['fedTiles']
            if g==gt:
                assert any(t['techId']==3 for t in p['techs'])
                assert p['score']==j['score']+7
            else:
                assert p['score']==j['score']+{3:8,4:7,17:7}[e['tuile']]
                assert e['gains']==({'minerai':2} if e['tuile']==4 else {})
                assert (e['jetons_i'],e['jetons_iii'])=={3:(2,0),4:(0,0),17:(2,1)}[e['tuile']]
            nominal_v145+=1
            mutations=[('gratuit',{'cout':(0,)*7}),('sans case',{'action':None}),
                       ('PV',{'pv':e['pv']+1}),('detail',{'detail_pv':{'Action':99}}),
                       ('gains',{'gains':{'credits':9}}),('charge',{'charge':e['charge']+1}),
                       ('jetons',{'jetons_i':e['jetons_i']+1})]
            if g==gt:
                mutations.append(('sans technologie',{'tech':None,'piste':0}))
            else:
                mutations.append(('tuile non possédée',{'tuile':5}))
            for motif,modif in mutations:
                if appliquer(d,g,{**e,**modif},indice_paiement=0) is not None:
                    erreurs_v145.append((extension,race,g,e['tuile'],motif))
            assert d==avant
print('V145 :',nominal_v145,'transitions nominales ;',len(erreurs_v145),'acceptations illicites',erreurs_v145)
assert not erreurs_v145,'V145 acquisitions QIC / réactivation Alliance'


# V167 : extension p.9 (exploration), p.11 (Gleens), p.13-14 (factions/portée).
# Six factions, quatre modes possibles, rang réévalué et absence de colonisation.
from objectifs import compteurs
n_v167=0
for race in (1,4,5,10,13,14):
    d=deepcopy(source)
    d['gamestate']['name']='statePlayerTurn'
    d['board']['config']['lostFleet']=True
    j=d['players'][pid]
    j.update(raceId=race,score=20,hasPassed=0,numShuttles=2,boosterId=2,
             gold=10,ore=6,knowledge=8,qic=12,power=[0,4,0,4],
             research=[0,0,0,0,0,0,0],techs=[],artifacts=[],
             race5brainstonePos=1 if race==5 else -1)
    j['buildings']['8']=0
    for v in d['board']['lostFleet']['ships']:
        v['playerIds']=[int(pid)] if v['type']==18 else []
    for a in (14,16,37):
        d['board']['usedActions'][a]=0
    avant=deepcopy(d)
    offres={}
    analyze(d,offres,ignorer_alliances=True)
    explorations={e['action'] or 0:e for (g,_),e in offres.items()
                  if g=='Explorer' and e['vaisseau']==15}
    assert set(explorations)==({0,14,16,37} if race==4 else {0,14,37}), (race,explorations.keys())
    for action,e in explorations.items():
        assert e['pv']==-(7 if race==10 else 5)
        assert e['cout'][2]==int(action==37)
        assert e['cout'][5]==int(race in (13,14))
        assert bool(e['pierre_gaia'])==(race==5)
        assert e['charge']==0
        resultat=appliquer(d,'Explorer',e,indice_paiement=0)
        assert resultat is not None,(race,action)
        suite,_=resultat
        p=suite['players'][pid]
        assert p['score']==20-(7 if race==10 else 5) and p['numShuttles']==1
        assert next(v for v in suite['board']['lostFleet']['ships'] if v['type']==15)['playerIds']==[int(pid)]
        assert suite['map']==d['map'] and compteurs(suite,pid)==compteurs(d,pid)
        if race==5:
            assert p['race5brainstonePos']==0
        if action:
            assert suite['board']['usedActions'][action]==int(pid)
        assert appliquer(suite,'Explorer',e,indice_paiement=0) is None
        assert d==avant
        n_v167+=1
    if race==1:
        e=explorations[0]
        suite,_=appliquer(d,'Explorer',e,indice_paiement=0)
        occupe=deepcopy(d)
        autre=next(k for k in d['players'] if k!=pid)
        next(v for v in occupe['board']['lostFleet']['ships'] if v['type']==15)['playerIds']=[int(autre)]
        avant_occupe=deepcopy(occupe)
        apres,_=appliquer(occupe,'Explorer',e,indice_paiement=0)
        # Le deuxième joueur charge deux jetons. Aucun changement de coût en PV.
        initial=suite['players'][pid]['power']
        final=apres['players'][pid]['power']
        assert initial[1]>=2 and final==[initial[0],initial[1]-2,initial[2]+2,initial[3]]
        assert apres['players'][pid]['score']==suite['players'][pid]['score']
        assert occupe==avant_occupe
print('V167 :',n_v167,'explorations nominales, refus des répétitions et rang courant.')

# V168 : extension p.9 : troisième explorateur, stock nul, PV insuffisants.
d=deepcopy(source)
d['gamestate']['name']='statePlayerTurn'
d['board']['config']['lostFleet']=True
j=d['players'][pid]
j.update(raceId=1,score=20,hasPassed=0,numShuttles=2,gold=10,ore=6,knowledge=8,
         qic=12,power=[0,4,0,4],research=[0,0,0,0,0,0,0],techs=[],artifacts=[])
for v in d['board']['lostFleet']['ships']:
    v['playerIds']=[int(k) for k in d['players'] if k!=pid] if v['type']==15 else []
offres={}
analyze(d,offres,ignorer_alliances=True)
e=next(e for (g,_),e in offres.items() if g=='Explorer' and e['vaisseau']==15 and not e['action'])
assert e['charge']==2
avant=deepcopy(d)
suite,_=appliquer(d,'Explorer',e,indice_paiement=0)
assert suite['players'][pid]['power']==[0,2,2,4]
assert d==avant
for cle,valeur in (('numShuttles',0),('score',4)):
    interdit=deepcopy(d)
    interdit['players'][pid][cle]=valeur
    avant=deepcopy(interdit)
    offres={}
    analyze(interdit,offres,ignorer_alliances=True)
    assert not any(g=='Explorer' for g,_ in offres),cle
    assert appliquer(interdit,'Explorer',e,indice_paiement=0) is None,cle
    assert interdit==avant
print('V168 : troisième explorateur, refus sans navette et sans PV ; immutabilité.')
