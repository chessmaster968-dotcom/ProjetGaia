"""Oracle indépendant des horizons historiques, sans tolérance numérique."""
from random import Random
from itertools import product
from evaluation import Evaluation, valeur_action_academie
from puissance import Bols
from factions import a_passe
from objectifs import REVENUS_TECH

rng=Random(17059)
n=0
def verifier(calcule, attendu):
    global n
    assert type(calcule) is type(attendu) and calcule==attendu,(calcule,attendu)
    n+=1

for manche,mult,tile in product(range(1,7),(1,2),range(1,45)):
    m=Evaluation(manche,mult,0,0,0)
    minerai,credits,connaissance,charge=REVENUS_TECH.get(tile,(0,0,0,0))
    verifier(m.revenu_technologie(tile),
             (.75*minerai+.3*credits+.8*connaissance+.15*mult*charge)
             *sum(.85**tour for tour in range(6-manche)))

for manche,race,batiment,passe,utilisee in product(range(1,7),(1,10),(0,1),(0,1),(0,1)):
    p=dict(raceId=race,buildings={'8':batiment},hasPassed=passe,hasUsedAcademyAction=utilisee)
    gain=1.2 if race==10 else 1.1
    disponible=int(not a_passe(p) and not utilisee)
    attendu=0.0 if batiment else .65*gain*(disponible+sum(.85**i for i in range(1,7-manche)))
    verifier(valeur_action_academie(p,manche),attendu)

for manche in range(1,7):
    for _ in range(100):
        mult=rng.choice((1,2))
        charge,nouveaux,directs=(rng.randrange(6) for i in range(3))
        b=Bols(*(rng.randrange(5) for i in range(4)),rng.choice((-1,0,1,2,3)))
        m=Evaluation(manche,mult,charge,nouveaux,directs,race=rng.choice((1,3,5,13,14)))
        horizon=max(0,6-manche)
        capacite=(b.i+b.ii+b.iii+b.gaia)*mult+3*int(b.pierre>=0)
        manque=lambda n:max(0,7-n)**2
        attendu=-.55*manque(capacite)
        for tour in range(1,horizon+1):
            capacite+=(nouveaux+directs)*mult
            attendu-=.30*.85**(tour-1)*manque(capacite)
        verifier(m.resilience_puissance(b),attendu*min(1,horizon/5) if horizon else 0.0)
        capacite=(b.i+b.ii+b.iii)*mult+3*(b.pierre in (1,2,3))
        perte=0
        for seuil,date,prime in zip((4,6),m.acces_puissance(b),(1.2,.6)):
            if capacite<seuil:
                perte+=prime*sum(.85**(tour-manche) for tour in range(manche,date))
        verifier(m.valeur_acces(b),-perte)
        if manche==6:
            attendu=0
        else:
            stock=b.i+b.ii+b.iii+b.gaia+int(b.pierre>=0)
            attendu=.75*min(stock,8)
            attendu+=.30*mult*(b.iii+.5*b.ii)
            for tour in range(1,7-manche):
                stock+=nouveaux+directs
                disponibles=min(stock,charge/2+directs)
                attendu+=.55*mult*disponibles*.85**(tour-1)
            attendu+=m.valeur_acces(b)+m.resilience_puissance(b)
        verifier(m.cycle(b,0),attendu)
print('Horizons historiques :',n,'égalités exactes, technologie, académie et cycle de puissance.')
