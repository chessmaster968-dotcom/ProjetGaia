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
if len(sys.argv)>1 and not sys.argv[1].startswith('--'):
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

# Un gain à résoudre garde un représentant même sous une coupe de largeur un.
from sequences import anticiper, diversifier_plans
from plans import meilleure_action
from copy import deepcopy
options=[('Recherche','ordinaire',{**modele,'choix_immediats':()})]
for suite in [('mine de technologie',),('planète perdue',),('tuile Alliance 11',),
              ('tuile Alliance 12',),('tuile Alliance 13',),('planète perdue','mine de technologie')]:
    for variante in ('A','B'):
        options.append(('Recherche',str(suite)+variante,{**modele,'choix_immediats':suite}))
choisis=diversifier_plans(options,1)
assert len(choisis)==7 and [l for _,l,_ in choisis[1:]]==[l for _,l,_ in options[1::2]]

position=deepcopy(d)
pid=str(position['gamestate']['active_player'])
joueur=position['players'][pid]
joueur.update(raceId=1,knowledge=8,gold=10,ore=6,qic=4,research=[0,0,4,0,0,0,0],
              techs=[],fedTiles=[{'fedTokenId':4,'isGreen':1}])
for j,p in position['players'].items():
    if j!=pid:
        p['hasPassed']=1
        p['research'][2]=0
choix={}
analyze(position,choix)
g,label=next(cle for cle,e in choix.items() if cle[0]=='Recherche' and e['piste']==2)
assert choix[g,label]['choix_immediats']==('planète perdue',)
avant=deepcopy(position)
from time import monotonic
from factions import routes_alliances
cache_avant=routes_alliances.cache_info()
diagnostic={}
debut=monotonic()
# Diagnostic optionnel : profil réel du test de référence, sans modifier son budget.
if '--profil' in sys.argv:
    import cProfile
    import pstats
    profil=cProfile.Profile()
    plan=profil.runcall(anticiper,position,{g:{label:{'score':0}}},diagnostic=diagnostic)
    pstats.Stats(profil).strip_dirs().sort_stats('cumulative').print_stats(30)
else:
    plan=anticiper(position,{g:{label:{'score':0}}},diagnostic=diagnostic)
duree=monotonic()-debut
print('Diagnostic Planète perdue :',round(duree,3),'s ;',
      'limite',plan['limite'],'sélection',plan['selection'],'coups',len(plan['coups']),flush=True)
print('Transitions initiales',diagnostic,flush=True)
cache_apres=routes_alliances.cache_info()
print('Cache alliances : hits',cache_apres.hits-cache_avant.hits,'misses',cache_apres.misses-cache_avant.misses,'taille',cache_apres.currsize,'capacité',cache_apres.maxsize,flush=True)
if '--cache' in sys.argv:
    import sequences
    from time import perf_counter
    # Compare complete functional results, separately from the real-budget test.
    # An external CI timeout remains mandatory.
    horloge=sequences.monotonic
    try:
        sequences.monotonic=lambda:0
        import factions
        from functools import lru_cache
        import os
        # Isoler chaque capacité dans un processus de benchmark.
        capacite=int(os.environ.get('GAIA_CACHE_BENCHMARK','256'))
        original=factions.routes_alliances
        routes_alliances=lru_cache(maxsize=capacite)(original.__wrapped__)
        factions.routes_alliances=routes_alliances
        import resource
        reference=None
        for nom in ('froid','chaud','chaud_2'):
            avant_cache=routes_alliances.cache_info()
            t=perf_counter()
            diagnostic={}
            resultat=anticiper(position,{g:{label:{'score':0}}},diagnostic=diagnostic)
            duree=perf_counter()-t
            apres_cache=routes_alliances.cache_info()
            assert any(c['coup']==label and c.get('suite') for c in resultat['coups'])
            assert position==avant
            if reference is None:
                reference=resultat
            else:
                assert reference==resultat, 'Résultats différents selon état du cache'
            print('Benchmark cache',capacite,nom,round(duree,3),'s',
                  'hits',apres_cache.hits-avant_cache.hits,
                  'misses',apres_cache.misses-avant_cache.misses,
                  'taille',apres_cache.currsize,'transitions',diagnostic,
                  'rss_pic_mio',round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,2),flush=True)
    finally:
        sequences.monotonic=horloge
        factions.routes_alliances=original
    sys.exit(0)
if '--profil' not in sys.argv:
    assert duree < 12, ('Budget Planète perdue dépassé', duree)
assert any(c['coup']==label and c.get('suite') for c in plan['coups'])
reponses=[]
meilleure_action(position,pid,alternatives=reponses)
assert any(any('Planète perdue' in s for s in etat['derniere_action']['complements'])
           and any(h['planetType']==10 for row in etat['map'].values() for h in row.values())
           for _,etat,_ in reponses)
assert position==avant
print('Choix immédiats retenus en anticipation et Planète perdue placée dans la suite classée.')
