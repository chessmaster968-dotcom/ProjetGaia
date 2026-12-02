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
def reponse(etat,j):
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
