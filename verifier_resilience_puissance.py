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
