"""Capture de référence exécutée dans un processus isolé.
Ne pas importer ce module depuis le moteur : c'est un outil de validation.
"""
import json
import sys
from pathlib import Path
from analyse import analyze
from notation import noter
from evaluation import composantes
from plans import jouer, meilleure_action
from actions import identifiant

def canonique(obj):
    if isinstance(obj,dict):
        return {str(k):canonique(v) for k,v in obj.items()}
    if isinstance(obj,(set,frozenset)):
        return sorted((canonique(v) for v in obj),key=lambda v:json.dumps(v,sort_keys=True))
    if isinstance(obj,(tuple,list)):
        return [canonique(v) for v in obj]
    return obj

def capturer(position):
    pid=str(position['gamestate']['active_player'])
    effets={}
    analyze(position,effets)
    _,notes=noter(position,[],rapide=True,details=effets)
    lignes=[]
    for (g,l),e in effets.items():
        note=notes.get(g,{}).get(l)
        lignes.append(dict(groupe=g,libelle=l,id=identifiant(g,e),effet=e,note=note))
    classement=sorted((x for x in lignes if x['note'] is not None),
        key=lambda x:(-x['note'].get('priorite',x['note']['score']),x['id'],x['libelle']))
    transitions=[]
    for ligne in classement[:5]:
        g,l=ligne['groupe'],ligne['libelle']
        fin=jouer(position,g,effets[g,l])
        if fin is None:
            transitions.append([ligne['id'],None])
        else:
            transitions.append([ligne['id'],{k:fin[k] for k in ('players','board','map','gamestate')},
                                composantes(fin,pid)])
    choix=meilleure_action(position,pid)
    return canonique(dict(composantes=composantes(position,pid),coups=lignes,
        classement=[(x['id'],x['libelle']) for x in classement],transitions=transitions,
        choix_suite=None if choix is None else [choix[0],choix[2],choix[1].get('derniere_action')]))

if __name__=='__main__':
    source=Path(sys.argv[1])
    print(json.dumps(capturer(json.loads(source.read_text())),sort_keys=True,ensure_ascii=False))
