"""Benchmark reproductible sur exports privés, sans publier les positions.

Usage: python benchmark_performance.py export.json --mode rapide --profil
"""
import argparse
import cProfile
import json
import pstats
from pathlib import Path
from time import perf_counter
from analyse import analyze
from notation import noter
from plans import plans_complets
from bga import lire_phase
from conversions import Conversions
from factions import routes_alliances

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('export',type=Path)
    parser.add_argument('--mode',choices=('rapide','complet'),default='rapide')
    parser.add_argument('--budget',type=float,default=75)
    parser.add_argument('--progressif',action='store_true',help='Activer la recherche progressive du navigateur')
    parser.add_argument('--profil',action='store_true')
    parser.add_argument('--sortie',type=Path)
    args=parser.parse_args()
    position=lire_phase(json.loads(args.export.read_text(encoding='utf-8')))
    diagnostics=[]
    effets={}
    mesures={}
    debut=perf_counter()
    profile=cProfile.Profile()
    if args.profil: profile.enable()
    def legal(coups):
        mesures['generation_s']=round(perf_counter()-debut,3)
        print('Génération:',mesures['generation_s'],flush=True)
    def progress(message):
        print(message,flush=True)
    coups,notes=noter(position,diagnostics,legal,effets,rapide=args.mode=='rapide',progression=progress)
    mesures['notation_s']=round(perf_counter()-debut-mesures.get('generation_s',0),3)
    mesures['coups_legaux']=sum(map(len,coups.values()))
    mesures['coups_notes']=sum(map(len,notes.values()))
    debut_plans=perf_counter()
    def plan(ligne,i,n):
        temps=perf_counter()-debut_plans
        if 'plan' in ligne and 'premier_plan_s' not in mesures:
            mesures['premier_plan_s']=round(temps,3)
        print(f'Plans {i}/{n}: {temps:.2f}s',flush=True)
    lignes=plans_complets(position,notes,plan,effets,toutes_suites=args.mode=='complet',
                          budget_secondes=args.budget,progressif=args.progressif)
    mesures['anticipation_s']=round(perf_counter()-debut_plans,3)
    mesures['total_s']=round(perf_counter()-debut,3)
    mesures['plans_examines']=len(lignes)
    mesures['plans_classes']=sum('plan' in l for l in lignes)
    mesures['cache_paiements']=Conversions.temoin.cache_info()._asdict()
    mesures['cache_alliances']=routes_alliances.cache_info()._asdict()
    if args.profil:
        profile.disable()
        pstats.Stats(profile).strip_dirs().sort_stats('cumulative').print_stats(30)
    resultat=json.dumps(mesures,indent=2,ensure_ascii=False)
    print(resultat)
    if args.sortie: args.sortie.write_text(resultat,encoding='utf-8')

if __name__=='__main__': main()
