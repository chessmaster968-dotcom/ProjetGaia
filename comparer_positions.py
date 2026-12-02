"""Comparer les mêmes exports privés sur deux versions. Usage : python comparer_positions.py export.json ..."""
import json
import sys
from pathlib import Path

from notation import noter
from plans import plans_complets


def resume(position):
    effets={}
    _,notes=noter(position,[],details=effets)
    if position['gamestate']['name']!='statePlayerTurn':
        return {'phase':position['gamestate']['name'],'choix':len(effets),'plans':[]}
    lignes=plans_complets(position,notes,effets=effets)
    lignes.sort(key=lambda l:-l.get('plan',float('-inf')))
    return {'coup':position.get('notifications',{}).get('move_nbr'),'choix':len(lignes),'plans':lignes}


if __name__ == '__main__':
    for fichier in sys.argv[1:]:
        print(json.dumps(resume(json.loads(Path(fichier).read_text())), ensure_ascii=False))
