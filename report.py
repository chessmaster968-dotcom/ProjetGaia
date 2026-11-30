"""Comparaison bornée au premier tour de la manche suivante, à carte adverse fixe."""
from dataclasses import replace
from analyse import analyze
from boosters import BOOSTERS
from conversions import Reserve
from factions import qic_income
from objectifs import compteurs, EFFETS, gains_technologie, REVENUS_TECH
from puissance import revenus
from sequences import appliquer, valeur

# BGA fournit le revenu du plateau sans le booster de la nouvelle manche.
# Crédits, minerai, connaissances, QIC, charge, nouveaux jetons, PV.
BOOST = {1:(2,0,0,0,0,0),2:(0,0,0,0,2,0),3:(0,1,1,0,0,0),
         4:(0,1,0,0,0,2),5:(2,0,0,1,0,0),6:(0,1,0,0,0,0),
         7:(0,1,0,0,0,0),8:(0,0,1,0,0,0),9:(0,0,0,0,4,0),
         10:(4,0,0,0,0,0),11:(0,1,0,0,0,0),12:(0,1,0,0,0,0),
         13:(3,0,0,0,0,0),14:(0,0,0,0,2,0)}
UNITES=('crédits','minerai','connaissance','QIC','charge','jeton','PV')
ZERO=(0,)*7
MAX_CANDIDATS=4


def revenu_piste(board,piste,n):
    if piste==6:
        return (0,0,n if n<5 else 0,0,0,0,0)
    if piste!=5 or n in (0,5):
        return ZERO
    standard=[(2,0,1),(2,1,2),(3,1,3),(4,2,4)]
    pv=0
    if board.get('config',{}).get('lostFleet') and n>=3:
        alternatif=(board.get('lostFleet') or {}).get('economyResearch')
        standard[2:]=[(3,1,0),(4,2,0)] if alternatif else [(2,1,3),(2,2,2)]
        pv=int(bool(alternatif))
    cr,ore,charge=standard[n-1]
    return cr,ore,0,0,charge,0,pv


def variation_revenu(position,p,coup):
    variation=list(ZERO)
    piste=coup['piste']
    if piste:
        n=p['research'][piste]
        variation=[b-a for a,b in zip(revenu_piste(position['board'],piste,n),
                                      revenu_piste(position['board'],piste,n+1))]
    for tid,signe in ((coup['tech'],1),(coup['cover'],-1)):
        ore,cr,k,charge=REVENUS_TECH.get(tid,(0,0,0,0))
        for i,v in enumerate((cr,ore,k,0,charge)):
            variation[i]+=v*signe
    if coup['construction']:
        (q,r),batiment=coup['construction']
        case=position['map'][str(q)][str(r)]
        pid=str(position['gamestate']['active_player'])
        ancien=next((b['buildingId'] for b in case['buildings'] if str(b['playerId'])==pid),0)
        stock=p['buildings']
        for piece,signe in ((ancien,-1),(batiment,1)):
            if piece<4:
                continue
            # Rang de la pièce que l'on sort du plateau ou que l'on y remet.
            rang={4:8,5:4,6:3,7:1,8:1}[piece]-stock[str(piece)]+int(signe==1)
            if piece==4:
                variation[1]+=signe*int(rang!=3)
            elif piece==5 and p['raceId']!=12:
                variation[0]+=signe*(3,4,4,5)[rang-1]
            elif piece==6 and p['raceId']==12:
                variation[0]+=signe*(3,4,5)[rang-1]
            elif piece==6 and p['raceId']==13:
                variation[4]+=signe*2
            elif piece in (5,6,7):
                variation[2]+=signe*((3 if p['raceId']==14 else 2) if piece==7 else 1)
    return tuple(variation)


def points_passage(position,pid):
    p=position['players'][pid]
    _,m=compteurs(position,pid)
    tuile=BOOSTERS.get(p.get('boosterId'))
    m.update({'planètes Gaia colonisées':m['Gaia'],'types de planètes colonisés':m['types'],
              'secteurs de l’espace lointain colonisés':m['secteurs lointains'],
              'gaiaformeurs':p['numAvailGaiaformers']+p.get('numGaiaformersInGaiaArea',0)
              +sum(b['buildingId']==2 and str(b['playerId'])==pid for row in position['map'].values()
                   for h in row.values() for b in h['buildings'])})
    return (tuile.taux*m[tuile.compteur] if tuile and tuile.compteur else 0)+sum(
        gains_technologie(t['techId'],'passage',m)['PV'] for t in p['techs']
        if not t.get('isCovered') and EFFETS.get(t['techId'],('',))[0]=='passage')


def prochaine_manche(position,pid,booster,variation):
    p=position['players'][pid]
    cr,ore,k,q,charges,jetons,directs,*pv=position['income'][pid]
    bc,bo,bk,bq,bcharge,bjetons=BOOST[booster]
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
    terriens=p['raceId']==1
    bols=replace(bols,gaia=0,i=bols.i+(0 if terriens else bols.gaia),
                 ii=bols.ii+(bols.gaia if terriens else 0),pierre=1 if bols.pierre==0 else bols.pierre)
    joueur=bols.appliquer(p)
    joueur.update(gold=reserve.credits,ore=reserve.minerai,knowledge=reserve.connaissance,qic=reserve.qic,
                  score=p['score']+points_passage(position,pid)+(pv[0] if pv else 0)+dpv,
                  boosterId=booster,hasPassed=0,hasUsedAcademyAction=0,hasUsedPiAction=0,
                  techs=[{**t,'isActionUsed':0} for t in p['techs']])
    board=position['board']
    return {**position,'board':{**board,'roundNum':board['roundNum']+1,'usedActions':[0]*len(board['usedActions'])},
            'players':{**position['players'],pid:joueur}}


def meilleure_ouverture(position,pid,cibles_accessibles):
    choix={}
    analyze(position,choix,ignorer_alliances=True)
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
            c,o,k,q,*_=coup['cout']
            estimation=coup['pv']+coup['pv_fin']+coup['recherche']-.3*c-.75*o-.8*k-1.1*q
            constructions.append((estimation,groupe,label,coup))
    for groupe,label,coup in personnels+[item[1:] for item in sorted(constructions,key=lambda x:-x[0])[:4]]:
        resultat=appliquer(position,groupe,coup)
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


def comparer(position,details,notes,cibles_accessibles):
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
                             str(j.get('hasPassed')).lower() in ('1','true')
                             for ident,j in position['players'].items() if ident!=pid)))
        if cible_exposee or note.get('menaces') or (coup['piste'] and p['research'][coup['piste']]==4):
            info['limite']='Une cible disputée ou un sommet de recherche peut être pris avant ton retour.'
            continue
        if not (position.get('income') or {}).get(pid):
            info['limite']='Revenus absents de cet export.'
            continue
        if (p['power'][0] and p['raceId'] in (1,14)) or p.get('numGaiaformersInGaiaArea') or p['raceId']==15:
            info['limite']='Un choix de faction ou un retour de gaiaformeur intervient entre les manches.'
            continue
        candidats.append((note['score'],groupe,label,coup,note))
    passages=notes.get('Passer',{})
    if not candidats or not passages:
        return
    depart={}
    for label in passages:
        booster=details['Passer',label]['booster_suivant']
        if booster in BOOST:
            depart[label]=(booster,prochaine_manche(position,pid,booster,ZERO))
    compares=0
    for _,groupe,label,coup,note in sorted(candidats,key=lambda x:-x[0]):
        info=note['report']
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
        diff=coup['bonus_suivant']-coup['bonus_manche']
        for passage,(booster,apres_passage) in depart.items():
            tard=appliquer(apres_passage,groupe,{**coup,'pv':coup['pv']+diff})
            if not tard:
                continue
            debut=prochaine_manche(anticipe,pid,booster,variation)
            ouverture,action=meilleure_ouverture(debut,pid,cibles_accessibles)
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
