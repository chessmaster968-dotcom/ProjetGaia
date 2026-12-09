"""Rejeu des effets individuels des artefacts du Crépuscule."""
from copy import deepcopy
import json
from pathlib import Path

from analyse import analyze
from objectifs import compteurs
from report import prochaine_manche, ZERO
from sequences import appliquer

SOURCE = json.loads(Path(__file__).with_name('coup61.json').read_text())
PID = str(SOURCE['gamestate']['active_player'])
AUTRE = next(k for k in SOURCE['players'] if k != PID)


def position(artefact):
    d = deepcopy(SOURCE)
    d['gamestate']['name'] = 'statePlayerTurn'
    d['board']['config']['lostFleet'] = True
    d['board']['roundNum'] = 1
    d['board']['roundBonus'][1] = 1  # Indépendant de la construction d'une mine.
    d['map'] = {str(q): {'0': {'q':q,'r':0,'planetType':typ,'tileNum':secteur,
                             'buildings':[{'playerId':int(PID),'buildingId':4,'isPartOfFed':0}]}}
                for q,typ,secteur in ((0,1,1),(1,3,200),(2,8,201),(3,3,200))}
    p = d['players'][PID]
    p.update(raceId=1, power=[0,1,2,3], gold=0, ore=0, knowledge=0, qic=0,
             research=[0,2,3,4,5,0,1], fedTiles=[{'fedTokenId':4,'isGreen':0}],
             artifacts=[], techs=[], hasPassed=0, boosterId=0)
    d['income'] = {PID:[0,0,0,0,[],[],[],0]}
    twilight(d).update(playerIds=[int(PID)],availArtifacts=[artefact])
    return d,p


def twilight(d):
    return next(s for s in d['board']['lostFleet']['ships'] if s['type']==18)


def options(d, art):
    effets = {}
    analyze(d,effets,ignorer_alliances=True)
    return [e for (g,_),e in effets.items() if g=='Artefact' and e['artefact']==art]


# Delta indépendant : PV, crédits, minerais, connaissances, QIC.
ATTENDUS = {1:(7,0,0,0,0),2:(7,0,0,0,0),3:(15,0,0,0,0),4:(3,0,0,0,0),
            5:(9,0,0,0,0),6:(6,0,0,0,0),7:(6,0,0,0,0),8:(0,0,0,3,1),
            9:(0,3,3,0,0),10:(0,5,2,0,0),11:(7,0,2,0,0),
            12:(0,0,0,0,0),13:(0,0,0,0,0)}
for art, delta in ATTENDUS.items():
    d,p = position(art)
    avant = deepcopy(d)
    e, = options(d,art)
    assert e['cout']==(0,0,0,0,0,6,0)
    suite, _ = appliquer(d,'Artefact',e,indice_paiement=0)
    j = suite['players'][PID]
    assert tuple(j[k]-p[k] for k in ('score','gold','ore','knowledge','qic')) == delta, (art, e)
    assert j['power']==[0,0,0,0] and j['artifacts']==[art]
    assert twilight(suite)['availArtifacts']==[] and d==avant and suite['map']==d['map']
    assert j['buildings']==p['buildings'] and j['fedTiles']==p['fedTiles']
    # Un artefact de mine ne prend pas de pièce et ne donne pas de secteur.
    final, mesures = compteurs(suite,PID)
    assert mesures['mines']==4+int(art in (1,2))
    assert mesures['types']==3+int(art in (1,2))
    assert mesures['secteurs']==1 and mesures['secteurs lointains']==2
    assert final[7]==int(art==1)
    if art in (12,13):
        for n in (1,2):
            suite = prochaine_manche(suite,PID,0,ZERO)
            futur = suite['players'][PID]
            assert futur['power']==([0,0,0,2*n] if art==12 else [0]*4)
            assert (futur['ore'],futur['knowledge'])==((0,0) if art==12 else (n,n))
    for phase in ('stateChargePwr','stateGainTech','stateExtraMineBuild','statePlaceLost','stateIncome','stateConvert'):
        hors_tour=deepcopy(d)
        hors_tour['gamestate']['name']=phase
        avant_hors_tour=deepcopy(hors_tour)
        assert appliquer(hors_tour,'Artefact',e) is None,(art,phase)
        assert hors_tour==avant_hors_tour
    sans_extension = deepcopy(d)
    sans_extension['board']['config']['lostFleet'] = False
    assert not options(sans_extension,art)
    avant_sans_extension = deepcopy(sans_extension)
    assert appliquer(sans_extension,'Artefact',e) is None, (art,'extension désactivée')
    assert sans_extension == avant_sans_extension
    for motif in ('navette','stock','acquis','jetons'):
        bloque = deepcopy(d)
        if motif=='navette':
            twilight(bloque)['playerIds']=[int(AUTRE)]
        elif motif=='stock':
            twilight(bloque)['availArtifacts']=[0]
        elif motif=='acquis':
            bloque['players'][PID]['artifacts']=[art]
        else:
            bloque['players'][PID]['power']=[0,1,2,2]
        assert not options(bloque,art), (art,motif)
        assert appliquer(bloque,'Artefact',e) is None, (art,motif)
print('13 artefacts : effet, six jetons, stock, accès individuel, acquisition unique.')

# Les deux mines virtuelles comptent pour les bonus de manche, sans ancrage.
for art in (1,2):
    for tuile, bonus in ((3,2),(11,0),(12,3)):
        d,p = position(art)
        d['board']['roundBonus'][1] = tuile
        e, = options(d,art)
        assert e['bonus_manche']==bonus
        suite, _ = appliquer(d,'Artefact',e,indice_paiement=0)
        assert suite['players'][PID]['score']-p['score']==7+bonus
        assert suite['map']==d['map']

# Le Gleens remplace le QIC par un minerai avant son académie concernée.
d,p = position(8)
p['raceId'] = 4
p['buildings']['8'] = 1
e, = options(d,8)
j = appliquer(d,'Artefact',e,indice_paiement=0)[0]['players'][PID]
assert (j['ore'],j['knowledge'],j['qic']) == (1,3,0)

# L'artefact 11 exige une tuile Alliance ; une technologie ou une mine bonus
# est rejouée si la tuile choisie le prévoit, sans donner une seconde tuile.
d,p = position(11)
p['fedTiles'] = []
assert not options(d,11)
p['fedTiles'] = [{'fedTokenId':11,'isGreen':0}]
e = next(e for e in options(d,11) if e['tech']==1)
suite, _ = appliquer(d,'Artefact',e,indice_paiement=0)
j = suite['players'][PID]
assert j['fedTiles']==p['fedTiles'] and j['artifacts']==[11]
assert any(t['techId']==1 for t in j['techs'])
for tuile, cible in ((12,20),(13,4)):
    d,p = position(11)
    p['fedTiles'] = [{'fedTokenId':tuile,'isGreen':0}]
    p['research'][2] = 2
    p['buildings']['4'] = 3
    d['map'][str(cible)] = {'0': {'q':cible,'r':0,'planetType':1 if tuile==12 else 4,
                                  'tileNum':1,'buildings':[]}}
    e, = options(d,11)
    suite, _ = appliquer(d,'Artefact',e,indice_paiement=0)
    j = suite['players'][PID]
    assert suite['map'][str(cible)]['0']['buildings'][0]['buildingId']==4
    assert (j['ore'],j['gold'],j['artifacts'],j['fedTiles']) == (0,0,[11],p['fedTiles'])
print('Mines virtuelles, conversion Gleens, et trois effets spéciaux de réactivation vérifiés.')

# V132 — extension p.15, appendice VII et base p.24, appendice VI :
# les artefacts 1/2 déclenchent une mine mais ni terraformation, ni Gaia,
# ni colonisation d'un secteur. Une technologie recouverte est inactive.
for art in (1,2):
    for tuile,bonus in ((1,0),(3,2),(7,0),(11,0),(12,3)):
        for couverte in (0,1):
            d,p=position(art)
            d['board']['roundBonus'][1]=tuile
            p['techs']=[{'techId':i,'isCovered':couverte,'isActionUsed':0}
                        for i in (4,23,34)]
            avant=deepcopy(d)
            e,=options(d,art)
            attendu=7+bonus+3*(not couverte)
            assert e['pv']==attendu and e['bonus_manche']==bonus, (art,tuile,couverte,e['detail_pv'])
            assert e['detail_pv'].get('Technologie 23',0)==3*(not couverte)
            assert not e['detail_pv'].get('Technologie 4',0)
            assert not e['detail_pv'].get('Technologie 34',0)
            resultat=appliquer(d,'Artefact',e,indice_paiement=0)
            assert resultat is not None
            suite,_=resultat
            assert suite['players'][PID]['score']-p['score']==attendu
            assert suite['map']==d['map'] and suite['players'][PID]['buildings']==p['buildings']
            assert d==avant
print('V132 : 20 acquisitions virtuelles, primes de manche, technologies actives/recouvertes et immutabilite.',flush=True)

# V133 — une offre d'artefact de mine doit elle aussi suivre la technologie
# réellement active et la tuile de la manche courante.
for art in (1,2):
    d,p=position(art)
    d['board']['roundBonus'][1]=3
    d['board']['roundBonus'][2]=1
    p['techs']=[{'techId':23,'isCovered':0,'isActionUsed':0}]
    e,=options(d,art)
    assert e['pv']==12
    for motif in ('manche','recouvrement','deux'):
        courant=deepcopy(d)
        if motif in ('manche','deux'):
            courant['board']['roundNum']=2
        if motif in ('recouvrement','deux'):
            courant['players'][PID]['techs'][0]['isCovered']=1
        fraiche,=options(courant,art)
        attendu=7+2*int(motif=='recouvrement')+3*int(motif=='manche')
        assert fraiche['pv']==attendu
        avant=deepcopy(courant)
        assert appliquer(courant,'Artefact',fraiche,indice_paiement=0) is not None
        assert appliquer(courant,'Artefact',e,indice_paiement=0) is None
        assert courant==avant
print('V133 : six offres d artefacts perimees refusees, six offres actualisees legales.',flush=True)


# V146 — extension p.9/15-16 : effets actuels, coût de six jetons et
# absence d'effets parasites pour les onze autres artefacts.
refus=[]
for art in range(3,14):
    d,p=position(art)
    e,=options(d,art)
    avant=deepcopy(d)
    assert appliquer(d,'Artefact',e,indice_paiement=0) is not None
    variantes={
        'pv':{**e,'pv':e['pv']+1},
        'gains':{**e,'gains':{**e['gains'],'credits':e['gains'].get('credits',0)+1}},
        'cout':{**e,'cout':(0,0,0,0,0,5,0)},
        'charge':{**e,'charge':e['charge']+1},
        'jetons_i':{**e,'jetons_i':e['jetons_i']+1},
        'jetons_iii':{**e,'jetons_iii':e['jetons_iii']+1},
        'detail':{**e,'detail_pv':{**e['detail_pv'],'Action':e['pv']+1}},
    }
    for motif,faux in variantes.items():
        if appliquer(d,'Artefact',faux,indice_paiement=0) is not None:
            refus.append((art,motif))
        assert d==avant
print('V146 : 11 transitions nominales ; acceptations illicites :',refus,flush=True)
assert not refus,refus


# V169 : base p.13/20, extension p.9/13/15.
# L'artefact 8 donne un QIC, ou un minerai aux Gleens avant l'académie.
for race,stock,attendu in ((1,1,(0,3,1)),(4,1,(1,3,0)),(4,0,(0,3,1))):
    d,p=position(8)
    p.update(raceId=race)
    p['buildings']['8']=stock
    avant=deepcopy(d)
    e,=options(d,8)
    suite,_=appliquer(d,'Artefact',e,indice_paiement=0)
    j=suite['players'][PID]
    assert tuple(j[k]-p[k] for k in ('ore','knowledge','qic'))==attendu
    assert j['artifacts']==[8] and d==avant
    if race==4:
        courant=deepcopy(d)
        courant['players'][PID]['buildings']['8']=1-stock
        avant_courant=deepcopy(courant)
        assert appliquer(courant,'Artefact',e,indice_paiement=0) is None
        fraiche,=options(courant,8)
        assert appliquer(courant,'Artefact',fraiche,indice_paiement=0) is not None
        assert courant==avant_courant

# Réactiver l'Alliance technologie par l'artefact 11 : conserver les deux
# choix distincts de recouvrement, y compris le sommet avec deux alliances.
d,p=position(11)
p.update(research=[0,4,0,0,0,0,0],
         techs=[dict(techId=t,isCovered=0,isActionUsed=0) for t in (9,10)],
         fedTiles=[dict(fedTokenId=t,isGreen=v) for t,v in ((11,0),(3,1),(4,1))])
d['board']['advTechs']=[13,0,0,0,0,0,0]
d['board']['bonusFedToken']=6
for k,j in d['players'].items():
    if k!=PID:
        j['research'][1]=0
avant=deepcopy(d)
offres=[e for e in options(d,11) if e['tech']==13]
assert {(e['cover'],e['piste']) for e in offres} >= {(9,0),(10,0),(9,1),(10,1)}
for cover in (9,10):
    for piste in (0,1):
        e=next(e for e in offres if e['cover']==cover and e['piste']==piste)
        suite,_=appliquer(d,'Artefact',e,indice_paiement=0)
        j=suite['players'][PID]
        assert j['artifacts']==[11] and twilight(suite)['availArtifacts']==[]
        assert j['power']==[0,0,0,0]
        assert j['research'][1]==4+piste
        assert [t['isGreen'] for t in j['fedTiles'][:3]]==[0,0,1-piste]
        assert len(j['fedTiles'])==3+piste
        assert next(t for t in j['techs'] if t['techId']==cover)['isCovered']
        assert not next(t for t in j['techs'] if t['techId']==19-cover)['isCovered']
        assert any(t['techId']==13 and t['coveredTechId']==cover for t in j['techs'])
        assert suite['board']['advTechs'][0]==0 and d==avant
        for motif in ('tuile prise','recouverte','jetons'):
            courant=deepcopy(d)
            joueur=courant['players'][PID]
            if motif=='tuile prise':
                courant['board']['advTechs'][0]=0
            elif motif=='recouverte':
                next(t for t in joueur['techs'] if t['techId']==cover)['isCovered']=1
            else:
                joueur['fedTiles'][2]['isGreen']=0
                if piste==0:
                    joueur['fedTiles'][1]['isGreen']=0
            original=deepcopy(courant)
            assert appliquer(courant,'Artefact',e,indice_paiement=0) is None,(cover,piste,motif)
            assert courant==original
print('V169 : 3 gains artefact 8, 2 offres périmées, 4 acquisitions avancées distinctes, 12 refus et immutabilité.')
