"""Bord hexagonal exact, coordonnées négatives, obstacles et fins de lignes."""
from random import Random
from factions import masques_hexagonaux, VOISINS, chercher_routes

rng=Random(44219220)
n=0
for i in range(300):
    q0,r0=rng.randint(-20,20),rng.randint(-20,20)
    w,h=rng.randint(1,21),rng.randint(1,21)
    terrain={(q,r) for q in range(q0,q0+w) for r in range(r0,r0+h)}
    allowed=set(rng.sample(sorted(terrain),rng.randint(1,len(terrain))))
    bits,bord=masques_hexagonaux(allowed)
    assert sorted(allowed)==sorted(allowed,key=lambda p:-bits[p])
    for _ in range(50):
        choix=set(rng.sample(sorted(allowed),rng.randint(0,len(allowed))))
        attendu={(q+dq,r+dr) for q,r in choix for dq,dr in VOISINS}&allowed
        assert bord(sum(bits[p] for p in choix))==sum(bits[p] for p in attendu)
        n+=1
assert masques_hexagonaux(set()) is None
assert masques_hexagonaux({(0,0),(10000,10000)}) is None
p=(((0,0),3),((2,0),2),((4,0),2),((10000,10000),1))
s=frozenset({(1,0),(3,0),(10001,10000)})
assert masques_hexagonaux(set(dict(p))|s) is None
assert chercher_routes(p,s,frozenset(),7,2)[0] == ((((0,0),(2,0),(4,0)),((1,0),(3,0))),)
print(n,'bordures exactes ; cas vide et domaine trop large OK',flush=True)
