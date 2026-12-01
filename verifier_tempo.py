"""Tests ciblés : classification temporelle et non-double-comptage."""
from report import cle_expiration, penalite_renoncement

def option(**kwargs):
    c=dict(passe=False,construction=None,tech_utilisee=None,action=None,conflits=())
    c.update(kwargs)
    return c

assert cle_expiration('Institut Moweyds',option(),4)==('faction',0)
assert cle_expiration('Institut Firaks',option(),4)==('faction',0)
assert cle_expiration('Académie',option(),4)==('academie',0)
assert cle_expiration('Académie',option(construction=((1,2),8)),4) is None
assert cle_expiration('Action technologique',option(tech_utilisee=9),4)==('technologie',9)
assert cle_expiration('Puissance',option(action=3,conflits=(('action',3),)),4)==('partagee',3)
assert cle_expiration('Booster portée',option(action=14),4)==('personnelle',14)
assert cle_expiration('Laboratoire',option(),4) is None
assert cle_expiration('Laboratoire',option(),6)==('fin','Laboratoire')
assert cle_expiration('Passer',option(passe=True),6) is None
assert penalite_renoncement(5,2)==3
assert penalite_renoncement(-2,0)==0
assert penalite_renoncement(1,2)==0
print('Classification temporelle et pénalité incrémentale : OK')
