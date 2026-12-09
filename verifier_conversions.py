"""Régressions sur les conversions intermédiaires et les réserves alternatives."""
import json
from pathlib import Path
from analyse import analyze
from conversions import Conversions
from factions import payment_solver

d=json.loads(Path(__file__).with_name('coup61.json').read_text())
p=d['players']['1']
p.update(raceId=10,gold=2,ore=0,qic=0,knowledge=0,power=[0]*4,numAvailGaiaformers=1)
mine=(2,1,0,0,0,0,0)
assert payment_solver(p,True)(*mine)==('gaiaformeur vers Gaia pour 1 QIC','1 QIC → 1 minerai')
# Une véritable cible de mine accessible par l'entrée principale.
voisin=next(h for row in d['map'].values() for h in row.values()
            if h['planetType'] in range(1,8) and not h['buildings'])
voisin['planetType']=3
p['research'][2]=5
from analyse import distance
origine_mine=next(h for row in d['map'].values() for h in row.values()
                  if any(b['playerId']==1 and b['buildingId']>=4 for b in h['buildings']))
voisin['q'],voisin['r']=origine_mine['q']+1,origine_mine['r']
assert any('gaiaformeur vers Gaia' in prep for _,_,prep in analyze(d)['Mine ordinaire'])
assert not list(Conversions(p,True).paiements((2,1,0,0,0,0,1)))
p.update(raceId=1,qic=1,power=[0,0,0,3])
options=list(Conversions(p,False).paiements(mine))
assert len({fin for _,fin in options})==len(options)
assert any(fin.qic==0 and fin.bols.iii==3 for _,fin in options)
assert any(fin.qic==1 and fin.bols.iii==0 for _,fin in options)
# Hadsch Hallas : connaissance → crédits → QIC.
p.update(raceId=7,gold=0,knowledge=4,qic=0,power=[0]*4)
assert payment_solver(p,False)(0,0,0,1,0,0)
p.update(raceId=5,knowledge=0,race5brainstonePos=3)
assert payment_solver(p,False)(3,0,0,0,0,0)
# Une dépense groupée des Nevlas suffit à produire deux minerais.
p.update(raceId=13,race5brainstonePos=-1,power=[0,0,0,3])
assert payment_solver(p,False)(0,2,0,0,0,0)
p.update(raceId=3,ore=1,power=[0]*4)
assert payment_solver(p,True)(0,0,0,0,1,0)
assert payment_solver(p,False)(0,0,0,0,1,0) is None
# Vérifier les cinq choix supplémentaires sur le coup témoin.
temoin=json.loads(Path(__file__).with_name('coup61.json').read_text())
r=analyze(temoin)
assert len(r['Mine via le Crépuscule'])==17 and sum(map(len,r.values()))==86
print('Conversions en chaîne, paiements alternatifs et 86 choix du coup témoin vérifiés.')

# La décision après l'action principale n'ouvre pas un deuxième tour.
temoin['gamestate']['name']='stateConvert'
choix=analyze(temoin)
assert set(choix)=={'Fin de tour'}
assert any(nom=='Terminer le tour' for nom,_,_ in choix['Fin de tour'])
assert any('III vers Gaia' in nom for nom,_,_ in choix['Fin de tour'])
assert any('6 PV de protoplanète' in nom for lignes in r.values() for nom,_,_ in lignes)

# Conversions de fin de partie, avec réserves pleines et pouvoirs de faction.
from evaluation import Evaluation
from conversions import Reserve
from puissance import Bols
def fin(c,o,k,q,bols,race=1,institut=False,gaiaformeurs=0):
    modele=Evaluation(6,2 if race==13 and institut else 1,0,0,0,race,institut,True)
    return modele.ressources(Reserve(c,o,k,q,bols,gaiaformeurs))
assert fin(0,0,0,0,Bols(0,0,4,1))==1
assert fin(0,0,0,0,Bols(0,0,1,0,2),5)==1
assert fin(0,0,0,0,Bols(0,0,0,0,0),5)==0
assert fin(0,0,0,1,Bols(0,0,0,0),10,gaiaformeurs=2)==1
assert fin(30,15,0,12,Bols(0,0,0,0))==15
assert fin(30,15,0,12,Bols(0,0,0,0),3)==16
assert fin(30,15,0,12,Bols(0,0,0,0),7,True)==16
assert fin(30,15,0,0,Bols(0,0,0,3),13,True)==16
assert fin(0,0,0,0,Bols(0,0,0,3),13,True)==2
assert fin(30,15,15,50,Bols(0,0,0,12))==20

# R-204 : les sept composantes du coût, au seuil et en dessous, sans autre réserve.
from copy import deepcopy
for i in range(7):
    joueur=deepcopy(temoin['players']['1'])
    joueur.update(raceId=1,gold=0,ore=0,knowledge=0,qic=0,power=[0]*4,
                  numAvailGaiaformers=0,race5brainstonePos=-1)
    cout=tuple(int(j==i) for j in range(7))
    assert not list(Conversions(joueur,True).paiements(cout))
    if i in (4,5):
        joueur['power'][3 if i==4 else 1]=1
    else:
        joueur[('gold','ore','knowledge','qic',None,None,'numAvailGaiaformers')[i]]=1
    assert next(Conversions(joueur,True).paiements(cout))[0]==()

# Un seul QIC peut donner un minerai ou un crédit, pas les deux simultanément.
from sequences import appliquer
position=deepcopy(temoin)
position['gamestate']['name']='statePlayerTurn'
p=position['players']['1']
p.update(raceId=1,gold=0,ore=0,knowledge=0,qic=2,power=[0]*4)
cout=(1,1,0,0,0,0,0)
assert Conversions(p,True).temoin(cout,False)
p['qic']=1
assert not Conversions(p,True).temoin(cout,False)
# Un coup autrefois payable est revérifié au moment de la simulation.
p['knowledge']=4
choix={}
analyze(position,choix,ignorer_alliances=True)
rech=next(e for (g,_),e in choix.items() if g=='Recherche')
assert appliquer(position,'Recherche',rech)
p['knowledge']=3
assert not appliquer(position,'Recherche',rech)
assert not analyze(position,ignorer_alliances=True).get('Recherche')


# Performance : une transition ne dépend pas de la réserve initiale.
# Comparer ordre, libellés et états complets, y compris les bols et Gaia.
from dataclasses import replace
for race in (1,3,5,7,10,13,14,15):
    joueur=deepcopy(temoin['players']['1'])
    joueur.update(raceId=race,gold=7,ore=2,knowledge=2,qic=1,
                  power=[0,2,4,3],race5brainstonePos=2 if race==5 else -1)
    moteur=Conversions(joueur,True)
    courant=moteur.depart
    autre=moteur._replace(depart=replace(courant,credits=3))
    attendu=tuple(moteur.transitions_brutes(courant))
    assert tuple(moteur.transitions(courant))==attendu
    hits=moteur.transitions_cache.cache_info().hits
    assert tuple(autre.transitions(courant))==attendu
    assert moteur.transitions_cache.cache_info().hits==hits+1
    for cout in ((1,1,0,0,0,0,0),(0,0,0,0,4,0,0),(0,0,0,0,0,2,0)):
        for garder in (False,True):
            premier=next(moteur.parcours(cout,garder_pierre=garder),None)
            assert moteur.temoin(cout,garder)==(None if premier is None else (premier[0],premier[1].bols))
print('Cache mutualisé et témoin direct : équivalence sur huit factions.')

# V115 : livret de base p.10 (plafonds) et p.16, action 9 (conversions).
# Exercices réglementaires indépendants de la note stratégique.
from report import prochaine_manche
from actions import ZERO
for race_v115 in range(1,19):
    source_v115=deepcopy(temoin)
    source_v115['gamestate'].update(name='statePlayerTurn',args=[])
    source_v115['board'].update(roundNum=3,availBoosters=[3,9,13])
    joueur_v115=source_v115['players']['1']
    joueur_v115.update(raceId=race_v115,gold=29,ore=14,knowledge=14,qic=20,
                      power=[0,0,0,0],hasPassed=1,race5brainstonePos=1 if race_v115==5 else -1)
    source_v115['income']={'1':[5,5,5,0,[],[],[],0]}
    avant_v115=deepcopy(source_v115)
    reserve_v115=Reserve.joueur(joueur_v115)
    s_v115=reserve_v115.changer(credits=1,minerai=1,connaissance=1,qic=1)
    assert (s_v115.credits,s_v115.minerai,s_v115.connaissance,s_v115.qic)==(30,15,15,21)
    assert s_v115.changer(credits=5,minerai=5,connaissance=5)==s_v115
    resultat_v115=prochaine_manche(source_v115,'1',3,ZERO,differer_gaia=True)
    j_v115=resultat_v115['players']['1']
    assert (j_v115['gold'],j_v115['ore'],j_v115['knowledge'])==(30,15,15),race_v115
    assert resultat_v115['board']['roundNum']==4 and source_v115==avant_v115

p_v115=deepcopy(temoin['players']['1'])
p_v115.update(raceId=1,gold=0,ore=0,knowledge=0,qic=0,
              power=[0,0,0,0],race5brainstonePos=-1)
m_v115=Conversions(p_v115,True)
for nom_v115,prix_v115,champ_v115 in (
    ('1 puissance → 1 crédit',1,'credits'),
    ('3 puissance → 1 minerai',3,'minerai'),
    ('4 puissance → 1 connaissance',4,'connaissance'),
    ('4 puissance → 1 QIC',4,'qic'),
):
    s_v115=replace(m_v115.depart,bols=Bols(0,0,0,prix_v115))
    attendu_v115=replace(s_v115,**{champ_v115:1},bols=Bols(0,prix_v115,0,0))
    assert dict(m_v115.transitions_brutes(s_v115))[nom_v115]==attendu_v115
    assert nom_v115 not in dict(m_v115.transitions_brutes(replace(s_v115,bols=Bols(0,0,0,prix_v115-1))))
for nom_v115,source_v115,destination_v115 in (
    ('1 QIC → 1 minerai','qic','minerai'),
    ('1 minerai → 1 crédit','minerai','credits'),
    ('1 connaissance → 1 crédit','connaissance','credits'),
):
    s_v115=replace(m_v115.depart,**{source_v115:1})
    attendu_v115=replace(m_v115.depart,**{destination_v115:1})
    assert dict(m_v115.transitions_brutes(s_v115))[nom_v115]==attendu_v115
    assert nom_v115 not in dict(m_v115.transitions_brutes(m_v115.depart))
s_v115=replace(m_v115.depart,minerai=1)
assert dict(m_v115.transitions_brutes(s_v115))['1 minerai → 1 jeton I']==replace(m_v115.depart,bols=Bols(0,1,0,0))
assert '1 minerai → 1 jeton I' not in dict(m_v115.transitions_brutes(m_v115.depart))
s_v115=replace(m_v115.depart,bols=Bols(0,0,2,0))
assert dict(m_v115.transitions_brutes(s_v115))['sacrifier en bol II']==replace(m_v115.depart,bols=Bols(0,0,0,1))
assert 'sacrifier en bol II' not in dict(m_v115.transitions_brutes(replace(s_v115,bols=Bols(0,0,1,0))))
print('V115 : plafonds et revenus des 18 factions, neuf conversions ordinaires et neuf seuils négatifs.')

# V118 — base p. 9/16/20/21 : sacrifice et acquisition de jetons.
# Les cas sont isolés du solveur de paiement ; comparer les réserves complètes.
for race in range(1,19):
    for ii in range(5):
        joueur=deepcopy(temoin['players']['1'])
        joueur.update(raceId=race,gold=0,ore=1,knowledge=0,qic=0,
                      power=[2,3,ii,1],race5brainstonePos=-1,numAvailGaiaformers=0)
        avant=deepcopy(joueur)
        moteur=Conversions(joueur,True)
        s=moteur.depart
        issues=dict(moteur.transitions(s))
        gain=issues['1 minerai → 1 jeton I']
        assert gain==replace(s,minerai=0,bols=Bols(2,4,ii,1)),(race,ii,'gain')
        nom='sacrifier en bol II'
        assert (nom in issues)==(ii>=2),(race,ii,'seuil')
        if ii>=2:
            assert issues[nom]==replace(s,bols=Bols(2+int(race==14),3,ii-2,2)),(race,ii,'sacrifice')
        joueur['ore']=0
        sans=Conversions(joueur,True)
        assert '1 minerai → 1 jeton I' not in dict(sans.transitions(sans.depart))
        joueur['ore']=1
        assert joueur==avant
# Taklons : la pierre compte comme un jeton, donc deux orientations
# distinctes lorsque la pierre et un jeton ordinaire sont dans le bol II.
joueur=deepcopy(temoin['players']['1'])
joueur.update(raceId=5,gold=0,ore=0,knowledge=0,qic=0,power=[2,3,1,1],
              race5brainstonePos=2,numAvailGaiaformers=0)
moteur=Conversions(joueur,True)
s=moteur.depart
issues=dict(moteur.transitions(s))
assert 'sacrifier en bol II' not in issues
assert issues['sacrifier la pierre-esprit en bol II']==replace(s,bols=Bols(2,3,0,2,-1))
assert issues['sacrifier pour charger la pierre-esprit']==replace(s,bols=Bols(2,3,0,1,3))
for position in (-1,0,1,3):
    joueur['race5brainstonePos']=position
    m=Conversions(joueur,True)
    assert not any(n.startswith('sacrifier') for n,_ in m.transitions(m.depart))
# Revenu de jetons indépendant des conversions, sans déplacement implicite.
from puissance import revenus
for i in range(4):
    for ii in range(4):
        for n in range(5):
            b=Bols(2,i,ii,3)
            assert revenus(b,[],[n])==[Bols(2,i+n,ii,3)]
print('V118 : 90 cas de sacrifice et gain (18 factions), pierre Taklons, 80 revenus de jetons.')


# V170 — base p. 16 et 20 ; extension p. 9, action 12.
# Les Hadsch Hallas peuvent préparer les six jetons par conversions libres
# avant l'action ; l'institut ne permet pas de payer directement en crédits.
for ip in (False, True):
    for credits in (2,3,4,17,18):
        j=deepcopy(temoin['players']['1'])
        j.update(raceId=7,gold=credits,ore=0,knowledge=0,qic=0,
                 power=[0]*4,race5brainstonePos=-1,numAvailGaiaformers=0)
        j['buildings']['9']=0 if ip else 1
        avant=deepcopy(j)
        m=Conversions(j,True)
        libres=dict(m.transitions_brutes(m.depart))
        for prix,nom,champ in ((3,'minerai','minerai'),(4,'connaissance','connaissance'),(4,'QIC','qic')):
            cle=f'{prix} crédits → 1 {nom}'
            assert (cle in libres)==(ip and credits>=prix),(ip,credits,cle)
            if cle in libres:
                assert libres[cle]==m.depart.changer(credits=-prix,**{champ:1})
        assert j==avant

# Toutes les répartitions de six jetons dans les trois bols sont légales,
# sans toucher à Gaia. Ne pas confondre valeur de puissance et jeton.
cout=(0,0,0,0,0,6,0)
for race,ip in ((1,False),(7,True),(13,True),(14,True),(5,True)):
    j=deepcopy(temoin['players']['1'])
    j.update(raceId=race,gold=0,ore=0,knowledge=0,qic=0,
             power=[2,3,3,3],race5brainstonePos=3 if race==5 else -1,
             numAvailGaiaformers=0)
    j['buildings']['9']=0 if ip else 1
    avant=deepcopy(j)
    m=Conversions(j,True)
    # issues() vérifie le paiement direct ; il ne fait aucune conversion libre.
    attendus=set()
    for garder in range(2 if race==5 else 1):
        for i in range(4):
            for ii in range(4):
                for iii in range(4):
                    if i+ii+iii+garder==3+int(race==5):
                        pierre=(3 if garder else -1) if race==5 else -1
                        attendus.add(Bols(2,i,ii,iii,pierre))
    obtenus={r.bols for r in m.issues(m.depart,cout)}
    assert obtenus==attendus,(race,obtenus,attendus)
    assert j==avant

# Paiement préparé avec l'institut Hadsch Hallas : six minerais achetés,
# puis convertis en jetons (ou ordonnés alternativement). Aucun paiement
# n'est possible avec 17 crédits ou avant l'institut.
for ip,credits,legal in ((True,18,True),(True,17,False),(False,18,False)):
    j=deepcopy(temoin['players']['1'])
    j.update(raceId=7,gold=credits,ore=0,knowledge=0,qic=0,
             power=[0]*4,race5brainstonePos=-1,numAvailGaiaformers=0)
    j['buildings']['9']=0 if ip else 1
    avant=deepcopy(j)
    m=Conversions(j,True)
    resultat=next(m.paiements(cout),None)
    assert (resultat is not None)==legal,(ip,credits,resultat)
    if resultat:
        chemin,fin=resultat
        assert chemin.count('3 crédits → 1 minerai')==6
        assert chemin.count('1 minerai → 1 jeton I')==6
        assert fin==Reserve(0,0,0,0,Bols(0,0,0,0),0)
    assert j==avant
print('V170 : conversions Hadsch Hallas, paiements de six jetons et pierre-esprit ; seuils et immutabilite.',flush=True)
