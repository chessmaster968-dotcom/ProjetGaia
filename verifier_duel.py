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
