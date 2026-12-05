"""Compare two worktrees in isolated Python processes; private positions are optional."""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter
from statistics import median

def differences(a,b,path="$"):
    if type(a)!=type(b):
        if type(a) in (float,int) and type(b) in (float,int) and abs(a-b)<=1e-10:
            return
        yield path,a,b
    elif isinstance(a,dict):
        for k in sorted(a.keys()|b.keys()):
            if k not in a or k not in b:
                yield f"{path}.{k}",a.get(k),b.get(k)
            else:
                yield from differences(a[k],b[k],f"{path}.{k}")
    elif isinstance(a,list):
        if len(a)!=len(b):
            yield f"{path}.length",len(a),len(b)
        for i,(x,y) in enumerate(zip(a,b)):
            yield from differences(x,y,f"{path}[{i}]")
    elif isinstance(a,float):
        if abs(a-b)>1e-10:
            yield path,a,b
    elif a!=b:
        yield path,a,b

# Un comparateur de preuve strict est distinct du comparateur historique
# tolérant : absence de clé, null, entier et flottant ne sont pas confondus.
_ABSENT = object()

def differences_exactes(a,b,path="$"):
    if type(a) is not type(b):
        yield path,a,b
    elif isinstance(a,dict):
        for k in sorted(a.keys()|b.keys()):
            if k not in a or k not in b:
                yield f"{path}.{k}",a.get(k,_ABSENT),b.get(k,_ABSENT)
            else:
                yield from differences_exactes(a[k],b[k],f"{path}.{k}")
    elif isinstance(a,list):
        if len(a)!=len(b):
            yield f"{path}.length",len(a),len(b)
        for i,(x,y) in enumerate(zip(a,b)):
            yield from differences_exactes(x,y,f"{path}[{i}]")
    elif isinstance(a,float):
        # hex préserve notamment le signe du zéro. Les non-finis sont
        # interdits dans les captures et ne peuvent jamais prouver l'égalité.
        if not math.isfinite(a) or not math.isfinite(b) or a.hex()!=b.hex():
            yield path,a,b
    elif a!=b:
        yield path,a,b


def _constante_json_invalide(valeur):
    raise ValueError(f"Constante JSON non finie : {valeur}")


def _flottant_json_fini(valeur):
    resultat=float(valeur)
    if not math.isfinite(resultat):
        raise ValueError(f"Flottant JSON non fini : {valeur}")
    return resultat


def capture(root,source,script,limite,plans=False,complet=False):
    # The capture script must run against the requested worktree, not its own folder.
    env={**os.environ,"PYTHONPATH":str(root),"PYTHONHASHSEED":"0"}
    cmd=[sys.executable,"-c",script,str(source)]
    if plans:
        cmd.append('--plans')
    if complet:
        cmd.append('--complet')
    debut=perf_counter()
    sortie=subprocess.run(cmd,cwd=root,env=env,capture_output=True,text=True,timeout=limite)
    duree=perf_counter()-debut
    if sortie.returncode:
        raise RuntimeError(f'Processus {root.name} en échec ({sortie.returncode}) : {sortie.stderr[-3000:]}')
    return json.loads(sortie.stdout,parse_constant=_constante_json_invalide,parse_float=_flottant_json_fini),duree

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--base",required=True,type=Path)
    parser.add_argument("--candidat",default=Path(__file__).parent,type=Path)
    parser.add_argument("--position",nargs="+",type=Path,required=True)
    parser.add_argument("--timeout",type=int,default=300)
    parser.add_argument("--plans",action="store_true")
    parser.add_argument("--complet",action="store_true")
    parser.add_argument("--repetitions",type=int,default=1)
    parser.add_argument("--exact",action="store_true",help="Comparer sans tolérance, y compris les types et les clés absentes")
    parser.add_argument("--detail-public",action="store_true",help="Diagnostics détaillés réservés aux témoins publics")
    args=parser.parse_args()
    if args.repetitions<1:
        parser.error('--repetitions doit être positif')
    script=Path(__file__).with_name("capturer_notation.py").read_text()
    comparer=differences_exactes if args.exact else differences
    ok=True
    for p in args.position:
        try:
            a=b=None
            temps_a,temps_b=[],[]
            ecarts=[]
            for i in range(args.repetitions):
                # Alterner l’ordre pour limiter les effets de chauffe du runner.
                premier,second=(args.base,args.candidat) if i%2==0 else (args.candidat,args.base)
                x,tx=capture(premier.resolve(),p.resolve(),script,args.timeout,args.plans,args.complet)
                y,ty=capture(second.resolve(),p.resolve(),script,args.timeout,args.plans,args.complet)
                av,ap,tav,tap=(x,y,tx,ty) if i%2==0 else (y,x,ty,tx)
                temps_a.append(tav)
                temps_b.append(tap)
                ecarts.extend(comparer(av,ap,f'$essai{i+1}'))
                if a is None:
                    a,b=av,ap
                else:
                    ecarts.extend(comparer(a,av,f'$stabilite_reference{i+1}'))
                    ecarts.extend(comparer(b,ap,f'$stabilite_candidat{i+1}'))
            ta,tb=median(temps_a),median(temps_b)
            print(f"{p.name}: {len(a['coups'])} coups de référence; {len(a['transitions'])} transitions; "
                  f"{len(a['plans'])} plans; {len(ecarts)} écarts; médiane {ta:.3f}s -> {tb:.3f}s "
                  f"({args.repetitions} répétition(s), charge déterministe, comparaison {'exacte' if args.exact else 'historique'})",flush=True)
            if args.detail_public:
                for path,x,y in ecarts[:20]:
                    fmt=lambda v: '<CLE ABSENTE>' if v is _ABSENT else repr(v)[:200]
                    print(path,fmt(x),fmt(y))
            ok=ok and not ecarts
        except (RuntimeError,subprocess.TimeoutExpired,ValueError) as e:
            print(f"{p.name}: NON VALIDÉ — {type(e).__name__}")
            if args.detail_public:
                print(str(e)[-3000:])
            ok=False
    return 0 if ok else 1

if __name__=="__main__":
    sys.exit(main())
