from sequences import bonus_anticipation
assert bonus_anticipation(9,4,1,0)==5
assert bonus_anticipation(9,4,.6,0)==3
assert bonus_anticipation(9,4,.3,2)==0
assert bonus_anticipation(3,4,1,0)==0
assert bonus_anticipation(9,4,1,2)==3
print('Anticipation : différentiel, risque et absence de double comptage OK')

from sequences import meilleure_suite, diversifier
cible=('action',2)
def suite(gain,prob,nom,conflits):
    return gain,prob,nom,nom,{'conflits':conflits}
options=[suite(10,.3,'disputée',[cible]),suite(9,.3,'même cible',[cible]),suite(5,1,'libre',[])]
assert meilleure_suite(options,{cible:.3})==(6.5,'disputée','disputée')
assert meilleure_suite([suite(4,1,'libre',[])],{})[0]==4

# Vérifier la sélection avant même la simulation du deuxième tour.
from analyse import analyze
from pathlib import Path
import json
d=json.loads(Path(__file__).with_name('coup61.json').read_text())
effets={}
analyze(d,effets)
modele=next(iter(effets.values()))
actions=[('Académie',str(i),{**modele,'piste':i,'gains':{}}) for i in range(10)]
actions+= [('Puissance','ressource',{**modele,'cout':(0,0,0,0,4,0,0),'gains':{'minerai':2}}),
           ('Institut','position',{**modele,'gains':{}})]
choix=diversifier(actions,6,[(1,'minerai')])
assert len(choix)==6 and {g for g,_,_ in choix}=={'Académie','Puissance','Institut'}

# Rejouer l’export réel si son chemin est fourni.
import sys
if len(sys.argv)>1:
    from notation import noter
    from sequences import anticiper
    position=json.loads(Path(sys.argv[1]).read_text())
    _,notes=noter(position,[])
    resultat=anticiper(position,notes)
    assert not resultat['limite']
    plans=resultat['coups']
    minerais=next(c for c in plans if c['coup'].startswith('Gagner 2 minerais'))
    academie=next(c for c in plans if c['groupe']=='Académie')
    bricolage=next(c for c in plans if c['groupe']=='Bricolage')
    assert minerais['suite'].startswith('Académie')
    assert academie['suite'].startswith('Bricolage') and bricolage['suite'].startswith('Académie')
    assert academie['plan']==bricolage['plan']>minerais['plan']
print('Diversité des préparations, repli indépendant et comparaison des plans vérifiés.')
