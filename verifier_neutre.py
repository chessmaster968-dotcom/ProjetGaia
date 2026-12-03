"""R-157 : rang du joueur neutre dans les parties humaines."""
import json
from pathlib import Path
from objectifs import objectifs_fin

position = json.loads(Path(__file__).with_name('coup61.json').read_text())
joueurs = position['players']
moi, rival, tiers = joueurs
position['players'] = {moi: joueurs[moi], rival: joueurs[rival]}
position['board']['endGameBonus'] = [3, 6]
for flag, seuil in [(0, 5), ('0', 5), ('false', 5), (1, 6), ('1', 6), (True, 6)]:
    position['board']['config']['lostFleet'] = flag
    types, satellites = objectifs_fin(position)
    assert types['compteurs']['neutre'] == seuil
    assert satellites['compteurs']['neutre'] == 8

# Le rival a zéro satellite. Le joueur actif rejoint puis dépasse le neutre.
position['map'] = {}
for q in range(9):
    case = dict(q=q, r=0, buildings=[dict(playerId=moi, buildingId=1)])
    position['map'][str(q)] = {'0': case}
    if q >= 6:
        assert objectifs_fin(position)[1]['pv'][moi] == (12, 15, 18)[q-6]

position['players'][tiers] = joueurs[tiers]
for effectif in (3, 4):
    if effectif == 4:
        position['players']['4'] = joueurs[tiers]
    assert all('neutre' not in obj['compteurs'] for obj in objectifs_fin(position))
print('R-157 : seuils de variante, rangs et égalités à deux, absence de neutre à trois et quatre vérifiés.')
