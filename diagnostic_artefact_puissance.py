"""Reproduce the rare-ore anomaly without the full regression campaign."""
import json
from pathlib import Path
from analyse import analyze
from plans import jouer
from evaluation import Evaluation, composantes_courtes
from conversions import Reserve

position=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=str(position['gamestate']['active_player'])
position['players'][pid]['ore']=1
def actions(d):
    effets={}
    analyze(d,effets)
    return effets
def bilan(d):
    modele=Evaluation.position(d,pid)
    r=Reserve.joueur(d['players'][pid])
    return dict(ressources=dict(credits=r.credits,minerai=r.minerai,connaissance=r.connaissance,qic=r.qic),
                bols=vars(r.bols),resilience=modele.resilience_puissance(r.bols),
                cycle=modele.cycle(r.bols,r.minerai),revenu=dict(charge=modele.charge,nouveaux=modele.nouveaux,directs=modele.directs),
                composantes=composantes_courtes(d,pid))
def variantes(d,g,e):
    fin=jouer(d,g,e)
    if fin is None:
        return
    yield fin
    trace=fin['derniere_action']
    for i in range(trace['nombre_paiements']):
        if i!=trace['indice_paiement']:
            autre=jouer(d,g,e,indice_paiement=i)
            if autre is not None:
                yield autre
g,l=next(cle for cle in actions(position) if cle[0]=='Amélioration' and cle[1].startswith('Comptoir (4, -7)'))
e=actions(position)[g,l]
print('Etat initial',json.dumps(bilan(position),ensure_ascii=False),flush=True)
for premier in variantes(position,g,e):
    print('Premier paiement',json.dumps({'trace':premier['derniere_action'],'bilan':bilan(premier)},ensure_ascii=False),flush=True)
    for (g2,l2),e2 in actions(premier).items():
        if not (g2=='Artefact' and 'artefact 10' in l2 or g2=='Puissance' and 'Gagner 7 crédits' in l2):
            continue
        for fin in variantes(premier,g2,e2):
            avant=bilan(premier)
            apres=bilan(fin)
            print('Suite',json.dumps(dict(coup=l2,cout=e2['cout'],trace=fin['derniere_action'],
                   delta={k:apres['composantes'][k]-v for k,v in avant['composantes'].items()},bilan=apres),ensure_ascii=False),flush=True)
