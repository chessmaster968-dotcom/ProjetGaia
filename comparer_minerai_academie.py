"""Rejouer les deux ordres du coup 116, avec la tuile 3 et la piste Navigation."""
import json
from pathlib import Path

from analyse import analyze
from evaluation import composantes, evaluation
from plans import activer, jouer, meilleure_action
from notation import ordre_adverse, statut_adverse


def choix(etat,joueur,action):
    actif=activer(etat,joueur)
    effets={}
    analyze(actif,effets,ignorer_alliances=True)
    for (groupe,_),effet in effets.items():
        if action=='minerai':
            correspond=groupe=='Puissance' and effet['action']==2
        elif action=='bricolage':
            correspond=groupe=='Bricolage' and effet['construction']==((8,-6),4)
        elif action=='académie':
            correspond=(groupe=='Académie' and effet['construction']==((4,-2),8)
                        and effet['tech']==3 and effet['piste']==2)
        else:
            raise ValueError(f'Action inconnue : {action}')
        if correspond:
            return actif,groupe,effet


def paiements(option):
    if option is None:
        return
    actif,groupe,effet=option
    premier=jouer(actif,groupe,effet)
    if premier:
        yield premier
        trace=premier['derniere_action']
        for i in range(trace['nombre_paiements']):
            if i!=trace['indice_paiement']:
                yield jouer(actif,groupe,effet,indice_paiement=i)


def reponses(apres,pid,scenario):
    etat=apres
    coups=[]
    for j,p in ordre_adverse(activer(apres,pid)):
        if statut_adverse(p)!='peut jouer':
            continue
        force=choix(etat,j,'minerai') if scenario=='prise' else None
        if force:
            etat=jouer(*force)
            coups.append('Puissance · 2 minerais')
        else:
            _,etat,label=meilleure_action(etat,j)
            coups.append(label)
    return etat,coups


def comparer(position,actions,scenario):
    pid=str(position['gamestate']['active_player'])
    if scenario=='passés':
        position={**position,'players':{j:{**p,'hasPassed':1} if j!=pid else p
                                        for j,p in position['players'].items()}}
    depart=composantes(position,pid)
    def branches(etat,restantes,traces,reactions):
        if restantes==('libre',):
            option=meilleure_action(etat,pid,toutes=True)
            if option:
                score,fin,label=option
                trace={**fin['derniere_action'],'libelle':label}
                yield score,fin,traces+[trace],reactions
            return
        for suivant in paiements(choix(etat,pid,restantes[0])):
            historique=traces+[suivant['derniere_action']]
            if len(restantes)==1:
                yield evaluation(suivant,pid),suivant,historique,reactions
            else:
                retour,coups=reponses(suivant,pid,scenario)
                yield from branches(retour,restantes[1:],historique,reactions+[coups])
    meilleur=max(branches(position,actions,[],[]),key=lambda b:b[0],default=None)
    if meilleur is None:
        return {'possible':False}
    score,fin,traces,coups=meilleur
    effets={}
    analyze(activer(fin,pid),effets,ignorer_alliances=True)
    mines={e['construction'][0] for (g,_),e in effets.items() if g=='Mine ordinaire'}
    constructions={(g,e['construction'][0]) for (g,_),e in effets.items()
                   if e['construction'] and e['construction'][1]==4}
    arrivee=composantes(fin,pid)
    return dict(possible=True,note=round(score-sum(depart.values()),3),
                composantes={k:round(v-depart[k],3) for k,v in arrivee.items()},
                reponses=coups,dernier_coup=traces[-1].get('libelle',actions[-1]),paiements=[t['paiement'] for t in traces],
                intermediaire=traces[0]['apres'],fin=fin['derniere_action']['apres'],
                mines_ordinaires=sorted(mines),constructions_mine=sorted(constructions))


if __name__=='__main__':
    position=json.loads((Path(__file__).parent/'positions_temoin/briconautes_116.json').read_text())
    for scenario in ('passés','moteur','prise'):
        for actions in [('minerai','académie'),('académie','minerai'),
                        ('minerai','académie','bricolage'),('académie','bricolage','minerai'),
                        ('minerai','académie','libre'),('académie','bricolage','libre')]:
            print(json.dumps([scenario,actions,comparer(position,actions,scenario)],ensure_ascii=False))
