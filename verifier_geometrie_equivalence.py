"""Comparaison exacte V38/courant, sans changer les limites du faisceau."""
from pathlib import Path
from time import perf_counter
from random import Random
import json
import subprocess
import sys
import factions
from analyse import analyze

base = 'af4b9188187344cf330826c83d9d74674e3a22bc'
source = subprocess.check_output(['git', 'show', base + ':factions.py'], text=True)
ancien = {'__name__': 'factions_v38'}
exec(compile(source, 'factions_v38.py', 'exec'), ancien)
reference = ancien['chercher_routes']
courant = factions.chercher_routes
v43 = {'__name__': 'factions_v43'}
source43 = subprocess.check_output(['git', 'show', 'e6e3fbf640d1882012dc7068b61879770dd90ef4:factions.py'], text=True)
exec(compile(source43, 'factions_v43.py', 'exec'), v43)
reference43 = v43['chercher_routes']
temps = [0., 0., 0.]

def comparer(*args):
    debut = perf_counter()
    a = reference(*args)
    temps[0] += perf_counter()-debut
    debut = perf_counter()
    b = courant(*args)
    temps[1] += perf_counter()-debut
    debut = perf_counter()
    c = reference43(*args)
    temps[2] += perf_counter()-debut
    assert a == b == c, (args, a, b, c)
    return b

# Preuve exécutable de l'ordre compact sur un univers réduit : mêmes
# coûts et puissances, y compris les groupes de puissance égale mais
# de tailles différentes. Les cas préfixes ne doivent pas exister.
from itertools import combinations
univers = tuple(range(9))
batiments = {0:1, 2:2, 4:3, 5:1}
classes = {}
for k in range(len(univers)+1):
    for nodes in combinations(univers,k):
        groupe = (sum(x not in batiments for x in nodes),
                  sum(batiments.get(x,0) for x in nodes))
        masque = sum(1 << (len(univers)-1-x) for x in nodes)
        classes.setdefault(groupe,[]).append((nodes,masque))
for etats in classes.values():
    assert sorted(etats) == sorted(etats,key=lambda item:-item[1])
print('Ordre lexicographique : 512 sous-ensembles, rang compact strictement équivalent.',flush=True)

rng = Random(219220)
for i in range(120):
    terrain = {(q,r) for q in range(5) for r in range(5)}
    points = rng.sample(sorted(terrain), rng.randint(2,7))
    pieces = tuple(sorted((c,rng.randint(1,4)) for c in points))
    terrain -= set(points)
    obstacles = set(rng.sample(sorted(terrain), rng.randint(0,5)))
    terrain -= obstacles
    existing = frozenset()
    if i % 3 == 0:
        origin = points[0]
        voisins = sorted(c for c in terrain if (c[0]-origin[0],c[1]-origin[1]) in factions.VOISINS)
        existing = frozenset([origin] + voisins[:1])
        terrain -= existing
    args = (pieces, frozenset(terrain), existing, rng.randint(5,12), rng.randint(0,5))
    comparer(*args)
    comparer(*args, frozenset(points))

# Cartes supplémentaires : coordonnées négatives, puissances et réseau Ivits,
# cas plus profonds susceptibles de déclencher une coupe.
for i in range(80):
    terrain = {(q,r) for q in range(-4,5) for r in range(-3,4)}
    points = rng.sample(sorted(terrain), rng.randint(3,8))
    pieces = tuple(sorted((c,rng.randint(1,4)) for c in points))
    terrain -= set(points)
    terrain -= set(rng.sample(sorted(terrain), rng.randint(0,12)))
    existing = frozenset(points[:1]) if i % 4 == 0 else frozenset()
    comparer(pieces,frozenset(terrain),existing,rng.randint(6,14),rng.randint(3,7))

for distance, maximum in [(4,6),(5,8)]:
    pieces = (((0,0),3),((distance,0),2),((2*distance,0),2))
    terrain = frozenset((q,r) for q in range(-5,2*distance+6) for r in range(-5,6)
                        if (q,r) not in dict(pieces))
    comparer(pieces,terrain,frozenset(),7,maximum)
print('322 comparaisons géométriques exactes, coupe comprise ; secondes V38/courant/V43 :',temps,flush=True)

# Compare également les effets COMPLETS de génération, pas seulement les tracés.
racine = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent
n = 0
try:
    for chemin in sorted(racine.rglob('coup*.json')):
        d = json.loads(chemin.read_text())
        if d['gamestate']['name'] != 'statePlayerTurn':
            continue
        effets = []
        durees = []
        for fonction in (reference,courant):
            factions.routes_alliances.cache_clear()
            factions.chercher_routes = fonction
            resultat = {}
            debut = perf_counter()
            analyze(d,resultat)
            durees.append(perf_counter()-debut)
            effets.append(resultat)
        assert effets[0] == effets[1], chemin
        n += 1
        print(chemin.name, 'effets',len(effets[0]), 'secondes V38/courant',durees,flush=True)
finally:
    factions.chercher_routes = courant
    factions.routes_alliances.cache_clear()
assert n > 0
print(n,'exports BGA : effets complets égaux.')
