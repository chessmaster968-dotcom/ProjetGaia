"""Compare power scoring policies on controlled sacrifices and real legal effects."""
import json
from pathlib import Path
from dataclasses import replace
from evaluation import Evaluation
from puissance import Bols
from conversions import Reserve
from analyse import analyze
from plans import jouer

for manche in range(1,7):
    for race,mult,fleet in ((1,1,False),(13,2,True),(3,1,True),(5,1,False)):
        for nouveaux in (0,1,2):
            modele=Evaluation(manche,mult,4,nouveaux,0,race=race,flotte=fleet)
            for stock in range(9):
                b=Bols(0,stock,0,0,1 if race==5 else -1)
                valeurs=[modele.cycle_reconstituable(b,m) for m in range(9)]
                assert valeurs[0]==modele.cycle(b,0)
                assert all(a<=b for a,b in zip(valeurs,valeurs[1:]))
                for minerai,v in enumerate(valeurs):
                    options=[modele.cycle(b,0)]
                    for n in range(1,min(minerai,8)+1):
                        cout=sum(modele.marginale(1,minerai-i) for i in range(1,n+1))
                        fin=replace(b,iii=b.iii+n) if race==3 and fleet else replace(b,i=b.i+n)
                        options.append(modele.cycle(fin,0)-cout)
                    assert abs(v-max(options))<1e-9
                if manche==6:
                    assert valeurs==[0]*9
print('Contrat de reconstruction unique : 648 configurations, 5832 réserves vérifiées.')

def correction(d,pid):
    m=Evaluation.position(d,pid)
    r=Reserve.joueur(d['players'][pid])
    return m.cycle_reconstituable(r.bols,r.minerai)-m.cycle(r.bols,r.minerai)

for path in ('coup61.json','positions_temoin/briconautes_116.json'):
    d=json.loads(Path(path).read_text())
    pid=str(d['gamestate']['active_player'])
    effets={}
    analyze(d,effets)
    avant=correction(d,pid)
    familles={}
    for (g,l),e in effets.items():
        if not e['cout'][5]:
            continue
        fin=jouer(d,g,e)
        if fin is None:
            continue
        familles.setdefault(g,[]).append(round(correction(fin,pid)-avant,4))
    print(path,json.dumps({g:dict(nombre=len(v),minimum=min(v),maximum=max(v)) for g,v in familles.items()},ensure_ascii=False))
