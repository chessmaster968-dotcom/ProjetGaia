"""Régressions ciblées : identité publique, carte, paiements et cache."""
from copy import deepcopy
from plans import cle_transition, cle_cache_plan

base=dict(players={},map={'0':{'0':{'buildings':[]}}},board={},gamestate={},
          derniere_action=dict(id='identifiant-partage',paiement=['A'],conflits=[]))
autre=deepcopy(base)
assert cle_transition(base,'Alliance')==cle_transition(autre,'Alliance')
assert cle_transition(base,'Alliance')!=cle_transition(autre,'Autre alliance')
autre['map']['0']['0']['buildings'].append({'buildingId':1})
assert cle_transition(base,'Alliance')!=cle_transition(autre,'Alliance')
autre=deepcopy(base)
autre['derniere_action']['paiement']=['B']
assert cle_transition(base,'Alliance')!=cle_transition(autre,'Alliance')
assert cle_cache_plan(base,False,True,True,())!=cle_cache_plan(autre,False,True,True,())
assert cle_cache_plan(base,False,True,False,())==cle_cache_plan(autre,False,True,False,())
assert cle_cache_plan(base,False,False,False,())!=cle_cache_plan(base,True,False,False,())
print('Identité de transition : carte, libellé, paiements et horizon vérifiés.')
