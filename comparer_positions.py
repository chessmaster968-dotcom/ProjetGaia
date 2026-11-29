"""Comparer les mêmes exports privés sur deux versions. Usage : python comparer_positions.py export.json ..."""
import json
import sys
from pathlib import Path

from notation import noter
from sequences import chercher


def resume(position):
    _, notes = noter(position, [])
    classement = sorted(((n.get('priorite', n['score']), groupe, label)
                         for groupe, choix in notes.items() for label, n in choix.items()), reverse=True)
    arbre = chercher(position, notes)
    return {'coup': position['notifications']['move_nbr'], 'choix': len(classement),
            'premiers': classement[:3], 'positions': arbre['positions'], 'limite': arbre['limite'],
            'suites': [(s['minimum'], s['groupe'], s['coup']) for s in arbre['sequences'][:3]]}


if __name__ == '__main__':
    for fichier in sys.argv[1:]:
        print(json.dumps(resume(json.loads(Path(fichier).read_text())), ensure_ascii=False))
