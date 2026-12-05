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
from plans import jouer, simuler, composantes_politique, cle_cache_plan
from evaluation import composantes, Evaluation
from conversions import Reserve, Conversions
from factions import routes_alliances, geometrie_alliances, distances_alliances, voisinage_alliances
from actions import decision_strategique
from report import gain_bricolage_expirant

def mesurer(position, largeur=10, passages=False, candidat='dynamique', horizon_commun=False):
    if candidat not in ('dynamique','reconstruction'):
        raise ValueError('Politique candidate inconnue')
    politiques=('historique',candidat)
    position=lire_phase(position)
    pid=str(position['gamestate']['active_player'])
    if candidat=='reconstruction':
        # The candidate must only change the power component of an identical state.
        for manche in (1,3,6):
            d=deepcopy(position)
            d['board']['roundNum']=manche
            for j in d['players']:
                h=composantes(d,j)
                c=composantes_politique(d,j,candidat)
                assert h==composantes_politique(d,j,'historique')
                assert h.keys()==c.keys()
                assert all(h[k]==c[k] for k in h if k!='puissance')
                m=Evaluation.position(d,j)
                r=Reserve.joueur(d['players'][j])
                assert c['puissance']==m.cycle_reconstituable(r.bols,r.minerai)
                if manche==6:
                    assert c==h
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
    if candidat=='reconstruction':
        # Cover the mechanism being tested even if historical ranking rejects it.
        for famille in ('Artefact','Alliance'):
            cle=next((c for c in sorted(effets,key=priorite,reverse=True)
                      if c[0]==famille and effets[c]['cout'][5] and not effets[c]['passe']),None)
            if cle is not None and cle not in choix:
                choix.append(cle)
        for gain in ('minerai','credits'):
            cle=next((c for c in sorted(effets,key=priorite,reverse=True)
                      if c[0]=='Puissance' and effets[c]['gains'].get(gain,0)>0),None)
            if cle is not None and cle not in choix:
                choix.append(cle)
    if passages:
        choix.extend(c for c in sorted(effets,key=priorite,reverse=True) if effets[c]['passe'] and not protege)
    lignes=[]
    for index,(g,l) in enumerate(choix):
        e=effets[g,l]
        ligne={'groupe':g,'coup':l,'terminal':bool(e['passe'])}
        for politique in (politiques if index%2==0 else politiques[::-1]):
            # Independent cold routing/payment caches; alternate execution order.
            for cache in (routes_alliances,geometrie_alliances,distances_alliances,
                          voisinage_alliances,Conversions.premiers_paiements,
                          Conversions.temoin,Conversions.transitions_cache):
                cache.cache_clear()
            debut=perf_counter()
            # Fresh independent input for each policy, identical first payment.
            d=deepcopy(position)
            premier=jouer(d,g,e)
            if premier is not None and candidat=='reconstruction':
                assert cle_cache_plan(premier,False,False,False,(),politiques[0])!=cle_cache_plan(premier,False,False,False,(),politiques[1])
            plan=simuler(d,pid,premier,e['passe'],politique=politique,comparer_passage=horizon_commun and not e['passe']) if premier else {'raison':'Premier coup non simulable'}
            assert d==position, 'Position modifiée par la simulation'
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
        sous=[l for l in lignes if l['terminal']==terminal]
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
    if candidat=='reconstruction':
        for ligne in lignes:
            # Expose mixed horizons explicitly: a second action that is a
            # pass closes the current turn, not the next-round opening.
            for p in politiques:
                suite=ligne[p]['suite'] or ''
                ligne[p]['suite_est_passage']=suite.startswith('Passer ·')
        for nom,terminal in (('manche_courante',False),('passage',True)):
            sous=[l for l in communs if l['terminal']==terminal]
            par_horizon[nom]['suites_passage_differentes']=sum(
                l['historique']['suite_est_passage']!=l[candidat]['suite_est_passage'] for l in sous)
    if horizon_commun:
        # Both routes reach the same next-round action (or final scoring).
        # Keep the comparison explicit rather than using a mixed-horizon maximum.
        comparaison_passage={}
        for p in politiques:
            groupes={}
            for nom,terminal in (('immediat',True),('differe',False)):
                valides=[l for l in communs if l['terminal']==terminal]
                if valides:
                    meilleur=max(valides,key=lambda l:l[p]['plan'])
                    groupes[nom]=dict(coup=meilleur['coup'],score=meilleur[p]['plan'],
                                      suite=meilleur[p]['suite'])
            if len(groupes)==2:
                groupes['avantage_differe']=round(groupes['differe']['score']-groupes['immediat']['score'],2)
            comparaison_passage[p]=groupes
        if passages and not protege:
            assert all(len(comparaison_passage[p])==3 for p in politiques), 'Comparaison de passage incomplète à horizon commun'
    else:
        comparaison_passage=None
    if passages and not protege and not par_horizon['passage']['examines']:
        raise ValueError('Aucun passage examiné malgré le mode passages')
    return {'horizon_commun':horizon_commun,'comparaison_passage':comparaison_passage,'par_horizon':par_horizon,'premiers_coups':len(lignes),'comparables':len(communs),
            'suites_differentes':sum(l['historique']['suite']!=l[candidat]['suite'] for l in communs),
            'reponses_differentes':sum(l['historique']['reponses']!=l[candidat]['reponses'] for l in communs),
            'bilan':bilan,'lignes':lignes}

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('position',type=Path)
    p.add_argument('--largeur',type=int,default=10)
    p.add_argument('--detail-public',action='store_true')
    p.add_argument('--passages',action='store_true')
    p.add_argument('--horizon-commun',action='store_true',help='Comparer passage immédiat et action puis passage, jusqu’à la prochaine manche')
    p.add_argument('--candidat',choices=('dynamique','reconstruction'),default='dynamique')
    a=p.parse_args()
    resultat=mesurer(json.loads(a.position.read_text(encoding='utf-8')),a.largeur,a.passages,a.candidat,a.horizon_commun)
    if not a.detail_public:
        resultat.pop('lignes')
        for v in resultat['bilan'].values():
            v.pop('meilleur');v.pop('suite')
    print(json.dumps(resultat,ensure_ascii=False,allow_nan=False),flush=True)
