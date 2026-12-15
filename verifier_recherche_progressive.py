"""Ordre de rejeu des paiements et restitution des résultats sous budget."""

from copy import deepcopy
from unittest.mock import patch

from actions import ZERO
import plans


POSITIONS = (
    ('Mine ordinaire', 'A', 30),
    ('Recherche', 'B', 20),
    ('Laboratoire', 'C', 10),
)
NOTES_SIMULEES = {'A': (0, 2, 4), 'B': (11, 8, 7), 'C': (None, 6, 5)}


def executer(candidats=POSITIONS, scores=NOTES_SIMULEES, *, budget=30, protection=False,
             interruption=None, signatures=None, academie=None, horizon=None, **mode):
    position = {'gamestate': {'active_player': '1'}, 'players': {'1': {}}, 'board': {'roundNum': 3}}
    notes, effets = {}, {}
    for groupe, coup, priorite in candidats:
        notes.setdefault(groupe, {})[coup] = {'priorite': priorite}
        effets[groupe, coup] = dict(coup=coup, passe=groupe == 'Passer', alliance=False,
                                    cout=ZERO, gains=groupe == 'Bricolage')
        if groupe == 'Académie' and academie:
            effets[groupe, coup].update(academie)
    origine = deepcopy((position, effets, notes))
    horloge = 0
    operations, publications, progression = [], [], []

    def jouer(etat, groupe, effet, limite_placement=None, indice_paiement=None, **options):
        # Le paiement choisi par le moteur peut porter un indice autre que zéro.
        indice = 1 if indice_paiement is None else indice_paiement
        coup = effet['coup']
        operations.append(('rejouer', coup, indice))
        if (coup, indice) == ('A', 0):
            return None
        paiement = [] if indice == 1 else ['conversion']
        return {**etat, 'gamestate': {**etat['gamestate'], 'essai': (coup, indice)},
                'derniere_action': {'indice_paiement': indice, 'nombre_paiements': len(scores[coup]),
                                    'paiement': paiement}}

    def simuler(position, pid, premier, terminal, **options):
        nonlocal horloge
        horloge += 1
        coup, indice = premier['gamestate']['essai']
        operations.append(('simuler', coup, indice))
        if (coup, indice) == interruption and horloge >= budget:
            options['interrompre']()
            raise AssertionError('La simulation aurait dû s’arrêter à son point de contrôle')
        table = horizon if horizon and options.get('comparer_passage') else scores
        note = table[coup][indice]
        if note is None:
            return {'raison': 'Suite non simulable'}
        resultat = {'plan': note, 'suite': f'Suite {coup}/{indice}', 'reponses': []}
        if not terminal and not options.get('comparer_passage'):
            resultat['couverture_suite'] = {'simulees': 1}
        return resultat

    def signaler(ligne, traites, total):
        # Une publication décrit ce qui était disponible à cet instant.
        publications.append(deepcopy(ligne))
        progression.append((traites, total))

    with patch.multiple(plans, jouer=jouer, simuler=simuler, monotonic=lambda: horloge,
                        identifiant=lambda groupe, effet: effet['coup'],
                        decision_strategique=lambda g, l, e: {'signature': (signatures or {}).get(l, l)},
                        gain_bricolage_expirant=lambda position, pid: protection,
                        comparer_report=lambda *args, **kwargs: None):
        lignes = plans.plans_complets(position, notes, signaler, effets=effets,
                                      budget_secondes=budget, **mode)
    assert (position, effets, notes) == origine
    if mode.get('progressif'):
        assert progression == sorted(progression), progression
        assert len({total for _, total in progression}) <= 1, progression
    traces = [(coup, indice) for operation, coup, indice in operations if operation == 'simuler']
    return lignes, traces, operations, publications


def paiements(lignes):
    return [(ligne['coup'], ligne['transition']['indice_paiement'], ligne.get('plan')) for ligne in lignes]


def verifier_academie():
    candidats = (('Puissance', 'P', 30), ('Académie', 'Q', 20), ('Passer', 'Fin', 10))
    courts = {'P': (2, 2.52), 'Q': (2, 2.21), 'Fin': (0, 4.28)}
    longs = {'P': (6, 6.39), 'Q': (6, 6.51)}
    gratuit = {'gains': {'qic': 1}}
    options = dict(progressif=True, academie=gratuit, horizon=longs)

    # La première paire reste exploitable, même si le troisième plan est interrompu.
    for budget in (3, 4):
        lignes, _, _, publies = executer(candidats, courts, budget=budget, interruption=('P', 1), **options)
        assert paiements(lignes) == [('Q', 1, 6.51), ('Fin', 1, 4.28)]
        assert all(l['horizon_passage'] for l in lignes + publies)
        assert {l['coup'] for l in publies} == {'Q', 'Fin'}
    lignes, _, _, publies = executer(candidats, courts, budget=3, interruption=('Q', 1), **options)
    assert paiements(lignes) == [('P', 1, 2.52)] == paiements(publies)
    assert 'horizon_passage' not in lignes[0]

    # Toutes les variantes de paiement gardent la même échéance. L'initiative
    # ou un autre coup peuvent encore l'emporter sur le QIC.
    for direct, gagnant in ((4.28, 'P'), (9, 'Fin')):
        notes = dict(courts, Fin=(0, direct))
        lignes, _, _, publies = executer(candidats, notes, budget=6,
            **dict(options, horizon=dict(longs, P=(7, 6.39))))
        assert all(l['horizon_passage'] for l in lignes + publies)
        assert max(lignes, key=lambda l: l['plan'])['coup'] == gagnant
        assert ('P', 0, 7) in paiements(lignes)

    # Construction, bonus en crédits et gains payants ne sont pas ce QIC gratuit.
    for autre in (dict(gratuit, construction=((1, 2), 8)), {'gains': {'credits': 4}},
                  dict(gratuit, cout=(1,) + ZERO[1:])):
        lignes, _, _, _ = executer(candidats, courts, budget=3, progressif=True, academie=autre)
        assert paiements(lignes) == [('P', 1, 2.52), ('Q', 1, 2.21), ('Fin', 1, 4.28)]
    for notes in (dict(courts, Fin=(0, None)), dict(courts, P=(1, 8))):
        lignes, _, _, publies = executer(candidats, notes, budget=6, **options)
        assert not any(l.get('horizon_passage') for l in lignes + publies)

    # Réserver une des dix places si la priorité initiale du bonus est trop basse.
    mines = tuple(('Mine ordinaire', f'M{i}', 15) for i in range(9))
    choix = (candidats[0], ('Passer', 'Fin', 25), *mines, ('Académie', 'Q', 1))
    scores = {coup: (1, 1) for _, coup, _ in mines}
    lignes, _, _, _ = executer(choix, dict(courts, **scores), budget=11,
                               **dict(options, horizon=dict(longs, **scores)))
    assert len(lignes) == 10 and [l['coup'] for l in lignes[:3]] == ['Q', 'Fin', 'P']


def verifier():
    historique, traces, _, _ = executer()
    assert traces == [('A', 1), ('A', 2), ('B', 1), ('B', 0), ('B', 2),
                      ('C', 1), ('C', 0), ('C', 2)], traces
    assert historique == executer(progressif=False)[0]

    lignes, traces, operations, publications = executer(progressif=True)
    assert traces == [('A', 1), ('B', 1), ('C', 1), ('B', 0), ('C', 0),
                      ('B', 2), ('C', 2), ('A', 2)], traces
    assert operations[:6] == [(operation, coup, 1) for coup in ('A', 'B', 'C')
                              for operation in ('rejouer', 'simuler')], operations
    assert ('rejouer', 'A', 0) in operations
    assert paiements(lignes) == paiements(historique) == [('A', 2, 4), ('B', 0, 11), ('C', 1, 6)]
    assert all(ligne['suite'] == f"Suite {ligne['coup']}/{ligne['transition']['indice_paiement']}"
               and 'raison' not in ligne for ligne in lignes)
    assert paiements(publications[:3]) == [('A', 1, 2), ('B', 1, 8), ('C', 1, 6)]
    assert ('B', 0, 11) in paiements(publications[3:])
    assert ('A', 2, 4) in paiements(publications[3:])

    lignes, traces, _, publications = executer(budget=4, progressif=True)
    assert traces == [('A', 1), ('B', 1), ('C', 1), ('B', 0)], traces
    assert paiements(lignes) == [('A', 1, 2), ('B', 0, 11), ('C', 1, 6)]
    assert ('B', 0, 11) in paiements(publications[3:])
    lignes, traces, _, publications = executer(budget=4, interruption=('B', 0), progressif=True)
    assert traces == [('A', 1), ('B', 1), ('C', 1), ('B', 0)], traces
    assert paiements(lignes) == [('A', 1, 2), ('B', 1, 8), ('C', 1, 6)]
    assert ('B', 0, 11) not in paiements(publications)
    lignes, traces, _, _ = executer(budget=2, progressif=True)
    assert traces == [('A', 1), ('B', 1)], traces
    assert paiements(lignes) == [('A', 1, 2), ('B', 1, 8)]

    candidats = (('Mine ordinaire', 'A', 30), ('Recherche', 'B', 20), ('Passer', 'Passage', 10))
    scores = {'A': (0, 8, 7), 'B': (4, 5, 4), 'Passage': (0, 99)}
    lignes, traces, _, publications = executer(candidats, scores, budget=9,
                                                interruption=('B', 1), progressif=True)
    assert traces[-1] == ('B', 1) and traces.count(('A', 1)) == 2, traces
    assert paiements(lignes) == [('A', 1, 8), ('B', 1, 5), ('Passage', 1, 99)]
    assert all(not ligne.get('horizon_passage') for ligne in lignes + publications)

    lignes, _, _, publications = executer(candidats, scores, budget=50, progressif=True)
    assert all(ligne['horizon_passage'] and 'couverture_suite' not in ligne for ligne in lignes)
    assert any('couverture_suite' in ligne for ligne in publications)
    assert any(ligne.get('prolonge') for ligne in lignes)

    candidats = (('Bricolage', 'Bonus', 1), ('Passer', 'Passage', 30), ('Recherche', 'B', 20))
    scores = {'Bonus': (1, 2), 'Passage': (0, 99), 'B': (5, 6)}
    lignes, traces, _, publications = executer(candidats, scores, protection=True, progressif=True)
    assert traces[:3] == [('Bonus', 1), ('Passage', 1), ('B', 1)], traces
    passage = next(ligne for ligne in lignes if ligne['groupe'] == 'Passer')
    assert passage['passage_deconseille'] and passage['plan'] == 99
    assert all(not ligne.get('horizon_passage') for ligne in lignes)
    assert any(ligne.get('passage_deconseille') for ligne in publications)

    candidats = tuple(('Mine ordinaire', f'M{i}', 100-i) for i in range(12))
    scores = {coup: (priorite+1, priorite) for _, coup, priorite in candidats}
    _, traces, _, publications = executer(candidats, scores, budget=16,
                                          signatures={'M0': 'mine', 'M1': 'mine'},
                                          progressif=True, toutes_suites=True)
    assert traces[:10] == [('M0', 1)] + [(f'M{i}', 1) for i in range(2, 11)], traces
    assert traces[10:15] == [('M0', 0), ('M2', 0), ('M3', 0), ('M11', 1), ('M1', 1)], traces
    assert {ligne['coup'] for ligne in publications} == set(scores)
    print('Recherche progressive : couverture, rotation, paiements, budget et publication à horizon commun vérifiés.')


if __name__ == '__main__':
    verifier()
    verifier_academie()
