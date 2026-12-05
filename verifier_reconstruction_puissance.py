"""Compare power scoring policies on controlled sacrifices and real legal effects."""
import json
from pathlib import Path
from dataclasses import replace
from evaluation import Evaluation
from puissance import Bols
from conversions import Reserve
from analyse import analyze
from plans import jouer

for manche in range(1,7):
    for race,mult,fleet in ((1,1,False),(13,2,True),(3,1,True),(5,1,False)):
        for nouveaux in (0,1,2):
            modele=Evaluation(manche,mult,4,nouveaux,0,race=race,flotte=fleet)
            for stock in range(9):
                b=Bols(0,stock,0,0,1 if race==5 else -1)
                valeurs=[modele.cycle_reconstituable(b,m) for m in range(9)]
                assert valeurs[0]==modele.cycle(b,0)
                assert all(a<=b for a,b in zip(valeurs,valeurs[1:]))
                for minerai,v in enumerate(valeurs):
                    options=[modele.cycle(b,0)]
                    for n in range(1,min(minerai,8)+1):
                        cout=sum(modele.marginale(1,minerai-i) for i in range(1,n+1))
                        fin=replace(b,iii=b.iii+n) if race==3 and fleet else replace(b,i=b.i+n)
                        options.append(modele.cycle(fin,0)-cout)
                    assert abs(v-max(options))<1e-9
                if manche==6:
                    assert valeurs==[0]*9
print('Contrat de reconstruction unique : 648 configurations, 5832 réserves vérifiées.')

def correction(d,pid):
    m=Evaluation.position(d,pid)
    r=Reserve.joueur(d['players'][pid])
    return m.cycle_reconstituable(r.bols,r.minerai)-m.cycle(r.bols,r.minerai)

for path in ('coup61.json','positions_temoin/briconautes_116.json'):
    d=json.loads(Path(path).read_text())
    pid=str(d['gamestate']['active_player'])
    effets={}
    analyze(d,effets)
    avant=correction(d,pid)
    familles={}
    for (g,l),e in effets.items():
        if not e['cout'][5]:
            continue
        fin=jouer(d,g,e)
        if fin is None:
            continue
        familles.setdefault(g,[]).append(round(correction(fin,pid)-avant,4))
    print(path,json.dumps({g:dict(nombre=len(v),minimum=min(v),maximum=max(v)) for g,v in familles.items()},ensure_ascii=False))

# Controlled legal payment transitions: distinguish irreversible loss from
# temporary Gaia placement, and account for the actual mineral opportunity cost.
from conversions import Conversions
from copy import deepcopy
fixture=json.loads(Path('coup61.json').read_text())
pid=str(fixture['gamestate']['active_player'])
for manche in (1,3,5,6):
    for race in (1,3,5,13,14):
        p=deepcopy(fixture['players'][pid])
        p.update(raceId=race,ore=4,gold=10,knowledge=4,qic=2,
                 power=[0,2,4,2],race5brainstonePos=1 if race==5 else -1)
        p['buildings']['9']=0
        moteur=Conversions(p,True)
        depart=moteur.depart
        modele=Evaluation(manche,moteur.mult,4,1,0,race=race,institut=True,flotte=True)
        def valeur(r,candidat):
            return modele.ressources(r)+(modele.cycle_reconstituable(r.bols,r.minerai)
                if candidat else modele.cycle(r.bols,r.minerai))
        def stock(r):
            b=r.bols
            return b.i+b.ii+b.iii+b.gaia+int(b.pierre>=0)
        sacrifice=next(s for nom,s in moteur.transitions(depart) if nom=='sacrifier en bol II')
        reconstruction=next(s for nom,s in moteur.transitions(depart) if nom=='1 minerai → 1 jeton I')
        assert stock(sacrifice)==stock(depart)-int(race!=14)
        assert stock(reconstruction)==stock(depart)+1 and reconstruction.minerai==depart.minerai-1
        # A paid one-token reconstruction is already among the candidate's
        # options. With the same placement convention, it cannot create value
        # from nothing within the enumerated reconstruction horizon.
        destination='1 minerai → 1 jeton III' if moteur.xenos else '1 minerai → 1 jeton I'
        reconstruite=next(s for nom,s in moteur.transitions(depart) if nom==destination)
        assert valeur(reconstruite,True)<=valeur(depart,True)+1e-9
        cout=(0,0,0,0,0,3,0)
        satellite=next(moteur.issues(depart,cout))
        gaia=next(moteur.issues(depart,cout,True))
        assert stock(satellite)==stock(depart)-3
        assert stock(gaia)==stock(depart)
        assert modele.resilience_puissance(gaia.bols)==modele.resilience_puissance(depart.bols)
        for nom,fin in [('sacrifice',sacrifice),('paiement_satellites',satellite),
                        ('transfert_gaia',gaia),('reconstruction',reconstruite)]:
            print('Transition',json.dumps(dict(manche=manche,race=race,action=nom,
                delta_historique=round(valeur(fin,False)-valeur(depart,False),4),
                delta_candidat=round(valeur(fin,True)-valeur(depart,True),4),
                stock=stock(fin)),ensure_ascii=False))
print('80 transitions contrôlées : sacrifices, satellites, Gaia et reconstruction.')
