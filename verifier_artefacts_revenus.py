"""R-117/118/136 : acquisition, exclusivité et revenus des artefacts 12/13."""
from copy import deepcopy
import json
from pathlib import Path
from analyse import analyze
from sequences import appliquer
from report import prochaine_manche, ZERO

source=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=str(source['gamestate']['active_player'])
source['gamestate']['name']='statePlayerTurn'
source['board']['roundNum']=2
p=source['players'][pid]
p.update(raceId=1, power=[0,6,0,0], gold=0,ore=0,knowledge=0,qic=0,
         artifacts=[],techs=[],hasPassed=0,boosterId=0)
source['income']={pid:[0,0,0,0,[],[],[],0]}
ship=next(v for v in source['board']['lostFleet']['ships'] if v['type']==18)
ship.update(playerIds=[int(pid)],availArtifacts=[12,13])
original=deepcopy(source)
effets={}
analyze(source,effets,ignorer_alliances=True)
for art in (12,13):
    g,e=next((g,e) for (g,l),e in effets.items() if g=='Artefact' and e['artefact']==art)
    assert e['cout'][5]==6
    etat,_=appliquer(source,g,e)
    j=etat['players'][pid]
    assert j['artifacts']==[art] and j['power']==[0,0,0,0]
    assert (j['ore'],j['knowledge'])==(0,0) # pas de revenu immédiat
    inc=etat['income'][pid]
    assert inc==([0,0,0,0,[],[],[2],0] if art==12 else [0,1,1,0,[],[],[],0])
    # Deux revenus consécutifs, ni charge ordinaire ni jeton en bol I.
    debut=prochaine_manche(etat,pid,0,ZERO)
    fin=prochaine_manche(debut,pid,0,ZERO)
    for n,position in enumerate((debut,fin),1):
        j=position['players'][pid]
        assert j['power']==([0,0,0,2*n] if art==12 else [0,0,0,0])
        assert (j['ore'],j['knowledge'])==((0,0) if art==12 else (n,n))
    # Vérifier le rejet indépendant du paiement : le joueur a de nouveau 6 jetons.
    etat['players'][pid]['power']=[0,6,0,0]
    assert appliquer(etat,g,e) is None
    for motif in ('stock','acces','possede'):
        perime=deepcopy(source)
        v=next(v for v in perime['board']['lostFleet']['ships'] if v['type']==18)
        if motif=='stock':
            v['availArtifacts'].remove(art)
        elif motif=='acces':
            v['playerIds']=[]
        else:
            perime['players'][pid]['artifacts']=[art]
        assert appliquer(perime,g,e) is None, (art,motif)
assert source==original

# Observations indépendantes BGA : l'artefact 12 est enregistré dans income[6].
positions=Path(__file__).with_name('.positions')
for nom in ('coup-181.json','coup-190.json'):
    fichier=positions/'2026-11-29'/nom
    if fichier.exists():
        d=json.loads(fichier.read_text())
        titulaires=[pid for pid,p in d['players'].items() if 12 in p['artifacts']]
        assert titulaires and all(2 in d['income'][pid][6] for pid in titulaires)
        print(nom, 'artefact 12 : lot de deux jetons directement en III observé')
print('Artefacts 12/13 : acquisition unique, revenus récurrents, état source intact.')
