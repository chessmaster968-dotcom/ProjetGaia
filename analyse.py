"""Gaia Project, analyseur v0.3. Python 3.10+. Sortie Markdown sur stdout.
Usage : python analyse.py coup61.json
Moteur multifaction, jeu de base et extension Flotte perdue.
Références : règles Capstone, client public BGA Gaia Project 260921-2211
(modules gpj-actions, map, bonusTiles, research, factions, ui).
"""
import json
import sys
from argparse import ArgumentParser
from itertools import islice
from conversions import Conversions
from bga import PHASES, lire_phase
from boosters import BOOSTERS, description as description_booster, points_passage
from collections import defaultdict
from dataclasses import replace
from puissance import Bols, reactions, revenus, charge_recherche
from pathlib import Path
from math import ceil
from objectifs import pv_sommet_gaia, evenements_mine, pv_action_mine, pv_declencheurs_technologies, pv_tech_gaia, bonus_manche, technologies, pistes, compteurs, types_colonises, gains_technologie, EFFETS, STANDARD, REVENUS_TECH, objectifs_fin, classement, distribution_distance, scenarios_distance, valeur_distance, prime_distance_securisee

TRACKS = ['Terraformation', 'Navigation', 'IA', 'Projet Gaia', 'Économie', 'Science']
GLEENS_FED_TOKEN = 7
ALLIANCE_RESOURCES = {2:{'qic':1},4:{'minerai':2},5:{'credits':6},6:{'connaissance':2},
    GLEENS_FED_TOKEN:{'minerai':1,'connaissance':1,'credits':2},14:{'minerai':2,'qic':1},
    15:{'credits':8},16:{'connaissance':4}}
ALLIANCE_REWARDS = {
    1: (12, ''), 2: (8, '1 QIC'), 3: (8, '2 jetons en bol I'),
    4: (7, '2 minerais'), 5: (7, '6 crédits'), 6: (6, '2 connaissances'),
    7: (0, '1 minerai, 1 connaissance et 2 crédits'), 10: (12, ''),
    11: (0, 'gagner une technologie'), 12: (0, 'mine bonus gratuite à portée illimitée, terraformation et accès Gaia à payer'),
    13: (0, 'mine bonus gratuite avec jusqu’à 3 étapes offertes, portée extensible en QIC'),
    14: (4, '2 minerais et 1 QIC'), 15: (8, '8 crédits'),
    16: (4, '4 connaissances'), 17: (7, '1 jeton en bol III et 2 jetons en bol I'),
}
ACTIONS_PARTAGEES = {
    'Mine avec 1 étape offerte':11, 'Mine avec 2 étapes offertes':12,
    'Mine via le Crépuscule':37, 'Mine via T. F. Mars':35, 'Astéroïde via Éclipse':36,
    'Projet Gaia via T. F. Mars':38, 'Laboratoire via Crépuscule':39,
    'Comptoir via Rébellion':40, 'Recherche via Éclipse':41,
    'Action QIC via T. F. Mars':31, 'Alliance via Crépuscule':30,
    'Technologie via Rébellion':34, 'Échange via Rébellion':33,
    'Technologie QIC':10, 'Alliance via QIC':7,
}
# Identifiants BGA des douze actions de La Flotte perdue.
# La navette personnelle sur le vaisseau est obligatoire (livret p. 10, action 6).
ACTIONS_VAISSEAUX = {30:18,31:16,32:15,33:17,34:17,35:16,
                      36:15,37:18,38:16,39:18,40:17,41:15}
# Extension p. 13, appendice II : action, bâtiment cible, coût complet.
AMELIORATIONS_VAISSEAUX = {
    'Comptoir via Rébellion': (40,5,(0,1,0,0,3,0,0)),
    'Laboratoire via Crépuscule': (39,6,(0,2,0,0,3,0,0)),
}

def recompense_qic_directe(groupe,fleet,joueur,metrics):
    """Base p.23 ; extension p.13-14 : tarifs et récompenses directes."""
    if groupe=='Action QIC':
        return (32 if fleet else 6,(0,0,0,2,0,0,0),(2 if fleet else 3)+metrics['types'],{}, {'action QIC':1})
    if not fleet:
        return None
    if groupe=='Action QIC via T. F. Mars':
        standard={int(t['techId']) for t in joueur['techs'] if int(t['techId']) in STANDARD}
        standard.update(int(t.get('coveredTechId') or 0) for t in joueur['techs'])
        return (ACTIONS_PARTAGEES[groupe],(0,0,0,2,0,0,0),2+len(standard & STANDARD),{}, {'action QIC':1})
    if groupe=='Échange via Rébellion':
        gains={'credits':2,('qic' if qic_income(joueur) else 'minerai'):1}
        return (ACTIONS_PARTAGEES[groupe],(0,0,2,0,0,0,0),0,gains,{})
    return None


# Cases communes de puissance : base p.23 ; numéros BGA et récompenses.
ACTIONS_PUISSANCE_DIRECTES = {
    1:(3,{},2,'Gagner 2 jetons I'), 2:(4,{'minerai':2},0,'Gagner 2 minerais'),
    3:(4,{'credits':7},0,'Gagner 7 crédits'), 4:(4,{'connaissance':2},0,'Gagner 2 connaissances'),
    5:(7,{'connaissance':3},0,'Gagner 3 connaissances'),
}


def recompense_action_simple(groupe,numero,joueur,metrics):
    """Base p.13/16/23/24 : coût, gains, jetons I, charge et libellé."""
    if groupe=='Puissance':
        if numero not in ACTIONS_PUISSANCE_DIRECTES:
            return None
        cout,gains,jetons,label=ACTIONS_PUISSANCE_DIRECTES[numero]
        return cout,gains.copy(),jetons,0,label
    if groupe=='Académie':
        bal=joueur['raceId']==10
        return 0,{'credits':4} if bal else {'qic':1},0,0,'Gagner 4 crédits' if bal else 'Gagner 1 QIC'
    if groupe!='Action technologique':
        return None
    if numero==9:
        return 0,{},0,4,'Charger 4 puissances'
    if numero not in (10,11,12):
        return None
    reward=gains_technologie(numero,'action',metrics)
    if 'QIC' in reward and not qic_income(joueur):
        reward['minerais']=reward.pop('QIC')
    unites={'QIC':'qic','crédits':'credits','connaissances':'connaissance','minerais':'minerai'}
    return 0,{unites[u]:v for u,v in reward.items()},0,0,' + '.join(f'{v} {u}' for u,v in reward.items())


def gains_recherche_immediats(piste,niveau,accepte_qic=True):
    """Base p.22 : ressources et jetons I du palier, hors tuile Alliance."""
    gains={}
    if piste==1 and niveau in (1,4):
        gains['minerai']=2
    qic=(1,1,2,2,4)[niveau-1] if piste==3 else int(piste==2 and niveau in (1,3))
    if qic:
        gains['qic' if accepte_qic else 'minerai']=qic
    if piste==5 and niveau==5:
        gains.update(minerai=3,credits=6)
    if piste==6 and niveau==5:
        gains['connaissance']=9
    return gains,3*int(piste==4 and niveau==2)


def jetons_alliance(tuile):
    return 2*int(tuile in (3,17)),int(tuile==17)


def prix_amelioration_vaisseau(groupe):
    cout=AMELIORATIONS_VAISSEAUX[groupe][2]
    return dict(o=cout[1],power=cout[4])

ACTIONS_QIC_BASE = frozenset((6,7,10))
ACTIONS_PERSONNELLES = {
    'Booster terraformation':13, 'Booster portée':14, 'Booster Projet Gaia':15,
    'Exploration Gleens':16, 'Exploration des Géants':17, 'Bricolage':45,
}
TERRAFORM_COST = (3,3,2,1,1,1)
NAVIGATION_RANGE = (1,1,2,2,3,4)
GAIA_COST = (0,6,6,4,3,3)
ECONOMY_INCOME = ('', '2 crédits et charge 1', '1 minerai, 2 crédits et charge 2',
                  '1 minerai, 3 crédits et charge 3', '2 minerais, 4 crédits et charge 4')
FLEET_ECONOMY_INCOME = {
    False: ('1 minerai, 2 crédits et charge 3', '2 minerais, 2 crédits et charge 2'),
    True: ('1 minerai, 3 crédits et 1 PV', '2 minerais, 4 crédits et 1 PV'),
}
PLANETS = ['Espace','Terra','Oxyde','Volcanique','Désert','Marais','Titane','Glace','Gaia']
from factions import secteur_nouveau, bonus_darkaniens, RECOMPENSES_BRICOLAGE, tuiles_bricolage, cohabitation_possible, conversions_gaia_terraniens, a_passe, NAMES, HOME, institute, terraforming, payment_solver, qic_income, federation_without_satellites, federations_with_satellites, structure_power, etendre_alliance, offres_charge_passive, bonus_geodens, bonus_lantides

def distance(a,b):
    dq,dr = a['q']-b['q'], a['r']-b['r']
    return max(abs(dq),abs(dr),abs(dq+dr))

def regrouper_traces_alliance(routes):
    """Éliminer uniquement les doublons exacts, pas les tracés de même coût."""
    return sorted({(tuple(sorted(batiments)), tuple(sorted(satellites)))
                   for batiments, satellites in routes})


def options_tech_construction(d,pid,construit):
    """Base p.13 : une amélioration sans tuile accessible reste possible.
    Clarification du concepteur BGG 36697000, 2021-01-09.
    Une action exclusivement technologique ne reçoit pas cette option.
    """
    offres=technologies(d,pid)[0]
    return offres or ([(None,None,[0])] if construit is not None else [])


def projeter_revenus(d,pid,p,board,fleet,race,add):
    """Lots importés et choix de début de manche, sans action de tour."""
    args=d['gamestate'].get('args') or []
    inc=d.get('income',{}).get(pid)
    if len(args)>=2 and all(isinstance(x,list) for x in args[:2]):
        # BGA presents only the lots still awaiting a decision.
        fins=revenus(Bols.joueur(p),args[0],args[1])
    elif inc:
        fins=revenus(Bols.joueur(p),inc[4],inc[5],sum(inc[6]) if len(inc)>6 else 0)
    else:
        fins=None
    if fleet and race==15 and not p.get('activeTinkerTokenId'):
        for tile in tuiles_bricolage(p,board):
            for etat in fins or (None,):
                add('Bricolage',f'Choisir la tuile {tile}',fins=[etat] if etat is not None else None,choix_bricolage=tile)
    elif fins:
        for etat in fins: add('Revenus','Percevoir',fins=[etat])
    else:
        raise ValueError('Lots de puissance des revenus absents de cet export')


def analyze(d, projections=None, diagnostics=None, alliances_seules=False, ignorer_alliances=False, ouverture=False, passage_seul=False):
    if d['gamestate'].get('name') not in PHASES:
        d=lire_phase(d)
    pid = str(d['gamestate']['active_player'])
    p = d['players'][pid]
    board = d['board']
    race=int(p['raceId'])
    if not 1 <= race < len(NAMES): raise ValueError('Faction inconnue')
    pi=institute(p)
    fleet=bool(board.get('config',{}).get('lostFleet'))
    ships=(board.get('lostFleet') or {}).get('ships',[]) if fleet else []
    visited=[x for x in ships if pid in map(str,x['playerIds'])]
    twilight=next((x for x in visited if x['type']==18),{})
    cells = [h for row in d['map'].values() for h in row.values()]
    owned = [(h,b['buildingId']) for h in cells for b in h['buildings'] if str(b['playerId'])==pid]
    colonies=[(h,b) for h,b in owned if b>=4]
    types_possedes=types_colonises(p, (h for h,_ in colonies))
    secteurs_colonises={h['tileNum'] for h,_ in colonies}
    origins=[h for h,b in owned if b>=3]
    cases_alliees=[h for h in cells if any(str(b['playerId'])==pid and b.get('isPartOfFed') for b in h['buildings'])]
    cases_adverses=[h for h in cells if any(str(b['playerId'])!=pid and b['buildingId']>=4 for b in h['buildings'])]
    pay=payment_solver(p,fleet,avec_bols=True)
    results = defaultdict(list)
    if d['gamestate']['name']=='statePlayerTurn' and a_passe(p):
        return results
    metrics=compteurs(d,pid)[1]
    booster=int(p.get('boosterId') or 0)
    compteurs_booster={**metrics, 'planètes Gaia colonisées':metrics['Gaia'],
        'types de planètes colonisés':metrics['types'],
        'secteurs de l’espace lointain colonisés':metrics['secteurs lointains'],
        'gaiaformeurs':p['numAvailGaiaformers']+p.get('numGaiaformersInGaiaArea',0)
                       +sum(b==2 for _,b in owned)}

    objectifs_avant=objectifs_fin(d)
    objectif_distance=next((o for o in objectifs_avant if o['id']==8),None)
    scenarios=scenarios_distance(d,objectif_distance['compteurs']) if objectif_distance else []
    moyenne_distance = valeur_distance(scenarios, pid) if scenarios else 0
    prime_distance_avant = prime_distance_securisee(d,pid) if scenarios else 0
    objectifs_cache={}
    carte_par_coord={(h['q'],h['r']):h for h in cells}
    coord_institut=next(((h['q'],h['r']) for h,b in owned if b==9),None)

    def impact_objectifs(construction, coordonnees, satellites, artefact, echange):
        cle=(construction,coordonnees,satellites,artefact,echange)
        if cle in objectifs_cache:
            return objectifs_cache[cle]
        if not any(cle):
            return '',0,0,None
        carte=dict(d['map'])
        for xy in set(coordonnees+satellites):
            h=carte_par_coord[xy]
            pieces=[dict(b) for b in h['buildings']]
            propres=[b for b in pieces if str(b['playerId'])==pid and b['buildingId']>=3]
            type_planete=h['planetType']
            if xy in satellites:
                pieces.append({'playerId':pid,'buildingId':1,'isPartOfFed':1})
            elif construction:
                bat=4 if construction==10 else construction
                if propres:
                    propres[0]['buildingId']=bat
                else:
                    pieces=[b for b in pieces if not (str(b['playerId'])==pid and b['buildingId']==2)]
                    pieces.append({'playerId':pid,'buildingId':bat,'isPartOfFed':0})
                if construction==10:
                    type_planete=10
            elif echange:
                propres[0]['buildingId']=4 if xy==coord_institut else 9
            else:
                for b in propres:
                    b['isPartOfFed']=1
            q,r=map(str,xy)
            carte[q]={**carte[q],r:{**h,'buildings':pieces,'planetType':type_planete}}
        if construction in (3,4,10) and cases_alliees and coordonnees:
            carte=etendre_alliance(carte,coordonnees[0],pid)
        joueurs=d['players']
        if artefact:
            joueurs={**joueurs,pid:{**p,'artifacts':[*p['artifacts'],artefact]}}
        apres=compteurs({**d,'map':carte,'players':joueurs},pid)[0]
        effets=[]
        total=0
        correction_distance=0
        projection_distance=None
        for objectif in objectifs_avant:
            scores=objectif['compteurs']
            valeur=apres[objectif['id']]
            points=0
            if valeur!=scores[pid]:
                points=classement({**scores,pid:valeur}, objectif['id'])[pid]-objectif['pv'][pid]
                total+=points
                effets.append(f"{objectif['objectif']} {scores[pid]} → {valeur} ({points:+d} PV)")
            if objectif['id']==8 and (construction or echange):
                distribution=distribution_distance({**d,'map':carte},pid)
                moyenne_apres=valeur_distance({**scenarios,pid:distribution},pid)
                projection_distance=(round(moyenne_distance,2),round(moyenne_apres,2))
                prime_apres=prime_distance_securisee({**d,'map':carte},pid)
                correction_distance=round(moyenne_apres-moyenne_distance-points+prime_apres-prime_distance_avant,4)
        texte=' · Objectifs finaux : '+', '.join(effets) if effets else ''
        objectifs_cache[cle]=(texte,total,correction_distance,projection_distance)
        return objectifs_cache[cle]

    offres_par_case={}
    def voisinage(h):
        xy=(h['q'],h['r'])
        if xy in offres_par_case:
            return offres_par_case[xy]
        offres_par_case[xy]=offres_charge_passive(d['players'],pid,h,cases_adverses,distance)
        return offres_par_case[xy]

    def recompense_alliance(tuile,accepte_qic):
        points, gains=ALLIANCE_REWARDS.get(tuile,(0,''))
        if tuile in (2,14) and not accepte_qic:
            gains=gains.replace('1 QIC','1 minerai (Gleens)')
        return points,gains

    def add(group,label,c=0,o=0,k=0,q=0,power=0,tokens=0,events=None,tech=None,cover=None,formers=0,
            charge=0, track=0, construit=None, pierre_gaia=False, fins=None, gaia_itars=False, pv_action=0, afficher_pv=False, tuile_alliance=None, nature=None, lieux=(), satellites=(), artefact=None, echange=False, artefact_id=None, gains=None, jetons_i=0, action_partagee=None, action_personnelle=None, planete=None, acces_mine=None, tech_utilisee=None, booster_suivant=None, anneau=None,vaisseau=None,prix_pv=0,choix_bricolage=None):

        if prix_pv and p['score']<prix_pv:
            return
        payment=pay(c,o,k,q,power,tokens,formers,pierre_gaia)
        if payment is not None:
            path, depart=payment
            frais=[f'{n} {u}' for n,u in zip((c,o,k,q,power,tokens,formers,prix_pv),
                  ('cr','min','conn','QIC','puissance','jetons','gaiaformeur','PV')) if n]
            if pierre_gaia:
                frais.append('pierre-esprit vers Gaia')
            if gaia_itars:
                frais.append('4 jetons de la zone Gaia')
            cost=', '.join(frais) or 'gratuit'
            pv_action-=prix_pv
            accepte_qic=qic_income(p) or (race==4 and nature==8 and construit is not None)
            events=dict(events or {})
            ressources=dict(gains or {})
            if construit and events.get('mine'):
                secteur=construit['tileNum']
                nouveau_secteur=secteur_nouveau(secteur,secteurs_colonises)
                events['nouveau secteur']=int(nouveau_secteur)
                if bonus:=bonus_darkaniens(p,nouveau_secteur):
                    label+=' · +2 crédits et 1 connaissance (institut des Darkaniens)'
                    for res,n in bonus.items(): ressources[res]=ressources.get(res,0)+n
            if (gain_geodens:=bonus_geodens(p,events.get('mine') and events.get('nouveau type'))):
                label+=' · +3 connaissances (institut des Géodens)'
                ressources['connaissance']=ressources.get('connaissance',0)+gain_geodens
            nouveaux_jetons=jetons_i
            nouveaux_jetons_iii=0
            if track:
                niveau=p['research'][track]+1
                gains_piste,jetons_piste=gains_recherche_immediats(track,niveau,accepte_qic)
                for res,n in gains_piste.items(): ressources[res]=ressources.get(res,0)+n
                nouveaux_jetons+=jetons_piste
                if niveau==5:
                    label+=' · retourner une tuile Alliance verte'
                if track==1:
                    label+=f' · coût par étape : {TERRAFORM_COST[niveau]} minerai(s)'
                    if niveau in (1,4):
                        label+=' · +2 minerais'
                    if niveau==5:
                        tuile=int(board.get('bonusFedToken') or 0)
                        if tuile:
                            tuile_alliance=tuile
                            label+=f' · Terraformation 5 : gagner la tuile Alliance {tuile}'
                            events['alliance']=events.get('alliance',0)+1
                if track==2:
                    label+=f' · portée de base : {NAVIGATION_RANGE[niveau]}'
                    if niveau==5:
                        label+=' · Navigation 5 : placer immédiatement la Planète perdue et sa mine'
                qic_gagnes=sum(gains_piste.values()) if track in (2,3) else 0
                if qic_gagnes:
                    unite='QIC' if accepte_qic else 'minerai(s) (Gleens)'
                    label+=f' · +{qic_gagnes} {unite}'
                if track==4:
                    label+=f' · coût d’un projet Gaia : {GAIA_COST[niveau]} jetons'
                    if niveau in (1,3,4):
                        label+=' · +1 gaiaformeur'
                    elif niveau==2:
                        label+=' · +3 jetons en bol I'
                    elif niveau==5:
                        pv_action+=pv_sommet_gaia(metrics)
                        label+=' · 4 PV + 1 par planète Gaia avec une structure'
                if track==5:
                    if niveau==5:
                        label+=' · +3 minerais et +6 crédits · fin du revenu de cette piste'
                    else:
                        revenu=ECONOMY_INCOME[niveau]
                        if fleet and niveau in (3,4):
                            overlay=bool((board.get('lostFleet') or {}).get('economyResearch'))
                            revenu=FLEET_ECONOMY_INCOME[overlay][niveau-3]
                        label+=f' · revenu de la piste : {revenu}'
                if track==6:
                    label+=(' · +9 connaissances · fin du revenu de cette piste' if niveau==5
                            else f' · revenu de la piste : {niveau} connaissance(s)')
            if tuile_alliance is not None:
                points,gains=recompense_alliance(tuile_alliance,accepte_qic)
                effets=' et '.join(filter(None,[f'{points} PV' if points else '',gains]))
                if effets:
                    label+=f' ({effets})'
                pv_action+=points
                for res,n in ALLIANCE_RESOURCES.get(tuile_alliance,{}).items():
                    if res=='qic' and not accepte_qic:
                        res='minerai'
                    ressources[res]=ressources.get(res,0)+n
                jetons,jetons_iii=jetons_alliance(tuile_alliance)
                nouveaux_jetons+=jetons
                nouveaux_jetons_iii+=jetons_iii
            manche=bonus_manche(board,events)
            detail_pv={"Manche":manche}
            if pv_action:
                detail_pv["Action"]=pv_action
            def gain_tech(unite, quantite):
                if unite=='qic' and not accepte_qic:
                    unite='minerai'
                ressources[unite]=ressources.get(unite,0)+quantite
                return f"+{quantite} "+{'qic':'QIC','minerai':'minerai','connaissance':'connaissance'}[unite]

            if tech==1:
                label+=' · '+gain_tech('minerai',1)+' et '+gain_tech('qic',1)
            elif tech==2:
                label+=' · '+gain_tech('connaissance',metrics['types'])+' (types colonisés)'
            elif tech==40:
                label+=' · mine bonus immédiate : construction gratuite et jusqu’à 2 étapes offertes'
            elif tech==41:
                label+=' · portée de base +1'
            elif tech==42:
                label+=' · '+gain_tech('minerai',1)+' et '+gain_tech('connaissance',3)
            elif tech in (4,5,9):
                label+=' · '+{4:'3 PV par mine construite sur Gaia',5:'institut et académies : puissance 4',
                              9:'action de manche : charger 4 puissances'}[tech]
            elif tech in REVENUS_TECH:
                label+=' · prochain revenu : '+{6:'1 minerai et 1 charge',7:'1 connaissance et 1 crédit',8:'4 crédits'}[tech]
            active={t['techId'] for t in p['techs'] if not t.get('isCovered')} - {cover}
            if tech in EFFETS:
                post=dict(metrics)
                if construit:
                    ancien=next((b['buildingId'] for b in construit['buildings'] if str(b['playerId'])==pid), None)
                    post['comptoirs']-=int(ancien==5)
                    post['laboratoires']+=events.get('laboratoire',0)-int(ancien==6)
                post['instituts et académies']+=events.get('académie ou institut',0)
                immediate=gains_technologie(tech,'acquisition',post)
                if immediate.get('PV'):
                    detail_pv[f'Technologie {tech}']=immediate['PV']
                for unit,n in immediate.items():
                    if unit!='PV':
                        label+=f' · +{n} {unit}'
                        if unit=='minerais':
                            ressources['minerai']=ressources.get('minerai',0)+n
                trigger,unit,rate,resource=EFFETS[tech]
                if trigger!='acquisition':
                    detail='1 QIC et 5 crédits' if tech==10 else f'{rate} {resource}'
                    label+=f' · {trigger} : {detail}'+(' par '+unit if unit!='fois' else '')
                active.add(tech)
            pv_declencheurs,pv_tech_passage=pv_declencheurs_technologies(active,events,metrics)
            for source,gain in pv_declencheurs.items():
                detail_pv[source]=detail_pv.get(source,0)+gain
            if tech==3:
                detail_pv['Technologie 3']=7
            if pv_tech_gaia(active,events):
                detail_pv['Technologie 4']=pv_tech_gaia(active,events)
            bonus=0
            if events.get('passage'):
                tuile=BOOSTERS.get(booster)
                bonus=tuile.taux*compteurs_booster[tuile.compteur] if tuile and tuile.compteur else 0
                detail_pv['Booster']=bonus
            detail_pv={source:n for source,n in detail_pv.items() if n}
            pv_total=sum(detail_pv.values())
            if events.get('passage'):
                label+=f' · passage : +{pv_total} PV (dont {bonus} du booster {booster} rendu)'
            elif afficher_pv or pv_action or events.get('action QIC'):
                label+=f' · {pv_total:+d} PV ({pv_action} pour l’action, {pv_total-pv_action} de bonus)'
            else:
                label+=f' · +{pv_total} PV (manche et technologies)'
            charge+=charge_recherche(p,track)
            if gaia_itars or charge or nouveaux_jetons or nouveaux_jetons_iii or pierre_gaia or group in ('Explorer','Projet Gaia'):
                if gaia_itars:
                    depart=replace(depart,gaia=depart.gaia-4)
                if pierre_gaia:
                    depart=replace(depart,pierre=0)
                multiplicateur=2 if race==13 and pi else 1
                fins=sorted({replace(etat,i=etat.i+nouveaux_jetons,iii=etat.iii+nouveaux_jetons_iii).charger(charge,priorite)[0]
                             for etat in depart.payer_avec_pierre(power,tokens,multiplicateur,group=='Projet Gaia')
                             for priorite in (False,True)})
                if not fins:
                    return
            # Base p. 17/19 : le placement initial n'est pas une action de tour.
            offres=voisinage(construit) if construit and group!='Placement initial' else {}
            charge_adverse=0
            if offres:
                descriptions=[]
                for j,n in offres.items():
                    possibles=list(reactions(d['players'][j],n))
                    couts=[prix for nom,etat,prix in possibles if nom!='Décliner']
                    maximum=max(couts)+1 if couts else 0
                    charge_adverse+=maximum
                    descriptions.append(f'J{j} {maximum}/{n} ({max(couts,default=0)} PV max.)')
                label+=' · charge passive possible/offerte '+', '.join(descriptions)
            if fins:
                label+=(' · charge '+str(charge) if charge else '')+' · '+' ou '.join(x.description() for x in fins)
            if construit:
                lieux=((construit['q'],construit['r']),)
                if nature is None:
                    nature=(4 if events.get('mine') else 5 if events.get('comptoir')
                            else 6 if events.get('laboratoire') else 9 if events.get('académie ou institut') else None)
            impact,pv_fin,correction_distance,projection_distance=impact_objectifs(nature,lieux,satellites,artefact,echange)
            label+=impact
            if projections is not None:
                conflits=[]
                action=action_partagee or ACTIONS_PARTAGEES.get(group)
                if group=='Action QIC':
                    action=32 if fleet else 6
                if action:
                    conflits.append(('action',action))
                if planete is not None:
                    conflits.append(('planète',planete))
                if artefact_id:
                    conflits.append(('artefact',artefact_id))
                if track and p['research'][track]==4:
                    conflits.append(('niveau 5',TRACKS[track-1]))
                if tech and tech in board['advTechs']:
                    conflits.append(('technologie avancée',tech))
                choix_immediats=[]
                if track==2 and p['research'][2]==4:
                    choix_immediats.append('planète perdue')
                if tech==40:
                    choix_immediats.append('mine de technologie')
                if tuile_alliance in (11,12,13):
                    choix_immediats.append(f'tuile Alliance {tuile_alliance}')
                projections[group,label]={'acces_mine':acces_mine, 'bols':tuple(fins or ()), 'offres':offres,'charge_adverse':charge_adverse,
                    'cout':(c,o,k,q,power,tokens,formers), 'vers_gaia':group=='Projet Gaia',
                    'pv':pv_total,'detail_pv':detail_pv,
                    'bonus_manche':manche,
                    'bonus_suivant':bonus_manche({**board,'roundNum':board['roundNum']+1},events),
                    'booster_suivant':booster_suivant,'pv_tech_passage':pv_tech_passage,'pv_fin':pv_fin,'correction_distance':correction_distance,'projection_distance':projection_distance,'recherche':4*int(bool(track) and p['research'][track]>=2),
                    'charge':charge,'jetons_i':nouveaux_jetons,'jetons_iii':nouveaux_jetons_iii,
                    'pierre_gaia':pierre_gaia,'gains':ressources,'lieux':frozenset(lieux+satellites),
                    'vaisseau':vaisseau,'anneau':anneau,'satellites':satellites,'artefact':artefact_id,'alliance':group in ('Alliance sans satellite','Alliance avec satellites','Agrandir l’alliance Ivits'),
                    'tuile':tuile_alliance,'passe':bool(events.get('passage')),
                    'amelioration':(lieux[0],nature) if nature in (5,6,7,8,9) and construit else None,
                    'tech_utilisee':tech_utilisee,'tech':tech,'cover':cover,'piste':track,'conflits':tuple(conflits),
                    'construction':(lieux[0],nature) if construit and nature in (4,5,6,7,8,9,10) else None,
                    'action':None if choix_bricolage is not None else (action or action_personnelle or ACTIONS_PERSONNELLES.get(group)),'cible':planete,
                    'choix_immediats':tuple(choix_immediats),'incomplet':bool(choix_immediats)}
                if group=='Bricolage':
                    projections[group,label]['tuile_bricolage']=choix_bricolage if choix_bricolage is not None else p.get('activeTinkerTokenId',0)
                if nature==4 and construit and cohabitation_possible(race,pid,construit):
                    projections[group,label]['cohabitation']=True
            results[group].append((label,cost,' → '.join(path) or 'direct'))
            return
    def free(index):
        return index<len(board['usedActions']) and not board['usedActions'][index]
    def tech_choices(group,label,c=0,o=0,events=None,**options):
        for tech,cover,tracks in options_tech_construction(d,pid,options.get('construit')):
            for track in tracks:
                target=TRACKS[track-1] if track else 'aucune progression'
                payment=f' · recouvrir {cover} et retourner une Alliance' if cover else ''
                add(group,f'{label} · '+(f'technologie {tech} · {target}{payment}' if tech else 'aucune technologie disponible'),c,o,
                    events={**(events or {}),'recherche':int(bool(track))},tech=tech,cover=cover,track=track,**options)

    def ajouter_alliances():
        tiles={i for i,n in enumerate(board.get('availFedTokens',[])) if i and n}
        tiles.update(int(s['availFedTokenId']) for s in visited if s.get('availFedTokenId'))
        if tiles:
            for group in federation_without_satellites(d,pid,distance):
                for tile in sorted(tiles):
                    add('Alliance sans satellite',f'{group} · tuile {tile}',lieux=tuple((h['q'],h['r']) for h in cells if str((h['q'],h['r'])) in group.split(' + ')),tuile_alliance=tile,events={'alliance':1})
            famille = 'Agrandir l’alliance Ivits' if race==8 and any(
                str(b['playerId'])==pid and b.get('isPartOfFed')
                for h in cells for b in h['buildings']) else 'Alliance avec satellites'
            routes = regrouper_traces_alliance(
                federations_with_satellites(d,pid,distance,diagnostics))
            for buildings, satellites in routes:
                structures = ' + '.join(map(str,buildings))
                trajet = ' + '.join(map(str,satellites))
                nombre = len(satellites)
                for tile in sorted(tiles):
                    liaison = f' · satellites {trajet}' if satellites else ''
                    add(famille,f'{structures}{liaison} · tuile {tile}',
                        q=nombre if race==8 else 0,tokens=nombre if race!=8 else 0,
                        lieux=tuple(buildings),satellites=tuple(satellites),tuile_alliance=tile,events={'alliance':1})
    if alliances_seules:
        ajouter_alliances()
        return results

    def ajouter_passages():
        if board['roundNum']==6:
            add('Passer','Dernière manche',events={'passage':1})
        else:
            for boost in board['availBoosters']:
                add('Passer','Prendre '+description_booster(int(boost),p,fleet),events={'passage':1},booster_suivant=int(boost))

    phase=d['gamestate']['name']
    if passage_seul:
        if phase=='statePlayerTurn':
            ajouter_passages()
        return results
    if phase=='stateConvert':
        moteur=Conversions(p,fleet)
        group='Fin de tour'
        for label,etat in moteur.transitions(moteur.depart):
            results[group].append((label,'réserves après conversion : '+etat.description(),'direct'))
        results[group].append(('Terminer le tour','gratuit','direct'))
        return results
    if phase in ('stateSetupPlacePI','stateSetupPlaceMine'):
        kind='Institut' if race in (8,15) else 'Mine'
        for h in cells:
            if h['planetType']==HOME[race] and not h['buildings'] and p['buildings'][str(9 if kind=='Institut' else 4)]:
                add('Placement initial',f"{kind} ({h['q']}, {h['r']})",
                    construit=h,nature=9 if kind=='Institut' else 4)
        return results
    if phase in ('stateIncome','stateIncomeChoice'):
        projeter_revenus(d,pid,p,board,fleet,race,add)
        return results
    if phase=='stateSetupChooseBooster':
        for booster in (board['availBoosters'] if not p.get('boosterId') else ()): add('Booster initial',description_booster(int(booster),p,fleet),booster_suivant=int(booster))
        return results
    if phase=='stateGainTech':
        tech_choices('Technologie','Acquérir')
        return results
    if phase=='stateChargePwr':
        offer=int(d['gamestate']['args'][0])
        for choix,etat,cout in reactions(p,offer):
            add('Charge passive',choix,fins=[etat],prix_pv=cout)
        return results
    if phase=='stateGaiaRace14' and race==14:
        bols=Bols.joueur(p)
        add('Phase Gaia','Terminer la phase Gaia : ramener les jetons restants en bol I',
            fins=[replace(bols,gaia=0,i=bols.i+bols.gaia)])
        if pi and p['power'][0]>=4: tech_choices('Phase Gaia','Défausser 4 jetons Gaia',gaia_itars=True)
        return results
    if phase=='stateGaiaRace1' and race==1:
        bols=Bols.joueur(p)
        pool=bols.gaia
        retour=replace(bols,gaia=0,ii=bols.ii+pool)
        for gains in conversions_gaia_terraniens(p):
            label=(f"{pool} jetons en II · {gains.get('credits',0)} crédits, "
                   f"{gains.get('minerai',0)} minerais, {gains.get('connaissance',0)} connaissances, "
                   f"{gains.get('qic',0)} QIC")
            add('Phase Gaia',label,gains=gains,fins=[retour])
        return results
    if phase=='stateResearchAdv':
        for track in pistes(d,pid):
            add('Recherche offerte',TRACKS[track-1],track=track,events={'recherche':1})
        add('Recherche offerte','Renoncer')
        return results
    if phase not in ('statePlayerTurn','stateExtraMineBuild','statePlaceLost'): raise ValueError('Phase hors analyse des tours d’action')
    def actions_personnelles():
        if not p['buildings']['8'] and not p['hasUsedAcademyAction']:
            _,gains,_,_,label=recompense_action_simple('Académie',0,p,metrics)
            add('Académie',label,gains=gains)
        for track in pistes(d,pid):
            add('Recherche',TRACKS[track-1],k=4,track=track,events={'recherche':1})
        for tile in p['techs']:
            tid=tile['techId']
            if tid in (9,10,11,12) and not tile.get('isCovered') and not tile['isActionUsed']:
                _,gains,_,charge,label=recompense_action_simple('Action technologique',tid,p,metrics)
                add('Action technologique',label,gains=gains,charge=charge,tech_utilisee=tid)

    def actions_puissance():
        for index in ACTIONS_PUISSANCE_DIRECTES:
            if free(index):
                pw,gains,jetons,_,label=recompense_action_simple('Puissance',index,p,metrics)
                add('Puissance',label,power=pw,gains=gains,jetons_i=jetons,action_partagee=index)

    if ouverture:
        actions_personnelles()
        return results
    modes=[('Mine ordinaire',0,0,0,0,0),('Mine avec 1 étape offerte',11,0,1,0,3),
           ('Mine avec 2 étapes offertes',12,0,2,0,5)]
    if twilight: modes.append(('Mine via le Crépuscule',37,3,0,1,0))
    if booster==1: modes.append(('Booster terraformation',13,0,1,0,0))
    if booster==2: modes.append(('Booster portée',14,3,0,0,0))
    if fleet and race==4: modes.append(('Exploration Gleens',16,2,0,0,0))
    if fleet and race==18: modes.append(('Exploration des Géants',17,0,2,0,0))
    types_visites={v['type'] for v in visited}
    if 16 in types_visites: modes.append(('Mine via T. F. Mars',35,0,1,0,0))
    if 15 in types_visites: modes.append(('Astéroïde via Éclipse',36,0,0,0,0))
    special_ready=not p['hasUsedPiAction']
    tink=p.get('activeTinkerTokenId',0)
    bricolage_disponible=(fleet and race==15 and pi and special_ready and phase=='statePlayerTurn'
                          and tink in (range(1,4) if board['roundNum']<=3 else range(4,7)))
    if bricolage_disponible and tink in (1,4):
        modes.append(('Bricolage',45,0,{1:1,4:3}[tink],0,0))
    reach=NAVIGATION_RANGE[p['research'][2]]+int(any(
        t['techId']==41 and not t.get('isCovered') for t in p['techs']))
    distances_origines={}
    def range_cost(h,bonus=0):
        xy=(h['q'],h['r'])
        if xy not in distances_origines:
            distances_origines[xy]=min((distance(h,a) for a in origins),default=999)
        dist=distances_origines[xy]
        return max(0,ceil((dist-reach-bonus)/2))
    extra_mine = board.get('lostFleet') or {}
    bonus_mine=phase=='stateExtraMineBuild'
    gratuite=bonus_mine and extra_mine.get('extraMineFree',0)
    if phase=='statePlaceLost':
        for h in cells:
            if h['planetType']==0 and not h['buildings']:
                add('Planète perdue',f"Mine ({h['q']}, {h['r']})",q=range_cost(h),construit=h,nature=10,events={'mine':1,'nouveau type':1})
        return results
    if bonus_mine:
        modes=[('Mine bonus',0,extra_mine.get('extraMineDist',0),extra_mine.get('extraMineSteps',0),0,0)]
    for h in cells:
        pt=h['planetType']; pieces=h['buildings']; xy=f"({h['q']}, {h['r']})"
        shared=cohabitation_possible(race,pid,h)
        gaiaformed=any(str(b['playerId'])==pid and b['buildingId']==2 for b in pieces) and pt==8
        if (pt not in range(1,13) or pt==9 or pt==10 and not shared
                or pieces and not (shared or gaiaformed) or not p['buildings']['4']): continue
        newtype=pt not in types_possedes
        for mode,action,extra,steps,price,pw in modes:
            if action and not free(action): continue
            terra=0 if shared or gaiaformed else terraforming(p,pt)
            if steps and terra==0 and not bonus_mine: continue
            if action==36 and (pt!=11 or shared): continue
            asteroid=pt==11 and not shared
            ore=int(not asteroid and not gratuite)+TERRAFORM_COST[p['research'][1]]*max(0,terra-steps)
            qic_portee=0 if gaiaformed or (bonus_mine and extra_mine.get('extraMineUnlimited')) else range_cost(h,extra)
            qic=qic_portee
            if pt==8 and not shared and not gaiaformed:
                if race==4: ore+=1
                else: qic+=2 if race in (15,16,18) else 1
            name=PLANETS[pt] if pt<9 else {10:'Perdue',11:'Astéroïde',12:'Proto'}[pt]
            label=f'{name} {xy}'
            if shared:
                label+=' · cohabitation (mine non améliorable)'
            gains_lantides,charge_lantides=bonus_lantides(p,shared,pt,fleet,len(d['players']))
            if gains_lantides: label+=' · +2 connaissances'+(' et charger 1 puissance' if charge_lantides else '')
            if pt==12 and not shared: label+=' · +6 PV de protoplanète'
            credits=(0 if asteroid or gratuite else 2)+{35:3,36:6}.get(action,0)
            acces=[]
            if qic_portee:
                proche=min(origins,key=lambda a:distance(h,a),default=None)
                if proche:
                    acces.append(f"Depuis ({proche['q']}, {proche['r']}), la planète est à distance {distance(h,proche)}. "
                                 f"Ta portée est de {reach+extra}. Extension de portée comprise dans le coût : {qic_portee} QIC (+{2*qic_portee} de portée).")
            if qic>qic_portee:
                acces.append(f"Le coût comprend {qic-qic_portee} QIC pour coloniser la planète Gaia.")
            add(mode,label,credits,ore,price,qic,pw,acces_mine=acces,formers=int(asteroid and action!=36),construit=h,
                gains=gains_lantides,
                planete=(h['q'],h['r']) if not shared and not gaiaformed else None,
                pv_action=pv_action_mine(race,pt,shared),charge=charge_lantides,
                events=evenements_mine(pt,shared,terra,newtype))
    if bonus_mine:
        add('Mine bonus','Renoncer')
        return results
    for h in cells:
        kind=h['planetType']
        xy=f"({h['q']}, {h['r']})"
        range_modes=[('Portée normale',0,0)]
        if booster==2 and free(14): range_modes.append(('Booster',3,0))
        if fleet and race==4 and free(16): range_modes.append(('Gleens',2,0))
        if twilight and free(37): range_modes.append(('Crépuscule',3,1))
        for mode,extra,knowledge in range_modes:
            personnelle={'Booster':14,'Gleens':16}.get(mode)
            if kind==9 and not h['buildings'] and p['numAvailGaiaformers']:
                if mode=='Portée normale' and 16 in types_visites and free(38):
                    add('Projet Gaia via T. F. Mars',xy+' · transformation immédiate',
                        q=range_cost(h),power=2,formers=1,planete=(h['q'],h['r']))
                if mode=='Portée normale' and fleet and booster==14 and free(15):
                    add('Booster Projet Gaia',xy+' · transformation immédiate',q=range_cost(h),formers=1,planete=(h['q'],h['r']))
                n=GAIA_COST[p['research'][4]]
                if n:
                    add('Projet Gaia',xy+' · '+mode,k=knowledge,q=range_cost(h,extra),tokens=n,formers=1,planete=(h['q'],h['r']),action_personnelle=personnelle,action_partagee=37 if mode=='Crépuscule' else None)
            if kind in {s['type'] for s in ships} and not any(s['type']==kind for s in visited):
                vp=7 if race==10 else 5
                if p.get('numShuttles',0) and (race!=5 or p['race5brainstonePos']>0):
                    suffix=' · pierre-esprit vers Gaia' if race==5 else ''
                    add('Explorer',xy+f' · {mode} · {vp} PV'+suffix,k=knowledge,prix_pv=vp,
                        q=range_cost(h,extra),tokens=int(race in (13,14)),pierre_gaia=race==5,vaisseau=kind,action_personnelle=personnelle,action_partagee=37 if mode=='Crépuscule' else None,
                        charge=(0,2,2,3)[next(len(v['playerIds']) for v in ships if v['type']==kind)])
    if not ignorer_alliances:
        ajouter_alliances()
    for h,b in colonies:
        xy=f"({h['q']}, {h['r']})"
        if race==2 and any(str(u['playerId'])!=pid for u in h['buildings']): continue
        if b==4 and h['planetType']!=10 and p['buildings']['5']:
            neighbor=any(distance(z,h)<=2 for z in cases_adverses)
            add('Amélioration','Comptoir '+xy,3 if neighbor else 6,2,construit=h,events={"comptoir":1})
            if 17 in types_visites and free(40):
                add('Comptoir via Rébellion',xy,construit=h,events={'comptoir':1},**prix_amelioration_vaisseau('Comptoir via Rébellion'))
        if b==5 and p['buildings']['6']:
            if twilight and free(39):
                tech_choices('Laboratoire via Crépuscule',xy,events={'laboratoire':1},construit=h,**prix_amelioration_vaisseau('Laboratoire via Crépuscule'))
            tech_choices('Laboratoire',xy,5,3,{'laboratoire':1},construit=h)
        if b==(6 if race==12 else 5) and not pi:
            if race==18: tech_choices('Institut',xy,6,4,{'académie ou institut':1},construit=h)
            else: add('Institut',xy+(' · tuile Alliance Gleens' if race==4 else ''),6,4,tuile_alliance=GLEENS_FED_TOKEN if race==4 else None,
                      construit=h,events={'académie ou institut':1,'alliance':int(race==4)})
        if b==(5 if race==12 else 6):
            for slot in ('7','8'):
                if p['buildings'][slot]: tech_choices('Académie',xy+' · '+slot,6,6,{'académie ou institut':1},construit=h,nature=int(slot))
        if special_ready and pi:
            if race==6 and coord_institut and b==4 and h['planetType']!=10: add('Institut Ambas','Échanger avec la mine '+xy,lieux=(coord_institut,(h['q'],h['r'])),echange=True)
            if race==11 and b==6 and p['buildings']['5']:
                for track in pistes(d,pid) or [0]:
                    add('Institut Firaks',xy+' · comptoir · '+(TRACKS[track-1] if track else 'sans progression'),
                        track=track,construit=h,events={'comptoir':1,'recherche':int(bool(track))})
            if race==17 and sum(bool(u.get('hasRing')) for z in cells for u in z['buildings'] if str(u['playerId'])==pid)<6 and not any(u.get('hasRing') for u in h['buildings'] if str(u['playerId'])==pid):
                add('Institut Moweyds','Poser un anneau '+xy+' · +2 puissance du bâtiment',anneau=(h['q'],h['r']))
    if race==8 and pi and special_ready and sum(b==3 for _,b in owned)<6:
        for h in cells:
            if h['planetType']==0 and not any(u['buildingId']==3 for u in h['buildings']):
                add('Institut Ivits',f"Station ({h['q']}, {h['r']})",q=range_cost(h),nature=3,lieux=((h['q'],h['r']),))
    if race==12 and special_ready:
        for track in pistes(d,pid):
            if p['research'][track]==min(p['research'][1:]):
                add('Bescods',TRACKS[track-1],track=track,events={'recherche':1})
    if bricolage_disponible and free(45) and tink in (2,3,5,6):
        label, charge, gains = RECOMPENSES_BRICOLAGE[tink]
        add('Bricolage',label,charge=charge,gains=gains)
    actions_personnelles()
    for track in pistes(d,pid):
        if 15 in types_visites and free(41):
            add('Recherche via Éclipse',TRACKS[track-1],k=2,power=3,track=track,events={'recherche':1})
    if (not fleet and free(6)) or (fleet and 15 in types_visites and free(32)):
        _,cout,pv,_,events=recompense_qic_directe('Action QIC',fleet,p,metrics)
        types=metrics['types']
        origine='Éclipse' if fleet else 'plateau de recherche'
        add('Action QIC',f'{origine} · {pv-types} PV + 1 par type de planète colonisé ({types})',
            q=cout[3],events=events,pv_action=pv)
    if 16 in types_visites and free(31):
        _,cout,pv,_,events=recompense_qic_directe('Action QIC via T. F. Mars',fleet,p,metrics)
        add('Action QIC via T. F. Mars',f'2 PV + 1 par technologie standard ({pv-2}, couvertes incluses)',
            q=cout[3],events=events,pv_action=pv)
    def reactiver_alliance(groupe, prefixe, **paiement):
        tuiles = sorted({int(t['fedTokenId']) for t in p['fedTiles'] if t.get('fedTokenId')})
        for tuile in tuiles:
            label = f'{prefixe} · réactiver la tuile Alliance {tuile}'
            if tuile == 11:
                if technologies(d,pid)[0]:
                    tech_choices(groupe,label,**paiement)
                else:
                    add(groupe,label,tuile_alliance=tuile,**paiement)
            elif tuile in ALLIANCE_REWARDS:
                add(groupe,label,tuile_alliance=tuile,**paiement)
    if not fleet and free(7):
        reactiver_alliance('Alliance via QIC','Plateau de recherche',q=3,events={'action QIC':1})
    if twilight and free(30):
        reactiver_alliance('Alliance via Crépuscule','Crépuscule',q=3,events={'action QIC':1})
    if 17 in types_visites and free(33):
        _,cout,_,gains,_=recompense_qic_directe('Échange via Rébellion',fleet,p,metrics)
        gain = '1 QIC' if 'qic' in gains else '1 minerai (Gleens)'
        add('Échange via Rébellion',f'Gagner 2 crédits et {gain}',k=cout[2],gains=gains)
    if not fleet and free(10):
        tech_choices('Technologie QIC','Acquérir',q=4,events={'action QIC':1})
    if 17 in types_visites and free(34):
        tech_choices('Technologie via Rébellion','Acquérir',q=3,events={'action QIC':1})
    actions_puissance()
    if twilight:
        qic_gain = '1 QIC' if qic_income(p) else '1 minerai (Gleens)'
        effects = {
            1: ('Mine virtuelle sur astéroïde', 7),
            2: ('Mine virtuelle sur protoplanète', 7),
            3: ('3 PV par niveau de Projet Gaia', 3*p['research'][4]),
            4: ('3 PV par niveau de Science', 3*p['research'][6]),
            5: ('3 PV par piste au niveau 3 ou plus', 3*sum(n>=3 for n in p['research'][1:7])),
            6: ('3 PV par secteur lointain colonisé', 3*metrics['secteurs lointains']),
            7: ('3 PV + 1 PV par type colonisé', 3+metrics['types']),
            8: (f'3 connaissances et {qic_gain}', 0),
            9: ('3 crédits et 3 minerais', 0),
            10: ('5 crédits et 2 minerais', 0),
            12: ('Revenu : 2 jetons directement en bol III', 0),
            13: ('Revenu : 1 connaissance et 1 minerai', 0),
        }
        held = {int(art) for art in p['artifacts']}
        for art in dict.fromkeys(int(a) for a in twilight.get('availArtifacts',[]) if a):
            if art in held:
                continue
            prefixe = f'Crépuscule · artefact {art}'
            if art == 11:
                reactiver_alliance('Artefact',prefixe,tokens=6,artefact_id=art)
            elif art in effects:
                label, points = effects[art]
                events = {'mine':1,'nouveau type':int(art+10 not in types_possedes)}
                add('Artefact',f'{prefixe} · {label}',tokens=6,pv_action=points,
                    events=events if art in (1,2) else None, afficher_pv=True,artefact=art if art in (1,2) else None,artefact_id=art,
                    gains={8:{'connaissance':3,('qic' if qic_income(p) else 'minerai'):1},
                           9:{'credits':3,'minerai':3},10:{'credits':5,'minerai':2}}.get(art))
    ajouter_passages()
    return results

if __name__=='__main__':
    parser=ArgumentParser(description='Calculer les coups ou les réserves après paiement.')
    parser.add_argument('export')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--paiements',type=int,metavar='NUMERO')
    mode.add_argument('--conversions',action='store_true',help='Conversions libres depuis les réserves de l’export')
    args=parser.parse_args()
    data=json.loads(Path(args.export).read_text(encoding='utf8'))
    try:
        data=lire_phase(data)
    except ValueError as exc:
        parser.exit(2,str(exc)+'\n')
    phase=data['gamestate']['name']
    libre=phase in ('statePlayerTurn','stateConvert','stateExtraMineBuild')
    joueur=data['players'][str(data['gamestate']['active_player'])]
    moteur=Conversions(joueur,bool(data['board']['config'].get('lostFleet')))
    if args.conversions:
        if not libre:
            parser.error('Les conversions libres du tour normal sont indisponibles dans cette phase')
        for chemin,etat in moteur.paiements((0,)*7):
            print((' → '.join(chemin) or 'Aucune conversion')+' · '+etat.description())
        raise SystemExit
    projections={}
    diagnostics=[]
    results=analyze(data,projections,diagnostics)
    for message in diagnostics:
        print(message, file=sys.stderr)
    coups=[(g,row) for g,rows in results.items() for row in rows]
    def options(group,row):
        projet=projections[group,row[0]]
        return moteur.paiements(projet['cout'],projet['vers_gaia'],projet['pierre_gaia'])
    if args.paiements is not None:
        if phase=='stateConvert' or not libre or not 1<=args.paiements<=len(coups):
            parser.error('Numéro de coup ou phase incompatible')
        group,row=coups[args.paiements-1]
        print(group+' · '+row[0])
        for chemin,etat in options(group,row):
            print((' → '.join(chemin) or 'Direct')+' · '+etat.description())
        raise SystemExit
    print('# Projet Gaia · coup',data['notifications']['move_nbr'])
    print('\nLes soldes comparent les réserves juste après paiement, avant les effets du coup. Chaque numéro permet de consulter tous les paiements.\n')
    numero=0
    apercus={}
    for group,rows in results.items():
        print(f'## {group} ({len(rows)})\n\n| Choix | Coût principal | Préparation | N° | Soldes après paiement (exemples) |\n|---|---|---|---|---|')
        for row in rows:
            numero+=1
            detail=''
            if libre and phase!='stateConvert':
                projet=projections[group,row[0]]
                cle=(projet['cout'],projet['vers_gaia'],projet['pierre_gaia'])
                if cle not in apercus:
                    apercus[cle]=' / / '.join((' → '.join(p) or 'Direct')+' ⇒ '+e.description()
                        for p,e in islice(options(group,row),3))
                detail=apercus[cle]
            print('| '+' | '.join((*row,str(numero),detail))+' |')
        print()
