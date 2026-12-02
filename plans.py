"""Plans de deux actions personnelles, avec réponses adverses sur le plateau simulé."""
import json
from hashlib import sha256
from analyse import analyze
from boosters import points_booster, points_passage
from notation import ordre_adverse, statut_adverse
from report import BOOST, ZERO, prochaine_manche, variation_revenu
from sequences import appliquer, diversifier, valeur

LARGEUR = 8


def activer(etat, joueur):
    return {**etat,'gamestate':{**etat['gamestate'],'active_player':joueur}}


def jouer(etat, groupe, effet, limite_placement=None):
    resultat = appliquer(etat,groupe,effet,limite_placement)
    if resultat is None:
        return None
    apres = resultat[0]
    pid = str(etat['gamestate']['active_player'])
    inc = (etat.get('income') or {}).get(pid)
    if not inc or not (effet['construction'] or effet['tech'] or effet['piste']):
        return apres
    cr,o,k,q,charge,jetons,pv = variation_revenu(etat,etat['players'][pid],effet)
    lots = list(inc[4])
    if charge>0:
        lots.append(charge)
    elif charge<0:
        for i in sorted(range(len(lots)),key=lots.__getitem__,reverse=True):
            retire=min(-charge,lots[i])
            lots[i]-=retire
            charge+=retire
    revenu=[max(0,a+b) for a,b in zip(inc[:4],(cr,o,k,q))]
    revenu += [lots,list(inc[5])+([jetons] if jetons else []),inc[6],(inc[7] if len(inc)>7 else 0)+pv]
    return {**apres,'income':{**etat['income'],pid:revenu}}


def evaluation(etat,pid):
    total=sum(valeur(etat,pid))
    p=etat['players'][pid]
    if etat['board']['roundNum']<6:
        # Le booster en cours constitue déjà un droit au prochain passage.
        if statut_adverse(p)=='peut jouer':
            total+=points_booster(etat,pid)
        revenu=(etat.get('income') or {}).get(pid)
        if revenu:
            total+=sum(v*c for v,c in zip(revenu[:4],(.3,.75,.8,1.1)))
    return total


def meilleure_action(etat,pid):
    p=etat['players'][pid]
    if p['raceId']==15 and not p.get('activeTinkerTokenId'):
        eligibles=range(1,4) if etat['board']['roundNum']<=3 else range(4,7)
        tuiles=[t for t in p.get('remainingTinkerTokens',[]) if t in eligibles]
        choix=[]
        for t in tuiles:
            joueur={**p,'activeTinkerTokenId':t,'remainingTinkerTokens':[x for x in p['remainingTinkerTokens'] if x!=t]}
            option=meilleure_action({**etat,'players':{**etat['players'],pid:joueur}},pid)
            if option:
                v,s,l=option
                choix.append((v,s,f'Tuile Bricolage {t} · '+l))
        if choix:
            return max(choix,key=lambda item:item[0])
    actif=activer(etat,pid)
    effets={}
    analyze(actif,effets)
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
    meilleur=None
    for (g,l),e in essais.items():
        suivant=jouer(actif,g,e,LARGEUR)
        if suivant is None:
            continue
        score=evaluation(suivant,pid)
        if e['passe'] and e['booster_suivant'] in BOOST:
            score+=sum(a*b for a,b in zip(BOOST[e['booster_suivant']],(.3,.75,.8,1.1,.22,.25)))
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


def simuler(position,pid,premier,terminal):
    etat=premier
    reponses=[]
    autres=[j for j,_ in ordre_adverse(activer(position,pid))]
    def repondre(j):
        nonlocal etat
        action=meilleure_action(etat,j)
        if action is None:
            return False
        _,etat,label=action
        reponses.append({'joueur':etat['players'][j].get('name') or j,'coup':label,
                         'manche':etat['board']['roundNum']})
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
    depart=evaluation(position,pid)
    if terminal:
        if etat['board']['roundNum']==6:
            return dict(plan=round(evaluation(etat,pid)-depart,2),reponses=reponses,suite='Fin de partie')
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
        depart+=evaluation(reference,pid)-evaluation(etat,pid)
        etat=ouverture
        for j in ordre[:ordre.index(pid)]:
            if not repondre(j):
                return {'raison':'Ouverture adverse non simulable'}
    suite=meilleure_action(etat,pid)
    if suite is None:
        return {'raison':'Deuxième action non simulable'}
    _,fin,label=suite
    return dict(plan=round(evaluation(fin,pid)-depart,2),suite=label,reponses=reponses)


def plans_complets(position,notes,signaler=None):
    pid=str(position['gamestate']['active_player'])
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
            cle=sha256(json.dumps([apres.get(k) for k in ('players','map','board','passOrder','income')],sort_keys=True).encode()).digest()
            if cle not in cache:
                cache[cle]=simuler(position,pid,apres,e['passe'])
            plan=cache[cle]
        ligne=dict(groupe=g,coup=l,**plan)
        lignes.append(ligne)
        if signaler:
            signaler(ligne,len(lignes),len(effets))
    return lignes
