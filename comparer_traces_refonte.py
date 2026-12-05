"""Differential routing test against the exact pre-A5 implementation.
Run from the candidate worktree; --base points to an independent checkout.
All maps here are synthetic, and full canonical routes (not just counts) are compared.
"""
import argparse
import importlib.util
import random
from pathlib import Path
from statistics import median
from time import perf_counter
from factions import chercher_routes

def scenarios():
    def cas(pieces, largeur, budget, seuil=7, anciens=(), obstacles=(), cible=None):
        pieces=tuple(sorted(pieces))
        exist=frozenset(anciens)
        espace=frozenset((q,r) for q in range(-2,largeur+2) for r in range(-3,4)
                         if (q,r) not in dict(pieces) and (q,r) not in exist
                         and (q,r) not in obstacles)
        return pieces,espace,exist,seuil,budget,cible
    for ecart in (2,3,4,5):
        for budget in (2*ecart-3,2*ecart-2,2*ecart-1):
            yield f'trois-{ecart}-{budget}',cas([((0,0),3),((ecart,0),2),((2*ecart,0),2)],2*ecart,budget)
    yield 'ivits',cas([((0,0),7),((3,0),7)],4,4,14,[(0,0),(1,0)])
    yield 'obstacle',cas([((0,0),3),((3,0),2),((6,0),2)],6,5,obstacles=[(2,0)])
    yield 'cible',cas([((0,0),3),((2,0),2),((1,2),2)],3,4,cible=frozenset([(0,0),(2,0),(1,2)]))
    rng=random.Random(9217)
    for i in range(18):
        coords=rng.sample([(q,r) for q in range(7) for r in range(-2,3)],rng.randint(3,5))
        pieces=[(c,rng.randint(1,4)) for c in coords]
        yield f'aleatoire-{i}',cas(pieces,7,rng.randint(3,8))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--base',type=Path,required=True)
    p.add_argument('--repetitions',type=int,default=3)
    a=p.parse_args()
    spec=importlib.util.spec_from_file_location('factions_reference',a.base/'factions.py')
    ancien=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ancien)
    nombres=0
    saturations=0
    mesures=[]
    for nom,args in scenarios():
        temps=[[],[]]
        resultat=None
        for repetition in range(a.repetitions):
            for i in (0,1) if repetition%2==0 else (1,0):
                module=ancien if i==0 else __import__('factions')
                # Cold geometry cache for both; exclude cache state as a confounder.
                for nom_cache in ('voisinage_alliances','geometrie_alliances','distances_alliances'):
                    cache=getattr(module,nom_cache,None)
                    if cache is not None:
                        cache.cache_clear()
                debut=perf_counter()
                actuel=module.chercher_routes(*args)
                temps[i].append(perf_counter()-debut)
                if resultat is None: resultat=actuel
                assert resultat==actuel, f'Tracés, ordre ou limite différents : {nom}'
        routes,limite=resultat
        nombres+=len(routes)
        saturations+=limite is not None
        m=[median(t) for t in temps]
        mesures.append(m)
        print(nom,len(routes),'limite',limite,'médianes',*[round(t,6) for t in m],flush=True)
    assert saturations>0,'Le test doit couvrir au moins une saturation du faisceau'
    print('Bilan',len(mesures),'cas',nombres,'tracés',saturations,'saturations, 0 écart',
          'somme des médianes',*[round(sum(m[i] for m in mesures),6) for i in (0,1)],flush=True)

if __name__=='__main__':
    main()
