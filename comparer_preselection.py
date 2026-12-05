"""Compare prescreening policies against exhaustive one-action state evaluation.
No private exports are required; optional local positions are accepted.
"""
import argparse
import json
from pathlib import Path
from time import perf_counter
from analyse import analyze
from bga import lire_phase
from conversions import Reserve
from evaluation import Evaluation, evaluation, estimation_coup, estimation_coup_dynamique, potentiel_flotte
from plans import jouer, LARGEUR
from report import gain_bricolage_expirant
from sequences import diversifier_plans

def mesurer(position):
    position=lire_phase(position)
    pid=str(position['gamestate']['active_player'])
    effets={}
    analyze(position,effets)
    modele=Evaluation.position(position,pid)
    reserve=Reserve.joueur(position['players'][pid])
    base_flotte=potentiel_flotte(position,pid)
    primes={}
    def prime(cle,e):
        if cle[0]!='Explorer' or not e.get('vaisseau'):
            return 0
        v=e['vaisseau']
        if v not in primes:
            primes[v]=potentiel_flotte(position,pid,explorer=v)-base_flotte
        return primes[v]
    brico={cle for cle,e in effets.items() if cle[0]=='Bricolage' and e.get('gains') and not any(e['cout'])}
    protege=bool(brico and gain_bricolage_expirant(position,pid))
    def admissible(cle):
        return not (protege and effets[cle]['passe'])
    def selection(tries,largeur):
        # Same diversification and mandatory inclusions as meilleure_action.
        choix=diversifier_plans(((g,l,e) for (g,l),e in tries),largeur)
        return {(g,l) for g,l,e in choix}|{cle for cle,e in tries if e['passe']}|brico
    tris={}
    temps={}
    for nom,fonction in (
        ('historique',lambda cle,e:estimation_coup(e,prime(cle,e))),
        ('dynamique',lambda cle,e:estimation_coup_dynamique(position,pid,cle[0],e,modele,reserve,prime(cle,e)))):
        debut=perf_counter()
        tris[nom]=sorted(effets.items(),key=lambda item:fonction(*item),reverse=True)
        temps[nom]=perf_counter()-debut
    # Fusion des rangs (et non des scores, dont les échelles diffèrent).
    debut=perf_counter()
    rangs={nom:{cle:i for i,(cle,_) in enumerate(tri)} for nom,tri in tris.items()}
    tris['hybride']=sorted(effets.items(),key=lambda item:(
        rangs['historique'][item[0]]+rangs['dynamique'][item[0]],
        min(rangs['historique'][item[0]],rangs['dynamique'][item[0]])))
    temps['hybride']=temps['historique']+temps['dynamique']+perf_counter()-debut
    debut=perf_counter()
    oracle={}
    for cle,e in effets.items():
        if not admissible(cle):
            continue
        fin=jouer(position,cle[0],e,LARGEUR)
        if fin is not None:
            oracle[cle]=evaluation(fin,pid)
    if not oracle:
        raise ValueError('Aucun coup simulable')
    duree_oracle=perf_counter()-debut
    meilleur=max(oracle.values())
    top=sorted(oracle,key=oracle.get,reverse=True)[:10]
    resultats={}
    for largeur in (LARGEUR,10):
        for nom,tries in tris.items():
            retenus=selection(tries,largeur)
            scores=[oracle[c] for c in retenus if c in oracle]
            resultats[f'{nom}-{largeur}']={
                'retenus':len(retenus),'simulables':len(scores),
                'meilleur_present':bool(scores and max(scores)>=meilleur-1e-10),
                'regret':round(meilleur-max(scores),6) if scores else None,
                'rappel_top10':len(set(top)&retenus)/len(top),
                'temps_tri_s':round(temps[nom],6)}
    return dict(coups=len(effets),simulables=len(oracle),temps_oracle_s=round(duree_oracle,6),profils=resultats)

def scenarios(position):
    """Stress tests de notation, non assimilés à des positions BGA observées."""
    from copy import deepcopy
    pid=str(position['gamestate']['active_player'])
    yield 'original',position
    for nom,modifications in (
        ('minerai_rare',{'ore':1}),
        ('credits_rares',{'gold':2}),
        ('science_rare',{'knowledge':1}),
        ('qic_rare',{'qic':0}),
        ('ressources_abondantes',{'gold':20,'ore':10,'knowledge':10,'qic':5}),
    ):
        d=deepcopy(position)
        d['players'][pid].update(modifications)
        yield nom,d


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('positions',nargs='*',type=Path)
    p.add_argument('--stress',action='store_true')
    args=p.parse_args()
    for path in args.positions or [Path('coup61.json'),Path('positions_temoin/briconautes_116.json')]:
        position=json.loads(path.read_text(encoding='utf-8'))
        cas=scenarios(position) if args.stress else [('original',position)]
        for nom,etat in cas:
            print(path.name,nom,json.dumps(mesurer(etat),ensure_ascii=False),flush=True)
