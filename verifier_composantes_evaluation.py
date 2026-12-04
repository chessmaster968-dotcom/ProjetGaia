"""Contrat des composantes nommées : préserver la valeur historique et le décompte."""
import json
from pathlib import Path
from math import isclose
from evaluation import (
    COMPOSANTES_COURTES, COMPOSANTES_COMPLETES, composantes_detaillees,
    composantes_courtes, composantes, valeur, evaluation,
    valeur_action_academie, potentiel_flotte, Evaluation,
)
from objectifs import objectifs_fin

racine=Path(__file__).parent
for nom in ('coup61.json','positions_temoin/briconautes_116.json'):
    etat=json.loads((racine/nom).read_text(encoding='utf-8'))
    for pid in etat['players']:
        p=etat['players'][pid]
        manche=etat['board']['roundNum']
        d=composantes_detaillees(etat,pid)
        c=composantes_courtes(etat,pid)
        complet=composantes(etat,pid)
        assert tuple(c)==COMPOSANTES_COURTES
        assert tuple(complet)==COMPOSANTES_COMPLETES
        assert tuple(c.values())==valeur(etat,pid)
        assert sum(complet.values())==evaluation(etat,pid)
        assert d['academies']==valeur_action_academie(p,manche)
        assert d['flotte']==potentiel_flotte(etat,pid)
        assert d['technologies']==sum(Evaluation.position(etat,pid).revenu_technologie(t['techId'])
                                       for t in p['techs'] if not t.get('isCovered'))
        assert c['technologies']==d['technologies']+(d['academies']+d['flotte'])
        assert all(c[k]==d[k] for k in COMPOSANTES_COURTES if k!='technologies')
        assert isclose(sum(c.values()),sum(d.values()),rel_tol=0,abs_tol=1e-10)
        final=composantes_detaillees(etat,pid,objectifs_fin(etat))
        assert final['academies']==final['flotte']==0
    print(nom,': profils, options et agrégation historique conformes')
