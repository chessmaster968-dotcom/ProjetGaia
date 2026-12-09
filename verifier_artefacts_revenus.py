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

# V172 — Base p.10, Flotte perdue p.9/15 : les revenus d'artefacts
# s'ajoutent aux lots existants et ne contournent pas les plafonds.
for art in (12,13):
    for manche in (1,4,5):
        d=deepcopy(source)
        d['board']['roundNum']=manche
        p=d['players'][pid]
        p.update(gold=29,ore=14,knowledge=14,qic=1,power=[0,6,0,0])
        d['income'][pid]=[3,2,2,1,[4],[2],[],0]
        avant=deepcopy(d)
        offres={}
        analyze(d,offres,ignorer_alliances=True)
        e=next(e for (g,_),e in offres.items() if g=='Artefact' and e['artefact']==art)
        etat,_=appliquer(d,'Artefact',e,indice_paiement=0)
        j=etat['players'][pid]
        assert (j['gold'],j['ore'],j['knowledge'],j['qic'])==(29,14,14,1)
        assert j['power']==[0,0,0,0] and j['artifacts']==[art]
        assert etat['income'][pid]==[3,2+int(art==13),2+int(art==13),1,[4],[2],
                                     [2] if art==12 else [],0]
        acquis=deepcopy(etat)
        futur=prochaine_manche(etat,pid,0,ZERO)
        j=futur['players'][pid]
        assert futur['board']['roundNum']==manche+1
        assert (j['gold'],j['ore'],j['knowledge'],j['qic'])==(30,15,15,2)
        assert j['power']==[0,0,0,4 if art==12 else 2],(art,manche,j['power'])
        assert futur['income'][pid]==etat['income'][pid]
        assert d==avant and etat==acquis
print('V172 : six acquisitions et revenus composes, plafonds, lots et immutabilite.',flush=True)

# V172 complément : deux acquisitions successives, deux ordres, deux boosters.
# Base p.10 (revenus et plafonds), extension p.9/15 (artefacts).
for ordre in ((12,13),(13,12)):
    d=deepcopy(source)
    d['board']['roundNum']=4
    d['players'][pid].update(gold=24,ore=10,knowledge=10,qic=1,power=[0,12,0,0])
    d['income'][pid]=[3,2,2,1,[],[1],[],0]
    origine=deepcopy(d)
    etat=d
    for i,art in enumerate(ordre,1):
        avant=deepcopy(etat)
        offres={}
        analyze(etat,offres,ignorer_alliances=True)
        e=next(e for (g,_),e in offres.items() if g=='Artefact' and e['artefact']==art)
        assert e['cout'][5]==6
        suivant,_=appliquer(etat,'Artefact',e,indice_paiement=0)
        j=suivant['players'][pid]
        assert j['artifacts']==list(ordre[:i])
        assert j['power']==[0,12-6*i,0,0]
        assert (j['gold'],j['ore'],j['knowledge'],j['qic'])==(24,10,10,1)
        assert etat==avant
        etat=suivant
    assert etat['income'][pid]==[3,3,3,1,[],[1],[2],0]
    acquis=deepcopy(etat)
    m5=prochaine_manche(etat,pid,4,ZERO)
    j=m5['players'][pid]
    assert m5['board']['roundNum']==5
    assert (j['gold'],j['ore'],j['knowledge'],j['qic'])==(27,14,13,2)
    assert j['power']==[0,3,0,2]
    avant_m5=deepcopy(m5)
    m6=prochaine_manche(m5,pid,3,ZERO)
    j=m6['players'][pid]
    assert m6['board']['roundNum']==6
    assert (j['gold'],j['ore'],j['knowledge'],j['qic'])==(30,15,15,3)
    assert j['power']==[0,4,0,4]
    assert m6['income'][pid]==acquis['income'][pid]
    assert etat==acquis and d==origine and m5==avant_m5
print('V172 complement : deux ordres d acquisition, deux boosters, deux manches, immutabilite.',flush=True)
