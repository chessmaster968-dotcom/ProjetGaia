"""Diagnostic apparié des deux assertions historiques non liées aux performances.
Témoins publics seulement ; les assertions historiques restent inchangées.
"""
import argparse
from pathlib import Path
from comparer_notation_refonte import capture, differences_exactes

DUEL = r"""
import json, sys
from pathlib import Path
from copy import deepcopy
from comparer_coups import comparer, generer
d=json.loads(Path(sys.argv[1]).read_text())
avant=deepcopy(d)
effets=generer(d)
mine=next(k for k,e in effets.items() if k[0]=='Puissance' and e['action']==2)
acad=next(k for k,e in effets.items() if k[0]=='Académie' and e['construction']==((4,-2),8)
          and e['tech']==3 and e['piste']==2)
r=comparer(d,[mine,acad])
assert d==avant
print(json.dumps(r,sort_keys=True,allow_nan=False))
"""

ITARS = r"""
import json, sys
from pathlib import Path
from copy import deepcopy
from report import resoudre_gaia
d=json.loads(Path(sys.argv[1]).read_text())
pid=str(d['gamestate']['active_player'])
p=d['players'][pid]
p.update(raceId=1,power=[4,0,0,0],knowledge=0,gold=0,qic=0,ore=0)
p['buildings']['9']=0
p.update(raceId=14,power=[8,0,0,0],techs=[],score=0,research=[0,3,3,3,3,3,3])
avant=deepcopy(d)
fin=resoudre_gaia(d,pid)
assert d==avant
print(json.dumps(fin,sort_keys=True,allow_nan=False))
"""

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--base',required=True,type=Path)
    args=parser.parse_args()
    root=Path(__file__).resolve().parent
    ok=True
    for nom,source,script in (
        ('duel',root/'positions_temoin/briconautes_116.json',DUEL),
        ('itars',root/'coup61.json',ITARS),
    ):
        a,_=capture(args.base.resolve(),source,script,300)
        b,_=capture(root,source,script,300)
        if nom=='duel':
            for etiquette,r in (('main',a),('candidat',b)):
                print(etiquette,'notes',[x.get('note') for x in r],
                      'mines',[len(x.get('mines',[])) for x in r],
                      'oracle historique',[x.get('note') for x in r]==[5.7,5.015])
        else:
            for etiquette,r in (('main',a),('candidat',b)):
                pid=str(r['gamestate']['active_player'])
                j=r['players'][pid]
                print(etiquette,'Itars technologies',len(j['techs']),'bols',j['power'],
                      'oracle historique',len(j['techs'])==2 and j['power'][0]==0)
        ecarts=list(differences_exactes(a,b))
        print(nom,'écarts stricts main/candidat',len(ecarts),flush=True)
        for chemin,avant,apres in ecarts[:20]:
            print(chemin,repr(avant),repr(apres))
        ok=ok and not ecarts
    if not ok:
        raise SystemExit(1)

if __name__=='__main__':
    main()
