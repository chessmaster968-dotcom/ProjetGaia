"""R-219 : comparaison du tri compact avec le tri global de V41."""
from random import Random
from functools import lru_cache
from statistics import median
from time import perf_counter
from factions import couper_frontiere_compacte

def reference(frontiere, masque_pieces, puissance_groupe, plafond):
    tries = sorted(frontiere, key=lambda n: (-puissance_groupe(n & masque_pieces), -n))
    groupes = set()
    divers, autres = [], []
    for nodes in tries:
        groupe = nodes & masque_pieces
        if groupe not in groupes:
            groupes.add(groupe)
            divers.append(nodes)
        else:
            autres.append(nodes)
    return (divers + autres)[:plafond]

rng = Random(219220)
for i in range(1000):
    mask = rng.getrandbits(15)
    weights = [rng.randint(1,4) for _ in range(15)]
    def p(g):
        return sum(w for j,w in enumerate(weights) if g & (1<<j))
    states = list({rng.getrandbits(15) for _ in range(rng.randrange(1,500))})
    rng.shuffle(states)
    cap = rng.randrange(1,len(states)+1)
    assert reference(states,mask,p,cap) == couper_frontiere_compacte(states,mask,p,cap)
print('1 000 comparaisons exactes de sélection et ordre', flush=True)

mask = 0xff
@lru_cache(None)
def power(g):
    return sum((i%3+1) for i in range(8) if g & (1<<i))
states = list({rng.getrandbits(80) for _ in range(40000)})
times = [[],[]]
for _ in range(7):
    results = []
    for i, fn in enumerate((reference,couper_frontiere_compacte)):
        t = perf_counter()
        results.append(fn(states,mask,power,2000))
        times[i].append(perf_counter()-t)
    assert results[0] == results[1]
print('Médianes du tri synthétique V41/courant :', [median(t) for t in times], flush=True)
