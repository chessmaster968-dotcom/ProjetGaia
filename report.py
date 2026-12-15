"""Comparaison bornée au premier tour de la manche suivante, à carte adverse fixe."""
from dataclasses import replace
from actions import variation_revenu, ZERO, identifiant
from analyse import analyze
from boosters import BOOST, BOOSTERS, points_passage
from conversions import Reserve
from factions import a_passe, conversions_gaia_terraniens, institute, qic_income
from objectifs import compteurs, EFFETS, gains_technologie
from puissance import Bols, revenus
from sequences import appliquer, valeur
from evaluation import Evaluation, evaluation, estimation_ouverture, estimation_renoncement, estimation_initiative, penalite_renoncement

UNITES=('crédits','minerai','connaissance','QIC','charge','jeton','PV')
MAX_CANDIDATS=4
VERSION_INITIATIVE=222
BUDGET_REPORT_RAPIDE=8.0


def resoudre_gaia(position,pid):
    """Résoudre les choix facultatifs après les revenus et rendre les jetons restants."""
    depart=Bols.joueur(position['players'][pid])
    if not depart.gaia and depart.pierre!=0:
        return position
    initial=position['gamestate']
    etat={**position,'gamestate':{**initial,'active_player':pid}}
    while True:
        p=etat['players'][pid]
        bols=Bols.joueur(p)
        terriens=p['raceId']==1
        retour=replace(bols,gaia=0,i=bols.i+(0 if terriens else bols.gaia),
                       ii=bols.ii+(bols.gaia if terriens else 0),pierre=1 if bols.pierre==0 else bols.pierre)
        fin={**etat,'gamestate':initial,'players':{**etat['players'],pid:retour.appliquer(p)}}
        if not institute(p) or not bols.gaia or p['raceId'] not in (1,14):
            return fin
        if terriens:
            rendu=fin['players'][pid]
            reserve=Reserve.joueur(rendu)
            estimation=Evaluation.position(fin,pid)
            soldes=(reserve.changer(**gains) for gains in conversions_gaia_terraniens(p))
            # Seule la réserve varie entre ces choix, la carte et les objectifs sont fixes.
            solde=max(soldes,key=estimation.total)
            joueur={**rendu,'gold':solde.credits,'ore':solde.minerai,
                    'knowledge':solde.connaissance,'qic':solde.qic}
            return {**fin,'players':{**fin['players'],pid:joueur}}
        if bols.gaia<4:
            return fin
        paye=replace(bols,gaia=bols.gaia-4).appliquer(p)
        phase={**etat,'players':{**etat['players'],pid:paye},
               'gamestate':{**etat['gamestate'],'name':'stateGainTech'}}
        offres={}
        analyze(phase,offres)
        meilleur=evaluation(fin,pid)
        suivant=None
        for (famille,_),effet in offres.items():
            resultat=appliquer(phase,famille,effet)
            if resultat:
                candidat=resultat[0]
                b=Bols.joueur(candidat['players'][pid])
                rendu=replace(b,gaia=0,i=b.i+b.gaia).appliquer(candidat['players'][pid])
                note=evaluation({**candidat,'players':{**candidat['players'],pid:rendu}},pid)
                if note>meilleur:
                    suivant,meilleur=candidat,note
        if suivant is None:
            return fin
        etat=suivant


def prochaine_manche(position,pid,booster,variation,differer_gaia=False):
    p=position['players'][pid]
    cr,ore,k,q,charges,jetons,directs,*pv=position['income'][pid]
    bc,bo,bk,bq,bcharge,bjetons=(BOOST[booster] if booster else (0,0,0,0,0,0))
    dc,do,dk,dq,dcharge,djetons,dpv=variation
    if not qic_income(p):
        bo+=bq
        bq=0
    reserve=Reserve.joueur(p).changer(credits=cr+bc+dc,minerai=ore+bo+do,
                                       connaissance=k+bk+dk,qic=q+bq+dq)
    # Remplacer le lot de charge de l'ancienne piste en respectant les lots BGA.
    lots=list(charges)
    if dcharge<0:
        for i in sorted(range(len(lots)),key=lots.__getitem__,reverse=True):
            retire=min(-dcharge,lots[i])
            lots[i]-=retire
            dcharge+=retire
            if not dcharge:
                break
    lots+=[x for x in (bcharge,dcharge) if x>0]
    fins=revenus(reserve.bols,lots,list(jetons)+([bjetons] if bjetons else []),sum(directs))
    bols=max(fins,key=lambda b:(b.iii+3*(b.pierre==3),b.ii))
    joueur=bols.appliquer(p)
    bonus_passage=0 if a_passe(p) else points_passage(position,pid)
    joueur.update(gold=reserve.credits,ore=reserve.minerai,knowledge=reserve.connaissance,qic=reserve.qic,
                  score=p['score']+bonus_passage+(pv[0] if pv else 0)+dpv,
                  boosterId=booster,hasPassed=0,hasUsedAcademyAction=0,hasUsedPiAction=0,
                  techs=[{**t,'isActionUsed':0} for t in p['techs']])
    if p['raceId']==15:
        joueur['activeTinkerTokenId']=0
        if 'remainingTinkerTokens' in p:
            joueur['remainingTinkerTokens']=[t for t in p['remainingTinkerTokens'] if t!=p.get('activeTinkerTokenId')]
    en_gaia=p.get('numGaiaformersInGaiaArea',0)
    if en_gaia:
        joueur.update(numAvailGaiaformers=p['numAvailGaiaformers']+en_gaia,numGaiaformersInGaiaArea=0)
    carte={q:{r:({**h,'planetType':8} if h['planetType']==9 and any(
        b['buildingId']==2 for b in h['buildings']) else h) for r,h in row.items()}
        for q,row in position['map'].items()}
    board=position['board']
    debut={**position,'map':carte,'board':{**board,'roundNum':board['roundNum']+1,'usedActions':[0]*len(board['usedActions'])},
            'players':{**position['players'],pid:joueur}}
    return debut if differer_gaia else resoudre_gaia(debut,pid)


def meilleure_ouverture(position,pid,cibles_accessibles,expire=lambda:False):
    if expire():
        return None
    choix={}
    analyze(position,choix,ignorer_alliances=True)
    if expire():
        return None
    avant=sum(valeur(position,pid))
    meilleure=(0,'Conserver ses ressources')
    constructions=[]
    personnels=[]
    for (groupe,label),coup in choix.items():
        if coup['incomplet'] or coup['tech']==40 or any(c in cibles_accessibles for c in coup['conflits']):
            continue
        if groupe in ('Recherche','Action technologique') or (groupe=='Académie' and not coup['construction']):
            personnels.append((groupe,label,coup))
        elif groupe in ('Amélioration','Laboratoire','Mine ordinaire','Académie'):
            estimation=estimation_ouverture(coup)
            constructions.append((estimation,groupe,label,coup))
    for groupe,label,coup in personnels+[item[1:] for item in sorted(constructions,key=lambda x:-x[0])[:4]]:
        if expire():
            return None
        resultat=appliquer(position,groupe,coup)
        if expire():
            return None
        if resultat:
            gain=sum(valeur(resultat[0],pid))-avant
            if gain>meilleure[0]:
                meilleure=(gain,groupe+' · '+label.split(' · +')[0])
    return meilleure


def avant_passage(position,pid,coup):
    # Une action personnelle débloquée maintenant peut être utilisée avant d'être réinitialisée.
    academie=coup['construction'] and coup['construction'][1]==8
    if not academie and coup['tech'] not in (9,10,11,12):
        return position,''
    choix={}
    analyze(position,choix,ouverture=True)
    meilleure=position
    libelle=''
    for (groupe,label),option in choix.items():
        if not ((academie and groupe=='Académie') or
                (option['tech_utilisee'] and option['tech_utilisee']==coup['tech'])):
            continue
        resultat=appliquer(position,groupe,option)
        if resultat and sum(valeur(resultat[0],pid))>sum(valeur(meilleure,pid)):
            meilleure,libelle=resultat[0],label.split(' · +')[0]
    return meilleure,libelle


def rejouer_report(position,groupe,coup):
    """Retrouver la même décision légale avec ses effets de la nouvelle manche."""
    offres={}
    analyze(position,offres,ignorer_alliances=True)
    identite=identifiant(groupe,coup)
    for (famille,_),offre in offres.items():
        if famille==groupe and identifiant(famille,offre)==identite:
            return appliquer(position,famille,offre)
    return None


def comparer(position,details,notes,cibles_accessibles,budget_secondes=None):
    from time import monotonic
    debut_calcul=monotonic()
    def expire():
        return budget_secondes is not None and monotonic()-debut_calcul>=budget_secondes
    manche=position['board']['roundNum']
    if not 1<=manche<6:
        return
    pid=str(position['gamestate']['active_player'])
    p=position['players'][pid]
    candidats=[]
    for (groupe,label),coup in details.items():
        note=notes.get(groupe,{}).get(label)
        if not note or coup['bonus_suivant']<=coup['bonus_manche'] or coup['passe']:
            continue
        info={'manche':manche+1,'actuel':coup['bonus_manche'],'suivant':coup['bonus_suivant']}
        note['report']=info
        if groupe not in ('Recherche','Mine ordinaire','Amélioration','Laboratoire','Académie') or coup['incomplet'] or coup['tech']==40:
            info['limite']='Disponibilité et effets du coup à réévaluer après le passage.'
            continue
        cible_exposee = (any(c in cibles_accessibles for c in coup['conflits'])
                         or (coup['conflits'] and any(
                             a_passe(j)
                             for ident,j in position['players'].items() if ident!=pid)))
        if cible_exposee or note.get('menaces') or (coup['piste'] and p['research'][coup['piste']]==4):
            info['limite']='Une cible disputée ou un sommet de recherche peut être pris avant ton retour.'
            continue
        if not (position.get('income') or {}).get(pid):
            info['limite']='Revenus absents de cet export.'
            continue
        if (p['power'][0] and p['raceId'] in (1,14)) or p['raceId']==15:
            info['limite']='Un choix de faction ou un retour de gaiaformeur intervient entre les manches.'
            continue
        candidats.append((note['score'],groupe,label,coup,note))
    passages=notes.get('Passer',{})
    if not candidats or not passages:
        return
    depart={}
    for label in passages:
        booster=details['Passer',label]['booster_suivant']
        if expire():
            break
        if booster in BOOST:
            depart[label]=(booster,prochaine_manche(position,pid,booster,ZERO))
    compares=0
    for _,groupe,label,coup,note in sorted(candidats,key=lambda x:-x[0]):
        info=note['report']
        if expire():
            info['limite']='Comparaison détaillée interrompue : budget de calcul atteint.'
            continue
        if compares>=MAX_CANDIDATS:
            info['limite']='Hors des quatre comparaisons détaillées.'
            continue
        tot=appliquer(position,groupe,coup)
        if not tot:
            info['limite']='La suite de cette construction demande un choix supplémentaire.'
            continue
        compares+=1
        anticipe,action_avant=avant_passage(tot[0],pid,coup)
        variation=variation_revenu(position,p,coup)
        for passage,(booster,apres_passage) in depart.items():
            if expire():
                break
            tard=rejouer_report(apres_passage,groupe,coup)
            if not tard:
                continue
            debut=prochaine_manche(anticipe,pid,booster,ZERO)
            resultat_ouverture=meilleure_ouverture(debut,pid,cibles_accessibles,expire)
            if resultat_ouverture is None or expire():
                break
            ouverture,action=resultat_ouverture
            ecart=round(sum(valeur(tard[0],pid))-sum(valeur(debut,pid))-ouverture,2)
            bilan={**{k:info[k] for k in ('manche','actuel','suivant')},'booster':booster,
                   'revenu':', '.join(f'{v:+d} {u}' for v,u in zip(variation,UNITES) if v) or 'aucun',
                   'avant_passage':action_avant,'ouverture':action,'valeur_ouverture':round(ouverture,2),'ecart':ecart,
                   'coup':groupe+' · '+label.split(' · +')[0]}
            if ecart>info.get('ecart',float('-inf')):
                info.update(bilan)
            if ecart<=0:
                continue
            n=passages[passage]
            priorite=round(note['score']+ecart,2)
            if priorite>n.get('priorite',n['score']):
                n.update(priorite=priorite,report_passage=bilan)
        if expire():
            info['limite']='Comparaison détaillée partielle : budget de calcul atteint.'
    if expire():
        for n in passages.values():
            n['report_incomplet']=True


def tresorerie(position,p,coup,credits,groupe):
    """Réserve au prochain revenu si le joueur passe ensuite, avant conversion."""
    board=position['board']
    if board['roundNum']>=6:
        return None
    pid=str(position['gamestate']['active_player'])
    revenu=(position.get('income') or {}).get(pid)
    if not revenu or coup['incomplet'] or groupe in ('Institut Ambas','Institut Firaks'):
        return None
    construction=coup['construction']
    # Le revenu propre de certains instituts requiert le plateau de faction.
    if construction and construction[1]==9:
        return None
    base=revenu[0]
    futur=max(0,base+variation_revenu(position,p,coup)[0])
    numeros=[coup['booster_suivant']] if coup['passe'] else board['availBoosters']
    soldes={int(n):min(30,credits+futur+BOOST[int(n)][0]) for n in numeros if n and int(n) in BOOST}
    if not soldes:
        return None
    comptoirs=4-p['buildings']['5']
    labos=p['buildings']['6']
    if construction:
        (q,r),nouveau=construction
        case=position['map'][str(q)][str(r)]
        ancien=next((b['buildingId'] for b in case['buildings'] if str(b['playerId'])==pid),0)
        comptoirs+=int(nouveau==5)-int(ancien==5)
        labos+=int(ancien==6)-int(nouveau==6)
    minimum=min(soldes.values())
    alerte=''
    if minimum==0:
        alerte='Aucun crédit disponible'
    elif minimum<5 and comptoirs>0 and labos>0:
        alerte=f'Il manque {5-minimum} crédit(s) pour payer les 5 crédits d’un laboratoire standard'
    return dict(manche=board['roundNum']+1,credits=credits,avant=base,revenu=futur,
                soldes=soldes,alerte=alerte)


# Le passage clôt les utilisations de cette manche, pas toutes les
# constructions possibles. Recherche bornée de deux actions expirantes.
FAMILLES_INSTITUT = {'Bricolage','Bescods','Institut Ambas','Institut Firaks',
                     'Institut Ivits','Institut Moweyds'}
MAX_RENONCEMENT_BRANCHES = 4
MAX_RENONCEMENT_SUITES = 6

def cle_expiration(groupe,coup,manche):
    if coup['passe']:
        return None
    if groupe in FAMILLES_INSTITUT:
        return ('faction',0)
    if groupe=='Académie' and not coup['construction']:
        return ('academie',0)
    if coup['tech_utilisee']:
        return ('technologie',coup['tech_utilisee'])
    if coup['action']:
        return ('partagee' if ('action',coup['action']) in coup['conflits'] else 'personnelle',coup['action'])
    if manche==6:
        return ('fin',groupe)
    return None

def potentiel_anneau(position,pid,coup):
    """Petit proxy de potentiel structurel non réalisé, pas des PV acquis."""
    if not coup.get('anneau'):
        return 0
    q,r=map(str,coup['anneau'])
    case=position['map'][q][r]
    if not any(str(b['playerId'])==pid and not b.get('isPartOfFed')
               for b in case['buildings'] if b['buildingId']>=4):
        return 0
    anneaux=sum(bool(b.get('hasRing')) for row in position['map'].values()
                for h in row.values() for b in h['buildings'] if str(b['playerId'])==pid)
    manque=max(0,6-anneaux-(6-position['board']['roundNum']))
    return .6 if manque else .3

def gain_bricolage_expirant(position,pid):
    """Gain gratuit certain, exprimé en ressources, sans recherche imbriquée."""
    p=position['players'][pid]
    if p['raceId']!=15 or a_passe(p) or p['buildings']['9'] or p['hasUsedPiAction']:
        return {}
    actions=position['board'].get('usedActions',[])
    if len(actions)<=45 or actions[45]:
        return {}
    tile=p.get('activeTinkerTokenId',0)
    if tile==5:
        return {'connaissance':min(3,max(0,15-p['knowledge']))}
    if tile in (3,6):
        return {'qic':1 if tile==3 else 2}
    return {}


def renoncement_immediat(position,details,notes):
    """Plancher léger, applicable à tous les modes, sans explorer de branches."""
    passages=notes.get('Passer',{})
    pid=str(position['gamestate']['active_player'])
    modele=Evaluation.position(position,pid)
    reserve=Reserve.joueur(position['players'][pid])
    gains=gain_bricolage_expirant(position,pid)
    perte=max(0,modele.ressources(reserve.changer(**gains))-modele.ressources(reserve))
    if not any(gains.values()):
        return
    brico=[notes.get(g,{}).get(l) for (g,l),c in details.items()
           if g=='Bricolage' and c.get('gains') and not any(c['cout'])]
    brico=[n for n in brico if n is not None]
    if not brico:
        return
    for n in brico:
        n['gain_irrevocable']=dict(gains)
    for n in passages.values():
        n['renoncement_certain']={'penalite':round(perte,2),'gains':gains,'action':'Bricolage','irrevocable':True}
        n['passage_deconseille']=True
        n['score']=round(n['score']-perte,2)
        n['priorite']=round(n.get('priorite',n['score']+perte)-perte,2)


def renoncement(position,details,notes,cibles_accessibles):
    from time import monotonic
    passages=notes.get('Passer',{})
    if not passages:
        return
    manche=position['board']['roundNum']
    pid=str(position['gamestate']['active_player'])
    debut=monotonic()
    def expire():
        return monotonic()-debut>2
    def libelle(g,l):
        return g+' · '+l.split(' · +')[0]
    premiers=[]
    for (g,l),c in details.items():
        cle=cle_expiration(g,c,manche)
        n=notes.get(g,{}).get(l)
        if not cle or not n or c['incomplet']:
            continue
        net=n['score']-n.get('delta_suite',0)
        if c.get('anneau'):
            net+=max(potentiel_anneau(position,pid,c),n.get('delta_suite',0))
        if net>0:
            premiers.append((net,g,l,c,cle))
    premiers.sort(key=lambda x:-x[0])
    meilleur=0
    retenus=[]
    cles=set()
    branches=[]
    for net,g,l,c,cle in premiers:
        if cle in cles:
            continue
        cles.add(cle)
        branches.append((net,g,l,c,cle))
        if net>meilleur:
            meilleur,retenus=net,[libelle(g,l)]
        if len(branches)>=MAX_RENONCEMENT_BRANCHES:
            break
    for net,g,l,c,cle in branches:
        if expire():
            break
        resultat=appliquer(position,g,c)
        if not resultat:
            continue
        apres=resultat[0]
        if apres['gamestate']['name']!='statePlayerTurn':
            continue
        options={}
        analyze(apres,options,ignorer_alliances=True)
        avant=sum(valeur(apres,pid))
        candidats=[]
        for (g2,l2),c2 in options.items():
            cle2=cle_expiration(g2,c2,manche)
            if not cle2 or cle2==cle or c2['incomplet']:
                continue
            rapide=estimation_renoncement(c2)
            candidats.append((rapide,g2,l2,c2))
        for _,g2,l2,c2 in sorted(candidats,key=lambda x:-x[0])[:MAX_RENONCEMENT_SUITES]:
            if expire():
                break
            essai=appliquer(apres,g2,c2)
            if not essai:
                continue
            gain=sum(valeur(essai[0],pid))-avant+potentiel_anneau(apres,pid,c2)
            if any(k in cibles_accessibles for k in c2['conflits']):
                gain*=.5
            if gain>0 and net+gain>meilleur:
                meilleur,retenus=net+gain,[libelle(g,l),libelle(g2,l2)]
    for n in passages.values():
        deja=max(0,-n.get('delta_suite',0))
        perte=penalite_renoncement(meilleur,deja+n.get('renoncement_certain',{}).get('penalite',0))
        n['renoncement']={'valeur':round(meilleur,2),'deja_compte':round(deja,2),
                          'penalite':perte,'actions':retenus,'limite':expire(),
                          'avant':n.get('priorite',n['score'])}
        n['priorite']=round(n.get('priorite',n['score'])-perte,2)
        n['score']=round(n['score']-perte,2)


def cibles_initiative(etat,c):
    clefs={k for k in c['conflits'] if k[0] in
           ('action','technologie avancée','niveau 5','artefact')}
    if c['alliance']:
        t=c['tuile']
        board=etat['board']
        stock=board['availFedTokens']
        offres=sum(s.get('availFedTokenId')==t for s in
                   (board.get('lostFleet') or {}).get('ships',[]))
        if (stock[t] if t<len(stock) else 0)+offres==1:
            clefs.add(('tuile Alliance',t))
    return frozenset(clefs)


def reponses_initiative(etat,choix,cible):
    """Ne rejouer que les réponses susceptibles de retirer la première ouverture."""
    menaces={}
    for (g,l),c in choix.items():
        prises=cibles_initiative(etat,c)
        if not cible.isdisjoint(prises) and prises not in menaces and appliquer(etat,g,c):
            menaces[prises]=g+' · '+l
    return menaces


def classer_ouvertures(etat,pid,choix,rapide,prises_possibles):
    """Rang exact ou liste vide si aucune prise adverse ne peut donner de bonus."""
    avant=sum(valeur(etat,pid))
    candidats=[(g,l,c) for (g,l),c in choix.items() if not c['passe']]
    if rapide:
        candidats.sort(key=lambda t: estimation_initiative(t[2]),reverse=True)
        candidats=candidats[:8]

    def rejouer(i,*,minorer=False):
        g,l,c=candidats[i]
        essai=appliquer(etat,g,c,minorer_pose=True) if minorer else appliquer(etat,g,c)
        if essai:
            return sum(valeur(essai[0],pid))-avant,cibles_initiative(etat,c),g+' · '+l

    calcules={}
    if rapide and etat['players'][pid]['research'][2]==4:
        # Uniquement les poses qui terminent l'action, sans autre bonus à résoudre.
        poses=[i for i,(_,_,c) in enumerate(candidats)
               if c['piste']==2 and c['tech']!=40 and not c['tuile']]
        if poses:
            # Sur-ensemble des menaces : même les offres non rejouables sont incluses.
            menaces=set(prises_possibles())
            if all(cibles_initiative(etat,candidats[i][2]).isdisjoint(menaces) for i in poses):
                calcules={i:rejouer(i) for i in range(len(candidats)) if i not in poses}
                plafond=max([0]+[r[0] for r in calcules.values() if r])
                # Les alliances départagent les sites, mais seule la pose est jouée.
                # Si même sa pire issue domine, le gagnant est forcément hors concurrence.
                for i in poses:
                    borne=rejouer(i,minorer=True)
                    if borne and borne[0]>plafond:
                        return []
    rang=[(0,frozenset(),'Conserver ses ressources')]
    for i in range(len(candidats)):
        resultat=calcules[i] if i in calcules else rejouer(i)
        if resultat:
            rang.append(resultat)
    return sorted(rang,key=lambda e:-e[0])


def prises_adverses(actions,actifs,disponibles,booster):
    for j in actifs:
        for b in disponibles:
            if b!=booster:
                adverse,offres=actions(j,b)
                for offre in offres.values():
                    yield from cibles_initiative(adverse,offre)


def comparer_initiative(position,details,notes,rapide=False,progression=None):
    """Valoriser la première ouverture disputée, puis comparer les plans de pose Moweyds."""
    from functools import lru_cache
    from notation import ordre_adverse, statut_adverse

    groupe='Institut Moweyds'
    anneaux=notes.get(groupe,{})
    passages=notes.get('Passer',{})
    if not passages:
        return
    pid=str(position['gamestate']['active_player'])
    derniere=position['board']['roundNum']==6
    actifs=[j for j,p in ordre_adverse(position) if statut_adverse(p)=='peut jouer']
    premier=not position.get('passOrder') and not any(
        statut_adverse(p)=='a passé' for j,p in position['players'].items() if j!=pid)
    ordre_expose=bool(actifs and premier and not derniere)
    if not ordre_expose and not anneaux:
        return
    # Une projection sans revenu exporté utilise seulement le revenu connu du booster.
    income=position.get('income') or {}

    @lru_cache(None)
    def ouverture(j,booster):
        etat={**position,'gamestate':{**position['gamestate'],'active_player':j}}
        if not income.get(j):
            etat['income']={**income,j:[0,0,0,0,[],[],[],0]}
        return prochaine_manche(etat,j,booster,ZERO)

    @lru_cache(None)
    def valeur_booster(booster):
        if derniere:
            return 0
        etat=ouverture(pid,booster)
        # Revenu à la prochaine ouverture et PV du prochain passage à plateau constant.
        return sum(valeur(etat,pid))+points_passage(etat,pid) * (etat['board']['roundNum']!=6)

    @lru_cache(None)
    def actions(j,booster):
        etat=ouverture(j,booster)
        choix={}
        analyze(etat,choix,ignorer_alliances=rapide)
        return etat,choix

    @lru_cache(None)
    def reponses(j,booster,cible):
        return reponses_initiative(*actions(j,booster),cible)

    def initiative(booster):
        etat,choix=actions(pid,booster)
        def prises_possibles():
            return prises_adverses(actions,actifs,disponibles,booster)
        rang=classer_ouvertures(etat,pid,choix,rapide,prises_possibles)
        if not rang:
            return None
        gain,cible,label=rang[0]
        if not cible:
            return None
        meilleur_ecart=0
        resultat=None
        # Un seul coup adverse peut retirer plusieurs cibles (action, tuile et sommet).
        for j in actifs:
            for b in disponibles:
                if b==booster:
                    continue
                for prises,menace in reponses(j,b,cible).items():
                    secours,_,repli=next(e for e in rang if e[1].isdisjoint(prises))
                    ecart=round(gain-secours,2)
                    if ecart>meilleur_ecart:
                        meilleur_ecart=ecart
                        resultat=dict(coup=label,repli=repli,gain=round(gain,2),
                                      secours=round(secours,2),ecart=ecart,bonus=round(ecart*.5,2),
                                      rival=position['players'][j].get('name') or j,
                                      menace=menace,booster_adverse=b)
        return resultat

    choix_passage={}
    for label,n in passages.items():
        c=details['Passer',label]
        direct=appliquer(position,'Passer',c)
        if direct:
            choix_passage[c['booster_suivant']]=(c,n,direct[0])
    if not choix_passage:
        return
    disponibles=tuple(choix_passage)
    if ordre_expose:
        for i,(b,(_,n,_)) in enumerate(choix_passage.items(),1):
            if progression:
                progression(f'Comparaison de l’initiative · booster {b} ({i}/{len(disponibles)})…')
            info=initiative(b)
            if info:
                n['initiative']=info
                n['priorite']=round(n.get('priorite',n['score'])+info['bonus'],2)
    if not anneaux:
        return
    # Chaque adversaire peut continuer ou prendre une tuile et libérer la sienne.
    scenarios=[(disponibles,())]
    if not derniere:
        for j in actifs:
            rendu=position['players'][j]['boosterId']
            suivants=[]
            for stock,prises in scenarios:
                for b in stock:
                    reste=tuple(t for t in stock if t!=b)
                    suivants.append((reste+((rendu,) if rendu in BOOST else ()),prises+((j,b),)))
            scenarios+=suivants

    meilleur=max(valeur_booster(b) for b in disponibles)
    pire=None
    for stock,prises in scenarios:
        if not stock:
            continue
        options=[(b,valeur_booster(b)) for b in stock]
        repli,valeur_repli=max(options,key=lambda item:item[1])
        if pire is None or valeur_repli<pire[0]:
            pire=(valeur_repli,repli,prises)
    valeur_repli,repli,prises=pire
    perte=max(0,meilleur-valeur_repli)
    commun=dict(repli=repli,prises=[dict(joueur=position['players'][j].get('name') or j,
                                         pris=b,rendu=position['players'][j]['boosterId']) for j,b in prises],
                ordre_expose=ordre_expose,
                perte=round(perte,2),derniere=derniere)
    for b,(c,n,_) in choix_passage.items():
        # Conserver le niveau du meilleur booster ; les autres perdent leur écart marginal.
        n['priorite']=round(n.get('priorite',n['score'])-(meilleur-valeur_booster(b)),2)
        n['comparaison_anneau']={**commun,'booster':b,'ecart_booster':round(meilleur-valeur_booster(b),2)}
    for label,n in anneaux.items():
        c=details[groupe,label]
        essai=appliquer(position,groupe,c)
        if not essai:
            continue
        apres=essai[0]
        meilleur_plan=None
        for b,(passage,note,direct) in choix_passage.items():
            suite=appliquer(apres,'Passer',passage)
            if not suite:
                continue
            gain=sum(valeur(suite[0],pid))-sum(valeur(direct,pid))
            potentiel=potentiel_anneau(position,pid,c) if not derniere else 0
            # Les PV de passage sont déjà présents de part et d'autre. Les bonus
            # de suite/alliance restent sur la ligne de l'anneau, hors de ce plan.
            risque=max(0,valeur_booster(b)-valeur_repli)
            priorite=note['priorite']-note.get('initiative',{}).get('bonus',0)+gain+potentiel-risque
            if meilleur_plan is None or priorite>meilleur_plan[0]:
                meilleur_plan=(priorite,b,gain,potentiel)
        if meilleur_plan:
            priorite,b,gain,potentiel=meilleur_plan
            # À valeur égale, préférer la pose gratuite au passage.
            plan=round(priorite,2)
            if plan==choix_passage[b][1]['priorite'] and gain+potentiel>=0 and valeur_booster(b)<=valeur_repli+1e-8:
                plan+=.01
            avant=n.get('priorite',n['score'])
            n['priorite']=max(avant,round(plan,2))
            n['comparaison_anneau']={**commun,'booster':b,'gain':round(gain,2),
                                     'potentiel':potentiel,'plan':round(plan,2),'avant':avant}
