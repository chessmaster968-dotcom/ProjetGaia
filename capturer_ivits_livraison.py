"""Témoin public synthétique Ivits, politique historique par défaut."""
import json
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from analyse import analyze
from plans import jouer, simuler
from sequences import anticiper

d=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=str(d['gamestate']['active_player'])
p=d['players'][pid]
p.update(raceId=8,techs=[],fedTiles=[],power=[0]*4,ore=0,gold=0,knowledge=0,qic=1,
         research=[0]*7,hasUsedPiAction=0,boosterId=3)
p['buildings']['9']=0
d['board'].update(availFedTokens=[0,1],availBoosters=[4],endGameBonus=[1,6])
d['board']['lostFleet']['ships']=[]
for j,joueur in d['players'].items():
    if j!=pid:
        joueur['hasPassed']=1
d['passOrder']=[j for j in d['players'] if j!=pid]
d['income']={j:[0,0,0,0,[],[],[]] for j in d['players']}
d['map']={str(q):{'0':dict(q=q,r=0,planetType=int(bool(bat)),tileNum=1,buildings=[
    dict(playerId=int(pid),buildingId=bat,isPartOfFed=0)] if bat else [])}
    for q,bat in enumerate([9,0,0,7])}
source=deepcopy(d)

def actions(etat):
    coups={}
    analyze(etat,coups)
    return coups

with patch('time.monotonic',return_value=0.), patch('sequences.monotonic',return_value=0.):
    effets=actions(d)
    assert not any(e['alliance'] for e in effets.values())
    g,l=next(cle for cle in effets if cle[0]=='Institut Ivits' and cle[1].startswith('Station (1, 0) ·'))
    assert not any(effets[g,l]['cout'])
    automatique=jouer(d,g,effets[g,l])
    premier=jouer(d,g,effets[g,l],indice_paiement=0)
    assert premier['derniere_action']['paiement']==[] and premier['players'][pid]['qic']==1
    assert premier['players'][pid]['hasUsedPiAction']
    avant=deepcopy(premier)
    force=simuler(d,pid,premier,False,filtre_suite=lambda e:e['alliance'])
    assert force['suite'].startswith('Alliance avec satellites')
    assert force['transition_suite']['avant']['qic']==1 and force['transition_suite']['apres']['qic']==0
    horizons=[]
    for (g2,l2),e in actions(premier).items():
        if not (e['passe'] or e['alliance']):
            continue
        fin=jouer(premier,g2,e,indice_paiement=0)
        assert fin is not None
        comparaison=simuler(premier,pid,fin,e['passe'],comparer_passage=not e['passe'])
        assert comparaison.get('plan') is not None
        horizons.append(dict(groupe=g2,coup=l2,plan=comparaison))
    assert {h['groupe'] for h in horizons}=={'Passer','Alliance avec satellites'}
    assert any(h['groupe']=='Passer' and h['plan']['suite'].startswith('Alliance') for h in horizons)
    resultat=dict(paiement_auto=automatique['derniere_action'],paiement_direct=premier['derniere_action'],
                  station=simuler(d,pid,premier,False),force=force,horizons=horizons,
                  anticipation=anticiper(d,{g:{l:{'score':0}}}))
    assert d==source and premier==avant
    assert not resultat['anticipation']['limite']
print(json.dumps(resultat,sort_keys=True,ensure_ascii=False,allow_nan=False))
