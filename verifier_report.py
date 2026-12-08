"""Report d'une action, revenus intermédiaires, concurrence et dernière manche."""
import json
from copy import deepcopy
from pathlib import Path
from notation import noter
from analyse import analyze
from report import comparer, variation_revenu, prochaine_manche, ZERO

d=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid='1'
p=d['players'][pid]
p.update(raceId=1,knowledge=4,ore=0,gold=0,qic=0,power=[0]*4,boosterId=0)
p['research']=[0]*7
d['income']={pid:[0,0,0,0,[],[],[],0]}
d['board'].update(availBoosters=[13],roundNum=2,roundBonus=[0,1,3,2,4,5,6])
d['board']['lostFleet']['ships']=[]
original=deepcopy(d)

# V143 : la prime de manche, sa ventilation et les effets doivent être
# ceux de la nouvelle manche ; une offre ancienne modifiée en PV seuls est invalide.
from actions import identifiant
from report import rejouer_report
from sequences import appliquer
effets_avant={}
analyze(d,effets_avant,ignorer_alliances=True)
nouvelle=prochaine_manche(d,pid,13,ZERO)
copie_nouvelle=deepcopy(nouvelle)
effets_apres={}
analyze(nouvelle,effets_apres,ignorer_alliances=True)
comparaisons=0
for (g,l),e in effets_avant.items():
    if g!='Recherche' or e['bonus_suivant']<=e['bonus_manche']:
        continue
    actuel,=[offre for (famille,_),offre in effets_apres.items()
             if famille==g and identifiant(g,offre)==identifiant(g,e)]
    assert actuel['bonus_manche']==e['bonus_suivant']
    ancien={**e,'pv':e['pv']+e['bonus_suivant']-e['bonus_manche']}
    assert appliquer(nouvelle,g,ancien) is None
    attendu=appliquer(nouvelle,g,actuel)
    assert attendu is not None
    assert rejouer_report(nouvelle,g,e)==attendu
    comparaisons+=1
assert comparaisons==6 and nouvelle==copie_nouvelle and d==original
print('V143 : six progressions reportées, offres périmées rejetées, effets courants et immutabilité.')
_,notes=noter(d,[])
passage=next(iter(notes['Passer'].values()))
assert any(n.get('report',{}).get('ecart')==2 for n in notes['Recherche'].values())
assert 'report_passage' not in passage and passage['priorite']==passage['score']
plus_de_science=deepcopy(d)
plus_de_science['players'][pid]['knowledge']=5
_,notes_avec_marge=noter(plus_de_science,[])
passage_avec_marge=next(iter(notes_avec_marge['Passer'].values()))
assert passage_avec_marge['report_passage']['ecart']==2
assert passage_avec_marge['priorite']>passage_avec_marge['score']
assert original==d
effets={}
analyze(d,effets)
science=next(c for (g,l),c in effets.items() if g=='Recherche' and c['piste']==6)
assert variation_revenu(d,p,science)==(0,0,1,0,0,0,0)
options={g:{l:{'score':0} for (famille,l),c in effets.items() if famille==g
            and (g=='Passer' or c['piste']==6)} for g in ('Recherche','Passer')}
comparer(d,effets,options,set())
science_info=next(iter(options['Recherche'].values()))['report']
assert science_info['revenu']=='+1 connaissance' and 0<science_info['ecart']<2
p['knowledge']=15
ouverture=prochaine_manche(d,pid,3,ZERO)
assert ouverture['players'][pid]['knowledge']==15 and ouverture['players'][pid]['ore']==1
d['board']['roundNum']=6
_,notes=noter(d,[])
assert not any('report' in n or 'report_passage' in n for g in notes.values() for n in g.values())

# Une mine atteignable par un adversaire reste un gain conditionnel.
d=deepcopy(original)
d['board']['roundBonus'][2:4]=[2,3]
d['players'][pid].update(gold=10,ore=6,qic=3)
effets={}
analyze(d,effets)
cle,mine=next((key,c) for key,c in effets.items() if key[0]=='Mine ordinaire' and c['cible'])
notes={cle[0]:{cle[1]:{'score':1}}}
comparer(d,effets,notes,set(mine['conflits']))
assert 'limite' in notes[cle[0]][cle[1]]['report']
print('Report vérifié : +2 PV nets, revenu de Science, plafond, cible disputée et dernière manche.')

from report import tresorerie
d=deepcopy(original)
p=d['players'][pid]
comptoir=next(h for row in d['map'].values() for h in row.values()
              if any(str(b['playerId'])==pid and b['buildingId']==5 for b in h['buildings']))
d['income'][pid][0]=3
d['board']['availBoosters']=[6,13]
laboratoire=dict(construction=((comptoir['q'],comptoir['r']),6),piste=0,tech=0,cover=0,
                 passe=False,incomplet=False)
projection=tresorerie(d,p,laboratoire,0,'Laboratoire')
assert projection['revenu']==0 and projection['soldes']=={6:0,13:3} and projection['alerte']
assert not tresorerie(d,p,laboratoire,12,'Laboratoire')['alerte']
d['board']['roundNum']=6
assert tresorerie(d,p,laboratoire,0,'Laboratoire') is None

# Les projets se terminent en phase Gaia. Seuls les gaiaformeurs en zone Gaia
# reviennent à la faction, ceux déployés restent sur la planète transformée.
d=deepcopy(original)
p=d['players'][pid]
p.update(raceId=10,numAvailGaiaformers=0,numGaiaformersInGaiaArea=1)
cases=[h for row in d['map'].values() for h in row.values() if not h['buildings']][:3]
for case in cases:
    case['planetType']=9
for case,proprio in zip(cases,[pid,'2']):
    case['buildings']=[{'playerId':int(proprio),'buildingId':2,'isPartOfFed':0}]
suite=prochaine_manche(d,pid,3,ZERO)
assert [suite['map'][str(h['q'])][str(h['r'])]['planetType'] for h in cases]==[8,8,9]
assert [h['planetType'] for h in cases]==[9,9,9]
assert suite['players'][pid]['numAvailGaiaformers']==1 and suite['players'][pid]['numGaiaformersInGaiaArea']==0

# Le lot de revenus exporté exclut le booster actuellement porté.
from evaluation import Evaluation
d=deepcopy(original)
p=d['players'][pid]
d['income'][pid][4:6]=[[2,4],[1,1]]
for numero in (2,4,9,14):
    p['boosterId']=numero
    modele=Evaluation.position(d,pid)
    assert (modele.charge,modele.nouveaux)==(6,2)

# Une expiration immédiate conserve les notes initiales et signale les reports non comparés.
d=deepcopy(original)
effets={}
analyze(d,effets)
notes={g:{l:{'score':1} for (famille,l),c in effets.items() if famille==g}
       for g in ('Recherche','Passer')}
comparer(d,effets,notes,set(),budget_secondes=0)
assert any('budget de calcul' in n.get('report',{}).get('limite','') for n in notes['Recherche'].values())
assert all(n.get('report_incomplet') and n['score']==1 for n in notes['Passer'].values())
