"""Exact differential snapshots of synthetic alliance and placement witnesses.
Fixtures and capture helpers are identical across isolated engine worktrees.
"""
import contextlib
import io
import json
import sys
from copy import deepcopy
from unittest.mock import patch
from capturer_notation import canonique
from notation import noter
from sequences import appliquer

def capture(d, famille):
    initial=deepcopy(d)
    effets={}
    _,notes=noter(d,[],details=effets,rapide=True)
    lignes=[]
    for (g,l),e in effets.items():
        if not (e['alliance'] if famille=='alliance' else g=='Planète perdue'):
            continue
        note=notes.get(g,{}).get(l)
        resultat=appliquer(d,g,e)
        assert d==initial, 'Mutation du témoin'
        lignes.append(dict(groupe=g,libelle=l,effet=e,note=note,rejeu=resultat))
    assert lignes and all(x['rejeu'] is not None for x in lignes), famille
    assert any(x['note'] is not None for x in lignes), ('Aucun score',famille)
    classement=sorted((x for x in lignes if x['note'] is not None),
        key=lambda x:(-x['note'].get('priorite',x['note']['score']),x['groupe'],x['libelle']))
    return dict(coups=lignes,classement=[(x['groupe'],x['libelle']) for x in classement],
                notes=len(classement),rejeux=len(lignes))

def main():
    mode=sys.argv[1]
    # Les modules de témoins exécutent aussi leurs assertions indépendantes.
    # Leur texte ne fait pas partie de la capture canonique.
    with contextlib.redirect_stdout(io.StringIO()):
        if mode=='alliances':
            from verifier_rejeu_alliances_refonte import position
            cas={'sans_satellite':position({(0,-1):4,(0,0):9,(1,0):7}),
                 'avec_satellites':position({(0,-1):4,(0,0):9,(4,0):7}),
                 'ivits':position({(0,-1):4,(0,0):9,(4,0):7},8)}
            famille='alliance'
        elif mode=='placement':
            from verifier_rejeu_phases_refonte import position
            d=position()
            d['gamestate']['name']='statePlaceLost'
            cas={'planete_perdue':d}
            famille='placement'
        else:
            raise ValueError(mode)
    with patch('time.monotonic',return_value=0.), patch('sequences.monotonic',return_value=0.):
        resultat={k:capture(d,famille) for k,d in cas.items()}
    print(json.dumps(canonique(resultat),sort_keys=True,ensure_ascii=False,
                     separators=(',',':'),allow_nan=False))

if __name__=='__main__':
    main()
