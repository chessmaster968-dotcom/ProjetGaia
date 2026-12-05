"""Paired cold benchmark of the lost planet, on the fixed public coup61 fixture.

Run with two independent worktrees. Each sample has its own Python process and
cleared geometry/payment caches. Controlled-clock equality and real deadlines
are reported separately. No private position is accepted by this harness.
"""
import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
from time import perf_counter


def worker(engine, mode):
    sys.path.insert(0, str(engine))
    import analyse
    import sequences
    import factions
    from conversions import Conversions

    assert Path(sequences.__file__).resolve().parent == engine
    assert Path(factions.__file__).resolve().parent == engine
    position = json.loads((engine / 'coup61.json').read_text(encoding='utf-8'))
    pid = str(position['gamestate']['active_player'])
    position['players'][pid].update(
        raceId=1, knowledge=8, gold=10, ore=6, qic=4,
        research=[0, 0, 4, 0, 0, 0, 0], techs=[],
        fedTiles=[{'fedTokenId':4, 'isGreen':1}])
    for j, p in position['players'].items():
        if j != pid:
            p['hasPassed'] = 1
            p['research'][2] = 0
    effets = {}
    analyse.analyze(position, effets)
    g, label = next(k for k, e in effets.items()
                    if k[0] == 'Recherche' and e['piste'] == 2)
    assert effets[g, label]['choix_immediats'] == ('planète perdue',)
    avant = deepcopy(position)
    caches = [factions.routes_alliances, factions.geometrie_alliances,
              factions.distances_alliances, Conversions.premiers_paiements,
              Conversions.temoin, Conversions.transitions_cache]
    # Le cache de voisinage est propre à la refonte ; la production n'en a
    # pas. Les caches communs restent obligatoires sur les deux versions.
    voisinage = getattr(factions, 'voisinage_alliances', None)
    if voisinage is not None:
        caches.append(voisinage)
    for cache in caches:
        cache.cache_clear()
        assert cache.cache_info().currsize == 0
    diagnostic = {}
    horloge = sequences.monotonic
    try:
        if mode == 'controle':
            sequences.monotonic = lambda: 0
        debut = perf_counter()
        from inspect import signature
        options = ({'diagnostic': diagnostic}
                   if 'diagnostic' in signature(sequences.anticiper).parameters else {})
        resultat = sequences.anticiper(position, {g: {label: {'score':0}}}, **options)
        duree = perf_counter() - debut
    finally:
        sequences.monotonic = horloge
    assert position == avant
    suite = any(c['coup'] == label and c.get('suite')
                for c in resultat['coups'])
    info = factions.routes_alliances.cache_info()
    return dict(mode=mode, temps_s=duree, resultat=resultat, suite=bool(suite),
                diagnostic=diagnostic, routes_hits=info.hits,
                routes_misses=info.misses, routes_taille=info.currsize,
                routes_capacite=info.maxsize)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--base', type=Path)
    p.add_argument('--candidat', type=Path)
    p.add_argument('--repetitions', type=int, default=3)
    p.add_argument('--output', type=Path, default=Path('bilan-planete-perdue.json'))
    p.add_argument('--worker', type=Path)
    p.add_argument('--mode', choices=('controle', 'reel'))
    a = p.parse_args()
    if a.worker:
        assert a.mode
        print(json.dumps(worker(a.worker.resolve(), a.mode),
                         ensure_ascii=False, allow_nan=False), flush=True)
        return
    assert a.base and a.candidat and a.repetitions >= 2
    roots = [a.base.resolve(), a.candidat.resolve()]
    assert roots[0] != roots[1]
    fixture = [(root / 'coup61.json').read_bytes() for root in roots]
    assert fixture[0] == fixture[1], 'Témoins publics différents'
    rapport = {'fixture_sha256': hashlib.sha256(fixture[0]).hexdigest(),
               'repetitions': a.repetitions, 'mesures': [], 'bilan': {}}
    reference = None
    for mode in ('controle', 'reel'):
        durees = [[], []]
        for repetition in range(a.repetitions):
            for i in ((0, 1) if repetition % 2 == 0 else (1, 0)):
                proc = subprocess.run(
                    [sys.executable, str(Path(__file__).resolve()),
                     '--worker', str(roots[i]), '--mode', mode],
                    cwd=roots[i], env={**os.environ, 'PYTHONHASHSEED': '0'},
                    capture_output=True, text=True, timeout=180)
                if proc.returncode:
                    print(proc.stdout, proc.stderr, file=sys.stderr, flush=True)
                    proc.check_returncode()
                m = json.loads(proc.stdout.strip().splitlines()[-1])
                m.update(version=('base', 'candidat')[i], repetition=repetition)
                rapport['mesures'].append(m)
                a.output.write_text(json.dumps(rapport, ensure_ascii=False, indent=2,
                                              allow_nan=False), encoding='utf-8')
                durees[i].append(m['temps_s'])
                resultat = m['resultat']
                print(mode, m['version'], repetition, round(m['temps_s'], 6),
                      'limite', resultat['limite'], 'selection', resultat['selection'],
                      'coups', len(resultat['coups']), 'suite', m['suite'],
                      'misses', m['routes_misses'], flush=True)
                if mode == 'controle':
                    assert not resultat['limite'] and m['suite'], 'Plan contrôlé incomplet'
                    if reference is None:
                        reference = resultat
                    assert reference == resultat, 'Divergence exacte de plan à horloge contrôlée'
        base, candidat = (statistics.median(t) for t in durees)
        rapport['bilan'][mode] = {'mediane_base_s': base,
                                  'mediane_candidat_s': candidat,
                                  'variation_pct': (candidat / base - 1) * 100}
        print(mode, json.dumps(rapport['bilan'][mode]), flush=True)
        a.output.write_text(json.dumps(rapport, ensure_ascii=False, indent=2,
                                      allow_nan=False), encoding='utf-8')
    # The real 12 s budget remains a separate failing regression in the main
    # public workflow. This diagnostic intentionally records both real outcomes
    # instead of terminating before the paired measurements are complete.


if __name__ == '__main__':
    main()
