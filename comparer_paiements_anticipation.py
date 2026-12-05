"""Compare first-payment policies on matched resource stress scenarios."""
import argparse
import json
from copy import deepcopy
from pathlib import Path
from time import perf_counter
from notation import noter
from bga import lire_phase
from sequences import anticiper
from comparer_preselection import scenarios

def mesurer(position):
    position=lire_phase(position)
    original=deepcopy(position)
    _,notes=noter(position,[],rapide=True)
    sorties={}
    for nom,variantes in (('historique',False),('variantes',True)):
        # Equal cold routing and conversion caches for each timed policy.
        from factions import routes_alliances, geometrie_alliances, distances_alliances
        from conversions import Conversions
        for cache in (routes_alliances,geometrie_alliances,distances_alliances,
                      Conversions.premiers_paiements,Conversions.temoin,Conversions.transitions_cache):
            cache.cache_clear()
        diagnostic={'detail_scores':True}
        debut=perf_counter()
        resultat=anticiper(deepcopy(position),notes,diagnostic=diagnostic,comparer_paiements=variantes)
        sorties[nom]={'temps_s':round(perf_counter()-debut,6),'limite':resultat['limite'],
                      'selection':resultat['selection'],'coups':resultat['coups'],'diagnostic':diagnostic}
    assert position==original
    h,d=({(c['groupe'],c['coup']):c for c in sorties[p]['coups']} for p in ('historique','variantes'))
    communs=[k for k in h.keys() & d.keys() if 'priorite' in h[k] and 'priorite' in d[k]]
    differences=[round(d[k]['priorite']-h[k]['priorite'],2) for k in communs]
    anomalies=[]
    for k in communs:
        delta=round(d[k]['priorite']-h[k]['priorite'],2)
        if abs(delta)>=5:
            anomalies.append(dict(groupe=k[0],coup=k[1],delta=delta,
                historique=h[k],variante=d[k]))
    return {'anomalies':anomalies,'historiques_notes':sum('priorite' in c for c in h.values()),
            'variantes_notees':sum('priorite' in c for c in d.values()),
            'nouveaux_plans':sum('priorite' in c and 'priorite' not in h.get(k,{}) for k,c in d.items()),
            'plans_historiques_perdus':sum('priorite' in c and 'priorite' not in d.get(k,{}) for k,c in h.items()),
            'comparables':len(communs),'ameliores':sum(v>0 for v in differences),
            'degrades':sum(v<0 for v in differences),'delta_max':max(differences,default=None),
            'delta_min':min(differences,default=None),
            'profils':{p:{k:v for k,v in r.items() if k!='coups'} for p,r in sorties.items()}}

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('position',type=Path)
    p.add_argument('--stress',action='store_true')
    a=p.parse_args()
    d=json.loads(a.position.read_text(encoding='utf-8'))
    for nom,position in scenarios(d) if a.stress else [('original',d)]:
        print(nom,json.dumps(mesurer(position),ensure_ascii=False),flush=True)
