"""Oracles des critères mutualisés, indépendants de leurs implémentations."""
from itertools import product
from random import Random
from evaluation import Evaluation, stock_jetons_cycle
from puissance import Bols
from objectifs import REVENUS_TECH

rng=Random(17061)
n=0
def verifier(calcule, attendu):
    global n
    assert type(calcule) is type(attendu) and calcule==attendu,(calcule,attendu)
    n+=1

# Pierre dans chaque zone, y compris Gaia (0) et absence (-1).
for mult,pierre in product((1,2),(-1,0,1,2,3)):
    m=Evaluation(3,mult,0,0,0)
    for _ in range(100):
        b=Bols(*(rng.randrange(10) for i in range(4)),pierre)
        verifier(stock_jetons_cycle(b), b.i+b.ii+b.iii+b.gaia+int(b.pierre>=0))
        verifier(m.capacite_durable(b),(b.i+b.ii+b.iii+b.gaia)*mult+3*int(b.pierre>=0))

# Tuiles absentes, acquises et recouvertes : soustraction après
# actualisation de chacune, pas d'actualisation d'un revenu net.
for manche,mult in product(range(1,7),(1,2)):
    m=Evaluation(manche,mult,0,0,0)
    def ancien(tile):
        o,c,k,p=REVENUS_TECH.get(tile,(0,0,0,0))
        return (.75*o+.3*c+.8*k+.15*mult*p)*sum(.85**i for i in range(6-manche))
    for tech,cover in product((None,0,*range(1,45)),repeat=2):
        verifier(m.delta_revenu_technologie(tech,cover),ancien(tech)-ancien(cover))
print('Critères partagés :',n,'égalités exactes, stock, capacité durable et delta de technologie.')
