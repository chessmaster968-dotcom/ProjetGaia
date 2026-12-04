"""Évaluation des paiements et d'une suite alliance ou artefact."""
from dataclasses import replace
from functools import lru_cache
from itertools import islice

from factions import a_passe, poser_anneau, terraforming
from evaluation import Evaluation, valeur_action_academie, potentiel_flotte, poids_objectifs, points_coup, score_initial
from actions import variation_revenu
from analyse import analyze, distance, NAVIGATION_RANGE
from conversions import Conversions


def preparer_academie(position, details):
    """Potentiel géographique conditionnel des emplacements légaux de l'institut."""
    if 8 not in position['board']['endGameBonus']:
        return {}
    emplacements={c['construction'][0] for (g,_),c in details.items()
                  if g in ('Institut','Placement initial') and c['construction'] and c['construction'][1]==9}
    if not emplacements:
        return {}
    pid=str(position['gamestate']['active_player'])
    p=position['players'][pid]
    cases=[h for ligne in position['map'].values() for h in ligne.values()]
    colonies={(h['q'],h['r']):b['buildingId'] for h in cases for b in h['buildings']
              if str(b['playerId'])==pid and b['buildingId']>=4}
    if any(b in (7,8) for b in colonies.values()) or not any(p['buildings'][k] for k in ('7','8')):
        return {}
    bescods=p['raceId']==12
    etapes={4:2 if bescods else 3,5:1 if bescods else 2}
    if not bescods:
        etapes[6]=1
    noms={4:'mine',5:'comptoir',6:'laboratoire'}
    portee=NAVIGATION_RANGE[p['research'][2]]+int(any(t['techId']==41 and not t.get('isCovered') for t in p['techs']))
    origines=[h for h in cases if any(str(b['playerId'])==pid and b['buildingId']>=3 for b in h['buildings'])]
    manche=max(1,position['board']['roundNum'])
    resultat={}
    for xy in emplacements:
        institut=position['map'][str(xy[0])][str(xy[1])]
        meilleur=dict(bonus=0,distance=0,site=None)
        for h in cases:
            site=(h['q'],h['r'])
            if site==xy or h['planetType']==10:
                continue
            bat=colonies.get(site)
            acces=1
            if bat in etapes:
                if p['raceId']==2 and any(str(b['playerId'])!=pid for b in h['buildings']):
                    continue
                actions=etapes[bat]
                type_site=noms[bat]
            elif not h['buildings'] and 1<=h['planetType']<=8:
                actions=1+etapes[4]
                type_site='planète à coloniser'
                trajet=min(distance(o,h) for o in [institut,*origines])
                surcout=max(0,(trajet-portee+1)//2)
                terrain=h['planetType']
                terra=3 if p['raceId'] in (15,17) and terrain<=7 and not p.get('terraBoard') else terraforming(p,terrain)
                gaia=(2 if p['raceId'] in (15,16,18) else 1) if terrain==8 else 0
                acces=1/(1+.25*(surcout+terra+gaia))
            else:
                continue
            ecart=distance(institut,h)
            # Une chaîne longue pèse moins, surtout à l'approche du décompte.
            horizon=min(1,(7-manche)/actions)
            bonus=round(.5*ecart*acces*horizon/actions,2)
            if bonus>meilleur['bonus']:
                meilleur=dict(bonus=bonus,distance=ecart,site=site,batiment=type_site,actions=actions)
        resultat[xy]=meilleur
    return resultat


def noter_planete_perdue(position, details):
    from sequences import appliquer
    from evaluation import evaluation
    from objectifs import objectifs_fin

    pid = str(position['gamestate']['active_player'])
    def meilleure_alliance(etat, valeur):
        choix = {}
        analyze(etat, choix, alliances_seules=True)
        gain, suite = 0, None
        for (groupe, label), effet in choix.items():
            resultat = appliquer(etat, groupe, effet)
            if resultat:
                delta = evaluation(resultat[0], pid) - valeur
                if delta > gain:
                    gain = delta
                    suite = dict(coup=label, satellites=len(effet['satellites']),
                                 manche=effet['bonus_manche'])
        return gain, suite

    def rang(obj):
        valeurs = obj['compteurs']
        return 1 + sum(n > valeurs[pid] for n in valeurs.values())

    base = evaluation(position, pid)
    reference, _ = meilleure_alliance(position, base)
    objectifs = objectifs_fin(position)
    notes = {}
    for (groupe, label), effet in details.items():
        resultat = appliquer(position, groupe, effet)
        if resultat is None:
            continue
        etat = resultat[0]
        valeur = evaluation(etat, pid)
        gain, suite = meilleure_alliance(etat, valeur)
        evolution = [dict(nom=b['objectif'], avant=rang(a), apres=rang(b),
                          compteur=[a['compteurs'][pid], b['compteurs'][pid]],
                          points=[a['pv'][pid], b['pv'][pid]])
                     for a,b in zip(objectifs, objectifs_fin(etat))]
        notes[label] = dict(score=round(valeur-base+gain-reference, 2), pv=effet['pv'], detail_pv=effet.get('detail_pv',{}),
                            perdue=dict(manche=effet['bonus_manche'], objectifs=evolution,
                                        alliance=suite, gain=round(gain-reference, 2)))
    return {'Planète perdue': notes}


def noter(position, diagnostics, coups_disponibles=None, details=None, rapide=False, progression=None):
    if details is None:
        details = {}
    coups = analyze(position, details, diagnostics)
    if coups_disponibles is not None:
        coups_disponibles(coups)
    if position['gamestate']['name']=='statePlaceLost':
        return coups, noter_planete_perdue(position, details)
    potentiel=preparer_academie(position,details)
    if potentiel and position['gamestate']['name'] in ('stateSetupPlacePI','stateSetupPlaceMine'):
        placements={}
        for (g,l),c in details.items():
            if c['construction'] and c['construction'][0] in potentiel:
                info=potentiel[c['construction'][0]]
                placements[l]={'score':info['bonus'],'potentiel_ip':info,'placement_initial':True}
        return coups,{'Placement initial':placements}
    if position['gamestate']['name'] != 'statePlayerTurn':
        return coups, {}
    joueur = position['players'][str(position['gamestate']['active_player'])]
    flotte = bool(position['board'].get('config', {}).get('lostFleet'))
    manche = position['board']['roundNum']
    moteur = Conversions(joueur, flotte)
    depart = moteur.depart

    def stock(reserve):
        b = reserve.bols
        return b.i + b.ii + b.iii + b.gaia + int(b.pierre >= 0)

    estimation = Evaluation.position(position,str(position['gamestate']['active_player']))
    valeur = estimation.total
    pid_flotte=str(position['gamestate']['active_player'])
    @lru_cache(maxsize=256)
    def option_flotte(vaisseau,reserve):
        return potentiel_flotte(position,pid_flotte,explorer=vaisseau,reserve=reserve)

    def effets(reserve, coup):
        b = reserve.bols
        b = replace(b, i=b.i+coup['jetons_i'], iii=b.iii+coup['jetons_iii'],
                    pierre=0 if coup['pierre_gaia'] else b.pierre)
        return replace(reserve.changer(**coup['gains']), bols=b)

    poids_fin = poids_objectifs(manche)

    def points(coup):
        return points_coup(coup,manche)

    @lru_cache(maxsize=384)
    def paiements(reserve, cout, gaia, nombre, garder_pierre=False):
        conversions = moteur._replace(depart=reserve)
        return tuple(islice(conversions.paiements(cout, gaia, garder_pierre), nombre))

    suites = [(label,coup) for (_,label),coup in details.items()
              if (coup['alliance'] or coup['artefact']) and not coup['incomplet']]

    @lru_cache(maxsize=256)
    def alliances_apres(reserve, amelioration, tech, cover, piste):
        (q,r), niveau = amelioration
        q,r = str(q),str(r)
        pid = str(position['gamestate']['active_player'])
        carte = position['map']
        case = carte[q][r]
        pieces = [dict(b) for b in case['buildings']]
        propre = next(b for b in pieces if str(b['playerId']) == pid and b['buildingId'] >= 4)
        ancien = propre['buildingId']
        propre['buildingId'] = niveau
        joueur_apres = reserve.bols.appliquer(joueur)
        joueur_apres.update(gold=reserve.credits, ore=reserve.minerai, knowledge=reserve.connaissance,
                            qic=reserve.qic, numAvailGaiaformers=reserve.gaiaformeurs)
        stock_batiments = dict(joueur['buildings'])
        stock_batiments[str(ancien)] += 1
        stock_batiments[str(niveau)] -= 1
        joueur_apres['buildings'] = stock_batiments
        joueur_apres['research'] = list(joueur['research'])
        if piste:
            joueur_apres['research'][piste] += 1
        if tech:
            joueur_apres['techs'] = [{**t,'isCovered':1} if t['techId']==cover else t
                                     for t in joueur['techs']]
            joueur_apres['techs'].append({'techId':tech,'isCovered':0,'isActionUsed':0})
        cartes = {**carte,q:{**carte[q],r:{**case,'buildings':pieces}}}
        joueurs = {**position['players'],pid:joueur_apres}
        effets = {}
        analyze({**position,'map':cartes,'players':joueurs},effets,alliances_seules=True)
        return [(label,coup) for (_,label),coup in effets.items() if not coup['incomplet']]

    @lru_cache(None)
    def alliances_anneau(cible):
        pid=str(position['gamestate']['active_player'])
        projections={}
        analyze({**position,'map':poser_anneau(position,pid,cible)},projections,alliances_seules=True)
        return [(label,coup) for (_,label),coup in projections.items() if not coup['incomplet']]

    def suite(reserve, premier=None, reference=False):
        meilleur = (0, '')
        candidats=suites
        if not rapide and premier is not None and premier['amelioration'] and not reference:
            nouvelles=alliances_apres(reserve,premier['amelioration'],premier['tech'],premier['cover'],premier['piste'])
            candidats=[(label,coup) for label,coup in suites if not coup['alliance']]+nouvelles
        if not rapide and premier and premier.get('anneau') and not reference:
            candidats=[option for option in suites if not option[1]['alliance']]+alliances_anneau(premier['anneau'])
        for label,coup in candidats:
            if premier is not None and (
                (not reference and not (premier['amelioration'] and coup['alliance'])
                 and coup['lieux'] & premier['lieux'])
                or (coup['artefact'] and coup['artefact']==premier['artefact'])
                or (coup['alliance'] and premier['alliance'])
            ):
                continue
            # Une variation de rang déjà créditée au premier coup n'est pas
            # créditée une seconde fois dans cette projection à carte fixe.
            credit = points(coup)
            if premier is not None and not reference:
                credit -= poids_fin*int(not (premier['amelioration'] and coup['alliance']))*min(max(0,coup['pv_fin']+coup.get('correction_distance',0)),max(0,premier['pv_fin']+premier.get('correction_distance',0)))
            if credit<=0:
                continue
            for _,fin in paiements(reserve,coup['cout'],False,1):
                net = credit + valeur(effets(fin,coup))-valeur(reserve)
                if net>meilleur[0]:
                    meilleur = (net,label)
        return meilleur

    from report import comparer, tresorerie, renoncement, comparer_initiative, renoncement_immediat
    notes = {}
    for index,(cle,coup) in enumerate(details.items(),1):
        if progression and (index==1 or index%5==0):
            progression(f'Notation initiale : {index}/{len(details)}')
        reference,reference_label = (0,'') if rapide else suite(depart,coup,reference=True)
        valeur_academie=0.0
        if cle[0]=='Académie':
            if coup.get('construction'):
                _,cote=coup['construction']
                if manche<6:
                    variation=variation_revenu(position,joueur,{**coup,'tech':0,'cover':0,'piste':0,'artefact':None})
                    valeur_academie+=sum(v*c for v,c in zip(variation[:4],(.3,.75,.8,1.1)))
                if cote==8:
                    futur={**joueur,'buildings':{**joueur['buildings'],'8':0}}
                    valeur_academie+=valeur_action_academie(futur,manche)-valeur_action_academie(joueur,manche)
            else:
                futur={**joueur,'hasUsedAcademyAction':1}
                valeur_academie+=valeur_action_academie(futur,manche)-valeur_action_academie(joueur,manche)
        meilleur = None
        for chemin,paye in paiements(depart,coup['cout'],coup['vers_gaia'],2 if rapide else 6,coup['pierre_gaia']):
            apres = effets(paye,coup)
            apres = max((replace(apres,bols=apres.bols.charger(coup['charge'],ordre)[0])
                         for ordre in (True,False)), key=valeur)
            continuation,libelle = (0,'') if rapide or coup['passe'] or coup['incomplet'] else suite(apres,coup)
            immediate = 0 if coup['passe'] and manche==6 else points(coup)
            delta = valeur(apres)-valeur(depart)
            delta_suite = 0 if coup['incomplet'] else 0.65*(continuation-reference)
            revenu = estimation.revenu_technologie(coup['tech'])-estimation.revenu_technologie(coup['cover'])
            prime_flotte=0.0
            if cle[0]=='Explorer' and coup.get('vaisseau'):
                prime_flotte=option_flotte(coup['vaisseau'],apres)-option_flotte(None,depart)
            score = score_initial(immediate,delta,delta_suite,revenu,valeur_academie,prime_flotte)
            if meilleur is None or score>meilleur['score']:
                chemin_retenu, solde_retenu = chemin, paye
                credits_retenus = apres.credits
                meilleur = {'score':round(score,2),'revenu_tech':round(revenu,2), 'valeur_academie':round(valeur_academie,2), 'potentiel_flotte':round(prime_flotte,2), 'pv':coup['pv'], 'detail_pv':coup.get('detail_pv',{}), 'pv_fin':coup['pv_fin'], 'correction_distance':coup.get('correction_distance',0), 'projection_distance':coup.get('projection_distance'),
                           'recherche':coup['recherche'], 'ressources':round(estimation.ressources(apres)-estimation.ressources(depart),2),
                           'ressources_reference':round(estimation.ressources_reference(apres)-estimation.ressources_reference(depart),2),
                           'correction_ressources':round(estimation.correction_ressources(depart,apres),2),
                           'cycle':round(estimation.cycle(apres.bols,apres.minerai)-estimation.cycle(depart.bols,depart.minerai),2),
                           'cycle_info':{'manches':6-manche,'charge':estimation.charge,'nouveaux':estimation.nouveaux+estimation.directs,'multiplicateur':estimation.multiplicateur},
                           'stock_avant':stock(depart),'stock_apres':stock(apres),
                           'bols':apres.bols.description(),'suite':libelle,
                           'delta_suite':round(delta_suite,2),
                           'suite_reference':reference_label,'paiement':' → '.join(chemin) or 'Direct',
                           'incomplet':coup['incomplet'],
                           'charge_adverse':coup['charge_adverse'],
                           'conflits':coup['conflits']}
        if meilleur is not None:
            if cle[0]=='Institut' and coup['construction'] and coup['construction'][0] in potentiel:
                info=potentiel[coup['construction'][0]]
                avant,apres = coup.get('projection_distance') or (0,0)
                complement = max(0, info['bonus']-poids_fin*max(0,apres-avant))
                meilleur['potentiel_ip']={**info,'complement':complement}
                meilleur['score']=round(meilleur['score']+complement,2)
            projection=tresorerie(position,joueur,coup,credits_retenus,cle[0])
            if projection:
                meilleur['tresorerie']=projection
            if coup['acces_mine'] is not None:
                meilleur['mine']={'acces':coup['acces_mine'],'conversions':moteur.expliquer(chemin_retenu),
                                  'solde':solde_retenu.description(), 'qic_depart':depart.qic}
            notes.setdefault(cle[0],{})[cle[1]]=meilleur
    # Les critères restent actifs dans les deux modes. Seule la largeur
    # des recherches détaillées peut être réduite.
    renoncement_immediat(position,details,notes)
    if progression: progression('Analyse des menaces adverses…')
    cibles_accessibles=evaluer_urgence(position, notes)
    if progression: progression('Comparaison des reports…')
    comparer(position,details,notes,cibles_accessibles)
    if progression: progression('Contrôle des opportunités expirantes…')
    renoncement(position,details,notes,cibles_accessibles)
    if progression: progression('Comparaison de l’initiative…')
    comparer_initiative(position,details,notes,rapide=rapide)
    if rapide:
        diagnostics.append('Notation rapide : paiements échantillonnés et recherche approfondie bornée ; critères stratégiques actifs.')
    return coups,notes

def ordre_adverse(position):
    pid = str(position['gamestate']['active_player'])
    joueurs = position['players']
    ordre = [str(j) for j in (position.get('playerorder') or position.get('playerList') or joueurs)]
    if pid not in ordre:
        return []
    index = ordre.index(pid)
    return [(j,joueurs[j]) for j in ordre[index+1:]+ordre[:index] if j in joueurs]


def statut_adverse(p):
    if a_passe(p):
        return 'a passé'
    if any(str(p.get(k)).lower() in ('1','true') for k in ('eliminated','zombie')):
        return 'hors jeu'
    return 'peut jouer'


def evaluer_urgence(position, notes):
    menaces = {}
    cibles_accessibles = set()
    for adversaire,p in ordre_adverse(position):
        if statut_adverse(p) != 'peut jouer':
            continue
        etat = {**position,'gamestate':{**position['gamestate'],'active_player':adversaire}}
        details = {}
        options = analyze(etat, details, alliances_seules=False, ignorer_alliances=True)
        rang = []
        for groupe, variantes in options.items():
            for label, _, preparation in variantes:
                coup = details[groupe,label]
                if coup['passe']:
                    continue
                cibles_accessibles.update(coup['conflits'])
                c,o,k,q,pw,tokens,_ = coup['cout']
                cout = 0.3*c+0.65*o+0.7*k+q+0.22*pw+0.25*tokens
                valeur = (coup['pv']+coup['recherche']+(coup['pv_fin']+coup.get('correction_distance',0))-cout
                          + 0.4*sum(coup['gains'].values()))
                rang.append((label,coup,valeur,preparation=='direct'))
        rang.sort(key=lambda option: -option[2])
        if not rang:
            continue
        meilleur = rang[0][2]
        for label,coup,valeur,direct in rang:
            ecart = meilleur-valeur
            if ecart>5:
                break
            poids = (1-ecart/6)*(1 if direct else 0.75)
            for conflit in coup['conflits']:
                par_joueur = menaces.setdefault(conflit,{})
                if adversaire not in par_joueur or poids>par_joueur[adversaire][0]:
                    par_joueur[adversaire]=(poids,p.get('name') or 'Joueur '+adversaire,label,direct)

    @lru_cache(maxsize=None)
    def repli(conflit):
        return max((n['score'] for n in toutes if conflit not in n['conflits']),default=0)

    toutes = [n for variantes in notes.values() for n in variantes.values()]
    for variantes in notes.values():
        for note in variantes.values():
            par_joueur = {}
            for conflit in note['conflits']:
                for j, menace in menaces.get(conflit,{}).items():
                    if j not in par_joueur or menace[0]>par_joueur[j][0][0]:
                        par_joueur[j]=(menace,conflit)
            risques = par_joueur.values()
            if not par_joueur:
                continue
            (poids,joueur,label,direct), (nature,cible) = max(risques,key=lambda item:item[0][0])
            note['menaces']=[dict(joueur=j,nature=n,cible=str(c),coup=l,direct=d)
                             for (_,j,l,d),(n,c) in risques]
            secours = repli((nature,cible))
            urgence = round(min(4,max(0,note['score']-max(0,secours))*poids*0.5),2)
            note.update(urgence=urgence,priorite=round(note['score']+urgence,2),
                        menace={'joueur':joueur,'nature':nature,'cible':str(cible),
                                'coup':label,'direct':direct})
    return cibles_accessibles
