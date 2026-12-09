"""Deux plans de même note et deux ripostes minières sur un plateau construit."""

from copy import deepcopy
from pathlib import Path
import json

from comparer_positions import resume
from expansion import departager_expansion, mesurer_expansion, mines_payables, offres_sans_alliances
from plans import jouer, simuler


position = json.loads(Path(__file__).with_name('coup61.json').read_text())
pid = str(position['gamestate']['active_player'])
rival = next(j for j in position['players'] if j != pid)
autres = [j for j in position['players'] if j not in (pid, rival)]
position['board'].update(endGameBonus=[1, 4], roundNum=3)
position['board']['lostFleet']['ships'] = []
position['playerorder'] = [pid, rival, *autres]
position['passOrder'] = list(map(int, autres))
for j, joueur in position['players'].items():
    joueur.update(
        raceId=1 if j == pid else 3 if j == rival else 13,
        gold=10, ore=14 if j == rival else 6, knowledge=4 if j == pid else 0, qic=0,
        power=[0]*4, boosterId=3 if j == pid else 7 if j == rival else 9,
        hasPassed=int(j in autres), hasUsedPiAction=0,
        buildings={'4': 7, '5': 4, '6': 3, '7': 1, '8': 1, '9': 1},
        artifacts=[], techs=[], fedTiles=[],
        research=[0, 3 if j == rival else 0, 2 if j == rival else 0, 0, 0, 0, 0],
        numAvailGaiaformers=0,
    )
position['income'] = {j: [0, 0, 0, 0, [], [], [], 0] for j in position['players']}
position['map'] = {}
for q, r, proprietaire in ((0, 0, pid), (-1, 0, None), (1, 0, None),
                           (2, 0, None), (2, -1, None), (4, -1, rival)):
    batiments = ([{'playerId': int(proprietaire), 'buildingId': 4, 'isPartOfFed': 0}]
                 if proprietaire is not None else [])
    position['map'].setdefault(str(q), {})[str(r)] = {
        'q': q, 'r': r, 'planetType': 4 if proprietaire == rival else 1,
        'tileNum': 1, 'buildings': batiments,
    }

origine = deepcopy(position)
_, effets = offres_sans_alliances(position, pid)
mines = {e['construction'][0]: e for (groupe, _), e in effets.items() if groupe == 'Mine ordinaire'}
assert set(mines) == {(-1, 0), (1, 0)}
assert all(e['cout'] == (2, 1, 0, 0, 0, 0, 0) for e in mines.values())
for capture in ((2, 0), (2, -1)):
    lignes, etats_fin = [], {}
    for cible in ((-1, 0), (1, 0)):
        apres = jouer(position, 'Mine ordinaire', mines[cible])
        options = dict(filtre_suite=lambda e: e['piste'] == 6, toutes_suites=True)
        riposte = dict(index=0, forcee=True, cibles=(('planète', capture),))
        plan = simuler(position, pid, apres, False, variante=riposte, etats_fin=etats_fin, **options)
        assert plan == simuler(position, pid, apres, False, variante=dict(riposte), **options)
        assert plan['suite'].startswith('Recherche') and 'joueur' in riposte
        lignes.append(dict(plan, groupe='Mine ordinaire', coup=cible))

    ouest, est = lignes
    assert ouest['composantes'] == est['composantes'] and ouest['plan'] == est['plan']
    fins = {l['coup']: etats_fin[l['empreinte_finale']] for l in lignes}
    assert set(mines_payables(fins[-1, 0], pid)) == {(1, 0)}
    assert len(mines_payables(fins[1, 0], pid)) == 2
    classees, _ = departager_expansion(position, lignes, etats_fin, lambda: False)
    assert [l['coup'] for l in classees] == [(1, 0), (-1, 0)]
    assert [l['expansion']['captures'] for l in classees] == [1, 1]
    assert [l['expansion']['mines_apres'] for l in classees] == [1, 0]
    assert classees[0]['expansion']['repli']['case'] == (-1, 0)
    assert all(l['plan'] == ouest['plan'] and l['composantes'] == ouest['composantes'] for l in classees)
    assert all('expansion' not in l for l in lignes)

    sans_temps, _ = departager_expansion(position, lignes, etats_fin, lambda: True)
    assert sans_temps == lignes
    loin = [ouest, dict(est, plan=est['plan'] - 0.26)]
    assert departager_expansion(position, loin, etats_fin, lambda: False)[0] == loin
    horizons = deepcopy(etats_fin)
    horizons[est['empreinte_finale']]['board']['roundNum'] += 1
    assert departager_expansion(position, lignes, horizons, lambda: False)[0] == lignes

    apres_passage = deepcopy(fins[-1, 0])
    apres_passage['players'][rival]['hasPassed'] = 1
    assert mesurer_expansion(apres_passage, pid, lambda: False)['mines_apres'] == 1
    apres_passage['players'][pid].update(gold=0, ore=0, knowledge=0, qic=0, power=[0]*4)
    assert mines_payables(apres_passage, pid) == {}
    print(f'Riposte {capture} : notes égales {est["plan"]}, repli est 1, repli ouest 0.')

assert position == origine

# Exercer aussi le comparateur sans imposer les premiers coups ni leurs suites.
ordinaire = deepcopy(position)
ordinaire['board'].update(availBoosters=[1, 2, 4], roundBonus=[0, 3, 4, 11, 5, 6, 7])
ordinaire['players'][pid].update(power=[0, 2, 4, 0], knowledge=0)
for secteur, case in enumerate((h for row in ordinaire['map'].values() for h in row.values()), 1):
    case['tileNum'] = secteur
historique = resume(ordinaire, toutes_suites=True)
essai = resume(ordinaire, toutes_suites=True, expansion=True)
assert essai['choix'] == historique['choix']
assert sum('expansion' in ligne for ligne in essai['plans']) == 2
assert all(a['plan'] == b['plan'] for a, b in zip(essai['plans'][:2], historique['plans'][:2]))
assert all('etat_fin' not in ligne for ligne in essai['plans'])
print('Expansion : départage, horizon, budget, paiement et immutabilité vérifiés.')
