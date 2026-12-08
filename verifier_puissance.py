"""Vérifier les transitions de puissance et leurs branchements dans le générateur."""
from copy import deepcopy
from itertools import product
import json
from pathlib import Path

from analyse import analyze
from puissance import Bols, charge_recherche, reactions, revenus

for i, ii, iii, pierre, demande in product(range(4), range(4), range(3), range(-1,4), range(12)):
    avant = Bols(2,i,ii,iii,pierre)
    for priorite in (False, True):
        apres, charge = avant.charger(demande, priorite)
        assert charge == min(demande, 2*i+ii+{1:2,2:1}.get(pierre,0))
        assert apres.gaia==2 and apres.i+apres.ii+apres.iii==i+ii+iii
        assert apres.ii+2*apres.iii + max(0, apres.pierre-1) == ii+2*iii+max(0,pierre-1)+charge
assert Bols(0,2,1,0).charger(3)[0]==Bols(0,0,2,1)
assert len(revenus(Bols(0,0,1,0),[1],[1]))==2
assert revenus(Bols(0,0,0,0),[],[],2)==[Bols(0,0,0,2)]

sample=json.loads(Path(__file__).with_name('coup61.json').read_text())
d=deepcopy(sample)
p=d['players']['1']
p.update(power=[0,2,1,0],score=1)
options=list(reactions(p,5))
assert options[1][1:]==(Bols(0,0,3,0),1)
assert p['power']==[0,2,1,0]
p.update(raceId=5,race5brainstonePos=2,power=[0,0,1,0],score=9)
assert len({s for _,s,_ in reactions(p,1)})>=3

p.update(raceId=1,race5brainstonePos=-1,power=[0,2,1,0],knowledge=10,gold=20,ore=12,qic=8)
p['research'][1]=2
p['techs']=[{'techId':9,'isActionUsed':0,'isCovered':0}]
def projections():
    sorties={}
    analyze(d,sorties)
    return sorties
def etats(sorties,groupe,debut=''):
    return {e for (g,l),v in sorties.items() if g==groupe and l.startswith(debut) for e in v['bols']}

s=projections()
assert etats(s,'Recherche','Terraformation')=={Bols(0,0,2,1)}
assert etats(s,'Action technologique')=={Bols(0,0,1,2)}
assert any(v['offres'] for (g,l),v in s.items() if g=='Mine ordinaire')
assert all(not v['offres'] for (g,l),v in s.items() if g=='Recherche')
p['techs'][0]['isActionUsed']=1
assert not etats(projections(),'Action technologique')
p['research'][5]=4
assert charge_recherche(p,5)==6
d['gamestate'].update(name='stateIncomeChoice',args=[[1],[1]])
assert etats(projections(),'Revenus')==set(revenus(Bols.joueur(p),[1],[1]))
d['gamestate'].update(name='stateChargePwr',args=[3])
assert etats(projections(),'Charge passive','Charger')=={Bols(0,0,2,1)}

d=deepcopy(sample)
p=d['players']['1']
p.update(score=20,numShuttles=2,power=[0,2,1,0],qic=8,raceId=5,race5brainstonePos=2)
ship=d['board']['lostFleet']['ships'][0]
ship['playerIds']=[2]
assert Bols(0,0,3,0,0) in etats(projections(),'Explorer')
p.update(raceId=13,race5brainstonePos=-1)
assert Bols(0,0,1,1) in etats(projections(),'Explorer')
d['gamestate']['name']='statePlaceLost'
assert any(v['offres'] for v in projections().values())

from puissance import appliquer_reaction
adversaire={'power':[0,1,1,0],'raceId':1,'score':2,'buildings':{'9':0}}
choix,etat,_=list(reactions(adversaire,3))[1]
suivant=appliquer_reaction(adversaire,3,choix,etat)
assert suivant['power']==[0,0,0,2] and suivant['score']==0 and adversaire['score']==2
assert appliquer_reaction(adversaire,3,'Décliner',Bols.joueur(adversaire))['score']==2

# Recherche payée avec une conversion : charger les bols après la dépense.
d=deepcopy(sample)
p=d['players']['1']
p.update(power=[0,0,0,4],raceId=1,knowledge=3,ore=0,gold=0,qic=0)
p['research'][1]=2
assert etats(projections(),'Recherche','Terraformation')=={Bols(0,1,3,0)}
# L'ordre réel des lots peut créer une issue inaccessible en les fusionnant.
assert len(revenus(Bols(0,0,0,0),[1,1],[1]))==3

# Même case pour les quatre rangs, avec plafonnement par les bols.
d=deepcopy(sample)
p=d['players']['1']
p.update(raceId=1,score=20,numShuttles=3,qic=8,power=[0,3,0,0])
vaisseau=d['board']['lostFleet']['ships'][0]
case=next(h for row in d['map'].values() for h in row.values() if h['planetType']==vaisseau['type'])
cible=f"({case['q']}, {case['r']})"
for rang,n in enumerate([0,2,2,3]):
    vaisseau['playerIds']=[2,3,4][:rang]
    assert etats(projections(),'Explorer',cible)=={Bols(0,3-n,n,0)}
vaisseau['playerIds']=[1]
assert not etats(projections(),'Explorer',cible)

# Aucun gain adverse au placement initial ou à l'échange Ambas.
p['raceId']=6
assert all(not v['offres'] for (g,_),v in projections().items() if g=='Institut Ambas')
d['gamestate']['name']='stateSetupPlaceMine'
assert all(not v['offres'] for v in projections().values())

print('Charges, plafonds, conservation, ordre des revenus et déclencheurs vérifiés.')

# Explorer ouvre les actions du vaisseau et ne crée ni planète ni origine de portée.
from sequences import appliquer
from objectifs import compteurs
for race,prix in [(1,5),(5,5),(10,7),(13,5),(14,5)]:
    d=deepcopy(sample)
    p=d['players']['1']
    p.update(raceId=race,score=prix,numShuttles=1,qic=8,power=[0,3,0,0],
             race5brainstonePos=1 if race==5 else -1)
    mars=next(s for s in d['board']['lostFleet']['ships'] if s['type']==16)
    mars['playerIds']=[2]
    anciennes=projections()
    coup=next(e for (g,l),e in anciennes.items() if g=='Explorer' and e['vaisseau']==16 and 'Portée normale' in l)
    suivant,chemin=appliquer(d,'Explorer',coup)
    apres=suivant['players']['1']
    assert apres['score']==0 and apres['numShuttles']==0
    assert sum(apres['power'])==3+chemin.count('1 minerai → 1 jeton I')-int(race in (13,14))
    assert apres['race5brainstonePos']==(0 if race==5 else -1)
    assert compteurs(d,'1')==compteurs(suivant,'1') and suivant['map']==d['map']
    options=analyze(suivant,ignorer_alliances=True)
    assert 'Action QIC via T. F. Mars' in options and 'Explorer' not in options
    assert mars['playerIds']==[2] and p['numShuttles']==1

# Projet normal et deux projets immédiats, puis mine sur la planète réservée.
d=deepcopy(sample)
p=d['players']['1']
p.update(raceId=1,boosterId=14,numAvailGaiaformers=1,power=[0,6,0,2],qic=8,ore=1,gold=2)
p['research'][4]=1
mars=next(s for s in d['board']['lostFleet']['ships'] if s['type']==16)
mars['playerIds']=[1]
for action in (15,38):
    d['board']['usedActions'][action]=0
effets=projections()
for g in ('Projet Gaia','Projet Gaia via T. F. Mars','Booster Projet Gaia'):
    coup=next(e for (famille,_),e in effets.items() if famille==g)
    suite,_=appliquer(d,g,coup)
    q,r=map(str,coup['cible'])
    case=suite['map'][q][r]
    assert case['planetType']==(9 if g=='Projet Gaia' else 8)
    assert case['buildings'][0]['buildingId']==2 and d['map'][q][r]['buildings']==[]
    assert suite['players']['1']['numAvailGaiaformers']==0
    assert suite['players']['1']['power'][0]==(6 if g=='Projet Gaia' else 0)
    options={}
    analyze(suite,options,ignorer_alliances=True)
    mines=[e for (famille,_),e in options.items() if famille=='Mine ordinaire' and e['construction']==(coup['cible'],4)]
    if g=='Projet Gaia':
        assert not mines
    else:
        assert mines and mines[0]['cout']==(2,1,0,0,0,0,0)
        apres_mine,_=appliquer(suite,'Mine ordinaire',mines[0])
        assert apres_mine['players']['1']['numAvailGaiaformers']==1

# Sur le même paiement, la pierre défaussée disparaît, celle du projet va en Gaia.
depart=Bols(0,5,0,0,1)
assert set(depart.payer_avec_pierre(0,6,1))=={Bols(0,0,0,0,-1)}
assert set(depart.payer_avec_pierre(0,6,1,True))=={Bols(5,0,0,0,0)}
d=deepcopy(sample)
p=d['players']['1']
p.update(raceId=5,race5brainstonePos=1,power=[0,5,0,0],ore=0,qic=3,gold=0,knowledge=0,numAvailGaiaformers=1)
p['research'][4]=1
assert etats(projections(),'Projet Gaia') and Bols(5,0,0,0,0) in etats(projections(),'Projet Gaia')

# La colonne Coût affiche tous les frais, indépendamment des conversions de portée.
for race,prix in [(1,5),(5,5),(10,7),(13,5),(14,5)]:
    d=deepcopy(sample)
    p=d['players']['1']
    p.update(raceId=race,score=prix,numShuttles=1,qic=8,power=[0,3,0,0],
             race5brainstonePos=1 if race==5 else -1)
    effets={}
    options=analyze(d,effets,ignorer_alliances=True)['Explorer']
    assert options and all(f'{prix} PV' in cout and effets['Explorer',label]['pv']==-prix for label,cout,_ in options)
    assert all(('pierre-esprit' in cout)==(race==5) for _,cout,_ in options)
    p['score']-=1
    assert not analyze(d,ignorer_alliances=True).get('Explorer')

# Une offre de valeur 3 ne représente pas nécessairement trois charges réalisables.
d=deepcopy(sample)
p=d['players']['1']
p.update(raceId=1,gold=10,ore=6,qic=12)
cible=next(h for row in d['map'].values() for h in row.values() if not h['buildings'] and h['planetType']==1)
voisin=next(h for row in d['map'].values() for h in row.values() if h!=cible and
            max(abs(h['q']-cible['q']),abs(h['r']-cible['r']),abs(h['q']+h['r']-cible['q']-cible['r']))<=2)
voisin.update(planetType=5,buildings=[{'playerId':2,'buildingId':9,'isPartOfFed':0}])
adverse=d['players']['2']
for j in ('2','3'):
    d['players'][j].update(raceId=1,power=[0,0,0,3],score=5,race5brainstonePos=-1)
def mine_cible():
    choix={}
    analyze(d,choix,ignorer_alliances=True)
    return next(e for (g,_),e in choix.items() if g=='Mine ordinaire' and e['cible']==(cible['q'],cible['r']))
mine=mine_cible()
assert mine['offres']['2']>=3 and mine['charge_adverse']==0
adverse.update(raceId=5,power=[0,0,1,1],race5brainstonePos=2,score=1,gold=0,ore=0,knowledge=0,qic=0)
adverse['buildings']['9']=1
d['board']['roundNum']=6
mine=mine_cible()
assert mine['charge_adverse']==2
# En première manche, la réponse simulée des Taklons avec institut peut
# payer un PV et gagner un jeton, même après avoir passé.
adverse['buildings']['9']=0
d['board']['roundNum']=1
adverse.update(power=[0,0,2,0],score=1,race5brainstonePos=2,hasPassed=1)
suite,_=appliquer(d,'Mine ordinaire',mine_cible())
reaction=suite['players']['2']
assert reaction['score']==0 and reaction['hasPassed'] and sum(reaction['power'])==3
assert adverse['score']==1 and adverse['power']==[0,0,2,0]

# Le détail exposé au joueur doit correspondre à la réaction réellement appliquée.
from plans import jouer
etat=jouer(d,'Mine ordinaire',mine_cible())
trace=next(c for c in etat['derniere_action']['charges_passives'] if c['joueur']=='2')
assert trace['offre']>=3 and trace['cout_pv']==1 and trace['choix'].startswith('Charger 2')
assert etat['players']['2']==reaction


# R-119/120/121 : une exploration prévue avant le tour adverse doit recevoir
# la charge de la place effectivement occupée (livret extension p. 9).
def exploration(etat, type_vaisseau=16):
    effets={}
    analyze(etat,effets,ignorer_alliances=True)
    return next(e for (g,l),e in effets.items() if g=='Explorer'
                and e['vaisseau']==type_vaisseau and 'Portée normale' in l)

d=deepcopy(sample)
p=d['players']['1']
p.update(raceId=1,score=20,numShuttles=3,qic=8,power=[0,3,0,0],
         race5brainstonePos=-1)
mars=next(v for v in d['board']['lostFleet']['ships'] if v['type']==16)
mars['playerIds']=[]
ancien=exploration(d)
assert ancien['charge']==0
for phase in ('stateChargePwr','stateGainTech','stateExtraMineBuild','statePlaceLost','stateIncome','stateConvert'):
    invalide=deepcopy(d)
    invalide['gamestate']['name']=phase
    avant=deepcopy(invalide)
    assert appliquer(invalide,'Explorer',ancien) is None,phase
    assert invalide==avant
for rang,charge in enumerate((0,2,2,3)):
    mars['playerIds']=[2,3,4][:rang]
    frais=exploration(d)
    assert frais['charge']==charge
    avant=deepcopy(d)
    # Le paiement optimisé peut inclure des conversions libres (p. ex. minerai
    # vers jeton I). Il doit être identique pour l'offre ancienne et fraîche.
    suite=appliquer(d,'Explorer',ancien)
    assert suite is not None
    assert suite==appliquer(d,'Explorer',frais),(rang,charge)
    # Isoler la charge du vaisseau en imposant le paiement direct, premier
    # résultat du parcours BFS : aucun autre mouvement de jeton n'est attendu.
    direct=appliquer(d,'Explorer',ancien,indice_paiement=0)
    assert direct is not None and not direct[1],(rang,direct)
    assert direct==appliquer(d,'Explorer',frais,indice_paiement=0),(rang,charge)
    assert direct[0]['players']['1']['power']==[0,3-charge,charge,0],rang
    assert d==avant
for motif in ('sans_extension','sans_navette','deja_explore','pv_insuffisants'):
    invalide=deepcopy(d)
    joueur=invalide['players']['1']
    navire=next(v for v in invalide['board']['lostFleet']['ships'] if v['type']==16)
    if motif=='sans_extension':
        invalide['board']['config']['lostFleet']=False
    elif motif=='sans_navette':
        joueur['numShuttles']=0
    elif motif=='deja_explore':
        navire['playerIds']=[1]
    else:
        joueur['score']=4
    avant=deepcopy(invalide)
    assert appliquer(invalide,'Explorer',ancien) is None,motif
    assert invalide==avant
# Taklons : l'offre ancienne ne peut plus être exécutée si la pierre-esprit
# se trouve désormais en zone Gaia, même avec une navette et assez de PV.
mars['playerIds']=[]
p.update(raceId=5,race5brainstonePos=1)
offre_taklon=exploration(d)
p['race5brainstonePos']=0
avant=deepcopy(d)
assert appliquer(d,'Explorer',offre_taklon) is None
assert d==avant
print('Exploration différée : 4 rangs réévalués, accès, navettes, PV et pierre-esprit vérifiés.')


# R-038/119 : portée et coût des explorations sur l'état courant.
# Position synthétique : Mars à distance 4 de la seule colonie.
d=deepcopy(sample)
p=d['players']['1']
p.update(raceId=1,score=20,numShuttles=2,qic=8,power=[0,3,0,0],
         race5brainstonePos=-1,knowledge=4,boosterId=0,
         techs=[{'techId':41,'isCovered':0,'isActionUsed':0}])
p['research'][2]=0
d['gamestate']['name']='statePlayerTurn'
d['map']={'0':{'0':{'q':0,'r':0,'planetType':1,'tileNum':1,
                  'buildings':[{'playerId':1,'buildingId':4,'isPartOfFed':0}]}},
          '4':{'0':{'q':4,'r':0,'planetType':16,'tileNum':100,'buildings':[]}}}
for navire in d['board']['lostFleet']['ships']:
    navire['playerIds']=[]
ancien=exploration(d)
assert ancien['cout']==(0,0,0,1,0,0,0)
assert appliquer(d,'Explorer',ancien,indice_paiement=0) is not None
recouvert=deepcopy(d)
recouvert['players']['1']['techs'][0]['isCovered']=1
avant=deepcopy(recouvert)
assert appliquer(recouvert,'Explorer',ancien) is None,'exploration avec portée périmée'
assert recouvert==avant
nouveau=exploration(recouvert)
assert nouveau['cout']==(0,0,0,2,0,0,0)
assert appliquer(recouvert,'Explorer',nouveau,indice_paiement=0) is not None
for motif in ('origine_absente','gaiaformeur','vaisseau_absent','portee_amelioree'):
    invalide=deepcopy(d)
    if motif=='origine_absente':
        invalide['map']['0']['0']['buildings']=[]
    elif motif=='gaiaformeur':
        invalide['map']['0']['0']['buildings'][0]['buildingId']=2
    elif motif=='vaisseau_absent':
        del invalide['map']['4']
    else:
        invalide['players']['1']['research'][2]=5
    avant=deepcopy(invalide)
    assert appliquer(invalide,'Explorer',ancien) is None,motif
    assert invalide==avant
# Modes spéciaux : une offre valide doit conserver son coût propre.
for action,race,booster,knowledge in ((14,1,2,0),(16,4,0,0),(37,1,0,1)):
    etat=deepcopy(d)
    j=etat['players']['1']
    j.update(raceId=race,boosterId=booster)
    etat['board']['usedActions'][action]=0
    if action==37:
        next(v for v in etat['board']['lostFleet']['ships'] if v['type']==18)['playerIds']=[1]
    offres={}
    analyze(etat,offres,ignorer_alliances=True)
    e=next(e for (g,_),e in offres.items() if g=='Explorer' and e['action']==action and e['vaisseau']==16)
    assert e['cout']==(0,0,knowledge,0,0,0,0),(action,e['cout'])
    assert appliquer(etat,'Explorer',e,indice_paiement=0) is not None,action
    faux=deepcopy(e)
    faux['cout']=(0,0,0,0,0,0,0) if action==37 else (0,0,0,1,0,0,0)
    assert appliquer(etat,'Explorer',faux) is None,(action,'coût')
    if action==16:
        etat['players']['1']['raceId']=1
        assert appliquer(etat,'Explorer',e) is None,'Gleens requis'
print('Explorations : portée actuelle, origine, cible et quatre modes de paiement vérifiés.')


# R-055 : les instituts initiaux Ivits et Briconautes ne déclenchent
# aucune charge passive, même avec une mine adverse à distance 1.
from factions import HOME
for race in (8,15):
    d=deepcopy(sample)
    pid=str(d['gamestate']['active_player'])
    rival=next(j for j in d['players'] if j!=pid)
    d['players'][pid].update(raceId=race,race5brainstonePos=-1)
    d['players'][pid]['buildings']['9']=1  # Institut disponible lors de l'installation.
    d['players'][rival].update(power=[0,2,2,0],score=10)
    d['gamestate']['name']='stateSetupPlacePI'
    d['map']={'0':{'0':{'q':0,'r':0,'planetType':HOME[race],'tileNum':1,'buildings':[]}},
              '1':{'0':{'q':1,'r':0,'planetType':1,'tileNum':1,'buildings':[
                  {'playerId':int(rival),'buildingId':4,'isPartOfFed':0}]}}}
    avant=deepcopy(d)
    offres={}
    analyze(d,offres,ignorer_alliances=True)
    e,=offres.values()
    assert e['construction']==((0,0),9) and not any(e['cout'])
    assert not e['offres'], ('R-055 institut initial',race,e['offres'])
    assert d==avant
print('R-055 : instituts initiaux Ivits et Briconautes, voisin adverse, gratuité et immutabilité.')

# V75 : réponse passive importée, y compris après passage (base p.17).
from sequences import appliquer
for extension in (False,True):
    for race in (1,5):
        d=deepcopy(sample)
        pid=str(d['gamestate']['active_player'])
        p=d['players'][pid]
        d['board']['config']['lostFleet']=extension
        p.update(raceId=race,score=1,power=[0,2,1,0],race5brainstonePos=2 if race==5 else -1,hasPassed=1)
        if race==5: p['buildings']['9']=0
        d['gamestate'].update(name='stateChargePwr',args=[5])
        effets={}
        analyze(d,effets,ignorer_alliances=True)
        avant=deepcopy(d)
        for (g,l),e in effets.items():
            assert g=='Charge passive'
            resultat=appliquer(d,g,e)
            assert resultat is not None, 'V75 charge passive non rejouable'
            suite,_=resultat
            j=suite['players'][pid]
            assert Bols.joueur(j)==e['bols'][0] and j['score']==p['score']+e['pv']
            assert j['hasPassed']==1 and suite['board']==d['board'] and suite['map']==d['map']
            assert appliquer(suite,g,e) is None
            assert appliquer(d,g,{**e,'pv':e['pv']+1}) is None
            assert appliquer(d,g,e,indice_paiement=1) is None
            hors={**d,'gamestate':{**d['gamestate'],'name':'statePlayerTurn'}}
            assert appliquer(hors,g,e) is None
        assert d==avant and len(effets)>=2
print('V75 : charge passive, passage, Taklons, refus et immutabilité.')

# V76 : les revenus de puissance importés se rejouent une seule fois.
for nom in ('stateIncome','stateIncomeChoice'):
    d=deepcopy(sample)
    pid=str(d['gamestate']['active_player'])
    p=d['players'][pid]
    p.update(raceId=1,race5brainstonePos=-1,power=[0,0,1,0])
    d['gamestate'].update(name=nom,args=[[1],[1]])
    choix={}
    analyze(d,choix,ignorer_alliances=True)
    avant=deepcopy(d)
    offres=[e for (g,_),e in choix.items() if g=='Revenus']
    assert len(offres)==2
    for e in offres:
        resultat=appliquer(d,'Revenus',e)
        assert resultat is not None, 'V76 revenus non rejouables'
        suite,_=resultat
        assert Bols.joueur(suite['players'][pid])==e['bols'][0]
        assert suite['board']==d['board'] and suite['map']==d['map']
        assert appliquer(suite,'Revenus',e) is None
        assert appliquer(d,'Revenus',{**e,'gains':{'minerai':3}}) is None
        assert appliquer(d,'Revenus',e,indice_paiement=1) is None
        assert d==avant
print('V76 : deux ordres de revenus, consommation, refus et immutabilité.')

# V77 : aucune variante de charge passive distincte des Taklons ne se perd
# dans les projections indexées par le libellé (base p.17/20).
from puissance import reactions
for power in ([0,1,1,0],[0,0,2,0],[0,1,0,1]):
    for pierre in (1,2,3):
        d=deepcopy(sample)
        pid=str(d['gamestate']['active_player'])
        p=d['players'][pid]
        p.update(raceId=5,race5brainstonePos=pierre,power=list(power),score=5)
        p['buildings']['9']=0
        d['gamestate'].update(name='stateChargePwr',args=[3])
        effets={}
        analyze(d,effets,ignorer_alliances=True)
        attendus={(b,-c) for _,b,c in reactions(p,3)}
        obtenus={(e['bols'][0],e['pv']) for (g,l),e in effets.items() if g=='Charge passive'}
        assert obtenus==attendus, ('V77 variantes de charge',power,pierre)
        from actions import identifiant
        assert len({identifiant(g,e) for (g,l),e in effets.items() if g=='Charge passive'})==len(attendus), 'V77 identifiants charge confondus'
print('V77 : neuf configurations Taklons, états de charge distincts conservés.')

# Deux états de bols de revenu distincts ne doivent pas partager un identifiant.
d=deepcopy(sample)
pid=str(d['gamestate']['active_player'])
d['players'][pid].update(raceId=1,race5brainstonePos=-1,power=[0,0,1,0])
d['gamestate'].update(name='stateIncomeChoice',args=[[1],[1]])
effets={}
analyze(d,effets,ignorer_alliances=True)
assert len({identifiant(g,e) for (g,l),e in effets.items() if g=='Revenus'})==2, 'V77 identifiants revenus confondus'


# V100 — base p. 17 : offre passive selon la carte courante, non le coup mémorisé.
from analyse import distance
d=deepcopy(sample)
p=d['players']['1']
p.update(raceId=1,gold=20,ore=12,qic=12,hasPassed=0)
d['gamestate'].update(name='statePlayerTurn',args=[])
d['board']['config']['lostFleet']=True
cases=[h for row in d['map'].values() for h in row.values()]
cible=next(h for h in cases if not h['buildings'] and h['planetType']==1)
for h in cases:
    if distance(h,cible)<=3:
        h['buildings']=[b for b in h['buildings'] if str(b['playerId'])=='1']
for autre in ('2','3'):
    d['players'][autre].update(raceId=1,techs=[],power=[0,3,0,0],score=10,race5brainstonePos=-1)
voisins=[next(h for h in cases if distance(h,cible)==n and not h['buildings']) for n in (1,2,3)]
def offre_v100():
    effets={}
    analyze(d,effets,ignorer_alliances=True)
    return next(e for (g,_),e in effets.items() if g=='Mine ordinaire'
                and e['construction']==((cible['q'],cible['r']),4))
ancien=offre_v100()
assert ancien['offres']=={},'V100 témoin sans voisin'
for h,autre,piece in zip(voisins,(2,2,3),(4,9,8)):
    h.update(planetType=5,buildings=[{'playerId':autre,'buildingId':piece,'isPartOfFed':0}])
actuel=offre_v100()
assert actuel['offres']=={'2':3},'V100 maximum à distance 2, exclusion à distance 3'
def verifier_offre_v100(coup,attendu):
    avant=deepcopy(d)
    journal={}
    resultat=appliquer(d,'Mine ordinaire',coup,journal=journal)
    assert resultat is not None,'V100 mine toujours légale'
    assert d==avant,'V100 immutabilité'
    observe={x['joueur']:x['offre'] for x in journal.get('charges_passives',[])}
    assert observe==attendu,('V100 offre passive périmée',observe,attendu)
verifier_offre_v100(actuel,{'2':3})
verifier_offre_v100(ancien,{'2':3})
voisins[1]['buildings']=[]
verifier_offre_v100(actuel,{'2':1})
voisins[0]['buildings']=[]
verifier_offre_v100(actuel,{})
print('V100 : rayon 2, maximum non cumulé, trois offres périmées recalculées, immutabilité.')


# V122 : base p.14/17/21/24 et extension p.13. Valeur effective
# d'une structure, bonus permanents et exclusion des pièces non structurelles.
from factions import structure_power
from analyse import distance
nb_v122=0
for bat,base_p in ((4,1),(5,2),(6,2),(7,3),(8,3),(9,3)):
    for race in (1,12,17):
        for terrain in (1,6):
            for ip in (False,True):
                for tech in (None,False,True):
                    for anneau in ((False,True) if race==17 else (False,)):
                        j=deepcopy(sample['players']['1'])
                        j.update(raceId=race,techs=[] if tech is None else [
                            {'techId':5,'isCovered':int(tech),'isActionUsed':0}])
                        j['buildings']['9']=0 if ip else 1
                        attendu=base_p+int(race==12 and ip and terrain==6)+int(bat>=7 and tech is False)+2*int(anneau)
                        assert structure_power(j,{'planetType':terrain},{'buildingId':bat,'hasRing':int(anneau)})==attendu
                        nb_v122+=1
print('V122 valeurs de structures :',nb_v122,'cas ; Bescods, Moweyds, technologie et recouvrement.',flush=True)

# La charge passive ne cumule pas les valeurs ; deux adversaires distincts
# sont éligibles indépendamment, même après passage. Les stations Ivits,
# satellites et Gaïaformeurs ne sont pas des structures.
d=deepcopy(sample)
p=d['players']['1']
p.update(raceId=1,gold=20,ore=12,qic=12,hasPassed=0)
d['gamestate'].update(name='statePlayerTurn',args=[])
d['board']['config']['lostFleet']=True
cases=[h for row in d['map'].values() for h in row.values()]
cible=next(h for h in cases if not h['buildings'] and h['planetType']==1)
for h in cases:
    if distance(h,cible)<=3:
        h['buildings']=[b for b in h['buildings'] if str(b['playerId'])=='1']
for autre in ('2','3'):
    d['players'][autre].update(raceId=1,techs=[],power=[0,5,0,0],score=10,race5brainstonePos=-1,hasPassed=1)
v1,v2,v3=[next(h for h in cases if distance(h,cible)==n and not h['buildings']) for n in (1,2,3)]
def poser_v122(h,j,b,terrain=6,anneau=False):
    h.update(planetType=terrain,buildings=[{'playerId':int(j),'buildingId':b,'isPartOfFed':0,'hasRing':int(anneau)}])
def lire_v122():
    avant=deepcopy(d)
    offres={}
    analyze(d,offres,ignorer_alliances=True)
    e=next(e for (g,_),e in offres.items() if g=='Mine ordinaire'
           and e['construction']==((cible['q'],cible['r']),4))
    assert d==avant
    return e['offres']
poser_v122(v1,'2',4)
poser_v122(v2,'2',9)
poser_v122(v3,'3',8)
assert lire_v122()=={'2':3}
d['players']['2'].update(raceId=12,techs=[{'techId':5,'isCovered':0,'isActionUsed':0}])
d['players']['2']['buildings']['9']=0
assert lire_v122()=={'2':5}
d['players']['2']['techs'][0]['isCovered']=1
assert lire_v122()=={'2':4}
d['players']['2'].update(raceId=17,techs=[])
poser_v122(v2,'2',9,anneau=True)
assert lire_v122()=={'2':5}
poser_v122(v1,'3',5)
assert lire_v122()=={'2':5,'3':2}
d['players']['3']['raceId']=8
for piece in (1,2,3):
    poser_v122(v1,'3',piece,terrain=0)
    assert lire_v122()=={'2':5},piece
print('V122 : huit oracles de voisinage, deux adversaires, portee 2, maximum, bonus, pieces exclues.',flush=True)


# V147 : base p.13/16/23/24, cinq cases communes et actions personnelles.
# Réserves suffisantes, paiements et récompenses indépendants de la génération.
erreurs_v147=[]
nominales_v147=0
for groupe,numero,race,cout,gains,jetons,charge in (
    ('Puissance',1,1,3,{},2,0),('Puissance',2,1,4,{'minerai':2},0,0),
    ('Puissance',3,1,4,{'credits':7},0,0),('Puissance',4,1,4,{'connaissance':2},0,0),
    ('Puissance',5,1,7,{'connaissance':3},0,0),
    ('Action technologique',9,1,0,{},0,4),
    ('Action technologique',10,1,0,{'credits':5,'qic':1},0,0),
    ('Action technologique',10,4,0,{'credits':5,'minerai':1},0,0),
    ('Action technologique',11,1,0,{'minerai':3},0,0),
    ('Action technologique',12,1,0,{'connaissance':3},0,0),
    ('Académie',0,1,0,{'qic':1},0,0),('Académie',0,10,0,{'credits':4},0,0),
    ('Académie',0,4,0,{'qic':1},0,0),
):
    d=deepcopy(sample)
    pid=str(d['gamestate']['active_player'])
    p=d['players'][pid]
    d['gamestate'].update(name='statePlayerTurn',args=[])
    d['board']['roundBonus'][d['board']['roundNum']]=3
    d['board']['usedActions'][1:6]=[0]*5
    p.update(raceId=race,race5brainstonePos=-1,hasPassed=0,score=10,
             power=[0,3,2,9],gold=0,ore=0,knowledge=0,qic=0,
             techs=[{'techId':numero,'isCovered':0,'isActionUsed':0}] if groupe=='Action technologique' else [],
             hasUsedAcademyAction=0)
    p['buildings']['8']=0 if groupe=='Académie' else 1
    effets={}
    analyze(d,effets,ignorer_alliances=True)
    e,=[e for (g,_),e in effets.items() if g==groupe and
        (e['action']==numero if g=='Puissance' else e['tech_utilisee']==numero if g=='Action technologique' else not e['construction'])]
    assert tuple(e['cout'])==(0,0,0,0,cout,0,0) and e['gains']==gains
    assert (e['jetons_i'],e['jetons_iii'],e['charge'],e['pv'])==(jetons,0,charge,0)
    avant=deepcopy(d)
    resultat=appliquer(d,groupe,e,indice_paiement=0)
    assert resultat is not None,(groupe,numero,race)
    suite=resultat[0]
    j=suite['players'][pid]
    assert j['score']==p['score']
    assert tuple(j[k] for k in ('gold','ore','knowledge','qic'))==tuple(gains.get(k,0) for k in ('credits','minerai','connaissance','qic'))
    assert sum(j['power'])==sum(p['power'])+jetons
    if groupe=='Puissance':
        assert suite['board']['usedActions'][numero]==int(pid)
    elif groupe=='Action technologique':
        assert j['techs'][0]['isActionUsed']
    else:
        assert j['hasUsedAcademyAction']
    nominales_v147+=1
    variantes={'gains':{**gains,'credits':gains.get('credits',0)+1},'pv':100,
               'charge':charge+1,'jetons_i':jetons+1,'jetons_iii':1}
    if cout:
        variantes['cout']=(0,0,0,0,0,0,0)
    for champ,valeur in variantes.items():
        if appliquer(d,groupe,{**e,champ:valeur},indice_paiement=0) is not None:
            erreurs_v147.append((groupe,numero,race,champ))
    assert d==avant
print('V147 :',nominales_v147,'transitions nominales ; acceptations illicites :',len(erreurs_v147),erreurs_v147,flush=True)
assert not erreurs_v147


# V149 — extension p.9, action 11 : coût en PV, charge du rang
# courant et coûts de faction ; aucune récompense de ressource ou jeton.
erreurs_v149=[]
nominales_v149=0
for race in (1,5,10,13,14):
    for rang in range(4):
        d=deepcopy(sample)
        pid=str(d['gamestate']['active_player'])
        p=d['players'][pid]
        d['gamestate']['name']='statePlayerTurn'
        d['board']['config']['lostFleet']=True
        d['board']['roundBonus'][d['board']['roundNum']]=3
        p.update(raceId=race,score=20,numShuttles=3,qic=8,gold=10,ore=8,knowledge=4,
                 power=[0,5,4,0],race5brainstonePos=1 if race==5 else -1,
                 hasPassed=0,techs=[],fedTiles=[],artifacts=[],boosterId=0)
        navire=next(v for v in d['board']['lostFleet']['ships'] if v['type']==16)
        navire['playerIds']=[i for i in (2,3,4,1) if str(i)!=pid][:rang]
        e=exploration(d)
        prix=7 if race==10 else 5
        assert e['pv']==-prix and e['detail_pv']=={'Action':-prix}
        assert e['charge']==(0,2,2,3)[rang] and not e['gains']
        assert e['cout'][5]==int(race in (13,14)) and bool(e['pierre_gaia'])==(race==5)
        avant=deepcopy(d)
        resultat=appliquer(d,'Explorer',e,indice_paiement=0)
        assert resultat is not None,(race,rang)
        suite=resultat[0]
        j=suite['players'][pid]
        assert j['score']==p['score']-prix and j['numShuttles']==p['numShuttles']-1
        assert suite['map']==d['map'] and j['research']==p['research']
        assert j['techs']==p['techs'] and j['fedTiles']==p['fedTiles']
        nominales_v149+=1
        for champ,valeur in (
            ('pv',0),('detail_pv',{'Action':100}),('bonus_manche',3),
            ('gains',{'credits':1}),('jetons_i',1),('jetons_iii',1)):
            if appliquer(d,'Explorer',{**e,champ:valeur},indice_paiement=0) is not None:
                erreurs_v149.append((race,rang,champ))
        assert d==avant
print('V149 :',nominales_v149,'transitions nominales ; acceptations illicites :',len(erreurs_v149),erreurs_v149,flush=True)
assert not erreurs_v149
