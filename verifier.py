"""Régressions sur le coup témoin. Lancer python verifier.py."""
from pathlib import Path
import json
from analyse import analyze, distance

d = json.loads(Path(__file__).with_name('coup61.json').read_text())
r = analyze(d)
assert len(r['Laboratoire']) == 24
assert len(r['Recherche']) == 6
assert all(row[2] == 'direct' for row in r['Artefact'])
assert any(row[0].startswith('Glace (2, -1)') and row[2]=='direct' for row in r['Mine via le Crépuscule'])
assert all('Glace' not in row[0] and 'Gaia' not in row[0] for group in r if 'étape' in group for row in r[group])
assert all(not row[0].startswith('Gagner 2 minerais') for row in r['Puissance'])
d['board']['usedActions'][37] = int(d['gamestate']['active_player'])
assert 'Mine via le Crépuscule' not in analyze(d)
print('Contrôles du coup témoin réussis.')

from copy import deepcopy
from objectifs import technologies, synthese, bonus_manche, classement, EFFETS, gains_technologie

case=deepcopy(d)
pid=case['gamestate']['active_player']
p=case['players'][pid]
board=case['board']
advanced=board['advTechs'][6]

def choices():
    return [(cover,tracks) for tile,cover,tracks in technologies(case,pid)[0] if tile==advanced]

assert not choices()
p['techs']=[{'techId':1,'isCovered':0,'isActionUsed':0}]
p['fedTiles']=[{'isGreen':1}]
for ship in board['lostFleet']['ships'][1:3]:
    ship['playerIds'].append(int(pid))
assert choices()
p['research'][1]=4
assert 1 not in choices()[0][1]
p['fedTiles'].append({'isGreen':1})
assert 1 in choices()[0][1]
other=next(v for k,v in case['players'].items() if k!=pid)
other['research'][1]=5
assert 1 not in choices()[0][1]
board['lostFleet']['scoreBoard']=0
p['score']=24
assert not choices()
p['score']=25
assert choices()
p['techs'][0]['isCovered']=1
assert not choices()
p['techs'][0]['isCovered']=0
for token in p['fedTiles']: token['isGreen']=0
assert not choices()
p['fedTiles'][0]['isGreen']=1
assert any('recouvrir 1' in label for label,_,_ in analyze(case)['Laboratoire'])
board['advTechs'][6]=0
assert not choices()
assert bonus_manche(board,{'comptoir':1})==4
assert classement({'a':4,'b':4,'c':2})=={'a':15,'b':15,'c':6}
assert len(synthese(case)['manches'])==6
assert gains_technologie(33,'passage',{'astéroïdes':3})=={'PV':6}
assert gains_technologie(31,'acquisition',{'secteurs lointains':2})=={'PV':8}
print('Objectifs, technologies et conditions de la Flotte perdue vérifiés.')
from objectifs import prendre_avancee, compteurs
board['advTechs'][6]=advanced
result=prendre_avancee(case,pid,advanced,1,2,[0])
assert result['board']['advTechs'][6]==0 and board['advTechs'][6]==advanced
after=result['players'][pid]
assert after['techs'][0]['isCovered'] and not after['fedTiles'][0]['isGreen']
assert after['research'][2]==p['research'][2]+1
assert advanced not in [tile for tile,_,_ in technologies(result,pid)[0]]

# Le plateau de base et l’Éclipse ont deux cases distinctes de score par type.
case=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=case['gamestate']['active_player']
p=case['players'][pid]
board=case['board']
p.update(qic=2, power=[0,0,0,0], ore=0, knowledge=0)
board['usedActions'][6]=board['usedActions'][32]=0
assert not analyze(case).get('Action QIC')  # Seul le Crépuscule a été exploré.
eclipse=next(ship for ship in board['lostFleet']['ships'] if ship['type']==15)
eclipse['playerIds'].append(int(pid))
assert '+3 PV (3 pour l’action' in analyze(case)['Action QIC'][0][0]
p['artifacts']=[1]
p['techs']=[{'techId':35,'isCovered':0,'isActionUsed':0}]
assert '+8 PV (4 pour l’action, 4 de bonus)' in analyze(case)['Action QIC'][0][0]
board['usedActions'][32]=2
assert not analyze(case).get('Action QIC')
board['config']['lostFleet']=False
p.update(artifacts=[],techs=[])
assert '+4 PV (4 pour l’action' in analyze(case)['Action QIC'][0][0]
p['qic']=1
assert not analyze(case).get('Action QIC')
p.update(qic=2)
board['usedActions'][6]=2
assert not analyze(case).get('Action QIC')

# Chaque case de vaisseau disparaît lorsque son action partagée est consommée.
case=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=case['gamestate']['active_player']
p=case['players'][pid]
board=case['board']
p.update(gold=15,ore=10,knowledge=8,qic=6,power=[0,0,0,6],numAvailGaiaformers=1,
         fedTiles=[{'fedTokenId':4,'isGreen':0},{'fedTokenId':11,'isGreen':1}],
         techs=[{'techId':30,'coveredTechId':3,'isCovered':0,'isActionUsed':0}])
for ship in board['lostFleet']['ships']:
    ship['playerIds']=[int(pid)]
cases=[h for row in case['map'].values() for h in row.values()]
for typ in (9,11):
    cible=next(h for h in cases if not h['buildings'] and h['planetType'] and h['planetType']<9)
    cible['planetType']=typ
actions={30:'Alliance via Crépuscule',31:'Action QIC via T. F. Mars',32:'Action QIC',
         33:'Échange via Rébellion',34:'Technologie via Rébellion',35:'Mine via T. F. Mars',
         36:'Astéroïde via Éclipse',37:'Mine via le Crépuscule',38:'Projet Gaia via T. F. Mars',
         39:'Laboratoire via Crépuscule',40:'Comptoir via Rébellion',41:'Recherche via Éclipse'}
for index in actions:
    board['usedActions'][index]=0
options=analyze(case)
assert '7 pour l’action' in options[actions[30]][0][0]
assert options[actions[30]][0][1]=='3 QIC'
assert '3 pour l’action' in options[actions[31]][0][0]
assert all('2 puissance' in cost and 'jetons' not in cost for _,cost,_ in options[actions[38]])
for index,famille in actions.items():
    assert options.get(famille), (index,famille)
    board['usedActions'][index]=2
    assert not analyze(case).get(famille), (index,famille)
    board['usedActions'][index]=0
print('Les douze cases des vaisseaux et leur occupation sont vérifiées.')

case=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=case['gamestate']['active_player']
p=case['players'][pid]
ship=next(ship for ship in case['board']['lostFleet']['ships'] if ship['type']==18)
ship['availArtifacts']=list(range(1,14))
p.update(power=[0,6,0,0], research=[0,3,0,0,2,0,4],
         fedTiles=[{'fedTokenId':4,'isGreen':0}])
choix=analyze(case)['Artefact']
assert len(choix)==13 and all(cout=='6 jetons' for _,cout,_ in choix)
for index, fragment in {1:'7 pour l’action',2:'7 pour l’action',3:'6 pour l’action',
                        4:'12 pour l’action',5:'6 pour l’action',11:'tuile Alliance 4',
                        12:'bol III',13:'1 connaissance et 1 minerai'}.items():
    assert fragment in choix[index-1][0], (index,choix[index-1])
p['fedTiles']=[]
p['artifacts']=[1]
assert len(analyze(case)['Artefact'])==11
ship['playerIds']=[]
assert not analyze(case).get('Artefact')
print('Les treize artefacts et les conditions d’accès sont vérifiés.')

from factions import federations_with_satellites

case=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=case['gamestate']['active_player']
def hexagone(q, typ=0, pieces=()):
    return {'q':q,'r':0,'planetType':typ,'tileNum':1,
            'buildings':[{'playerId':player,'buildingId':bat,'isPartOfFed':False}
                         for player,bat in pieces]}
case['map']={str(q):{'0':h} for q,h in enumerate([
    hexagone(0,1,[(pid,9)]),hexagone(1,1,[(pid,5)]),
    hexagone(2,0,[('2',1)]),hexagone(3,1,[(pid,5)])
])}
routes=list(federations_with_satellites(case,pid,distance))
assert routes==[([(0,0),(1,0),(3,0)],[(2,0)])]
assert any(cost=='1 jetons' for _,cost,_ in analyze(case)['Alliance avec satellites'])
case['map']['2']['0']['planetType']=18
assert not analyze(case).get('Alliance avec satellites')
print('Alliance avec satellite, coût et interdiction sur les vaisseaux vérifiés.')

# Deuxième tuile Ivits : 12 de puissance existante + un comptoir à 2.
p=case['players'][pid]
p.update(raceId=8,qic=1,techs=[],fedTiles=[{ 'fedTokenId':4,'isGreen':1}])
case['map']={str(q):{'0':h} for q,h in enumerate([
    hexagone(0,2,[(pid,9)]),hexagone(1,2,[(pid,7)]),hexagone(2,2,[(pid,8)]),
    hexagone(3,2,[(pid,5)]),hexagone(4,0,[(pid,3)]),hexagone(5),
    hexagone(6,2,[(pid,5)])
])}
for q in range(5):
    case['map'][str(q)]['0']['buildings'][0]['isPartOfFed']=True
assert any(cost=='1 QIC' and 'satellites (5, 0)' in label
           for label,cost,_ in analyze(case)['Agrandir l’alliance Ivits'])
p['fedTiles'].append({ 'fedTokenId':5,'isGreen':1})
assert not analyze(case).get('Agrandir l’alliance Ivits')
case['board']['bonusFedToken']=5
p['research'][1]=5
assert analyze(case).get('Agrandir l’alliance Ivits')
case['map']['5']['0']=hexagone(5,2,[(pid,4)])
assert any(cost=='gratuit' for _,cost,_ in analyze(case)['Agrandir l’alliance Ivits'])
print('Agrandissement Ivits avec et sans satellite et bonus de terraformation vérifiés.')

case=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=case['gamestate']['active_player']
p=case['players'][pid]
p.update(knowledge=4,fedTiles=[{'fedTokenId':3,'isGreen':1}])
p['research'][1:3]=[4,4]
case['board']['bonusFedToken']=4
research=analyze(case)['Recherche']
assert any('gagner la tuile Alliance 4 (7 PV et 2 minerais)' in label for label,_,_ in research)
assert any('placer immédiatement la Planète perdue et sa mine' in label for label,_,_ in research)
p['fedTiles'][0]['isGreen']=0
assert all('Terraformation 5' not in label and 'Navigation 5' not in label
           for label,_,_ in analyze(case)['Recherche'])
case['gamestate']['name']='stateGainTech'
case['board']['techs'][-1]=40
assert any('mine bonus immédiate' in label for label,_,_ in analyze(case)['Technologie'])

case=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=case['gamestate']['active_player']
p=case['players'][pid]
p.update(gold=10,ore=6,power=[0,0,0,4])
mine=next(h for row in case['map'].values() for h in row.values()
          if any(str(b['playerId'])==pid and b['buildingId']==4 for b in h['buildings']))
xy=f"({mine['q']}, {mine['r']})"
ship=next(s for s in case['board']['lostFleet']['ships'] if s['type']==17)
ship['playerIds'].append(int(pid))
case['board']['usedActions'][40]=0
avant=analyze(case)
for famille in ('Amélioration','Comptoir via Rébellion'):
    assert any(xy in libelle for libelle,_,_ in avant[famille])
mine['planetType']=10
apres=analyze(case)
for famille in ('Amélioration','Comptoir via Rébellion'):
    assert all(xy not in libelle for libelle,_,_ in apres[famille])
assert compteurs(case,pid)[1]['mines']==1
from factions import structure_power
assert structure_power(p,mine,mine['buildings'][0])==1

case=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=case['gamestate']['active_player']
p=case['players'][pid]
p.update(knowledge=4,fedTiles=[{'fedTokenId':3,'isGreen':1}])
case['board']['bonusFedToken']=4
attendus=[
    ['+2 minerais','coût par étape : 2','coût par étape : 1','+2 minerais','7 pour l’action'],
    ['+1 QIC','portée de base : 2','+1 QIC','portée de base : 3','Planète perdue'],
    ['+1 QIC','+1 QIC','+2 QIC','+2 QIC','+4 QIC'],
    ['+1 gaiaformeur','+3 jetons en bol I','+1 gaiaformeur','+1 gaiaformeur','4 pour l’action'],
    ['2 crédits et charge 1','1 minerai, 2 crédits et charge 2','revenu de la piste',
     'revenu de la piste','+3 minerais et +6 crédits'],
    ['1 connaissance(s)','2 connaissance(s)','3 connaissance(s)','4 connaissance(s)','+9 connaissances']
]
from analyse import TRACKS
for colonne, effets in enumerate(attendus,1):
    for niveau, effet in enumerate(effets):
        p['research']=[0]*7
        p['research'][colonne]=niveau
        options=analyze(case)['Recherche']
        assert any(label.startswith(TRACKS[colonne-1]+' ·') and effet in label for label,_,_ in options), (colonne,niveau)
for overlay, revenu in [(0,'2 crédits et charge 3'),(1,'3 crédits et 1 PV')]:
    case['board']['lostFleet']['economyResearch']=overlay
    p['research'][5]=2
    assert any(revenu in label for label,_,_ in analyze(case)['Recherche'])
p['research']=[0]*7
p.update(numAvailGaiaformers=1,power=[0,6,0,0],qic=4)
assert not analyze(case).get('Projet Gaia')
p['research'][4]=1
assert analyze(case).get('Projet Gaia')
print('Les 30 avancements et les variantes Économie de la Flotte perdue sont vérifiés.')

# Cinq satellites nécessaires. Tester le paiement standard et celui des Ivits.
case=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=case['gamestate']['active_player']
p=case['players'][pid]
case['map']={str(q):{'0':hexagone(q)} for q in range(8)}
for q, bat in [(0,9),(1,5),(7,5)]:
    case['map'][str(q)]['0']=hexagone(q,1,[(pid,bat)])
p.update(gold=0,ore=0,qic=0,knowledge=0,power=[0,5,0,0])
assert any(cost=='5 jetons' for _,cost,_ in analyze(case)['Alliance avec satellites'])
p['power']=[0,4,0,0]
assert not analyze(case).get('Alliance avec satellites')
p.update(raceId=8,qic=5)
assert any(cost=='5 QIC' for _,cost,_ in analyze(case)['Alliance avec satellites'])
p['qic']=4
assert not analyze(case).get('Alliance avec satellites')
print('Alliances à cinq satellites, paiements et fonds insuffisants vérifiés.')

from analyse import ALLIANCE_REWARDS

case=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=case['gamestate']['active_player']
p=case['players'][pid]
case['map']={str(q):{'0':hexagone(q,1,[(pid,bat)])}
             for q,bat in enumerate((9,5,5))}
case['board']['availFedTokens']=[int(n in ALLIANCE_REWARDS) for n in range(18)]
case['board']['roundBonus'][case['board']['roundNum']]=4
options=analyze(case)['Alliance sans satellite']
assert len(options)==len(ALLIANCE_REWARDS)
for tuile,(pv,gains) in ALLIANCE_REWARDS.items():
    ligne=next(label for label,_,_ in options if f' · tuile {tuile} (' in label)
    assert not gains or gains in ligne, (tuile,ligne)
    assert f'+{pv+5} PV' in ligne, (tuile,ligne)
print('Toutes les tuiles Alliance et leur cumul avec les PV de manche sont vérifiés.')

# Un satellite fait passer le joueur de l'égalité à la première place.
case=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=case['gamestate']['active_player']
case['board']['endGameBonus']=[6,1]
case['map']={str(q):{'0':hexagone(q,typ,pieces)} for q,typ,pieces in [
    (0,1,[(pid,9)]),(1,1,[(pid,5)]),(2,0,[]),(3,1,[(pid,5)])]}
choix=analyze(case)['Alliance avec satellites']
assert choix
assert all('Satellites et stations spatiales 0 → 1 (+6 PV)' in label
           and 'Bâtiments en alliance 0 → 3 (+6 PV)' in label for label,_,_ in choix)
assert not case['map']['2']['0']['buildings']
print('Les projections de classement sont indépendantes et cumulables.')

from notation import noter

case=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=case['gamestate']['active_player']
p=case['players'][pid]
case['board'].update(roundNum=6,endGameBonus=[6,1])
case['map']={str(q):{'0':hexagone(q)} for q in range(8)}
for q, bat in [(0,9),(1,5),(7,5)]:
    case['map'][str(q)]['0']=hexagone(q,1,[(pid,bat)])
p.update(gold=0,ore=0,qic=0,knowledge=0,power=[0,7,0,0])
twilight=next(s for s in case['board']['lostFleet']['ships'] if s['type']==18)
twilight['availArtifacts']=[1]
_,notes=noter(case,[])
artefact=next(iter(notes['Artefact'].values()))
assert artefact['stock_avant']==7 and artefact['stock_apres']==1
assert artefact['delta_suite']<0 and 'satellites' in artefact['suite_reference']
assert not artefact['suite']
assert p['power']==[0,7,0,0]
print('La note détecte la perte d’une alliance après la défausse d’un artefact.')

# Six de puissance hors alliance. Une mine libre peut débloquer la suivante.
case=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=case['gamestate']['active_player']
p=case['players'][pid]
p.update(gold=12,ore=5,knowledge=0,qic=0,power=[0,0,0,0])
case['map']={str(q):{'0':hexagone(q,1,[(pid,bat)])}
             for q,bat in [(0,9),(1,5),(2,4),(7,4)]}
case['map']['7']['0']['buildings'][0]['isPartOfFed']=1
case['board']['lostFleet']['ships'][0]['availArtifacts']=[]
_,notes=noter(case,[])
mine_libre=next(v for l,v in notes['Amélioration'].items() if '(2, 0)' in l)
mine_alliee=next(v for l,v in notes['Amélioration'].items() if '(7, 0)' in l)
assert mine_libre['suite'] and mine_libre['delta_suite']>0
assert not mine_alliee['suite'] and mine_libre['score']>mine_alliee['score']
assert case['map']['2']['0']['buildings'][0]['buildingId']==4
# Contrôler aussi le chemin d'anticipation utilisé par le navigateur.
from sequences import anticiper
selection={'Amélioration':notes['Amélioration']}
resultat=anticiper(case,selection)
assert not resultat['limite']
libre=next(c for c in resultat['coups'] if '(2, 0)' in c['coup'])
alliee=next(c for c in resultat['coups'] if '(7, 0)' in c['coup'])
assert 'tuile' in libre['alliance']['coup'] and libre['alliance']['jetons']==0
assert 'alliance' not in alliee
label=libre['coup']
brut=anticiper(case,{'Amélioration':{label:{**mine_libre,'delta_suite':0}}})
bonus_brut=brut['coups'][0]['alliance']['bonus']
assert bonus_brut>0 and libre['alliance']['bonus']==round(max(0,bonus_brut-mine_libre['delta_suite']),2)
print('La note distingue un comptoir qui débloque une alliance d’un comptoir déjà allié.')

from copy import deepcopy
from notation import evaluer_urgence

case=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=str(case['gamestate']['active_player'])
adversaire=next(j for j in case['players'] if j!=pid)
case['playerorder']=[pid,adversaire]
case['players'][adversaire].update(power=[0,6,0,0],artifacts=[],hasPassed=0,
                                  gold=0,ore=0,knowledge=0,qic=0,fedTiles=[])
ship=next(s for s in case['board']['lostFleet']['ships'] if s['type']==18)
ship.update(playerIds=[int(pid),int(adversaire)],availArtifacts=[7])
modele={'Artefact':{'candidat':{'score':7,'conflits':(('artefact',7),)},
                   'autre':{'score':2,'conflits':(('artefact',8),)}}}
notes=deepcopy(modele)
evaluer_urgence(case,notes)
assert notes['Artefact']['candidat']['urgence']>0
assert 'menace' not in notes['Artefact']['autre']
case['players'][adversaire]['hasPassed']=1
notes=deepcopy(modele)
evaluer_urgence(case,notes)
assert 'menace' not in notes['Artefact']['candidat']
print('L’urgence reconnaît le même artefact et écarte un joueur ayant passé.')

from sequences import appliquer, chercher

case=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=str(case['gamestate']['active_player'])
effets={}
analyze(case,effets)
groupe,label=next((g,l) for g,l in effets if g=='Artefact' and 'artefact 7' in l)
suivant,chemin=appliquer(case,groupe,effets[groupe,label])
assert 7 in suivant['players'][pid]['artifacts']
assert sum(suivant['players'][pid]['power'])==sum(case['players'][pid]['power'])+chemin.count('1 minerai → 1 jeton I')-6
assert all('artefact 7' not in l for l,_,_ in analyze(suivant).get('Artefact',[]))
assert 7 not in case['players'][pid]['artifacts']
print('Une action simulée consomme l’artefact et ses jetons sans modifier l’export.')

# La mine voisine offre une charge gratuite, même après le passage.
voisin=case['players']['3']
voisin.update(hasPassed=1,power=[0,0,1,0])
effets={}
analyze(case,effets)
mine=next(e for (g,_),e in effets.items() if g=='Mine via le Crépuscule' and e['offres'].get('3')==1)
suivant,_=appliquer(case,'Mine via le Crépuscule',mine)
assert suivant['players']['3']['power']==[0,0,0,1]
assert suivant['players']['3']['hasPassed']==1
assert voisin['power']==[0,0,1,0]

# Positions jumelles : ne changer qu'un paramètre du cycle à la fois.
from evaluation import Evaluation
from puissance import Bols
from dataclasses import replace

cycle=Evaluation(4,2,6,1,0)
avant=Bols(0,1,6,1)
apres=Bols(0,1,0,1)
def perte(modele):
    return modele.cycle(avant)-modele.cycle(apres)
assert cycle.cycle(avant)>replace(cycle,multiplicateur=1).cycle(avant)
assert cycle.acces_puissance(apres)[1]<replace(cycle,multiplicateur=1).acces_puissance(apres)[1]
assert perte(cycle)>=perte(replace(cycle,nouveaux=3))
assert perte(cycle)>=perte(replace(cycle,manche=5))>perte(replace(cycle,manche=6))==0
assert cycle.cycle(avant)>cycle.cycle(Bols(6,1,0,1))>cycle.cycle(apres)

# Un institut et un comptoir adjacents valent 5 avant la pose, puis 7.
from sequences import chercher
case=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=case['gamestate']['active_player']
p=case['players'][pid]
p.update(raceId=17,techs=[],gold=0,ore=0,knowledge=0,qic=0,power=[0]*4,hasUsedPiAction=0)
p['buildings']['9']=0
for j in case['players']:
    if j!=pid:
        case['players'][j]['hasPassed']=1
case['board']['availFedTokens']=[0,1]
case['map']={str(q):{'0':hexagone(q,1,[(pid,bat)])} for q,bat in [(0,9),(1,5),(7,4)]}
proj={}
analyze(case,proj)
groupe='Institut Moweyds'
_,notes=noter(case,[])
anneaux=notes[groupe]
bon=next(l for l in anneaux if '(1, 0)' in l)
loin=next(l for l in anneaux if '(7, 0)' in l)
assert anneaux[bon]['score']>anneaux[loin]['score'] and 'tuile' in anneaux[bon]['suite']
apres,_=appliquer(case,groupe,proj[groupe,bon])
assert apres['players'][pid]['hasUsedPiAction'] and groupe not in analyze(apres)
assert not case['map']['1']['0']['buildings'][0].get('hasRing')
assert any(v['etapes'][-1]['groupe']=='Alliance sans satellite'
           for t in chercher(case,{groupe:{bon:anneaux[bon]}})['sequences'] for v in t['variantes'])

# R-191 : même pose, même trajet, un seul jeton de différence.
case['map']={str(q):{'0':h} for q,h in enumerate([
    hexagone(0,1,[(pid,9)]),hexagone(1),hexagone(2,1,[(pid,5)])])}
for jetons in (1,0):
    p['power']=[0,jetons,0,0]
    _,notes=noter(case,[])
    label=next(l for l in notes[groupe] if '(2, 0)' in l)
    note=notes[groupe][label]
    def approfondir(n):
        resultat=anticiper(case,{groupe:{label:n}})
        assert not resultat['limite']
        return resultat['coups'][0]
    choix=approfondir(note)
    if jetons:
        alliance=choix['alliance']
        assert alliance['jetons']==1 and 'satellites (1, 0)' in alliance['coup']
        assert 'tuile 1' in alliance['coup']
        brut=approfondir({**note,'delta_suite':0})['alliance']['bonus']
        assert brut>0 and note['delta_suite']>0
        assert alliance['bonus']==round(max(0,brut-note['delta_suite']),2)
        assert choix['bonus']==alliance['bonus']
    else:
        assert 'alliance' not in choix
print('R-191 : anneau, alliance, coût du satellite et bonus marginal vérifiés.')

# R-191 : la mine relie six de puissance à un hexagone de satellite.
case['map']={str(q):{'0':hexagone(q,typ,pieces)} for q,typ,pieces in [
    (0,1,[(pid,9)]),(1,1,[(pid,7)]),(2,0,[]),(3,1,[]),(-2,1,[])]}
p.update(raceId=1,gold=2,ore=1,knowledge=0,qic=0,race5brainstonePos=-1)
p['buildings']['4']=5
p['research'][2]=2
assert not any(g.startswith('Alliance') for g in analyze(case))
for jetons, minerai in ((1,1),(0,1),(0,2)):
    p.update(power=[0,jetons,0,0],ore=minerai)
    _,notes=noter(case,[])
    mines={'Mine ordinaire':{l:n for l,n in notes['Mine ordinaire'].items()
                             if '(3, 0)' in l or '(-2, 0)' in l}}
    resultat=anticiper(case,mines)
    assert not resultat['limite']
    proche=next(c for c in resultat['coups'] if '(3, 0)' in c['coup'])
    distante=next(c for c in resultat['coups'] if '(-2, 0)' in c['coup'])
    assert 'alliance' not in distante
    if jetons or minerai==2:
        assert proche['alliance']['jetons']==1 and 'satellites (2, 0)' in proche['alliance']['coup']
        assert any(v['etapes'][-1]['groupe']=='Alliance avec satellites'
                   for t in chercher(case,{'Mine ordinaire':{proche['coup']:mines['Mine ordinaire'][proche['coup']]}})['sequences']
                   for v in t['variantes'])
    else:
        assert 'alliance' not in proche
assert not case['map']['3']['0']['buildings']
print('R-191 : une nouvelle mine peut débloquer une alliance au deuxième coup.')

# Tuile du jeu de base, illustrée p. 3 : six crédits à chaque perception.
case=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=case['gamestate']['active_player']
p=case['players'][pid]
p.update(knowledge=4,qic=3,fedTiles=[{'fedTokenId':5,'isGreen':1}])
case['board']['bonusFedToken']=5
p['research'][1]=4
effets={}
analyze(case,effets)
for g in ('Recherche','Alliance via Crépuscule'):
    tuile=next(e for (famille,_),e in effets.items() if famille==g and e['tuile']==5)
    assert tuile['gains']['credits']==6

# L'agrandissement Ivits peut être gratuit : il décerne bien une nouvelle tuile.
case['map']={str(q):{'0':hexagone(q,1,[(pid,b)])} for q,b in enumerate((9,7,8,6,6,4))}
p.update(raceId=8,fedTiles=[{'fedTokenId':1,'isGreen':0}])
case['board']['availFedTokens']=[0]*5+[1]
for q in range(5):
    case['map'][str(q)]['0']['buildings'][0]['isPartOfFed']=True
effets={}
analyze(case,effets)
g='Agrandir l’alliance Ivits'
extension=next(e for (famille,_),e in effets.items() if famille==g and e['tuile']==5)
assert extension['alliance'] and not extension['satellites']
suite,_=appliquer(case,g,extension)
assert len(suite['players'][pid]['fedTiles'])==2 and suite['board']['availFedTokens'][5]==0

# Une mine adjacente rejoint l'alliance existante, y compris après un projet Gaia.
case=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=case['gamestate']['active_player']
p=case['players'][pid]
p.update(raceId=1,ore=1,gold=2,qic=0,power=[0]*4)
case['map']={'0':{'0':hexagone(0,1,[(pid,9)])},'1':{'0':hexagone(1,1)}}
case['map']['0']['0']['buildings'][0]['isPartOfFed']=True
for type_planete,pieces in [(1,[]),(8,[(pid,2)])]:
    case['map']['1']['0']=hexagone(1,type_planete,pieces)
    choix={}
    analyze(case,choix,ignorer_alliances=True)
    mine=next(e for (g,_),e in choix.items() if g=='Mine ordinaire')
    suite,_=appliquer(case,'Mine ordinaire',mine)
    nouvelle=suite['map']['1']['0']['buildings'][0]
    assert nouvelle['buildingId']==4 and nouvelle['isPartOfFed']
    assert suite['players'][pid]['fedTiles']==p['fedTiles']
    assert compteurs(suite,pid)[0][1]==2 and compteurs(case,pid)[0][1]==1

# Objectif distance : sans les deux bâtiments, même la dernière place vaut zéro.
from objectifs import objectifs_fin
assert classement({'1':0,'2':0,'3':0},8)=={'1':0,'2':0,'3':0}
assert classement({'1':8,'2':0,'neutre':8},8)=={'1':15,'2':0,'neutre':15}
case=json.loads(Path(__file__).with_name('coup61.json').read_text())
case['board']['endGameBonus']=[8]
pid=str(case['gamestate']['active_player'])
p=case['players'][pid]
p.update(ore=6,gold=6)
case['map']={str(q):{'0':hexagone(q,1,[(pid,b)])} for q,b in ((0,9),(3,6))}
assert objectifs_fin(case)[0]['pv'][pid]==0
effets={}
analyze(case,effets,ignorer_alliances=True)
academies=[e for (g,_),e in effets.items() if g=='Académie' and e['construction']]
assert academies and all(e['pv_fin']==18 for e in academies)

# Un ancien coup d'amélioration ne peut pas améliorer deux fois la même mine.
case=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=case['gamestate']['active_player']
p=case['players'][pid]
p.update(ore=10,gold=20,knowledge=4)
effets={}
analyze(case,effets,ignorer_alliances=True)
option=next(e for (g,_),e in effets.items() if g=='Amélioration')
suite,_=appliquer(case,'Amélioration',option)
assert appliquer(suite,'Amélioration',option) is None
for j in case['players']:
    if j!=pid:
        case['players'][j]['hasPassed']=1
options={l:{'score':10} for (g,l),e in effets.items() if g=='Recherche' and e['piste'] in (3,6)}
assert len(options)==2
arbre=chercher(case,{'Recherche':options})
assert {seq['coup'] for seq in arbre['sequences']}==set(options)
