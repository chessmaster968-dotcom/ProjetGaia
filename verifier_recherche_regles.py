"""Recherche : barèmes indépendants, génération et rejeu (livret de base p. 15, 22)."""
from copy import deepcopy
import json
from pathlib import Path

from analyse import analyze
from bga import lire_phase
from report import prochaine_manche, ZERO
from sequences import appliquer

SOURCE = json.loads(Path(__file__).with_name('coup61.json').read_text())
PID = str(SOURCE['gamestate']['active_player'])
AUTRE = next(x for x in SOURCE['players'] if x != PID)


def case(q, type_planete, batiment=0):
    return {'q': q, 'r': 0, 'planetType': type_planete, 'tileNum': 1,
            'buildings': ([{'buildingId': batiment, 'playerId': int(PID), 'isPartOfFed': 0}]
                          if batiment else [])}


def position():
    d = deepcopy(SOURCE)
    d['gamestate']['name'] = 'statePlayerTurn'
    d['board']['config']['lostFleet'] = False
    d['board'].update(roundNum=2, bonusFedToken=4)
    d['map'] = {str(q): {'0': case(q, t, b)} for q,t,b in
                ((0,1,4),(1,8,4),(2,8,2),(3,0,0))}
    for x in d['players'].values():
        x['research'] = [0]*7
    p = d['players'][PID]
    p.update(raceId=1, power=[0,0,6,0], ore=0, gold=0, knowledge=4, qic=0,
             numAvailGaiaformers=0, fedTiles=[], techs=[], artifacts=[],
             boosterId=0, hasPassed=0)
    return d, p


def choix(d, piste, groupe='Recherche'):
    effets = {}
    analyze(d, effets, ignorer_alliances=True)
    return [e for (g,_),e in effets.items() if g==groupe and e['piste']==piste]


# Chaque palier est testé séparément. P. 22 : ordre minerai, crédits, connaissance, QIC.
ATTENDUS = (
    ((2,0,0,0),(0,0,0,0),(0,0,0,0),(2,0,0,0),(2,0,0,0)),
    ((0,0,0,1),(0,0,0,0),(0,0,0,1),(0,0,0,0),(0,0,0,0)),
    ((0,0,0,1),(0,0,0,1),(0,0,0,2),(0,0,0,2),(0,0,0,4)),
    ((0,0,0,0),)*5,
    ((0,0,0,0),)*4+((3,6,0,0),),
    ((0,0,0,0),)*4+((0,0,9,0),),
)
for piste, gains in enumerate(ATTENDUS,1):
    for niveau, attendu in enumerate(gains,1):
        d,p = position()
        p['research'][piste] = niveau-1
        if niveau==5:
            p['fedTiles'] = [{'fedTokenId':1,'isGreen':0},{'fedTokenId':6,'isGreen':1},
                             {'fedTokenId':5,'isGreen':1}]
        options = [e for e in choix(d,piste) if not e['incomplet'] or (piste,niveau)==(2,5)]
        assert options, (piste,niveau)
        e = options[0]
        avant = deepcopy(d)
        assert e['cout'] == (0,0,4,0,0,0,0)
        apres, _ = appliquer(d,'Recherche',e,indice_paiement=0)
        j = apres['players'][PID]
        assert [j['research'][i]-p['research'][i] for i in range(7)] == [int(i==piste) for i in range(7)]
        assert tuple(j[k] for k in ('ore','gold','knowledge','qic')) == attendu, (piste,niveau,j)
        charge = 3 if niveau==3 else 6 if (piste,niveau)==(5,5) else 0
        assert j['power'] == ([0,0,3,3] if charge==3 else [0,0,0,6] if charge==6 else
                              [0,3,6,0] if (piste,niveau)==(4,2) else [0,0,6,0]), (piste,niveau,j["power"])
        assert j['numAvailGaiaformers']==int(piste==4 and niveau in (1,3,4))
        if (piste,niveau)==(4,5):
            assert j['score']-p['score']==5   # Une mine Gaïa, pas le gaiaformeur.
        if (piste,niveau)==(2,5):
            assert apres['map']['3']['0']['planetType']==10
            assert apres['map']['3']['0']['buildings'][0]['buildingId']==4
        if niveau==5:
            assert j['fedTiles'][:3]==[{'fedTokenId':1,'isGreen':0},{'fedTokenId':6,'isGreen':0},
                                      {'fedTokenId':5,'isGreen':1}]
            if piste==1:
                assert j['fedTiles'][3:]==[{'fedTokenId':4,'isGreen':1}]
            for obstacle in ('deja_au_sommet','adversaire','sans_tuile_verte'):
                invalide = deepcopy(d)
                if obstacle=='deja_au_sommet':
                    invalide['players'][PID]['research'][piste]=5
                if obstacle=='adversaire':
                    invalide['players'][AUTRE]['research'][piste]=5
                if obstacle=='sans_tuile_verte':
                    invalide['players'][PID]['fedTiles']=[{'fedTokenId':1,'isGreen':0}]
                assert not choix(invalide,piste)
                assert appliquer(invalide,'Recherche',e) is None
        assert d == avant

# Sur une piste sans bonus, le coût de 4 est exact ; 3 sans conversion ne suffisent pas.
d,p = position()
e, = choix(d,6)
p['power'] = [0]*4
p['knowledge'] = 3
assert not choix(d,6)
assert appliquer(d,'Recherche',e) is None
d['gamestate']['name'] = 'stateResearchAdv'
e, = choix(d,6,'Recherche offerte')
assert e['cout'] == (0,)*7
# La phase offerte est vérifiée ici en génération uniquement.
print('30 paliers : gains et charges immédiates, coût, gaiaformeurs et conditions de sommet.')


# Revenus du livret de base p. 22 et du plateau Économie recto/verso de l’extension.
STANDARD = [(0,0,0,0),(2,0,1,0),(2,1,2,0),(3,1,3,0),(4,2,4,0),(0,0,0,0)]
for variante, bareme in (
        (None, STANDARD),
        (0, STANDARD[:3]+[(2,1,3,0),(2,2,2,0),STANDARD[5]]),
        (1, STANDARD[:3]+[(3,1,0,1),(4,2,0,1),STANDARD[5]])):
    for piste in (5,6):
        for niveau in range(1,6):
            def revenu(n):
                if piste==6:
                    return [0,0,n if n<5 else 0,0,[],[],[],0]
                credits,ore,charge,pv = bareme[n]
                return [credits,ore,0,0,[charge] if charge else [],[],[],pv]

            d,p = position()
            d['board']['config']['lostFleet'] = variante is not None
            if variante is not None:
                d['board']['lostFleet']['economyResearch'] = variante
            p['research'][piste] = niveau-1
            p['fedTiles'] = [{'fedTokenId':4,'isGreen':1}]
            d['income'] = {PID:revenu(niveau-1)}
            e, = choix(d,piste)
            apres, _ = appliquer(d,'Recherche',e,indice_paiement=0)
            assert apres['income'][PID]==revenu(niveau), (variante,piste,niveau,apres['income'][PID])
            j = apres['players'][PID]
            # Assez de jetons en II pour distinguer chaque lot réellement perçu.
            j['power'] = [0,0,6,0]
            suivant = prochaine_manche(apres,PID,0,ZERO)['players'][PID]
            credits,ore,knowledge,_,lots,_,_,pv = revenu(niveau)
            charge = sum(lots)
            assert suivant['power']==[0,0,6-charge,charge]
            assert tuple(suivant[k]-j[k] for k in ('gold','ore','knowledge','score')) == (credits,ore,knowledge,pv)
print('Revenus Économie/Science : trois configurations, remplacement des lots et niveau 5 sans revenu.')


# L'état BGA de mise en place fait foi pour le bonus déjà perçu par les Géodens.
d,p = position()
p.update(raceId=9, ore=6)
p['research'][1]=1
d['gamestate'].update(name='stateSetupPlaceMine', id=812)
d['gamestates']={'812':{'name':'stateSetupPlaceMine'}}
d['map']={'0':{'0':case(0,3)}}
avant = deepcopy(d)
pos = lire_phase(d)
effets = {}
analyze(pos,effets,ignorer_alliances=True)
placements = [e for (g,_),e in effets.items() if g=='Placement initial']
assert placements and all(not e['gains'] for e in placements)
assert pos['players'][PID]['ore']==6 and pos['players'][PID]['research'][1]==1 and d==avant
print('Géodens : le bonus déjà présent dans le solde de mise en place BGA n’est pas recrédité.')

# R-132 : une navette personnelle sur l’Éclipse, coût mixte et règles du sommet.
d,p = position()
d['board']['config']['lostFleet'] = True
d['board']['usedActions'][41] = 0
eclipse = next(s for s in d['board']['lostFleet']['ships'] if s['type']==15)
eclipse['playerIds'] = [int(PID)]
p.update(knowledge=2,power=[0,0,0,3])
p['research'][3] = 2
groupe = 'Recherche via Éclipse'
e, = choix(d,3,groupe)
assert e['cout']==(0,0,2,0,3,0,0)
apres, _ = appliquer(d,groupe,e,indice_paiement=0)
j = apres['players'][PID]
assert (j['research'][3], j['knowledge'], j['qic'], j['power']) == (3,0,2,[0,0,3,0])
assert str(apres['board']['usedActions'][41])==PID
for obstacle in ('ressources','navette','place'):
    bloque = deepcopy(d)
    if obstacle=='ressources':
        bloque['players'][PID]['power']=[0,0,0,2]
    elif obstacle=='navette':
        next(s for s in bloque['board']['lostFleet']['ships'] if s['type']==15)['playerIds'] = [int(AUTRE)]
    else:
        bloque['board']['usedActions'][41]=int(AUTRE)
    assert not choix(bloque,3,groupe)
    assert appliquer(bloque,groupe,e) is None
p['research'][3] = 4
assert not choix(d,3,groupe)
p['fedTiles'] = [{'fedTokenId':4,'isGreen':1}]
e, = choix(d,3,groupe)
d['players'][AUTRE]['research'][3] = 5
assert not choix(d,3,groupe)
assert appliquer(d,groupe,e) is None
d['players'][AUTRE]['research'][3] = 4
j = appliquer(d,groupe,e,indice_paiement=0)[0]['players'][PID]
assert (j['research'][3],j['qic'],j['fedTiles'][0]['isGreen']) == (5,4,0)
print('Éclipse : coût mixte, accès, occupation et conditions du sommet.')

# V71 : le placement immédiat est unique et les offres périmées sont refusées.
# Livret de base p. 22 (Navigation 5), p. 11 (portée).
for extension in (False, True):
    d,p=position()
    d['board']['config']['lostFleet']=extension
    p['research'][2]=5
    p['buildings']['4']=0
    p['qic']=4
    d['gamestate'].update(name='statePlaceLost',args=[])
    d['map']['9']={'0':case(9,0)}
    effets={}
    analyze(d,effets,ignorer_alliances=True)
    poses={e['construction'][0]:e for (g,l),e in effets.items() if g=='Planète perdue'}
    proche,lointaine=poses[(3,0)],poses[(9,0)]
    assert proche['cout']==(0,)*7 and lointaine['cout'][3]>0
    avant=deepcopy(d)
    apres,_=appliquer(d,'Planète perdue',proche,indice_paiement=0)
    assert apres['map']['3']['0']['planetType']==10
    assert apres['players'][PID]['buildings']['4']==0
    assert apres['gamestate']['name']=='stateConvert','V71 placement non consommé'
    assert appliquer(apres,'Planète perdue',lointaine) is None
    for motif in ('phase','portee','niveau','occupant'):
        invalide=deepcopy(d)
        offre=deepcopy(lointaine)
        if motif=='phase':
            invalide['gamestate']['name']='statePlayerTurn'
        elif motif=='portee':
            offre['cout']=(0,)*7
        elif motif=='niveau':
            invalide['players'][PID]['research'][2]=4
        else:
            invalide['map']['9']['0']['buildings']=[{'playerId':int(AUTRE),'buildingId':1,'isPartOfFed':1}]
        copie=deepcopy(invalide)
        assert appliquer(invalide,'Planète perdue',offre) is None,motif
        assert invalide==copie
    assert d==avant
print('V71 : placement unique, phase, niveau 5, portée, occupation et immutabilité.')


# V72 : un choix de recherche offert importé doit être rejouable une seule fois.
# Base p.13 et 15 : avancement optionnel, un niveau, sans coût en connaissance.
for extension in (False,True):
    d,p=position()
    d['board']['config']['lostFleet']=extension
    p['knowledge']=0
    p['power']=[0]*4
    d['gamestate'].update(name='stateResearchAdv',args=[])
    avant=deepcopy(d)
    e,=choix(d,1,'Recherche offerte')
    autre,=choix(d,6,'Recherche offerte')
    resultat=appliquer(d,'Recherche offerte',e)
    assert resultat is not None,'V72 recherche offerte non rejouable'
    apres,chemin=resultat
    j=apres['players'][PID]
    assert j['research'][1]==1 and j['ore']==2 and j['knowledge']==0 and not chemin
    assert apres['gamestate']['name']=='stateConvert'
    assert appliquer(apres,'Recherche offerte',autre) is None
    normal=deepcopy(d)
    normal['gamestate']['name']='statePlayerTurn'
    assert appliquer(normal,'Recherche offerte',e) is None
    obsolete=deepcopy(d)
    obsolete['players'][PID]['research'][1]=1
    assert appliquer(obsolete,'Recherche offerte',e) is None
    effets={}
    analyze(d,effets,ignorer_alliances=True)
    renoncer,=[eff for (g,l),eff in effets.items() if g=='Recherche offerte' and l.startswith('Renoncer')]
    suite,_=appliquer(d,'Recherche offerte',renoncer)
    assert suite['gamestate']['name']=='stateConvert' and suite['players'][PID]==p
    assert appliquer(suite,'Recherche offerte',e) is None
    assert d==avant
print('V72 : recherche offerte gratuite, renoncement, phase, péremption, consommation unique.')
