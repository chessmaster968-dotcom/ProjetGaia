"""Positions minimales pour les coûts, stocks et distances de construction."""
from copy import deepcopy
import json
from pathlib import Path

from analyse import analyze, distance
from sequences import appliquer

SOURCE = json.loads(Path(__file__).with_name('coup61.json').read_text())
PID = str(SOURCE['gamestate']['active_player'])
ADVERSAIRE = next(j for j in SOURCE['players'] if j != PID)


def case(q, type_planete=1, batiment=None, joueur=PID, r=0):
    return {'q': q, 'r': r, 'planetType': type_planete, 'tileNum': 1,
            'buildings': [] if batiment is None else [
                {'playerId': int(joueur), 'buildingId': batiment, 'isPartOfFed': 0}]}


def position(batiment=4):
    d = deepcopy(SOURCE)
    d['gamestate']['name'] = 'statePlayerTurn'
    d['map'] = {'0': {'0': case(0, batiment=batiment)}, '1': {'0': case(1)}}
    p = d['players'][PID]
    p.update(raceId=1, gold=12, ore=8, knowledge=3, qic=0, power=[0]*4, techs=[], research=[0]*7,
             buildings={str(i): 1 for i in range(4, 10)}, numAvailGaiaformers=0)
    return d, p


def choix(d, groupe, coord, nature):
    effets = {}
    analyze(d, effets, ignorer_alliances=True)
    return [e for (g, _), e in effets.items() if g == groupe
            and e['construction'] == (coord, nature) and not e['incomplet']]


# R-010/011/012/023 : mine accessible, coût exact, stock, occupation, et refus au rejeu.
d, p = position()
p.update(gold=2, ore=1, knowledge=0)
mine, = choix(d, 'Mine ordinaire', (1, 0), 4)
assert mine['cout'] == (2,1,0,0,0,0,0)
suite, _ = appliquer(d, 'Mine ordinaire', mine)
assert suite['players'][PID]['buildings']['4'] == 0
assert (suite['players'][PID]['gold'], suite['players'][PID]['ore']) == (0,0)
assert suite['map']['1']['0']['buildings'][0]['buildingId'] == 4
assert d['map']['1']['0']['buildings'] == []
for champ in ('gold', 'ore'):
    test = deepcopy(d)
    test['players'][PID][champ] -= 1
    assert not choix(test, 'Mine ordinaire', (1,0), 4)
    assert appliquer(test, 'Mine ordinaire', mine) is None
for occupant in (PID, ADVERSAIRE):
    test = deepcopy(d)
    test['map']['1']['0'] = case(1, batiment=4, joueur=occupant)
    assert not choix(test, 'Mine ordinaire', (1,0), 4)
    assert appliquer(test, 'Mine ordinaire', mine) is None
p['buildings']['4'] = 0
assert not choix(d, 'Mine ordinaire', (1,0), 4)

# R-013–022 : coûts de chaque amélioration, stock et retour du bâtiment remplacé.
for depart, arrivee, groupe, credits, minerai in [
        (4,5,'Amélioration',6,2), (5,6,'Laboratoire',5,3),
        (5,9,'Institut',6,4), (6,7,'Académie',6,6), (6,8,'Académie',6,6)]:
    d, p = position(depart)
    propositions = choix(d, groupe, (0,0), arrivee)
    assert propositions and all(e['cout'][:2] == (credits, minerai) for e in propositions)
    option = next(e for e in propositions if not e["gains"])
    apres, chemin = appliquer(d, groupe, option, indice_paiement=0)
    q = apres['players'][PID]
    assert (q['gold'], q['ore']) == (p['gold']-credits, p['ore']-minerai), (groupe, chemin, option['gains'], q['gold'], q['ore'])
    assert q['buildings'][str(depart)] == p['buildings'][str(depart)]+1
    assert q['buildings'][str(arrivee)] == p['buildings'][str(arrivee)]-1
    assert apres['map']['0']['0']['buildings'][0]['buildingId'] == arrivee
    assert d['map']['0']['0']['buildings'][0]['buildingId'] == depart
    p['buildings'][str(arrivee)] = 0
    assert not choix(d, groupe, (0,0), arrivee)
    assert appliquer(d, groupe, option) is None

for q, joueur, tarifs in [(2,ADVERSAIRE,3), (3,ADVERSAIRE,6), (2,PID,6)]:
    d, p = position()
    d['map'][str(q)] = {'0': case(q, batiment=4, joueur=joueur)}
    comptoir, = choix(d, 'Amélioration', (0,0), 5)
    assert comptoir['cout'][:2] == (tarifs,2)

# R-026/027/028 : diagonales hexagonales, portée de recherche et +2 par QIC.
assert [distance(case(0), case(q, r=r)) for q,r in
        ((0,0),(1,0),(1,-1),(1,1),(3,-2),(-3,2))] == [0,1,1,2,3,3]
for niveau, portee in enumerate((1,1,2,2,3,4)):
    d, p = position()
    p['research'][2] = niveau
    d['map'][str(portee)] = {'0': case(portee)}
    d['map'][str(portee+1)] = {'0': case(portee+1)}
    assert choix(d, 'Mine ordinaire', (portee,0), 4)
    assert not choix(d, 'Mine ordinaire', (portee+1,0), 4)
d, p = position()
p['qic'] = 1
for q in (2,3,4):
    d['map'][str(q)] = {'0': case(q)}
    options = choix(d, 'Mine ordinaire', (q,0), 4)
    if q <= 3:
        assert options and all(e['cout'][3] == 1 for e in options)
    else:
        assert not options
print('Construction : terrain, coûts, stocks, retours, voisinage, navigation et QIC vérifiés.')

# R-029/030/031/039/040 : coûts d'habitabilité comparés à coût de mine constant.
for niveau, par_etape in enumerate((3,3,2,1,1,1)):
    for planete, etapes in enumerate((0,1,2,3,3,2,1), 1):
        d, p = position()
        p.update(ore=15, qic=0)
        p['research'][1] = niveau
        d['map']['1']['0']['planetType'] = planete
        options = choix(d, 'Mine ordinaire', (1,0), 4)
        assert options and all(e['cout'][:2] == (2,1+etapes*par_etape) for e in options)

d, p = position()
p.update(gold=2, ore=1, knowledge=0, qic=1)
d['map']['1']['0']['planetType'] = 8
gaia, = choix(d, 'Mine ordinaire', (1,0), 4)
assert gaia['cout'][:4] == (2,1,0,1)
p['qic'] = 0
assert not choix(d, 'Mine ordinaire', (1,0), 4)
p.update(gold=10, ore=12, qic=2)
d['map']['1']['0']['planetType'] = 12
proto, = choix(d, 'Mine ordinaire', (1,0), 4)
assert proto['cout'][:2] == (2,10) and proto['pv']-proto['bonus_manche'] == 6

d['map']['1']['0']['planetType'] = 11
assert not choix(d, 'Mine ordinaire', (1,0), 4)
p['numAvailGaiaformers'] = 1
asteroide, = choix(d, 'Mine ordinaire', (1,0), 4)
assert asteroide['cout'] == (0,0,0,0,0,0,1)
apres, _ = appliquer(d, 'Mine ordinaire', asteroide, indice_paiement=0)
assert apres['players'][PID]['numAvailGaiaformers'] == 0
assert apres['map']['1']['0']['buildings'][0]['buildingId'] == 4

# R-032 à R-035 : génération à chaque niveau, réserve, et occupation.
def projets(d):
    effets = {}
    analyze(d, effets, ignorer_alliances=True)
    return [e for (g, _), e in effets.items() if g == 'Projet Gaia' and e['cible'] == (1,0)]

for niveau, jetons in ((1,6),(2,6),(3,4),(4,3),(5,3)):
    d, p = position()
    p.update(knowledge=0, ore=0, qic=0, numAvailGaiaformers=1, power=[0,jetons,0,0])
    p['research'][4] = niveau
    d['map']['1']['0']['planetType'] = 9
    projet, = projets(d)
    assert projet['cout'] == (0,0,0,0,0,jetons,1), (niveau,projet['cout'])
    suite, _ = appliquer(d, 'Projet Gaia', projet, indice_paiement=0)
    assert suite['players'][PID]['numAvailGaiaformers'] == 0
    assert suite['players'][PID]['power'][0] == jetons
    assert suite['map']['1']['0']['buildings'][0]['buildingId'] == 2
    assert suite['map']['1']['0']['planetType'] == 9
    assert not projets(suite)
    for motif in ('mauvais_type','occupée','gaiaformeur_absent','manque_jeton'):
        test = deepcopy(d)
        j = test['players'][PID]
        h = test['map']['1']['0']
        if motif == 'mauvais_type':
            h['planetType'] = 8
        elif motif == 'occupée':
            h['buildings'] = case(1,9,2,ADVERSAIRE)['buildings']
        elif motif == 'gaiaformeur_absent':
            j['numAvailGaiaformers'] = 0
        else:
            j['power'][1] -= 1
        assert not projets(test), (motif,niveau)
        assert appliquer(test, "Projet Gaia", projet) is None, (motif,niveau)
print('Habitabilité et projets Gaïa : coûts par niveau, réserve, occupation et application vérifiés.')

# R-037 : planète déjà formée, réservation personnelle et retour du Gaïaformeur.
d, p = position()
p.update(gold=2, ore=1, knowledge=0, qic=0)
d['map'] = {'0': {'0': case(0, batiment=4)}, '5': {'0': case(5,8,2)}}
mine, = choix(d, 'Mine ordinaire', (5,0), 4)
assert mine['cout'] == (2,1,0,0,0,0,0)
suite, _ = appliquer(d, 'Mine ordinaire', mine)
assert suite['players'][PID]['numAvailGaiaformers'] == 1
assert suite['map']['5']['0']['buildings'][0]['buildingId'] == 4
d['map']['5']['0']['buildings'] = case(5,8,2,ADVERSAIRE)['buildings']
assert not choix(d, 'Mine ordinaire', (5,0), 4)
assert appliquer(d, 'Mine ordinaire', mine) is None
print('Planète réservée : pas de QIC ni de portée pour le propriétaire, refus pour l’adversaire.')
