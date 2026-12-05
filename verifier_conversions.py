"""Régressions sur les conversions intermédiaires et les réserves alternatives."""
import json
from pathlib import Path
from analyse import analyze
from conversions import Conversions
from factions import payment_solver

d=json.loads(Path(__file__).with_name('coup61.json').read_text())
p=d['players']['1']
p.update(raceId=10,gold=2,ore=0,qic=0,knowledge=0,power=[0]*4,numAvailGaiaformers=1)
mine=(2,1,0,0,0,0,0)
assert payment_solver(p,True)(*mine)==('gaiaformeur vers Gaia pour 1 QIC','1 QIC → 1 minerai')
# Une véritable cible de mine accessible par l'entrée principale.
voisin=next(h for row in d['map'].values() for h in row.values()
            if h['planetType'] in range(1,8) and not h['buildings'])
voisin['planetType']=3
p['research'][2]=5
from analyse import distance
origine_mine=next(h for row in d['map'].values() for h in row.values()
                  if any(b['playerId']==1 and b['buildingId']>=4 for b in h['buildings']))
voisin['q'],voisin['r']=origine_mine['q']+1,origine_mine['r']
assert any('gaiaformeur vers Gaia' in prep for _,_,prep in analyze(d)['Mine ordinaire'])
assert not list(Conversions(p,True).paiements((2,1,0,0,0,0,1)))
p.update(raceId=1,qic=1,power=[0,0,0,3])
options=list(Conversions(p,False).paiements(mine))
assert len({fin for _,fin in options})==len(options)
assert any(fin.qic==0 and fin.bols.iii==3 for _,fin in options)
assert any(fin.qic==1 and fin.bols.iii==0 for _,fin in options)
# Hadsch Hallas : connaissance → crédits → QIC.
p.update(raceId=7,gold=0,knowledge=4,qic=0,power=[0]*4)
assert payment_solver(p,False)(0,0,0,1,0,0)
p.update(raceId=5,knowledge=0,race5brainstonePos=3)
assert payment_solver(p,False)(3,0,0,0,0,0)
# Une dépense groupée des Nevlas suffit à produire deux minerais.
p.update(raceId=13,race5brainstonePos=-1,power=[0,0,0,3])
assert payment_solver(p,False)(0,2,0,0,0,0)
p.update(raceId=3,ore=1,power=[0]*4)
assert payment_solver(p,True)(0,0,0,0,1,0)
assert payment_solver(p,False)(0,0,0,0,1,0) is None
# Vérifier les cinq choix supplémentaires sur le coup témoin.
temoin=json.loads(Path(__file__).with_name('coup61.json').read_text())
r=analyze(temoin)
assert len(r['Mine via le Crépuscule'])==17 and sum(map(len,r.values()))==86
print('Conversions en chaîne, paiements alternatifs et 86 choix du coup témoin vérifiés.')

# La décision après l'action principale n'ouvre pas un deuxième tour.
temoin['gamestate']['name']='stateConvert'
choix=analyze(temoin)
assert set(choix)=={'Fin de tour'}
assert any(nom=='Terminer le tour' for nom,_,_ in choix['Fin de tour'])
assert any('III vers Gaia' in nom for nom,_,_ in choix['Fin de tour'])
assert any('6 PV de protoplanète' in nom for lignes in r.values() for nom,_,_ in lignes)

# Conversions de fin de partie, avec réserves pleines et pouvoirs de faction.
from evaluation import Evaluation
from conversions import Reserve
from puissance import Bols
def fin(c,o,k,q,bols,race=1,institut=False,gaiaformeurs=0):
    modele=Evaluation(6,2 if race==13 and institut else 1,0,0,0,race,institut,True)
    return modele.ressources(Reserve(c,o,k,q,bols,gaiaformeurs))
assert fin(0,0,0,0,Bols(0,0,4,1))==1
assert fin(0,0,0,0,Bols(0,0,1,0,2),5)==1
assert fin(0,0,0,0,Bols(0,0,0,0,0),5)==0
assert fin(0,0,0,1,Bols(0,0,0,0),10,gaiaformeurs=2)==1
assert fin(30,15,0,12,Bols(0,0,0,0))==15
assert fin(30,15,0,12,Bols(0,0,0,0),3)==16
assert fin(30,15,0,12,Bols(0,0,0,0),7,True)==16
assert fin(30,15,0,0,Bols(0,0,0,3),13,True)==16
assert fin(0,0,0,0,Bols(0,0,0,3),13,True)==2
assert fin(30,15,15,50,Bols(0,0,0,12))==20

# R-204 : les sept composantes du coût, au seuil et en dessous, sans autre réserve.
from copy import deepcopy
for i in range(7):
    joueur=deepcopy(temoin['players']['1'])
    joueur.update(raceId=1,gold=0,ore=0,knowledge=0,qic=0,power=[0]*4,
                  numAvailGaiaformers=0,race5brainstonePos=-1)
    cout=tuple(int(j==i) for j in range(7))
    assert not list(Conversions(joueur,True).paiements(cout))
    if i in (4,5):
        joueur['power'][3 if i==4 else 1]=1
    else:
        joueur[('gold','ore','knowledge','qic',None,None,'numAvailGaiaformers')[i]]=1
    assert next(Conversions(joueur,True).paiements(cout))[0]==()

# Un seul QIC peut donner un minerai ou un crédit, pas les deux simultanément.
from sequences import appliquer
position=deepcopy(temoin)
position['gamestate']['name']='statePlayerTurn'
p=position['players']['1']
p.update(raceId=1,gold=0,ore=0,knowledge=0,qic=2,power=[0]*4)
cout=(1,1,0,0,0,0,0)
assert Conversions(p,True).temoin(cout,False)
p['qic']=1
assert not Conversions(p,True).temoin(cout,False)
# Un coup autrefois payable est revérifié au moment de la simulation.
p['knowledge']=4
choix={}
analyze(position,choix,ignorer_alliances=True)
rech=next(e for (g,_),e in choix.items() if g=='Recherche')
assert appliquer(position,'Recherche',rech)
p['knowledge']=3
assert not appliquer(position,'Recherche',rech)
assert not analyze(position,ignorer_alliances=True).get('Recherche')


# Performance : une transition ne dépend pas de la réserve initiale.
# Comparer ordre, libellés et états complets, y compris les bols et Gaia.
from dataclasses import replace
for race in (1,3,5,7,10,13,14,15):
    joueur=deepcopy(temoin['players']['1'])
    joueur.update(raceId=race,gold=7,ore=2,knowledge=2,qic=1,
                  power=[0,2,4,3],race5brainstonePos=2 if race==5 else -1)
    moteur=Conversions(joueur,True)
    courant=moteur.depart
    autre=moteur._replace(depart=replace(courant,credits=3))
    attendu=tuple(moteur.transitions_brutes(courant))
    assert tuple(moteur.transitions(courant))==attendu
    hits=moteur.transitions_cache.cache_info().hits
    assert tuple(autre.transitions(courant))==attendu
    assert moteur.transitions_cache.cache_info().hits==hits+1
    for cout in ((1,1,0,0,0,0,0),(0,0,0,0,4,0,0),(0,0,0,0,0,2,0)):
        for garder in (False,True):
            premier=next(moteur.parcours(cout,garder_pierre=garder),None)
            assert moteur.temoin(cout,garder)==(None if premier is None else (premier[0],premier[1].bols))
print('Cache mutualisé et témoin direct : équivalence sur huit factions.')


# Coup 51 : l'élagage des Hadsch Hallas doit préserver les paiements
# et leur ordre exact, y compris les conversions via un QIC excédentaire.
from collections import deque
from random import Random
from conversions import ECHEANCE_CALCUL, BudgetCalculAtteint, verifier_budget
from unittest.mock import patch

def possible_hallas_reference(m,s,cout):
    c,o,k,q,pw,tokens,g=cout
    b=s.bols
    if s.gaiaformeurs<g or max(c-30,o-15,k-15)>0:
        return False
    potentiel=b.iii+b.ii//2+s.excedent
    if b.pierre==3 or (b.pierre==2 and b.ii):
        potentiel+=3
    if potentiel<pw:
        return False
    monnaie=potentiel-pw+s.credits+s.connaissance+s.minerai+s.qic
    return (q<=s.qic+monnaie//4
            and o<=s.minerai+max(0,s.qic-q)+monnaie//3
            and k<=s.connaissance+monnaie//4
            and tokens<=b.i+b.ii+b.iii+int(b.pierre>0)+s.minerai+s.qic+monnaie//3
            and c<=s.credits+s.minerai+s.qic+s.connaissance+potentiel)

def paiements_hallas_reference(m,cout,gaia=False):
    file=deque([(m.depart,())])
    vus={m.depart}
    soldes=set()
    while file:
        s,chemin=file.popleft()
        if not possible_hallas_reference(m,s,cout):
            continue
        for fin in m.issues(s,cout,gaia):
            if fin not in soldes:
                soldes.add(fin)
                yield chemin,fin
        for nom,suivant in m.transitions_brutes(s):
            if suivant not in vus:
                vus.add(suivant)
                file.append((suivant,chemin+(nom,)))

aleatoire=Random(51)
for i in range(160):
    joueur=deepcopy(temoin['players']['1'])
    joueur.update(raceId=7,gold=aleatoire.randrange(8),ore=aleatoire.randrange(3),
                  knowledge=aleatoire.randrange(3),qic=aleatoire.randrange(3),
                  power=[0,aleatoire.randrange(2),aleatoire.randrange(4),aleatoire.randrange(4)],
                  numAvailGaiaformers=1,race5brainstonePos=-1)
    joueur['buildings']['9']=0
    m=Conversions(joueur,True)
    cout=tuple(aleatoire.randrange(n) for n in (8,4,4,3,4,4,2))
    gaia=bool(i%2)
    ancien=list(paiements_hallas_reference(m,cout,gaia))
    nouveau=list(m.paiements(cout,gaia))
    assert nouveau==ancien, ('Coup 51 : paiement ou ordre modifié',i,cout,len(ancien),len(nouveau))
print('Coup 51 : 160 comparaisons exhaustives de paiements Hadsch Hallas, ordre et soldes identiques.')

# Une interruption ne doit ni fabriquer un résultat ni empoisonner le cache.
m=Conversions(joueur,True)
jeton=ECHEANCE_CALCUL.set(-1)
try:
    try:
        next(m.parcours((0,0,0,0,0,0,0)))
    except BudgetCalculAtteint:
        pass
    else:
        raise AssertionError('Coup 51 : recherche non interruptible')
finally:
    ECHEANCE_CALCUL.reset(jeton)
assert next(m.parcours((0,0,0,0,0,0,0)))[0]==()

# Comparaison du passage : si le budget expire au milieu du recalcul,
# ne jamais mélanger des scores calculés à des horizons différents.
import plans
horloge=[0]
def temps():
    return horloge[0]
def faux_jouer(etat,g,e,limite_placement=None,indice_paiement=None):
    return {'board':{'groupe':g},'derniere_action':{'indice_paiement':0,
             'nombre_paiements':1,'paiement':[]}}
def faux_simuler(position,pid,apres,terminal,**kwargs):
    g=apres['board']['groupe']
    if kwargs.get('comparer_passage'):
        if g=='Action B':
            horloge[0]=76
            verifier_budget()
        return {'plan':100}
    return {'plan':{'Passer':12,'Action A':11,'Action B':10}[g]}
effets_test={(g,g):{'passe':g=='Passer','cout':(0,)*7,'alliance':False}
             for g in ('Passer','Action A','Action B')}
position_test={'gamestate':{'active_player':'1'},'players':{'1':{}},'board':{'roundNum':2}}
notes_test={g:{g:{'score':n}} for g,n in (('Passer',12),('Action A',11),('Action B',10))}
emissions=[]
with patch.object(plans,'monotonic',temps), patch('conversions.monotonic',temps), \
     patch.object(plans,'jouer',faux_jouer), patch.object(plans,'simuler',faux_simuler), \
     patch.object(plans,'gain_bricolage_expirant',lambda *a:0), \
     patch.object(plans,'decision_strategique',lambda g,l,e:{'signature':g}), \
     patch.object(plans,'identifiant',lambda g,e:g):
    lignes=plans.plans_complets(position_test,notes_test,
        lambda l,i,n:emissions.append(dict(l)),effets_test,budget_secondes=75)
assert [l['plan'] for l in lignes]==[12,11,10]
assert all(l.get('comparaison_passage_interrompue') and l.get('budget_atteint') for l in lignes)
assert all(not l.get('horizon_passage') for l in emissions)
assert ECHEANCE_CALCUL.get() is None
print('Coup 51 : budget propagé, réinitialisé et comparaison du passage atomique.')


# Le cache de réponse est local au calcul, n'amalgame pas les
# historiques distincts et ne partage pas les états mutables.
from unittest.mock import patch
import plans
etat={'players':{},'map':{},'board':{},'gamestate':{},'derniere_action':{'paiement':['A']}}
appels=[]
def calcul(*args):
    appels.append(1)
    return (3,{'test':[1]},'Action')
jeton=plans.CACHE_REPONSES.set({})
try:
    with patch.object(plans,'_meilleure_action',calcul):
        a=plans.meilleure_action(etat,'1')
        a[1]['test'].append(2)
        b=plans.meilleure_action(etat,'1')
        assert b[1]['test']==[1] and len(appels)==1
        plans.meilleure_action({**etat,'derniere_action':{'paiement':['B']}},'1')
        plans.meilleure_action(etat,'2')
        plans.meilleure_action(etat,'1',toutes=True)
        plans.meilleure_action(etat,'1',alternatives=[])
        assert len(appels)==5
finally:
    plans.CACHE_REPONSES.reset(jeton)
assert plans.CACHE_REPONSES.get() is None
print('Coup 51 : cache des réponses isolé, historique, joueur, mode et copies vérifiés.')
