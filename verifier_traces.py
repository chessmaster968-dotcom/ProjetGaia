"""Rejouer les décisions identifiées du classement de production."""
import json
import sys
from pathlib import Path

from actions import bilan_joueur, identifiant
from analyse import analyze
from comparer_positions import resume
from plans import LARGEUR, activer, composantes, empreinte, evaluation, jouer, meilleure_action, nouvelle_manche


def rejouer(etat, trace, largeur):
    pid=trace['joueur']
    if etat['board']['roundNum']<trace['manche']:
        etat=nouvelle_manche(etat,list(map(str,etat['passOrder'])))
    etat=activer(etat,pid)
    p=etat['players'][pid]
    if 'tuile_bricolage' in trace:
        t=trace['tuile_bricolage']
        assert t in p['remainingTinkerTokens']
        joueur={**p,'activeTinkerTokenId':t,'remainingTinkerTokens':[x for x in p['remainingTinkerTokens'] if x!=t]}
        etat={**etat,'players':{**etat['players'],pid:joueur}}
    effets={}
    analyze(etat,effets)
    choix=[(g,e) for (g,_),e in effets.items() if identifiant(g,e)==trace['id']]
    assert len(choix)==1,trace
    g,e=choix[0]
    suivant=jouer(etat,g,e,largeur,trace.get('indice_paiement'))
    for k in ('avant','paiement','complements','apres'):
        assert suivant['derniere_action'][k]==trace[k],(trace,k)
    return suivant


def verifier(position):
    empreinte_initiale=empreinte(position)
    resultat=resume(position)
    lignes=resultat['plans']
    assert len({l['id'] for l in lignes})==resultat['choix']
    pid=str(position['gamestate']['active_player'])
    for l in lignes:
        if 'plan' in l:
            assert round(sum(l['composantes'].values()),2)==l['plan']
            assert l['transition']['id']==l['id']
            if l.get('horizon_passage'):
                assert (l['groupe']=='Passer')==('passage_intermediaire' not in l)
                if position['board']['roundNum']<6:
                    assert l['transition_suite']['manche']==position['board']['roundNum']+1
                else:
                    assert l['suite']=='Fin de partie'
    cibles=[next((l for l in lignes if l['groupe']==g and 'plan' in l),None)
            for g in ('Passer','Recherche','Laboratoire','Alliance avec satellites')]
    for l in [lignes[0],*(c for c in cibles if c)]:
        etat=rejouer(position,l['transition'],None)
        traces=[r['transition'] for r in l['reponses']]
        if 'passage_intermediaire' in l:
            passage=l['passage_intermediaire']
            traces.insert(passage['index'],passage['transition'])
        if 'action_intermediaire' in l:
            action=l['action_intermediaire']
            traces.insert(action['index'],action['transition'])
        for trace in traces:
            etat=rejouer(etat,trace,LARGEUR)
        if l['transition_suite']:
            etat=rejouer(etat,l['transition_suite'],LARGEUR)
        assert empreinte(etat)==l['empreinte_finale']
        assert bilan_joueur(etat['players'][pid])==l['fin']
    if position['board']['roundNum']<6:
        effets={}
        analyze(position,effets)
        for (g,l),e in effets.items():
            if e['passe']:
                cloture=jouer(position,g,e)
                assert composantes(position,pid)['booster']==0
                assert composantes(cloture,pid)['booster']>0
                choix=meilleure_action(position,pid,filtre=lambda option:option['passe'])
                assert abs(choix[0]-evaluation(choix[1],pid))<1e-8
                break
    assert empreinte(position)==empreinte_initiale
    return resultat


def verifier_navigation(position,lignes):
    """Régression de l’export 15 : seuil de 4, action encore libre et paiement retenu."""
    effets={}
    analyze(position,effets)
    g,label=next(cle for cle,e in effets.items() if cle[0]=='Recherche' and e['piste']==2)
    ligne=next(l for l in lignes if l['groupe']==g and l['coup']==label)
    direct=jouer(position,g,effets[g,label],indice_paiement=0)['derniere_action']
    assert direct['paiement']==[] and direct['apres']['bols'][3]==4
    suites=ligne['suites_comparees']
    for gain in ('2 minerais','2 connaissances'):
        action=next(v for v in suites if v['coup'].startswith('Puissance · Gagner '+gain+' ·'))
        assert action['paiement']==[] and action['plan']<=ligne['plan']
    action=ligne.get('action_intermediaire')
    if action:
        retenue=next(v for v in suites if v['id']==action['transition']['id'])
        assert retenue['plan']==ligne['plan'] and retenue['paiement']==ligne['transition']['paiement']


if __name__=='__main__':
    navigation='--navigation' in sys.argv[1:]
    for path in [a for a in sys.argv[1:] if a!='--navigation'] or [Path(__file__).with_name('coup61.json')]:
        donnees=json.loads(Path(path).read_text())
        r=verifier(donnees)
        if navigation:
            verifier_navigation(donnees,r['plans'])
        if len(sys.argv)>1:
            print(json.dumps(r,ensure_ascii=False))
        else:
            print('Identifiants, paiements, réponses, score et état final reproduits.')
