"""Liaisons minimales, obstacles, paiement et stock des tuiles d'alliance."""
import json
from pathlib import Path

from analyse import analyze
from factions import routes_alliances
from sequences import appliquer

pieces=(((0,-1),1),((0,0),3),((8,0),3))
espace=frozenset((q,r) for q in range(-6,18) for r in range(-6,14) if (q,r) not in dict(pieces))
direct=tuple((q,0) for q in range(1,8))
def routes(budget,libres=espace):
    return routes_alliances(pieces,libres,frozenset(),7,budget)

attendu=((tuple(c for c,_ in pieces),direct),)
assert routes(14)==routes(7)==(attendu,None)
assert routes(6)==((),None)
assert routes(14,frozenset())==((),None)
contours,limite=routes(14,espace-{(4,0)})
assert limite is None and len(contours)>1
assert all(len(sat)==8 and (4,0) not in sat for _,sat in contours)
assert len({sat for _,sat in contours})==len(contours)
# Si un seul bloc suffit, l'autre ne justifie aucun satellite.
assert routes_alliances(pieces,espace,frozenset(),4,14)==((),None)

d=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=d['gamestate']['active_player']
p=d['players'][pid]
p.update(raceId=1,techs=[],fedTiles=[],power=[0,14,0,0],ore=0,qic=0,knowledge=0)
d['board']['availFedTokens']=[0,1,1,0,0,0,0]
d['board']['lostFleet']['ships']=[]
def case(q,r,bat=0):
    return dict(q=q,r=r,planetType=int(bool(bat)),tileNum=1,buildings=[
        dict(playerId=int(pid),buildingId=bat,isPartOfFed=0)] if bat else [])
d['map']={str(q):{str(r):case(q,r,{(0,-1):4,(0,0):9,(8,0):7}.get((q,r),0))
                  for r in range(-4,5)} for q in range(-4,13)}
def alliances():
    effets={}
    analyze(d,effets,alliances_seules=True)
    return [e for (g,_),e in effets.items() if g=='Alliance avec satellites']
options=alliances()
assert {e['tuile'] for e in options}=={1,2} and len(options)==2
e=next(e for e in options if e['tuile']==2)
assert frozenset(e['satellites'])==frozenset(direct) and e['cout'][5]==7
apres,_=appliquer(d,'Alliance avec satellites',e)
assert apres['board']['availFedTokens']==[0,1,0,0,0,0,0]
assert len(apres['players'][pid]['fedTiles'])==1 and d['board']['availFedTokens'][2]==1
assert all(apres['map'][str(q)]['0']['buildings'][0]['isPartOfFed'] for q in range(1,8))
h=d['map']['4']['0']
for type_case in (11,15,16,17,18):
    h['planetType']=type_case
    detours=alliances()
    assert detours and all((4,0) not in opt['satellites'] and len(opt['satellites'])==8 for opt in detours)
h.update(planetType=1,buildings=[dict(playerId=999,buildingId=4,isPartOfFed=0)])
detours=alliances()
assert detours and all((4,0) not in opt['satellites'] for opt in detours)
# La navette ouvre uniquement la tuile du vaisseau effectivement exploré.
d['board']['availFedTokens']=[0]*7
navire=dict(type=17,playerIds=[],availFedTokenId=12)
d['board']['lostFleet']['ships']=[navire]
assert not alliances()
navire['playerIds']=[int(pid)]
options=alliances()
assert options and all(opt['tuile']==12 for opt in options)
suite,_=appliquer(d,'Alliance avec satellites',options[0])
assert suite['board']['lostFleet']['ships'][0]['availFedTokenId']==0 and navire['availFedTokenId']==12
assert suite['board']['availFedTokens']==[0]*7
navire['availFedTokenId']=0
assert not alliances()
# Un grand nombre de trajets ex æquo conserve des propositions et signale la limite.
paire=(((0,0),3),((8,8),4))
libres=frozenset((q,r) for q in range(9) for r in range(9) if (q,r) not in dict(paire))
nombreux,complet=routes_alliances(paire,libres,frozenset(),7,15)
assert complet==14 and len({sat for _,sat in nombreux})==2000
assert all(len(sat)==15 for _,sat in nombreux)
print('Trajets minimaux à 7 et 8 satellites, obstacles, paiement et stocks vérifiés.')

# Sur demande, explorer toutes les variantes au-delà de la limite du classement.
from factions import chercher_routes, federations_with_satellites
from analyse import distance
exact,limite=chercher_routes(paire,libres,frozenset(),7,15,frozenset(dict(paire)))
assert limite is None and len({sat for _,sat in exact})==12870
assert {sat for _,sat in nombreux} <= {sat for _,sat in exact}
trois=(((0,0),3),((2,0),2),((1,2),2))
libres=frozenset((q,r) for q in range(3) for r in range(3) if (q,r) not in dict(trois))
cible=frozenset(dict(trois))
rapides,_=routes_alliances(trois,libres,frozenset(),7,4)
exacts,_=chercher_routes(trois,libres,frozenset(),7,4,cible)
assert rapides==exacts and len(exacts)>1 and all(len(sat)==2 for _,sat in exacts)
assert chercher_routes(trois,libres,frozenset(),7,1,cible)[0]==()
assert chercher_routes(trois,libres,frozenset(),5,4,cible)[0]==()
# Ivits : l'ancien satellite est déjà posé, seuls les nouveaux sont payés.
ivits=(((0,0),7),((3,0),7))
ancien=frozenset({(0,0),(1,0)})
assert chercher_routes(ivits,frozenset({(2,0)}),ancien,14,1,frozenset(dict(ivits)))[0]==(
    (((0,0),(3,0)),((2,0),)),)
navire['availFedTokenId']=12
def ciblees():
    return list(federations_with_satellites(d,pid,distance,cible=[(0,0),(8,0)]))
liaisons=ciblees()
assert liaisons and all((0,-1) in bat and (4,0) not in sat for bat,sat in liaisons)
p.update(power=[0,0,0,0],ore=0,qic=0)
assert not ciblees()
print('Recherche ciblée exhaustive, sous-ensemble suffisant, Ivits et paiement vérifiés.')

# R-191 : comparer les suites depuis le plateau ET la réserve réellement obtenus.
from copy import deepcopy
from plans import jouer, simuler
from sequences import anticiper, diversifier_plans

ivits=json.loads(Path(__file__).with_name('coup61.json').read_text())
pilote=ivits['players'][pid]
pilote.update(raceId=8,techs=[],fedTiles=[],power=[0]*4,ore=0,gold=0,knowledge=0,qic=1,
              research=[0]*7,hasUsedPiAction=0,boosterId=3)
pilote['buildings']['9']=0
ivits['board'].update(availFedTokens=[0,1],availBoosters=[4],endGameBonus=[1,6])
ivits['board']['lostFleet']['ships']=[]
for j,joueur in ivits['players'].items():
    if j!=pid:
        joueur['hasPassed']=1
# Scénario de changement de manche : les rivaux ont effectivement passé.
# Revenus synthétiques explicitement nuls, indépendants du témoin BGA.
ivits['passOrder']=[j for j in ivits['players'] if j!=pid]
ivits['income']={j:[0,0,0,0,[],[],[]] for j in ivits['players']}
def ligne_ivits(batiments):
    return {str(q):{'0':case(q,0,bat)} for q,bat in enumerate(batiments)}
def actions(etat):
    coups={}
    analyze(etat,coups)
    return coups
def tester_station(batiments,coord):
    ivits['map']=ligne_ivits(batiments)
    effets=actions(ivits)
    assert not any(e['alliance'] for e in effets.values())
    g,l=next(cle for cle in effets if cle[0]=='Institut Ivits' and cle[1].startswith(f'Station ({coord}, 0) ·'))
    # Station adjacente : aucun QIC de portée. Isoler le paiement direct
    # des conversions libres facultatives, qui peuvent consommer le QIC.
    assert not any(effets[g,l]['cout']), effets[g,l]['cout']
    automatique=jouer(ivits,g,effets[g,l])
    print('Ivits paiement automatique',automatique['derniere_action']['paiement'],flush=True)
    premier=jouer(ivits,g,effets[g,l],indice_paiement=0)
    assert premier['derniere_action']['paiement']==[]
    assert premier['players'][pid]['qic']==ivits['players'][pid]['qic']
    assert premier['players'][pid]['hasUsedPiAction'] and not ivits['map'][str(coord)]['0']['buildings']
    return premier,simuler(ivits,pid,premier,False)
premier,plan=tester_station([9,0,0,7],1)
# Diagnostic différencie génération, paiement et classement stratégique.
print('Diagnostic Ivits station :',json.dumps({
    'qic':premier['players'][pid]['qic'],
    'alliances':[{'label':l,'cout':e['cout']} for (g,l),e in actions(premier).items() if e['alliance']],
    'suite':plan.get('suite'),'transition_suite':plan.get('transition_suite'),
    'plan':plan.get('plan'),'raison':plan.get('raison')
},ensure_ascii=False,default=str),flush=True)
# Vérifier la branche alliance indépendamment de la décision de passage.
# Les deux horizons ne sont pas interchangeables.
force=simuler(ivits,pid,premier,False,filtre_suite=lambda e:e['alliance'])
print('Ivits alliance forcée',json.dumps(force,ensure_ascii=False,default=str),flush=True)
assert force['suite'].startswith('Alliance avec satellites') and force['transition_suite']['apres']['qic']==0
# Même horizon : passage immédiat vs alliance puis passage, et ouverture.
# Ne pas assimiler un horizon non simulable à un score nul.
horizons=[]
for (g,l),e in actions(premier).items():
    if not (e['passe'] or e['alliance']):
        continue
    for indice in range(1):
        fin=jouer(premier,g,e,indice_paiement=indice)
        if fin is None:
            continue
        comparaison=simuler(premier,pid,fin,e['passe'],
                            comparer_passage=not e['passe'])
        horizons.append(dict(groupe=g,coup=l,plan=comparaison.get('plan'),
                             raison=comparaison.get('raison'),
                             composantes=comparaison.get('composantes'),
                             suite=comparaison.get('suite')))
print('Ivits horizons communs',json.dumps(horizons,ensure_ascii=False,default=str),flush=True)

# Vérifier la faisabilité et le paiement, pas un ordre stratégique imposé :
# le passage suivi de l'alliance peut être préférable à horizon commun.
assert premier['players'][pid]['qic']==1 and force['transition_suite']['avant']['qic']==1
assert all(h['plan'] is not None for h in horizons), horizons
assert any(h['groupe']=='Passer' and h['suite'].startswith('Alliance') for h in horizons), horizons
# Comparer la même action à deux coups, sans passage, avec ou sans variantes.
# Le QIC conservé doit rendre accessible la suite alliance.
avant_paiements=deepcopy(ivits)
g,l=next(cle for cle in actions(ivits) if cle[0]=='Institut Ivits' and cle[1].startswith('Station (1, 0) ·'))
notes_station={g:{l:{'score':0}}}
historique=anticiper(ivits,notes_station)
dynamique=anticiper(ivits,notes_station,comparer_paiements=True)
print('Comparaison paiements Ivits',json.dumps({'historique':historique,'variantes':dynamique},ensure_ascii=False),flush=True)
assert not historique['limite'] and not dynamique['limite']
candidat=next(c for c in dynamique['coups'] if c['coup']==l)
assert candidat['suite'].startswith('Alliance') and candidat['alliance']['qic']==1
assert candidat['indice_paiement']==0 and candidat['paiement']==[]
ancien=next(c for c in historique['coups'] if c['coup']==l)
assert candidat['priorite']>=ancien.get('priorite',float('-inf'))
assert ivits==avant_paiements
pilote['qic']=0
_,plan=tester_station([9,0,0,7],1)
assert not plan.get('suite','').startswith('Alliance')
_,plan=tester_station([9,0,7],1)
assert plan['suite'].startswith('Alliance sans satellite')
# Une action qui gagne le QIC manquant peut ouvrir l’alliance à carte identique.
ivits['map']=ligne_ivits([9,4,0,7])
pilote['buildings']['8']=0
pilote['hasUsedAcademyAction']=0
effets=actions(ivits)
g,l=next(cle for cle,e in effets.items() if cle[0]=='Académie' and e['gains'].get('qic'))
assert not any(e['alliance'] for e in effets.values())
resultat=anticiper(ivits,{g:{l:{'score':0}}})
assert resultat['coups'][0]['alliance']['qic']==1
# Agrandissement : une station porte le réseau existant de 13 à 14.
ivits['map']=ligne_ivits([9,7,8,5,5,0])
for colonne in ivits['map'].values():
    for b in colonne['0']['buildings']: b['isPartOfFed']=1
pilote.update(fedTiles=[{'fedTokenId':1,'isGreen':0}],hasUsedAcademyAction=1)
effets=actions(ivits)
assert not any(e['alliance'] for e in effets.values())
g,l=next(cle for cle in effets if cle[0]=='Institut Ivits')
avant=deepcopy(ivits)
premier=jouer(ivits,g,effets[g,l])
plan=simuler(ivits,pid,premier,False)
assert plan['suite'].startswith('Agrandir l’alliance Ivits') and ivits==avant
# Une alliance générée reste candidate même si la coupe initiale est pleine.
suite=actions(premier)
alliance=next((g,l,e) for (g,l),e in suite.items() if e['alliance'])
simple=next((g,l,e) for (g,l),e in suite.items() if not e['alliance'])
assert alliance in diversifier_plans([simple,alliance],1)
print('Station Ivits, satellite payable ou non, agrandissement à 14 et gain de QIC vérifiés.')
# Le rival prend la dernière tuile entre la pose de la station et le deuxième tour.
rival=next(j for j in ivits['players'] if j!=pid)
ivits['map']=ligne_ivits([9,0,7,0,0,9,7,4])
for q in (5,6,7):
    ivits['map'][str(q)]['0']['buildings'][0]['playerId']=int(rival)
pilote['fedTiles']=[]
ivits['players'][rival].update(hasPassed=0,raceId=1,gold=0,ore=0,qic=0,knowledge=0,
                              techs=[],power=[0]*4,boosterId=3,research=[0]*7)
effets=actions(ivits)
g,l=next(cle for cle in effets if cle[0]=='Institut Ivits' and cle[1].startswith('Station (1, 0)'))
premier=jouer(ivits,g,effets[g,l])
assert any(e['alliance'] for e in actions(premier).values())
plan=simuler(ivits,pid,premier,False)
assert plan['reponses'][0]['coup'].startswith('Alliance sans satellite')
assert not plan['suite'].startswith('Alliance') and ivits['board']['availFedTokens'][1]==1
print('Dernière tuile prise par un adversaire : alliance retirée de la suite.')

# R-109 : après saturation du faisceau, poursuivre au lieu de terminer.
groupes=(((0,0),3),((4,0),2),((8,0),2))
zone=frozenset((q,r) for q in range(-5,14) for r in range(-5,6)
               if (q,r) not in dict(groupes))
traces,limite=routes_alliances(groupes,zone,frozenset(),7,6)
assert traces and all(len(sat)==6 for _,sat in traces)
assert all(set(bat)==set(dict(groupes)) for bat,_ in traces)
# Le cas à 6 satellites ne sature plus le faisceau : garder son contrôle.
assert limite is None
# Avec deux intervalles de cinq hexagones, la borne ne suffit pas à éviter
# la saturation. Le trajet direct à huit satellites doit néanmoins survivre.
groupes=(((0,0),3),((5,0),2),((10,0),2))
zone=frozenset((q,r) for q in range(-5,16) for r in range(-5,6)
               if (q,r) not in dict(groupes))
traces,limite=routes_alliances(groupes,zone,frozenset(),7,8)
assert traces and all(len(sat)==8 and set(bat)==set(dict(groupes)) for bat,sat in traces)
assert limite is not None and limite<8
assert any(set(sat)=={(q,0) for q in range(1,10) if q!=5} for _,sat in traces)
print('Recherche sélective après saturation : alliance à trois groupes retrouvée.')

# R-110, livret de base p. 14–15 : une coupe peut perdre les trajets plus
# courts. Les trajets dont un satellite est prouvé superflu ne sont pas offerts.
from factions import donnees_alliance
faisceau=deepcopy(d)
faisceau['gamestate']['name']='statePlayerTurn'
faisceau['board']['config']['lostFleet']=False
faisceau['board']['availFedTokens']=[0,1,1,0,0,0,0]
faisceau['players'][pid].update(raceId=1,hasPassed=0,techs=[],artifacts=[],power=[0,20,0,0],
                              fedTiles=[],gold=0,ore=0,qic=0,knowledge=0)
sites={(-4,0):9,(0,4):5,(4,-4):6,(7,-5):4}
faisceau['map']={str(q):{str(r):case(q,r,sites.get((q,r),0)) for r in range(-7,8)}
                  for q in range(-7,8)}
pieces,libres,reseau,seuil,_=donnees_alliance(faisceau,pid,distance)
bruts,limite=routes_alliances(tuple(sorted(pieces.items())),frozenset(libres),reseau,seuil,20)
assert limite is not None
assert any(set(batiments)==sites.keys() and len(satellites)==20 for batiments,satellites in bruts)
diagnostics=[]
effets={}
avant=deepcopy(faisceau)
analyze(faisceau,effets,diagnostics=diagnostics,alliances_seules=True)
assert not any(e['alliance'] and len(e['satellites'])==20 for e in effets.values())
assert any('recherche sélective' in message for message in diagnostics) and faisceau==avant

# Tous les tracés de même coût légal restent proposés.
from factions import filtrer_routes_saturees
sites_ex_aequo=((0,0),(1,1))
ex_aequo=((sites_ex_aequo,((0,1),)),(sites_ex_aequo,((1,0),)))
assert tuple(filtrer_routes_saturees(ex_aequo,frozenset()))==ex_aequo
print('R-110 : trajet automatique avec satellite superflu écarté ; ex æquo légaux conservés.')

# R-114 : rattachement transitif, deux réseaux existants, adversaire et immutabilité.
from factions import etendre_alliance, federation_without_satellites
carte={str(q):{'0':case(q,0,4)} for q in range(7)}
for q in (0,4):
    carte[str(q)]['0']['buildings'][0]['isPartOfFed']=1
carte['5']['0']['buildings'][0]['playerId']=999
avant=deepcopy(carte)
apres=etendre_alliance(carte,(1,0),pid)
assert all(apres[str(q)]['0']['buildings'][0]['isPartOfFed'] for q in range(5))
assert not apres['5']['0']['buildings'][0]['isPartOfFed']
assert not apres['6']['0']['buildings'][0]['isPartOfFed']
assert carte==avant
assert etendre_alliance(carte,(6,0),pid)==carte
# Un satellite existant déclenche également le rattachement.
carte['0']['0']['buildings'][0]['buildingId']=1
assert etendre_alliance(carte,(1,0),pid)['1']['0']['buildings'][0]['isPartOfFed']
# Un groupe adjacent à une ancienne alliance ne constitue pas une nouvelle alliance.
adj=deepcopy(d)
adj['map']={str(q):{'0':case(q,0,bat)} for q,bat in enumerate([9,7,8,4])}
adj['map']['0']['0']['buildings'][0]['isPartOfFed']=1
adj['players'][pid].update(raceId=1,techs=[])
assert not list(federation_without_satellites(adj,pid,distance))
print('R-114 : rattachement transitif, satellite, adversaire et exclusion vérifiés.')

# Regroupement automatique : uniquement les tracés géographiquement identiques.
from analyse import regrouper_traces_alliance
bat=[(0,0),(3,0)]
a=[(1,0),(2,0)]
b=[(1,-1),(2,-1)]
assert regrouper_traces_alliance([(bat,a),(bat[::-1],b),(bat,a[::-1])])==[(tuple(bat),tuple(b)),(tuple(bat),tuple(a))]
assert len(regrouper_traces_alliance([(bat,a),(bat,a+[(2,1)]),(bat+[(4,0)],a)]))==3
assert len(regrouper_traces_alliance(exact))==12870
print('Doublons exacts supprimés, tracés de même coût conservés.')
