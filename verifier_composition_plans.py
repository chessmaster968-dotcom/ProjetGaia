"""Regression of plan-only adjustments across recursive passage composition."""
from evaluation import prolonger_composantes, penalite_risque_suite

depart=dict(pv=20,ressources=8,puissance=3)
intermediaire=dict(pv=24,ressources=6,puissance=4)
suite=dict(pv=5,ressources=3,puissance=-1)
assert prolonger_composantes(depart,intermediaire,suite)==dict(pv=9,ressources=1,puissance=0)
_,penalite=penalite_risque_suite(8,2)
assert penalite==3
suite_risque={**suite,'risque_adverse':-penalite}
resultat=prolonger_composantes(depart,intermediaire,suite_risque)
assert resultat==dict(pv=9,ressources=1,puissance=0,risque_adverse=-3)
assert sum(resultat.values())==sum(suite_risque.values())+sum(intermediaire.values())-sum(depart.values())
precedent=dict(pv=18,ressources=9,puissance=3)
prolonge=prolonger_composantes(precedent,depart,resultat)
assert prolonge['risque_adverse']==-3
assert sum(prolonge.values())==sum(resultat.values())+sum(depart.values())-sum(precedent.values())
assert suite_risque['risque_adverse']==-3 and 'risque_adverse' not in depart
for mauvais in ({**suite,'erreur':1},{'pv':5}):
    try:
        prolonger_composantes(depart,intermediaire,mauvais)
    except ValueError:
        pass
    else:
        raise AssertionError('Référentiel incohérent accepté')
print('Composition : sans risque, avec risque, récursion, conservation et référentiel strict OK.')
