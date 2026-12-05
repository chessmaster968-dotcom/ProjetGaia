"""Plans de deux actions personnelles, avec réponses adverses sur le plateau simulé."""
import json
from hashlib import sha256
from time import monotonic
from conversions import ECHEANCE_CALCUL, BudgetCalculAtteint, verifier_budget
from contextvars import ContextVar
from copy import deepcopy

CACHE_REPONSES=ContextVar('cache_reponses',default=None)
from actions import identifiant, bilan_joueur, ZERO, decision_strategique
from evaluation import Evaluation, composantes, evaluation, potentiel_flotte
from objectifs import objectifs_fin
from puissance import Bols
from analyse import analyze
from boosters import BOOST
from factions import tuiles_bricolage, choisir_bricolage
from notation import ordre_adverse, statut_adverse
from report import prochaine_manche, resoudre_gaia, gain_bricolage_expirant
from sequences import appliquer, diversifier, diversifier_plans

LARGEUR = 8


def activer(etat, joueur):
    return {**etat,'gamestate':{**etat['gamestate'],'active_player':joueur}}


def jouer(etat, groupe, effet, limite_placement=None, indice_paiement=None):
    verifier_budget()
    journal={}
    resultat=appliquer(etat,groupe,effet,limite_placement,journal,indice_paiement)
    if resultat is None:
        return None
    apres,chemin=resultat
    pid=str(etat['gamestate']['active_player'])
    return {**apres,'derniere_action':dict(id=identifiant(groupe,effet),joueur=pid,manche=etat['board']['roundNum'],action_commune=effet.get('action'),**journal,
            complements=list(chemin[len(journal['paiement']):]),conflits=effet['conflits'],
            avant=bilan_joueur(etat['players'][pid]),apres=bilan_joueur(apres['players'][pid]))}


def paiements(option):
    if option is None:
        return
    actif,groupe,effet=option
    premier=jouer(actif,groupe,effet)
    if premier:
        yield premier
        trace=premier['derniere_action']
        for i in range(trace['nombre_paiements']):
            if i!=trace['indice_paiement']:
                variante=jouer(actif,groupe,effet,indice_paiement=i)
                if variante is not None:
                    yield variante


def empreinte(etat):
    champs=('players','map','board','passOrder','income','playerorder','gamestate')
    return sha256(json.dumps([etat.get(k) for k in champs],sort_keys=True).encode()).hexdigest()


def cle_transition(etat, label):
    """Identité locale d'une transition, distincte de l'identifiant public du coup."""
    trace=etat['derniere_action']
    return (label, empreinte(etat), json.dumps(trace,sort_keys=True,ensure_ascii=False))


def cle_cache_plan(etat, terminal, passage, prolonger, cibles):
    # Le plan prolongé expose le paiement du premier coup : ne jamais réutiliser
    # un résultat avec un historique différent, même si le plateau est identique.
    historique=(json.dumps(etat['derniere_action'],sort_keys=True,ensure_ascii=False)
                if prolonger else None)
    return (empreinte(etat),terminal,passage,prolonger,cibles,historique)


def meilleure_action(etat,pid,filtre=None,alternatives=None,cibles=(),toutes=False,couverture=None):
    verifier_budget()
    cache=CACHE_REPONSES.get()
    if cache is None or filtre is not None or alternatives is not None or couverture is not None:
        return _meilleure_action(etat,pid,filtre,alternatives,cibles,toutes,couverture)
    # Inclure l'historique complet : aucune fusion de transitions distinctes.
    cle=(empreinte(etat),json.dumps(etat.get('derniere_action'),sort_keys=True),pid,tuple(cibles),toutes)
    if cle not in cache:
        resultat=_meilleure_action(etat,pid,filtre,alternatives,cibles,toutes,couverture)
        if len(cache)<512:
            cache[cle]=deepcopy(resultat)
        return resultat
    return deepcopy(cache[cle])


def _meilleure_action(etat,pid,filtre=None,alternatives=None,cibles=(),toutes=False,couverture=None):
    verifier_budget()
    p=etat['players'][pid]
    if (etat['board'].get('config',{}).get('lostFleet') and p['raceId']==15
            and not p.get('activeTinkerTokenId')):
        choix=[]
        for t in tuiles_bricolage(p,etat['board']):
            joueur=choisir_bricolage(p,etat['board'],t)
            variantes=[]
            option=meilleure_action({**etat,'players':{**etat['players'],pid:joueur}},pid,filtre,variantes,cibles,toutes,couverture)
            if option:
                for v,s,l in variantes:
                    action={**s['derniere_action'],'tuile_bricolage':t}
                    choix.append((v,{**s,'derniere_action':action},f'Tuile Bricolage {t} · '+l))
        if choix:
            if alternatives is not None:
                alternatives.extend(choix)
            return max(choix,key=lambda item:item[0])
        # Choix obligatoire avant le premier tour : état incomplet ou aucune
        # continuation compatible, pas de tour fictif sans tuile.
        return None
    actif=activer(etat,pid)
    effets={}
    analyze(actif,effets)
    if filtre:
        effets={cle:e for cle,e in effets.items() if filtre(e)}
    # Un gain gratuit et irrévocable doit être examiné avant de recommander le passage.
    protege=bool(gain_bricolage_expirant(actif,pid))
    brico=[(cle,e) for cle,e in effets.items() if cle[0]=='Bricolage' and e.get('gains') and not any(e['cout'])]
    protege=protege and bool(brico)
    potentiel_initial=potentiel_flotte(actif,pid)
    primes_exploration={}
    def estimation(item):
        e=item[1]
        v=e.get('vaisseau')
        if item[0][0]=='Explorer' and v and v not in primes_exploration:
            primes_exploration[v]=potentiel_flotte(actif,pid,explorer=v)-potentiel_initial
        cr,o,k,q,pw,jetons,_=e['cout']
        return (e['pv']+e['pv_fin']+e.get('correction_distance',0)+e['recherche']+(primes_exploration.get(v,0) if item[0][0]=='Explorer' else 0)
                -.3*cr-.75*o-.8*k-1.1*q-.22*pw-.25*jetons
                +sum(e['gains'].get(r,0)*v for r,v in [('minerai',.75),('credits',.3),('connaissance',.8),('qic',1.1)]))
    tries=sorted(effets.items(),key=estimation,reverse=True)
    choix=diversifier_plans(((g,l,e) for (g,l),e in tries),LARGEUR)
    # Tous les boosters restent en concurrence, même quand les actions se ressemblent.
    essais={(g,l):e for g,l,e in choix}
    essais.update((cle,e) for cle,e in tries if e['passe'])
    essais.update(brico)
    if cibles:
        contestes=((g,l,e) for (g,l),e in tries if any(c in cibles for c in e['conflits']))
        essais.update(((g,l),e) for g,l,e in diversifier(contestes,3))
    if toutes:
        # Conserver la priorité du mode rapide en cas d’égalité.
        essais.update(tries)
    if couverture is not None:
        couverture['generees']+=len(effets)
        couverture['essayees']+=len(essais)
    meilleur=None
    for (g,l),e in essais.items():
        suivant=jouer(actif,g,e,LARGEUR)
        if suivant is None:
            continue
        if couverture is not None:
            couverture['simulees']+=1
        score=evaluation(suivant,pid)
        if alternatives is not None:
            alternatives.append((score,suivant,g+' · '+l))
        # Le passage reste légal mais ne peut être retenu à la place du gain gratuit.
        if protege and e['passe']:
            continue
        if meilleur is None or score>meilleur[0]:
            meilleur=(score,suivant,g+' · '+l)
    return meilleur


def nouvelle_manche(etat,ordre):
    if not ordre or etat['board']['roundNum']>=6:
        return None
    joueurs=dict(etat['players'])
    for j in ordre:
        p=joueurs[j]
        if not (etat.get('income') or {}).get(j) or p['boosterId'] not in BOOST:
            return None
        debut=prochaine_manche(etat,j,p['boosterId'],ZERO,differer_gaia=True)
        joueurs[j]=debut['players'][j]
    debut={**debut,'players':joueurs,'passOrder':[],'playerorder':ordre,
            'gamestate':{**debut['gamestate'],'name':'statePlayerTurn','active_player':ordre[0]}}
    for j in ordre:
        debut=resoudre_gaia(debut,j)
    return debut


def simuler(position,pid,premier,terminal,filtre_suite=None, variante=None, comparer_passage=False, prolonger=False, reperer_suite=False, cibles_suite=(), toutes_suites=False):
    etats_reponses=[]
    etat=premier
    reponses=[]
    autres=[j for j,_ in ordre_adverse(activer(position,pid))]
    def repondre(j):
        nonlocal etat
        etats_reponses.append((j,etat))
        if variante is not None and len(reponses)==variante['index']:
            choix=[]
            cibles=variante['cibles']
            if variante.get('forcee'):
                action=meilleure_action(etat,j,filtre=lambda e:any(k in cibles for k in e['conflits']),toutes=True)
                if action is None:
                    return False
                variante.update(joueur=j,coup=action[2])
            else:
                action=meilleure_action(etat,j,alternatives=choix,cibles=cibles)
            if action and not variante.get('forcee'):
                candidats=[c for c in choix if cle_transition(c[1],c[2])!=cle_transition(action[1],action[2])
                           and action[0]-c[0]<=1]
                if not candidats:
                    return False
                def priorite(c):
                    conflits=c[1]['derniere_action']['conflits']
                    return any(k in cibles for k in conflits),c[0]
                action=max(candidats,key=priorite)
                variante.update(joueur=j,coup=action[2])
        else:
            action=meilleure_action(etat,j)
        if action is None:
            return False
        _,etat,label=action
        reponses.append({'joueur':etat['players'][j].get('name') or j,'coup':label,
                         'manche':etat['board']['roundNum'],'transition':etat.get('derniere_action')})
        return True
    # Après un passage, les autres peuvent encore agir plusieurs fois.
    for _ in range(32):
        actifs=[j for j in autres if statut_adverse(etat['players'][j])=='peut jouer']
        if not actifs:
            break
        for j in actifs:
            if not repondre(j):
                return {'raison':'Réponse adverse non simulable'}
        if not terminal:
            break
    else:
        if any(statut_adverse(etat['players'][j])=='peut jouer' for j in autres):
            return {'raison':'Fin de manche non atteinte dans la recherche'}
    if reperer_suite:
        suite=meilleure_action(etat,pid,filtre=lambda e:not e['passe'])
        return {'cible':suite[1]['derniere_action']['id']} if suite else {}
    depart=composantes(position,pid)
    def bilan(fin,label,arrivee=None):
        trace=fin.get('derniere_action') or {}
        action=trace.get('action_commune')
        manche_suite=fin['board']['roundNum']
        # Vérifier le calendrier indépendamment de la notation économique.
        if (label!='Fin de partie' and action and manche_suite==position['board']['roundNum']
                and position['board']['usedActions'][action]):
            return {'raison':'Suite illégale : action commune déjà utilisée dans la manche'}
        if arrivee is None:
            arrivee=composantes(fin,pid)
        delta={k:arrivee[k]-v for k,v in depart.items()}
        return dict(plan=round(sum(delta.values()),2),composantes=delta,suite=label,
                    transition_suite=None if label=='Fin de partie' else fin.get('derniere_action'),
                    fin=bilan_joueur(fin['players'][pid]),empreinte_finale=empreinte(fin),reponses=reponses)

    if terminal:
        if etat['board']['roundNum']==6:
            objectifs=objectifs_fin(etat)
            final=composantes(etat,pid,objectifs_arretes=objectifs)
            resultat=bilan(etat,'Fin de partie',final)
            decompte={k:int(final[k]) for k in ('pv','recherche','objectifs','ressources')}
            decompte['detail_objectifs']=[]
            for obj in objectifs:
                valeur=obj['compteurs'][pid]
                valeurs=list(obj['compteurs'].values())
                decompte['detail_objectifs'].append(dict(
                    objectif=obj['objectif'], compteur=valeur, pv=obj['pv'][pid],
                    neutre=obj['compteurs'].get('neutre'),
                    rang=1+sum(v>valeur for v in valeurs), ex_aequo=valeurs.count(valeur)>1))
            resultat['decompte_final']=decompte
            return resultat
        ordre=list(dict.fromkeys(str(j) for j in etat['passOrder']))
        presents={j for j,p in etat['players'].items() if statut_adverse(p)!='hors jeu'}
        if set(ordre)!=presents:
            return {'raison':'Ordre de passage incomplet'}
        ouverture=nouvelle_manche(etat,ordre)
        if ouverture is None:
            return {'raison':'Revenu ou booster de la prochaine manche inconnu'}
        # Neutraliser la perception commune hors booster et le changement de manche.
        reference=prochaine_manche(etat,pid,0,ZERO)
        neutre=composantes(reference,pid)
        cloture=composantes(etat,pid)
        # Le revenu du booster est perçu dans l'ouverture réelle uniquement.
        cloture['booster']=0
        for k in depart:
            depart[k]+=neutre[k]-cloture[k]
        etat=ouverture
        for j in ordre[:ordre.index(pid)]:
            if not repondre(j):
                return {'raison':'Ouverture adverse non simulable'}
    if comparer_passage and not terminal:
        # Même échéance que le passage immédiat, avec le booster encore disponible.
        actif=activer(etat,pid)
        effets={}
        analyze(actif,effets,passage_seul=not prolonger)
        avant_passage=composantes(actif,pid)
        meilleur=None
        for (g,label),e in effets.items():
            if not e['passe']:
                continue
            cloture=jouer(actif,g,e,LARGEUR)
            if cloture is None:
                continue
            suite=simuler(actif,pid,cloture,True,toutes_suites=toutes_suites)
            if 'plan' not in suite:
                continue
            delta={k:v+avant_passage[k]-depart[k] for k,v in suite['composantes'].items()}
            score=round(sum(delta.values()),2)
            if meilleur is None or score>meilleur['plan']:
                meilleur=dict(suite,plan=score,composantes=delta,reponses=reponses+suite['reponses'],
                              passage_intermediaire=dict(coup=label,index=len(reponses),
                                                         transition=cloture['derniere_action']))
        if prolonger:
            # Comparer la meilleure suite immédiate et les dépenses de puissance accessibles.
            choix=[]
            for (g,label),e in effets.items():
                if g=='Puissance' or identifiant(g,e) in cibles_suite:
                    fin=jouer(actif,g,e,LARGEUR)
                    if fin:
                        choix.append((fin,g+' · '+label))
            vus=set()
            essais=[]
            for fin,label in choix:
                trace=fin['derniere_action']
                cle=cle_transition(fin,label)
                if cle in vus:
                    continue
                vus.add(cle)
                branche=simuler(actif,pid,fin,False,comparer_passage=True,toutes_suites=toutes_suites)
                if 'plan' not in branche:
                    continue
                delta={k:v+avant_passage[k]-depart[k] for k,v in branche['composantes'].items()}
                score=round(sum(delta.values()),2)
                essais.append(dict(id=trace['id'],coup=label,plan=score,paiement=premier['derniere_action']['paiement'],
                                   signature_suite=sha256(json.dumps(cle,ensure_ascii=False).encode()).hexdigest()))
                if meilleur is None or score>meilleur['plan']:
                    passage=dict(branche['passage_intermediaire'])
                    passage['index']+=len(reponses)
                    meilleur=dict(branche,plan=score,composantes=delta,reponses=reponses+branche['reponses'],
                                  passage_intermediaire=passage,
                                  action_intermediaire=dict(coup=label,index=len(reponses),transition=trace))
            if meilleur is not None:
                meilleur['suites_comparees']=essais
        return meilleur or {'raison':'Passage différé non simulable'}
    couverture=dict(generees=0,essayees=0,simulees=0)
    suite=meilleure_action(etat,pid,filtre=filtre_suite,toutes=toutes_suites,couverture=couverture)
    if suite is None:
        return {'raison':'Deuxième action non simulable'}
    _,fin,label=suite
    resultat=dict(bilan(fin,label),couverture_suite=couverture)
    # Contrôle obligatoire sur chaque plan à deux coups, avant publication.
    # Les branches forcées ne se réexplorent pas elles-mêmes.
    cibles=tuple(k for k in (fin.get('derniere_action') or {}).get('conflits',())
                 if k[0] in ('action','artefact','planète','technologie avancée','niveau 5'))
    if variante is None and cibles and 'plan' in resultat:
        risques=[]
        for i,(j,avant) in enumerate(etats_reponses):
            if avant['board']['roundNum']!=fin['board']['roundNum']:
                continue
            # Génération légère : vérifier accès réel, paiement et cible à cet instant.
            menaces={}
            analyze(activer(avant,j),menaces,ignorer_alliances=True)
            if not any(any(k in cibles for k in e['conflits']) for e in menaces.values()):
                continue
            scenario={'index':i,'cibles':cibles,'forcee':True}
            autre=simuler(position,pid,premier,terminal,filtre_suite=filtre_suite,
                          variante=scenario,toutes_suites=toutes_suites)
            if 'plan' in autre and 'joueur' in scenario:
                risques.append(dict(plan=autre['plan'],suite=autre['suite'],
                    coup=scenario['coup'],joueur=avant['players'][j].get('name') or j))
        if risques:
            pire=min(risques,key=lambda r:r['plan'])
            brut=resultat['plan']
            perte=max(0.,brut-pire['plan'])
            penalite=round(.5*perte,2)
            resultat.update(plan=round(brut-penalite,2),plan_sans_risque=brut,
                risque_suite=dict(pire,perte=round(perte,2),penalite=penalite,scenarios=len(risques)))
            resultat['composantes']['risque_adverse']=-penalite
    return resultat


def comparer_report(position,pid,effets,lignes,toutes_suites=False):
    board=position['board']
    manche=board['roundNum']
    if manche>=6:
        return
    classes=sorted((l for l in lignes if 'plan' in l),key=lambda l:-l['plan'])
    def effet(l):
        return effets[l['groupe'],l['coup']]
    alliance=next((l for l in classes if effet(l)['alliance'] and effet(l)['cout'][5]),None)
    preparation=next((l for l in classes if effet(l)['cout'][4] and not effet(l)['alliance']),None)
    if not alliance or not preparation:
        return
    sites=effet(alliance)['lieux']-set(effet(alliance)['satellites'])
    def meme_alliance(e):
        return e['alliance'] and e['lieux']-set(e['satellites'])==sites
    resultats=[]
    for ligne,filtre in ((alliance,None),(preparation,meme_alliance)):
        etat=jouer(activer(position,pid),ligne['groupe'],effet(ligne),indice_paiement=ligne['transition']['indice_paiement'])
        for j,p in ordre_adverse(activer(position,pid)):
            if statut_adverse(p)=='peut jouer':
                choix=meilleure_action(etat,j)
                if choix is None:
                    return
                etat=choix[1]
        etat=activer(etat,pid)
        actions={}
        analyze(etat,actions,passage_seul=True)
        variantes=[]
        for (g,l),e in actions.items():
            if not e['passe']:
                continue
            passe=jouer(etat,g,e)
            if passe:
                plan=simuler(etat,pid,passe,True,filtre,toutes_suites=toutes_suites)
                if 'plan' in plan:
                    score=plan['plan']+evaluation(etat,pid)-evaluation(position,pid)
                    variantes.append(dict(score=round(score,2),booster=e['booster_suivant'],suite=plan['suite']))
        if not variantes:
            return
        resultats.append(max(variantes,key=lambda v:v['score']))
    bilan=dict(maintenant=resultats[0],report=resultats[1],preparation=preparation['coup'])
    for ligne in (alliance,preparation):
        ligne['comparaison_report']=bilan


def plans_complets(position,notes,signaler=None,effets=None,toutes_suites=False,budget_secondes=None):
    jeton=CACHE_REPONSES.set({})
    try:
        return _plans_complets(position,notes,signaler,effets,toutes_suites,budget_secondes)
    finally:
        CACHE_REPONSES.reset(jeton)


def _plans_complets(position,notes,signaler=None,effets=None,toutes_suites=False,budget_secondes=None):
    debut=monotonic()
    borne=budget_secondes is not None
    def expire():
        return borne and monotonic()-debut>=budget_secondes
    def sous_budget(fonction,*args,**kwargs):
        # Le budget est transmis aux recherches internes, sans modifier
        # leur résultat ni mettre en cache une recherche interrompue.
        if not borne:
            return fonction(*args,**kwargs)
        jeton=ECHEANCE_CALCUL.set(debut+budget_secondes)
        try:
            verifier_budget()
            resultat=fonction(*args,**kwargs)
            verifier_budget()
            return resultat
        finally:
            ECHEANCE_CALCUL.reset(jeton)
    pid=str(position['gamestate']['active_player'])
    if effets is None:
        effets={}
        try:
            sous_budget(analyze,position,effets)
        except BudgetCalculAtteint:
            return []
    def priorite(cle):
        g,l=cle
        n=notes.get(g,{}).get(l,{})
        return n.get('priorite',n.get('score',0))
    cache={}
    def comparer_paiements(g,e,passage=False,prolonger=False):
        convenu=jouer(position,g,e)
        if convenu is None:
            return None,{'raison':'Premier coup non simulable'}
        t=convenu['derniere_action']
        indices=[t['indice_paiement']]
        if not e['passe']:
            indices.extend(i for i in range(t['nombre_paiements']) if i!=t['indice_paiement'])
        meilleur=None
        essais=[]
        etats=[convenu]
        etats.extend(jouer(position,g,e,indice_paiement=i) for i in indices[1:])
        etats=[s for s in etats if s is not None]
        cibles=()
        if prolonger:
            reperes=set()
            for s in etats:
                cible=simuler(position,pid,s,False,reperer_suite=True).get('cible')
                if cible:
                    reperes.add(cible)
            cibles=tuple(sorted(reperes))
        for apres in etats:
            if expire():
                break
            cle=cle_cache_plan(apres,e['passe'],passage,prolonger,cibles)
            if cle not in cache:
                cache[cle]=simuler(position,pid,apres,e['passe'],comparer_passage=passage,prolonger=prolonger,cibles_suite=cibles,toutes_suites=toutes_suites)
            plan=cache[cle]
            essais.extend(plan.get('suites_comparees',[]))
            valeur=(plan.get('plan',float('-inf')),-len(apres['derniere_action']['paiement']))
            if meilleur is None or valeur>meilleure_valeur:
                meilleur=apres,plan
                meilleure_valeur=valeur
        if meilleur is None:
            return convenu,{'raison':'Budget de calcul atteint'}
        apres,plan=meilleur
        if essais:
            # Une ligne par transition distincte, avec son meilleur premier paiement.
            par_coup={}
            for essai in essais:
                cle=essai['signature_suite']
                ancien=par_coup.get(cle)
                if ancien is None or (essai['plan'],-len(essai['paiement']))>(ancien['plan'],-len(ancien['paiement'])):
                    par_coup[cle]=essai
            plan=dict(plan,suites_comparees=list(par_coup.values()),cibles_suite=cibles)
        return apres,plan

    lignes=[]
    selection=sorted(effets,key=priorite,reverse=True)
    protege=bool(gain_bricolage_expirant(position,pid))
    brico=next((cle for cle in selection if cle[0]=='Bricolage' and effets[cle].get('gains') and not any(effets[cle]['cout'])),None)
    protege=protege and brico is not None
    if protege:
        selection.remove(brico)
        selection.insert(0,brico)
    if borne and not toutes_suites:
        signatures=set()
        distincts=[]
        for g,l in selection:
            cle=json.dumps(decision_strategique(g,l,effets[g,l])['signature'],sort_keys=True)
            if cle in signatures:
                continue
            signatures.add(cle)
            distincts.append((g,l))
            if len(distincts)==10:
                break
        # Si une académie est retenue, comparer aussi l'autre côté sur
        # le même laboratoire, lorsqu'il est légal. Réserver une des dix places.
        premiere=next((cle for cle in distincts if cle[0]=='Académie'
                       and effets[cle].get('construction')),None)
        if premiere:
            site,cote=effets[premiere]['construction']
            autre=next((cle for cle in selection if cle[0]=='Académie'
                        and effets[cle].get('construction')==(site,15-cote)),None)
            if autre is not None and not any(effets[cle].get('construction')==(site,15-cote)
                                            for cle in distincts if cle[0]=='Académie'):
                if len(distincts)==10:
                    # Préserver le meilleur coup, y compris si c'est l'académie retenue.
                    retrait=next(i for i in range(len(distincts)-1,0,-1)
                                 if distincts[i]!=premiere)
                    distincts.pop(retrait)
                distincts.insert(distincts.index(premiere)+1,autre)
        exploration=next((cle for cle in selection if cle[0]=='Explorer'),None)
        if exploration and not any(cle[0]=='Explorer' for cle in distincts):
            if len(distincts)==10:
                # Garder le premier choix et les deux côtés d'académie réservés.
                retrait=next((i for i in range(len(distincts)-1,0,-1) if distincts[i][0] not in ('Académie','Bricolage')),None)
                if retrait is not None: distincts.pop(retrait)
            if len(distincts)<10: distincts.insert(min(2,len(distincts)),exploration)
        selection=distincts
    total=len(selection)
    for g,l in selection:
        if expire():
            break
        e=effets[g,l]
        try:
            apres,plan=sous_budget(comparer_paiements,g,e)
        except BudgetCalculAtteint:
            break
        ligne=dict(groupe=g,coup=l,id=identifiant(g,e),transition=apres.get('derniere_action') if apres else None,**plan)
        if protege and e['passe']:
            ligne['passage_deconseille']=True
        lignes.append(ligne)
        if signaler:
            signaler(ligne,len(lignes),total)
    meilleure_note=max((l['plan'] for l in lignes if 'plan' in l and not l.get('passage_deconseille')),default=None)
    comparer_passage=any(l.get('plan')==meilleure_note and 'plan' in l and effets[l['groupe'],l['coup']]['passe']
                         for l in lignes)
    if comparer_passage and not expire():
        cache.clear()
        # Ne publier les nouveaux horizons qu'en bloc : un horizon
        # partiellement recalculé ne doit pas fausser le classement.
        provisoires=[dict(ligne) for ligne in lignes]
        try:
            for ligne in provisoires:
                if expire():
                    raise BudgetCalculAtteint()
                if 'plan' not in ligne:
                    continue
                ligne['horizon_passage']=True
                g=ligne['groupe']
                e=effets[g,ligne['coup']]
                if e['passe']:
                    continue
                apres,suite=sous_budget(comparer_paiements,g,e,passage=True)
                ligne['transition']=apres['derniere_action'] if apres else None
                if 'plan' not in suite:
                    ligne.pop('plan',None)
                ligne.update(suite)
        except BudgetCalculAtteint:
            comparer_passage=False
            for ligne in lignes:
                ligne['comparaison_passage_interrompue']=True
        else:
            lignes=provisoires
            if signaler:
                for ligne in lignes:
                    signaler(ligne,len(lignes),total)
            # Une tête de série par famille pour le tour supplémentaire.
            familles=set()
            for ligne in sorted(lignes,key=lambda r:-r.get('plan',float('-inf'))):
                g=ligne['groupe']
                if 'plan' not in ligne or g in familles or g=='Passer':
                    continue
                if expire() or len(familles)>=(2 if borne else 6):
                    break
                familles.add(g)
                e=effets[g,ligne['coup']]
                try:
                    apres,suite=sous_budget(comparer_paiements,g,e,passage=True,prolonger=True)
                except BudgetCalculAtteint:
                    break
                if apres is not None and 'plan' in suite:
                    ligne.update(suite,transition=apres['derniere_action'],prolonge=True)
                    if signaler:
                        signaler(ligne,len(lignes),total)
    elif comparer_passage:
        comparer_passage=False
        for ligne in lignes:
            ligne['comparaison_passage_interrompue']=True
    for ligne in lignes:
        if expire():
            break
        e=effets[ligne['groupe'],ligne['coup']]
        if ligne['transition'] and e['alliance'] and e['cout'][5]:
            try:
                apres=sous_budget(jouer,position,ligne['groupe'],e,indice_paiement=ligne['transition']['indice_paiement'])
            except BudgetCalculAtteint:
                break
            if apres is None:
                continue
            b=Bols.joueur(apres['players'][pid])
            modele=Evaluation.position(apres,pid)
            ligne['puissance_alliance']=dict(bols=[b.i,b.ii,b.iii],acces=modele.acces_puissance(b))
    if not expire():
        try:
            sous_budget(comparer_report,position,pid,effets,lignes,toutes_suites)
        except BudgetCalculAtteint:
            pass
    classes=sorted((r for r in lignes if 'plan' in r),key=lambda r:-r['plan'])
    explores=set()
    for r in classes:
        if expire():
            break
        if len(explores)>=3 or classes[0]['plan']-r['plan']>2:
            break
        if r['groupe'] in explores:
            continue
        explores.add(r['groupe'])
        effet=effets[r['groupe'],r['coup']]
        try:
            apres=sous_budget(jouer,activer(position,pid),r['groupe'],effet,indice_paiement=r['transition']['indice_paiement'])
        except BudgetCalculAtteint:
            break
        if apres is None:
            continue
        variantes=[]
        passage=r.get('passage_intermediaire')
        avant_suite=passage['index'] if passage else len(r['reponses'])
        for i in range(min(avant_suite,len(position['players'])-1)):
            variante={'index':i,'cibles':(r['transition_suite'] or {}).get('conflits',())}
            try:
                autre=sous_budget(simuler,position,pid,apres,effet['passe'],variante=variante,comparer_passage=comparer_passage,prolonger=r.get('prolonge',False),cibles_suite=r.get('cibles_suite',()),toutes_suites=toutes_suites)
            except BudgetCalculAtteint:
                break
            if 'plan' in autre and 'joueur' in variante:
                variantes.append(dict(plan=autre['plan'],suite=autre['suite'],coup=variante['coup'],
                                      joueur=position['players'][variante['joueur']].get('name') or variante['joueur']))
        r['reponses_alternatives']=len(variantes)
        if variantes:
            pire=min(variantes,key=lambda v:v['plan'])
            if pire['plan']!=r['plan'] or pire['suite']!=r['suite']:
                r['alternative']=pire
    if expire():
        for ligne in lignes:
            ligne['budget_atteint']=True
    if signaler and lignes:
        for ligne in lignes[:-1]:
            if comparer_passage or 'puissance_alliance' in ligne or 'comparaison_report' in ligne or 'reponses_alternatives' in ligne or ligne.get('budget_atteint'):
                signaler(ligne,len(lignes),total)
        signaler(lignes[-1],len(lignes),total)
    return lignes
