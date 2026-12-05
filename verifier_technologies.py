"""Effets des technologies sur le paiement, la réserve et le tour suivant."""
import json
from pathlib import Path
from copy import deepcopy
from analyse import analyze
from sequences import appliquer
from evaluation import Evaluation
from objectifs import compteurs

position=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=str(position['gamestate']['active_player'])
joueur=position['players'][pid]
joueur.update(ore=0,gold=0,knowledge=0,qic=0,power=[0,4,0,0])
joueur['techs']=[{'techId':t,'isCovered':0,'isActionUsed':0} for t in (9,10,11,12)]
effets={}
analyze(position,effets,ignorer_alliances=True)
actions={e['tech_utilisee']:e for (g,_),e in effets.items() if g=='Action technologique'}
assert set(actions)=={9,10,11,12}
for tid in actions:
    suivant,_=appliquer(position,'Action technologique',actions[tid])
    p=suivant['players'][pid]
    assert (p['ore'],p['gold'],p['knowledge'],p['qic'])=={
        9:(0,0,0,0),10:(0,5,0,1),11:(3,0,0,0),12:(0,0,3,0)}[tid]
    if tid==9:
        assert p['power']==[0,0,4,0]
    if tid==10:
        from conversions import Conversions
        assert next(Conversions(p,True).paiements((5,0,0,1,0,0,0)))[1].credits==0
    apres={}
    analyze(suivant,apres,ignorer_alliances=True)
    assert {e['tech_utilisee'] for (g,_),e in apres.items() if g=='Action technologique'}==set(actions)-{tid}
    assert appliquer(suivant,'Action technologique',actions[tid]) is None
assert all(not t['isActionUsed'] for t in joueur['techs'])
joueur['techs'][0]['isCovered']=1
assert appliquer(position,'Action technologique',actions[9]) is None
joueur.update(raceId=4)
joueur['buildings']['8']=1
effets={}
analyze(position,effets,ignorer_alliances=True)
assert next(e for e in effets.values() if e['tech_utilisee']==10)['gains']=={'credits':5,'minerai':1}

phase=deepcopy(position)
phase['gamestate']['name']='stateGainTech'
p=phase['players'][pid]
p.update(raceId=5,techs=[],research=[0,5,5,5,5,5,5])
phase['board']['techs']=[1,2,3,6,7,8,40,41,42]
phase['board']['roundBonus'][phase['board']['roundNum']]=3
p.update(gold=10,ore=5,qic=3)
effets={}
analyze(phase,effets)
def choix(tid):
    return next(e for e in effets.values() if e['tech']==tid)
assert choix(1)['gains']=={'minerai':1,'qic':1}
assert choix(2)['gains']=={'connaissance':compteurs(phase,pid)[1]['types']}
assert choix(42)['gains']=={'minerai':1,'connaissance':3}
estimation=Evaluation.position(phase,pid)
for tid in (6,7,8):
    assert estimation.revenu_technologie(tid)>0
    assert not choix(tid)['gains']
# Simuler une acquisition en action QIC sans imposer un coup futur à la mine bonus.
mine,_=appliquer(phase,'Technologie QIC',choix(40))
assert mine['players'][pid]['buildings']['4']==p['buildings']['4']-1
assert any(t['techId']==40 for t in mine['players'][pid]['techs'])
print('Acquisition, conversion Gleens, disponibilité individuelle et dépenses suivantes vérifiées.')

# Les technologies standard de vaisseau restent accessibles aux autres joueurs.
p['techs']=[]
phase['board']['techs']=[1,2,3,4,5,6,7,8,9]
ship=next(s for s in phase['board']['lostFleet']['ships'] if 'availTech' in s)
ship.update(availTech=42,playerIds=list(map(int,phase['players'])))
effets={}
analyze(phase,effets)
suivant,_=appliquer(phase,'Technologie QIC',choix(42))
from objectifs import technologies
assert all(t!=42 for t,_,_ in technologies(suivant,pid)[0])
autre=next(j for j in phase['players'] if j!=pid)
suivant['players']={**suivant['players'],autre:{**suivant['players'][autre],'techs':[]}}
assert any(t==42 for t,_,_ in technologies(suivant,autre)[0])

# Pour la technologie avancée et le sommet, retourner deux tuiles déjà possédées.
d=deepcopy(position)
d['gamestate']['name']='statePlayerTurn'
p=d['players'][pid]
p.update(raceId=1,knowledge=8,gold=10,ore=8,qic=8,research=[0,4,0,0,0,0,0],
         techs=[{'techId':9,'isCovered':0,'isActionUsed':0}],
         fedTiles=[{'fedTokenId':3,'isGreen':1},{'fedTokenId':6,'isGreen':1}])
d['board']['advTechs'][0]=13
d['board']['bonusFedToken']=4
for j in d['players'].values():
    if j is not p: j['research'][1]=0
effets={}
analyze(d,effets,ignorer_alliances=True)
g,coup=next((g,e) for (g,_),e in effets.items() if e['tech']==13 and e['piste']==1)
suite,_=appliquer(d,g,coup)
assert suite['players'][pid]['research'][1]==5
assert [t['isGreen'] for t in suite['players'][pid]['fedTiles']]==[0,0,1]
assert suite['players'][pid]['fedTiles'][-1]['fedTokenId']==4
assert [t['isGreen'] for t in p['fedTiles']]==[1,1]

# Le sommet Navigation place une mine hors réserve et préserve le plateau source.
p.update(research=[0,0,4,0,0,0,0],raceId=9)
p['buildings']['9']=0
p['buildings']['4']=0
for j in d['players'].values():
    if j is not p: j['research'][2]=0
d['board']['roundBonus'][d['board']['roundNum']]=3
effets={}
analyze(d,effets,ignorer_alliances=True)
nav=next(e for (g,_),e in effets.items() if g=='Recherche' and e['piste']==2)
suite,chemin=appliquer(d,'Recherche',nav)
perdues=[h for row in suite['map'].values() for h in row.values() if h['planetType']==10]
assert len(perdues)==1 and perdues[0]['buildings'][0]['buildingId']==4
assert suite['players'][pid]['buildings']['4']==0 and suite['players'][pid]['research'][2]==5
assert suite['players'][pid]['score']==p['score']+nav['pv']+2
assert any('Planète perdue' in etape for etape in chemin)
assert not any(h['planetType']==10 for row in d['map'].values() for h in row.values())

# Réactiver les deux tuiles de mine depuis le Crépuscule.
d=deepcopy(position)
p=d['players'][pid]
p.update(raceId=9,techs=[],fedTiles=[{'fedTokenId':n,'isGreen':0} for n in (12,13)],
         qic=3,gold=0,ore=0,knowledge=0,power=[0]*4)
p['research'][2]=0
d['board']['lostFleet']['ships'][-1]['playerIds']=[int(pid)]
twilight=next(s for s in d['board']['lostFleet']['ships'] if s['type']==18)
twilight['playerIds']=[int(pid)]
d['board']['usedActions'][30]=0
def case(q,typ,bat=None):
    return {'q':q,'r':0,'tileNum':1,'planetType':typ,'buildings':
            [] if bat is None else [{'buildingId':bat,'playerId':int(pid),'isPartOfFed':0}]}
d['map']={str(q):{'0':case(q,typ,bat)} for q,typ,bat in [(0,3,9),(1,12,None),(9,3,None)]}
d['board']['roundBonus'][d['board']['roundNum']]=3
effets={}
analyze(d,effets,ignorer_alliances=True)
for tuile,q in [(12,9),(13,1)]:
    coup=next(e for (g,_),e in effets.items() if g=='Alliance via Crépuscule' and e['tuile']==tuile)
    suite,chemin=appliquer(d,'Alliance via Crépuscule',coup)
    assert suite['map'][str(q)]['0']['buildings'][0]['buildingId']==4
    assert suite['players'][pid]['fedTiles']==p['fedTiles'] and suite['board']['usedActions'][30]
    assert suite['players'][pid]['qic']==0 and any('Mine bonus' in s for s in chemin)

# L'alliance du vaisseau est acquise avant de choisir sa technologie.
p.update(fedTiles=[],qic=0,techs=[{'techId':9,'isCovered':0,'isActionUsed':0}])
p['research']=[0,5,5,5,5,5,5]
d['map']={str(q):{'0':case(q,3,bat)} for q,bat in enumerate([9,5,5])}
d['board']['availFedTokens']=[0]*18
for ship in d['board']['lostFleet']['ships']:
    ship.update(availTech=0,availFedTokenId=0)
twilight['availFedTokenId']=11
d['board']['techs']=[9]*9
d['board']['advTechs']=[13,0,0,0,0,0,0]
effets={}
analyze(d,effets)
alliance=next(e for (g,_),e in effets.items() if g=='Alliance sans satellite' and e['tuile']==11)
suite,chemin=appliquer(d,'Alliance sans satellite',alliance)
assert suite['players'][pid]['fedTiles']==[{'fedTokenId':11,'isGreen':0}]
assert any(t['techId']==13 and t['coveredTechId']==9 for t in suite['players'][pid]['techs'])
assert suite['board']['advTechs'][0]==0 and twilight['availFedTokenId']==11

# L'académie QIC des Gleens est déjà construite au moment de recevoir la technologie.
d=deepcopy(position)
p=d['players'][pid]
p.update(raceId=4,ore=6,gold=6,techs=[],research=[0]*7)
p['buildings'].update({'7':1,'8':1})
d['board']['techs']=[9,2,1,3,4,5,6,7,8]
mine=next(h for row in d['map'].values() for h in row.values()
          if any(str(b['playerId'])==pid and b['buildingId']==4 for b in h['buildings']))
mine['buildings'][0]['buildingId']=6
effets={}
analyze(d,effets,ignorer_alliances=True)
academies={c['construction'][1]:c for (g,_),c in effets.items() if g=='Académie' and c['tech']==1}
assert academies[8]['gains']=={'minerai':1,'qic':2}
assert academies[7]['gains']=={'minerai':3}

# Une projection ancienne ne permet pas de reprendre une technologie déjà acquise,
# même si elle est depuis recouverte, ou une tuile avancée prise par un adversaire.
d=deepcopy(phase)
d['players'][pid]['techs']=[]
effets={}
analyze(d,effets)
option=next(e for e in effets.values() if e['tech']==42)
suite,_=appliquer(d,'Technologie',option)
assert appliquer(suite,'Technologie',option) is None
suite['players'][pid]['techs']=[{'techId':13,'coveredTechId':42,'isCovered':0,'isActionUsed':0}]
assert appliquer(suite,'Technologie',option) is None
d['board']['advTechs'][0]=13
p=d['players'][pid]
p['techs']=[{'techId':9,'isCovered':0,'isActionUsed':0}]
p['fedTiles']=[{'fedTokenId':4,'isGreen':1}]
effets={}
analyze(d,effets)
avancee=next(e for e in effets.values() if e['tech']==13)
d['board']['advTechs'][0]=0
assert appliquer(d,'Technologie',avancee) is None

# La disponibilité de la tuile ne suffit pas si l’accès à sa colonne a changé.
d['board']['advTechs'][0]=13
p['research'][1]=3
assert appliquer(d,'Technologie',avancee) is None

# Sur BGA, la tuile 40 remplace la recherche par une mine. Une tuile libre
# permet de renoncer, notamment pour conserver une alliance verte.
d=deepcopy(phase)
d['board']['techs']=[1,2,3,6,7,8,40,41,42]
p=d['players'][pid]
p.update(techs=[],fedTiles=[{'fedTokenId':4,'isGreen':1}],research=[0,4,0,0,0,0,0])
for autre in d['players'].values():
    if autre is not p: autre['research'][1]=0
options={}
analyze(d,options)
def pistes_tuile(numero):
    return {e['piste'] for e in options.values() if e['tech']==numero}
assert pistes_tuile(40)=={0} and pistes_tuile(1)=={0,1}
assert pistes_tuile(2)=={2} and pistes_tuile(41)==set(range(7))
sans=next(e for e in options.values() if e['tech']==1 and not e['piste'])
suite,_=appliquer(d,'Technologie',sans)
assert suite['players'][pid]['fedTiles']==p['fedTiles'] and suite['players'][pid]['research']==p['research']

# R-097 : même revenu après recouvrement par les deux chemins d’acquisition.
from objectifs import prendre_avancee
from report import prochaine_manche
from actions import ZERO
base=deepcopy(phase)
base['board']['advTechs'][0]=13
p=base['players'][pid]
p.update(raceId=1, research=[0,4,0,0,0,0,0],fedTiles=[{'fedTokenId':4,'isGreen':1}],
         techs=[dict(techId=t,isActionUsed=0,isCovered=0) for t in (6,7,8)],
         gold=1,ore=1,knowledge=1,power=[0,0,6,0],boosterId=0)
base['income']={pid:[5,1,1,0,[1,2],[],[],0]}
effets={}
analyze(base,effets)
for tid,attendu in [(6,[5,0,1,0,[2]]),(7,[4,1,0,0,[1,2]]),(8,[1,1,1,0,[1,2]])]:
    groupe,effet=next((g,e) for (g,_),e in effets.items() if e['tech']==13 and e['cover']==tid and not e['piste'])
    # Isoler le recouvrement des conversions libres choisies par le classement.
    from conversions import Conversions
    journal_direct={}
    simule,_=appliquer(base,groupe,effet,indice_paiement=0,journal=journal_direct)
    assert journal_direct['paiement']==[] and not any(effet['cout'])
    acquis=prendre_avancee(base,pid,13,tid,0,[0])
    for etat in (acquis,simule):
        assert etat['income'][pid][:5]==attendu
        j=etat['players'][pid]
        assert [j[k] for k in ('gold','ore','knowledge')]==[1,1,1]
        futur=prochaine_manche(etat,pid,0,ZERO)['players'][pid]
        assert [futur[k]-1 for k in ('gold','ore','knowledge')]==attendu[:3]
        assert futur['power'][3]==sum(attendu[4])
        assert j['score']==p['score']+2*compteurs(base,pid)[1]['mines']
    journal_optimise={}
    optimise,_=appliquer(base,groupe,effet,journal=journal_optimise)
    paiements=Conversions(p,True).premiers_paiements(tuple(effet['cout']),effet['vers_gaia'],effet['pierre_gaia'])
    chemin,solde=paiements[journal_optimise['indice_paiement']]
    solde=solde.changer(**effet['gains'])
    j=optimise['players'][pid]
    assert journal_optimise['paiement']==list(chemin)
    assert (j['gold'],j['ore'],j['knowledge'],j['qic'])==(solde.credits,solde.minerai,solde.connaissance,solde.qic)
    assert optimise['income'][pid][:5]==attendu and j['score']==acquis['players'][pid]['score']
    futur=prochaine_manche(optimise,pid,0,ZERO)['players'][pid]
    assert [futur[k]-j[k] for k in ('gold','ore','knowledge')]==attendu[:3]
    print('Recouvrement',tid,': paiement optimisé',journal_optimise['paiement'])
assert base['income'][pid][:5]==[5,1,1,0,[1,2]]
print('Trois technologies de revenu recouvertes : réserves et perception suivante vérifiées.')

# R-158 : un laboratoire déclenche la manche, la tuile acquise et la recherche.
d=deepcopy(position)
p=d['players'][pid]
p.update(gold=15,ore=8)
p['research'][6]=2
d['board']['roundBonus'][d['board']['roundNum']]=13
for avec_bonus_recherche, attendu in [(True,13),(False,11)]:
    p['techs']=[{'techId':22,'isCovered':0,'isActionUsed':0}] if avec_bonus_recherche else []
    actions={}
    analyze(d,actions,ignorer_alliances=True)
    coup=next(e for (g,_),e in actions.items() if g=='Laboratoire' and e['tech']==3 and e['piste']==6)
    sources={'Manche':4,'Technologie 3':7}
    if avec_bonus_recherche:
        sources['Technologie 22']=2
    assert coup['detail_pv']==sources and coup['pv']==attendu
    suite,_=appliquer(d,'Laboratoire',coup)
    assert suite['players'][pid]['score']-p['score']==attendu
    assert suite['players'][pid]['research'][6]==3 and coup['recherche']==4

# V75 : une acquisition offerte n'est pas une action libre et se consomme.
for extension in (False,True):
    d=deepcopy(phase)
    d['board']['config']['lostFleet']=extension
    p=d['players'][pid]
    p.update(raceId=1,techs=[],research=[0,0,0,0,0,0,0],gold=10,ore=5,knowledge=4)
    d['board']['techs']=[1,2,3,6,7,8,4,5,9]
    effets={}
    analyze(d,effets,ignorer_alliances=True)
    coup=next(e for (g,_),e in effets.items() if g=='Technologie' and e['tech']==1)
    autre=next(e for (g,_),e in effets.items() if g=='Technologie' and e['tech']==2)
    avant=deepcopy(d)
    suite,_=appliquer(d,'Technologie',coup)
    assert any(t['techId']==1 for t in suite['players'][pid]['techs'])
    assert appliquer(suite,'Technologie',autre) is None, 'V75 deuxième technologie offerte'
    hors={**d,'gamestate':{**d['gamestate'],'name':'statePlayerTurn'}}
    assert appliquer(hors,'Technologie',coup) is None
    assert appliquer(d,'Technologie',{**coup,'cout':(1,0,0,0,0,0,0)}) is None
    assert appliquer(d,'Technologie',{**coup,'gains':{'minerai':99}}) is None
    assert appliquer(d,'Technologie',coup,indice_paiement=1) is None
    assert d==avant
print('V75 : technologie offerte unique, gratuite et immutabilité.')
