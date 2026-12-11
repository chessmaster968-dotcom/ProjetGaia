"""Diagnostic indépendant : deux ouvertures, deux puis trois actions personnelles, sans reclassement."""
from time import monotonic

from analyse import analyze
from bga import lire_phase
from evaluation import composantes, delta_composantes
from notation import ordre_adverse, statut_adverse
from plans import activer, jouer, meilleure_action


class Delai(Exception):
    """Le diagnostic ne publie jamais un seul des deux plans."""


def comparer_trois_actions(export, selection, budget=30.0, publier=None):
    debut = monotonic()

    def verifier_delai():
        if monotonic() - debut >= budget:
            raise Delai

    def resultat(etats, profondeur):
        plans = []
        for etat, actions in etats:
            delta = delta_composantes(origine, composantes(etat, pid))
            plans.append({'actions': actions, 'note': round(sum(delta.values()), 2),
                          'composantes': {k: round(v, 2) for k, v in delta.items()},
                          'pv': etat['players'][pid]['score'] - position['players'][pid]['score']})
        verifier_delai()
        return {'plans': plans, 'profondeur': profondeur, 'duree': round(monotonic() - debut, 2)}

    dernier = {}
    try:
        position = lire_phase(export)
        pid = str(position['gamestate']['active_player'])
        if position['gamestate']['name'] != 'statePlayerTurn':
            return {'raison': 'Disponible au choix d’une action principale.'}
        if len(selection) != 2 or selection[0][:2] == selection[1][:2]:
            return {'raison': 'Choisis deux coups distincts.'}
        effets = {}
        analyze(position, effets)
        verifier_delai()
        origine = composantes(position, pid)
        rivaux = [j for j, _ in ordre_adverse(position)]
        etats = []
        for groupe, label, indice in selection:
            verifier_delai()
            effet = effets.get((groupe, label))
            if not effet or effet['passe']:
                return {'raison': 'Ce coup ne se compare pas sur trois actions de la même manche.'}
            etat = jouer(activer(position, pid), groupe, effet, indice_paiement=indice)
            if etat is None:
                return {'raison': 'Le paiement du coup classé n’a pas pu être rejoué.'}
            actions = [{'coup': groupe + ' · ' + label, 'rivaux': [],
                        'paiement': etat['derniere_action']['paiement']}]
            etats.append((etat, actions))
        for profondeur in (2, 3):
            suites = []
            for etat, actions in etats:
                verifier_delai()
                suite = prolonger(etat, pid, rivaux, verifier_delai)
                if suite is None:
                    return {**dernier, 'motif': 'suite',
                            'raison': f'Pas de suite comparable à {profondeur} actions pour les deux coups.'}
                suivant, action = suite
                suites.append((suivant, [*actions, action]))
            etats = suites
            dernier = resultat(etats, profondeur)
            if profondeur == 2 and publier is not None:
                publier(dernier)
        return dernier
    except Delai:
        return {**dernier, 'motif': 'delai', 'raison': 'Temps de calcul écoulé.'}


def prolonger(etat, pid, rivaux, verifier_delai):
    reponses = []
    for j in rivaux:
        if statut_adverse(etat['players'][j]) != 'peut jouer':
            continue
        action = meilleure_action(etat, j, interrompre=verifier_delai)
        if action is None:
            return None
        _, etat, nom = action
        reponses.append([etat['players'][j].get('name') or j, nom])
    action = meilleure_action(etat, pid, filtre=lambda e: not e['passe'], interrompre=verifier_delai)
    if action is None:
        return None
    _, etat, nom = action
    return etat, {'coup': nom, 'rivaux': reponses, 'paiement': etat['derniere_action']['paiement']}
