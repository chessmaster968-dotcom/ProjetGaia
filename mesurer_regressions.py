"""Mesures comparables sur des exports BGA, sans publier les données des joueurs."""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path


def mesure(engine, fichier, complet):
    sys.path.insert(0, str(engine.resolve()))
    from bga import lire_phase
    from analyse import analyze
    from actions import identifiant
    d = lire_phase(json.loads(fichier.read_text(encoding='utf-8')))
    effets = {}
    debut = time.perf_counter()
    analyze(d, effets)
    resultat = dict(phase=d['gamestate']['name'], generation_s=round(time.perf_counter()-debut, 3),
                    coups=len(effets), alliances=sum(bool(e['alliance']) for e in effets.values()),
                    ids_distincts=len({identifiant(g,e) for (g,l),e in effets.items()}))
    if complet and d['gamestate']['name']=='statePlayerTurn':
        from notation import noter
        from plans import plans_complets
        debut = time.perf_counter()
        details = {}
        _, notes = noter(d, [], details=details)
        lignes = plans_complets(d, notes, effets=details)
        plans = [l['plan'] for l in lignes if 'plan' in l]
        resultat.update(classement_s=round(time.perf_counter()-debut,3),
                         lignes=len(lignes), classes=len(plans), meilleur=max(plans,default=None))
    return resultat


def executer(engine, fichier, complet):
    args = [sys.executable, str(Path(__file__).resolve()), '--worker', str(engine.resolve()), str(fichier.resolve())]
    if complet:
        args.append('--complet')
    try:
        p = subprocess.run(args, cwd=engine, capture_output=True, text=True, timeout=600 if complet else 30)
    except subprocess.TimeoutExpired:
        return {'erreur':'délai dépassé', 'limite_s':600 if complet else 30}
    if p.returncode:
        # Pas de dump des données ou des noms des joueurs dans les journaux publics.
        return {'erreur':'processus en échec', 'code':p.returncode}
    return json.loads(p.stdout.splitlines()[-1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path)
    parser.add_argument('--positions', type=Path)
    parser.add_argument('--worker', nargs=2, type=Path)
    parser.add_argument('--complet', action='store_true')
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(mesure(*args.worker,args.complet),ensure_ascii=False))
        return
    courant=Path(__file__).resolve().parent
    fichiers=sorted(args.positions.rglob('*.json'))
    assert fichiers, 'Pas d’exports disponibles'
    echec=False
    for fichier in fichiers:
        complet=fichier.name in {'coup-72.json','coup-160.json'}
        # La mesure de génération doit rester disponible même si le classement expire.
        for mode in ([False,True] if complet else [False]):
            avant=executer(args.base,fichier,mode)
            apres=executer(courant,fichier,mode)
            print(json.dumps(dict(export=str(fichier.relative_to(args.positions)),mode='classement' if mode else 'generation',avant=avant,apres=apres),ensure_ascii=False),flush=True)
            echec |= 'erreur' in avant or 'erreur' in apres
    if echec:
        raise SystemExit('Une ou plusieurs mesures n’ont pas abouti.')


if __name__=='__main__':
    main()
