"""Targeted two-action ranking with matched legal trajectories."""
import json
from pathlib import Path
from analyse import analyze
from plans import jouer
from evaluation import Evaluation
from conversions import Reserve
def correction(d,pid):
    m=Evaluation.position(d,pid)
    r=Reserve.joueur(d['players'][pid])
    return m.cycle_reconstituable(r.bols,r.minerai)-m.cycle(r.bols,r.minerai)

# Matched two-action horizon: enumerate the same legal first/second payments
# under both scores, rather than compare plans of different lengths.
from evaluation import composantes_courtes
from comparer_preselection import scenarios
def valeur_etat(d,pid,candidat):
    return sum(composantes_courtes(d,pid).values())+(correction(d,pid) if candidat else 0)
def variantes_legales(d,g,e):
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
for path in ('coup61.json','positions_temoin/briconautes_116.json'):
    source=json.loads(Path(path).read_text())
    for nom,d in scenarios(source):
        pid=str(d['gamestate']['active_player'])
        initial={}
        analyze(d,initial)
        # Compare all artefact roots plus ordinary power and upgrade roots.
        # This is a targeted comparison, not exhaustive global plan ranking.
        racines=[(g,l,e) for (g,l),e in initial.items()
                 if g in ('Artefact','Puissance','Amélioration') and not e['incomplet'] and not e['passe']]
        avant=[valeur_etat(d,pid,c) for c in (False,True)]
        resultats=[]
        for g,l,e in racines:
            for premier in variantes_legales(d,g,e):
                suites={}
                analyze(premier,suites)
                for (g2,l2),e2 in suites.items():
                    if g2 not in ('Artefact','Puissance','Amélioration','Alliance') or e2['passe'] or e2['incomplet']:
                        continue
                    fin=jouer(premier,g2,e2)
                    if fin is None:
                        continue
                    scores=[round(valeur_etat(fin,pid,c)-a,6) for c,a in zip((False,True),avant)]
                    resultats.append(dict(premier=l,suite=l2,paiement=premier['derniere_action']['indice_paiement'],scores=scores))
        if resultats:
            meilleurs=[max(resultats,key=lambda r:r['scores'][i]) for i in (0,1)]
            print('Classement ciblé',json.dumps(dict(position=path,scenario=nom,plans=len(resultats),
                historique=meilleurs[0],candidat=meilleurs[1]),ensure_ascii=False),flush=True)
