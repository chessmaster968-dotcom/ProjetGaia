"""Règles de faction appliquées à l'état BGA du joueur actif."""
from collections import deque
from functools import lru_cache
from itertools import groupby
from operator import itemgetter
from conversions import Conversions

NAMES = ('','Terraniens','Lantides','Xenos','Gleens','Taklons','Ambas','Hadsch Hallas',
         'Ivits','Géodens','Bal T’aks','Firaks','Bescods','Nevlas','Itars','Tinkéroïdes',
         'Darkaniens','Moweyds','Géants de l’espace')
HOME = (0,1,1,4,4,5,5,2,2,3,3,6,6,7,7,11,11,12,12)

def a_passe(p):
    return str(p.get('hasPassed')).lower() in ('true','1')


def institute(p):
    return int(p['buildings']['9']) == 0

# Extension p. 2/13 : les quatre tuiles de gain direct, partagées par génération et rejeu.
RECOMPENSES_BRICOLAGE = {
    2: ('Charger 4 puissances', 4, {}), 3: ('Gagner 1 QIC', 0, {'qic':1}),
    5: ('Gagner 3 connaissances', 0, {'connaissance':3}), 6: ('Gagner 2 QIC', 0, {'qic':2}),
}


def bonus_geodens(joueur, nouveau_type):
    """Base p. 21 : trois connaissances au premier type avec institut."""
    return 3 if joueur['raceId']==9 and institute(joueur) and nouveau_type else 0


def secteur_nouveau(secteur, secteurs_colonises):
    """Extension p. 13-14 : les cases intercalaires ne sont pas des secteurs."""
    return (0<secteur<100 or secteur>=200) and secteur not in secteurs_colonises


def bonus_darkaniens(joueur, nouveau_secteur):
    """Extension p. 13 : gain du premier secteur avec l'institut."""
    return {'credits':2,'connaissance':1} if joueur['raceId']==16 and institute(joueur) and nouveau_secteur else {}


def bonus_lantides(joueur, partage, terrain, extension, nb_joueurs):
    """Base p.20, extension p.8 : savoir et charge de l'institut."""
    if joueur['raceId']!=2 or not institute(joueur):
        return {},0
    savoir=partage or (extension and nb_joueurs<=2 and terrain==HOME[2])
    return ({'connaissance':2} if savoir else {},
            int(bool(partage) and extension and nb_joueurs==3))


def tuiles_bricolage(joueur, board):
    """Extension p. 13 : choix obligatoire parmi les tuiles non retirées de cette moitié."""
    manche=board['roundNum']
    if (not board.get('config',{}).get('lostFleet') or joueur['raceId']!=15
            or joueur.get('activeTinkerTokenId') or not 1<=manche<=6):
        return ()
    eligibles=range(1,4) if manche<=3 else range(4,7)
    return tuple(t for t in joueur.get('remainingTinkerTokens',[]) if t in eligibles)


def choisir_bricolage(joueur, board, tuile):
    if tuile not in tuiles_bricolage(joueur,board):
        return None
    return {**joueur,'activeTinkerTokenId':tuile,
            'remainingTinkerTokens':[t for t in joueur['remainingTinkerTokens'] if t!=tuile]}


def conversions_gaia_terraniens(joueur):
    """Gains nets distincts, y compris le retour en bol II sans conversion."""
    budget=int(joueur['power'][0]) if institute(joueur) else 0
    for qic in range(budget//4+1):
        reste=budget-4*qic
        for savoir in range(min(15-joueur['knowledge'],reste//4)+1):
            disponible=reste-4*savoir
            for minerai in range(min(15-joueur['ore'],disponible//3)+1):
                for credits in range(min(30-joueur['gold'],disponible-3*minerai)+1):
                    yield {u:n for u,n in (('credits',credits),('minerai',minerai),
                           ('connaissance',savoir),('qic',qic)) if n}


def cohabitation_possible(race, pid, case):
    pieces=case['buildings']
    return race==2 and bool(pieces) and all(
        str(b['playerId'])!=str(pid) and b['buildingId']>=4 for b in pieces)


def terraforming(p, planet):
    race=p['raceId']
    if planet in (8,11):
        return 0
    if planet==12:
        return 3
    if race in (15,17):
        return 3 if planet in p['terraBoard'] else 1
    if race in (16,18):
        return 1 if race==16 else 2
    difference=abs(planet-HOME[race])
    return min(difference,7-difference)

def qic_income(p):
    return not (p['raceId']==4 and p['buildings']['8']>0)

def payment_solver(p, fleet, avec_bols=False):
    """Premier témoin du même parcours que les paiements détaillés."""
    conversions=Conversions(p,fleet)

    @lru_cache(None)
    def solve(c,o,k,q,power,tokens,formers=0,garder_pierre=False):
        cout=(c,o,k,q,power,tokens,formers)
        temoin=conversions.temoin(cout,garder_pierre)
        return temoin if avec_bols or temoin is None else temoin[0]
    return solve

def structure_power(p, h, b):
    """Puissance de la pièce pour une fédération (satellite = 0)."""
    kind=b['buildingId']
    base={3:1,4:1,5:2,6:2,7:3,8:3,9:3}.get(kind,0)
    if kind>=7 and any(t['techId']==5 and not t.get('isCovered') for t in p['techs']):
        base+=1
    if p['raceId']==12 and institute(p) and h['planetType']==6 and kind>=4:
        base+=1
    return base+2*int(bool(b.get('hasRing')))

VOISINS=((1,0),(-1,0),(0,1),(0,-1),(1,-1),(-1,1))


def offres_charge_passive(joueurs,pid,cible,cases,distance):
    """Base p.17 : portée 2, maximum d'une structure par adversaire."""
    offres={}
    for case in cases:
        if distance(cible,case)>2:
            continue
        for piece in case['buildings']:
            autre=str(piece['playerId'])
            if autre==pid or autre not in joueurs or piece['buildingId']<4:
                continue
            valeur=structure_power(joueurs[autre],case,piece)
            offres[autre]=max(valeur,offres.get(autre,0))
    return offres


def etendre_alliance(carte,coord,pid):
    """Rattacher la nouvelle structure et les structures contiguës du même joueur."""
    q,r=coord
    def case(x,y):
        return carte.get(str(x),{}).get(str(y),{})
    if not any(str(b['playerId'])==pid and b.get('isPartOfFed')
               for dq,dr in VOISINS for b in case(q+dq,r+dr).get('buildings',())):
        return carte
    attente=[coord]
    vues=set()
    while attente:
        x,y=attente.pop()
        if (x,y) in vues:
            continue
        vues.add((x,y))
        h=case(x,y)
        pieces=h.get('buildings',())
        if not any(str(b['playerId'])==pid and b['buildingId']>=3 and not b.get('isPartOfFed')
                   for b in pieces):
            continue
        modifies=[{**b,'isPartOfFed':1} if str(b['playerId'])==pid and b['buildingId']>=3 else b for b in pieces]
        sx,sy=str(x),str(y)
        carte={**carte,sx:{**carte[sx],sy:{**h,'buildings':modifies}}}
        attente.extend((x+dq,y+dr) for dq,dr in VOISINS)
    return carte


def federation_without_satellites(d,pid,distance):
    """Composantes connexes déjà en contact. Une même grappe doit rester entière."""
    p=d['players'][pid]
    if p['raceId']==8 and any(b.get('isPartOfFed') for row in d['map'].values()
           for h in row.values() for b in h['buildings'] if str(b['playerId'])==pid):
        return
    cells=[(h,b) for row in d['map'].values() for h in row.values() for b in h['buildings']
           if str(b['playerId'])==pid and b['buildingId']>=3 and not b['isPartOfFed']]
    existing=[h for row in d['map'].values() for h in row.values()
              if any(str(b['playerId'])==pid and b['isPartOfFed'] for b in h['buildings'])]
    threshold=6 if p['raceId']==3 and institute(p) else 7
    while cells:
        cluster=[cells.pop()]
        for h,_ in cluster:
            neighbors=[v for v in cells if distance(h,v[0])<=1]
            cluster.extend(neighbors)
            for v in neighbors: cells.remove(v)
        if any(distance(h,old)<=1 for h,_ in cluster for old in existing): continue
        if sum(structure_power(p,h,b) for h,b in cluster)>=threshold:
            yield ' + '.join(f"({h['q']}, {h['r']})" for h,_ in cluster)


def donnees_alliance(d,pid,distance):
    """Base p.14/20, extension p.10 : terrain et seuil partagés."""
    p = d['players'][pid]
    cells = {(h['q'], h['r']): h for row in d['map'].values() for h in row.values()}
    existing = {key for key, h in cells.items() if any(
        str(b['playerId']) == pid and b.get('isPartOfFed') for b in h['buildings'])}
    extension_ivits = p['raceId'] == 8 and bool(existing)
    blocked = set() if extension_ivits else {
        key for key, h in cells.items() if any(distance(h, cells[old]) <= 1 for old in existing)
    }
    pieces = {key: sum(structure_power(p, h, b) for b in h['buildings']
                       if str(b['playerId']) == pid and b['buildingId'] >= 3)
              for key, h in cells.items() if key not in blocked}
    pieces = {key: power for key, power in pieces.items() if power}
    threshold = 6 if p['raceId'] == 3 and institute(p) else 7
    if extension_ivits:
        tokens = p['fedTiles']
        bonus = int(d['board'].get('bonusFedToken') or 0)
        terraforming_bonus = p['research'][1] == 5 and any(
            int(tile.get('fedTokenId') or 0) == bonus for tile in tokens)
        threshold = 7 * (len(tokens) + 1 - int(terraforming_bonus))
    space = {key for key, h in cells.items()
             if key not in blocked and not h['planetType']
             and all(str(b['playerId']) != pid and b['buildingId'] in (1,3)
                     for b in h['buildings'])}
    satellites_poses = sum(
        str(b['playerId']) == pid and b['buildingId'] == 1
        for h in cells.values() for b in h['buildings'])
    maximum = min(len(space), max(0, 25-satellites_poses))
    return pieces,space,frozenset(existing) if extension_ivits else frozenset(),threshold,maximum


def geometrie_formation_valide(d,pid,distance,lieux,satellites):
    """Contrôles nécessaires sans utiliser une recherche sélective comme oracle.
    La minimalité au-delà de sept composantes reste partielle.
    """
    pieces,space,reseau,seuil,maximum=donnees_alliance(d,pid,distance)
    sat=frozenset(satellites)
    lieux=frozenset(lieux)
    structures=lieux-sat
    if (len(sat)!=len(satellites) or len(sat)>maximum or not sat<=lieux
            or not sat<=space or not structures or not structures<=pieces.keys()
            or not (reseau & pieces.keys())<=structures
            or sum(pieces[c] for c in structures)<seuil):
        return False
    noeuds=lieux | reseau
    voisins=voisinage_alliances(frozenset(pieces) | noeuds)
    # Une composante de structures contiguës ne peut être fractionnée.
    if any((voisins[c] & pieces.keys())-structures for c in noeuds):
        return False
    if composante_alliance(noeuds,voisins)!=noeuds:
        return False
    if route_alliance_reductible(structures|reseau,sat,space,pieces.keys(),voisins):
        return False
    if sat and sum(pieces[c] for c in structures)>seuil:
        planetes={(h['q'],h['r']) for row in d['map'].values() for h in row.values()
                  if h['planetType'] and (h['q'],h['r']) in structures}
        if groupe_alliance_reductible(noeuds,sat,reseau,pieces,seuil,planetes,voisins):
            return False
    return True


def groupe_alliance_reductible(noeuds,sat,reseau,pieces,seuil,planetes,voisins):
    """Base p.14/20 : preuve par sous-réseau connexe sans une planète ni un satellite.
    Conserver tout le réseau Ivits. Une composante restante est fermée :
    le seul noeud retiré avant partition est un satellite, jamais une structure.
    La preuve est suffisante, pas exhaustive ; aucun groupe disjoint comparé.
    """
    for satellite in sat:
        reste=noeuds-{satellite}
        while reste:
            bloc=composante_alliance(reste,voisins)
            reste=reste-bloc
            if (reseau<=bloc and planetes-bloc
                    and sum(pieces[c] for c in bloc & pieces.keys())>=seuil):
                return True
    return False


def composante_alliance(noeuds,voisins):
    attente=[next(iter(noeuds))]
    visites=set(attente)
    while attente:
        suivants=(voisins[attente.pop()] & noeuds)-visites
        visites.update(suivants)
        attente.extend(suivants)
    return visites


def satellite_superflu(noeuds,satellites,voisins):
    return any(composante_alliance(noeuds-{s},voisins)==noeuds-{s} for s in satellites)


def route_alliance_reductible(terminaux,sat,space,pieces,voisins):
    """Base p.14/20 : refuser seulement sur preuve d'un tracé moins coûteux.
    Même groupe de structures ; aucune comparaison de valeur stratégique.
    """
    if not sat:
        return False
    noeuds=terminaux|sat
    if satellite_superflu(noeuds,sat,voisins):
        return True
    depart=composante_alliance(terminaux,voisins)
    arrivee=terminaux-depart
    if not arrivee:
        return False
    exclus=pieces-terminaux
    interdits={(q+dq,r+dr) for q,r in exclus for dq,dr in VOISINS}
    libres=space-interdits
    adj=voisinage_alliances(frozenset(libres|terminaux))
    if composante_alliance(arrivee,voisins)!=arrivee:
        return jonction_trois_alliance(depart,arrivee,libres,voisins,adj,len(sat))
    front=set(depart)
    visites=set(depart)
    for _ in range(len(sat)):
        suivants=set().union(*(adj[c] for c in front))
        if suivants & arrivee:
            return True
        front=(suivants & libres)-visites
        if not front:
            return False
        visites.update(front)
    return False



def distances_jonction_alliance(groupe,libres,adj):
    """Distance 0/1 incluant le coût de la case d'arrivée."""
    couts=dict.fromkeys(groupe,0)
    file=deque(groupe)
    while file:
        noeud=file.popleft()
        for suivant in adj[noeud]:
            poids=int(suivant in libres)
            cout=couts[noeud]+poids
            if cout<couts.get(suivant,float('inf')):
                couts[suivant]=cout
                (file.append if poids else file.appendleft)(suivant)
    return couts


def jonction_trois_alliance(depart,arrivee,libres,voisins,adj,budget):
    """Base p.14 : trois composantes, même groupe, preuve de coût inférieur.
    L'union de trois chemins vers un centre est connexe. Le centre libre
    est payé une fois, non trois ; tout autre recouvrement ne fait que
    diminuer le coût de l'union. Aucune hypothèse de recherche sélective.
    """
    second=composante_alliance(arrivee,voisins)
    troisieme=arrivee-second
    if not troisieme or composante_alliance(troisieme,voisins)!=troisieme:
        return jonction_quatre_alliance(depart,second,troisieme,libres,voisins,adj,budget)
    a,b,c=(distances_jonction_alliance(g,libres,adj)
           for g in (depart,second,troisieme))
    return any(a[x]+b[x]+c[x]-2*int(x in libres)<budget
               for x in a.keys() & b.keys() & c.keys())



def couts_paire_alliance(a,b,libres,adj):
    """Union de deux chemins, puis propagation depuis leur jonction.
    Les coûts sont des majorants du nombre de satellites réellement utilisés.
    """
    couts={x:a[x]+b[x]-int(x in libres) for x in a.keys() & b.keys()}
    return propager_jonction_alliance(couts,libres,adj)


def propager_jonction_alliance(couts,libres,adj):
    """Propage des majorants de chemins depuis les jonctions connues."""
    file=deque(couts)
    while file:
        noeud=file.popleft()
        for suivant in adj[noeud]:
            cout=couts[noeud]+int(suivant in libres)
            if cout<couts.get(suivant,float('inf')):
                couts[suivant]=cout
                file.append(suivant)
    return couts


def jonction_quatre_alliance(depart,second,reste,libres,voisins,adj,budget):
    """Base p.14 : quatre composantes, deux jonctions reliées.
    Toute union des chemins témoins est connexe. Les recouvrements
    non déduits ne font que surestimer le coût, jamais le sous-estimer.
    """
    if not reste:
        return False
    troisieme=composante_alliance(reste,voisins)
    quatrieme=reste-troisieme
    if not quatrieme:
        return False
    if composante_alliance(quatrieme,voisins)!=quatrieme:
        return jonction_cinq_alliance(depart,second,troisieme,quatrieme,libres,voisins,adj,budget)
    a,b,c,d=(distances_jonction_alliance(g,libres,adj)
             for g in (depart,second,troisieme,quatrieme))
    for gauche,droite,autre in ((b,c,d),(c,b,d),(d,b,c)):
        paire=couts_paire_alliance(a,gauche,libres,adj)
        if any(paire[x]+droite[x]+autre[x]-2*int(x in libres)<budget
               for x in paire.keys() & droite.keys() & autre.keys()):
            return True
    return False


def jonction_cinq_alliance(depart,second,troisieme,reste,libres,voisins,adj,budget):
    """Base p.14 : cinq composantes, deux paires reliées à une cinquième.
    Les majorants sont des coûts de chemins témoins ; seul un coût
    strictement inférieur justifie le rejet. Au-delà de sept, preuve partielle.
    """
    quatrieme=composante_alliance(reste,voisins)
    cinquieme=reste-quatrieme
    if not cinquieme:
        return False
    if composante_alliance(cinquieme,voisins)!=cinquieme:
        return jonction_six_sept_alliance((depart,second,troisieme,quatrieme),
                                         cinquieme,libres,voisins,adj,budget)
    distances=[distances_jonction_alliance(g,libres,adj)
               for g in (depart,second,troisieme,quatrieme,cinquieme)]
    paires={(i,j):couts_paire_alliance(distances[i],distances[j],libres,adj)
            for i in range(5) for j in range(i+1,5)}
    for seul in range(5):
        a,b,c,d=(i for i in range(5) if i!=seul)
        s=distances[seul]
        for gauche,droite in (((a,b),(c,d)),((a,c),(b,d)),((a,d),(b,c))):
            g,h=paires[gauche],paires[droite]
            if any(g[x]+h[x]+s[x]-2*int(x in libres)<budget
                   for x in g.keys() & h.keys() & s.keys()):
                return True
    return False



def jonction_six_sept_alliance(groupes,reste,libres,voisins,adj,budget):
    """Base p.14 : union de chemins de six/sept composantes.
    Chaque coût est celui d'un témoin ou un majorant de son union réelle.
    Les jonctions communes ne sont payées qu'une fois ; toute autre
    intersection ne peut que réduire le coût réel. Pas de rejet sans preuve.
    """
    groupes=list(groupes)
    while reste and len(groupes)<7:
        g=composante_alliance(reste,voisins)
        groupes.append(g)
        reste=reste-g
    if reste:
        return False
    tables={1<<i:distances_jonction_alliance(g,libres,adj)
            for i,g in enumerate(groupes)}
    complet=(1<<len(groupes))-1
    for masque in range(1,complet+1):
        if masque in tables:
            continue
        couts=couts_sous_groupes_alliance(masque,tables,libres)
        if masque==complet:
            return any(c<budget for c in couts.values())
        tables[masque]=propager_jonction_alliance(couts,libres,adj)
    return False


def couts_sous_groupes_alliance(masque,tables,libres):
    """Toutes les partitions binaires non ordonnées du groupe terminal."""
    couts={}
    ancre=masque & -masque
    gauche=(masque-1)&masque
    while gauche:
        if gauche & ancre:
            a,b=tables[gauche],tables[masque^gauche]
            for x in a.keys() & b.keys():
                cout=a[x]+b[x]-int(x in libres)
                if cout<couts.get(x,float('inf')):
                    couts[x]=cout
        gauche=(gauche-1)&masque
    return couts


def filtrer_routes_saturees(routes,reseau):
    """Écarter un coût lorsqu'un tracé représentatif prouve un coût inférieur."""
    reductibles={}
    for batiments,satellites in routes:
        cle=(batiments,len(satellites))
        if cle not in reductibles:
            noeuds=frozenset(batiments) | reseau | frozenset(satellites)
            voisins=voisinage_alliances(noeuds)
            reductibles[cle]=satellite_superflu(noeuds,satellites,voisins)
        if not reductibles[cle]:
            yield batiments,satellites


def federations_with_satellites(d, pid, distance, diagnostics=None, cible=None, borne=None):
    """Cherche les itinéraires minimaux dans la réserve de satellites abordables."""
    p=d['players'][pid]
    pieces,space,reseau,threshold,maximum=donnees_alliance(d,pid,distance)
    if sum(pieces.values())<threshold:
        return
    flotte = bool(d['board'].get('config', {}).get('lostFleet'))
    conversions = Conversions(p, flotte)
    ivits = p['raceId'] == 8

    def cout(nombre):
        return (0,0,0,nombre if ivits else 0,0,0 if ivits else nombre,0)

    while maximum and not conversions.possible(conversions.depart, cout(maximum)):
        maximum -= 1

    if cible is None:
        routes,limite=routes_alliances(tuple(sorted(pieces.items())),frozenset(space),reseau,threshold,maximum)
        if limite is not None:
            routes=filtrer_routes_saturees(routes,reseau)
    else:
        tuiles=d['board'].get('availFedTokens',[])
        navires=(d['board'].get('lostFleet') or {}).get('ships',[])
        if not any(tuiles[1:]) and not any(s.get('availFedTokenId') and pid in map(str,s['playerIds']) for s in navires):
            return
        cible=frozenset(cible) | (reseau & pieces.keys())
        if not cible or not cible<=pieces.keys():
            return
        bord=cible | reseau
        while bord:
            voisins={(q+dq,r+dr) for q,r in bord for dq,dr in VOISINS}
            bord=(voisins & pieces.keys())-cible
            cible=cible | bord
        if sum(pieces[c] for c in cible)<threshold:
            return
        exclus=pieces.keys()-cible
        voisins_exclus={(q+dq,r+dr) for q,r in exclus for dq,dr in VOISINS}
        if borne is not None:
            maximum=min(maximum,borne)
        routes,limite=chercher_routes(tuple((c,pieces[c]) for c in sorted(cible)),
                                      frozenset(space-voisins_exclus),reseau,threshold,maximum,cible)
        if routes and conversions.temoin(cout(len(routes[0][1])),False) is None:
            return
    if limite is not None and diagnostics is not None:
        diagnostics.append(f'Alliances : recherche complète jusqu’à {limite} satellite(s). '
                           'Au-delà, recherche sélective : certains trajets peuvent manquer.')
    for buildings, satellites in routes:
        yield list(buildings), list(satellites)


VOISINS=((1,0),(-1,0),(0,1),(0,-1),(1,-1),(-1,1))


def relier_deux_groupes(depart, arrivee, espace, voisins, maximum, plafond=2000):
    """Retrouve les chemins minimaux depuis le bord du premier groupe."""
    distances={case:0 for case in arrivee}
    file=deque(arrivee)
    while file:
        case=file.popleft()
        if distances[case]>=maximum:
            continue
        for voisin in voisins[case] & espace:
            if voisin not in distances:
                distances[voisin]=distances[case]+1
                file.append(voisin)

    bord=set().union(*(voisins[case] for case in depart)) & espace & distances.keys()
    if not bord:
        return (),None
    cout=min(distances[case] for case in bord)
    structures=tuple(sorted(depart | arrivee))
    routes=[]
    def chemins(case,trajet):
        if distances[case]==1:
            yield tuple(sorted(trajet))
        else:
            for suivant in sorted(voisins[case] & espace):
                if distances.get(suivant)==distances[case]-1:
                    yield from chemins(suivant,trajet+(suivant,))

    for case in sorted(bord):
        if distances[case]==cout:
            for satellites in chemins(case,(case,)):
                if len(routes)==plafond:
                    return tuple(sorted(routes)),cout-1
                routes.append((structures,satellites))
    return tuple(sorted(routes)),None


# Conserver un cycle complet de placements de planète perdue pour les reprises.
@lru_cache(maxsize=1024)
def routes_alliances(puissances, space, existing, threshold, maximum):
    """Deux projections avec le même réseau et le même budget ont les mêmes trajets."""
    return chercher_routes(puissances,space,existing,threshold,maximum)


def couper_frontiere_compacte(frontiere, masque_pieces, puissance_groupe, plafond):
    """Même ordre diversifié : meilleur masque par groupe, puis autres masques."""
    groupes = {}
    for nodes in frontiere:
        groupes.setdefault(nodes & masque_pieces, []).append(nodes)
    representants = []
    for groupe, nodes in groupes.items():
        representants.append((puissance_groupe(groupe), max(nodes), groupe))
    representants.sort(reverse=True)
    selection = [n for _, n, _ in representants[:plafond]]
    if len(selection) == plafond:
        return selection
    # Les représentants sont déjà triés par puissance décroissante. Ne
    # matérialiser les états secondaires que pour les puissances nécessaires.
    # Sur la frontière interne (dict), chaque masque est unique : remove et
    # extend travaillent sur les listes temporaires, sans toucher à l'entrée.
    uniques = isinstance(frontiere, (dict, set, frozenset))
    for _, rang in groupby(representants, key=itemgetter(0)):
        autres = []
        for _, premier, groupe in rang:
            nodes = groupes[groupe]
            if len(nodes) > 1:
                if uniques:
                    nodes.remove(premier)
                    autres.extend(nodes)
                else:
                    # Conserver la sémantique pour un itérable avec doublons.
                    autres.extend(n for n in nodes if n != premier)
        selection.extend(sorted(autres, reverse=True)[:plafond-len(selection)])
        if len(selection) == plafond:
            break
    return selection


@lru_cache(maxsize=128)
def voisinage_alliances(allowed):
    """Adjacences invariantes lorsqu'une case libre devient un bâtiment."""
    return {key: frozenset((key[0]+dq,key[1]+dr) for dq,dr in VOISINS) & allowed
            for key in allowed}


@lru_cache(maxsize=128)
def geometrie_alliances(pieces_coords, space, existing):
    """Topologie partagée entre budgets de satellites et puissances différentes."""
    pieces = frozenset(pieces_coords)
    allowed = space | pieces | existing
    neighbors = voisinage_alliances(allowed)
    composantes = {}
    for key in pieces:
        if key in composantes:
            continue
        groupe = {key}
        attente = [key]
        while attente:
            for voisin in neighbors[attente.pop()] & pieces - groupe:
                groupe.add(voisin)
                attente.append(voisin)
        groupe = frozenset(groupe)
        for batiment in groupe:
            composantes[batiment] = groupe
    fermetures = {
        key: frozenset().union((key,), *(composantes[b] for b in voisins & pieces))
        for key, voisins in neighbors.items()
    }
    return allowed, neighbors, fermetures


@lru_cache(maxsize=256)
def distances_alliances(pieces_coords, space, existing):
    """Distances 0/1 exactes, indépendantes du budget et de la puissance."""
    _, neighbors, _ = geometrie_alliances(pieces_coords, space, existing)
    distances = {}
    for destination in pieces_coords:
        couts = {destination: 0}
        file = deque([destination])
        while file:
            noeud = file.popleft()
            cout_noeud = int(noeud in space)
            distance_suivante = couts[noeud] + cout_noeud
            for voisin in neighbors[noeud]:
                if distance_suivante < couts.get(voisin, float('inf')):
                    couts[voisin] = distance_suivante
                    (file.append if cout_noeud else file.appendleft)(voisin)
        distances[destination] = couts
    return distances


def chercher_routes(puissances, space, existing, threshold, maximum, cible=None):
    pieces = dict(puissances)
    extension_ivits = bool(existing)
    allowed, neighbors, fermetures = geometrie_alliances(frozenset(pieces),frozenset(space),frozenset(existing))

    def adjacent(nodes):
        return set().union(*(neighbors[key] for key in nodes))

    def grow_buildings(nodes):
        return frozenset().union(*(fermetures[key] for key in nodes))

    if pieces and not extension_ivits:
        premier=grow_buildings({next(iter(pieces))})
        reste=pieces.keys()-premier
        if not reste:
            if cible==premier and sum(pieces.values())>=threshold:
                return ((tuple(sorted(premier)),()),),None
            return (),None
        second=grow_buildings({next(iter(reste))})
        if second==reste:
            if sum(pieces.values())<threshold or any(sum(pieces[c] for c in bloc)>=threshold
                                                     for bloc in (premier,second)):
                return (),None
            return relier_deux_groupes(premier,second,space,neighbors,maximum,2000 if cible is None else None)

    # Distance en nouveaux satellites vers chaque bâtiment. Les bâtiments traversés
    # sont gratuits, ce qui donne une borne optimiste pour écarter les branches.
    distances_completes = distances_alliances(frozenset(pieces),frozenset(space),frozenset(existing))
    # Préserver l'ordre des puissances et la sémantique de la borne historique.
    distances = {destination: distances_completes[destination] for destination in pieces}
    if cible is not None and any(
            any(couts.get(node, maximum+1)>maximum for node in cible | existing)
            for couts in distances.values()):
        return (),None

    # Même borne optimiste que précédemment : union des bâtiments
    # atteignables depuis AU MOINS une case de l'état. Un bit par bâtiment
    # évite de refaire une boucle sur chaque bâtiment pour chaque état.
    powers = tuple(pieces.values())
    # Chaque bâtiment devient accessible à partir d'une distance minimale.
    # Construire une fois les événements, puis les masques cumulatifs.
    # Même borne à chaque budget, sans rescanner toutes les distances.
    atteignables = []
    evenements = [dict() for _ in range(maximum+1)]
    for i, couts in enumerate(distances.values()):
        bit = 1 << i
        for node, d in couts.items():
            if node in allowed and 0 <= d <= maximum:
                ev = evenements[d]
                ev[node] = ev.get(node, 0) | bit
    courants = dict.fromkeys(allowed, 0)
    for ev in evenements:
        for node, masque in ev.items():
            courants[node] |= masque
        atteignables.append(courants.copy())

    @lru_cache(maxsize=4096)
    def puissance_masque(mask):
        return sum(p for i, p in enumerate(powers) if mask & (1 << i))

    def explorer(budget):
        frontier = ({grow_buildings(set(existing))} if extension_ivits
                    else {grow_buildings({key}) for key in pieces})
        winners = {}
        limite=None
        limite_frontiere = 2_000
        for cost in range(budget+1):
            if not frontier:
                break
            following = set()
            for connected in sorted(frontier, key=sorted):
                buildings = connected & pieces.keys()
                satellites = connected & space
                if sum(pieces[key] for key in buildings) >= threshold:
                    routes = winners.setdefault(frozenset(buildings), [])
                    if not routes or len(routes[0]) == cost:
                        routes.append(satellites)
                elif cost < budget:
                    restant = budget-cost
                    masques = atteignables[restant]
                    masque = 0
                    for node in connected:
                        masque |= masques[node]
                    if puissance_masque(masque) < threshold:
                        continue
                    for target in adjacent(connected) & space - connected:
                        # connected est déjà fermé : seule la nouvelle case
                        # peut toucher une composante encore absente.
                        following.add(connected | fermetures[target])

            if cible is not None and winners:
                # Un sous-ensemble suffisant à coût inférieur exclut une liaison plus longue.
                break
            if cible is None and len(following) > limite_frontiere:
                if limite is None:
                    limite = cost
                # Conserver en priorité un représentant de chaque groupe de bâtiments,
                # puis compléter le faisceau avec les états les plus puissants.
                def rang(nodes):
                    batiments = nodes & pieces.keys()
                    return (-sum(pieces[k] for k in batiments), tuple(sorted(nodes)))
                tries = sorted(following, key=rang)
                groupes = set()
                divers = []
                autres = []
                for nodes in tries:
                    groupe = frozenset(nodes & pieces.keys())
                    if groupe not in groupes:
                        groupes.add(groupe)
                        divers.append(nodes)
                    else:
                        autres.append(nodes)
                following = set((divers + autres)[:limite_frontiere])
            frontier = following
        return winners,limite

    def explorer_compact(budget):
        """Même faisceau automatique, avec ensembles représentés par des entiers."""
        # Bit le plus fort = première coordonnée dans l'ordre lexicographique.
        bits = {node: 1 << i for i, node in enumerate(reversed(sorted(allowed)))}
        coords = {bit: node for node, bit in bits.items()}

        def encoder(nodes):
            return sum(bits[node] for node in nodes)

        def decoder(mask):
            nodes = []
            while mask:
                bit = mask & -mask
                nodes.append(coords[bit])
                mask ^= bit
            return frozenset(nodes)

        masque_pieces = encoder(pieces)
        masque_espace = encoder(space)
        puissances_bits = {bits[node]: p for node, p in pieces.items()}
        adjacences = {bits[node]: encoder(v) for node, v in neighbors.items()}
        closures = {bits[node]: encoder(v) for node, v in fermetures.items()}
        # Transposer la borne : un masque de cases par bâtiment atteignable.
        # L'intersection avec l'état remplace l'union sur toutes ses cases.
        bornes = []
        for valeurs in atteignables:
            masques = [0] * len(powers)
            for node, potentiel in valeurs.items():
                while potentiel:
                    bit = potentiel & -potentiel
                    masques[bit.bit_length()-1] |= bits[node]
                    potentiel ^= bit
            bornes.append(tuple(zip(masques, powers)))

        def union_voisins(mask):
            bord = 0
            while mask:
                bit = mask & -mask
                bord |= adjacences[bit]
                mask ^= bit
            return bord

        bords_fermetures = {bit: union_voisins(mask) for bit, mask in closures.items()}

        @lru_cache(maxsize=4096)
        def puissance_groupe(groupe):
            total = 0
            while groupe:
                bit = groupe & -groupe
                total += puissances_bits[bit]
                groupe ^= bit
            return total

        init = ({encoder(grow_buildings(existing))} if extension_ivits
                else {closures[bits[node]] for node in pieces})
        frontier = {mask: union_voisins(mask) for mask in init}
        winners = {}
        limite = None
        plafond = 2000
        for cost in range(budget+1):
            if not frontier:
                break
            following = {}
            for connected, bord in frontier.items():
                buildings = connected & masque_pieces
                satellites = connected & masque_espace
                if puissance_groupe(buildings) >= threshold:
                    routes = winners.setdefault(buildings, [])
                    if not routes or routes[0].bit_count() == cost:
                        routes.append(satellites)
                elif cost < budget:
                    potentiel = 0
                    for masque, puissance in bornes[budget-cost]:
                        if connected & masque:
                            potentiel += puissance
                            if potentiel >= threshold:
                                break
                    if potentiel < threshold:
                        continue
                    targets = bord & masque_espace & ~connected
                    while targets:
                        bit = targets & -targets
                        nouveau = connected | closures[bit]
                        # Union associative : le bord ne dépend pas du trajet
                        # qui a conduit à cet ensemble de cases.
                        if nouveau not in following:
                            following[nouveau] = bord | bords_fermetures[bit]
                        targets ^= bit
            if len(following) > plafond:
                if limite is None:
                    limite = cost
                # A profondeur égale et puissance égale, aucun état distinct
                # ne peut être un sous-ensemble de l'autre : même nombre de
                # satellites, puissances strictement positives, réseau fixe.
                # Il n'existe donc pas de cas préfixe. L'ordre des masques
                # décroissants est exactement celui des tuples de coordonnées.
                retenus = couper_frontiere_compacte(following, masque_pieces,
                                                       puissance_groupe, plafond)
                following = {n: following[n] for n in retenus}
            frontier = following
        # Le tri canonique final de chercher_routes est inchangé.
        return {decoder(g): [decoder(s) for s in routes]
                for g, routes in winners.items()}, limite

    if cible is not None:
        for budget in range(maximum+1):
            winners,_=explorer(budget)
            if winners:
                routes=sorted(tuple(sorted(route)) for route in winners.get(cible,()))
                return tuple((tuple(sorted(cible)),sat) for sat in routes),None
        return (),None
    # Repli sur la référence pour toute géométrie hors des invariants
    # (ex. entrées artificielles à puissance nulle ou cases superposées).
    compact = not (space & (pieces.keys() | existing)) and all(p > 0 for p in pieces.values())
    winners,limite=(explorer_compact(maximum) if compact else explorer(maximum))
    resultats = []
    for buildings, routes in sorted(winners.items(), key=lambda item: sorted(item[0])):
        for satellites in sorted(routes, key=sorted):
            if (not satellites and not extension_ivits) or any(group < buildings and len(paths[0]) < len(satellites)
                                     for group, paths in winners.items()):
                continue
            resultats.append((tuple(sorted(buildings)), tuple(sorted(satellites))))
    return tuple(resultats), limite


def poser_anneau(position, pid, cible):
    q,r=map(str,cible)
    carte=position['map']
    case=carte[q][r]
    pieces=[{**b,'hasRing':1} if str(b['playerId'])==pid and b['buildingId']>=4 else b
            for b in case['buildings']]
    return {**carte,q:{**carte[q],r:{**case,'buildings':pieces}}}
