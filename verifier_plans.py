"""Rejeu de deux tours personnels et contrôle de l’ordre des réponses."""
import json
from pathlib import Path
from unittest.mock import patch
from plans import activer, jouer, simuler, nouvelle_manche
from analyse import analyze
from boosters import points_passage

position=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=str(position['gamestate']['active_player'])
ordre=[str(j) for j in (position.get('playerorder') or position.get('playerList') or position['players'])]
autres=ordre[ordre.index(pid)+1:]+ordre[:ordre.index(pid)]
effets={}
analyze(position,effets)
g,l=next(cle for cle,e in effets.items() if not e['passe'] and jouer(position,cle[0],e))
apres=jouer(position,g,effets[g,l])
vus=[]
def reponse(etat,j,**options):
    assert etat.get('trace',[])==vus
    vus.append(j)
    return 0,{**activer(etat,j),'trace':list(vus)},j
with patch('plans.meilleure_action',reponse):
    plan=simuler(position,pid,apres,False)
assert vus==[j for j in autres if not apres['players'][j].get('hasPassed')]+[pid]
assert len(plan['reponses'])==len(vus)-1 and plan['suite']==pid
# Passage déjà payé. Le nouveau booster et les technologies ne le repaient pas.
position['income']={j:[0,0,0,0,[],[],[],1] for j in position['players']}
j=position['players'][pid]
passe=next(e for (g,l),e in effets.items() if e['passe'] and e['booster_suivant'])
fin=jouer(position,'Passer',passe)
ouverture=nouvelle_manche(fin,[pid])
assert ouverture['players'][pid]['score']==j['score']+passe['pv']+1
assert ouverture['board']['roundNum']==position['board']['roundNum']+1
# Un adversaire déjà passé joue avant nous à l'ouverture, les autres après.
fin['passOrder']=[int(autres[0]),int(pid),int(autres[1])]
fin['players']={j:{**p,'hasPassed':1} for j,p in fin['players'].items()}
vus.clear()
with patch('plans.meilleure_action',reponse):
    plan=simuler(position,pid,fin,True)
assert vus==[autres[0],pid] and plan['reponses'][0]['manche']==3
fin['board']={**fin['board'],'roundNum':6}
assert simuler(position,pid,fin,True)['suite']=='Fin de partie'
print('Réponses successives, ordre après passage, revenus, score du booster et dernière manche vérifiés.')

# Sur l'export 14, confronter le calendrier des deux plans à horizon égal.
import sys
if len(sys.argv)>1:
    from plans import plans_complets
    donnees=json.loads(Path(sys.argv[1]).read_text())
    lignes=plans_complets(donnees,{})
    bilan=next(l['comparaison_report'] for l in lignes if l.get('comparaison_report'))
    assert bilan['report']['suite'].startswith('Alliance') and bilan['report']['booster']
    assert bilan['maintenant']['suite'] and bilan['maintenant']['booster']
    stocks=[l['puissance_alliance'] for l in lignes if 'puissance_alliance' in l]
    assert any(p['bols']==[0,0,2] and p['acces'][0]==5 for p in stocks)
    assert any(p['bols']==[2,0,2] and p['acces'][0]==4 for p in stocks)

# Sur le coup témoin, vérifier le meilleur choix large contre une énumération indépendante.
from plans import LARGEUR, evaluation, meilleure_action
from actions import identifiant
temoin=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=str(temoin['gamestate']['active_player'])
effets={}
analyze(temoin,effets)
oracle={}
for (g,l),e in effets.items():
    fin=jouer(temoin,g,e,LARGEUR)
    if fin is not None:
        oracle[identifiant(g,e)]=evaluation(fin,pid)
def explorer(position,large,filtre=None):
    couverture=dict(generees=0,essayees=0,simulees=0)
    variantes=[]
    choix=meilleure_action(position,pid,filtre=filtre,alternatives=variantes,toutes=large,couverture=couverture)
    return choix,couverture,variantes
rapide,cr,_=explorer(temoin,False)
large,cl,variantes=explorer(temoin,True)
assert cr['essayees']<cr['generees']==len(effets) and len(effets)>12
assert cl==dict(generees=len(effets),essayees=len(effets),simulees=len(oracle))
assert {s['derniere_action']['id']:v for v,s,_ in variantes}==oracle
assert large[0]==max(oracle.values())>=rapide[0]
passe,mesure,_=explorer(temoin,True,lambda e:e['passe'])
assert passe and mesure['essayees']==mesure['generees']==sum(e['passe'] for e in effets.values())
# Le bonus de bricolage est un choix préalable : chaque paire tuile/action compte.
from copy import deepcopy
brico=deepcopy(temoin)
brico['players'][pid].update(raceId=15,terraBoard=[1,2,3],activeTinkerTokenId=0,remainingTinkerTokens=[1,2])
_,mesure,variantes=explorer(brico,True,lambda e:e['passe'])
assert {s['derniere_action']['tuile_bricolage'] for _,s,_ in variantes}=={1,2}
assert mesure['essayees']==mesure['generees']==mesure['simulees']==len(variantes)
print('Suites rapides et élargies, comptage, filtre et choix des Briconautes vérifiés.')

# R-205 : valeurs texte de BGA et dernier passage à la limite du nombre de réponses.
from copy import deepcopy
from evaluation import composantes
from objectifs import objectifs_fin
d=deepcopy(position)
d['board']['roundNum']=6
p=d['players'][pid]
p['boosterId']=7
p['hasPassed']=0
attendu=composantes(d,pid)
assert points_passage(d,pid)>0
for faux in ('0','false',False):
    p['hasPassed']=faux
    assert composantes(d,pid)==attendu
choix={}
analyze(d,choix,ignorer_alliances=True)
passe=next(e for (g,_),e in choix.items() if g=='Passer')
fin=jouer(d,'Passer',passe)
rival=autres[0]
fin['players']={j:{**p,'hasPassed':int(j!=rival)} for j,p in fin['players'].items()}
def tour_final(etat,j):
    n=etat.get('tours',0)+1
    return 0,{**etat,'tours':n,'players':{**etat['players'],j:{**etat['players'][j],'hasPassed':n==32}}},'Réponse'
with patch('plans.meilleure_action',tour_final):
    plan=simuler(d,pid,fin,True)
assert len(plan['reponses'])==32 and plan['suite']=='Fin de partie'
f=plan['decompte_final']
assert f['pv']==p['score']+passe['pv'] and f['recherche']==4*sum(max(0,n-2) for n in p['research'][1:])
assert f['objectifs']==sum(o['pv'][pid] for o in objectifs_fin(fin))
# R-156 : le dernier satellite adverse rompt une égalité après notre passage.
sat=deepcopy(fin)
sat['board']['endGameBonus']=[6,8]
hexes=[h for row in sat['map'].values() for h in row.values()]
for h in hexes:
    h['buildings']=[b for b in h['buildings'] if b['buildingId'] not in (1,3)]
def dernier_satellite(etat,j):
    sortie=deepcopy(etat)
    cible=next(h for row in sortie['map'].values() for h in row.values() if not h['buildings'])
    cible['buildings'].append(dict(playerId=int(j),buildingId=1))
    sortie['players'][j]['hasPassed']=1
    return 0,sortie,'Dernier satellite adverse et passage'
with patch('plans.meilleure_action',dernier_satellite):
    score=simuler(d,pid,sat,True)['decompte_final']
detail=score['detail_objectifs']
assert detail[0]['compteur']==0 and detail[0]['rang']==2 and detail[0]['ex_aequo']
assert detail[0]['pv']==9 and score['objectifs']==sum(o['pv'] for o in detail)


def verifier_conversions_dernier_passage():
    # Base p. 16–18 : la charge passive reste possible après le dernier
    # passage, les conversions sont réservées au tour du joueur.
    depart = deepcopy(position)
    depart['board']['roundNum'] = 6
    depart['gamestate'].update(name='statePlayerTurn', active_player='1', args=[])
    depart['players']['1'].update(raceId=1, score=20, gold=2, ore=0,
                                 knowledge=0, qic=0, power=[0, 0, 1, 0], hasPassed=0)
    depart['players']['2'].update(hasPassed=0, gold=20, ore=12, qic=8)
    depart['players']['3']['hasPassed'] = 1
    origine = deepcopy(depart)

    def passer(etat):
        offres = {}
        analyze(etat, offres, passage_seul=True)
        offre = next(e for (g, _), e in offres.items() if g == 'Passer')
        return jouer(etat, 'Passer', offre, indice_paiement=0)

    apres_passage = passer(depart)
    tour_rival = activer(apres_passage, '2')
    offres = {}
    analyze(tour_rival, offres, ignorer_alliances=True)
    (groupe, libelle), mine = next(
        (cle, e) for cle, e in offres.items()
        if cle[0] == 'Mine ordinaire' and e['construction'][0] == (1, -4))
    apres_mine = jouer(tour_rival, groupe, mine)
    fin = passer(apres_mine)

    with patch('plans.meilleure_action', side_effect=[
        (0, apres_mine, libelle), (0, fin, 'Passer'),
    ]):
        plan = simuler(depart, '1', apres_passage, True)
    assert plan['fin']['bols'] == [0, 0, 0, 1]
    assert plan['decompte_final']['ressources'] == 0, plan['decompte_final']
    assert plan['composantes']['ressources'] == 0
    assert depart == origine

    # La même puissance, disponible à temps, peut être convertie avant de passer.
    depart['players']['1']['power'] = [0, 0, 0, 1]
    depart['players']['2']['hasPassed'] = 1
    origine = deepcopy(depart)
    plan = simuler(depart, '1', passer(depart), True)
    assert plan['decompte_final']['ressources'] == 1
    assert depart == origine


verifier_conversions_dernier_passage()
print('R-061 : charge passive conservée et dernière occasion de conversion vérifiée.')
