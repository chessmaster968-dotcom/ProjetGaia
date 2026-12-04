"""Compare two actual successor policies on identical first actions.
Bounded root sample, exhaustive successor reference within the engine model.
No claims of global game optimality; no private data required.
"""
import argparse
import json
from copy import deepcopy
from pathlib import Path
from time import perf_counter
from analyse import analyze
from bga import lire_phase
from notation import noter
from plans import jouer, simuler
from actions import decision_strategique
from report import gain_bricolage_expirant

def mesurer(position, largeur=10, passages=False, candidat='dynamique'):
    if candidat not in ('dynamique','reconstruction'):
        raise ValueError('Politique candidate inconnue')
    politiques=('historique',candidat)
    position=lire_phase(position)
    pid=str(position['gamestate']['active_player'])
    effets={}
    _,notes=noter(position,[],details=effets,rapide=True)
    def priorite(cle):
        g,l=cle
        n=notes.get(g,{}).get(l,{})
        return n.get('priorite',n.get('score',0))
    protege=bool(gain_bricolage_expirant(position,pid))
    choix=[]
    vus=set()
    for cle in sorted(effets,key=priorite,reverse=True):
        e=effets[cle]
        if e['passe']:
            continue  # ordinary two-action horizon; passage assessed separately
        signature=json.dumps(decision_strategique(*cle,e)['signature'],sort_keys=True)
        if signature not in vus:
            vus.add(signature)
            choix.append(cle)
        if len(choix)>=largeur:
            break
    # Ensure strategic families are exercised even when not in the top sample.
    for famille in ('Explorer','Académie','Bricolage','Laboratoire via Crépuscule','Puissance'):
        if not any(g==famille for g,l in choix):
            cle=next((c for c in sorted(effets,key=priorite,reverse=True) if c[0]==famille and not effets[c]['passe']),None)
            if cle: choix.append(cle)
    if passages:
        choix.extend(c for c in sorted(effets,key=priorite,reverse=True) if effets[c]['passe'] and not protege)
    lignes=[]
    for g,l in choix:
        e=effets[g,l]
        ligne={'groupe':g,'coup':l}
        for politique in politiques:
            debut=perf_counter()
            # Fresh independent input for each policy, identical first payment.
            d=deepcopy(position)
            premier=jouer(d,g,e)
            plan=simuler(d,pid,premier,e['passe'],politique=politique) if premier else {'raison':'Premier coup non simulable'}
            if 'plan' in plan:
                assert abs(plan['plan']-sum(plan['composantes'].values()))<=0.011
            ligne[politique]={'plan':plan.get('plan'),'suite':plan.get('suite'),
                'risque':plan.get('risque_suite',{}).get('penalite',0),
                'couverture':plan.get('couverture_suite'),
                'raison':plan.get('raison'),'temps_s':round(perf_counter()-debut,6),
                'reponses':[x.get('coup') for x in plan.get('reponses',[])]}
        lignes.append(ligne)
    communs=[l for l in lignes if all(l[p]['plan'] is not None for p in politiques)]
    if not communs:
        raise ValueError('Aucun plan comparable')
    bilan={}
    for p in politiques:
        meilleur=max(communs,key=lambda l:l[p]['plan'])
        bilan[p]={'meilleur':meilleur['groupe']+' · '+meilleur['coup'],
            'score':meilleur[p]['plan'],'suite':meilleur[p]['suite'],
            'temps_s':round(sum(l[p]['temps_s'] for l in lignes),6),
            'simulables':sum(l[p]['plan'] is not None for l in lignes)}
    # Ne pas comparer directement des horizons différents : isoler le passage.
    par_horizon={}
    for nom,terminal in (('manche_courante',False),('passage',True)):
        sous=[l for l in lignes if (l['groupe']=='Passer')==terminal]
        valides=[l for l in sous if all(l[p]['plan'] is not None for p in politiques)]
        par_horizon[nom]={'examines':len(sous),'comparables':len(valides),
            'non_comparables':len(sous)-len(valides),
            'scores_differents':sum(l['historique']['plan']!=l[candidat]['plan'] for l in valides),
            'suites_differentes':sum(l['historique']['suite']!=l[candidat]['suite'] for l in valides),
            'reponses_differentes':sum(l['historique']['reponses']!=l[candidat]['reponses'] for l in valides)}
        for p in politiques:
            par_horizon[nom][p]={'simulables':sum(l[p]['plan'] is not None for l in sous),
                'temps_s':round(sum(l[p]['temps_s'] for l in sous),6),
                'meilleur_score':max((l[p]['plan'] for l in valides),default=None)}
    if passages and not protege and not par_horizon['passage']['examines']:
        raise ValueError('Aucun passage examiné malgré le mode passages')
    return {'par_horizon':par_horizon,'premiers_coups':len(lignes),'comparables':len(communs),
            'suites_differentes':sum(l['historique']['suite']!=l[candidat]['suite'] for l in communs),
            'reponses_differentes':sum(l['historique']['reponses']!=l[candidat]['reponses'] for l in communs),
            'bilan':bilan,'lignes':lignes}

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('position',type=Path)
    p.add_argument('--largeur',type=int,default=10)
    p.add_argument('--detail-public',action='store_true')
    p.add_argument('--passages',action='store_true')
    p.add_argument('--candidat',choices=('dynamique','reconstruction'),default='dynamique')
    a=p.parse_args()
    resultat=mesurer(json.loads(a.position.read_text(encoding='utf-8')),a.largeur,a.passages,a.candidat)
    if not a.detail_public:
        resultat.pop('lignes')
        for v in resultat['bilan'].values():
            v.pop('meilleur');v.pop('suite')
    print(json.dumps(resultat,ensure_ascii=False,allow_nan=False),flush=True)
