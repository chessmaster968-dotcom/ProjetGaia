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

# Rejeu des offres périmées : portée, coût courant, accès aux projets immédiats.
d, p = position()
d['map'] = {'0': {'0': case(0, batiment=4)}, '4': {'0': case(4,9)}}
p.update(boosterId=14, numAvailGaiaformers=1, power=[0,6,0,2], qic=3,
         techs=[{'techId':41,'isCovered':0,'isActionUsed':0}])
p['research'][4]=1
d['board']['config']['lostFleet']=True
for action in (15,38):
    d['board']['usedActions'][action]=0
next(v for v in d['board']['lostFleet']['ships'] if v['type']==16)['playerIds']=[int(PID)]
def projets_cibles(d):
    effets={}
    analyze(d,effets,ignorer_alliances=True)
    return {(g,e['action']):e for (g,_),e in effets.items()
            if g in ('Projet Gaia','Projet Gaia via T. F. Mars','Booster Projet Gaia')
            and e['cible']==(4,0)}
familles=(('Projet Gaia',None),('Projet Gaia via T. F. Mars',38),('Booster Projet Gaia',15))
offres=projets_cibles(d)
for famille in familles:
    g,a=famille
    e=offres[famille]
    assert e['cout'][3]==1 and appliquer(d,g,e) is not None, famille
    # Une technologie de portée recouverte ne peut plus financer cette cible à 1 QIC.
    modifie=deepcopy(d)
    modifie['players'][PID]['techs'][0]['isCovered']=1
    avant=deepcopy(modifie)
    assert appliquer(modifie,g,e) is None, (famille,'portee')
    assert modifie==avant
    nouveau=projets_cibles(modifie)[famille]
    assert nouveau['cout'][3]==2 and appliquer(modifie,g,nouveau) is not None, famille
    # Un Gaïaformeur placé n'est jamais une origine de portée.
    sans_origine=deepcopy(d)
    sans_origine['map']['0']['0']=case(0,8,2)
    assert appliquer(sans_origine,g,e) is None, (famille,'origine')
    absente=deepcopy(d)
    del absente['map']['4']
    assert appliquer(absente,g,e) is None, (famille,'cible absente')
    if a is not None:
        sans_flotte=deepcopy(d)
        sans_flotte['board']['config']['lostFleet']=False
        assert appliquer(sans_flotte,g,e) is None, famille
        assert famille not in projets_cibles(sans_flotte), famille
# Au niveau 1, l'ancienne offre à trois jetons du niveau 4 est illégale.
avance=deepcopy(d)
avance['players'][PID]['research'][4]=4
ancien=projets_cibles(avance)[familles[0]]
assert ancien['cout'][5]==3 and appliquer(avance,'Projet Gaia',ancien) is not None
assert appliquer(d,'Projet Gaia',ancien) is None
# Le rejeu au niveau 0 est également interdit, même avec une réserve construite.
niveau_zero=deepcopy(d)
niveau_zero['players'][PID]['research'][4]=0
assert appliquer(niveau_zero,'Projet Gaia',offres[familles[0]]) is None
assert familles[0] not in projets_cibles(niveau_zero)
print('Rejeu des projets Gaïa : coût courant, portée, origine, cible absente et extension.')

# R-013/R-014/R-025 : un tarif mémorisé n'est plus valable si le voisinage change.
d, p = position()
d['map']['2']={'0':case(2,batiment=4,joueur=ADVERSAIRE)}
reduit, = choix(d,'Amélioration',(0,0),5)
assert reduit['cout']==(3,2,0,0,0,0,0)
assert appliquer(d,'Amélioration',reduit) is not None
sans_voisin=deepcopy(d)
sans_voisin['map']['2']['0']['buildings']=[]
avant=deepcopy(sans_voisin)
assert appliquer(sans_voisin,'Amélioration',reduit) is None, 'comptoir : ancien tarif réduit'
assert sans_voisin==avant
plein, = choix(sans_voisin,'Amélioration',(0,0),5)
assert plein['cout']==(6,2,0,0,0,0,0)
assert appliquer(sans_voisin,'Amélioration',plein) is not None
assert appliquer(d,'Amélioration',plein) is None, 'comptoir : ancien plein tarif'
for piece in (1,2,3):
    non_eligible=deepcopy(sans_voisin)
    non_eligible['map']['2']['0']=case(2,batiment=piece,joueur=ADVERSAIRE)
    assert appliquer(non_eligible,'Amélioration',reduit) is None, piece
    assert appliquer(non_eligible,'Amélioration',plein) is not None, piece
# Les autres améliorations ordinaires ne peuvent être rejouées à prix falsifié.
for depart,arrivee,groupe in [(5,6,'Laboratoire'),(5,9,'Institut'),(6,7,'Académie'),(6,8,'Académie')]:
    d,p=position(depart)
    e=next(e for e in choix(d,groupe,(0,0),arrivee) if not e['gains'])
    assert appliquer(d,groupe,e) is not None, (groupe,arrivee)
    avant=deepcopy(d)
    for index in (0,1):
        cout=list(e['cout'])
        cout[index]-=1
        assert appliquer(d,groupe,{**e,'cout':tuple(cout)}) is None, (groupe,arrivee,index)
        assert d==avant
print('Rejeu des améliorations ordinaires : voisinage courant, prix exact et immutabilité.')


# V64 : une offre de mine ordinaire ne doit pas survivre à un prix de
# terraformation/navigation devenu périmé, ni à un terrain interdit.
d, p = position()
p.update(gold=15, ore=15, qic=5, knowledge=0)
d['map']['1']['0']['planetType'] = 2
p['research'][1] = 3
offre, = choix(d, 'Mine ordinaire', (1,0), 4)
assert offre['cout'] == (2,2,0,0,0,0,0)
assert appliquer(d, 'Mine ordinaire', offre) is not None
p['research'][1] = 0
avant = deepcopy(d)
assert appliquer(d, 'Mine ordinaire', offre) is None, 'mine : terraformation périmée'
assert d == avant
actuelle, = choix(d, 'Mine ordinaire', (1,0), 4)
assert actuelle['cout'] == (2,4,0,0,0,0,0)
assert appliquer(d, 'Mine ordinaire', actuelle) is not None

d, p = position()
p.update(gold=15, ore=15, qic=5, knowledge=0)
p['research'][2] = 2
d['map']['2'] = {'0':case(2)}
offre, = choix(d, 'Mine ordinaire', (2,0), 4)
assert offre['cout'][3] == 0
p['research'][2] = 0
avant = deepcopy(d)
assert appliquer(d, 'Mine ordinaire', offre) is None, 'mine : portée périmée'
assert d == avant
actuelle, = choix(d, 'Mine ordinaire', (2,0), 4)
assert actuelle['cout'][3] == 1
assert appliquer(d, 'Mine ordinaire', actuelle) is not None

d, p = position()
p.update(gold=15, ore=15, qic=5, knowledge=0)
offre, = choix(d, 'Mine ordinaire', (1,0), 4)
for terrain in (0,9,10,15):
    test = deepcopy(d)
    test['map']['1']['0']['planetType'] = terrain
    avant = deepcopy(test)
    assert appliquer(test, 'Mine ordinaire', offre) is None, ('mine : terrain',terrain)
    assert test == avant
test = deepcopy(d)
test['gamestate']['name'] = 'stateChargePwr'
assert appliquer(test, 'Mine ordinaire', offre) is None
test = deepcopy(d)
test['map']['0']['0']['buildings'][0]['buildingId'] = 2
assert appliquer(test, 'Mine ordinaire', offre) is None, 'mine : aucune origine'
for terrain in (8,11,12):
    test = deepcopy(d)
    test['map']['1']['0']['planetType'] = terrain
    test['players'][PID]['numAvailGaiaformers'] = 1
    assert appliquer(test, 'Mine ordinaire', offre) is None, ('mine : coût terrain changé',terrain)
    actuelle, = choix(test, 'Mine ordinaire', (1,0), 4)
    assert appliquer(test, 'Mine ordinaire', actuelle) is not None
test = deepcopy(d)
test['map']['1']['0'] = case(1,8,2)
actuelle, = choix(test, 'Mine ordinaire', (1,0), 4)
suite, _ = appliquer(test, 'Mine ordinaire', actuelle)
assert suite['players'][PID]['numAvailGaiaformers'] == 1
print('V64 mine ordinaire : coûts courants, terrains, phase, origine et retour du Gaïaformeur.')

# V66 : coût courant des mines avec terraformation offerte (cases puissance).
for groupe,action,etapes,puissance in (
        ('Mine avec 1 étape offerte',11,1,3),
        ('Mine avec 2 étapes offertes',12,2,5)):
    d,p=position()
    p.update(gold=15,ore=15,qic=5,knowledge=0,power=[0,0,0,6])
    d['board']['usedActions'][action]=0
    d['map']['1']['0']['planetType']=4
    p['research'][1]=3
    e,=choix(d,groupe,(1,0),4)
    assert e['cout']==(2,1+3-etapes,0,0,puissance,0,0)
    assert appliquer(d,groupe,e) is not None
    p['research'][1]=0
    avant=deepcopy(d)
    assert appliquer(d,groupe,e) is None,(groupe,'terraformation périmée')
    assert d==avant
    actuelle,=choix(d,groupe,(1,0),4)
    assert actuelle['cout']==(2,1+3*(3-etapes),0,0,puissance,0,0)
    assert appliquer(d,groupe,actuelle) is not None
    test=deepcopy(d)
    test['map']['1']['0']['planetType']=1
    assert appliquer(test,groupe,actuelle) is None
print('V66 : mines avec étapes offertes, prix courant et immutabilité.')

# V66 boosters : un pouvoir conservé ne fige ni le coût ni la portée.
for groupe,action,booster in (('Booster terraformation',13,1),('Booster portée',14,2)):
    d,p=position()
    d['board']['config']['lostFleet']=True
    p.update(gold=15,ore=15,qic=5,knowledge=0,boosterId=booster,hasPassed=0)
    d['board']['usedActions'][action]=0
    if action==13:
        cible=(1,0)
        d['map']['1']['0']['planetType']=4
        p['research'][1]=3
        attendu=(2,3,0,0,0,0,0)
        actuel=(2,7,0,0,0,0,0)
        piste=1
    else:
        cible=(5,0)
        d['map']['5']={'0':case(5)}
        p['research'][2]=2
        attendu=(2,1,0,0,0,0,0)
        actuel=(2,1,0,1,0,0,0)
        piste=2
    offre,=choix(d,groupe,cible,4)
    assert offre['cout']==attendu,(groupe,offre['cout'])
    assert appliquer(d,groupe,offre) is not None
    p['research'][piste]=0
    avant=deepcopy(d)
    assert appliquer(d,groupe,offre) is None,(groupe,'tarif périmé')
    assert d==avant
    e,=choix(d,groupe,cible,4)
    assert e['cout']==actuel,(groupe,e['cout'])
    suite,_=appliquer(d,groupe,e)
    assert suite['board']['usedActions'][action] and d==avant
    assert appliquer(suite,groupe,e) is None
    sans=deepcopy(d)
    sans['players'][PID]['boosterId']=6
    assert appliquer(sans,groupe,e) is None
    assert appliquer(d,groupe,{**e,'action':None}) is None
print('V66 boosters : coût courant de terraformation et portée, consommation, immutabilité.')

# V67 : pouvoirs de construction des Gleens et des Géants.
for race,groupe,action,terrain,coord in (
        (4,'Exploration Gleens',16,4,(4,0)),
        (18,'Exploration des Géants',17,12,(1,0))):
    d,p=position()
    d['board']['config']['lostFleet']=True
    p.update(raceId=race,gold=30,ore=15,qic=8,knowledge=0,hasPassed=0)
    d['board']['usedActions'][action]=0
    q,r=coord
    d['map'][str(q)]={'0':case(q,terrain)}
    p['research'][1]=3
    e,=choix(d,groupe,coord,4)
    assert appliquer(d,groupe,e) is not None, (groupe,'nominal')
    modifie=deepcopy(d)
    if action==16:
        modifie['players'][PID]['research'][2]=0
        # Le niveau 2 donne une portée totale de 4, le niveau 0 de 3.
        d['players'][PID]['research'][2]=2
        e,=choix(d,groupe,coord,4)
        assert e['cout'][3]==0
        assert appliquer(d,groupe,e) is not None
    else:
        modifie['players'][PID]['research'][1]=0
    avant=deepcopy(modifie)
    assert appliquer(modifie,groupe,e) is None,(groupe,'tarif périmé')
    assert modifie==avant
    nouveau,=choix(modifie,groupe,coord,4)
    assert nouveau['cout']!=e['cout']
    assert appliquer(modifie,groupe,nouveau) is not None
print('V67 : Gleens et Géants, tarifs courants, nouveaux paiements et immutabilité.')

# V68 : trois actions de construction des vaisseaux (extension p.14).
for groupe,action,navire,terrain,coord,cout in (
    ('Mine via T. F. Mars',35,16,4,(1,0),(5,3,0,0,0,0,0)),
    ('Mine via le Crépuscule',37,18,1,(4,0),(2,1,1,0,0,0,0)),
    ('Astéroïde via Éclipse',36,15,11,(1,0),(6,0,0,0,0,0,0))):
    d,p=position()
    d['board']['config']['lostFleet']=True
    p.update(gold=30,ore=15,qic=8,knowledge=8,hasPassed=0)
    p['research'][1]=3
    d['board']['usedActions'][action]=0
    next(v for v in d['board']['lostFleet']['ships'] if v['type']==navire)['playerIds']=[int(PID)]
    q,r=coord
    d['map'][str(q)]={'0':case(q,terrain)}
    e,=choix(d,groupe,coord,4)
    assert e['cout']==cout,(groupe,e['cout'])
    assert appliquer(d,groupe,e) is not None,(groupe,'nominal')
    avant=deepcopy(d)
    prix=list(cout)
    prix[0]-=1
    assert appliquer(d,groupe,{**e,'cout':tuple(prix)}) is None,(groupe,'prix falsifié')
    assert d==avant
    modifie=deepcopy(d)
    if action==35:
        modifie['players'][PID]['research'][1]=0
    elif action==37:
        # Perte d'une origine proche après changement de position.
        modifie['map']['-2']={'0':case(-2,batiment=4)}
        modifie['map']['0']['0']['buildings']=[]
    else:
        modifie['map'][str(q)]['0']['planetType']=1
    avant=deepcopy(modifie)
    assert appliquer(modifie,groupe,e) is None,(groupe,'offre périmée')
    assert modifie==avant
    if action!=36:
        nouveau,=choix(modifie,groupe,coord,4)
        assert nouveau['cout']!=cout
        assert appliquer(modifie,groupe,nouveau) is not None
    else:
        assert not choix(modifie,groupe,coord,4)
print('V68 : trois mines de vaisseaux, prix courants, terrain, portée et immutabilité.')

# V69 : une offre de bricolage ne conserve pas un tarif périmé.
# Extension p. 13, appendice I ; la numérotation des tuiles est celle de BGA.
for manche,tuile,etapes in ((2,1,1),(5,4,3)):
    d,p=position(9)
    d['board']['config']['lostFleet']=True
    d['board']['roundNum']=manche
    d['board']['usedActions'][45]=0
    p.update(raceId=15,terraBoard=[2,4,5],gold=20,ore=12,qic=8,
             hasPassed=0,hasUsedPiAction=0,activeTinkerTokenId=tuile)
    p['buildings']['9']=0
    p['research'][1]=3
    d['map']['1']['0']=case(1,4)
    e,=choix(d,'Bricolage',(1,0),4)
    assert e['cout']==(2,1+3-etapes,0,0,0,0,0)
    avant=deepcopy(d)
    suite,_=appliquer(d,'Bricolage',e)
    assert suite['players'][PID]['hasUsedPiAction'] and suite['board']['usedActions'][45]
    assert d==avant and appliquer(suite,'Bricolage',e) is None
    assert appliquer(d,'Bricolage',{**e,'cout':(1,*e['cout'][1:])}) is None, ('Bricolage',tuile,'prix falsifié')
    assert appliquer(d,'Bricolage',{**e,'construction':None}) is None
    if tuile==1:
        p['research'][1]=0
        assert appliquer(d,'Bricolage',e) is None, 'Bricolage : tarif périmé'
        nouveau,=choix(d,'Bricolage',(1,0),4)
        assert nouveau['cout']==(2,7,0,0,0,0,0)
        assert appliquer(d,'Bricolage',nouveau) is not None
print('V69 : deux constructions de bricolage, tarifs, consommation et immutabilité.')

# Extension p. 15, appendices V-VI : mine gratuite, étapes et portée
# dépendantes du bonus effectivement en cours, pas d'une offre ancienne.
for etapes,illimitee,cout in (
        (2,False,(0,1,0,1,0,0,0)),
        (0,True,(0,3,0,0,0,0,0)),
        (3,False,(0,0,0,1,0,0,0))):
    d,p=position()
    d['board']['config']['lostFleet']=True
    p.update(gold=20,ore=12,qic=8,hasPassed=0)
    p['research'][1]=3
    p['research'][2]=2
    d['map']['4']={'0':case(4,4)}
    d['gamestate']['name']='stateExtraMineBuild'
    d['board']['lostFleet'].update(extraMineFree=1,extraMineDist=0,
                                  extraMineSteps=etapes,extraMineUnlimited=illimitee)
    e,=choix(d,'Mine bonus',(4,0),4)
    assert e['cout']==cout,(etapes,e['cout'])
    avant=deepcopy(d)
    suite,_=appliquer(d,'Mine bonus',e)
    assert suite['map']['4']['0']['buildings'][0]['buildingId']==4
    assert d==avant
    tour=deepcopy(d)
    tour['gamestate']['name']='statePlayerTurn'
    assert appliquer(tour,'Mine bonus',e) is None, ('Mine bonus','hors phase')
    stale=deepcopy(d)
    if illimitee:
        stale['board']['lostFleet']['extraMineUnlimited']=False
    elif etapes==2:
        stale['players'][PID]['research'][1]=0
    else:
        stale['players'][PID]['research'][2]=0
    copie=deepcopy(stale)
    assert appliquer(stale,'Mine bonus',e) is None, ('Mine bonus','tarif périmé',etapes)
    assert stale==copie
    nouveau,=choix(stale,'Mine bonus',(4,0),4)
    assert nouveau['cout']!=cout
    assert appliquer(stale,'Mine bonus',nouveau) is not None
    non_gratuite=deepcopy(d)
    non_gratuite['board']['lostFleet']['extraMineFree']=0
    assert appliquer(non_gratuite,'Mine bonus',e) is None
    # Une planète Gaia non préparée reste payante même à portée illimitée.
    d['map']['8']={'0':case(8,8)}
    gaia,=choix(d,'Mine bonus',(8,0),4)
    assert gaia['cout']==(0,0,0,1 if illimitee else 4,0,0,0)
    assert appliquer(d,'Mine bonus',gaia) is not None
    assert appliquer(d,'Mine bonus',{**gaia,'cout':(0,)*7}) is None
print('V69 : trois bonus de mine, phase, gratuité, portée, terraformation et supplément Gaia.')


# V70 : l'effet immédiat des tuiles Technologie/Alliance ne donne qu'une mine.
# Deux cibles légales distinctes sont proposées avant le choix ; après celui-ci
# ou le renoncement, aucune n'est rejouable, sans transition légale vers un nouveau bonus.
for renoncer in (False,True):
    d,p=position()
    d['board']['config']['lostFleet']=True
    d['board']['lostFleet'].update(extraMineFree=1,extraMineSteps=3,
                                  extraMineDist=0,extraMineUnlimited=True)
    d['gamestate']['name']='stateExtraMineBuild'
    p.update(gold=20,ore=12,qic=8,hasPassed=0)
    p['buildings']['4']=3
    d['map']['2']={'0':case(2)}
    effets={}
    analyze(d,effets,ignorer_alliances=True)
    premier,=choix(d,'Mine bonus',(1,0),4)
    autre,=choix(d,'Mine bonus',(2,0),4)
    # Le libellé public est enrichi des PV ; identifier le choix par groupe et préfixe.
    refus,=(e for (g,l),e in effets.items() if g=='Mine bonus' and l.startswith('Renoncer'))
    assert refus['construction'] is None and not any(refus['cout'])
    avant=deepcopy(d)
    apres,_=appliquer(d,'Mine bonus',refus if renoncer else premier)
    assert apres['gamestate']['name']=='stateConvert', ('V70 bonus non consommé',renoncer)
    assert set(analyze(apres))=={'Fin de tour'}
    assert not any(apres['board']['lostFleet'].get(k) for k in
                   ('extraMineFree','extraMineSteps','extraMineDist','extraMineUnlimited'))
    for effet in (premier,autre,refus):
        assert appliquer(apres,'Mine bonus',effet) is None
    assert apres['players'][PID]['buildings']['4']==p['buildings']['4']-int(not renoncer)
    assert d==avant and apres['board']['usedActions']==d['board']['usedActions']
print('V70 : bonus immédiat consommé après placement ou renoncement, aucun second choix, immutabilité.')


# V73 : extension p.13, appendice II. Le prix de ces deux actions
# comprend exactement trois puissances et un ou deux minerais.
for groupe, action, navire, depart, arrivee, minerai in (
        ('Comptoir via Rébellion',40,17,4,5,1),
        ('Laboratoire via Crépuscule',39,18,5,6,2)):
    d,p=position(depart)
    d['board']['config']['lostFleet']=True
    p.update(gold=20,ore=10,qic=3,knowledge=8,power=[0,0,6,0],hasPassed=0)
    d['board']['usedActions'][action]=0
    next(v for v in d['board']['lostFleet']['ships'] if v['type']==navire)['playerIds']=[int(PID)]
    options=choix(d,groupe,(0,0),arrivee)
    assert options, (groupe,'aucune offre nominale')
    e=options[0]
    assert e['action']==action and e['cout']==(0,minerai,0,0,3,0,0)
    avant=deepcopy(d)
    suite,_=appliquer(d,groupe,e,indice_paiement=0)
    assert suite['board']['usedActions'][action] and d==avant
    assert suite['map']['0']['0']['buildings'][0]['buildingId']==arrivee
    assert appliquer(suite,groupe,e) is None
    for index in (1,4):
        prix=list(e['cout'])
        prix[index]-=1
        assert appliquer(d,groupe,{**e,'cout':tuple(prix)}) is None, ('V73 prix falsifié',groupe,index)
        assert d==avant
    assert appliquer(d,groupe,{**e,'action':None}) is None, ('V73 action manquante',groupe)
    assert appliquer(d,groupe,{**e,'construction':None}) is None
    assert d==avant
print('V73 : deux améliorations des vaisseaux, prix exacts, consommation et immutabilité.')


# V123 — extension p.8/10/13 : les quatre factions nouvelles n'ont
# pas de planète natale gratuite après installation. Tester tous les
# niveaux et terrains ordinaires, puis les deux terrains d'extension.
from factions import HOME, terraforming
from itertools import combinations
n_v123=0
for race in (15,17):
    for chers in combinations(range(1,8),3):
        for terrain in range(1,8):
            assert terraforming({'raceId':race,'terraBoard':list(chers)},terrain)==(3 if terrain in chers else 1)
            n_v123+=1
print('V123 :',n_v123,'combinaisons de plateau de terraformation Moweyds/Briconautes.',flush=True)

n_v123=0
for race in (15,16,17,18):
    for niveau,prix in enumerate((3,3,2,1,1,1)):
        for terrain in (*range(1,9),11,12):
            d,p=position()
            d['board']['config']['lostFleet']=True
            d['board']['roundNum']=3
            p.update(raceId=race,terraBoard=[2,4,6],gold=20,ore=15,qic=8,
                     numAvailGaiaformers=1,activeTinkerTokenId=2,hasPassed=0)
            p['research'][1]=niveau
            d['map']['0']['0']['planetType']=HOME[race]
            d['map']['1']['0']['planetType']=terrain
            options=choix(d,'Mine ordinaire',(1,0),4)
            assert options,(race,niveau,terrain)
            etapes=3 if terrain==12 else 0 if terrain in (8,11) else (
                3 if race in (15,17) and terrain in (2,4,6) else
                2 if race==18 else 1)
            qic=(2 if race in (15,16,18) else 1) if terrain==8 else 0
            attendu=(0,0,0,0,0,0,1) if terrain==11 else (2,1+etapes*prix,0,qic,0,0,0)
            assert all(e['cout']==attendu for e in options),(race,niveau,terrain,attendu)
            e=options[0]
            assert e['pv']-e['bonus_manche']==(6 if terrain==12 else 0),(race,niveau,terrain)
            avant=deepcopy(d)
            res=appliquer(d,'Mine ordinaire',e,indice_paiement=0)
            assert res is not None,(race,niveau,terrain)
            suite,_=res
            j=suite['players'][PID]
            assert suite['map']['1']['0']['buildings'][0]['buildingId']==4
            assert j['gold']==p['gold']-attendu[0] and j['ore']==p['ore']-attendu[1]
            assert j['qic']==p['qic']-attendu[3]
            assert j['numAvailGaiaformers']==1-int(terrain==11)
            assert d==avant
            n_v123+=1
print('V123 :',n_v123,'mines ordinaires générées et rejouées ; coûts, PV proto, Gaïaformeur et immutabilité.',flush=True)

# V126 : extension p. 11, action personnelle des Géants de l'espace :
# exactement deux étapes gratuites, paiement de la troisième si nécessaire.
groupe='Exploration des Géants'
nb_v126=0
for niveau,tarif in enumerate((3,3,2,1,1,1)):
    for terrain in (*range(1,8),12):
        d,p=position()
        d['board']['config']['lostFleet']=True
        d['board']['usedActions'][17]=0
        p.update(raceId=18,gold=30,ore=15,qic=8,knowledge=0,hasPassed=0)
        p['research'][1]=niveau
        p['buildings']['4']=3
        d['map']['0']['0']['planetType']=12
        d['map']['1']['0']=case(1,terrain)
        d['map']['-1']={'0':case(-1,terrain)}
        e,=choix(d,groupe,(1,0),4)
        second,=choix(d,groupe,(-1,0),4)
        assert e['action']==17 and e['cout']==(2,1+tarif*int(terrain==12),0,0,0,0,0),(niveau,terrain,e['cout'])
        avant=deepcopy(d)
        suite,_=appliquer(d,groupe,e,indice_paiement=0)
        assert suite['board']['usedActions'][17] and not d['board']['usedActions'][17]
        assert suite['players'][PID]['buildings']['4']==2 and d==avant
        assert appliquer(suite,groupe,second,indice_paiement=0) is None
        assert not choix(suite,groupe,(-1,0),4)
        assert appliquer(d,groupe,{**e,'action':None},indice_paiement=0) is None
        nb_v126+=1
# Gaia, astéroïde et espace vide : aucune terraformation de deux étapes.
for terrain in (0,8,9,10,11):
    d,p=position()
    d['board']['config']['lostFleet']=True
    d['board']['usedActions'][17]=0
    p.update(raceId=18,gold=30,ore=15,qic=8,knowledge=0,hasPassed=0,numAvailGaiaformers=2)
    d['map']['0']['0']['planetType']=12
    d['map']['1']['0']=case(1,terrain)
    assert not choix(d,groupe,(1,0),4),terrain
print('V126 :',nb_v126,'mines Géants, six niveaux, troisième étape, consommation et cinq terrains exclus.',flush=True)

# V131 — base p. 24, appendices V-VI : les PV de mine dépendent
# de la manche et des technologies encore actives au moment du coup.
erreurs_v131=[]
for pt,tech,prime in ((1,23,3),(8,4,3)):
    d,p=position()
    d['board']['config']['lostFleet']=True
    d['board']['roundNum']=2
    d['board']['roundBonus'][2]=3
    d['board']['roundBonus'][3]=4
    p.update(gold=20,ore=15,qic=8,hasPassed=0,artifacts=[],
             techs=[{'techId':tech,'isCovered':0,'isActionUsed':0}])
    d['map']['1']['0']['planetType']=pt
    e,=choix(d,'Mine ordinaire',(1,0),4)
    assert e['pv']==2+prime and e['bonus_manche']==2,(pt,e['detail_pv'])
    avant=deepcopy(d)
    nominal=appliquer(d,'Mine ordinaire',e,indice_paiement=0)
    assert nominal is not None and nominal[0]['players'][PID]['score']==p['score']+2+prime
    for motif in ('manche','recouvrement','deux'):
        courant=deepcopy(d)
        if motif in ('manche','deux'):
            courant['board']['roundNum']=3
        if motif in ('recouvrement','deux'):
            courant['players'][PID]['techs'][0]['isCovered']=1
        fraiche,=choix(courant,'Mine ordinaire',(1,0),4)
        attendu=2*int(motif=='recouvrement')+prime*int(motif=='manche')
        assert fraiche['pv']==attendu and fraiche['cout']==e['cout'],(pt,motif)
        copie=deepcopy(courant)
        correcte=appliquer(courant,'Mine ordinaire',fraiche,indice_paiement=0)
        assert correcte is not None and correcte[0]['players'][PID]['score']==p['score']+attendu
        perime=appliquer(courant,'Mine ordinaire',e,indice_paiement=0)
        if perime is not None and perime!=correcte:
            erreurs_v131.append((pt,motif,perime[0]['players'][PID]['score']-p['score'],attendu))
        assert courant==copie
    falsifie={**e,'pv':e['pv']+100}
    if appliquer(d,'Mine ordinaire',falsifie,indice_paiement=0) is not None:
        erreurs_v131.append((pt,'PV falsifies'))
    assert d==avant
assert not erreurs_v131, ('V131 PV mines perimes',erreurs_v131)
print('V131 : huit refus de PV perimes/falsifies, huit transitions nominales et immutabilite.',flush=True)

# V133 — extension p.14, appendice IV ; p.15, appendice V :
# un même type/secteur colonisé depuis l'offre fait disparaître la prime.
# Les technologies de mine et de terraformation restent distinctes.
for tuile in (11,12):
    d,p=position()
    d['board']['config']['lostFleet']=True
    d['board']['roundNum']=2
    d['board']['roundBonus'][2]=tuile
    p.update(gold=20,ore=15,qic=8,hasPassed=0,artifacts=[],
             techs=[{'techId':i,'isCovered':0,'isActionUsed':0} for i in (23,34)])
    p['research'][1]=3
    p['research'][2]=4
    p['buildings']['4']=3
    d['map']['1']['0']=case(1,2)
    d['map']['1']['0']['tileNum']=2
    d['map']['2']={'0':case(2,2)}
    d['map']['2']['0']['tileNum']=2
    e,=choix(d,'Mine ordinaire',(2,0),4)
    autre,=choix(d,'Mine ordinaire',(1,0),4)
    assert e['pv']==autre['pv']==8 and e['bonus_manche']==3
    avant=deepcopy(d)
    apres,_=appliquer(d,'Mine ordinaire',autre,indice_paiement=0)
    fraiche,=choix(apres,'Mine ordinaire',(2,0),4)
    assert fraiche['pv']==5 and fraiche['bonus_manche']==0 and fraiche['cout']==e['cout']
    copie=deepcopy(apres)
    assert appliquer(apres,'Mine ordinaire',fraiche,indice_paiement=0) is not None
    assert appliquer(apres,'Mine ordinaire',e,indice_paiement=0) is None
    assert d==avant and apres==copie
print('V133 : deux primes de premier secteur/type perimees refusees ; cumul des deux technologies conserve.',flush=True)

# V134 — base p.24, extension p.14-15 : une construction offerte
# ou spéciale déclenche les mêmes primes qu'une mine ordinaire.
erreurs_v134=[]
for groupe,action,race,terrain,booster,navire in (
        ('Mine avec 1 étape offerte',11,1,4,0,0),
        ('Mine avec 2 étapes offertes',12,1,4,0,0),
        ('Booster terraformation',13,1,4,1,0),
        ('Booster portée',14,1,1,2,0),
        ('Exploration Gleens',16,4,4,0,0),
        ('Exploration des Géants',17,18,12,0,0),
        ('Mine via T. F. Mars',35,1,4,0,16),
        ('Astéroïde via Éclipse',36,1,11,0,15),
        ('Mine via le Crépuscule',37,1,1,0,18),
        ('Bricolage',45,15,4,0,0),
        ('Mine bonus',0,1,4,0,0)):
    d,p=position()
    d['board']['config']['lostFleet']=True
    d['board']['roundNum']=2
    d['board']['roundBonus'][2]=3
    d['board']['roundBonus'][3]=4
    p.update(raceId=race,terraBoard=[2,4,5],gold=30,ore=15,qic=8,
             knowledge=8,power=[0,0,0,8],hasPassed=0,hasUsedPiAction=0,
             boosterId=booster,artifacts=[],activeTinkerTokenId=1,
             techs=[{'techId':23,'isCovered':0,'isActionUsed':0}])
    p['research'][1]=3
    p['buildings']['9']=0
    d['map']['1']['0']=case(1,terrain)
    if action:
        d['board']['usedActions'][action]=0
    if navire:
        next(v for v in d['board']['lostFleet']['ships'] if v['type']==navire)['playerIds']=[int(PID)]
    if groupe=='Mine bonus':
        d['gamestate']['name']='stateExtraMineBuild'
        d['board']['lostFleet'].update(extraMineFree=1,extraMineSteps=3,extraMineDist=0,extraMineUnlimited=False)
    e,=choix(d,groupe,(1,0),4)
    pv=5+6*int(terrain==12)
    assert e['pv']==pv and e['bonus_manche']==2,(groupe,e['detail_pv'])
    avant=deepcopy(d)
    nominal=appliquer(d,groupe,e,indice_paiement=0)
    assert nominal is not None and nominal[0]['players'][PID]['score']==p['score']+pv,(groupe,'nominal')
    for motif in ('manche','recouvrement','deux'):
        courant=deepcopy(d)
        if motif in ('manche','deux'):
            courant['board']['roundNum']=3
        if motif in ('recouvrement','deux'):
            courant['players'][PID]['techs'][0]['isCovered']=1
        fraiche,=choix(courant,groupe,(1,0),4)
        attendu=pv-2*int(motif in ('manche','deux'))-3*int(motif in ('recouvrement','deux'))
        assert fraiche['pv']==attendu and fraiche['cout']==e['cout'],(groupe,motif)
        copie=deepcopy(courant)
        correcte=appliquer(courant,groupe,fraiche,indice_paiement=0)
        assert correcte is not None and correcte[0]['players'][PID]['score']==p['score']+attendu,(groupe,motif)
        perime=appliquer(courant,groupe,e,indice_paiement=0)
        if perime is not None and perime!=correcte:
            erreurs_v134.append((groupe,motif))
        assert courant==copie
    if appliquer(d,groupe,{**e,'pv':e['pv']+100},indice_paiement=0) is not None:
        erreurs_v134.append((groupe,'PV falsifies'))
    assert d==avant
assert not erreurs_v134, ('V134 PV mines speciales perimes',erreurs_v134)
print('V134 : 44 mines speciales nominales et 44 refus de PV perimes/falsifies, immutabilite.',flush=True)

# V135 — Base p.24 : prime du comptoir (3/4 PV selon la manche),
# technologie avancée 24 (+3 PV par comptoir), y compris via Rébellion.
# Une technologie avancée ne peut pas être recouverte (base p.13) :
# tester ici son acquisition entre l'offre et son rejeu, pas son recouvrement.
erreurs_v135=[]
for groupe,extension in (('Amélioration',False),('Amélioration',True),
                         ('Comptoir via Rébellion',True)):
    d,p=position()
    d['board']['config']['lostFleet']=extension
    d['board']['roundNum']=2
    d['board']['roundBonus'][2]=5
    d['board']['roundBonus'][3]=3
    p.update(gold=30,ore=15,qic=8,knowledge=8,power=[0,0,0,8],
             hasPassed=0,techs=[],artifacts=[])
    if groupe=='Comptoir via Rébellion':
        d['board']['usedActions'][40]=0
        next(v for v in d['board']['lostFleet']['ships'] if v['type']==17)['playerIds']=[int(PID)]
    e,=choix(d,groupe,(0,0),5)
    assert e['pv']==e['bonus_manche']==3,(groupe,e['detail_pv'])
    avant=deepcopy(d)
    nominal=appliquer(d,groupe,e,indice_paiement=0)
    assert nominal is not None and nominal[0]['players'][PID]['score']==p['score']+3
    for motif in ('manche','tech_acquise','deux'):
        courant=deepcopy(d)
        if motif in ('manche','deux'):
            courant['board']['roundNum']=3
        if motif in ('tech_acquise','deux'):
            courant['players'][PID]['techs']=[{'techId':24,'isCovered':0,'isActionUsed':0}]
        fraiche,=choix(courant,groupe,(0,0),5)
        attendu=3*int(motif=='tech_acquise')+3*int(motif=='tech_acquise' or motif=='deux')
        assert fraiche['pv']==attendu and fraiche['cout']==e['cout'],(groupe,motif,fraiche['detail_pv'])
        copie=deepcopy(courant)
        correcte=appliquer(courant,groupe,fraiche,indice_paiement=0)
        assert correcte is not None and correcte[0]['players'][PID]['score']==p['score']+attendu
        perime=appliquer(courant,groupe,e,indice_paiement=0)
        if perime is not None:
            erreurs_v135.append((groupe,extension,motif))
        assert courant==copie
    for champ,valeur in (('pv',e['pv']+100),('bonus_manche',0),('detail_pv',{})):
        if appliquer(d,groupe,{**e,champ:valeur},indice_paiement=0) is not None:
            erreurs_v135.append((groupe,extension,champ))
    # Seconde tuile comptoir : 4 PV ; avec la technologie, 7 PV.
    autre=deepcopy(d)
    autre['board']['roundBonus'][2]=6
    autre['players'][PID]['techs']=[{'techId':24,'isCovered':0,'isActionUsed':0}]
    nouvelle,=choix(autre,groupe,(0,0),5)
    assert nouvelle['pv']==7 and nouvelle['bonus_manche']==4
    copie=deepcopy(autre)
    suite=appliquer(autre,groupe,nouvelle,indice_paiement=0)
    assert suite is not None and suite[0]['players'][PID]['score']==p['score']+7
    if appliquer(autre,groupe,e,indice_paiement=0) is not None:
        erreurs_v135.append((groupe,extension,'tuile 4 PV'))
    assert autre==copie and d==avant
assert not erreurs_v135, ('V135 PV comptoirs perimes',erreurs_v135)
print('V135 : quinze comptoirs nominaux, vingt-et-un refus de PV perimes/falsifies, immutabilite.',flush=True)

# V136 — base p. 13, 20, 24 : institut ordinaire, dont Gleens.
# Les Gleens gagnent leur tuile Alliance (0 PV propres), qui déclenche
# la prime de manche Alliance si elle est en vigueur.
erreurs_v136=[]
for extension,race in ((False,1),(True,1),(False,4),(True,4),(True,12)):
    d,p=position(6 if race==12 else 5)
    d['board']['config']['lostFleet']=extension
    d['board']['roundNum']=2
    d['board']['roundBonus'][2]=9
    d['board']['roundBonus'][3]=4
    p.update(raceId=race,gold=30,ore=15,qic=8,knowledge=8,hasPassed=0,
             techs=[],artifacts=[],fedTiles=[])
    e,=choix(d,'Institut',(0,0),9)
    assert e['pv']==e['bonus_manche']==5,(extension,race,e['detail_pv'])
    avant=deepcopy(d)
    nominal=appliquer(d,'Institut',e,indice_paiement=0)
    assert nominal is not None and nominal[0]['players'][PID]['score']==p['score']+5
    courant=deepcopy(d)
    courant['board']['roundNum']=3
    fraiche,=choix(courant,'Institut',(0,0),9)
    attendu=5*int(race==4)
    assert fraiche['pv']==fraiche['bonus_manche']==attendu
    copie=deepcopy(courant)
    correcte=appliquer(courant,'Institut',fraiche,indice_paiement=0)
    assert correcte is not None and correcte[0]['players'][PID]['score']==p['score']+attendu
    if appliquer(courant,'Institut',e,indice_paiement=0) is not None and race!=4:
        erreurs_v136.append((extension,race,'manche'))
    for champ,valeur in (('pv',105),('bonus_manche',0),('detail_pv',{})):
        if appliquer(d,'Institut',{**e,champ:valeur},indice_paiement=0) is not None:
            erreurs_v136.append((extension,race,champ))
    assert d==avant and courant==copie
assert not erreurs_v136, ('V136 PV instituts ordinaires',erreurs_v136)
print('V136 : dix instituts nominaux, dix-huit refus de PV perimes/falsifies, immutabilite.',flush=True)

# V137 — base p.20 : tuile Alliance réservée aux Gleens, gains immédiats.
erreurs_v137=[]
for extension,race in ((False,4),(True,4),(True,1)):
    d,p=position(5)
    d['board']['config']['lostFleet']=extension
    d['board']['roundNum']=2
    d['board']['roundBonus'][2]=9
    p.update(raceId=race,gold=20,ore=10,qic=4,knowledge=4,hasPassed=0,
             techs=[],artifacts=[],fedTiles=[],power=[0]*4)
    e,=choix(d,'Institut',(0,0),9)
    gains={'minerai':1,'connaissance':1,'credits':2} if race==4 else {}
    assert e['tuile']==(7 if race==4 else None) and e['gains']==gains
    avant=deepcopy(d)
    nominal=appliquer(d,'Institut',e,indice_paiement=0)
    assert nominal is not None
    apres=nominal[0]['players'][PID]
    assert apres['fedTiles']==([{'fedTokenId':7,'isGreen':1}] if race==4 else [])
    assert (apres['gold'],apres['ore'],apres['knowledge'],apres['qic'])==(
        p['gold']-6+gains.get('credits',0),p['ore']-4+gains.get('minerai',0),
        p['knowledge']+gains.get('connaissance',0),p['qic'])
    variantes=[('tuile',2 if race==4 else 7),('gains',{**gains,'credits':99}),
                ('gains',{**gains,'qic':1}),('jetons_i',1)]
    if race==4:
        variantes.extend([('tuile',None),('gains',{})])
    for champ,valeur in variantes:
        if appliquer(d,'Institut',{**e,champ:valeur},indice_paiement=0) is not None:
            erreurs_v137.append((extension,race,champ,valeur))
    assert d==avant
assert not erreurs_v137, ('V137 tuile et gains institut',erreurs_v137)
print('V137 : trois instituts nominaux, seize refus de tuile/gains falsifies, immutabilite.',flush=True)


# V141 : base p.13 / extension p.13 : acquisition obligatoire à la
# construction d'un laboratoire, d'une académie ou de l'institut Géants.
erreurs_v141=[]
nominales_v141=0
for extension,race,depart,arrivee,groupe in (
        (False,1,5,6,'Laboratoire'),(True,1,5,6,'Laboratoire'),
        (False,1,6,7,'Académie'),(False,1,6,8,'Académie'),
        (True,1,6,7,'Académie'),(True,1,6,8,'Académie'),
        (True,12,5,7,'Académie'),(True,12,5,8,'Académie'),
        (True,18,5,9,'Institut'),(True,1,5,6,'Laboratoire via Crépuscule')):
    d,p=position(depart)
    d['board']['config']['lostFleet']=extension
    d['board']['techs'][0]=3
    p.update(raceId=race,gold=20,ore=10,qic=3,knowledge=8,power=[0,0,6,0],
             hasPassed=0,techs=[],fedTiles=[],artifacts=[])
    if groupe=='Laboratoire via Crépuscule':
        d['board']['usedActions'][39]=0
        next(v for v in d['board']['lostFleet']['ships'] if v['type']==18)['playerIds']=[int(PID)]
    e=next(e for e in choix(d,groupe,(0,0),arrivee) if e['tech']==3 and e['piste']==1)
    avant=deepcopy(d)
    nominal=appliquer(d,groupe,e,indice_paiement=0)
    assert nominal is not None, (groupe,race,arrivee)
    apres=nominal[0]['players'][PID]
    assert any(t['techId']==3 for t in apres['techs']) and apres['research'][1]==1
    nominales_v141+=1
    for motif,mutation in (
            ('tech absente',{'tech':None}),
            ('tech et recherche absentes',{'tech':None,'piste':0,'gains':{},'charge':0,
                                          'jetons_i':0,'jetons_iii':0,'pv':0,
                                          'bonus_manche':0,'detail_pv':{}})):
        if appliquer(d,groupe,{**e,**mutation},indice_paiement=0) is not None:
            erreurs_v141.append((extension,race,arrivee,groupe,motif))
    assert d==avant
assert not erreurs_v141, ('V141 acquisitions obligatoires manquantes',erreurs_v141)
print(f'V141 : {nominales_v141} acquisitions obligatoires nominales, vingt refus attendus, immutabilite.',flush=True)

# V148 — Base p.13/24, extension p.13 : les effets de la technologie
# et de la recherche acquises avec une construction ne sont pas libres.
erreurs_v148=[]
nominales_v148=0
for extension,race,depart,arrivee,groupe in (
        (False,1,5,6,'Laboratoire'),(True,1,5,6,'Laboratoire'),
        (False,1,6,7,'Académie'),(False,1,6,8,'Académie'),
        (True,1,6,7,'Académie'),(True,1,6,8,'Académie'),
        (True,12,5,7,'Académie'),(True,12,5,8,'Académie'),
        (True,18,5,9,'Institut'),(True,1,5,6,'Laboratoire via Crépuscule')):
    d,p=position(depart)
    d['board']['config']['lostFleet']=extension
    d['board']['techs'][0]=3
    d['board']['roundNum']=2
    d['board']['roundBonus'][2]=9
    p.update(raceId=race,gold=20,ore=10,qic=3,knowledge=8,power=[0,0,6,0],
             hasPassed=0,techs=[],fedTiles=[],artifacts=[])
    if groupe=='Laboratoire via Crépuscule':
        d['board']['usedActions'][39]=0
        next(v for v in d['board']['lostFleet']['ships'] if v['type']==18)['playerIds']=[int(PID)]
    e=next(e for e in choix(d,groupe,(0,0),arrivee) if e['tech']==3 and e['piste']==1)
    avant=deepcopy(d)
    nominal=appliquer(d,groupe,e,indice_paiement=0)
    assert nominal is not None, (groupe,race,arrivee)
    apres=nominal[0]['players'][PID]
    assert any(t['techId']==3 for t in apres['techs']) and apres['research'][1]==1
    assert apres['score']==p['score']+e['pv']
    nominales_v148+=1
    for champ,valeur in (
            ('pv',e['pv']+100),
            ('detail_pv',{**e['detail_pv'],'Action':100}),
            ('bonus_manche',e['bonus_manche']+10),
            ('gains',{**e['gains'],'credits':99}),
            ('charge',e['charge']+1),
            ('jetons_i',e['jetons_i']+1),
            ('jetons_iii',e['jetons_iii']+1)):
        if appliquer(d,groupe,{**e,champ:valeur},indice_paiement=0) is not None:
            erreurs_v148.append((extension,race,arrivee,groupe,champ))
    assert d==avant
print(f'V148 : {nominales_v148} transitions nominales ; {len(erreurs_v148)} acceptations illicites : {erreurs_v148}',flush=True)
assert not erreurs_v148, ('V148 effets acquisition construction',erreurs_v148)


# V158 — Base p.12, extension p.14 : démarrer un projet ne colonise
# pas de planète et n'octroie ni PV, ni ressources, ni charge/jetons.
d,p=position()
d['map']={'0':{'0':case(0,batiment=4)},'4':{'0':case(4,9)}}
p.update(boosterId=14,numAvailGaiaformers=1,power=[0,6,0,2],qic=3,
         techs=[{'techId':41,'isCovered':0,'isActionUsed':0}])
p['research'][4]=1
d['board']['config']['lostFleet']=True
d['board']['roundBonus'][d['board']['roundNum']]=3
for action in (15,38):
    d['board']['usedActions'][action]=0
next(v for v in d['board']['lostFleet']['ships'] if v['type']==16)['playerIds']=[int(PID)]
offres=projets_cibles(d)
erreurs_v158=[]
avant=deepcopy(d)
for famille in familles:
    g,a=famille
    e=offres[famille]
    assert (e['pv'],e['bonus_manche'],e['gains'],e['charge'],e['jetons_i'],e['jetons_iii'])==(0,0,{},0,0,0)
    suite,_=appliquer(d,g,e,indice_paiement=0)
    j=suite['players'][PID]
    assert j['score']==p['score'] and j['numAvailGaiaformers']==0
    assert j['research']==p['research'] and j['buildings']==p['buildings']
    assert suite['map']['4']['0']['planetType']==(9 if a is None else 8)
    for champ,valeur in (('pv',100),('detail_pv',{'Action':100}),('bonus_manche',3),
                         ('gains',{'credits':1}),('charge',1),('jetons_i',1),
                         ('jetons_iii',1),('piste',3)):
        if appliquer(d,g,{**e,champ:valeur},indice_paiement=0) is not None:
            erreurs_v158.append((g,champ))
    assert d==avant
print('V158 : trois projets nominaux ; acceptations illicites :',len(erreurs_v158),erreurs_v158,flush=True)
assert not erreurs_v158


# V160 — les mines n'octroient pas de ressources/charge gratuites hors
# pouvoirs de faction (base p.11,20-21 ; extension p.8,10,13,15).
erreurs_v160=[]
nominales_v160=0
for groupe,action,race,terrain,booster,navire,extension,partage,ip,attendu,charge in (
        ('Mine ordinaire',0,1,1,0,0,True,False,False,{},0),
        ('Mine avec 1 étape offerte',11,1,4,0,0,True,False,False,{},0),
        ('Mine avec 2 étapes offertes',12,1,4,0,0,True,False,False,{},0),
        ('Booster terraformation',13,1,4,1,0,True,False,False,{},0),
        ('Booster portée',14,1,1,2,0,True,False,False,{},0),
        ('Exploration Gleens',16,4,4,0,0,True,False,False,{},0),
        ('Exploration des Géants',17,18,12,0,0,True,False,False,{},0),
        ('Mine via T. F. Mars',35,1,4,0,16,True,False,False,{},0),
        ('Astéroïde via Éclipse',36,1,11,0,15,True,False,False,{},0),
        ('Mine via le Crépuscule',37,1,1,0,18,True,False,False,{},0),
        ('Bricolage',45,15,4,0,0,True,False,True,{},0),
        ('Mine bonus',0,1,4,0,0,True,False,False,{},0),
        ('Mine ordinaire',0,2,1,0,0,False,True,True,{'connaissance':2},0),
        ('Mine ordinaire',0,2,1,0,0,False,False,True,{},0),
        ('Mine ordinaire',0,2,8,0,0,True,True,True,{'connaissance':2},1),
        ('Mine ordinaire',0,2,8,0,0,True,True,False,{},0),
        ('Mine ordinaire',0,9,2,0,0,True,False,True,{'connaissance':3},0),
        ('Mine bonus',0,9,2,0,0,True,False,True,{'connaissance':3},0),
        ('Mine ordinaire',0,16,2,0,0,True,False,True,{'credits':2,'connaissance':1},0),
        ('Mine bonus',0,16,2,0,0,True,False,True,{'credits':2,'connaissance':1},0)):
    d,p=position(9 if ip else 4)
    d['board']['config']['lostFleet']=extension
    d['board']['roundNum']=2
    d['board']['roundBonus'][2]=3
    p.update(raceId=race,terraBoard=[2,4,5],gold=20,ore=10,qic=8,
             knowledge=4,power=[0,0,4,6],hasPassed=0,hasUsedPiAction=0,
             boosterId=booster,artifacts=[],activeTinkerTokenId=1,techs=[],fedTiles=[])
    p['research'][1]=3
    p['buildings']['9']=int(not ip)
    d['map']['0']['0']['planetType']=HOME[race]
    d['map']['1']['0']=case(1,terrain,4 if partage else None,ADVERSAIRE)
    d['map']['1']['0']['tileNum']=2
    if action:
        d['board']['usedActions'][action]=0
    if navire:
        next(v for v in d['board']['lostFleet']['ships'] if v['type']==navire)['playerIds']=[int(PID)]
    if groupe=='Mine bonus':
        d['gamestate']['name']='stateExtraMineBuild'
        d['board']['lostFleet'].update(extraMineFree=1,extraMineSteps=3,extraMineDist=0,extraMineUnlimited=False)
    e,=choix(d,groupe,(1,0),4)
    assert e['gains']==attendu and e['charge']==charge,(groupe,race,e['gains'],e['charge'])
    assert e['jetons_i']==e['jetons_iii']==0
    avant=deepcopy(d)
    nominal=appliquer(d,groupe,e,indice_paiement=0)
    assert nominal is not None,(groupe,race,'nominal')
    nominales_v160+=1
    j=nominal[0]['players'][PID]
    assert j['knowledge']==p['knowledge']-e['cout'][2]+attendu.get('connaissance',0)
    assert j['gold']==p['gold']-e['cout'][0]+attendu.get('credits',0)
    assert j['score']==p['score']+e['pv']
    for champ,valeur in (('gains',{**attendu,'credits':attendu.get('credits',0)+1}),
                         ('gains',{**attendu,'connaissance':attendu.get('connaissance',0)+1}),
                         ('gains',{**attendu,'qic':1}),('gains',{**attendu,'minerai':1}),
                         ('charge',charge+1),('jetons_i',1),('jetons_iii',1),('piste',3)):
        if appliquer(d,groupe,{**e,champ:valeur},indice_paiement=0) is not None:
            erreurs_v160.append((groupe,race,champ,valeur))
    assert d==avant
print('V160 :',nominales_v160,'mines nominales ;',len(erreurs_v160),'acceptations illicites :',erreurs_v160,flush=True)
assert not erreurs_v160, ('V160 effets bruts des mines',erreurs_v160)

# V162 — base p.13,20,24 ; extension p.13 : le comptoir n'accorde
# pas de technologie, de progression ou de ressources gratuites.
# Une construction d'institut ne peut omettre la construction elle-même.
def verifier_v162():
    erreurs=[]
    n=0
    for extension,groupe,race,depart,arrivee in (
            (False,'Amélioration',1,4,5),(True,'Amélioration',1,4,5),
            (True,'Comptoir via Rébellion',1,4,5),
            (True,'Amélioration',4,4,5),(True,'Amélioration',12,4,5),
            (False,'Institut',1,5,9),(True,'Institut',4,5,9),
            (True,'Institut',12,6,9)):
        d,p=position(depart)
        d['board']['config']['lostFleet']=extension
        d['board']['roundNum']=2
        d['board']['roundBonus'][2]=5 if arrivee==5 else 9
        d['board']['techs']=[1,2,3,6,7,8,4,5,9]
        p.update(raceId=race,gold=25,ore=10,knowledge=4,qic=3,power=[0,0,0,8],
                 techs=[{'techId':9,'isCovered':0,'isActionUsed':0}],
                 fedTiles=[],artifacts=[],hasPassed=0)
        if groupe=='Comptoir via Rébellion':
            d['board']['usedActions'][40]=0
            next(v for v in d['board']['lostFleet']['ships'] if v['type']==17)['playerIds']=[int(PID)]
        e,=choix(d,groupe,(0,0),arrivee)
        avant=deepcopy(d)
        suite=appliquer(d,groupe,e,indice_paiement=0)
        assert suite is not None,(groupe,race)
        assert suite[0]['map']['0']['0']['buildings'][0]['buildingId']==arrivee
        j=suite[0]['players'][PID]
        assert j['score']==p['score']+e['pv'] and j['research']==p['research']
        assert j['techs']==p['techs'] and d==avant
        n+=1
        mutations=[('construction omise',{'construction':None,'amelioration':None,'lieux':frozenset()}),
                   ('tech utilisee',{'tech_utilisee':9}),('transfert Gaia',{'vers_gaia':True})]
        if arrivee==5:
            mutations.extend([
                ('credit gratuit',{'gains':{'credits':1}}),
                ('minerai gratuit',{'gains':{'minerai':1}}),
                ('jeton I',{'jetons_i':1}),('jeton III',{'jetons_iii':1}),
                ('charge gratuite',{'charge':1}),
                ('technologie gratuite',{'tech':1}),
                ('recherche gratuite',{'piste':6}),
                ('tuile Alliance parasite',{'tuile':4})])
        for nom,modif in mutations:
            if appliquer(d,groupe,{**e,**modif},indice_paiement=0) is not None:
                erreurs.append((extension,groupe,race,nom))
            assert d==avant
    print('V162 :',n,'ameliorations nominales ;',len(erreurs),'acceptations illicites :',erreurs,flush=True)
    assert not erreurs,erreurs
verifier_v162()


# V163 — extension p.8 : Lantides selon le nombre de joueurs.
def verifier_v163_lantides():
    n=0
    for nb in (2,4):
        for partage,terrain,ip in ((False,1,True),(True,8,True),(False,4,True),(True,8,False)):
            d,p=position(9 if ip else 4)
            d['board']['config']['lostFleet']=True
            for ident in list(d['players']):
                if ident not in (PID,ADVERSAIRE):
                    del d['players'][ident]
            while len(d['players'])<nb:
                ident=str(max(map(int,d['players']))+1)
                d['players'][ident]=deepcopy(d['players'][ADVERSAIRE])
            p.update(raceId=2,gold=20,ore=10,qic=8,knowledge=4,power=[0,0,4,6],
                     hasPassed=0,techs=[],fedTiles=[],artifacts=[])
            p['research'][1]=3
            p['buildings']['9']=int(not ip)
            d['map']['1']['0']=case(1,terrain,4 if partage else None,ADVERSAIRE)
            attendu={'connaissance':2} if ip and (partage or (nb==2 and terrain==1)) else {}
            e,=choix(d,'Mine ordinaire',(1,0),4)
            assert e['gains']==attendu and e['charge']==0,(nb,partage,terrain,ip,e)
            avant=deepcopy(d)
            suite=appliquer(d,'Mine ordinaire',e,indice_paiement=0)
            assert suite is not None,(nb,partage,terrain,ip)
            assert suite[0]['players'][PID]['knowledge']==p['knowledge']+attendu.get('connaissance',0)
            assert appliquer(d,'Mine ordinaire',{**e,'charge':1},indice_paiement=0) is None
            assert appliquer(d,'Mine ordinaire',{**e,'gains':{'connaissance':3}},indice_paiement=0) is None
            assert d==avant
            n+=1
    print('V163 Lantides :',n,'mines nominales et 16 refus attendus',flush=True)
verifier_v163_lantides()

# V163 — base p.13/24, clarification du concepteur (BGG 36697000) :
# une amélioration reste possible si aucune technologie n'est disponible,
# contrairement à une action dont le seul objet est l'acquisition.
def verifier_v163_technologies_epuisees():
    erreurs=[]
    n=0
    for extension,race,depart,arrivee,groupe in (
            (False,11,5,6,'Laboratoire'),(False,1,6,7,'Académie'),
            (False,1,6,8,'Académie'),(True,11,5,6,'Laboratoire'),
            (True,12,5,7,'Académie'),(True,12,5,8,'Académie'),
            (True,18,5,9,'Institut'),(True,1,5,6,'Laboratoire via Crépuscule')):
        d,p=position(depart)
        d['board']['config']['lostFleet']=extension
        d['board']['roundNum']=2
        d['board']['roundBonus'][2]=9
        d['board']['techs']=[1,2,3,6,7,8,4,5,9]
        d['board']['advTechs']=[0]*len(d['board']['advTechs'])
        p.update(raceId=race,gold=25,ore=12,qic=8,knowledge=8,power=[0,0,6,0],
                 hasPassed=0,techs=[{'techId':i,'isCovered':0,'isActionUsed':0} for i in range(1,10)],
                 fedTiles=[],artifacts=[])
        for v in d['board']['lostFleet']['ships']:
            v['playerIds']=[]
            v['availTech']=0
        if groupe=='Laboratoire via Crépuscule':
            d['board']['usedActions'][39]=0
            next(v for v in d['board']['lostFleet']['ships'] if v['type']==18)['playerIds']=[int(PID)]
        avant=deepcopy(d)
        offres=choix(d,groupe,(0,0),arrivee)
        if len(offres)!=1:
            erreurs.append((groupe,race,arrivee,'offre absente ou multiple',len(offres)))
            continue
        e=offres[0]
        if e['tech'] or e['cover'] or e['piste']:
            erreurs.append((groupe,race,arrivee,'acquisition parasite'))
            continue
        suite=appliquer(d,groupe,e,indice_paiement=0)
        if suite is None:
            erreurs.append((groupe,race,arrivee,'rejeu refuse'))
            continue
        j=suite[0]['players'][PID]
        assert j['research']==p['research'] and j['techs']==p['techs']
        assert suite[0]['map']['0']['0']['buildings'][0]['buildingId']==arrivee
        assert j['score']==p['score']+e['pv']
        for champ,valeur in (('gains',{'credits':99}),('jetons_i',1),('charge',1),
                             ('pv',e['pv']+100),('piste',1),('tech',1)):
            if appliquer(d,groupe,{**e,champ:valeur},indice_paiement=0) is not None:
                erreurs.append((groupe,race,arrivee,champ))
        assert d==avant
        n+=1
    print('V163 technologies :',n,'ameliorations nominales ;',len(erreurs),'ecarts :',erreurs,flush=True)
    assert not erreurs,erreurs
verifier_v163_technologies_epuisees()
