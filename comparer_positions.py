"""Comparer les mêmes exports privés sur deux versions. Usage : python comparer_positions.py export.json ..."""
import json
import argparse
from math import isfinite
from pathlib import Path
from time import monotonic

from bga import lire_phase
from expansion import MANCHES, departager_expansion
from notation import noter
from plans import plans_complets


def resume(position,toutes_suites=False, *, budget_secondes=None, expansion=False):
    position=lire_phase(position)
    effets={}
    _,notes=noter(position,[],details=effets)
    if position['gamestate']['name']!='statePlayerTurn':
        return {'phase':position['gamestate']['name'],'choix':len(effets),'plans':[]}
    limite = None if budget_secondes is None else monotonic() + budget_secondes
    etats_fin = {} if expansion and position['board']['roundNum'] in MANCHES else None
    lignes=plans_complets(position,notes,effets=effets,toutes_suites=toutes_suites,
                         budget_secondes=budget_secondes,etats_fin=etats_fin)
    lignes.sort(key=lambda l:-l.get('plan',float('-inf')))
    resultat = {'coup':position.get('notifications',{}).get('move_nbr'),'choix':len(lignes),'plans':lignes}
    if expansion:
        resultat['plans'], resultat['essai_expansion'] = departager_expansion(
            position, lignes, etats_fin, lambda: limite is not None and monotonic() >= limite)
    return resultat


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--toutes-suites',action='store_true',help='Évaluer chaque action personnelle générée en fin de plan')
    parser.add_argument('--budget-secondes',type=float,help='Budget commun au classement et à son départage')
    parser.add_argument('--expansion',action='store_true',help='Tester le départage de plans proches par les mines disponibles')
    parser.add_argument('exports',nargs='+',type=Path)
    args=parser.parse_args()
    if args.budget_secondes is not None and (not isfinite(args.budget_secondes) or args.budget_secondes < 0):
        parser.error('Le budget doit être un nombre fini et positif ou nul.')
    for fichier in args.exports:
        resultat = resume(json.loads(fichier.read_text()), args.toutes_suites,
                          budget_secondes=args.budget_secondes, expansion=args.expansion)
        print(json.dumps(resultat, ensure_ascii=False))
