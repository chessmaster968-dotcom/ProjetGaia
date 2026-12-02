"""Plans de deux actions personnelles, avec réponses adverses sur le plateau simulé."""
import json
from hashlib import sha256
from actions import identifiant, bilan_joueur, ZERO
from evaluation import Evaluation, composantes, evaluation
from puissance import Bols
from analyse import analyze
from boosters import BOOST, points_passage
from notation import ordre_adverse, statut_adverse
from report import prochaine_manche
from sequences import appliquer, diversifier

LARGEUR = 8


def activer(etat, joueur):
    return {**etat,'gamestate':{**etat['gamestate'],'active_player':joueur}}


def jouer(etat, groupe, effet, limite_placement=None):
    journal={}
    resultat=appliquer(etat,groupe,effet,limite_placement,journal)
    if resultat is None:
        return None
    apres,chemin=resultat
    pid=str(etat['gamestate']['active_player'])
    return {**apres,'derniere_action':dict(id=identifiant(groupe,effet),joueur=pid,manche=etat['board']['roundNum'],paiement=journal['paiement'],
            complements=list(chemin[len(journal['paiement']):]),conflits=effet['conflits'],
            avant=bilan_joueur(etat['players'][pid]),apres=bilan_joueur(apres['players'][pid]))}


def empreinte(etat):
    champs=('players','map','board','passOrder','income','playerorder','gamestate')
    return sha256(json.dumps([etat.get(k) for k in champs],sort_keys=True).encode()).hexdigest()


def meilleure_action(etat,pid,filtre=None,alternatives=None,cibles=()):
    p=etat['players'][pid]
    if p['raceId']==15 and not p.get('activeTinkerTokenId'):
        eligibles=range(1,4) if etat['board']['roundNum']<=3 else range(4,7)
        tuiles=[t for t in p.get('remainingTinkerTokens',[]) if t in eligibles]
        choix=[]
        for t in tuiles:
            joueur={**p,'activeTinkerTokenId':t,'remainingTinkerTokens':[x for x in p['remainingTinkerTokens'] if x!=t]}
            variantes=[]
            option=meilleure_action({**etat,'players':{**etat['players'],pid:joueur}},pid,filtre,variantes,cibles)
            if option:
                for v,s,l in variantes:
                    action={**s['derniere_action'],'tuile_bricolage':t}
                    choix.append((v,{**s,'derniere_action':action},f'Tuile Bricolage {t} · '+l))
        if choix:
            if alternatives is not None:
                alternatives.extend(choix)
            return max(choix,key=lambda item:item[0])
    actif=activer(etat,pid)
    effets={}
    analyze(actif,effets)
    if filtre:
        effets={cle:e for cle,e in effets.items() if filtre(e)}
    def estimation(item):
        e=item[1]
        cr,o,k,q,pw,jetons,_=e['cout']
        return (e['pv']+e['pv_fin']+e.get('correction_distance',0)+e['recherche']
                -.3*cr-.75*o-.8*k-1.1*q-.22*pw-.25*jetons
                +sum(e['gains'].get(r,0)*v for r,v in [('minerai',.75),('credits',.3),('connaissance',.8),('qic',1.1)]))
    tries=sorted(effets.items(),key=estimation,reverse=True)
    choix=diversifier(((g,l,e) for (g,l),e in tries),LARGEUR)
    # Tous les boosters restent en concurrence, même quand les actions se ressemblent.
    essais={(g,l):e for g,l,e in choix}
    essais.update((cle,e) for cle,e in tries if e['passe'])
    if cibles:
        contestes=((g,l,e) for (g,l),e in tries if any(c in cibles for c in e['conflits']))
        essais.update(((g,l),e) for g,l,e in diversifier(contestes,3))
    meilleur=None
    for (g,l),e in essais.items():
        suivant=jouer(actif,g,e,LARGEUR)
        if suivant is None:
            continue
        score=evaluation(suivant,pid)
        if alternatives is not None:
            alternatives.append((score,suivant,g+' · '+l))
        if meilleur is None or score>meilleur[0]:
            meilleur=(score,suivant,g+' · '+l)
    return meilleur


def nouvelle_manche(etat,ordre):
    joueurs=dict(etat['players'])
    for j in ordre:
        p=joueurs[j]
        if not (etat.get('income') or {}).get(j) or p['boosterId'] not in BOOST:
            return None
        debut=prochaine_manche(etat,j,p['boosterId'],ZERO)
        joueur=debut['players'][j]
        # Le passage simulé a déjà payé le booster rendu et les technologies.
        joueur['score']-=points_passage(etat,j)
        if p['raceId']==15:
            joueur['activeTinkerTokenId']=0
        joueurs[j]=joueur
    return {**debut,'players':joueurs,'passOrder':[],'playerorder':ordre}


def simuler(position,pid,premier,terminal,filtre_suite=None, variante=None, comparer_passage=False):
    etat=premier
    reponses=[]
    autres=[j for j,_ in ordre_adverse(activer(position,pid))]
    def repondre(j):
        nonlocal etat
        if variante is not None and len(reponses)==variante['index']:
            choix=[]
            action=meilleure_action(etat,j)
            cibles=variante['cibles']
            meilleure_action(etat,j,alternatives=choix,cibles=cibles)
            if action:
                candidats=[c for c in choix if c[2]!=action[2] and c[1]['derniere_action']['id']!=action[1]['derniere_action']['id']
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
        return {'raison':'Fin de manche non atteinte dans la recherche'}
    depart=composantes(position,pid)
    def bilan(fin,label):
        arrivee=composantes(fin,pid)
        delta={k:arrivee[k]-v for k,v in depart.items()}
        return dict(plan=round(sum(delta.values()),2),composantes=delta,suite=label,
                    transition_suite=None if label=='Fin de partie' else fin.get('derniere_action'),
                    fin=bilan_joueur(fin['players'][pid]),empreinte_finale=empreinte(fin),reponses=reponses)

    if terminal:
        if etat['board']['roundNum']==6:
            return bilan(etat,'Fin de partie')
        ordre=list(dict.fromkeys(str(j) for j in etat['passOrder']))
        presents={j for j,p in etat['players'].items() if statut_adverse(p)!='hors jeu' or p.get('hasPassed')}
        if set(ordre)!=presents:
            return {'raison':'Ordre de passage incomplet'}
        ouverture=nouvelle_manche(etat,ordre)
        if ouverture is None:
            return {'raison':'Revenu ou booster de la prochaine manche inconnu'}
        # Neutraliser la perception commune hors booster et le changement de manche.
        reference=prochaine_manche(etat,pid,0,ZERO)
        refjoueur=reference['players'][pid]
        refjoueur['score']-=points_passage(etat,pid)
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
        analyze(actif,effets)
        avant_passage=composantes(actif,pid)
        meilleur=None
        for (g,label),e in effets.items():
            if not e['passe']:
                continue
            cloture=jouer(actif,g,e,LARGEUR)
            if cloture is None:
                continue
            suite=simuler(actif,pid,cloture,True)
            if 'plan' not in suite:
                continue
            delta={k:v+avant_passage[k]-depart[k] for k,v in suite['composantes'].items()}
            score=round(sum(delta.values()),2)
            if meilleur is None or score>meilleur['plan']:
                meilleur=dict(suite,plan=score,composantes=delta,reponses=reponses+suite['reponses'],
                              passage_intermediaire=dict(coup=label,index=len(reponses),
                                                         transition=cloture['derniere_action']))
        return meilleur or {'raison':'Passage différé non simulable'}
    suite=meilleure_action(etat,pid,filtre_suite) if filtre_suite else meilleure_action(etat,pid)
    if suite is None:
        return {'raison':'Deuxième action non simulable'}
    _,fin,label=suite
    return bilan(fin,label)


def comparer_report(position,pid,effets,lignes):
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
        etat=jouer(activer(position,pid),ligne['groupe'],effet(ligne))
        for j,p in ordre_adverse(activer(position,pid)):
            if statut_adverse(p)=='peut jouer':
                choix=meilleure_action(etat,j)
                if choix is None:
                    return
                etat=choix[1]
        etat=activer(etat,pid)
        actions={}
        analyze(etat,actions)
        variantes=[]
        for (g,l),e in actions.items():
            if not e['passe']:
                continue
            passe=jouer(etat,g,e)
            if passe:
                plan=simuler(etat,pid,passe,True,filtre)
                if 'plan' in plan:
                    score=plan['plan']+evaluation(etat,pid)-evaluation(position,pid)
                    variantes.append(dict(score=round(score,2),booster=e['booster_suivant'],suite=plan['suite']))
        if not variantes:
            return
        resultats.append(max(variantes,key=lambda v:v['score']))
    bilan=dict(maintenant=resultats[0],report=resultats[1],preparation=preparation['coup'])
    for ligne in (alliance,preparation):
        ligne['comparaison_report']=bilan


def plans_complets(position,notes,signaler=None,effets=None):
    pid=str(position['gamestate']['active_player'])
    if effets is None:
        effets={}
        analyze(position,effets)
    def priorite(cle):
        g,l=cle
        n=notes.get(g,{}).get(l,{})
        return n.get('priorite',n.get('score',0))
    cache={}
    lignes=[]
    for g,l in sorted(effets,key=priorite,reverse=True):
        e=effets[g,l]
        apres=jouer(activer(position,pid),g,e)
        if apres is None:
            plan={'raison':'Premier coup non simulable'}
        else:
            cle=empreinte(apres)
            if cle not in cache:
                cache[cle]=simuler(position,pid,apres,e['passe'])
            plan=cache[cle]
        ligne=dict(groupe=g,coup=l,id=identifiant(g,e),transition=apres.get('derniere_action') if apres else None,**plan)
        if apres and e['alliance'] and e['cout'][5]:
            p=apres['players'][pid]
            b=Bols.joueur(p)
            modele=Evaluation.position(apres,pid)
            ligne['puissance_alliance']=dict(bols=[b.i,b.ii,b.iii],acces=modele.acces_puissance(b))
        lignes.append(ligne)
        if signaler and len(lignes)<len(effets):
            signaler(ligne,len(lignes),len(effets))
    meilleure_note=max((l['plan'] for l in lignes if 'plan' in l),default=None)
    comparer_passage=any(l.get('plan')==meilleure_note and 'plan' in l and effets[l['groupe'],l['coup']]['passe']
                         for l in lignes)
    if comparer_passage:
        cache.clear()
        for ligne in lignes:
            if 'plan' not in ligne:
                continue
            ligne['horizon_passage']=True
            g=ligne['groupe']
            e=effets[g,ligne['coup']]
            if e['passe']:
                continue
            apres=jouer(activer(position,pid),g,e)
            cle=empreinte(apres)
            if cle not in cache:
                cache[cle]=simuler(position,pid,apres,False,comparer_passage=True)
            suite=cache[cle]
            if 'plan' not in suite:
                del ligne['plan']
            ligne.update(suite)
    comparer_report(position,pid,effets,lignes)
    classes=sorted((r for r in lignes if 'plan' in r),key=lambda r:-r['plan'])
    explores=set()
    for r in classes:
        if len(explores)>=3 or classes[0]['plan']-r['plan']>2:
            break
        if r['groupe'] in explores:
            continue
        explores.add(r['groupe'])
        effet=effets[r['groupe'],r['coup']]
        apres=jouer(activer(position,pid),r['groupe'],effet)
        variantes=[]
        passage=r.get('passage_intermediaire')
        avant_suite=passage['index'] if passage else len(r['reponses'])
        for i in range(min(avant_suite,len(position['players'])-1)):
            variante={'index':i,'cibles':(r['transition_suite'] or {}).get('conflits',())}
            autre=simuler(position,pid,apres,effet['passe'],variante=variante,comparer_passage=comparer_passage)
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
            if comparer_passage or 'comparaison_report' in ligne or 'reponses_alternatives' in ligne:
                signaler(ligne,len(lignes)-1,len(effets))
        signaler(lignes[-1],len(lignes),len(effets))
    return lignes
