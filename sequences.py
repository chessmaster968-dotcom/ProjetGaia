"""Recherche bornée de deux actions du joueur, avec des réponses adverses."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import replace
from marshal import dumps as serialiser_etat
from actions import OPERATIONS, actualiser_revenu
from time import monotonic

from analyse import analyze, distance, ACTIONS_VAISSEAUX, ACTIONS_QIC_BASE, GAIA_COST, NAVIGATION_RANGE, TERRAFORM_COST, AMELIORATIONS_VAISSEAUX, points_passage, GLEENS_FED_TOKEN, ALLIANCE_RESOURCES, ALLIANCE_REWARDS, gains_recherche_immediats, jetons_alliance, recompense_qic_directe, recompense_action_simple
from factions import secteur_nouveau, bonus_darkaniens, RECOMPENSES_BRICOLAGE, cohabitation_possible, poser_anneau, etendre_alliance, terraforming, choisir_bricolage, offres_charge_passive, bonus_geodens, qic_income, geometrie_formation_valide, bonus_lantides
from evaluation import Evaluation, valeur, evaluation, estimation_recherche_adverse, estimation_anticipation
from conversions import Conversions, Reserve
from puissance import reactions, charge_recherche
from objectifs import pv_sommet_gaia, compteurs, technologies, pistes, types_colonises, bonus_manche, evenements_mine, pv_action_mine, pv_declencheurs_technologies, pv_tech_gaia
from notation import noter_planete_perdue, ordre_adverse, statut_adverse

GROUPES = OPERATIONS.keys() | {'Recherche offerte'}
# Base p. 10, 13, 14 et 16 : actions principales, même sans case commune.
ACTIONS_PRINCIPALES = frozenset({'Explorer','Artefact','Amélioration','Laboratoire','Institut','Académie',
                               'Passer','Alliance sans satellite','Alliance avec satellites','Agrandir l’alliance Ivits'})
MANCHE_FINALE = 6
BUDGET_SECONDES = 4
MAX_PREMIERS_COUPS = 6
MAX_POSITIONS = 24


def stock(joueur):
    return sum(joueur['power']) + int(joueur.get('race5brainstonePos', -1) >= 0)


def effets_passage_valides(position,pid,coup):
    """Base p.13/16, extension p.14 : seulement les PV et le changement de booster."""
    return (bool(coup['passe']) and not any(coup['cout'])
            and coup['pv']==points_passage(position,pid)
            and not any(coup.get(k) for k in ('gains','jetons_i','charge','jetons_iii',
                'action','construction','amelioration','piste','tech','cover',
                'tech_utilisee','tuile','artefact','anneau','vaisseau','alliance',
                'lieux','satellites','cible','pierre_gaia','vers_gaia','offres',
                'bonus_manche','cohabitation')))


def exclusivite_pouvoir_faction_valide(groupe,coup):
    """Base p.16,20-21 ; extension p.13 : une seule action de faction."""
    if groupe not in ('Institut Ambas','Institut Ivits','Institut Firaks','Bescods',
                      'Institut Moweyds','Bricolage'):
        return True
    if any(coup.get(k) for k in ('artefact','vaisseau','booster_suivant',
                                 'tech_utilisee','pierre_gaia','vers_gaia')):
        return False
    if groupe in ('Institut Ambas','Institut Ivits','Institut Moweyds','Bricolage'):
        return not coup['tuile'] and (bool(coup['construction']) or not coup['cible'])
    return not coup['cible']


def tarif_amelioration_valide(position, pid, groupe, coup):
    """Contrôler le coût et l'identité de l'offre avant paiement."""
    action=coup['action']
    # Extension p.13 : la pose d'un anneau est exclusivement une action Moweyds.
    if coup.get('anneau') and groupe!='Institut Moweyds':
        return False
    if groupe=='Passer':
        return effets_passage_valides(position,pid,coup)
    if coup['passe'] or not exclusivite_pouvoir_faction_valide(groupe,coup):
        return False
    # Base p.20 / extension p.13 : ni échange ni anneau n'améliore une autre structure.
    if groupe in ('Institut Ambas','Institut Moweyds') and coup['construction']:
        return False
    # Base p.20 / extension p.13 : ces pouvoirs ne donnent aucune technologie.
    if groupe in ('Institut Ambas','Institut Ivits','Institut Moweyds') and (coup['tech'] or coup['cover']):
        return False
    # Extension p. 2/13 : aucune tuile de bricolage ne donne de recherche ou de technologie.
    if groupe=='Bricolage' and (coup['piste'] or coup['tech'] or coup['cover']):
        return False
    # Base p. 20 : la pose de station ne comporte ni construction ni recherche.
    if groupe=='Institut Ivits' and (coup['construction'] or coup['piste']):
        return False
    # Extension p. 2/13 : l'action de gain direct est limitée à l'effet de la tuile.
    if groupe=='Bricolage' and not coup['construction']:
        effet=RECOMPENSES_BRICOLAGE.get(coup.get('tuile_bricolage'))
        if (effet is None or coup['charge']!=effet[1] or coup['gains']!=effet[2]
                or any(coup.get(k) for k in ('pv','jetons_i','jetons_iii','offres'))):
            return False
    # Base p.20-21 / extension p.13 : une seule action de faction.
    if (groupe=='Bescods' and coup['construction']) or (groupe in ('Institut Ambas','Institut Moweyds') and coup['piste']):
        return False
    # Base p. 21 : progression de faction, sans acquisition de technologie.
    if groupe in ('Institut Firaks','Bescods') and (coup['tech'] or coup['cover']):
        return False
    # Base p.20 / extension p.13 : déplacement, anneau et station sans gain immédiat.
    if groupe in ('Institut Ambas','Institut Moweyds','Institut Ivits') and any(coup.get(champ) for champ in (
            'pv','gains','charge','jetons_i','jetons_iii','offres')):
        return False
    # Base p.20-21 : échange Ambas et progression Bescods sans paiement.
    if groupe in ('Institut Ambas','Bescods'):
        return tuple(coup['cout'])==(0,)*7 and (groupe!='Bescods' or pv_recherche_faction_valides(position,pid,groupe,coup))
    # Extension p. 13 : l'anneau et les tuiles de gain n'ont aucun coût.
    if groupe=='Institut Moweyds' or (groupe=='Bricolage' and not coup['construction']):
        return tuple(coup['cout'])==(0,)*7
    if groupe=='Institut Firaks':
        return tuple(coup['cout'])==(0,)*7 and coup['piste'] in (pistes(position,pid) or [0]) and pv_recherche_faction_valides(position,pid,groupe,coup)
    if groupe in ('Amélioration','Comptoir via Rébellion') and not effets_comptoir_valides(position,pid,coup):
        return False
    # Base p.13, 20, 24 : institut ordinaire, dont la tuile Alliance Gleens.
    race=position['players'][pid]['raceId']
    if not acquisition_construction_valide(position,pid,groupe,coup,race):
        return False
    special=AMELIORATIONS_VAISSEAUX.get(groupe)
    if special is not None or action in (39,40):
        return bool(special and action==special[0]
                    and coup['construction'] and coup['construction'][1]==special[1]
                    and tuple(coup['cout'])==special[2])
    # Base p. 13, action 3 : le tarif de l'amélioration ordinaire
    # dépend du voisinage actuel, jamais du tarif mémorisé dans l'offre.
    # Les actions à coût spécial (vaisseaux, Firaks) ont leurs propres règles.
    tarifs_amelioration={'Amélioration':(5,), 'Laboratoire':(6,),
                         'Institut':(9,), 'Académie':(7,8)}
    if coup['construction'] and groupe in tarifs_amelioration:
        coord,batiment=coup['construction']
        q,r=map(str,coord)
        case=position['map'].get(q,{}).get(r)
        if not case or batiment not in tarifs_amelioration[groupe] or action:
            return False
        if groupe=='Amélioration':
            voisin=any(distance(case,h)<=2
                       and any(str(b['playerId'])!=pid and b['buildingId']>=4
                               for b in h['buildings'])
                       for row in position['map'].values() for h in row.values())
            prix=(3 if voisin else 6,2)
        else:
            prix={'Laboratoire':(5,3),'Institut':(6,4),'Académie':(6,6)}[groupe]
        if tuple(coup['cout'])!=(*prix,0,0,0,0,0):
            return False
    return True



def acquisition_construction_valide(position,pid,groupe,coup,race):
    """Base p.13/21, extension p.13 : acquisition liée à la construction.
    Ne pas rejeter une amélioration sans tuile si aucune n'est accessible ;
    elle ne peut alors déclencher ni progression ni recouvrement.
    """
    if groupe=='Institut' and race!=18:
        return effets_institut_ordinaire_valides(position,pid,coup,race)
    acquisition=(groupe in ('Laboratoire','Laboratoire via Crépuscule','Institut')
                 or (groupe=='Académie' and coup['construction']))
    if not acquisition:
        return True
    if not coup['construction']:
        return False
    return offre_composite_valide(position,groupe,coup)


def effets_comptoir_valides(position,pid,coup):
    """Base p.13/24, extension p.13 : construction effective, seules primes dues."""
    return (coup['construction'] and coup['construction'][1]==5
            and not any(coup.get(k) for k in ('gains','charge','jetons_i','jetons_iii',
                'piste','tech','cover','tech_utilisee','tuile','artefact','anneau',
                'vaisseau','cible','booster_suivant','satellites','pierre_gaia','vers_gaia',
                'cohabitation'))
            and pv_construction_simple_valides(position,pid,coup,{'comptoir':1}))


def effets_institut_ordinaire_valides(position,pid,coup,race):
    """Base p.20 : tuile Gleens réservée, récompense immédiate, sans autre gain."""
    tuile=GLEENS_FED_TOKEN if race==4 else None
    return (coup['construction'] and coup['construction'][1]==9
            and coup['tuile']==tuile and coup['gains']==ALLIANCE_RESOURCES.get(tuile,{})
            and not any(coup.get(k) for k in ('charge','jetons_i','jetons_iii','tech','cover','piste',
                         'tech_utilisee','artefact','anneau','vaisseau','pierre_gaia','vers_gaia',
                         'cible','booster_suivant','satellites','cohabitation'))
            and pv_construction_simple_valides(position,pid,coup,{'académie ou institut':1,'alliance':int(race==4)}))


def gains_recherche_faction_valides(position,pid,coup,tuile):
    """Base p.15/22 : vérifier les gains bruts avant plafonds et paiements."""
    joueur=position['players'][pid]
    piste=coup['piste']
    accepte_qic=qic_income(joueur)
    gains,jetons=gains_recherche_immediats(piste,joueur['research'][piste]+1,accepte_qic) if piste else ({},0)
    for res,n in ALLIANCE_RESOURCES.get(tuile,{}).items():
        if res=='qic' and not accepte_qic:
            res='minerai'
        gains[res]=gains.get(res,0)+n
    i,iii=jetons_alliance(tuile)
    return (coup['gains']==gains and coup['jetons_i']==jetons+i and coup['jetons_iii']==iii
            and coup['charge']==charge_recherche(joueur,piste)
            and not any(coup.get(k) for k in ('tech','cover','tech_utilisee','pierre_gaia','vers_gaia')))


def recherche_directe_valide(position,pid,groupe,coup):
    """Base p.15/22, extension p.14 : paiement et effets du palier courant."""
    eclipse=groupe=='Recherche via Éclipse'
    cout=(0,0,2,0,3,0,0) if eclipse else (0,0,4,0,0,0,0)
    return (position['gamestate'].get('name')=='statePlayerTurn'
            and (coup['action'] or 0)==(41 if eclipse else 0)
            and tuple(coup['cout'])==cout
            and not any(coup.get(k) for k in ('construction','amelioration','artefact',
                    'anneau','vaisseau','alliance','passe','lieux','satellites','cible',
                    'booster_suivant','offres','cohabitation'))
            and coup['piste'] in pistes(position,pid)
            and pv_recherche_faction_valides(position,pid,groupe,coup))


def pv_recherche_faction_valides(position,pid,groupe,coup):
    """Base p.21-24 : gains et primes de recherche ; mine Navigation distincte."""
    piste=coup['piste']
    if not 0<=piste<=6:
        return False
    sommet=bool(piste and position['players'][pid]['research'][piste]==4)
    events={'recherche':int(bool(piste)),'comptoir':int(groupe=='Institut Firaks')}
    action=0
    tuile=None
    if piste==1 and sommet:
        tuile=int(position['board'].get('bonusFedToken') or 0)
        if tuile not in ALLIANCE_REWARDS:
            return False
        events['alliance']=1
        action=ALLIANCE_REWARDS[tuile][0]
    elif piste==4 and sommet:
        action=pv_sommet_gaia(compteurs(position,pid)[1])
    if coup['tuile']!=tuile or not gains_recherche_faction_valides(position,pid,coup,tuile):
        return False
    return pv_construction_simple_valides(position,pid,coup,events,action)


def effets_action_simple_valides(position,pid,groupe,coup):
    """Base p.13/16/23/24 : récompense immédiate, sans action parasite."""
    if position['gamestate'].get('name')!='statePlayerTurn':
        return False
    joueur=position['players'][pid]
    numero=coup['action'] if groupe=='Puissance' else coup['tech_utilisee']
    if (groupe=='Puissance' and coup['tech_utilisee']) or (groupe!='Puissance' and coup['action']):
        return False
    if groupe=='Académie' and coup['tech_utilisee']:
        return False
    attendu=recompense_action_simple(groupe,numero,joueur,{'fois':1})
    if attendu is None:
        return False
    cout,gains,jetons,charge,_=attendu
    return (tuple(coup['cout'])==(0,0,0,0,cout,0,0)
            and coup['gains']==gains and coup['jetons_i']==jetons
            and coup['jetons_iii']==0 and coup['charge']==charge
            and not any(coup.get(k) for k in ('construction','amelioration','piste','tech','cover',
                     'tuile','artefact','anneau','vaisseau','alliance','passe','lieux',
                     'satellites','cible','booster_suivant','pierre_gaia','vers_gaia','offres'))
            and pv_construction_simple_valides(position,pid,coup,{}))


def effets_formation_alliance_valides(position,pid,coup):
    """Base p.14/20/24, extension p.15 : paiement et récompense de formation.
    La minimalité globale des tracés reste un contrôle distinct.
    """
    joueur=position['players'][pid]
    tuile=coup['tuile']
    if tuile not in ALLIANCE_REWARDS:
        return False
    satellites=coup['satellites']
    n=len(satellites)
    ivits=joueur['raceId']==8
    cout=(0,0,0,n if ivits else 0,0,0 if ivits else n,0)
    gains=ALLIANCE_RESOURCES.get(tuile,{}).copy()
    if 'qic' in gains and not qic_income(joueur):
        gains['minerai']=gains.get('minerai',0)+gains.pop('qic')
    i,iii=jetons_alliance(tuile)
    return (coup['alliance'] and tuple(coup['cout'])==cout
            and geometrie_formation_valide(position,pid,distance,coup['lieux'],satellites)
            and coup['gains']==gains and coup['jetons_i']==i and coup['jetons_iii']==iii
            and not any(coup.get(k) for k in ('action','charge','construction','amelioration',
                    'piste','tech','cover','tech_utilisee','artefact','anneau','vaisseau',
                    'passe','cible','booster_suivant','pierre_gaia','vers_gaia','offres'))
            and pv_construction_simple_valides(position,pid,coup,{'alliance':1},ALLIANCE_REWARDS[tuile][0]))


def effets_projet_gaia_valides(position,pid,coup):
    """Base p.12, extension p.14 : projet sans colonisation ni récompense."""
    return (not any(coup.get(k) for k in ('gains','charge','jetons_i','jetons_iii',
                'construction','amelioration','piste','tech','cover','tech_utilisee',
                'tuile','artefact','anneau','vaisseau','alliance','passe','lieux',
                'satellites','booster_suivant','pierre_gaia','offres'))
            and pv_construction_simple_valides(position,pid,coup,{}))


def effets_placement_immediat_valides(position,pid,groupe,coup):
    """Base p.22/24, extension p.15 : pose perdue ou abandon de mine bonus."""
    if any(coup.get(k) for k in ('action','charge','jetons_i','jetons_iii',
            'amelioration','piste','tech','cover','tech_utilisee','tuile','artefact',
            'anneau','vaisseau','alliance','passe','satellites','cible',
            'booster_suivant','pierre_gaia','vers_gaia','cohabitation')):
        return False
    if groupe=='Mine bonus':
        return (not any(coup.get(k) for k in ('gains','lieux','offres'))
                and pv_construction_simple_valides(position,pid,coup,{}))
    if not coup['construction'] or coup['construction'][1]!=10:
        return False
    q,r=map(str,coup['construction'][0])
    case=position['map'].get(q,{}).get(r)
    if not case:
        return False
    joueur=position['players'][pid]
    secteurs={h['tileNum'] for row in position['map'].values() for h in row.values()
              if any(str(b['playerId'])==pid and b['buildingId']>=4 for b in h['buildings'])}
    nouveau=secteur_nouveau(case['tileNum'],secteurs)
    gains=bonus_darkaniens(joueur,nouveau)
    if connaissance:=bonus_geodens(joueur,True):
        gains['connaissance']=connaissance
    events={'mine':1,'nouveau type':1,'nouveau secteur':int(nouveau)}
    return (coup['gains']==gains
            and pv_construction_simple_valides(position,pid,coup,events))


def recompense_qic_directe_valide(position,pid,groupe,coup):
    """Rejouer les effets bruts exacts de la case commune, sans autre action."""
    if groupe=='Planète perdue' or (groupe=='Mine bonus' and not coup['construction']):
        return effets_placement_immediat_valides(position,pid,groupe,coup)
    if groupe in ('Projet Gaia','Projet Gaia via T. F. Mars','Booster Projet Gaia'):
        return effets_projet_gaia_valides(position,pid,coup)
    if groupe in ('Alliance sans satellite','Alliance avec satellites','Agrandir l’alliance Ivits'):
        return effets_formation_alliance_valides(position,pid,coup)
    if coup['alliance']:
        return False
    if groupe in ('Puissance','Action technologique') or (groupe=='Académie' and not coup['construction']):
        return effets_action_simple_valides(position,pid,groupe,coup)
    if groupe in ('Technologie QIC','Technologie via Rébellion','Alliance via QIC','Alliance via Crépuscule'):
        return offre_composite_valide(position,groupe,coup)
    if groupe not in ('Action QIC','Action QIC via T. F. Mars','Échange via Rébellion'):
        return True
    if position['gamestate'].get('name')!='statePlayerTurn':
        return False
    flotte=bool(position['board'].get('config',{}).get('lostFleet'))
    attendu=recompense_qic_directe(groupe,flotte,position['players'][pid],compteurs(position,pid)[1])
    if attendu is None:
        return False
    action,cout,pv,gains,events=attendu
    return (coup['action']==action and tuple(coup['cout'])==cout and coup['gains']==gains
            and not any(coup.get(k) for k in ('construction','amelioration','piste','tech','cover',
                     'tech_utilisee','tuile','artefact','anneau','vaisseau','alliance','passe','lieux',
                     'satellites','cible','booster_suivant','pierre_gaia','vers_gaia','charge','bols',
                     'jetons_i','jetons_iii'))
            and pv_construction_simple_valides(position,pid,coup,events,pv))



_OFFRES_COMPOSITES = ContextVar('offres_composites', default=None)


def generer_offres_composites(position):
    offres={}
    analyze(position,offres,ignorer_alliances=True)
    return offres


@contextmanager
def reutiliser_offres_composites(position):
    """Réutiliser les offres le temps d'un lot de rejeux du même état actif."""
    memorise=None

    def obtenir(etat):
        nonlocal memorise
        if etat is not position:
            return generer_offres_composites(etat)
        try:
            # Le format 2 distingue les types Python sans mémoriser le
            # partage des références. Les octets restent propres à ce lot.
            empreinte=serialiser_etat(etat,2)
        except (TypeError, ValueError):
            return generer_offres_composites(etat)
        if memorise is None or memorise[0]!=empreinte:
            memorise=(empreinte,generer_offres_composites(etat))
        return memorise[1]

    jeton=_OFFRES_COMPOSITES.set(obtenir)
    try:
        yield
    finally:
        _OFFRES_COMPOSITES.reset(jeton)


def offre_composite_valide(position,groupe,coup):
    """Base p.13/23, extension p.9/13/15 : offre composite courante.
    La génération contrôle l'identité, le coût, la possession de la tuile,
    l'accès et les effets immédiats. Exclure les métriques de notation.
    """
    if position['gamestate'].get('name')!='statePlayerTurn':
        return False
    obtenir=_OFFRES_COMPOSITES.get()
    offres=obtenir(position) if obtenir else generer_offres_composites(position)
    champs=('action','cout','gains','pv','bonus_manche','detail_pv','charge',
            'jetons_i','jetons_iii','tech','cover','piste','tuile','construction',
            'amelioration','tech_utilisee','artefact','anneau','vaisseau',
            'alliance','passe','lieux','satellites','cible','booster_suivant',
            'pierre_gaia','vers_gaia','offres')
    return any(g==groupe and all(e.get(k)==coup.get(k) for k in champs)
               for (g,_),e in offres.items())


def pv_construction_simple_valides(position,pid,coup,events,action=0):
    """Base p.24 : primes courantes d’une construction sans acquisition tech."""
    manche=bonus_manche(position['board'],events)
    active={t['techId'] for t in position['players'][pid]['techs'] if not t.get('isCovered')}
    detail,_=pv_declencheurs_technologies(active,events,{'fois':1})
    if manche:
        detail['Manche']=manche
    if action:
        detail['Action']=action
    return (coup['pv']==sum(detail.values()) and coup['bonus_manche']==manche
            and coup['detail_pv']==detail)


def effets_bruts_mine_valides(position,pid,coup,case,partage,events):
    """Base p.11/20-21, extension p.8/10/13/15 : effets de faction seulement."""
    joueur=position['players'][pid]
    extension=bool(position['board'].get('config',{}).get('lostFleet'))
    gains,charge=bonus_lantides(joueur,partage,case['planetType'],extension,len(position['players']))
    gains.update(bonus_darkaniens(joueur,events['nouveau secteur']))
    if connaissance:=bonus_geodens(joueur,events.get('nouveau type')):
        gains['connaissance']=connaissance
    return (coup['gains']==gains and coup['charge']==charge
            and not any(coup.get(k) for k in ('jetons_i','jetons_iii','amelioration',
                    'piste','tech','cover','tech_utilisee','tuile','artefact','anneau',
                    'vaisseau','alliance','passe','satellites','booster_suivant',
                    'pierre_gaia','vers_gaia')))


def effets_mine_valides(position,pid,coup,case,partage,terra):
    """Base p.24, extension p.14-15 : primes courantes de toute mine.
    La cible, le partage et les étapes effectives ont déjà été contrôlés
    par la transition commune des modes de construction.
    """
    joueur=position['players'][pid]
    pt=case['planetType']
    colonies=[h for row in position['map'].values() for h in row.values()
              if any(str(b['playerId'])==pid and b['buildingId']>=4 for b in h['buildings'])]
    events=evenements_mine(pt,partage,terra,pt not in types_colonises(joueur,colonies))
    events['nouveau secteur']=int(secteur_nouveau(case['tileNum'],{h['tileNum'] for h in colonies}))
    manche=bonus_manche(position['board'],events)
    detail={'Manche':manche,'Action':pv_action_mine(joueur['raceId'],pt,partage)}
    active={t['techId'] for t in joueur['techs'] if not t.get('isCovered')}
    # Tous les déclencheurs de mine/étape utilisent l'unité « fois ».
    declencheurs,_=pv_declencheurs_technologies(active,events,{'fois':1})
    detail.update(declencheurs)
    detail['Technologie 4']=pv_tech_gaia(active,events)
    detail={k:v for k,v in detail.items() if v}
    return (coup['pv']==sum(detail.values()) and coup['bonus_manche']==manche
            and coup['detail_pv']==detail
            and effets_bruts_mine_valides(position,pid,coup,case,partage,events))


def sous_choix_valide(position,groupe,coup,indice_paiement):
    """Sous-choix immédiat : réévaluer les effets sans conversion libre."""
    phases={'Recherche offerte':('stateResearchAdv',),'Technologie':('stateGainTech',),
            'Charge passive':('stateChargePwr',),'Revenus':('stateIncome','stateIncomeChoice'),
            'Phase Gaia':('stateGaiaRace1','stateGaiaRace14'),'Bricolage':('stateIncome','stateIncomeChoice'),
            'Placement initial':('stateSetupPlacePI','stateSetupPlaceMine'),
            'Booster initial':('stateSetupChooseBooster',)}
    if position['gamestate'].get('name') not in phases[groupe] or indice_paiement not in (None,0):
        return False
    choix={}
    analyze(position,choix,ignorer_alliances=True)
    return any(g==groupe and all(coup.get(k)==v for k,v in e.items())
               for (g,_),e in choix.items())


def rejouer_charge_passive(position,coup,indice_paiement):
    """Base p.17/20 : réponse ponctuelle, même après passage, sans action libre."""
    if not sous_choix_valide(position,'Charge passive',coup,indice_paiement):
        return None
    pid=str(position['gamestate']['active_player'])
    joueur=position['players'][pid]
    apres={**coup['bols'][0].appliquer(joueur),'score':joueur['score']+coup['pv']}
    # Marqueur terminal interne : le serveur doit désigner le prochain répondant.
    # Ne pas ouvrir stateConvert au joueur qui vient de répondre.
    return ({**position,'players':{**position['players'],pid:apres},
             'gamestate':{**position['gamestate'],'name':'stateChargePwrResolved','args':[]}},())


def rejouer_itars(position,coup,limite_placement,journal):
    """Base p.21 : quatre jetons Gaia par technologie, puis nouveau choix."""
    pid=str(position['gamestate']['active_player'])
    joueur=position['players'][pid]
    reserve=Reserve.joueur(joueur)
    paye=replace(reserve.bols,gaia=reserve.bols.gaia-4).appliquer(joueur)
    phase={**position,'players':{**position['players'],pid:paye},
           'gamestate':{**position['gamestate'],'name':'stateGainTech','args':[]}}
    choix={}
    analyze(phase,choix,ignorer_alliances=True)
    for (g,_),e in choix.items():
        if g=='Technologie' and all(e[k]==coup[k] for k in ('tech','cover','piste')):
            resultat=appliquer(phase,g,e,limite_placement,journal,indice_paiement=0)
            if resultat is None:
                return None
            fin,trace=resultat
            return {**fin,'gamestate':position['gamestate']},('Défausser 4 jetons Gaia',)+tuple(trace)
    return None


def rejouer_phase_initiale(position,groupe,coup,indice_paiement,limite_placement,journal):
    """Rejouer les lots restants ou le choix Gaia importé, pas l'ordre serveur."""
    if not sous_choix_valide(position,groupe,coup,indice_paiement):
        return None
    if groupe=='Phase Gaia' and coup['tech']:
        return rejouer_itars(position,coup,limite_placement,journal)
    pid=str(position['gamestate']['active_player'])
    joueur=position['players'][pid]
    solde=Reserve.joueur(joueur).changer(**coup['gains'])
    apres=coup['bols'][0].appliquer(joueur)
    apres.update(gold=solde.credits,ore=solde.minerai,knowledge=solde.connaissance,
                 qic=solde.qic,score=joueur['score']+coup['pv'])
    # Ces marqueurs locaux consomment seulement la décision importée.
    # BGA est responsable de l'ordre des joueurs et des phases suivantes.
    nom='stateIncomeResolved' if groupe=='Revenus' else 'stateGaiaResolved'
    return ({**position,'players':{**position['players'],pid:apres},
             'gamestate':{**position['gamestate'],'name':nom,'args':[]}},())


def rejouer_choix_bricolage(position,coup,indice_paiement):
    """Extension p.13 : choisir la tuile, sans utiliser son action de manche."""
    pid=str(position['gamestate']['active_player'])
    joueur=position['players'][pid]
    selection=choisir_bricolage(joueur,position['board'],coup.get('tuile_bricolage'))
    if selection is None or not sous_choix_valide(position,'Bricolage',coup,indice_paiement):
        return None
    phase=position['gamestate']
    if coup['bols']:
        selection=coup['bols'][0].appliquer(selection)
        phase={**phase,'name':'stateIncomeResolved','args':[]}
    # Sans lots exportés, choisir la tuile seule ; aucun revenu supposé.
    return ({**position,'players':{**position['players'],pid:selection},'gamestate':phase},())


def rejouer_installation(position,groupe,coup,indice_paiement):
    """Base p.7/19, extension p.7-8/13 : une décision locale d'installation."""
    if not sous_choix_valide(position,groupe,coup,indice_paiement):
        return None
    pid=str(position['gamestate']['active_player'])
    joueur=position['players'][pid]
    if groupe=='Placement initial':
        (q,r),piece=coup['construction']
        q,r=str(q),str(r)
        carte=position['map']
        case=carte[q][r]
        if joueur['buildings'][str(piece)]<=0 or case['buildings']:
            return None
        stocks={**joueur['buildings'],str(piece):joueur['buildings'][str(piece)]-1}
        apres={**joueur,'buildings':stocks}
        pose={'playerId':int(pid),'buildingId':piece,'isPartOfFed':0}
        suite={**position,'map':{**carte,q:{**carte[q],r:{**case,'buildings':[pose]}}}}
    else:
        booster=coup['booster_suivant']
        if joueur.get('boosterId') or booster not in map(int,position['board']['availBoosters']):
            return None
        apres={**joueur,'boosterId':booster}
        board=position['board']
        suite={**position,'board':{**board,'availBoosters':[b for b in board['availBoosters'] if int(b)!=booster]}}
    suite={**suite,'players':{**position['players'],pid:apres},
           'gamestate':{**position['gamestate'],'name':'stateSetupResolved','args':[]}}
    # Le revenu exporté (s'il existe) exclut le booster et doit refléter la pièce posée.
    if groupe=='Placement initial':
        suite=actualiser_revenu(position,suite,pid,coup)
    return suite,()


def rejouer_sous_phase(position,groupe,coup,indice_paiement,limite_placement,journal):
    if groupe in ('Placement initial','Booster initial'):
        return rejouer_installation(position,groupe,coup,indice_paiement)
    if groupe=='Charge passive':
        return rejouer_charge_passive(position,coup,indice_paiement)
    if groupe=='Bricolage':
        return rejouer_choix_bricolage(position,coup,indice_paiement)
    return rejouer_phase_initiale(position,groupe,coup,indice_paiement,limite_placement,journal)


def offres_charge_rejeu(position,pid,coup):
    """Une construction rejouée utilise les structures actuellement voisines."""
    if not coup['construction']:
        return {}
    q,r=map(str,coup['construction'][0])
    cases=(h for row in position['map'].values() for h in row.values())
    return offres_charge_passive(position['players'],pid,position['map'][q][r],cases,distance)


def gain_geodens_valide(position, pid, groupe, coup):
    """Rejeter une offre de mine dont le gain Géodens n'est plus dû (base p. 21)."""
    joueur=position['players'][pid]
    construction=coup['construction']
    if joueur['raceId']!=9 or not construction or construction[1] not in (4,10) or groupe=='Placement initial':
        return True
    (q,r),nature=construction
    case=position['map'].get(str(q),{}).get(str(r))
    if case is None:
        return False
    types=types_colonises(joueur,(h for row in position['map'].values() for h in row.values()
                                  if any(str(b['playerId'])==pid and b['buildingId']>=4 for b in h['buildings'])))
    type_cible=10 if nature==10 else case['planetType']
    return coup['gains'].get('connaissance',0)==bonus_geodens(joueur,type_cible not in types)


def gain_darkaniens_valide(position, pid, groupe, coup):
    """V128 : valider le gain de colonisation sur l'état courant."""
    joueur=position['players'][pid]
    construction=coup['construction']
    if joueur['raceId']!=16 or not construction or construction[1] not in (4,10) or groupe=='Placement initial':
        return True
    q,r=map(str,construction[0])
    case=position['map'].get(q,{}).get(r)
    if case is None:
        return False
    secteurs={h['tileNum'] for row in position['map'].values() for h in row.values()
              if any(str(b['playerId'])==pid and b['buildingId']>=4 for b in h['buildings'])}
    return coup['gains']==bonus_darkaniens(joueur,secteur_nouveau(case['tileNum'],secteurs))


def effets_artefact_colonisation_valides(position, groupe, coup):
    """Extension p.9/15 : coût et effets courants de chaque artefact.
    Comparer aussi les acquisitions composites et les réactivations.
    """
    if groupe=='Explorer':
        # Extension p.9 : seule la charge du rang courant est recalculée
        # dans appliquer, y compris si un adversaire a exploré entre-temps.
        pid=str(position['gamestate']['active_player'])
        prix=7 if position['players'][pid]['raceId']==10 else 5
        return (not any(coup.get(k) for k in ('gains','jetons_i','jetons_iii','construction',
                    'amelioration','piste','tech','cover','tech_utilisee','tuile','artefact',
                    'anneau','alliance','passe','lieux','satellites','cible','booster_suivant',
                    'vers_gaia','offres'))
                and pv_construction_simple_valides(position,pid,coup,{},-prix))
    if groupe!='Artefact':
        return True
    return offre_composite_valide(position,groupe,coup)


def appliquer(position, groupe, coup, limite_placement=None, journal=None, indice_paiement=None, *, arreter_alliances=None, minorer_pose=False):
    if groupe in ('Charge passive','Revenus','Phase Gaia','Placement initial','Booster initial') or (groupe=='Bricolage' and position['gamestate'].get('name') in ('stateIncome','stateIncomeChoice')):
        return rejouer_sous_phase(position,groupe,coup,indice_paiement,limite_placement,journal)
    if groupe not in GROUPES:
        return None
    action=coup['action']
    board_depart=position['board']
    utilisees=board_depart['usedActions']
    if action and (not 0<action<len(utilisees) or utilisees[action]):
        return None
    pid = str(position['gamestate']['active_player'])
    joueur = position['players'][pid]
    fleet=bool(board_depart.get('config',{}).get('lostFleet'))
    # Base p. 10 et 15 ; extension p. 9-10 : une case commune,
    # une exploration ou un artefact constituent l'action du tour.
    # Les sous-choix (technologie, mine bonus, planète perdue) restent
    # possibles, mais ne permettent pas de déclencher une autre action.
    if (action in range(1,13) or action in ACTIONS_VAISSEAUX
            or groupe in ACTIONS_PRINCIPALES):
        if position['gamestate'].get('name')!='statePlayerTurn':
            return None
    if action in ACTIONS_QIC_BASE and fleet:
        return None  # Les trois cases de base sont recouvertes par l'extension.
    if action in ACTIONS_VAISSEAUX:
        type_vaisseau=ACTIONS_VAISSEAUX[action]
        ships=(board_depart.get('lostFleet') or {}).get('ships',[])
        if not fleet or not any(v['type']==type_vaisseau and pid in map(str,v['playerIds'])
                                for v in ships):
            return None
    if statut_adverse(joueur)=='a passé':
        return None
    charge=coup['charge']
    if groupe=='Explorer':
        # Livret extension p. 9 : la charge dépend de la place effectivement
        # occupée, pas de celle libre au moment où le coup a été généré.
        flotte=board_depart.get('lostFleet') or {}
        cible=next((v for v in flotte.get('ships',[]) if v['type']==coup['vaisseau']),None)
        if (not fleet or cible is None or pid in map(str,cible['playerIds'])
                or len(cible['playerIds'])>=4 or not joueur.get('numShuttles',0)
                or joueur['score']<(7 if joueur['raceId']==10 else 5)
                or (joueur['raceId']==5 and joueur.get('race5brainstonePos',0)<=0)):
            return None
        # Extension p. 9, action 11 et p. 14 : la portée dépend de la
        # position actuelle et du mode d'exploration effectivement utilisé.
        if action not in (None,0,14,16,37) or (action==16 and joueur['raceId']!=4):
            return None
        cases=[h for row in position['map'].values() for h in row.values()]
        navire=next((h for h in cases if h['planetType']==cible['type']),None)
        if navire is None:
            return None
        dist=min((distance(navire,h) for h in cases
                  if any(str(b['playerId'])==pid and b['buildingId']>=3 for b in h['buildings'])),
                 default=None)
        if dist is None:
            return None
        reach=NAVIGATION_RANGE[joueur['research'][2]]+int(any(
            t['techId']==41 and not t.get('isCovered') for t in joueur['techs']))
        extra={14:3,16:2,37:3}.get(action,0)
        qic=max(0,(dist-reach-extra+1)//2)
        attendu=(0,0,int(action==37),qic,0,int(joueur['raceId'] in (13,14)),0)
        if tuple(coup['cout'])!=attendu or bool(coup['pierre_gaia'])!=(joueur['raceId']==5):
            return None
        charge=(0,2,2,3)[len(cible['playerIds'])]
    # Livret de base p. 20-21, appendice I : vérifier les pouvoirs
    # personnels sur l'état courant, avant de calculer les paiements.
    races_institut={'Institut Ambas':6,'Institut Ivits':8,'Institut Firaks':11}
    # Base p. 10 et 16, appendice I p. 20-21 ; extension p. 13.
    # Les pouvoirs de faction qui occupent un tour ne peuvent être rejoués
    # dans une phase de réponse/choix, ni cumuler une autre action.
    if groupe in (*races_institut, 'Bescods', 'Institut Moweyds'):
        if position['gamestate'].get('name')!='statePlayerTurn' or action:
            return None
    if groupe in races_institut:
        if (joueur['raceId']!=races_institut[groupe] or int(joueur['buildings']['9'])!=0
                or joueur['hasUsedPiAction']):
            return None
    if groupe=='Institut Ambas':
        types=[]
        for coord in coup['lieux']:
            q,r=map(str,coord)
            case=position['map'].get(q,{}).get(r)
            if not case or case['planetType']==10:
                return None
            types.extend(b['buildingId'] for b in case['buildings']
                         if str(b['playerId'])==pid and b['buildingId'] in (4,9))
        if len(coup['lieux'])!=2 or sorted(types)!=[4,9]:
            return None
    if groupe=='Institut Ivits':
        if len(coup['lieux'])!=1:
            return None
        q,r=map(str,next(iter(coup['lieux'])))
        case=position['map'].get(q,{}).get(r)
        if not case or case['planetType'] or any(b['buildingId']==3 for b in case['buildings']):
            return None
        personnels=[(h,b) for row in position['map'].values() for h in row.values()
                     for b in h['buildings'] if str(b['playerId'])==pid]
        if sum(b['buildingId']==3 for _,b in personnels)>=6:
            return None
        portee=NAVIGATION_RANGE[joueur['research'][2]]+int(any(
            t['techId']==41 and not t.get('isCovered') for t in joueur['techs']))
        dist=min((distance(case,h) for h,b in personnels if b['buildingId']>=3),default=None)
        if dist is None or tuple(coup['cout'])!=(0,0,0,max(0,(dist-portee+1)//2),0,0,0):
            return None
    if groupe=='Institut Firaks':
        if not coup['construction'] or coup['construction'][1]!=5:
            return None
        q,r=map(str,coup['construction'][0])
        case=position['map'].get(q,{}).get(r)
        if (not case or case['planetType']==10 or not int(joueur['buildings']['5'])
                or not any(str(b['playerId'])==pid and b['buildingId']==6 for b in case['buildings'])):
            return None
    if groupe=='Bescods':
        piste=coup['piste']
        if (joueur['raceId']!=12 or joueur['hasUsedPiAction'] or not 1<=piste<=6
                or joueur['research'][piste]!=min(joueur['research'][1:])):
            return None
    if groupe=='Bricolage':
        # Extension p. 13 : seule la tuile courante de la bonne moitié
        # de partie peut être utilisée, une fois, avec l'institut construit.
        tink=joueur.get('activeTinkerTokenId',0)
        eligibles=range(1,4) if board_depart['roundNum']<=3 else range(4,7)
        if (not fleet or joueur['raceId']!=15 or int(joueur['buildings']['9'])!=0
                or joueur['hasUsedPiAction'] or position['gamestate']['name']!='statePlayerTurn'
                or action!=45 or tink not in eligibles or coup.get('tuile_bricolage')!=tink
                or bool(coup['construction'])!=(tink in (1,4))):
            return None
    if groupe=='Institut Moweyds':
        # Extension p. 13 : anneau sur un bâtiment personnel non équipé,
        # institut construit, stock disponible et une utilisation par manche.
        if (not fleet or joueur['raceId']!=17 or int(joueur['buildings']['9'])!=0
                or joueur['hasUsedPiAction'] or not coup.get('anneau')):
            return None
        q,r=map(str,coup['anneau'])
        case=position['map'].get(q,{}).get(r)
        if not case or not case['planetType']:
            return None
        personnels=[b for b in case['buildings']
                     if str(b['playerId'])==pid and b['buildingId']>=4]
        if not personnels or any(b.get('hasRing') for b in personnels):
            return None
        if sum(bool(b.get('hasRing')) for row in position['map'].values()
               for h in row.values() for b in h['buildings']
               if str(b['playerId'])==pid)>=6:
            return None
    if coup.get('artefact'):
        # Une offre calculée avant le tour adverse peut être périmée.
        # L'accès personnel au Crépuscule et le stock sont des préconditions.
        artefact=int(coup['artefact'])
        flotte=position['board'].get('lostFleet') or {}
        twilight=next((v for v in flotte.get('ships',[]) if v['type']==18),None)
        if (not fleet or artefact in map(int,joueur['artifacts']) or not twilight
                or pid not in map(str,twilight.get('playerIds',[]))
                or artefact not in {int(x) for x in twilight.get('availArtifacts',[]) if x}):
            return None
    booster_requis={13:1,14:2,15:14}.get(coup['action'])
    if booster_requis and joueur['boosterId']!=booster_requis:
        return None
    # Base p. 13 et 16, action 7 ; extension p. 14, appendice III.
    # Les actions personnelles sont exclusives et ne sont jouables que
    # pendant le tour normal, même lorsqu'une offre ancienne est réutilisée.
    academie_action=groupe=='Académie' and not coup['construction']
    tech_action=bool(coup['tech_utilisee'])
    if action in range(13,18) or academie_action or tech_action:
        if position['gamestate'].get('name')!='statePlayerTurn':
            return None
    # Extension p. 11, action 7 : le jeton personnel est réservé à sa
    # faction et à la famille d'action prévue, sans autre action cumulée.
    pouvoirs_exploration={'Exploration Gleens':16,'Exploration des Géants':17}
    requis=pouvoirs_exploration.get(groupe)
    if requis is not None and (action!=requis or not coup['construction']
                               or coup['construction'][1]!=4):
        return None
    if action in (16,17):
        familles=('Exploration Gleens','Projet Gaia','Explorer') if action==16 else ('Exploration des Géants',)
        if not fleet or joueur['raceId']!={16:4,17:18}[action] or groupe not in familles:
            return None
    if academie_action:
        if joueur['buildings']['8'] or joueur['hasUsedAcademyAction'] or action or tech_action:
            return None
    if tech_action and (action or academie_action):
        return None
    # Base p.13 et 15 : un choix offert est un sous-choix immédiat,
    # non une action principale. Réévaluer l'offre (niveau, récompenses,
    # coût et contraintes) sur la position courante, sans conversion libre.
    if groupe in ('Recherche offerte','Technologie'):
        if not sous_choix_valide(position,groupe,coup,indice_paiement):
            return None
        indice_paiement=0
    if groupe in ('Recherche','Recherche via Éclipse') and not recherche_directe_valide(position,pid,groupe,coup):
        return None
    if not (tarif_amelioration_valide(position,pid,groupe,coup) and gain_geodens_valide(position,pid,groupe,coup) and gain_darkaniens_valide(position,pid,groupe,coup) and effets_artefact_colonisation_valides(position,groupe,coup) and recompense_qic_directe_valide(position,pid,groupe,coup)):
        return None
    piste = coup['piste']
    sommet=bool(piste and joueur['research'][piste]==4)
    if piste and joueur['research'][piste]>=5:
        return None
    if sommet and any(p['research'][piste]==5 for p in position['players'].values()):
        return None
    technologie=coup['tech']
    if technologie and not any(t==technologie and c==coup['cover'] and piste in tracks
                               for t,c,tracks in technologies(position,pid)[0]):
        return None
    a_retourner=int(sommet)+int(bool(coup['cover']))
    if sum(bool(t['isGreen']) for t in joueur['fedTiles'])<a_retourner:
        return None
    # Les offres réutilisées doivent encore correspondre à la portée et au
    # coût actuels. Livret de base p. 12/22, extension p. 14.
    if groupe in ('Projet Gaia','Projet Gaia via T. F. Mars','Booster Projet Gaia'):
        q,r=map(str,coup['cible'])
        case=position['map'].get(q,{}).get(r)
        if not case or case['planetType']!=9 or case['buildings'] or not joueur['numAvailGaiaformers']:
            return None
        normal=groupe=='Projet Gaia'
        if normal:
            if action not in (None,0,14,16,37):
                return None
            if action==16 and (not fleet or joueur['raceId']!=4):
                return None
            tokens=GAIA_COST[joueur['research'][4]]
            if not tokens:
                return None
        else:
            if not fleet or action!=(38 if groupe=='Projet Gaia via T. F. Mars' else 15):
                return None
            tokens=0
        extra={14:3,16:2,37:3}.get(action,0)
        reach=NAVIGATION_RANGE[joueur['research'][2]]+int(any(
            t['techId']==41 and not t.get('isCovered') for t in joueur['techs']))
        dist=min((distance(case,h) for row in position['map'].values() for h in row.values()
                  if any(str(b['playerId'])==pid and b['buildingId']>=3 for b in h['buildings'])),
                 default=None)
        if dist is None:
            return None
        qic=max(0,(dist-reach-extra+1)//2)
        attendu=(0,0,int(action==37),qic,2*int(action==38),tokens,1)
        if tuple(coup['cout'])!=attendu or bool(coup['vers_gaia'])!=normal:
            return None
    # Base p. 11-12, action 1 ; extension p. 10 : une offre de
    # mine ordinaire conserve sa cible mais pas nécessairement son tarif.
    # Les actions à prix spécial et les mines bonus sont traitées à part.
    modes_mine={'Mine ordinaire':(0,0,0),
                'Mine avec 1 étape offerte':(11,1,3),
                'Mine avec 2 étapes offertes':(12,2,5),
                'Booster terraformation':(13,1,0),
                'Booster portée':(14,0,0),
                'Exploration Gleens':(16,0,0),
                'Exploration des Géants':(17,2,0),
                'Mine via T. F. Mars':(35,1,0),
                'Astéroïde via Éclipse':(36,0,0),
                'Mine via le Crépuscule':(37,0,0)}
    if groupe=='Bricolage' and tink in (1,4):
        modes_mine[groupe]=(45,{1:1,4:3}[tink],0)
    bonus_mine=groupe=='Mine bonus'
    bonus=board_depart.get('lostFleet') or {} if bonus_mine else {}
    gratuite=bool(bonus.get('extraMineFree'))
    if bonus_mine:
        # Extension p. 15, appendices V-VI : une mine bonus appartient
        # exclusivement au sous-choix immédiat de la technologie/alliance.
        if (not fleet or position['gamestate'].get('name')!='stateExtraMineBuild'
                or action):
            return None
        if coup['construction']:
            modes_mine[groupe]=(0,bonus.get('extraMineSteps',0),0)
        elif any(coup['cout']):
            return None
    if groupe in modes_mine:
        action_attendue,etapes_offertes,puissance=modes_mine[groupe]
        phase_mine='stateExtraMineBuild' if bonus_mine else 'statePlayerTurn'
        if (position['gamestate'].get('name')!=phase_mine
                or (action or 0)!=action_attendue
                or not coup['construction'] or coup['construction'][1]!=4):
            return None
        q,r=map(str,coup['construction'][0])
        case=position['map'].get(q,{}).get(r)
        if not case or not joueur['buildings']['4']:
            return None
        pt=case['planetType']
        pieces=case['buildings']
        partage=cohabitation_possible(joueur['raceId'],pid,case)
        gaiaforme=(pt==8 and any(str(b['playerId'])==pid and b['buildingId']==2
                                  for b in pieces))
        if (pt not in range(1,13) or pt==9 or (pt==10 and not partage)
                or (pieces and not (partage or gaiaforme))
                or partage!=bool(coup.get('cohabitation'))):
            return None
        asteroide=pt==11 and not partage
        if action_attendue==36 and not asteroide:
            return None
        terra=0 if partage or gaiaforme else terraforming(joueur,pt)
        if etapes_offertes and not terra and not bonus_mine:
            return None
        minerai=int(not asteroide and not gratuite)+TERRAFORM_COST[joueur['research'][1]]*max(0,terra-etapes_offertes)
        qic=0
        if not gaiaforme and not bonus.get('extraMineUnlimited'):
            portee=NAVIGATION_RANGE[joueur['research'][2]]+int(any(
                t['techId']==41 and not t.get('isCovered') for t in joueur['techs']))
            dist=min((distance(case,h) for row in position['map'].values() for h in row.values()
                      if any(str(b['playerId'])==pid and b['buildingId']>=3 for b in h['buildings'])),
                     default=None)
            if dist is None:
                return None
            qic=max(0,(dist-portee-{14:3,16:2,37:3}.get(action_attendue,0)-bonus.get('extraMineDist',0)+1)//2)
        if pt==8 and not partage and not gaiaforme:
            if joueur['raceId']==4:
                minerai+=1
            else:
                qic+=2 if joueur['raceId'] in (15,16,18) else 1
        credits=(0 if asteroide or gratuite else 2)+{35:3,36:6}.get(action_attendue,0)
        attendu=(credits,minerai,int(action_attendue==37),qic,puissance,0,
                 int(asteroide and action_attendue!=36))
        if tuple(coup['cout'])!=attendu or coup['vers_gaia'] or coup['pierre_gaia'] or not effets_mine_valides(position,pid,coup,case,partage,terra):
            return None
    # Base p. 22 (Navigation 5), p. 11 (portée) : placement immédiat
    # unique, hors stock de mines, avec seulement le coût actuel de portée.
    if groupe=='Planète perdue':
        if (position['gamestate'].get('name')!='statePlaceLost'
                or joueur['research'][2]!=5 or action
                or not coup['construction'] or coup['construction'][1]!=10):
            return None
        q,r=map(str,coup['construction'][0])
        case=position['map'].get(q,{}).get(r)
        if not case or case['planetType'] or case['buildings']:
            return None
        portee=NAVIGATION_RANGE[joueur['research'][2]]+int(any(
            t['techId']==41 and not t.get('isCovered') for t in joueur['techs']))
        dist=min((distance(case,h) for row in position['map'].values() for h in row.values()
                  if any(str(b['playerId'])==pid and b['buildingId']>=3 for b in h['buildings'])),
                 default=None)
        if dist is None or tuple(coup['cout'])!=(0,0,0,max(0,(dist-portee+1)//2),0,0,0):
            return None
        if coup['vers_gaia'] or coup['pierre_gaia']:
            return None
    moteur = Conversions(joueur, bool(position['board'].get('config',{}).get('lostFleet')))
    paiements = moteur.premiers_paiements(tuple(coup['cout']),coup['vers_gaia'],coup['pierre_gaia'])
    if not paiements:
        return None
    estimation = Evaluation.position(position,pid)
    def valeur_paiement(indice):
        chemin,solde=paiements[indice]
        return (estimation.total(solde),
                solde.credits+2*solde.minerai+2*solde.connaissance+3*solde.qic,-len(chemin))
    if indice_paiement is None:
        indice_paiement=max(range(len(paiements)),key=valeur_paiement)
    elif not 0<=indice_paiement<len(paiements):
        return None
    chemin,solde=paiements[indice_paiement]
    if journal is not None:
        journal.update(paiement=list(chemin),indice_paiement=indice_paiement,nombre_paiements=len(paiements))
    solde = solde.changer(**coup['gains'])
    b = replace(solde.bols, i=solde.bols.i+coup['jetons_i'], iii=solde.bols.iii+coup['jetons_iii'])
    if coup['pierre_gaia']:
        b=replace(b,pierre=0)
    apres = b.charger(charge, True)[0].appliquer(joueur)
    apres.update(gold=solde.credits,ore=solde.minerai,knowledge=solde.connaissance,qic=solde.qic,
                 numAvailGaiaformers=solde.gaiaformeurs,score=joueur['score']+coup['pv'])
    board = dict(position['board'])
    carte = position['map']
    if joueur['raceId']==10:
        convertis=joueur['numAvailGaiaformers']-solde.gaiaformeurs-coup['cout'][6]
        apres['numGaiaformersInGaiaArea']=joueur.get('numGaiaformersInGaiaArea',0)+convertis
    if groupe in ('Projet Gaia','Projet Gaia via T. F. Mars','Booster Projet Gaia'):
        q,r=map(str,coup['cible'])
        case=carte[q][r]
        if case['planetType']!=9 or case['buildings']:
            return None
        piece={'playerId':int(pid),'buildingId':2,'isPartOfFed':0}
        carte={**carte,q:{**carte[q],r:{**case,'buildings':[piece],'planetType':9 if coup['vers_gaia'] else 8}}}
    if groupe in ('Bricolage','Bescods','Institut Ambas','Institut Firaks','Institut Ivits','Institut Moweyds'):
        if joueur['hasUsedPiAction']:
            return None
        apres['hasUsedPiAction']=1
    if groupe=='Explorer':
        flotte=board['lostFleet']
        cible=next((s for s in flotte['ships'] if s['type']==coup['vaisseau']),None)
        apres['numShuttles']=joueur['numShuttles']-1
        board['lostFleet']={**flotte,'ships':[
            {**s,'playerIds':[*s['playerIds'],int(pid)]} if s is cible else s for s in flotte['ships']]}
    if coup.get('anneau'):
        carte=poser_anneau(position,pid,coup['anneau'])
    if groupe=='Institut Ambas':
        for coord in coup['lieux']:
            q,r=map(str,coord)
            case=carte[q][r]
            pieces=[{**piece,'buildingId':9 if piece['buildingId']==4 else 4}
                    if str(piece['playerId'])==pid and piece['buildingId'] in (4,9) else piece
                    for piece in case['buildings']]
            carte={**carte,q:{**carte[q],r:{**case,'buildings':pieces}}}
    if groupe=='Institut Ivits':
        q,r=map(str,next(iter(coup['lieux'])))
        case=carte[q][r]
        if case['planetType'] or any(b['buildingId']==3 for b in case['buildings']):
            return None
        station={'playerId':int(pid),'buildingId':3,'isPartOfFed':0}
        carte={**carte,q:{**carte[q],r:{**case,'buildings':[*case['buildings'],station]}}}
        carte=etendre_alliance(carte,(int(q),int(r)),pid)
    if coup['alliance']:
        tuile=coup['tuile']
        stocks=list(board.get('availFedTokens',[]))
        if tuile<len(stocks) and stocks[tuile]:
            stocks[tuile]-=1
            board['availFedTokens']=stocks
        else:
            flotte=board.get('lostFleet') or {}
            source=next((s for s in flotte.get('ships',[]) if s.get('availFedTokenId')==tuile
                         and pid in map(str,s['playerIds'])),None)
            if source is None:
                return None
            board['lostFleet']={**flotte,'ships':[{**s,'availFedTokenId':0} if s is source else s for s in flotte['ships']]}
        apres['fedTiles']=[*joueur['fedTiles'],{'fedTokenId':tuile,'isGreen':int(tuile!=1)}]
        for coord in coup['lieux']:
            q,r=map(str,coord)
            case=carte[q][r]
            pieces=[{**b,'isPartOfFed':1} if str(b['playerId'])==pid else b for b in case['buildings']]
            if coord in coup['satellites']:
                pieces.append({'playerId':int(pid),'buildingId':1,'isPartOfFed':1})
            carte={**carte,q:{**carte[q],r:{**case,'buildings':pieces}}}
    if coup['construction']:
        (q,r), batiment = coup['construction']
        q,r = str(q),str(r)
        case = carte[q][r]
        perdue=batiment==10
        if perdue:
            if case['planetType'] or case['buildings']:
                return None
            case={**case,'planetType':10}
            batiment=4
        pieces = [dict(b) for b in case['buildings']]
        piece = next((b for b in pieces if str(b['playerId'])==pid),None)
        ancien = piece['buildingId'] if piece else 0
        if not perdue and not joueur['buildings'][str(batiment)]:
            return None
        if batiment==4 and (ancien not in (0,2) or ancien==2 and case['planetType']!=8):
            return None
        if batiment==4 and not perdue:
            # Une colonisation libre et une cohabitation ont des coûts et bonus différents.
            partage=cohabitation_possible(joueur['raceId'],pid,case)
            if partage!=bool(coup.get('cohabitation')) or (ancien==0 and pieces and not partage):
                return None
        if batiment!=4:
            if joueur['raceId']==2 and any(str(b['playerId'])!=pid and b['buildingId']>=4 for b in pieces):
                return None
            sources={5:(6,) if groupe=='Institut Firaks' else (4,),
                     6:(5,),7:(5 if joueur['raceId']==12 else 6,),
                     8:(5 if joueur['raceId']==12 else 6,),9:(6 if joueur['raceId']==12 else 5,)}
            if ancien not in sources[batiment] or case['planetType']==10:
                return None
        if ancien==2:
            apres['numAvailGaiaformers']+=1
        if piece is None:
            piece={'playerId':int(pid),'buildingId':batiment,'isPartOfFed':0}
            pieces.append(piece)
        else:
            piece['buildingId']=batiment
        reserves = dict(joueur['buildings'])
        if ancien>=4:
            reserves[str(ancien)]+=1
        if not perdue:
            reserves[str(batiment)]-=1
        apres['buildings']=reserves
        carte={**carte,q:{**carte[q],r:{**case,'buildings':pieces}}}
        if batiment==4 and ancien in (0,2):
            carte=etendre_alliance(carte,(int(q),int(r)),pid)
    if coup['tech_utilisee']:
        tuile=next((t for t in joueur['techs'] if t['techId']==coup['tech_utilisee']),None)
        if not tuile or tuile.get('isActionUsed') or tuile.get('isCovered'):
            return None
        apres['techs']=[{**t,'isActionUsed':1} if t is tuile else t for t in joueur['techs']]
    if coup['tech']:
        tid=coup['tech']
        apres['techs']=[{**t,'isCovered':1} if t['techId']==coup['cover'] else t for t in joueur['techs']]
        apres['techs'].append({'techId':tid,'isCovered':0,'isActionUsed':0,'coveredTechId':coup['cover'] or 0})
        if coup['cover']:
            board['advTechs']=[0 if t==tid else t for t in board['advTechs']]
    if a_retourner:
        tuiles=[dict(t) for t in joueur['fedTiles']]
        for tuile in (t for t in tuiles if t['isGreen']):
            tuile['isGreen']=0
            a_retourner-=1
            if not a_retourner:
                break
        apres['fedTiles']=tuiles
    if coup['tuile'] and (sommet and piste==1 or groupe=='Institut' and joueur['raceId']==4):
        tuile=coup['tuile']
        apres['fedTiles']=[*apres['fedTiles'],{'fedTokenId':tuile,'isGreen':int(tuile!=1)}]
    if piste:
        apres['research']=list(joueur['research'])
        apres['research'][piste]+=1
        if piste==4 and apres['research'][piste] in (1,3,4):
            apres['numAvailGaiaformers']+=1
    if coup['action']:
        board['usedActions']=list(board['usedActions'])
        board['usedActions'][coup['action']]=int(pid)
    if groupe=='Académie' and not coup['construction']:
        apres['hasUsedAcademyAction']=1
    if coup['artefact']:
        identifiant=coup['artefact']
        apres['artifacts']=[*joueur['artifacts'],identifiant]
        flotte=board['lostFleet']
        board['lostFleet']={**flotte,'ships':[
            {**s,'availArtifacts':[a for a in s['availArtifacts'] if int(a or 0)!=identifiant]}
            if s['type']==18 else s for s in flotte['ships']]}
    if coup['passe']:
        suivant=coup['booster_suivant']
        dernier=board['roundNum']==MANCHE_FINALE
        disponibles=list(board['availBoosters'])
        if dernier:
            if suivant:
                return None
        elif suivant not in disponibles or suivant==joueur['boosterId']:
            return None
        else:
            disponibles.remove(suivant)
        if joueur['boosterId']:
            disponibles.append(joueur['boosterId'])
        board['availBoosters']=disponibles
        apres.update(hasPassed=1,boosterId=suivant or 0)
    joueurs={**position['players'],pid:apres}
    for autre,offre in offres_charge_rejeu(position,pid,coup).items():
        if offre:
            voisin=joueurs[autre]
            estimation=Evaluation.position(position,autre)
            reserve=Reserve.joueur(voisin)
            # Une réponse adverse reste un choix simulé. En cas d'égalité,
            # conserver les PV, puis préférer une charge gratuite au refus.
            nom,bols,prix=max(reactions(voisin,offre),key=lambda option: (
                estimation.total(replace(reserve,bols=option[1]))-option[2],
                -option[2], option[0]!='Décliner'))
            if journal is not None:
                journal.setdefault('charges_passives',[]).append(dict(joueur=autre,offre=offre,choix=nom,cout_pv=prix))
            if nom!='Décliner':
                joueurs[autre]={**bols.appliquer(voisin),'score':voisin['score']-prix}
    suivant={**position,'players':joueurs,'board':board,'map':carte}
    suivant=actualiser_revenu(position,suivant,pid,coup)
    if coup['tuile']==11:
        phase={**suivant,'gamestate':{**suivant['gamestate'],'name':'stateGainTech'}}
        choix={}
        analyze(phase,choix)
        meilleur=float('-inf')
        reactions_retenues=[]
        for (famille,label),tech in choix.items():
            sous_journal={} if journal is not None else None
            resultat=appliquer(phase,famille,tech,limite_placement,sous_journal, arreter_alliances=arreter_alliances)
            if resultat:
                fin,conversions=resultat
                estimation=evaluation(fin,pid)
                if estimation>meilleur:
                    meilleur=estimation
                    suivant={**fin,'gamestate':position['gamestate']}
                    reactions_retenues=(sous_journal or {}).get('charges_passives',[])
                    trace=('Technologie de la tuile Alliance : '+label,)+tuple(conversions)
        if choix and meilleur==float('-inf'):
            return None
        if meilleur!=float('-inf'):
            chemin=tuple(chemin)+trace
            if reactions_retenues:
                journal.setdefault('charges_passives',[]).extend(reactions_retenues)
    if coup['passe']:
        suivant['passOrder']=[*position.get('passOrder',[]),int(pid)]
    bonus=[]
    if sommet and piste==2:
        bonus.append(('statePlaceLost',{}))
    if coup['tech']==40:
        bonus.append(('stateExtraMineBuild',{'extraMineSteps':2}))
    if coup['tuile'] in (12,13):
        bonus.append(('stateExtraMineBuild',{'extraMineSteps':3 if coup['tuile']==13 else 0,
                                            'extraMineUnlimited':coup['tuile']==12}))
    for phase,options in bonus:
        resultat=resoudre_placement(suivant,pid,phase,options,limite_placement,journal,arreter_alliances,minorer_pose=minorer_pose)
        if resultat is None:
            return None
        suivant,placement=resultat
        chemin=tuple(chemin)+placement
    if bonus_mine:
        # Extension p. 15, appendices V-VI : une seule construction
        # immédiate. Le rejeu d'un choix importé (ou du renoncement)
        # consomme le bonus ; le tour ne doit pas redevenir une action libre.
        flotte=dict(suivant['board']['lostFleet'])
        for cle in ('extraMineFree','extraMineSteps','extraMineDist','extraMineUnlimited'):
            flotte.pop(cle,None)
        suivant={**suivant,'board':{**suivant['board'],'lostFleet':flotte},
                 'gamestate':{**suivant['gamestate'],'name':'stateConvert','args':[]}}
    if groupe in ('Planète perdue','Recherche offerte','Technologie'):
        # Même convention de fin de tour que la mine bonus ; le résolveur
        # imbriqué restitue le contexte appelant après ce sous-choix.
        suivant={**suivant,'gamestate':{**suivant['gamestate'],'name':'stateConvert','args':[]}}
    # Une transition d'action ne peut jamais rouvrir une case d'action
    # commune : seul le changement explicite de manche le permet.
    if suivant['board']['roundNum']!=board_depart['roundNum']:
        raise RuntimeError('Une action a modifié la manche')
    finales=suivant['board']['usedActions']
    if len(finales)!=len(utilisees) or any(v and finales[i]!=v for i,v in enumerate(utilisees)):
        raise RuntimeError('Une action a réinitialisé une case déjà utilisée')
    if action and finales[action]!=int(pid):
        raise RuntimeError('Action utilisée non enregistrée')
    return suivant, chemin


def pose_de_valeur_minimale(etat,pid,choix,phase_initiale):
    """Minorant pour l'initiative uniquement, sans décider de la pose à jouer."""
    def poses():
        for (groupe,label),effet in choix.items():
            essai=appliquer(etat,groupe,effet)
            if essai:
                fin,conversions=essai
                yield {**fin,'gamestate':phase_initiale},(groupe+' : '+label,)+tuple(conversions)
    return min(poses(),key=lambda resultat:sum(valeur(resultat[0],pid)),default=None)


def resoudre_placement(position,pid,phase,options,limite=None,journal=None,arreter_alliances=None,*,minorer_pose=False):
    board=position['board']
    temporaire=board
    perdue=phase=='statePlaceLost'
    if not perdue:
        flotte={**(board.get('lostFleet') or {}),'extraMineFree':1,'extraMineDist':0,
                'extraMineUnlimited':False,**options}
        temporaire={**board,'lostFleet':flotte}
    etat={**position,'board':temporaire,'gamestate':{**position['gamestate'],'name':phase}}
    choix={}
    analyze(etat,choix)
    if perdue:
        if minorer_pose:
            return pose_de_valeur_minimale(etat,pid,choix,position['gamestate'])
        # L’alliance départage les cases. Seule la pose est jouée ici.
        if limite and len(choix)>limite:
            # Dans les réponses secondaires bornées, retenir aussi les sites de jonction.
            voisins=[h for ligne in etat['map'].values() for h in ligne.values()
                     if any(str(b['playerId'])==pid and b['buildingId']>=3
                            and not b.get('isPartOfFed') for b in h['buildings'])]
            def priorite_pose(item):
                effet=item[1]
                q,r=effet['construction'][0]
                case=etat['map'][str(q)][str(r)]
                contacts=sum(distance(case,h)==1 for h in voisins)
                return (effet['pv']+effet['pv_fin']+effet.get('correction_distance',0)
                        -effet['cout'][3],contacts)
            choix=dict(sorted(choix.items(),key=priorite_pose,reverse=True)[:limite])
        notes=noter_planete_perdue(etat,choix,arreter_alliances)['Planète perdue']
        if not notes:
            return None
        label=max(notes,key=lambda nom:notes[nom]['score'])
        famille='Planète perdue'
        trace={} if journal is not None else None
        fin,conversions=appliquer(etat,famille,choix[famille,label],journal=trace)
        if trace and trace.get('charges_passives'):
            journal.setdefault('charges_passives',[]).extend(trace['charges_passives'])
        return {**fin,'gamestate':position['gamestate']},(famille+' : '+label,)+tuple(conversions)
    meilleur=evaluation(position,pid)
    resultat=(position,('Renoncer à la mine bonus',))
    reactions_retenues=[]
    placements=choix.items()
    if limite:
        def priorite(item):
            e=item[1]
            return e['pv']+e['pv_fin']+e.get('correction_distance',0)-e['cout'][1]-e['cout'][3]
        placements=sorted((item for item in placements if item[1]['construction']),key=priorite,reverse=True)[:limite]
    for (famille,label),mine in placements:
        if mine['construction']:
            sous_journal={} if journal is not None else None
            branche=appliquer(etat,famille,mine,journal=sous_journal)
            if branche:
                fin,conversions=branche
                estimation=evaluation(fin,pid)
                if estimation>meilleur:
                    meilleur=estimation
                    reactions_retenues=(sous_journal or {}).get('charges_passives',[])
                    resultat=({**fin,'gamestate':position['gamestate'],'board':board},
                              (famille+' : '+label,)+tuple(conversions))
    if reactions_retenues:
        journal.setdefault('charges_passives',[]).extend(reactions_retenues)
    return resultat


def chercher(position, notes):
    if position['gamestate']['name'] != 'statePlayerTurn':
        return None
    pid=str(position['gamestate']['active_player'])
    adversaires=[j for j,p in ordre_adverse(position) if statut_adverse(p)=='peut jouer']
    debut=monotonic()
    visites=0

    def candidats(etat, joueur):
        nonlocal visites
        if visites>=MAX_POSITIONS or monotonic()-debut>=BUDGET_SECONDES:
            return None
        visites+=1
        position_active={**etat,'gamestate':{**etat['gamestate'],'active_player':joueur}}
        effets={}
        analyze(position_active,effets)
        return position_active, effets

    estimer=estimation_recherche_adverse

    def choisir(etat, joueur, menace=None):
        candidats_joueur=candidats(etat,joueur)
        if candidats_joueur is None:
            return None
        active, effets=candidats_joueur
        tries=sorted(effets.items(),key=lambda item:-estimer(item[1]))
        if menace:
            seuil=estimer(tries[0][1])-5 if tries else 0
            tries.sort(key=lambda item: not (estimer(item[1])>=seuil
                       and menace.intersection(item[1]['conflits'])))
        meilleur = None
        compares = 0
        familles_alliance=set()
        for (groupe,label),effet in tries:
            if compares>=4 and (not effet['alliance'] or groupe in familles_alliance):
                continue
            if monotonic()-debut>=BUDGET_SECONDES:
                break
            resultat=appliquer(active,groupe,effet)
            if resultat:
                suivant,chemin=resultat
                conteste = bool(menace and estimer(effet)>=seuil and menace.intersection(effet['conflits']))
                cle = (conteste, sum(valeur(suivant,joueur)))
                if meilleur is None or cle>meilleur[0]:
                    etape={'joueur':etat['players'][joueur].get('name') or joueur,
                           'groupe':groupe,'coup':label,'pv':effet['pv'],
                           'paiement':' → '.join(chemin) or 'Direct'}
                    meilleur = (cle,(suivant,etape,effet))
                compares += 1
                if effet['alliance']:
                    familles_alliance.add(groupe)
        return meilleur[1] if meilleur else None

    initial=candidats(position,pid)
    if initial is None:
        return None
    _, effets=initial
    classement=sorted(((note.get('priorite',note['score']),groupe,label)
                        for groupe, variantes in notes.items() for label,note in variantes.items()),
                       reverse=True)
    valeurs_initiales=valeur(position,pid)
    traces=[]
    signatures=set()
    for _,groupe,label in classement:
        if len(traces)>=MAX_PREMIERS_COUPS or monotonic()-debut>=BUDGET_SECONDES or visites>=MAX_POSITIONS:
            break
        effet=effets.get((groupe,label))
        if not effet or effet['passe']:
            continue
        signature=signature_action(groupe,effet)
        if signature in signatures:
            continue
        applique=appliquer(position,groupe,effet)
        if not applique:
            continue
        signatures.add(signature)
        apres,chemin=applique
        premier={'joueur':position['players'][pid].get('name') or pid,'groupe':groupe,'coup':label,
                 'pv':effet['pv'],'paiement':' → '.join(chemin) or 'Direct'}
        avant_reponses=choisir(apres,pid)
        cible=set(avant_reponses[2]['conflits']) if avant_reponses else set()
        variantes=[]
        for contestation in (False,True) if cible else (False,):
            courant=apres
            ligne=[premier]
            for autre in adversaires:
                reponse=choisir(courant,autre,cible if contestation else None)
                if reponse is None:
                    break
                courant,etape,_=reponse
                ligne.append(etape)
            else:
                suite=choisir(courant,pid)
                if suite:
                    fin,etape,_=suite
                    ligne.append(etape)
                    valeurs=valeur(fin,pid)
                    delta=[round(a-b,2) for a,b in zip(valeurs,valeurs_initiales)]
                    if all(v['etapes']!=ligne for v in variantes):
                        variantes.append({'scenario':'Cible disputée' if contestation else 'Réponses bien classées',
                                         'etapes':ligne,'valeur':round(sum(delta),2),'detail':delta,
                                         'jetons':[stock(position['players'][pid]),stock(fin['players'][pid])]})
        if variantes:
            traces.append({'groupe':groupe,'coup':label,'variantes':variantes,
                           'minimum':min(v['valeur'] for v in variantes)})
    return {'profondeur':2 if traces else 0,'positions':visites,
            'sequences':sorted(traces,key=lambda t:-t['minimum']),
            'limite':visites>=MAX_POSITIONS or monotonic()-debut>=BUDGET_SECONDES}


# Anticipation marginale : ne pas additionner deux notes brutes.
ANTICIPATION_MAX = 10
ANTICIPATION_BUDGET = 12
ANTICIPATION_SUITE_MAX = 12


def figer_signature(valeur):
    """Clé immuable de l'effet complet, indépendante de l'ordre des dictionnaires."""
    if isinstance(valeur, dict):
        return ('dict', frozenset((k, figer_signature(v)) for k, v in valeur.items()))
    if isinstance(valeur, (list, tuple)):
        return (type(valeur).__name__, tuple(figer_signature(v) for v in valeur))
    if isinstance(valeur, (set, frozenset)):
        return (type(valeur).__name__, frozenset(figer_signature(v) for v in valeur))
    return (type(valeur).__name__, valeur)


def signature_action(groupe, e):
    """Équivalence stricte pour une position donnée, jamais une famille d'affichage."""
    return groupe, figer_signature(e)


def bonus_anticipation(gain, reference, risque, deja_compte):
    return round(max(0, (gain-max(0, reference))*risque-max(0, deja_compte)), 2)


def diversifier(actions, limite, besoins=()):
    """Réserver des places aux préparations utiles, aux familles et aux variantes fortes."""
    candidats = []
    vus = set()
    for g,l,e in actions:
        signature = signature_action(g,e)
        if signature not in vus:
            candidats.append((g,l,e))
            vus.add(signature)
    if not candidats:
        return []
    ordre = [0]
    for indice,res in besoins:
        sources = set()
        for i,(g,_,e) in enumerate(candidats):
            if e['gains'].get(res,0)<=e['cout'][indice] or g in sources:
                continue
            ordre.append(i)
            sources.add(g)
            if len(sources)==3:
                break
    familles = set()
    for i,(g,_,e) in enumerate(candidats):
        famille = (g,e['action']) if g=='Puissance' else (g,None)
        if famille not in familles:
            familles.add(famille)
            ordre.append(i)
    distincts = list(dict.fromkeys(ordre))[:max(1, limite-2)]
    indices = list(dict.fromkeys(distincts + list(range(len(candidats)))))
    return [candidats[i] for i in indices[:limite]]


def diversifier_plans(actions,limite,besoins=()):
    """Comparer aussi un représentant de chaque combinaison de choix immédiats."""
    actions=list(actions)
    choix=diversifier(actions,limite,besoins)
    vus={e.get('choix_immediats',()) for _,_,e in choix}
    for g,l,e in actions:
        suite=e.get('choix_immediats',())
        if suite and suite not in vus:
            choix.append((g,l,e))
            vus.add(suite)
    familles_alliance={g for g,_,e in choix if e.get('alliance')}
    for g,l,e in actions:
        if e.get('alliance') and g not in familles_alliance:
            choix.append((g,l,e))
            familles_alliance.add(g)
    return choix


def meilleure_suite(candidats, menaces):
    """Valeur attendue si la cible reste libre ou si un rival prend la cible."""
    plans = []
    for gain,dispo,g,l,e in candidats:
        contestes = {c for c in e['conflits'] if c in menaces}
        repli = max((autre*r for autre,r,_,_,action in candidats
                     if not contestes.intersection(action['conflits'])), default=0)
        attendu = gain if dispo==1 else dispo*gain+(1-dispo)*min(gain,repli)
        plans.append((attendu,g,l))
    return max(plans,key=lambda plan:plan[0]) if plans else None


class PlacementAnticipe:
    """Réserver du temps aux autres transitions et à la suite du plan."""

    def __init__(self, expire):
        self.expire = expire
        self.partiel = False

    def jouer(self, etat, groupe, effet, indice=None):
        echeance = monotonic() + ANTICIPATION_BUDGET / ANTICIPATION_SUITE_MAX

        def arreter_alliances():
            if self.expire() or monotonic() >= echeance:
                self.partiel = True
                return True
            return False

        return appliquer(etat, groupe, effet, indice_paiement=indice,
                         arreter_alliances=arreter_alliances)


def anticiper(position, notes, diagnostic=None, comparer_paiements=False):
    if position['gamestate']['name'] != 'statePlayerTurn':
        return {'coups': [], 'limite': False, 'selection': 0}
    pid = str(position['gamestate']['active_player'])
    debut = monotonic()
    def expire():
        return monotonic()-debut >= ANTICIPATION_BUDGET

    def options(etat, alliances=False):
        effets = {}
        analyze(etat, effets, ignorer_alliances=not alliances)
        return effets

    def eligible(e):
        return not e['passe'] and (not e['incomplet'] or e.get('choix_immediats'))

    # Risque de concurrence estimé à partir de la position connue.
    menaces = {}
    for autre, joueur in ordre_adverse(position):
        if expire():
            return {'coups': [], 'limite': True, 'selection': 0}
        if statut_adverse(joueur) != 'peut jouer':
            continue
        etat = {**position, 'gamestate': {**position['gamestate'], 'active_player': autre}}
        candidats = [(estimation_anticipation(e), e) for e in options(etat).values() if eligible(e)]
        meilleur = max((v for v,e in candidats), default=0)
        for v,e in candidats:
            risque = .30 if meilleur-v<=1 else .60 if meilleur-v<=3 else .85
            for conflit in e['conflits']:
                menaces[conflit] = min(risque, menaces.get(conflit, 1))

    # Les transitions depuis la position initiale servent à la fois de
    # référence et de premiers coups. Réutiliser exactement le même résultat,
    # sans partager de cache entre positions distinctes ni entre analyses.
    transitions_initiales = {}
    placement = PlacementAnticipe(expire)

    def appliquer_local(etat,g,l,e):
        if etat is not position:
            return placement.jouer(etat,g,e)
        cle=(g,l)
        if cle not in transitions_initiales:
            if diagnostic is not None:
                diagnostic['transitions_nouvelles']=diagnostic.get('transitions_nouvelles',0)+1
            transitions_initiales[cle]=placement.jouer(etat,g,e)
        elif diagnostic is not None:
            diagnostic['transitions_reutilisees']=diagnostic.get('transitions_reutilisees',0)+1
        return transitions_initiales[cle]

    def suites(etat, effets):
        avant = sum(valeur(etat,pid))
        resultat = []
        tries = sorted(effets.items(), key=lambda item: -estimation_anticipation(item[1]))
        actions = ((g,l,e) for (g,l),e in tries if eligible(e))
        for g,l,e in diversifier_plans(actions, ANTICIPATION_SUITE_MAX):
            if expire():
                return None
            essai = appliquer_local(etat,g,l,e)
            if essai:
                gain = sum(valeur(essai[0],pid))-avant
                risque = min((menaces.get(c,1) for c in e['conflits']),default=1)
                resultat.append((gain,risque,g,l,e))
        return resultat

    initial = options(position, alliances=True)
    reference = suites(position, {cle:e for cle,e in initial.items() if not e['alliance']})
    if reference is None:
        return {'coups': [], 'limite': True, 'selection': 0}
    base = max((suite[0] for suite in reference),default=0)
    classement = sorted(((n.get('priorite',n['score']),g,l,n)
                        for g,variantes in notes.items() for l,n in variantes.items()),
                        key=lambda item:-item[0])
    premiers = [(g,l,initial[g,l]) for _,g,l,_ in classement
                if (g,l) in initial and eligible(initial[g,l])]
    joueur = position['players'][pid]
    besoins = []
    for _,_,effet in premiers[:ANTICIPATION_MAX]:
        for indice,(stock,res) in enumerate(zip(('gold','ore','knowledge','qic'),
                                               ('credits','minerai','connaissance','qic'))):
            if effet['cout'][indice]>joueur[stock] and (indice,res) not in besoins:
                besoins.append((indice,res))
    selection = diversifier_plans(premiers, ANTICIPATION_MAX, besoins)
    valeur_initiale = sum(valeur(position,pid))
    alliance_initiale = any(c['alliance'] for c in initial.values())
    reference_commune = meilleure_suite(reference,menaces)
    base_alliance=base
    if alliance_initiale:
        initiales = suites(position,{cle:c for cle,c in initial.items() if c['alliance']})
        if initiales is None:
            return {'coups': [], 'limite': True, 'selection': len(selection)}
        reference_commune = meilleure_suite(reference+initiales,menaces)
        base_alliance = max([base]+[suite[0] for suite in initiales])
    coups = []
    # Premier passage : couvrir tous les coups historiques. Second passage :
    # enrichir les résultats avec les paiements alternatifs si le budget le permet.
    resultats={}
    for phase in (('historique','variantes') if comparer_paiements else ('historique',)):
        for g,l,e in selection:
            n = notes[g][l]
            if expire():
                break
            essai = appliquer_local(position,g,l,e)
            if not essai:
                continue
            def variantes_paiement(initial):
                # Évaluer d'abord le paiement historique, avant de dépenser
                # le budget sur les conversions alternatives.
                if phase=='historique':
                    yield None,initial
                    return
                vus=[initial[0]]
                moteur=Conversions(joueur,bool(position['board'].get('config',{}).get('lostFleet')))
                paiements=moteur.premiers_paiements(tuple(e['cout']),e['vers_gaia'],e['pierre_gaia'])
                for indice in range(len(paiements)):
                    if expire():
                        return
                    variante=placement.jouer(position,g,e,indice)
                    if variante is not None and not any(variante[0]==v for v in vus):
                        vus.append(variante[0])
                        yield indice,variante
            meilleur_resultat=resultats.get((g,l))
            for indice,essai in variantes_paiement(essai):
                if expire():
                    break
                apres = essai[0]
                effets = options(apres, alliances=True)
                ordinaires = {cle:c for cle,c in effets.items() if not c['alliance']}
                candidats = suites(apres, ordinaires)
                if candidats is None:
                    break
                resultat = {'groupe':g,'coup':l,'bonus':0}
                deja = n.get('delta_suite',0)
                alliances = suites(apres,{cle:c for cle,c in effets.items() if c['alliance']})
                if alliances is None:
                    break
                if alliances:
                    gain,risque,_,label,alliance = max(alliances,key=lambda s:(s[0]-base_alliance)*s[1])
                    supplement = bonus_anticipation(gain,base_alliance,risque,deja)
                    resultat['alliance'] = {'coup':label,'jetons':alliance['cout'][5],'qic':alliance['cout'][3],'bonus':supplement}
                    resultat['bonus'] = supplement
                    candidats.extend(alliances)
                plan = meilleure_suite(candidats,menaces)
                if plan:
                    attendu,g2,l2 = plan
                    total = sum(valeur(apres,pid))-valeur_initiale+attendu
                    # Même référence pour tous les plans. Conserver les ajustements
                    # du premier coup (urgence, renoncement) extérieurs à valeur().
                    priorite = n.get('priorite',n['score'])
                    ajustement = priorite-n['score']
                    comparaison = n.get('comparaison_anneau',{})
                    if 'avant' in comparaison:
                        ajustement = comparaison['avant']-n['score']
                    geo = n.get('potentiel_ip',{})
                    if not (g2=='Académie' and geo):
                        ajustement += geo.get('complement',geo.get('bonus',0))
                    score = total-(reference_commune[0] if reference_commune else 0)+ajustement
                    if 'avant' in comparaison:
                        score = max(score,priorite)
                    resultat.update(plan=round(total,2),priorite=round(score,2),suite=g2+' · '+l2)
                if comparer_paiements or diagnostic is not None and diagnostic.get('detail_scores'):
                    if plan:
                        avant_detail=valeur(position,pid)
                        apres_detail=valeur(apres,pid)
                        resultat['diagnostic_score']={
                            'delta_premier':list(b-a for a,b in zip(avant_detail,apres_detail)),
                            'suite_attendue':attendu,'reference':reference_commune[0] if reference_commune else 0,
                            'ajustement':ajustement,'score_brut':total}
                    if plan and diagnostic is not None and diagnostic.get('detail_scores'):
                        # Rejouer uniquement la suite retenue pour attribuer le gain
                        # brut aux six composantes ; le risque reste distinct.
                        effet_suite=effets.get((g2,l2))
                        suite_detail=appliquer(apres,g2,effet_suite) if effet_suite else None
                        if suite_detail:
                            fin_detail=valeur(suite_detail[0],pid)
                            resultat['diagnostic_score']['delta_suite_brut']=[b-a for a,b in zip(apres_detail,fin_detail)]
                            resultat['diagnostic_score']['reserve_avant_suite']=bilan_joueur(apres['players'][pid]) if 'bilan_joueur' in globals() else {k:apres['players'][pid][k] for k in ('gold','ore','knowledge','qic','power')}
                            resultat['diagnostic_score']['reserve_apres_suite']={k:suite_detail[0]['players'][pid][k] for k in ('gold','ore','knowledge','qic','power')}
                            resultat['diagnostic_score']['cout_suite']=effet_suite['cout']
                    resultat['indice_paiement']=indice
                    resultat['paiement']=list(essai[1])
                if meilleur_resultat is None or resultat.get('priorite',float('-inf'))>meilleur_resultat.get('priorite',float('-inf')):
                    meilleur_resultat=resultat
            if meilleur_resultat is None:
                break
            resultats[g,l]=meilleur_resultat
    coups=list(resultats.values())
    return {'coups':coups,'limite':placement.partiel or expire(),'selection':len(selection)}
