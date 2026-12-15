"""Plans de deux actions personnelles, avec réponses adverses sur le plateau simulé."""
import json
from hashlib import sha256
from time import monotonic
from actions import identifiant, bilan_joueur, ZERO, decision_strategique
from evaluation import Evaluation, composantes, evaluation, potentiel_flotte, estimation_coup, estimation_coup_dynamique, delta_composantes, penalite_risque_suite, prolonger_composantes
from conversions import Reserve
from objectifs import objectifs_fin
from puissance import Bols
from analyse import analyze
from boosters import BOOST
from factions import tuiles_bricolage, choisir_bricolage
from notation import ordre_adverse, statut_adverse
from report import prochaine_manche, resoudre_gaia, gain_bricolage_expirant
from sequences import appliquer, diversifier, diversifier_plans, reutiliser_offres_composites

LARGEUR = 8
TOUR_DECISIONS = 10
PAIEMENTS_PRIORITAIRES = 3


class BudgetPlansAtteint(Exception):
    """Interruption coopérative d'une simulation en cours."""


def composantes_politique(etat,pid,politique='historique',objectifs_arretes=None):
    """Profil expérimental distinct de la présélection dynamique."""
    base=composantes(etat,pid) if objectifs_arretes is None else composantes(etat,pid,objectifs_arretes=objectifs_arretes)
    if politique=='reconstruction':
        modele=Evaluation.position(etat,pid)
        reserve=Reserve.joueur(etat['players'][pid])
        base['puissance']=modele.cycle_reconstituable(reserve.bols,reserve.minerai)
    return base


def evaluation_politique(etat,pid,politique='historique'):
    if politique!='reconstruction':
        return evaluation(etat,pid)
    return sum(composantes_politique(etat,pid,politique).values())


def activer(etat, joueur):
    return {**etat,'gamestate':{**etat['gamestate'],'active_player':joueur}}


def jouer(etat, groupe, effet, limite_placement=None, indice_paiement=None):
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


def cle_cache_plan(etat, terminal, passage, prolonger, cibles, politique='historique'):
    # Le plan prolongé expose le paiement du premier coup : ne jamais réutiliser
    # un résultat avec un historique différent, même si le plateau est identique.
    historique=(json.dumps(etat['derniere_action'],sort_keys=True,ensure_ascii=False)
                if prolonger else None)
    return (empreinte(etat),terminal,passage,prolonger,cibles,historique,politique)


def meilleure_action(etat,pid,filtre=None,alternatives=None,cibles=(),toutes=False,couverture=None,politique='historique',interrompre=None):
    if interrompre:
        interrompre()
    if politique not in ('historique','dynamique','reconstruction'):
        raise ValueError('Politique de présélection inconnue')
    p=etat['players'][pid]
    if (etat['board'].get('config',{}).get('lostFleet') and p['raceId']==15
            and not p.get('activeTinkerTokenId')):
        choix=[]
        for t in tuiles_bricolage(p,etat['board']):
            joueur=choisir_bricolage(p,etat['board'],t)
            variantes=[]
            option=meilleure_action({**etat,'players':{**etat['players'],pid:joueur}},pid,filtre,variantes,cibles,toutes,couverture,politique,interrompre)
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
    if interrompre:
        interrompre()
    if filtre:
        effets={cle:e for cle,e in effets.items() if filtre(e)}
    # Un gain gratuit et irrévocable doit être examiné avant de recommander le passage.
    protege=bool(gain_bricolage_expirant(actif,pid))
    brico=[(cle,e) for cle,e in effets.items() if cle[0]=='Bricolage' and e.get('gains') and not any(e['cout'])]
    protege=protege and bool(brico)
    potentiel_initial=potentiel_flotte(actif,pid)
    primes_exploration={}
    modele=Evaluation.position(actif,pid) if politique=='dynamique' else None
    reserve=Reserve.joueur(p) if politique=='dynamique' else None
    def estimation(item):
        e=item[1]
        v=e.get('vaisseau')
        if item[0][0]=='Explorer' and v and v not in primes_exploration:
            primes_exploration[v]=potentiel_flotte(actif,pid,explorer=v)-potentiel_initial
        prime=primes_exploration.get(v,0) if item[0][0]=='Explorer' else 0
        if politique=='dynamique':
            return estimation_coup_dynamique(actif,pid,item[0][0],e,modele,reserve,prime)
        return estimation_coup(e,prime)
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
    with reutiliser_offres_composites(actif):
        for (g,l),e in essais.items():
            if interrompre:
                interrompre()
            suivant=jouer(actif,g,e,LARGEUR)
            if suivant is None:
                continue
            if couverture is not None:
                couverture['simulees']+=1
            score=evaluation_politique(suivant,pid,politique)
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


def tester_risques_suite(etats_reponses, fin, simuler_variante, interrompre):
    """Rejouer les prises adverses possibles sur la cible de la suite."""
    cibles=tuple(k for k in (fin.get('derniere_action') or {}).get('conflits',())
                 if k[0] in ('action','artefact','planète','technologie avancée','niveau 5'))
    risques=[]
    if not cibles:
        return risques
    for i,(j,avant) in enumerate(etats_reponses):
        if avant['board']['roundNum']!=fin['board']['roundNum']:
            continue
        if interrompre:
            interrompre()
        menaces={}
        analyze(activer(avant,j),menaces,ignorer_alliances=True)
        if not any(any(k in cibles for k in e['conflits']) for e in menaces.values()):
            continue
        scenario={'index':i,'cibles':cibles,'forcee':True}
        autre=simuler_variante(scenario)
        if 'plan' in autre and 'joueur' in scenario:
            risques.append(dict(plan=autre['plan'],suite=autre['suite'],
                coup=scenario['coup'],joueur=avant['players'][j].get('name') or j))
    return risques


def simuler(position,pid,premier,terminal,filtre_suite=None, variante=None, comparer_passage=False, prolonger=False, reperer_suite=False, cibles_suite=(), toutes_suites=False, politique='historique', interrompre=None):
    if interrompre:
        interrompre()

    def choisir(*args,**kwargs):
        # Preserve historical call signatures for existing tests and integrations.
        if politique!='historique': kwargs['politique']=politique
        if interrompre: kwargs['interrompre']=interrompre
        return meilleure_action(*args,**kwargs)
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
                action=choisir(etat,j,filtre=lambda e:any(k in cibles for k in e['conflits']),toutes=True)
                if action is None:
                    return False
                variante.update(joueur=j,coup=action[2])
            else:
                action=choisir(etat,j,alternatives=choix,cibles=cibles)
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
            action=choisir(etat,j)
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
        suite=choisir(etat,pid,filtre=lambda e:not e['passe'])
        return {'cible':suite[1]['derniere_action']['id']} if suite else {}
    depart=composantes_politique(position,pid,politique)
    def bilan(fin,label,arrivee=None):
        trace=fin.get('derniere_action') or {}
        action=trace.get('action_commune')
        manche_suite=fin['board']['roundNum']
        # Vérifier le calendrier indépendamment de la notation économique.
        if (label!='Fin de partie' and action and manche_suite==position['board']['roundNum']
                and position['board']['usedActions'][action]):
            return {'raison':'Suite illégale : action commune déjà utilisée dans la manche'}
        if arrivee is None:
            arrivee=composantes_politique(fin,pid,politique)
        delta=delta_composantes(depart,arrivee)
        return dict(plan=round(sum(delta.values()),2),composantes=delta,suite=label,
                    transition_suite=None if label=='Fin de partie' else fin.get('derniere_action'),
                    fin=bilan_joueur(fin['players'][pid]),empreinte_finale=empreinte(fin),reponses=reponses)

    if terminal:
        if etat['board']['roundNum']==6:
            objectifs=objectifs_fin(etat)
            final=composantes_politique(etat,pid,politique,objectifs_arretes=objectifs)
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
        neutre=composantes_politique(reference,pid,politique)
        cloture=composantes_politique(etat,pid,politique)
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
        avant_passage=composantes_politique(actif,pid,politique)
        meilleur=None
        for (g,label),e in effets.items():
            if not e['passe']:
                continue
            cloture=jouer(actif,g,e,LARGEUR)
            if cloture is None:
                continue
            suite=simuler(actif,pid,cloture,True,toutes_suites=toutes_suites,politique=politique,interrompre=interrompre)
            if 'plan' not in suite:
                continue
            delta=prolonger_composantes(depart,avant_passage,suite['composantes'])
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
                branche=simuler(actif,pid,fin,False,comparer_passage=True,toutes_suites=toutes_suites,politique=politique,interrompre=interrompre)
                if 'plan' not in branche:
                    continue
                delta=prolonger_composantes(depart,avant_passage,branche['composantes'])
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
    suite=choisir(etat,pid,filtre=filtre_suite,toutes=toutes_suites,couverture=couverture)
    if suite is None:
        return {'raison':'Deuxième action non simulable'}
    _,fin,label=suite
    resultat=dict(bilan(fin,label),couverture_suite=couverture)
    # Contrôle obligatoire sur chaque plan à deux coups, avant publication.
    # Les branches forcées ne se réexplorent pas elles-mêmes.
    if variante is None and 'plan' in resultat:
        def simuler_variante(scenario):
            return simuler(position,pid,premier,terminal,filtre_suite=filtre_suite,
                           variante=scenario,toutes_suites=toutes_suites,politique=politique,interrompre=interrompre)
        risques=tester_risques_suite(etats_reponses,fin,simuler_variante,interrompre)
        if risques:
            pire=min(risques,key=lambda r:r['plan'])
            brut=resultat['plan']
            perte,penalite=penalite_risque_suite(brut,pire['plan'])
            resultat.update(plan=round(brut-penalite,2),plan_sans_risque=brut,
                risque_suite=dict(pire,perte=round(perte,2),penalite=penalite,scenarios=len(risques)))
            resultat['composantes']['risque_adverse']=-penalite
    return resultat


def comparer_report(position,pid,effets,lignes,toutes_suites=False,politique='historique',interrompre=None):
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
    options={'politique':politique} if politique!='historique' else {}
    if interrompre:
        options['interrompre']=interrompre
    resultats=[]
    for ligne,filtre in ((alliance,None),(preparation,meme_alliance)):
        if interrompre:
            interrompre()
        etat=jouer(activer(position,pid),ligne['groupe'],effet(ligne),indice_paiement=ligne['transition']['indice_paiement'])
        for j,p in ordre_adverse(activer(position,pid)):
            if statut_adverse(p)=='peut jouer':
                choix=meilleure_action(etat,j,**options)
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
            if interrompre:
                interrompre()
            passe=jouer(etat,g,e)
            if passe:
                plan=simuler(etat,pid,passe,True,filtre,toutes_suites=toutes_suites,**options)
                if 'plan' in plan:
                    score=plan['plan']+evaluation_politique(etat,pid,politique)-evaluation_politique(position,pid,politique)
                    variantes.append(dict(score=round(score,2),booster=e['booster_suivant'],suite=plan['suite']))
        if not variantes:
            return
        resultats.append(max(variantes,key=lambda v:v['score']))
    bilan=dict(maintenant=resultats[0],report=resultats[1],preparation=preparation['coup'])
    for ligne in (alliance,preparation):
        ligne['comparaison_report']=bilan


def rang_plan(plan, transition):
    return plan.get('plan',float('-inf')),-len(transition['paiement'])


def ligne_plan(g,l,e,apres,plan,protege):
    ligne=dict(groupe=g,coup=l,id=identifiant(g,e),
               transition=apres.get('derniere_action') if apres else None,**plan)
    if protege and e['passe']:
        ligne['passage_deconseille']=True
    return ligne


def indices_alternatifs(apres, terminal):
    if apres is None or terminal:
        return []
    trace=apres['derniere_action']
    return [i for i in range(trace['nombre_paiements']) if i!=trace['indice_paiement']]


def plans_progressifs(position, effets, selection, protege, evaluer_plan, expire, signaler, horizon_initial=False):
    """Alterner une vague de premières décisions et l'affinage des plans en tête."""
    lignes,travaux=[],{}
    total=len(selection)

    def evaluer(apres,terminal):
        plan=evaluer_plan(apres,terminal,passage=horizon_initial and not terminal)
        if horizon_initial and plan is not None:
            return dict(plan,horizon_passage=True)
        return plan

    def affiner(limite=None):
        def priorite(i):
            ligne=lignes[i]
            return -ligne.get('plan',float('-inf')), not ligne.get('risque_suite')

        for i in sorted(travaux,key=priorite)[:limite]:
            if expire():
                break
            indice=next(travaux[i],None)
            if indice is None:
                del travaux[i]
                continue
            g,l=selection[i]
            e=effets[g,l]
            apres=jouer(position,g,e,indice_paiement=indice)
            if apres is None:
                continue
            plan=evaluer(apres,e['passe'])
            if plan is None:
                break
            if 'plan' in plan and rang_plan(plan,apres['derniere_action'])>rang_plan(lignes[i],lignes[i]['transition']):
                lignes[i]=ligne_plan(g,l,e,apres,plan,protege)
                if signaler:
                    signaler(lignes[i],len(lignes),total)

    for g,l in selection:
        if expire():
            break
        e=effets[g,l]
        apres=jouer(position,g,e)
        if apres is None:
            plan={'raison':'Premier coup non simulable'}
        else:
            plan=evaluer(apres,e['passe'])
            if plan is None:
                break
        indices=indices_alternatifs(apres,e['passe'])
        if indices:
            travaux[len(lignes)]=iter(indices)
        ligne=ligne_plan(g,l,e,apres,plan,protege)
        lignes.append(ligne)
        if signaler:
            signaler(ligne,len(lignes),total)
        if len(lignes)%TOUR_DECISIONS==0 and len(lignes)<total:
            affiner(PAIEMENTS_PRIORITAIRES)
    while travaux and not expire():
        affiner()
    return lignes


def signature_decision(groupe, coup, effets):
    return json.dumps(decision_strategique(groupe,coup,effets[groupe,coup])['signature'],sort_keys=True)


def passer_decisions_avant_variantes(selection, effets):
    """Un représentant par décision, puis les autres variantes en ordre de priorité."""
    vues=set()
    decisions,variantes=[],[]
    for g,l in selection:
        cle=signature_decision(g,l,effets)
        if cle in vues:
            variantes.append((g,l))
        else:
            decisions.append((g,l))
            vues.add(cle)
    return decisions+variantes


def progression_stable(signaler, total):
    traites=0

    def publier(ligne, nombre, _):
        nonlocal traites
        traites=max(traites,nombre)
        signaler(ligne,traites,total)

    return publier


def choisir_premiers_plans(position,pid,notes,effets,limiter):
    def priorite(cle):
        g,l=cle
        n=notes.get(g,{}).get(l,{})
        return n.get('priorite',n.get('score',0))
    selection=sorted(effets,key=priorite,reverse=True)
    protege=bool(gain_bricolage_expirant(position,pid))
    brico=next((cle for cle in selection if cle[0]=='Bricolage' and effets[cle].get('gains') and not any(effets[cle]['cout'])),None)
    protege=protege and brico is not None
    if protege:
        selection.remove(brico)
        selection.insert(0,brico)
    if limiter:
        signatures=set()
        distincts=[]
        for g,l in selection:
            cle=signature_decision(g,l,effets)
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
    return selection,protege


def comparer_horizon_passage(lignes,effets,comparer_paiements,expire,signaler,progressif):
    # En mode progressif, publier la comparaison seulement une fois le groupe recalculé.
    comparaison=[ligne.copy() for ligne in lignes] if progressif else lignes
    for i,ligne in enumerate(comparaison):
        if expire():
            return None if progressif else lignes
        if 'plan' not in ligne:
            continue
        ligne['horizon_passage']=True
        g,l=ligne['groupe'],ligne['coup']
        e=effets[g,l]
        if e['passe']:
            continue
        apres,suite=comparer_paiements(g,e,passage=True)
        if progressif and expire():
            return None
        if progressif:
            comparaison[i]=dict(ligne_plan(g,l,e,apres,suite,False),horizon_passage=True)
            continue
        ligne['transition']=apres['derniere_action']
        if 'plan' not in suite:
            del ligne['plan']
        ligne.update(suite)
        if signaler and not progressif:
            signaler(ligne,len(lignes)-1,len(lignes))
    if signaler and progressif:
        for ligne in comparaison:
            if ligne.get('horizon_passage'):
                signaler(ligne,len(lignes)-1,len(lignes))
    return comparaison


def prolonger_familles(lignes,effets,comparer_paiements,expire,signaler,progressif,borne,protege):
    # Une tête de série par famille pour le tour supplémentaire, à horizon identique.
    familles=set()
    for ligne in sorted(lignes,key=lambda r:-r.get('plan',float('-inf'))):
        g,l=ligne['groupe'],ligne['coup']
        if 'plan' not in ligne or g in familles or g=='Passer':
            continue
        if expire() or len(familles)>=(2 if borne else 6):
            break
        familles.add(g)
        e=effets[g,l]
        apres,suite=comparer_paiements(g,e,passage=True,prolonger=True)
        if progressif and (expire() or 'plan' not in suite):
            continue
        if progressif:
            ligne.clear()
            ligne.update(ligne_plan(g,l,e,apres,suite,protege),horizon_passage=True,prolonge=True)
        else:
            ligne.update(suite,transition=apres['derniere_action'],prolonge=True)
        if signaler:
            signaler(ligne,len(lignes)-1,len(lignes))


def preparer_passage_academie(position,selection,effets,evaluer_plan,expire):
    """Si le passage menace de gagner, comparer dès la première vague à même échéance."""
    passage=next((k for k in selection[:TOUR_DECISIONS] if effets[k]['passe']),None)
    if passage is None:
        return None,[]
    academie=next((k for k,e in effets.items() if k[0]=='Académie' and not e.get('construction')
                   and not any(e['cout']) and (e.get('gains') or {}).get('qic',0)>0),None)
    if academie is None:
        return None,[]
    premier=next((k for k in selection if not effets[k]['passe']),academie)
    autres=[k for k in selection if k not in (academie,passage)]
    if academie not in selection:
        # Réserver une place sans évincer le premier choix ni les familles protégées.
        retrait=next((k for k in reversed(autres) if k!=premier and k[0] not in
                      ('Académie','Bricolage','Explorer')),None)
        if retrait is None:
            return None,[]
        autres.remove(retrait)

    def sonder(cle,differe=False):
        if expire():
            return None
        e=effets[cle]
        apres=jouer(position,cle[0],e)
        if apres is None:
            return None
        plan=evaluer_plan(apres,e['passe'],passage=differe)
        if plan and 'plan' in plan:
            return ligne_plan(*cle,e,apres,plan,False)

    # Réutiliser les simulations en cache. En cas d'interruption pendant ces
    # sondages, restituer uniquement des résultats complets de même durée.
    reference=sonder(premier)
    secours=[reference] if reference else []
    direct=sonder(passage)
    if not direct or (reference and reference['plan']>direct['plan']):
        return None,secours
    differe=sonder(academie,True)
    if not differe:
        return None,secours
    paire=[dict(l,horizon_passage=True) for l in (differe,direct)]
    return [academie,passage]+autres,paire


def plans_complets(position,notes,signaler=None,effets=None,toutes_suites=False,budget_secondes=None,politique='historique',*,progressif=False):
    debut=monotonic()
    borne=budget_secondes is not None
    def expire():
        return borne and monotonic()-debut>=budget_secondes
    pid=str(position['gamestate']['active_player'])
    if effets is None:
        effets={}
        analyze(position,effets)
    cache={}
    def interrompre():
        if expire():
            raise BudgetPlansAtteint

    def simuler_plan(apres,terminal,**options):
        if progressif:
            options['interrompre']=interrompre
        return simuler(position,pid,apres,terminal,toutes_suites=toutes_suites,politique=politique,**options)

    def evaluer_plan(apres,terminal,passage=False,prolonger=False,cibles=()):
        cle=cle_cache_plan(apres,terminal,passage,prolonger,cibles,politique)
        if cle not in cache:
            if progressif and expire():
                return None
            try:
                cache[cle]=simuler_plan(apres,terminal,comparer_passage=passage,prolonger=prolonger,cibles_suite=cibles)
            except BudgetPlansAtteint:
                return None
        return cache[cle]

    def comparer_paiements(g,e,passage=False,prolonger=False):
        with reutiliser_offres_composites(position):
            convenu=jouer(position,g,e)
            if convenu is None:
                return None,{'raison':'Premier coup non simulable'}
            etats=[convenu]
            for i in indices_alternatifs(convenu,e['passe']):
                if progressif and expire():
                    break
                variante=jouer(position,g,e,indice_paiement=i)
                if variante is not None:
                    etats.append(variante)
        meilleur=None
        essais=[]
        cibles=()
        if prolonger:
            reperes=set()
            for s in etats:
                try:
                    cible=simuler_plan(s,False,reperer_suite=True).get('cible')
                except BudgetPlansAtteint:
                    return convenu,{'raison':'Budget de calcul atteint'}
                if cible:
                    reperes.add(cible)
            cibles=tuple(sorted(reperes))
        for apres in etats:
            if expire():
                break
            plan=evaluer_plan(apres,e['passe'],passage,prolonger,cibles)
            if plan is None:
                break
            essais.extend(plan.get('suites_comparees',[]))
            valeur=rang_plan(plan,apres['derniere_action'])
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
    horizon_initial=False
    selection,protege=choisir_premiers_plans(position,pid,notes,effets,borne and not toutes_suites)
    if progressif:
        if toutes_suites:
            selection=passer_decisions_avant_variantes(selection,effets)
        if signaler:
            signaler=progression_stable(signaler,len(selection))
        with reutiliser_offres_composites(position):
            secours=[]
            if borne and not protege and not expire():
                priorites,secours=preparer_passage_academie(position,selection,effets,evaluer_plan,expire)
                if priorites:
                    selection=priorites
                    horizon_initial=True
            lignes=plans_progressifs(position,effets,selection,protege,evaluer_plan,expire,signaler,horizon_initial)
            if len(lignes)<len(secours):
                lignes=secours
    else:
        for g,l in selection:
            if expire():
                break
            e=effets[g,l]
            apres,plan=comparer_paiements(g,e)
            ligne=ligne_plan(g,l,e,apres,plan,protege)
            lignes.append(ligne)
            if signaler:
                signaler(ligne,len(lignes),len(selection))
    meilleure_note=max((l['plan'] for l in lignes if 'plan' in l and not l.get('passage_deconseille')),default=None)
    comparer_passage=any(l.get('plan')==meilleure_note and 'plan' in l and effets[l['groupe'],l['coup']]['passe']
                         for l in lignes)
    if horizon_initial:
        comparer_passage=True
    elif comparer_passage and not expire():
        cache.clear()
        comparaison=comparer_horizon_passage(lignes,effets,comparer_paiements,expire,signaler,progressif)
        comparer_passage=comparaison is not None
        if comparer_passage:
            lignes=comparaison
    if comparer_passage and not expire():
        prolonger_familles(lignes,effets,comparer_paiements,expire,signaler,progressif,borne,protege)
    for ligne in lignes:
        if expire():
            break
        e=effets[ligne['groupe'],ligne['coup']]
        if ligne['transition'] and e['alliance'] and e['cout'][5]:
            apres=jouer(position,ligne['groupe'],e,indice_paiement=ligne['transition']['indice_paiement'])
            b=Bols.joueur(apres['players'][pid])
            modele=Evaluation.position(apres,pid)
            ligne['puissance_alliance']=dict(bols=[b.i,b.ii,b.iii],acces=modele.acces_puissance(b))
    if not expire():
        try:
            options=dict(interrompre=interrompre) if progressif else {}
            comparer_report(position,pid,effets,lignes,toutes_suites,politique,**options)
        except BudgetPlansAtteint:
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
        apres=jouer(activer(position,pid),r['groupe'],effet,indice_paiement=r['transition']['indice_paiement'])
        variantes=[]
        passage=r.get('passage_intermediaire')
        avant_suite=passage['index'] if passage else len(r['reponses'])
        for i in range(min(avant_suite,len(position['players'])-1)):
            variante={'index':i,'cibles':(r['transition_suite'] or {}).get('conflits',())}
            try:
                autre=simuler_plan(apres,effet['passe'],variante=variante,comparer_passage=comparer_passage,
                                   prolonger=r.get('prolonge',False),cibles_suite=r.get('cibles_suite',()))
            except BudgetPlansAtteint:
                break
            if 'plan' in autre and 'joueur' in variante:
                variantes.append(dict(plan=autre['plan'],suite=autre['suite'],coup=variante['coup'],
                                      joueur=position['players'][variante['joueur']].get('name') or variante['joueur']))
        r['reponses_alternatives']=len(variantes)
        if variantes:
            pire=min(variantes,key=lambda v:v['plan'])
            if pire['plan']!=r['plan'] or pire['suite']!=r['suite']:
                r['alternative']=pire
    if signaler and lignes:
        for ligne in lignes[:-1]:
            if comparer_passage or 'puissance_alliance' in ligne or 'comparaison_report' in ligne or 'reponses_alternatives' in ligne:
                signaler(ligne,len(lignes)-1,len(effets))
        signaler(lignes[-1],len(lignes),len(effets))
    return lignes
