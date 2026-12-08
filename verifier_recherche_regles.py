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


# V142 : base p.15/20/22/24, extension p.14 : paiement et récompenses
# des progressions ordinaires et de l'Éclipse, avec conversion Gleens.
erreurs_v142=[]
nominales_v142=0
paliers_v142=((1,1),(1,4),(1,5),(2,1),(2,3),(2,5),
              (3,1),(3,3),(3,5),(4,2),(4,5),(5,5),(6,3),(6,5))
for groupe in ('Recherche','Recherche via Éclipse'):
    for piste,niveau in paliers_v142:
        d,p=position()
        d['board']['roundBonus'][2]=3
        p.update(knowledge=8,power=[0,0,0,6],fedTiles=[{'fedTokenId':4,'isGreen':1}])
        if groupe=='Recherche via Éclipse':
            d['board']['config']['lostFleet']=True
            d['board']['usedActions'][41]=0
            next(s for s in d['board']['lostFleet']['ships'] if s['type']==15)['playerIds']=[int(PID)]
        p['research'][piste]=niveau-1
        e,=choix(d,piste,groupe)
        avant=deepcopy(d)
        suite=appliquer(d,groupe,e,indice_paiement=0)
        assert suite is not None and suite[0]['players'][PID]['research'][piste]==niveau,(groupe,piste,niveau)
        nominales_v142+=1
        variantes=[('gains',{**e['gains'],'credits':e['gains'].get('credits',0)+1}),
                   ('jetons_i',e['jetons_i']+1),('jetons_iii',e['jetons_iii']+1),
                   ('charge',e['charge']+1),('pv',e['pv']+100),
                   ('bonus_manche',e['bonus_manche']+1),
                   ('detail_pv',{**e['detail_pv'],'Falsification':100}),
                   ('tuile',5 if e['tuile']!=5 else 4),('piste',0)]
        if groupe=='Recherche via Éclipse':
            variantes.append(('cout',(0,0,0,0,0,0,0)))
        for champ,valeur in variantes:
            if appliquer(d,groupe,{**e,champ:valeur},indice_paiement=0) is not None:
                erreurs_v142.append((groupe,piste,niveau,champ))
        assert d==avant
    for academie in (0,1):
        for piste in (2,3):
            d,p=position()
            p.update(raceId=4,knowledge=8,power=[0,0,0,6])
            p['buildings']['8']=academie
            if groupe=='Recherche via Éclipse':
                d['board']['config']['lostFleet']=True
                d['board']['usedActions'][41]=0
                next(s for s in d['board']['lostFleet']['ships'] if s['type']==15)['playerIds']=[int(PID)]
            e,=choix(d,piste,groupe)
            assert e['gains']==({'minerai':1} if academie else {'qic':1})
            avant=deepcopy(d)
            suite=appliquer(d,groupe,e,indice_paiement=0)
            assert suite is not None,(groupe,piste,academie)
            nominales_v142+=1
            if appliquer(d,groupe,{**e,'gains':{'qic' if academie else 'minerai':1}},indice_paiement=0) is not None:
                erreurs_v142.append((groupe,piste,'Gleens',academie))
            assert d==avant
assert not erreurs_v142, ('V142 progressions perimees/falsifiees',len(erreurs_v142),erreurs_v142)
print(f'V142 : {nominales_v142} progressions nominales, 274 refus attendus, immutabilite.',flush=True)


# V159 : Navigation 5 (base p.22,24) ; mine bonus (extension p.15).
# Les gains de la pose sont ceux d'une colonisation, pas d'une autre action.
def verifier_v159():
    erreurs=[]
    n=0
    for extension,race,prime,tech,attendu in (
            (False,1,3,23,5),(True,1,12,23,6),(True,9,3,23,5),
            (True,16,11,23,6),(True,16,3,0,2)):
        d,p=position()
        d['board']['config']['lostFleet']=extension
        d['board']['roundBonus']=list(d['board']['roundBonus'])
        d['board']['roundBonus'][2]=prime
        p.update(raceId=race,qic=4,knowledge=4)
        p['research'][2]=5
        p['buildings']['9']=0
        p['techs']=[{'techId':tech,'isCovered':0,'isActionUsed':0}] if tech else []
        d['map']['3']['0']['tileNum']=2
        d['gamestate'].update(name='statePlaceLost',args=[])
        offres={}
        analyze(d,offres,ignorer_alliances=True)
        e,= [e for (g,l),e in offres.items() if g=='Planète perdue' and e['construction'][0]==(3,0)]
        avant=deepcopy(d)
        assert e['pv']==attendu,(race,prime,e['detail_pv'])
        gains={9:{'connaissance':3},16:{'credits':2,'connaissance':1}}.get(race,{})
        assert e['gains']==gains,(race,e['gains'])
        fin=appliquer(d,'Planète perdue',e,indice_paiement=0)
        assert fin is not None and fin[0]['map']['3']['0']['planetType']==10
        assert fin[0]['players'][PID]['score']==p['score']+attendu
        assert fin[0]['players'][PID]['buildings']['4']==p['buildings']['4']
        n+=1
        for champ,val in [('pv',attendu+1),('detail_pv',{'Action':attendu}),('bonus_manche',99),
                           ('gains',{**gains,'minerai':2}),('charge',1),('jetons_i',1),
                           ('jetons_iii',1),('piste',3)]:
            copie=deepcopy(e); copie[champ]=val
            if appliquer(d,'Planète perdue',copie,indice_paiement=0) is not None:
                erreurs.append((race,prime,champ))
            assert d==avant
    for steps,unlimited in ((2,False),(0,True),(3,False)):
        d,p=position()
        d['board']['config']['lostFleet']=True
        d['board']['lostFleet'].update(extraMineFree=1,extraMineSteps=steps,
                                      extraMineDist=0,extraMineUnlimited=unlimited)
        d['gamestate'].update(name='stateExtraMineBuild',args=[])
        offres={}
        analyze(d,offres,ignorer_alliances=True)
        e,=[e for (g,l),e in offres.items() if g=='Mine bonus' and l.startswith('Renoncer')]
        avant=deepcopy(d)
        fin=appliquer(d,'Mine bonus',e,indice_paiement=0)
        assert fin is not None and fin[0]['map']==d['map'] and fin[0]['players'][PID]['score']==p['score']
        assert fin[0]['gamestate']['name']=='stateConvert'
        assert 'extraMineFree' not in fin[0]['board']['lostFleet']
        n+=1
        for champ,val in [('pv',1),('detail_pv',{'Action':1}),('bonus_manche',1),
                           ('gains',{'credits':1}),('charge',1),('jetons_i',1),
                           ('jetons_iii',1),('piste',3)]:
            copie=deepcopy(e); copie[champ]=val
            if appliquer(d,'Mine bonus',copie,indice_paiement=0) is not None:
                erreurs.append(('renoncer',steps,champ))
            assert d==avant
    print('V159 :',n,'transitions nominales ;',len(erreurs),'acceptations illicites :',erreurs,flush=True)
    assert not erreurs,erreurs

verifier_v159()


# V163 — base p.13/15/23, extension p.13 : comparer deux identités
# réellement retournées (ordre de paiement historique du moteur).
# Cet oracle borné ne justifie aucune suppression de variante.
def verifier_v163_retournements():
    def offres(d):
        o={}
        analyze(d,o,ignorer_alliances=True)
        return o

    def normaliser(d):
        d=deepcopy(d)
        j=d['players'][PID]
        tuiles=j.pop('fedTiles')
        j['fedTiles']=(sorted(t['fedTokenId'] for t in tuiles),
                       sum(bool(t['isGreen']) for t in tuiles))
        return d

    n=0
    for extension in (False,True):
        d,p=position()
        d['board']['config']['lostFleet']=extension
        p.update(knowledge=12,qic=8,gold=10,ore=6,boosterId=0,
                 fedTiles=[{'fedTokenId':5,'isGreen':1},
                           {'fedTokenId':6,'isGreen':1},
                           {'fedTokenId':1,'isGreen':0}])
        p['research'][3]=4
        p['research'][6]=4
        groupe='Alliance via Crépuscule' if extension else 'Alliance via QIC'
        d['board']['usedActions'][30 if extension else 7]=0
        if extension:
            next(s for s in d['board']['lostFleet']['ships'] if s['type']==18)['playerIds']=[int(PID)]
        inverse=deepcopy(d)
        inverse['players'][PID]['fedTiles'][:2]=list(reversed(p['fedTiles'][:2]))
        avant=deepcopy(d); avant_inverse=deepcopy(inverse)
        e,=choix(d,3)
        f,=choix(inverse,3)
        assert e==f
        a=appliquer(d,'Recherche',e,indice_paiement=0)[0]
        b=appliquer(inverse,'Recherche',f,indice_paiement=0)[0]
        assert [t['fedTokenId'] for t in a['players'][PID]['fedTiles'] if t['isGreen']]==[6]
        assert [t['fedTokenId'] for t in b['players'][PID]['fedTiles'] if t['isGreen']]==[5]
        assert normaliser(a)==normaliser(b)
        oa,ob=offres(a),offres(b)
        assert oa==ob,('offres apres paiement',extension,oa.keys()^ob.keys())
        reactivations=[cle for cle in oa if cle[0]==groupe]
        assert {oa[cle]['tuile'] for cle in reactivations}=={1,5,6}
        suites=reactivations+[cle for cle in oa if cle[0]=='Recherche' and oa[cle]['piste']==6]
        assert len(suites)==4
        for cle in suites:
            g,_=cle
            sa=appliquer(a,g,oa[cle],indice_paiement=0)
            sb=appliquer(b,g,ob[cle],indice_paiement=0)
            assert sa is not None and sb is not None,cle
            assert normaliser(sa[0])==normaliser(sb[0]),cle
            assert sa[1]==sb[1]
            n+=1
        assert d==avant and inverse==avant_inverse
    print('V163 retournements :',n,'suites appariées, identités distinctes préservées',flush=True)
verifier_v163_retournements()


# V165 : base p.15-16 et extension p.14. Une progression payée ne
# confère pas d'artefact, même si le joueur dispose d'un accès au Crépuscule.
def verifier_v165():
    erreurs=[]
    n=0
    for groupe in ('Recherche','Recherche via Éclipse'):
        for piste,niveau in ((1,1),(2,3),(3,5),(4,2),(5,5),(6,3)):
            d,p=position()
            d['board']['config']['lostFleet']=True
            p.update(knowledge=8,power=[0,0,0,6],qic=8,
                     fedTiles=[{'fedTokenId':4,'isGreen':1}])
            d['board']['usedActions'][41]=0
            for type_vaisseau in (15,18):
                navire=next(s for s in d['board']['lostFleet']['ships'] if s['type']==type_vaisseau)
                navire['playerIds']=[int(PID)]
                if type_vaisseau==18:
                    navire['availArtifacts']=[12,13]
            p['research'][piste]=niveau-1
            e,=choix(d,piste,groupe)
            avant=deepcopy(d)
            fin=appliquer(d,groupe,e,indice_paiement=0)
            assert fin is not None and fin[0]['players'][PID]['research'][piste]==niveau
            assert fin[0]['players'][PID]['artifacts']==[]
            n+=1
            for champ,val in [('artefact',12),('artefact',13),('vaisseau',18),
                              ('booster_suivant',3),('amelioration',True),
                              ('cible',(3,0)),('lieux',((3,0),)),
                              ('satellites',((3,0),)),('cohabitation',True)]:
                copie=deepcopy(e)
                copie[champ]=val
                suite=appliquer(d,groupe,copie,indice_paiement=0)
                if suite is not None:
                    erreurs.append((groupe,piste,niveau,champ,val))
                    if champ=='artefact':
                        assert val in suite[0]['players'][PID]['artifacts']
                assert d==avant
    print('V165 :',n,'progressions nominales ;',len(erreurs),'acceptations illicites :',erreurs,flush=True)
    assert not erreurs,erreurs

verifier_v165()
