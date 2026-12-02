"""Comparer les mêmes exports privés sur deux versions. Usage : python comparer_positions.py export.json ..."""
import json
import argparse
from pathlib import Path

from bga import lire_phase
from notation import noter
from plans import plans_complets


def resume(position,toutes_suites=False):
    position=lire_phase(position)
    effets={}
    _,notes=noter(position,[],details=effets)
    if position['gamestate']['name']!='statePlayerTurn':
        return {'phase':position['gamestate']['name'],'choix':len(effets),'plans':[]}
    lignes=plans_complets(position,notes,effets=effets,toutes_suites=toutes_suites)
    lignes.sort(key=lambda l:-l.get('plan',float('-inf')))
    return {'coup':position.get('notifications',{}).get('move_nbr'),'choix':len(lignes),'plans':lignes}


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--toutes-suites',action='store_true',help='Évaluer chaque action personnelle générée en fin de plan')
    parser.add_argument('exports',nargs='+',type=Path)
    args=parser.parse_args()
    for fichier in args.exports:
        print(json.dumps(resume(json.loads(fichier.read_text()),args.toutes_suites), ensure_ascii=False))
