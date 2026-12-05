"""Regression: durable power engine, scenario from export move 107."""
from dataclasses import replace
from evaluation import Evaluation
from puissance import Bols

e = Evaluation(3, 1, 4, 1, 0)
b = Bols(0, 4, 3, 0)
v = e.resilience_puissance
assert v(b) == 0
loss = [v(Bols(0, n, 0, 0)) for n in range(8)]
assert all(loss[i+1] > loss[i] for i in range(7))
assert all(loss[i+1]-loss[i] > loss[i+2]-loss[i+1] for i in range(6))
assert v(Bols(0, 7, 0, 0)) == v(Bols(0, 0, 0, 7))
assert v(Bols(4, 0, 3, 0)) == v(b)
assert replace(e, manche=6).resilience_puissance(Bols(0, 1, 0, 0)) == 0
assert replace(e, manche=5).resilience_puissance(Bols(0, 2, 0, 0)) > v(Bols(0, 2, 0, 0))
assert replace(e, nouveaux=2).resilience_puissance(Bols(0, 2, 0, 0)) > v(Bols(0, 2, 0, 0))
assert replace(e, multiplicateur=2).resilience_puissance(Bols(0, 4, 0, 0)) == 0
assert v(Bols(0, 4, 0, 0, 0)) == 0
assert e.cycle(Bols(0, 4, 0, 0)) < e.cycle(b)
print('Power resilience regression OK:', loss)

# Strictly decreasing strategic penalty on every round, for each deficit.
for stock in range(7):
    bols=Bols(0, stock, 0, 0)
    penalties=[-replace(e, manche=m).resilience_puissance(bols) for m in range(1,7)]
    assert all(a>b for a,b in zip(penalties,penalties[1:])), penalties
    assert penalties[-1]==0
print('Strategic horizon: strict decrease for all 7 deficit levels.')

# Profil expérimental : reconstitution payante, jamais gratuite.
modele=Evaluation(2,2,0,0,0,race=13,institut=True)
vide=Bols(0,0,0,0)
assert modele.resilience_reconstituable(vide,0)==modele.resilience_puissance(vide)
notes=[modele.resilience_reconstituable(vide,n) for n in range(6)]
assert all(a<=b for a,b in zip(notes,notes[1:]))
assert notes[2]>notes[0]
assert notes[-1]<0
assert modele.resilience_reconstituable(Bols(0,4,0,0),5)==0
assert replace(modele,manche=6).resilience_reconstituable(vide,5)==0
print('Reconstitution payante expérimentale :',notes)
