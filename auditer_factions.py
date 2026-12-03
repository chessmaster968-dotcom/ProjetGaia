"""Inventorier les factions présentes et celles analysées au trait dans les exports fournis."""
import argparse
import json
from hashlib import sha256
from pathlib import Path

from analyse import analyze
from bga import lire_phase
from factions import a_passe
from factions import NAMES


def inventorier(fichiers):
    vus=set()
    presentes=set()
    au_trait=set()
    autres_phases=0
    for fichier in fichiers:
        d=json.loads(fichier.read_text())
        d=lire_phase(d)
        # Ignorer métadonnées et ordre des clés dans les copies d'un même instantané.
        cle=[d.get(k) for k in ('players','map','board','gamestate','income','passOrder','notifications')]
        empreinte=sha256(json.dumps(cle,sort_keys=True).encode()).digest()
        if empreinte in vus:
            continue
        vus.add(empreinte)
        presentes.update(int(p['raceId']) for p in d['players'].values() if p.get('raceId'))
        choix=analyze(d)
        if d['gamestate']['name']=='statePlayerTurn':
            p=d['players'][str(d['gamestate']['active_player'])]
            if a_passe(p):
                continue
            if not choix:
                raise ValueError(f'{fichier.name} : tour sans choix')
            au_trait.add(int(p['raceId']))
        else:
            autres_phases+=1
    return dict(exports=len(vus),autres_phases=autres_phases,
                presentes=[NAMES[i] for i in sorted(presentes)],
                au_trait=[NAMES[i] for i in sorted(au_trait)],
                absentes=[nom for i,nom in enumerate(NAMES) if i and i not in presentes])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('exports',nargs='+',type=Path)
    print(json.dumps(inventorier(parser.parse_args().exports),ensure_ascii=False,indent=2))
