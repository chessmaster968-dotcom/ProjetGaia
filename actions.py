"""Identité de jeu et trace de la transition, indépendantes du texte de la ligne."""
import json
from hashlib import sha256
from puissance import Bols
from objectifs import REVENUS_TECH

ZERO=(0,)*7


# Codes stables du protocole de rejeu. Les intitulés de famille restent ceux de l'interface.
OPERATIONS = {
    'Projet Gaia':'gaia', 'Projet Gaia via T. F. Mars':'gaia_mars', 'Booster Projet Gaia':'gaia_booster',
    'Bescods':'bescods', 'Institut Ambas':'institut_ambas', 'Institut Firaks':'institut_firaks',
    'Institut Ivits':'institut_ivits', 'Explorer':'explorer', 'Bricolage':'bricolage',
    'Agrandir l’alliance Ivits':'extension_ivits', 'Institut Moweyds':'anneau',
    'Alliance sans satellite':'alliance', 'Alliance avec satellites':'alliance',
    'Laboratoire':'laboratoire', 'Laboratoire via Crépuscule':'laboratoire_crepuscule',
    'Amélioration':'amelioration', 'Comptoir via Rébellion':'comptoir_rebellion',
    'Académie':'academie', 'Institut':'institut', 'Recherche':'recherche',
    'Recherche via Éclipse':'recherche_eclipse', 'Puissance':'puissance',
    'Action technologique':'activer_tech', 'Artefact':'artefact', 'Action QIC':'qic',
    'Action QIC via T. F. Mars':'qic_mars', 'Technologie':'technologie',
    'Technologie via Rébellion':'technologie_rebellion', 'Technologie QIC':'technologie_qic',
    'Échange via Rébellion':'echange_rebellion', 'Alliance via Crépuscule':'reactiver_crepuscule',
    'Alliance via QIC':'reactiver_qic', 'Mine ordinaire':'mine', 'Mine avec 1 étape offerte':'mine_etape',
    'Mine avec 2 étapes offertes':'mine_deux_etapes', 'Mine via le Crépuscule':'mine_crepuscule',
    'Mine via T. F. Mars':'mine_mars', 'Astéroïde via Éclipse':'asteroide_eclipse',
    'Booster portée':'portee_booster', 'Booster terraformation':'terra_booster',
    'Exploration Gleens':'exploration_gleens', 'Exploration des Géants':'exploration_geants',
    'Mine bonus':'mine_bonus', 'Planète perdue':'planete_perdue', 'Passer':'passer',
}


def identifiant(groupe, e):
    type_action=OPERATIONS.get(groupe,groupe)
    parametres=[type_action, e['action'],e['construction'],e['cible'],sorted(e['lieux']),
                sorted(e['satellites']),e['piste'],e['tech'],e['cover'],e['tech_utilisee'],
                e['artefact'],e['vaisseau'],e['tuile'],e['anneau'],e['booster_suivant']]
    if not (e['alliance'] or e['construction']):
        # Les actions de récompense peuvent proposer plusieurs conversions ou gains.
        parametres.extend([e['gains'],e['jetons_i'],e['jetons_iii'],e['pierre_gaia']])
    # Identité des sous-choix : ne pas confondre deux tuiles ou états de bols légaux.
    if groupe in ('Charge passive','Revenus','Phase Gaia') or (groupe=='Bricolage' and e['action'] is None):
        parametres.extend([e.get('tuile_bricolage'),e['pv'],
                           [(b.gaia,b.i,b.ii,b.iii,b.pierre) for b in sorted(e['bols'])]])
    return sha256(json.dumps(parametres,sort_keys=True).encode()).hexdigest()[:32]


def decision_strategique(groupe, label, e):
    """Regroupement d'affichage uniquement, jamais une preuve de dominance."""
    lieux=set(e.get('lieux', ()))
    satellites=set(e.get('satellites', ()))
    cases=lieux | satellites
    for xy in (e.get('cible'), e.get('anneau')):
        if xy is not None:
            cases.add(tuple(xy))
    if e.get('construction'):
        cases.add(tuple(e['construction'][0]))
    if e.get('passe') or groupe=='Booster initial':
        cle=[groupe, 'booster']
    elif e.get('alliance'):
        cle=[groupe, 'tracé', sorted(lieux-satellites), sorted(satellites)]
    elif e.get('tech') is not None:
        cle=[groupe, 'technologie', e.get('action'), e.get('construction'),
             e.get('cible'), sorted(lieux), sorted(satellites), e.get('artefact'),
             e.get('vaisseau'), e.get('anneau'), e.get('tech_utilisee'),
             e.get('tuile'), bool(e.get('cohabitation'))]
    else:
        cle=[groupe, 'choix', label]
    return {'signature':cle, 'cases':sorted(cases), 'satellites':sorted(satellites)}


def bilan_joueur(p):
    return dict(credits=p['gold'],minerai=p['ore'],connaissance=p['knowledge'],qic=p['qic'],
                pv=p['score'],bols=list(p['power']),pierre=Bols.joueur(p).pierre)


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


def variation_revenu(position,p,coup,lots_charge=None):
    variation=list(ZERO)
    piste=coup['piste']
    if piste:
        n=p['research'][piste]
        avant=revenu_piste(position['board'],piste,n)
        apres=revenu_piste(position['board'],piste,n+1)
        variation=[b-a for a,b in zip(avant,apres)]
        if lots_charge is not None:
            lots_charge.extend((-avant[4],apres[4]))
    for tid,signe in ((coup['tech'],1),(coup['cover'],-1)):
        ore,cr,k,charge=REVENUS_TECH.get(tid,(0,0,0,0))
        if lots_charge is not None:
            lots_charge.append(signe*charge)
        for i,v in enumerate((cr,ore,k,0,charge)):
            variation[i]+=v*signe
    # La récompense de l'artefact 13 est un revenu, pas un gain immédiat.
    if coup.get('artefact') == 13:
        variation[1]+=1
        variation[2]+=1
    if coup['construction']:
        (q,r),batiment=coup['construction']
        case=position['map'][str(q)][str(r)]
        pid=str(position['gamestate']['active_player'])
        ancien=next((b['buildingId'] for b in case['buildings'] if str(b['playerId'])==pid),0)
        stock=p['buildings']
        for piece,signe in ((ancien,-1),(batiment,1)):
            if piece==9:
                race=p['raceId']
                lot=signe*(6 if race==18 else 4)
                variation[4]+=lot
                if lots_charge is not None:
                    lots_charge.append(lot)
                if race==3:
                    variation[3]+=signe
                elif race==4:
                    variation[1]+=signe
                elif race!=2:
                    variation[5]+=signe*(2 if race in (6,12) else 1)
                continue
            if piece not in (4,5,6,7,8):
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
                if lots_charge is not None:
                    lots_charge.append(signe*2)
            elif piece in (5,6,7):
                variation[2]+=signe*((3 if p['raceId']==14 else 2) if piece==7 else 1)
    return tuple(variation)


def actualiser_revenu(etat,apres,pid,effet):
    inc = (etat.get('income') or {}).get(pid)
    artefact=effet.get('artefact')
    if not inc or not (effet['construction'] or effet['tech'] or effet['piste'] or artefact in (12,13)):
        return apres
    variations=[]
    cr,o,k,q,_,jetons,pv = variation_revenu(etat,etat['players'][pid],effet,variations)
    lots=list(inc[4])
    for retrait in (-v for v in variations if v<0):
        if retrait in lots:
            lots.remove(retrait)
        else:
            # Certains exports regroupent les charges de plusieurs sources.
            for i in sorted(range(len(lots)),key=lots.__getitem__,reverse=True):
                n=min(retrait,lots[i])
                lots[i]-=n
                retrait-=n
                if not retrait:
                    break
    lots=[lot for lot in lots if lot]+[v for v in variations if v>0]
    revenu=[max(0,a+b) for a,b in zip(inc[:4],(cr,o,k,q))]
    # L'artefact 12 ajoute deux jetons neufs directement en bol III à chaque revenu.
    directs=list(inc[6])+([2] if artefact==12 else [])
    revenu += [lots,list(inc[5])+([jetons] if jetons else []),directs,(inc[7] if len(inc)>7 else 0)+pv]
    return {**apres,'income':{**etat['income'],pid:revenu}}
