"""Régressions des transitions de manche, de revenu, d’alliance et d’import."""
from copy import deepcopy
import json
from pathlib import Path
from actions import actualiser_revenu, variation_revenu
from analyse import analyze
from auditer_export import comparer, verifier_choix
from bga import lire_phase
from factions import etendre_alliance
from plans import nouvelle_manche
from report import resoudre_gaia
from sequences import appliquer

source=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=str(source['gamestate']['active_player'])

# Une source de revenu de puissance est un lot indivisible.
d=deepcopy(source)
p=d['players'][pid]
site=next(h for row in d['map'].values() for h in row.values()
          if any(str(b['playerId'])==pid and b['buildingId']==5 for b in h['buildings']))
coord=(site['q'],site['r'])
effet=dict(construction=(coord,9),tech=None,cover=None,piste=None)
for race,charge,jetons,qic,minerai in [(1,4,1,0,0),(2,4,0,0,0),(3,4,0,1,0),
                                        (4,4,0,0,1),(6,4,2,0,0),(12,4,2,0,0),(18,6,1,0,0)]:
    p['raceId']=race
    cr,o,k,q,ch,j,_=variation_revenu(d,p,effet)
    assert (o,q,ch,j)==(minerai,qic,charge,jetons)
p.update(raceId=13,research=[0,0,0,0,0,2,0])
d['income']={pid:[10,4,1,0,[4,2,1],[1],[],0]}
modifie=actualiser_revenu(d,d,pid,{**effet,'construction':None,'piste':5})
assert sorted(modifie['income'][pid][4])==[1,3,4]
assert d['income'][pid][4]==[4,2,1]

# Une nouvelle mine relie un groupe de bâtiments, en conservant les pièces adverses.
def case(x,batiments):
    return {'q':x,'r':0,'tileNum':1,'planetType':1,'buildings':[
        dict(playerId=j,buildingId=b,isPartOfFed=a) for j,b,a in batiments]}
carte={str(i):{'0':case(i,bats)} for i,bats in enumerate([
    [(1,1,1)],[(1,4,0)],[(1,5,0),(2,4,0)],[(1,4,0)],[],[(1,4,0)]])}
apres=etendre_alliance(carte,(1,0),'1')
assert [apres[str(x)]['0']['buildings'][0]['isPartOfFed'] for x in (1,2,3,5)]==[1,1,1,0]
assert not apres['2']['0']['buildings'][1]['isPartOfFed'] and not carte['2']['0']['buildings'][0]['isPartOfFed']
# Une amélioration d'un bâtiment déjà fédéré et entouré d'un anneau conserve les deux.
d=deepcopy(source)
p=d['players'][pid]
p.update(gold=20,ore=10)
mine=next(h for row in d['map'].values() for h in row.values()
          if any(str(b['playerId'])==pid and b['buildingId']==4 for b in h['buildings']))
piece=next(b for b in mine['buildings'] if str(b['playerId'])==pid)
piece.update(isPartOfFed=1,hasRing=1)
effets={}
analyze(d,effets,ignorer_alliances=True)
amel=next(e for (g,_),e in effets.items() if g=='Amélioration' and e['construction']==((mine['q'],mine['r']),5))
suite,_=appliquer(d,'Amélioration',amel)
piece_apres=next(b for b in suite['map'][str(mine['q'])][str(mine['r'])]['buildings'] if str(b['playerId'])==pid)
assert piece_apres['isPartOfFed']==piece_apres['hasRing']==1 and piece['buildingId']==4

# Après les revenus, les jetons Gaia terraniens peuvent financer des ressources.
d=deepcopy(source)
p=d['players'][pid]
p.update(raceId=1,power=[4,0,0,0],knowledge=0,gold=0,qic=0,ore=0)
p['buildings']['9']=0
fin=resoudre_gaia(d,pid)
j=fin['players'][pid]
assert j['power']==[0,0,4,0] and sum(j[n] for n in ('gold','qic','ore','knowledge'))>0
assert p['power']==[4,0,0,0]
# Avec la politique actuelle, conserver les huit jetons vaut davantage
# qu’une acquisition. Les deux achats explicites sont testés dans verifier_factions.
p.update(raceId=14,power=[8,0,0,0],techs=[],score=0,research=[0,3,3,3,3,3,3])
fin=resoudre_gaia(d,pid)
j=fin['players'][pid]
assert j['techs']==[] and j['power']==[0,8,0,0]
assert p['techs']==[] and p['power']==[8,0,0,0]
d['board']['roundNum']=6
assert nouvelle_manche(d,[pid]) is None

# Le nom de phase est résolu dans le catalogue de l’export, même si son numéro change.
d=deepcopy(source)
d['players'][pid]['boosterId']=0  # Pas encore de booster lors de l'installation.
d['gamestates']={'812':{'name':'stateSetupChooseBooster'}}
d['gamestate']={'id':812,'active_player':pid,'possibleactions':['actionChooseBoosterTile']}
assert lire_phase(d)['gamestate']['name']=='stateSetupChooseBooster'
controle=verifier_choix(d)
assert controle['attendus']==controle['generes'] and controle['perimetre']=='phase entière'
for state,texte in [({'id':813},'absent'),({'id':812,'name':'stateConvert'},'incohérente'),
                    ({'name':'stateInedite'},'non simulée'),({'name':'stateScoring'},'Décompte'),
                    ({'name':'statePreConvert','type':'game'},'automatique')]:
    try:
        lire_phase({**d,'gamestate':state})
    except ValueError as exc:
        assert texte in str(exc)
    else:
        raise AssertionError(state)
d['board']['availBoosters']=[999]
try:
    lire_phase(d)
except ValueError as exc:
    assert '999' in str(exc)
else:
    raise AssertionError('Booster inconnu accepté')

# Rejouer une conversion puis confronter les champs de jeu à une observation indépendante.
d=deepcopy(source)
p=d['players'][pid]
p.update(ore=4,gold=6)
apres=deepcopy(d)
apres['players'][pid].update(ore=3,gold=7)
assert comparer(d,apres,['1 minerai → 1 crédit'])=={}
apres['players'][pid]['score']+=1
assert list(comparer(d,apres,['1 minerai → 1 crédit']))==[f'joueurs.{pid}.score']
print('Revenus, fédérations, choix Gaia, import de phases et comparaison d’exports vérifiés.')

# R-160 : une case libre devenue occupée exige un nouveau calcul du coup.
from objectifs import compteurs
d=deepcopy(source)
p=d['players'][pid]
p.update(raceId=2,gold=10,ore=6,qic=4,knowledge=0,power=[0,3,0,0],techs=[])
p['buildings']['9']=0
d['map']={'0':{'0':case(0,[(1,9,0)])},'1':{'0':case(1,[])}}
site=d['map']['1']['0']
site.update(planetType=8,tileNum=2)
def mine_gaia():
    choix={}
    analyze(d,choix,ignorer_alliances=True)
    return next(e for (g,_),e in choix.items() if g=='Mine ordinaire' and e['construction']==((1,0),4))
libre=mine_gaia()
site['buildings']=[dict(playerId=2,buildingId=5,isPartOfFed=0)]
assert appliquer(d,'Mine ordinaire',libre) is None
partage=mine_gaia()
assert partage['cout'][:4]==(2,1,0,0) and partage['gains']=={'connaissance':2} and partage['charge']==1
suite,_=appliquer(d,'Mine ordinaire',partage)
assert [b['buildingId'] for b in suite['map']['1']['0']['buildings']]==[5,4]
assert suite['players'][pid]['knowledge']==2
avant=compteurs(d,pid)[0]
apres=compteurs(suite,pid)[0]
assert [apres[i]-avant[i] for i in (2,3,4,5)]==[1,0,0,1]
choix={}
analyze(suite,choix,ignorer_alliances=True)
assert all(e['amelioration']!=((1,0),5) for e in choix.values())
assert appliquer(suite,'Amélioration',{**partage,'construction':((1,0),5)}) is None
site['buildings']=[]
assert appliquer(d,'Mine ordinaire',partage) is None
site['buildings']=[dict(playerId=2,buildingId=2,isPartOfFed=0)]
assert appliquer(d,'Mine ordinaire',partage) is None


# V175 : revenu avant Gaia, restitution et nettoyage sur chaque faction.
# Base p.10,12,17,21 ; extension p.10,13.
# Le plateau réduit contient un projet, une transdimensionnelle libre et
# un projet déjà achevé. Il ne prétend pas simuler les choix BGA simultanés.
from report import prochaine_manche
from actions import ZERO
def fixture_v175(race):
    d=deepcopy(source)
    p=d['players'][pid]
    d['board']['config']['lostFleet']=True
    d['board']['roundNum']=2
    d['board']['usedActions']=[1]*len(d['board']['usedActions'])
    d['gamestate']['name']='statePlayerTurn'
    p.update(raceId=race,score=17,hasPassed=1,gold=29,ore=14,knowledge=14,
             qic=1,power=[3,0,0,0],race5brainstonePos=0 if race==5 else -1,
             numAvailGaiaformers=0,numGaiaformersInGaiaArea=int(race==10),
             hasUsedPiAction=1,hasUsedAcademyAction=1,boosterId=3,
             techs=[dict(techId=9,isCovered=0,isActionUsed=1)],
             activeTinkerTokenId=2,remainingTinkerTokens=[1,2,3,4,5,6])
    p['buildings']['9']=1  # Aucun choix facultatif d'institut Terraniens/Itars.
    p['research'][3]=4 if race==10 else 3
    d['income']={pid:[5,2,2,0,[4],[],[],0]}
    d['map']={str(x):{'0':dict(q=x,r=0,tileNum=1,planetType=t,buildings=b)}
              for x,t,b in ((0,9,[dict(playerId=int(pid),buildingId=2,isPartOfFed=0)]),
                            (1,9,[]),
                            (2,8,[dict(playerId=int(pid),buildingId=2,isPartOfFed=0)]))}
    return d,p

for race in range(1,19):
    d,p=fixture_v175(race)
    avant=deepcopy(d)
    f=prochaine_manche(d,pid,3,ZERO)
    j=f['players'][pid]
    assert (j['gold'],j['ore'],j['knowledge'],j['qic'],j['score'])==(30,15,15,1,17),race
    # Aucun jeton dans le cycle avant Gaia : le revenu de charge est perdu.
    # Les Terraniens récupèrent en II, les autres en I.
    assert j['power']==([0,0,3,0] if race==1 else [0,3,0,0]),(race,j['power'])
    assert j['race5brainstonePos']==(1 if race==5 else -1),race
    assert (j['numAvailGaiaformers'],j['numGaiaformersInGaiaArea'])==(int(race==10),0),race
    assert [f['map'][str(x)]['0']['planetType'] for x in range(3)]==[8,9,8],race
    assert [f['map'][str(x)]['0']['buildings'] for x in range(3)]==[
        d['map'][str(x)]['0']['buildings'] for x in range(3)],race
    assert f['board']['roundNum']==3 and not any(f['board']['usedActions']),race
    assert not (j['hasPassed'] or j['hasUsedPiAction'] or j['hasUsedAcademyAction']),race
    assert j['techs']==[dict(techId=9,isCovered=0,isActionUsed=0)],race
    if race==15:
        assert j['activeTinkerTokenId']==0 and j['remainingTinkerTokens']==[1,3,4,5,6]
    assert d==avant,race

# Deux manches finales : retour du gaiaformeur converti, jamais de retour
# de ceux sur la carte, et aucune manche 7 (projet non achevé).
d,p=fixture_v175(10)
d['board']['roundNum']=5
avant=deepcopy(d)
f=prochaine_manche(d,pid,3,ZERO)
assert f['board']['roundNum']==6 and f['players'][pid]['numAvailGaiaformers']==1
assert nouvelle_manche(f,[pid]) is None and d==avant
print('V175 : 18 projections revenu/Gaia/nettoyage et une limite manche 6.',flush=True)
