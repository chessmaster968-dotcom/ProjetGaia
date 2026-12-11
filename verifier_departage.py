"""Non-régression sur un export public et les résultats atomiques du départage."""
import json
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from bga import lire_phase
from departage import comparer_trois_actions
from notation import noter
from plans import plans_complets

position=lire_phase(json.loads((Path(__file__).parent/'coup61.json').read_text()))
original=deepcopy(position)
effets={}
_,notes=noter(position,[],None,effets,rapide=True)
classement=plans_complets(position,notes,effets=effets,budget_secondes=25,progressif=True)
classement.sort(key=lambda l:-l.get('plan',float('-inf')))
garder=deepcopy(classement)
coups=[l for l in classement if 'plan' in l and l['groupe']!='Passer']
a,b=coups[1:3]
selection=[[r['groupe'],r['coup'],r['transition']['indice_paiement']] for r in (a,b)]
sortie=comparer_trois_actions(position,selection,budget=30)
assert len(sortie['plans'])==2, sortie
for plan,choix in zip(sortie['plans'],(a,b)):
    actions=plan['actions']
    assert len(actions)==3 and actions[0]['coup'].endswith(choix['coup'])
    assert actions[0]['paiement']==choix['transition']['paiement']
    assert actions[1]['rivaux']
inverse=comparer_trois_actions(position,selection[::-1],budget=30)
assert inverse['plans']==sortie['plans'][::-1]
assert comparer_trois_actions(position,selection[:1]*2)['raison']
assert 'plans' not in comparer_trois_actions(position,selection,budget=0)
with patch('departage.prolonger', side_effect=[None]):
    assert 'plans' not in comparer_trois_actions(position,selection,budget=30)
assert position==original and classement==garder
print('Départage : trois actions chacun, paiements exacts, permutation, interruption et classement intact vérifiés.')
