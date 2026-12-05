"""Contrat des trois politiques historiques de reconstruction payante.
Oracle des boucles d'agrégation et du prix marginal, pas des dates d'accès.
Les profils restent distincts : aucun changement de stratégie.
"""
from random import Random
from dataclasses import replace
from evaluation import Evaluation
from puissance import Bols

rng=Random(17060)
n=0
def verifier(calcule, attendu):
    global n
    assert type(calcule) is type(attendu) and calcule==attendu,(calcule,attendu)
    n+=1

def marginale(m,index,stock):
    base=(.3,.75,.8,1.1)[index]
    besoin=(10,5,4,2)[index]
    revenu=max(0,m.revenus[index]) if len(m.revenus)==4 else besoin
    horizon=min(1,max(0,(6-m.manche)/2))
    ratio=(max(0,stock)+.5*revenu*horizon)/besoin
    rarete=max(.60,min(1.65,1.65-.65*ratio))
    return base*rarete

def prix(m,stock):
    return marginale(m,1,stock) if m.dynamique else .75

for manche in range(1,7):
    for race in (1,3,7,10,13):
        for dynamique in (False,True):
            for flotte in (False,True):
                for _ in range(4):
                    mult=2 if race==13 and rng.randrange(2) else 1
                    revenus=rng.choice(((),tuple(rng.randrange(9) for i in range(4))))
                    m=Evaluation(manche,mult,*(rng.randrange(6) for i in range(3)),
                                 race=race,flotte=flotte,revenus=revenus,dynamique=dynamique)
                    b=Bols(*(rng.randrange(3) for i in range(4)),rng.choice((-1,0,1,2,3)))
                    minerai=rng.randrange(10)
                    for i in range(4):
                        verifier(m.marginale(i,minerai),marginale(m,i,minerai))
                    valeur=m.resilience_puissance(b)
                    if manche<6:
                        capacite=(b.i+b.ii+b.iii+b.gaia)*mult+3*int(b.pierre>=0)
                        cout=0.
                        for j in range(1,min(minerai,max(0,(7-capacite+mult-1)//mult))+1):
                            cout+=prix(m,minerai-j)
                            retabli=replace(b,iii=b.iii+j) if race==3 and flotte else replace(b,i=b.i+j)
                            valeur=max(valeur,m.resilience_puissance(retabli)-cout)
                    verifier(m.resilience_reconstituable(b,minerai),valeur)
                    if manche==6:
                        valeur=0
                    else:
                        stock=b.i+b.ii+b.iii+b.gaia+int(b.pierre>=0)
                        valeur=.75*min(stock,8)
                        valeur+=.30*mult*(b.iii+.5*b.ii)
                        for tour in range(1,7-manche):
                            stock+=m.nouveaux+m.directs
                            disponibles=min(stock,m.charge/2+m.directs)
                            valeur+=.55*mult*disponibles*.85**(tour-1)
                        acces=m.valeur_acces(b)
                        cout=0
                        for j in range(1,min(minerai,6,max(0,6-b.i-b.ii-b.iii))+1):
                            cout+=prix(m,minerai-j)
                            retabli=replace(b,iii=b.iii+j) if race==3 and flotte else replace(b,i=b.i+j)
                            acces=max(acces,m.valeur_acces(retabli)-cout)
                        valeur+=acces+m.resilience_puissance(b)
                    verifier(m.cycle(b,minerai),valeur)
                    meilleur=m.cycle(b,0)
                    if manche<6:
                        cout=0.
                        for j in range(1,min(minerai,8)+1):
                            cout+=prix(m,minerai-j)
                            retabli=replace(b,iii=b.iii+j) if race==3 and flotte else replace(b,i=b.i+j)
                            meilleur=max(meilleur,m.cycle(retabli,0)-cout)
                    verifier(m.cycle_reconstituable(b,minerai),meilleur)
print('Reconstruction historique et candidate :',n,'égalités exactes, 480 configurations.')
