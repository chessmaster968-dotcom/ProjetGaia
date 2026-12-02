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
