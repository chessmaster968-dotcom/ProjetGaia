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

# Contrats des profils historiques : oracle arithmétique indépendant.
# Même ordre de calcul (et donc même arrondi flottant), malgré les
# coefficients communs. Les menaces et le renoncement restent distincts.
from random import Random
from types import SimpleNamespace
from evaluation import (
    estimation_coup, estimation_urgence, estimation_recherche_adverse,
    estimation_anticipation, estimation_ouverture, estimation_renoncement,
    estimation_initiative, cout_menace_reference, valeur_revenu_reference,
)

rng=Random(17057)
n=0
for _ in range(1200):
    cr,o,k,q,pw,jetons,gaia=(rng.randrange(16) for i in range(7))
    pv,pvf,recherche=(rng.randrange(-5,25) for i in range(3))
    correction=rng.choice((-2.75,-.03,0.,.03,1.25,4.125))
    gains={r:rng.randrange(8) for r in rng.sample(
        ('minerai','credits','connaissance','qic','charge'),rng.randrange(6))}
    passe=rng.choice((False,True))
    prime=rng.choice((0.,.07,1.25,-.375))
    e=dict(cout=(cr,o,k,q,pw,jetons,gaia),pv=pv,pv_fin=pvf,
           recherche=recherche,gains=gains,passe=passe)
    if rng.choice((True,False)):
        e['correction_distance']=correction
    else:
        correction=0
    cout=0.3*cr+0.65*o+0.7*k+q+0.22*pw+0.25*jetons
    attendu=(
        pv+pvf+correction+recherche+prime-.3*cr-.75*o-.8*k-1.1*q-.22*pw-.25*jetons
        +sum(gains.get(r,0)*v for r,v in [('minerai',.75),('credits',.3),('connaissance',.8),('qic',1.1)]),
        pv+recherche+(pvf+correction)-cout+0.4*sum(gains.values()),
        0 if passe else pv+(pvf+correction)+recherche-cout+0.4*sum(gains.values()),
        pv+(pvf+correction)+recherche-.3*cr-.75*o-.8*k-1.1*q-.22*pw-.25*jetons+.4*sum(gains.values()),
        pv+(pvf+correction)+recherche-.3*cr-.75*o-.8*k-1.1*q,
        pv+(pvf+correction)+recherche+.4*sum(gains.values())-.3*cr-.75*o-.8*k-1.1*q-.3*pw-.25*jetons,
        pv+pvf+correction+recherche+.4*sum(gains.values())-.3*cr-.75*o-.8*k,
        cout,
        sum(v*c for v,c in zip((cr,o,k,q),(.3,.75,.8,1.1))),
        .3*cr+.75*o+.8*k+1.1*q,
    )
    reserve=SimpleNamespace(credits=cr,minerai=o,connaissance=k,qic=q)
    calcule=(
        estimation_coup(e,prime),estimation_urgence(e),estimation_recherche_adverse(e),
        estimation_anticipation(e),estimation_ouverture(e),estimation_renoncement(e),
        estimation_initiative(e),cout_menace_reference(e),
        valeur_revenu_reference((cr,o,k,q,pw,jetons,gaia)),
        Evaluation(3,1,0,0,0).ressources_reference(reserve),
    )
    # Aucun arrondi ni tolérance : les scores flottants et leurs types
    # historiques sont conservés, y compris le zéro entier du passage.
    assert calcule==attendu and tuple(map(type,calcule))==tuple(map(type,attendu)),(e,calcule,attendu)
    n+=len(attendu)
print('Profils historiques :',n,'égalités exactes, coûts, gains, passage et correction distance.')
