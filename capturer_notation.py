"""Capture de référence exécutée dans un processus isolé.
Ne pas importer ce module depuis le moteur : c'est un outil de validation.
"""
import json
import sys
from pathlib import Path
from dataclasses import fields, is_dataclass
from unittest.mock import patch
from sequences import chercher, anticiper
from bga import lire_phase
from notation import noter
from evaluation import composantes
from plans import jouer, meilleure_action, simuler
from actions import identifiant

def canonique(obj):
    if is_dataclass(obj) and not isinstance(obj,type):
        return {'__type__':type(obj).__name__, **{f.name:canonique(getattr(obj,f.name)) for f in fields(obj)}}
    if isinstance(obj,dict):
        return {str(k):canonique(v) for k,v in obj.items()}
    if isinstance(obj,(set,frozenset)):
        return sorted((canonique(v) for v in obj),key=lambda v:json.dumps(v,sort_keys=True))
    if isinstance(obj,(tuple,list)):
        return [canonique(v) for v in obj]
    return obj

def capturer(position,avec_plans=False,complet=False):
    position=lire_phase(position)
    if position['gamestate']['name']!='statePlayerTurn':
        raise ValueError('Le corpus de notation doit contenir une décision de tour normal')
    pid=str(position['gamestate']['active_player'])
    effets={}
    _,notes=noter(position,[],rapide=not complet,details=effets)
    lignes=[]
    for (g,l),e in effets.items():
        note=notes.get(g,{}).get(l)
        lignes.append(dict(groupe=g,libelle=l,id=identifiant(g,e),effet=e,note=note))
    classement=sorted((x for x in lignes if x['note'] is not None),
        key=lambda x:(-x['note'].get('priorite',x['note']['score']),x['id'],x['libelle']))
    transitions=[]
    plans=[]
    for ligne in classement[:5]:
        g,l=ligne['groupe'],ligne['libelle']
        fin=jouer(position,g,effets[g,l])
        if fin is None:
            transitions.append([ligne['id'],None])
        else:
            transitions.append([ligne['id'],{k:fin[k] for k in ('players','board','map','gamestate')},
                                composantes(fin,pid)])
            # Un plan par premier coup non terminal, sans limite interne variable.
            # Le processus parent borne le temps et considère le timeout comme un échec.
            if avec_plans and not effets[g,l]['passe'] and len(plans)<2:
                plans.append([ligne['id'],simuler(position,pid,fin,False)])
    choix=meilleure_action(position,pid)
    if avec_plans and not plans:
        raise ValueError('Aucun plan non terminal simulable dans ce témoin')
    if any('plan' not in p for _,p in plans):
        raise ValueError('Au moins un plan témoin est non simulable')
    recherches={}
    if complet:
        recherches={'chercher':chercher(position,notes),'anticiper':anticiper(position,notes)}
        if recherches['chercher'] is None or recherches['anticiper']['limite']:
            raise ValueError('Recherche approfondie interrompue')
    return canonique(dict(composantes=composantes(position,pid),coups=lignes,recherches=recherches,
        classement=[(x['id'],x['libelle']) for x in classement],transitions=transitions,plans=plans,
        choix_suite=None if choix is None else [choix[0],choix[2],choix[1].get('derniere_action')]))

if __name__=='__main__':
    source=Path(sys.argv[1])
    # En comparaison, neutraliser uniquement les horloges de coupe coopératives.
    # Les largeurs et plafonds de positions sont inchangés. Le timeout externe reste actif.
    with patch('report.monotonic',return_value=0.), patch('sequences.monotonic',return_value=0.):
        resultat=capturer(json.loads(source.read_text(encoding='utf-8')),
                          '--plans' in sys.argv[2:], '--complet' in sys.argv[2:])
    print(json.dumps(resultat,sort_keys=True,ensure_ascii=False,allow_nan=False))
