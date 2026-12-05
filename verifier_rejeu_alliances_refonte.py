"""Independent synthetic alliance replay oracle, including stale tile rejection."""
import json
from pathlib import Path
from copy import deepcopy
from analyse import analyze
from sequences import appliquer
from conversions import Reserve

source=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=str(source['gamestate']['active_player'])
def position(batiments,race=1):
    d=deepcopy(source)
    p=d['players'][pid]
    p.update(raceId=race,techs=[],fedTiles=[],power=[0,14,0,0],ore=0,qic=8 if race==8 else 0,knowledge=0)
    d['board']['availFedTokens']=[0,1,1,0,0,0,0]
    d['board']['lostFleet']['ships']=[]
    d['map']={str(q):{str(r):dict(q=q,r=r,planetType=int((q,r) in batiments),tileNum=1,
         buildings=[dict(playerId=int(pid),buildingId=batiments[q,r],isPartOfFed=0)] if (q,r) in batiments else [])
         for r in range(-2,3)} for q in range(-2,8)}
    return d

def verifier(d,nombre,nom):
    avant=deepcopy(d)
    effets={}
    analyze(d,effets,alliances_seules=True)
    alliances=[(g,l,e) for (g,l),e in effets.items() if e['alliance']]
    assert alliances,nom
    for g,l,e in alliances:
        assert len(e['satellites'])==nombre,(nom,l)
        resultat=appliquer(d,g,e)
        assert resultat is not None,(nom,l)
        fin,_=resultat
        assert d==avant
        assert len(fin['players'][pid]['fedTiles'])==len(d['players'][pid]['fedTiles'])+1
        assert fin['board']['availFedTokens'][e['tuile']]==d['board']['availFedTokens'][e['tuile']]-1
        for q,r in e['satellites']:
            assert any(str(b['playerId'])==pid and b['buildingId']==1 and b['isPartOfFed']
                       for b in fin['map'][str(q)][str(r)]['buildings'])
        stale=deepcopy(d)
        stale['board']['availFedTokens'][e['tuile']]=0
        assert appliquer(stale,g,e) is None,(nom,'tuile épuisée',l)
    print(nom,len(alliances),'rejeux et refus de tuile épuisée',flush=True)

verifier(position({(0,-1):4,(0,0):9,(1,0):7}),0,'Alliance sans satellite')
verifier(position({(0,-1):4,(0,0):9,(4,0):7}),3,'Alliance avec satellites')
verifier(position({(0,-1):4,(0,0):9,(4,0):7},8),3,'Alliance Ivits avec QIC')
