"""Capture de transitions stratifiée, indépendante de la capture historique.

Exécution en processus isolé avec les modules de chaque worktree.
Les refus identiques sont comparables, mais ne prouvent pas une transition.
"""
import json
import os
import sys
from pathlib import Path
from unittest.mock import patch
from collections import Counter, defaultdict
from capturer_notation import canonique
from bga import lire_phase
from notation import noter
from actions import identifiant
from plans import jouer
from evaluation import composantes


def classement_stratifie(lignes, exhaustif=False):
    """Top 5 + extrêmes par défaut ; tous les coups notés en mode exhaustif."""
    ordre = sorted((x for x in lignes if x['note'] is not None),
                   key=lambda x: (-x['note'].get('priorite', x['note']['score']),
                                  x['id'], x['groupe'], x['libelle']))
    if exhaustif:
        return [(x, ['exhaustif']) for x in ordre]
    groupes = defaultdict(list)
    for x in ordre:
        groupes[x['groupe']].append(x)
    raisons = defaultdict(list)
    def cle(x):
        return x['groupe'], x['libelle'], x['id']
    for x in ordre[:5]:
        raisons[cle(x)].append('top5')
    for membres in groupes.values():
        raisons[cle(membres[0])].append('haut_famille')
        raisons[cle(membres[-1])].append('bas_famille')
    return [(x, raisons[cle(x)]) for x in ordre if cle(x) in raisons]


def encoder(obj):
    return json.dumps(canonique(obj), sort_keys=True, ensure_ascii=False,
                      separators=(',', ':'), allow_nan=False)


def capturer_strates(position, complet=False, exhaustif=False):
    position = lire_phase(position)
    if position['gamestate']['name'] != 'statePlayerTurn':
        raise ValueError('Témoin hors tour normal')
    pid = str(position['gamestate']['active_player'])
    effets = {}
    _, notes = noter(position, [], rapide=not complet, details=effets)
    lignes = [dict(groupe=g, libelle=l, id=identifiant(g, e),
                   note=notes.get(g, {}).get(l), incomplet=bool(e.get('incomplet')))
              for (g, l), e in effets.items()]
    selection = classement_stratifie(lignes, exhaustif)
    couverture = defaultdict(Counter)
    for x in lignes:
        c = couverture[x['groupe']]
        c['enumeres'] += 1
        c['notes' if x['note'] is not None else 'non_notes'] += 1
    initial = encoder(position)
    transitions = []
    for x, raisons in selection:
        g, l = x['groupe'], x['libelle']
        c = couverture[g]
        c['tentes'] += 1
        resultat = jouer(position, g, effets[g, l])
        if encoder(position) != initial:
            raise AssertionError('Mutation du témoin lors du rejeu')
        statut = ('rejeu' if resultat is not None else
                  'refus_incomplet' if x['incomplet'] else 'refus')
        c[statut] += 1
        transitions.append(canonique(dict(coup=x, raisons=raisons, statut=statut,
            etat=resultat, composantes=None if resultat is None else composantes(resultat, pid))))
        if encoder(position) != initial:
            raise AssertionError('Mutation du témoin lors de la notation après rejeu')
    champs = ('enumeres', 'notes', 'non_notes', 'tentes', 'rejeu', 'refus', 'refus_incomplet')
    bilan = {g: {k: c[k] for k in champs} for g, c in sorted(couverture.items())}
    assert selection and any(c['rejeu'] for c in bilan.values()), 'Aucun rejeu réussi'
    for c in bilan.values():
        assert c['enumeres'] == c['notes'] + c['non_notes']
        assert c['tentes'] == c['rejeu'] + c['refus'] + c['refus_incomplet']
        assert (c['tentes'] > 0) == (c['notes'] > 0)
        if exhaustif:
            assert c['tentes'] == c['notes']
    return dict(couverture=bilan, transitions=transitions)


def verifier_selection():
    def ligne(g, l, score, ident='m'):
        return dict(groupe=g, libelle=l, id=ident,
                    note=None if score is None else {'score': score})
    lignes = [ligne('A', str(i), 20-i) for i in range(8)]
    lignes += [ligne('Passer', 'booster', -10), ligne('Artefact', 'a', 2),
               ligne('Artefact', 'b', 2), ligne('Non noté', 'x', None)]
    selection = classement_stratifie(lignes)
    cles = [(x['groupe'], x['libelle']) for x, _ in selection]
    assert len(cles) == len(set(cles)) == 9
    assert ('A', '7') in cles and ('A', '5') not in cles
    assert ('Passer', 'booster') in cles
    assert ('Artefact', 'a') in cles and ('Artefact', 'b') in cles
    assert all(g != 'Non noté' for g, _ in cles)
    assert selection == classement_stratifie(list(reversed(lignes)))
    tous = classement_stratifie(lignes, exhaustif=True)
    assert len(tous) == sum(x['note'] is not None for x in lignes)
    assert len({(x['groupe'], x['libelle']) for x, _ in tous}) == len(tous)
    assert tous == classement_stratifie(list(reversed(lignes)), exhaustif=True)
    assert all(r == ['exhaustif'] for _, r in tous)
    passage = next(r for x, r in selection if x['groupe'] == 'Passer')
    assert passage == ['haut_famille', 'bas_famille']
    print('Sélection stratifiée : extrêmes, égalités, doublons, refus de notation et ordre vérifiés.')


if __name__ == '__main__':
    if sys.argv[1:] == ['--autotest']:
        verifier_selection()
    else:
        source = Path(sys.argv[1])
        with patch('time.monotonic', return_value=0.), patch('sequences.monotonic', return_value=0.):
            resultat = capturer_strates(json.loads(source.read_text(encoding='utf-8')),
                                         '--complet' in sys.argv[2:],
                                         os.environ.get('GAIA_TRANSITIONS_EXHAUSTIVES') == '1')
        print(encoder(resultat))
