"""Équivalence et durée de vie de la réutilisation des offres composites."""
from copy import deepcopy
import json
from pathlib import Path
from unittest.mock import patch

import sequences
from analyse import analyze
from sequences import appliquer, offre_composite_valide, reutiliser_offres_composites


def main():
    position=json.loads(Path(__file__).with_name('coup61.json').read_text())
    avant=deepcopy(position)
    effets={}
    analyze(position,effets,ignorer_alliances=True)
    actions=[(g,e) for (g,_),e in effets.items() if g in ('Laboratoire','Artefact')]
    assert len(actions)>2 and len({g for g,_ in actions})==2
    groupe,coup=next((g,e) for g,e in actions if g=='Laboratoire')
    invalide={**coup,'gains':{'credits':99}}
    pid=position['gamestate']['active_player']
    autre=next(j for j in position['players'] if j!=str(pid))
    autre_etat={**position,'gamestate':{**position['gamestate'],'active_player':autre}}
    assert offre_composite_valide(position,groupe,coup)
    assert not offre_composite_valide(autre_etat,groupe,coup)
    assert not offre_composite_valide(position,groupe,invalide)

    attendus=[appliquer(position,g,e) for g,e in actions]
    assert any(r is not None for r in attendus)
    with reutiliser_offres_composites(position):
        assert [appliquer(position,g,e) for g,e in actions]==attendus
        assert appliquer(position,groupe,invalide) is None
    assert position==avant

    with patch.object(sequences,'analyze',wraps=analyze) as produire:
        with reutiliser_offres_composites(position):
            assert all(offre_composite_valide(position,g,e) for g,e in actions)
            assert not offre_composite_valide(position,groupe,invalide)
            assert produire.call_count==1

            # Un état actif différent ne reprend pas les offres du lot initial.
            assert not offre_composite_valide(autre_etat,groupe,coup)
            with reutiliser_offres_composites(autre_etat):
                assert not offre_composite_valide(autre_etat,groupe,coup)
                assert not offre_composite_valide(autre_etat,groupe,coup)
            assert offre_composite_valide(position,groupe,coup)
            assert produire.call_count==3

            # La mutation du même objet, y compris d'une donnée imbriquée,
            # rend les offres précédentes inutilisables.
            joueur=position['players'][str(pid)]
            joueur['hasPassed']=1
            assert not offre_composite_valide(position,groupe,coup)
            position['players'][str(pid)]=deepcopy(avant['players'][str(pid)])
            assert offre_composite_valide(position,groupe,coup)
            assert produire.call_count==5

            position['gamestate']['active_player']=autre
            assert not offre_composite_valide(position,groupe,coup)
            position['gamestate']['active_player']=pid
            assert offre_composite_valide(position,groupe,coup)
            assert produire.call_count==7

        assert offre_composite_valide(position,groupe,coup)
        assert offre_composite_valide(position,groupe,coup)
        assert produire.call_count==9

    opaque={**position,'annexe':object()}
    with patch.object(sequences,'analyze',wraps=analyze) as produire, reutiliser_offres_composites(opaque):
        assert offre_composite_valide(opaque,groupe,coup)
        assert offre_composite_valide(opaque,groupe,coup)
        assert produire.call_count==2

    try:
        with reutiliser_offres_composites(position):
            assert offre_composite_valide(position,groupe,coup)
            raise RuntimeError('Interruption du lot')
    except RuntimeError as erreur:
        assert str(erreur)=='Interruption du lot'
    with patch.object(sequences,'analyze',wraps=analyze) as produire:
        assert offre_composite_valide(position,groupe,coup)
        assert produire.call_count==1
    assert position==avant
    print(f'Offres composites : {len(actions)} rejeux identiques, lots isolés, invalidation et sortie sur interruption vérifiées.')


if __name__=='__main__':
    main()
