"""Plans de deux actions personnelles, avec réponses adverses sur le plateau simulé."""
import json
from hashlib import sha256
from evaluation import Evaluation
from puissance import Bols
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


def meilleure_action(etat,pid,filtre=None):
    p=etat['players'][pid]
    if p['raceId']==15 and not p.get('activeTinkerTokenId'):
        eligibles=range(1,4) if etat['board']['roundNum']<=3 else range(4,7)
        tuiles=[t for t in p.get('remainingTinkerTokens',[]) if t in eligibles]
        choix=[]
        for t in tuiles:
            joueur={**p,'activeTinkerTokenId':t,'remainingTinkerTokens':[x for x in p['remainingTinkerTokens'] if x!=t]}
            option=meilleure_action({**etat,'players':{**etat['players'],pid:joueur}},pid,filtre)
            if option:
                v,s,l=option
                choix.append((v,s,f'Tuile Bricolage {t} · '+l))
        if choix:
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


def simuler(position,pid,premier,terminal,filtre_suite=None):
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
    suite=meilleure_action(etat,pid,filtre_suite) if filtre_suite else meilleure_action(etat,pid)
    if suite is None:
        return {'raison':'Deuxième action non simulable'}
    _,fin,label=suite
    return dict(plan=round(evaluation(fin,pid)-depart,2),suite=label,reponses=reponses)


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
        if apres and e['alliance'] and e['cout'][5]:
            p=apres['players'][pid]
            b=Bols.joueur(p)
            modele=Evaluation.position(apres,pid)
            ligne['puissance_alliance']=dict(bols=[b.i,b.ii,b.iii],acces=modele.acces_puissance(b))
        lignes.append(ligne)
        if signaler and len(lignes)<len(effets):
            signaler(ligne,len(lignes),len(effets))
    comparer_report(position,pid,effets,lignes)
    if signaler and lignes:
        for ligne in lignes[:-1]:
            if 'comparaison_report' in ligne:
                signaler(ligne,len(lignes)-1,len(effets))
        signaler(lignes[-1],len(lignes),len(effets))
    return lignes
