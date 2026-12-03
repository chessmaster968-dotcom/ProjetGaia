"""R-219/R-220 : clés strictes et géométrie réelle, sans comparer des libellés."""
import json
import sys
from itertools import permutations
from pathlib import Path
from analyse import regrouper_traces_alliance
from sequences import signature_action, diversifier
from factions import chercher_routes, structure_power
from puissance import Bols

bat=[(0,0),(3,0)]
a=[(1,0),(2,0)]
b=[(1,-1),(2,-1)]
r=[(bat,a),(bat[::-1],b),(bat,a[::-1])]
assert regrouper_traces_alliance(r)==[(tuple(bat),tuple(b)),(tuple(bat),tuple(a))]
for p in permutations(r):
    assert regrouper_traces_alliance(p)==regrouper_traces_alliance(r)
assert len(regrouper_traces_alliance([(bat,a),(bat,a+[(2,1)]),(bat+[(4,0)],a)]))==3

base={'booster_suivant':1,'cout':(0,0,0,0,0,2,0),
      'satellites':tuple(a),'lieux':frozenset(bat+a),
      'choix_immediats':(),'gains':{'minerai':2,'qic':1},
      'bols':(Bols(0,1,2,3),),'conflits':(('case',(1,0)),),
      'tuile':2,'tech':5,'cover':0,'piste':1,
      'construction':((0,0),4),'cohabitation':False}
k=signature_action('Test',base)
assert k==signature_action('Test',dict(reversed(list(base.items()))))
assert k==signature_action('Test',{**base,'gains':{'qic':1,'minerai':2}})
variations={'booster_suivant':2,'cout':(0,0,0,0,0,3,0),
            'satellites':tuple(b),'lieux':frozenset(bat+b),
            'choix_immediats':('planète perdue',),'gains':{'minerai':1,'qic':1},
            'bols':(Bols(0,2,1,3),),'conflits':(('case',(1,-1)),),
            'tuile':3,'tech':6,'cover':2,'piste':2,
            'construction':((3,0),4),'cohabitation':True}
for key,value in variations.items():
    assert k!=signature_action('Test',{**base,key:value}), key
options=[('Test','original',base),('Test','doublon',dict(base))]
options += [('Test',key,{**base,key:value}) for key,value in variations.items()]
retenus=diversifier(options,len(options))
assert len(retenus)==1+len(variations)
assert 'doublon' not in [l for _,l,_ in retenus]
print('Signatures strictes : ordre, doublon exact et 14 différences préservées.')

# Fournir l'export réel ProjetGaia-positions/2026-11-29/coup-72.json.
# Budget fixé à 8 uniquement pour isoler la géométrie, pas pour tester le paiement.
if len(sys.argv)>1:
    d=json.loads(Path(sys.argv[1]).read_text())
    pid=str(d['gamestate']['active_player'])
    p=d['players'][pid]
    cells={(h['q'],h['r']):h for row in d['map'].values() for h in row.values()}
    pieces=tuple(sorted((key,power) for key,h in cells.items() if
                 (power:=sum(structure_power(p,h,b) for b in h['buildings']
                             if str(b['playerId'])==pid and b['buildingId']>=3))))
    assert pieces==(((-3,6),1),((-2,2),2),((-2,5),1),((5,1),3))
    space=frozenset(key for key,h in cells.items() if not h['planetType']
                    and all(str(b['playerId'])!=pid and b['buildingId'] in (1,3)
                            for b in h['buildings']))
    routes,limite=chercher_routes(pieces,space,frozenset(),7,8)
    assert limite is None and len(routes)==3
    assert len({(batiments,len(satellites)) for batiments,satellites in routes})==1
    assert len(regrouper_traces_alliance(routes))==3
    assert all(len(satellites)==8 for _,satellites in routes)
    assert len({satellites for _,satellites in routes})==3
    print('Export 72 : trois tracés distincts de huit satellites, tous conservés.')

# V35 : signature d'affichage, indépendante du libellé et des variantes de tuile.
from actions import decision_strategique
s=lambda g,l,e: decision_strategique(g,l,e)['signature']
a={'lieux':frozenset({(0,0),(3,0),(1,0),(2,0)}),'satellites':((1,0),(2,0)),'alliance':True,'tuile':2}
b={**a,'lieux':frozenset({(0,0),(3,0),(1,-1),(2,-1)}),'satellites':((1,-1),(2,-1))}
assert s('Alliance','A',a)!=s('Alliance','A',b)
assert s('Alliance','A',a)==s('Alliance','B',{**a,'tuile':3,'satellites':tuple(reversed(a['satellites']))})
assert decision_strategique('Alliance','A',a)['cases']==[(0,0),(1,0),(2,0),(3,0)]
t={'tech':4,'construction':((0,0),6),'lieux':frozenset({(0,0)}),'action':39}
assert s('Laboratoire','A',t)==s('Laboratoire','B',{**t,'tech':5,'piste':2,'cover':3})
assert s('Laboratoire','A',t)!=s('Laboratoire','A',{**t,'construction':((1,0),6),'lieux':frozenset({(1,0)})})
assert s('Laboratoire','A',t)!=s('Laboratoire','A',{**t,'action':40})
assert s('Passer','A',{'passe':True,'booster_suivant':1})==s('Passer','B',{'passe':True,'booster_suivant':2})
assert s('Puissance','A',{})!=s('Puissance','B',{})
assert decision_strategique('Projet Gaia','A',{'cible':(-1,4)})['cases']==[(-1,4)]
assert decision_strategique('Institut Moweyds','A',{'anneau':(2,-1)})['cases']==[(2,-1)]
json.dumps(decision_strategique('Alliance','A',a))
print('Signature de présentation : 11 contrôles OK.')
