"""Départage expérimental des plans proches par les mines encore possibles."""

from analyse import analyze
from conversions import Reserve
from evaluation import Evaluation, estimation_coup_dynamique
from notation import ordre_adverse, statut_adverse
from plans import activer, jouer


MARGE = 0.25
MAX_PLANS = 4
MANCHES = (2, 3, 4)


def offres_sans_alliances(etat, pid):
    actif = activer(etat, pid)
    offres = {}
    analyze(actif, offres, ignorer_alliances=True)
    return actif, offres


def mines_payables(etat, pid):
    """Un gain estimé par case où la mine ordinaire est rejouable."""
    actif, offres = offres_sans_alliances(etat, pid)
    modele = Evaluation.position(actif, pid)
    reserve = Reserve.joueur(actif['players'][pid])
    mines = {}
    for (groupe, _), offre in offres.items():
        if groupe != 'Mine ordinaire' or jouer(actif, groupe, offre) is None:
            continue
        cible, _ = offre['construction']
        note = round(estimation_coup_dynamique(actif, pid, groupe, offre, modele, reserve), 2)
        if cible not in mines or note > mines[cible]['note']:
            mines[cible] = dict(case=cible, cout=offre['cout'], note=note)
    return mines


def meilleure_mine(mines):
    return max(mines.values(), key=lambda mine: (mine['note'], mine['case']), default=None)


def cle_options(meilleure, nombre):
    return (meilleure['note'] if meilleure else float('-inf'), nombre)


def mesurer_expansion(etat, pid, expire):
    """Mesurer la perte possible après la prise de la meilleure case par un rival."""
    if expire():
        return None
    mines = mines_payables(etat, pid)
    meilleure = meilleure_mine(mines)
    repli, restantes, captures = meilleure, len(mines), 0
    if meilleure:
        cible = ('planète', meilleure['case'])
        for rival, joueur in ordre_adverse(activer(etat, pid)):
            if statut_adverse(joueur) != 'peut jouer':
                continue
            if expire():
                return None
            actif, offres = offres_sans_alliances(etat, rival)
            if expire():
                return None
            for (groupe, _), offre in offres.items():
                construction = offre['construction']
                if construction and construction[1] == 4 and cible in offre['conflits']:
                    reponse = jouer(actif, groupe, offre)
                    if reponse is not None:
                        break
            else:
                continue
            if expire():
                return None
            options = mines_payables(reponse, pid)
            secours = meilleure_mine(options)
            captures += 1
            if cle_options(secours, len(options)) < cle_options(repli, restantes):
                repli, restantes = secours, len(options)
    if expire():
        return None
    return dict(meilleure=meilleure, repli=repli, mines=len(mines), mines_apres=restantes, captures=captures)


def fin_comparable(ligne, etat, pid, manche):
    return (etat is not None and etat['board']['roundNum'] == manche
            and ligne['groupe'] != 'Passer' and not ligne.get('horizon_passage')
            and not ligne.get('passage_deconseille') and ligne.get('transition_suite')
            and etat['gamestate']['name'] == 'statePlayerTurn'
            and statut_adverse(etat['players'][pid]) == 'peut jouer')


def departager_expansion(position, lignes, etats_fin, expire):
    """Départage le début du classement historique en conservant les notes."""
    manche = position['board']['roundNum']
    if manche not in MANCHES:
        return lignes, 'Essai limité aux manches 2 à 4'
    if not lignes or 'plan' not in lignes[0]:
        return lignes, 'Aucun plan classé'
    meilleure_note = lignes[0]['plan']
    proches = [l for l in lignes if 'plan' in l and round(meilleure_note - l['plan'], 2) <= MARGE]
    if not 2 <= len(proches) <= MAX_PLANS:
        return lignes, 'Il faut deux à quatre plans à 0,25 PV ou moins du meilleur'
    pid = str(position['gamestate']['active_player'])
    fins = [etats_fin.get(l.get('empreinte_finale')) for l in proches]
    if not all(fin_comparable(l, fin, pid, manche) for l, fin in zip(proches, fins)):
        return lignes, 'Les fins de plan ne sont pas toutes comparables dans la même manche'

    evalues, mesures = [], {}
    for rang, (ligne, fin) in enumerate(zip(proches, fins), 1):
        reference = ligne['empreinte_finale']
        if reference not in mesures:
            mesures[reference] = mesurer_expansion(fin, pid, expire)
        expansion = mesures[reference]
        if expansion is None or expire():
            return lignes, 'Temps restant insuffisant pour mesurer tous les plans proches'
        evalues.append(dict(ligne, expansion=expansion, rang_historique=rang))

    def valeur(ligne):
        option = ligne['expansion']
        return (cle_options(option['repli'], option['mines_apres']),
                cle_options(option['meilleure'], option['mines']),
                ligne['plan'])

    evalues.sort(key=valeur, reverse=True)
    return evalues + lignes[len(proches):], 'Plans proches comparés par leur meilleure mine et leur repli'
