"""Le chemin de génération du passage doit reproduire les effets complets."""
from copy import deepcopy
from pathlib import Path
from time import perf_counter
import json
import sys
from analyse import analyze

def comparer(d):
    avant=deepcopy(d)
    complet={}
    debut=perf_counter()
    analyze(d,complet)
    t1=perf_counter()-debut
    rapide={}
    debut=perf_counter()
    analyze(d,rapide,passage_seul=True)
    t2=perf_counter()-debut
    assert rapide=={cle:e for cle,e in complet.items() if e['passe']}
    assert d==avant
    return len(rapide),t1,t2

base=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent
n=0
for chemin in sorted(base.rglob('coup*.json')):
    d=json.loads(chemin.read_text())
    if d['gamestate']['name']!='statePlayerTurn':
        continue
    n+=1
    print(chemin.name, 'passages / complet / rapide :',comparer(d))
d=json.loads(Path(__file__).with_name('coup61.json').read_text())
d['board']['roundNum']=6
assert comparer(d)[0]==1
assert n>0
print(n,'exports : effets de passage identiques, état intact.')
