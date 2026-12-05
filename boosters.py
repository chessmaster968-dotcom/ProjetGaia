"""Boosters dans l'ordre des identifiants BGA (gpj-bonusTiles.js)."""
from dataclasses import dataclass
from objectifs import compteurs, EFFETS, gains_technologie
from factions import qic_income


@dataclass(frozen=True)
class Booster:
    revenu: str
    action: str = ''
    compteur: str = ''
    taux: int = 0


# BGA fournit le revenu du plateau sans le booster de la nouvelle manche.
# Crédits, minerai, connaissances, QIC, charge, nouveaux jetons, PV.
BOOST = {1:(2,0,0,0,0,0),2:(0,0,0,0,2,0),3:(0,1,1,0,0,0),
         4:(0,1,0,0,0,2),5:(2,0,0,1,0,0),6:(0,1,0,0,0,0),
         7:(0,1,0,0,0,0),8:(0,0,1,0,0,0),9:(0,0,0,0,4,0),
         10:(4,0,0,0,0,0),11:(0,1,0,0,0,0),12:(0,1,0,0,0,0),
         13:(3,0,0,0,0,0),14:(0,0,0,0,2,0)}

BOOSTERS = {
    1: Booster('2 crédits', 'mine avec 1 étape de terraformation offerte'),
    2: Booster('charge de 2 puissances', 'portée +3 pour une mine, un projet Gaia ou l’exploration d’un vaisseau'),
    3: Booster('1 minerai et 1 connaissance'),
    4: Booster('1 minerai et 2 nouveaux jetons en bol I'),
    5: Booster('2 crédits et 1 QIC'),
    6: Booster('1 minerai', compteur='mines', taux=1),
    7: Booster('1 minerai', compteur='comptoirs', taux=2),
    8: Booster('1 connaissance', compteur='laboratoires', taux=3),
    9: Booster('charge de 4 puissances', compteur='instituts et académies', taux=4),
    10: Booster('4 crédits', compteur='planètes Gaia colonisées', taux=1),
    11: Booster('1 minerai', compteur='gaiaformeurs', taux=3),
    12: Booster('1 minerai', compteur='types de planètes colonisés', taux=1),
    13: Booster('3 crédits', compteur='secteurs de l’espace lointain colonisés', taux=2),
    14: Booster('charge de 2 puissances', 'projet Gaia immédiat sans déplacer de puissance'),
}


def description(numero, joueur, flotte):
    if not numero:
        return 'Aucun booster'
    tuile = BOOSTERS[numero]
    revenu = tuile.revenu
    if numero == 5 and not qic_income(joueur):
        revenu = '2 crédits et 1 minerai (Gleens)'
    action = tuile.action
    if numero == 2 and not flotte:
        action = 'portée +3 pour une mine ou un projet Gaia'
    texte = f'Booster {numero} · revenu : {revenu}'
    if action:
        texte += f' · action 1×/manche : {action}'
    if tuile.compteur:
        texte += f' · au passage : {tuile.taux} PV × {tuile.compteur}'
    return texte

def points_booster(position,pid):
    return _points_booster(position,pid)


def _points_booster(position,pid,metrics=None):
    p=position['players'][pid]
    tuile=BOOSTERS.get(p.get('boosterId'))
    if not tuile or not tuile.compteur:
        return 0
    cle=tuile.compteur
    if cle=='gaiaformeurs':
        n=p['numAvailGaiaformers']+p.get('numGaiaformersInGaiaArea',0)
        n+=sum(b['buildingId']==2 and str(b['playerId'])==pid for row in position['map'].values()
               for h in row.values() for b in h['buildings'])
    else:
        if metrics is None:
            _,metrics=compteurs(position,pid)
        cle={'planètes Gaia colonisées':'Gaia','types de planètes colonisés':'types',
             'secteurs de l’espace lointain colonisés':'secteurs lointains'}.get(cle,cle)
        n=metrics[cle]
    return tuile.taux*n


def points_passage(position,pid):
    p=position['players'][pid]
    tuiles=[t for t in p['techs'] if not t.get('isCovered')
            and EFFETS.get(t['techId'],('',))[0]=='passage']
    if not tuiles:
        return points_booster(position,pid)
    _,m=compteurs(position,pid)
    return _points_booster(position,pid,m)+sum(
        gains_technologie(t['techId'],'passage',m)['PV'] for t in tuiles)
