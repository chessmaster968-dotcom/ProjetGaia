"""Non-régression sur un export public et les résultats atomiques du départage."""
import json
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from bga import lire_phase
from departage import Delai, comparer_trois_actions, prolonger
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
paliers=[]
sortie=comparer_trois_actions(position,selection,budget=30,publier=paliers.append)
assert sortie['profondeur']==3 and len(sortie['plans'])==2, sortie
assert len(paliers)==1 and paliers[0]['profondeur']==2
assert [p['actions'] for p in paliers[0]['plans']]==[p['actions'][:2] for p in sortie['plans']]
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
# Bloquer le deuxième plan avant que le palier à deux soit complet :
# aucun résultat asymétrique ne doit sortir.
avant=[]
with patch('departage.prolonger', side_effect=[None]):
    assert 'plans' not in comparer_trois_actions(position,selection,budget=30,publier=avant.append)
assert not avant
# La deuxième branche expire à la profondeur 3 : le palier à 2 reste intact.
def limiter_prolongation(n):
    compteur=0
    def agir(*args):
        nonlocal compteur
        compteur+=1
        if compteur==n:
            raise Delai
        return prolonger(*args)
    return agir

avec_delai=[]
with patch('departage.prolonger', side_effect=limiter_prolongation(4)):
    incomplet=comparer_trois_actions(position,selection,budget=30,publier=avec_delai.append)
assert incomplet['motif']=='delai' and incomplet['profondeur']==2
assert len(avec_delai)==1 and incomplet['plans']==avec_delai[0]['plans']==paliers[0]['plans']
avec_delai=[]
with patch('departage.prolonger', side_effect=limiter_prolongation(2)):
    incomplet=comparer_trois_actions(position,selection,budget=30,publier=avec_delai.append)
assert incomplet['motif']=='delai' and 'plans' not in incomplet and not avec_delai
assert position==original and classement==garder
print('Départage : deux puis trois actions chacun, paiements exacts, permutation, interruption et classement intact vérifiés.')
