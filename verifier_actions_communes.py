"""Regression: shared power actions remain occupied until a round transition."""
from copy import deepcopy
from pathlib import Path
import json
import sys
from analyse import analyze
from plans import jouer
from report import prochaine_manche
from actions import ZERO

d=json.loads(Path(sys.argv[1] if len(sys.argv)>1 else Path(__file__).with_name('coup61.json')).read_text())
pid=str(d['gamestate']['active_player'])
p=d['players'][pid]
d['board']['roundNum']=1
d['gamestate']['name']='statePlayerTurn'
p.update(gold=12,ore=6,knowledge=4,qic=4,power=[0,0,4,8],hasPassed=0)
d['board']['usedActions']=[0]*max(46,len(d['board']['usedActions']))
def options(etat):
    effets={}
    analyze(etat,effets,ignorer_alliances=True)
    return effets
libres=options(d)
deux=next(e for (g,l),e in libres.items() if g=='Mine avec 2 étapes offertes')
jetons=next(e for (g,l),e in libres.items() if g=='Puissance' and l.startswith('Gagner 2 jetons I'))
d['board']['usedActions'][12]=int(pid)
d['board']['usedActions'][11]=999
avant=deepcopy(d['board']['usedActions'])
assert not any(g in ('Mine avec 1 étape offerte','Mine avec 2 étapes offertes') for g,l in options(d))
assert jouer(d,'Mine avec 2 étapes offertes',deux) is None
apres=jouer(d,'Puissance',jetons)
assert apres is not None
assert apres['board']['usedActions'][1]==int(pid)
assert apres['board']['usedActions'][11:13]==avant[11:13]
assert d['board']['usedActions']==avant
assert not any(g=='Mine avec 2 étapes offertes' for g,l in options(apres))
assert jouer(apres,'Mine avec 2 étapes offertes',deux) is None
assert jouer(apres,'Puissance',jetons) is None
assert apres['derniere_action']['action_commune']==1
d['income']={**d.get('income',{}),pid:[0,0,0,0,[],[],[],0]}
nouveau=prochaine_manche(d,pid,0,ZERO)
assert nouveau['board']['roundNum']==2 and not any(nouveau['board']['usedActions'])
assert d['board']['usedActions']==avant
print('Actions communes : conservation, rejet de réutilisation et réinitialisation de manche OK.')
