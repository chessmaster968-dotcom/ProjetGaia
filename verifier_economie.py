"""Tests ciblés de la valeur marginale, sans dépendance au navigateur."""
from dataclasses import replace
from types import SimpleNamespace
from evaluation import Evaluation

def reserve(c=0,o=0,k=0,q=0):
    return SimpleNamespace(credits=c,minerai=o,connaissance=k,qic=q)
e=Evaluation(2,1,0,0,0,revenus=(4,4,2,0))
for i in range(4):
    assert e.marginale(i,0)>e.marginale(i,12)
    assert e.COEFFICIENTS[i]*.60<=e.marginale(i,100)<=e.COEFFICIENTS[i]*1.65
assert replace(e,revenus=(10,4,2,0)).marginale(0,0)<e.marginale(0,0)
a,b,c=reserve(5,2,2),reserve(12,2,2),reserve(5,4,2)
assert abs(e.ressources_reference(b)-e.ressources_reference(a)-2.1)<1e-9
assert abs(e.ressources_reference(c)-e.ressources_reference(a)-1.5)<1e-9
assert abs(e.correction_ressources(a,b)+e.correction_ressources(b,a))<1e-9
assert abs(replace(e,dynamique=False).ressources(b)-e.ressources_reference(b))<1e-9
assert e.ressources(reserve(0,2))-e.ressources(reserve(0,0))>e.ressources(reserve(0,12))-e.ressources(reserve(0,10))
assert abs(e.ressources(c)-e.ressources(a)-(e.ressources_reference(c)-e.ressources_reference(a)+e.correction_ressources(a,c)))<1e-9
print('Valorisation marginale : bornes, rareté, revenu, symétrie, référence et décomposition vérifiés.')
