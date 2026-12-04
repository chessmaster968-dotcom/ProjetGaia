"""Compare two worktrees in isolated Python processes; private positions are optional."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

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

def capture(root,source,script,limite):
    # The capture script must run against the requested worktree, not its own folder.
    env={**os.environ,"PYTHONPATH":str(root),"PYTHONHASHSEED":"0"}
    cmd=[sys.executable,"-c",script,str(source)]
    sortie=subprocess.run(cmd,cwd=root,env=env,capture_output=True,text=True,timeout=limite)
    if sortie.returncode:
        raise RuntimeError(sortie.stderr[-3000:])
    return json.loads(sortie.stdout)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--base",required=True,type=Path)
    parser.add_argument("--candidat",default=Path(__file__).parent,type=Path)
    parser.add_argument("--position",nargs="+",type=Path,required=True)
    parser.add_argument("--timeout",type=int,default=300)
    args=parser.parse_args()
    script=Path(__file__).with_name("capturer_notation.py").read_text()
    ok=True
    for p in args.position:
        try:
            a=capture(args.base.resolve(),p.resolve(),script,args.timeout)
            b=capture(args.candidat.resolve(),p.resolve(),script,args.timeout)
            ecarts=list(differences(a,b))
            print(f"{p.name}: {len(a['coups'])} coups de référence; {len(ecarts)} écarts")
            for path,x,y in ecarts[:20]:
                print(path,repr(x)[:200],repr(y)[:200])
            ok=ok and not ecarts
        except (RuntimeError,subprocess.TimeoutExpired,ValueError) as e:
            print(f"{p.name}: NON VALIDÉ — {e}")
            ok=False
    return 0 if ok else 1

if __name__=="__main__":
    sys.exit(main())
