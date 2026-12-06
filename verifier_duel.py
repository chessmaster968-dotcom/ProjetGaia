"""Non-régression du paiement et de la disponibilité de l’action publique, coup 116."""
import json
from pathlib import Path
from comparer_minerai_academie import comparer

position=json.loads((Path(__file__).parent/'positions_temoin/briconautes_116.json').read_text())
d_abord=('minerai','académie')
ensuite=tuple(reversed(d_abord))
for scenario in ('passés','moteur'):
    reserve=comparer(position,d_abord,scenario)
    differe=comparer(position,ensuite,scenario)
    assert reserve['possible'] and differe['possible']
    assert reserve['fin']['pv']==differe['fin']['pv']==14
    assert reserve['paiements']==[[],[]] and reserve['fin']['qic']==1
    assert reserve['note']>differe['note']
assert not comparer(position,ensuite,'prise')['possible']
assert comparer(position,d_abord,'prise')['possible']
print('Coup 116 : deux ordres, paiements et contestation vérifiés.')

# L’interface compare des lignes du classement, y compris les actions incompatibles.
from comparer_coups import comparer as comparer_selection, generer
effets=generer(position)
minerai=next(k for k,e in effets.items() if k[0]=='Puissance' and e['action']==2)
academie=next(k for k,e in effets.items() if k[0]=='Académie' and e['construction']==((4,-2),8)
             and e['tech']==3 and e['piste']==2)
premier,inverse=comparer_selection(position,[minerai,academie])
print('Diagnostic duel :', [(r.get('note'),len(r.get('mines',[])),r.get('couts'),
       [t.get('apres',{}).get('qic') for t in r.get('traces',[])],r.get('rivaux')) for r in (premier,inverse)],flush=True)
assert premier['note']==5.7 and inverse['note']==5.015
assert [len(r['mines']) for r in (premier,inverse)]==[17,7]
assert premier['traces'][1]['apres']['qic']==1 and inverse['traces'][1]['apres']['qic']==0
assert premier['couts']==['4 puissance','6 cr, 6 min']
assert len(premier['rivaux'])==2 and premier['suites_detail']
passer=next(k for k in effets if k[0]=='Passer')
assert 'raison' in comparer_selection(position,[passer,minerai])[0]
