"""Tests ciblés : classification temporelle et non-double-comptage."""
from report import cle_expiration, penalite_renoncement

def option(**kwargs):
    c=dict(passe=False,construction=None,tech_utilisee=None,action=None,conflits=())
    c.update(kwargs)
    return c

assert cle_expiration('Institut Moweyds',option(),4)==('faction',0)
assert cle_expiration('Institut Firaks',option(),4)==('faction',0)
assert cle_expiration('Académie',option(),4)==('academie',0)
assert cle_expiration('Académie',option(construction=((1,2),8)),4) is None
assert cle_expiration('Action technologique',option(tech_utilisee=9),4)==('technologie',9)
assert cle_expiration('Puissance',option(action=3,conflits=(('action',3),)),4)==('partagee',3)
assert cle_expiration('Booster portée',option(action=14),4)==('personnelle',14)
assert cle_expiration('Laboratoire',option(),4) is None
assert cle_expiration('Laboratoire',option(),6)==('fin','Laboratoire')
assert cle_expiration('Passer',option(passe=True),6) is None
assert penalite_renoncement(5,2)==3
assert penalite_renoncement(-2,0)==0
assert penalite_renoncement(1,2)==0
print('Classification temporelle et pénalité incrémentale : OK')

# Sur le même plateau, seules la concurrence et les tuiles disponibles changent.
from copy import deepcopy
import json
from pathlib import Path
from notation import noter

position=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=position['gamestate']['active_player']
joueur=position['players'][pid]
joueur.update(raceId=17,terraBoard=[1,2,3],hasUsedPiAction=0,boosterId=12)
joueur['buildings']['9']=0
position['board'].update(roundNum=4,availBoosters=[9,3,13])
adversaires=[p for j,p in position['players'].items() if j!=pid]
for rival in adversaires:
    rival['hasPassed']=1

def comparer_pose():
    source=deepcopy(position)
    _,notes=noter(position,[])
    assert position==source
    pose=max(notes['Institut Moweyds'].values(),key=lambda n:n['priorite'])
    passage=max(notes['Passer'].values(),key=lambda n:n['priorite'])
    return pose,passage

pose,passage=comparer_pose()
assert pose['priorite']>passage['priorite']
bilan=pose['comparaison_anneau']
assert not bilan['prises'] and not bilan['ordre_expose'] and bilan['perte']==0
for rival in adversaires:
    rival.update(hasPassed=0,boosterId=1)
adversaires[-1]['boosterId']=2
pose,passage=comparer_pose()
bilan=passage['comparaison_anneau']
assert bilan['ordre_expose'] and bilan['prises'] and bilan['perte']>0
assert passage['priorite']>pose['comparaison_anneau']['plan']
assert bilan['repli'] not in [a['pris'] for a in bilan['prises']]
# Un adversaire peut rendre le meilleur booster de repli et jouer avant nous.
for rival,b in zip(adversaires,(2,6)):
    rival.update(boosterId=b,power=[0,0,0,6])
for j in position['players']:
    position.setdefault('income',{})[j]=[0,0,0,0,[],[],[],0]
joueur.update(power=[0,0,0,4],gold=0,ore=1,knowledge=0,techs=[],qic=0)
_,passage=comparer_pose()
bilan=passage['comparaison_anneau']
initiative=passage['initiative']
assert 'Puissance' in initiative['coup'] and initiative['coup'].split(' · +')[0]==initiative['menace'].split(' · +')[0]
assert initiative['repli']!=initiative['coup']
assert initiative['ecart']>0 and initiative['bonus']==round(.5*initiative['ecart'],2)
# Le même avantage s'applique sans action d'institut Moweyds.
joueur.update(raceId=1)
_,notes=noter(position,[])
assert 'Institut Moweyds' not in notes
assert any(n.get('initiative',{}).get('bonus',0)>0 for n in notes['Passer'].values())
joueur.update(raceId=17)
assert bilan['repli'] in [a['rendu'] for a in bilan['prises']]
adversaires[0]['hasPassed']=1
_,passage=comparer_pose()
assert not passage['comparaison_anneau']['ordre_expose']
assert 'initiative' not in passage
position['board']['roundNum']=6
pose,passage=comparer_pose()
assert pose['priorite']>passage['priorite']
assert 'initiative' not in passage
assert pose['comparaison_anneau']['derniere'] and not pose['comparaison_anneau']['ordre_expose']
joueur['hasUsedPiAction']=1
_,notes=noter(position,[])
assert 'Institut Moweyds' not in notes
assert all('comparaison_anneau' not in n for n in notes['Passer'].values())
print('Anneau avant passage : dominance, booster disputé, dernière manche et pouvoir utilisé vérifiés.')

# Deux joueurs peuvent viser le dernier niveau de la même piste après les revenus.
position=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=position['gamestate']['active_player']
for j,p in position['players'].items():
    p.update(raceId=1,techs=[],fedTiles=[{'fedTokenId':1,'isGreen':1}],knowledge=3,
             ore=0,gold=0,qic=0,power=[0]*4,hasPassed=0,research=[0,0,0,0,4,0,0])
    position.setdefault('income',{})[j]=[0,0,1,0,[],[],[],0]
position['board'].update(availBoosters=[10,13,5],roundNum=5)
_,notes=noter(position,[])
option=next(n for l,n in notes['Passer'].items() if 'Booster 10 ' in l)
assert 'Projet Gaia' in option['initiative']['coup']
assert option['initiative']['bonus']==option['initiative']['ecart']/2>0
for j,p in position['players'].items():
    if j!=pid:
        p['fedTiles']=[]
_,notes=noter(position,[])
assert all('initiative' not in n for n in notes['Passer'].values())
print('Initiative toutes factions : sommet accessible après revenu, rival éligible et repli vérifiés.')

# Une pose de Planète perdue strictement dominante et non disputée suffit
# pour exclure le bonus. Une concurrence, même sur la technologie, interdit la coupe.
from unittest.mock import patch
import report
import sequences

position=json.loads(Path(__file__).with_name('coup61.json').read_text())
pid=str(position['gamestate']['active_player'])
position['players'][pid].update(raceId=1,techs=[],fedTiles=[{'fedTokenId':1,'isGreen':1}],
    knowledge=4,ore=0,gold=0,qic=0,power=[0]*4,hasPassed=0,research=[0,0,4,0,0,0,0])
position['board'].update(roundNum=6,availFedTokens=[0]*8)
position['board']['lostFleet']['ships']=[]
avant=deepcopy(position)
choix={}
report.analyze(position,choix,ignorer_alliances=True)
nav={k:c for k,c in choix.items() if k[0]=='Recherche' and c['piste']==2}
assert len(nav)==1
sommet=('niveau 5','Navigation')
action=('action',12)
tech=('technologie avancée',13)
def classement(offres,menaces=(),rapide=True):
    return report.classer_ouvertures(position,pid,offres,rapide,lambda:menaces)

with patch.object(sequences,'noter_planete_perdue',wraps=sequences.noter_planete_perdue) as poses:
    assert classement(nav,[action])==[]
    poses.assert_not_called()
    dispute=classement(nav,[sommet])
    assert poses.call_count==1 and dispute[0][0]>0 and sommet in dispute[0][1]
    assert classement(nav,rapide=False)==dispute and poses.call_count==2
assert position==avant

# Borne insuffisante ou à égalité, pose impossible, bonus enchaîné et prise multiple.
def offre(gain,conflits,**options):
    return dict(next(iter(nav.values())),gain=gain,conflits=conflits,**options)

def essai(etat,g,c,minorer_pose=False):
    gain=c['borne'] if minorer_pose else c['gain']
    return ({'gain':gain},()) if gain is not None else None

ordinaire=offre(5,(action,),piste=None)
def comparer(borne,menaces=(),**options):
    pose=offre(7,(sommet,tech),borne=borne,**options)
    return classement({('A','direct'):ordinaire,('B','pose'):pose},menaces)

with patch.object(report,'appliquer',side_effect=essai) as rejouer, \
     patch.object(report,'valeur',lambda d,j:(d.get('gain',0),)), \
     patch.object(report,'estimation_initiative',lambda c:0):
    assert comparer(6,[action])==[]
    for rang in (comparer(5),comparer(4),comparer(None),comparer(6,[tech]),
                 comparer(6,tech=40),comparer(6,tuile=12)):
        assert [r[0] for r in rang]==[7,5,0]
    rejouer.reset_mock()
    offres={('X','hors cible'):offre(1,(sommet,)),
            ('Y','impossible'):offre(None,(action,tech)),
            ('Y','possible'):offre(1,(action,tech)),
            ('Y','doublon'):offre(1,(action,tech))}
    assert report.reponses_initiative(position,offres,frozenset([action]))=={
        frozenset([action,tech]):'Y · possible'}
    assert rejouer.call_count==2
print('Initiative rapide et complète, concurrence, égalité et prises multiples vérifiées.')
