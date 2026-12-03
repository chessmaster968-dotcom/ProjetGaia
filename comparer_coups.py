"""Comparer deux actions précises de la manche avec une réponse par rival actif."""
from actions import identifiant
from analyse import analyze
from evaluation import evaluation
from notation import ordre_adverse, statut_adverse
from plans import activer, meilleure_action, paiements


def generer(position):
    effets={}
    lignes=analyze(position,effets)
    for g,choix in lignes.items():
        for label,cout,_ in choix:
            effets[g,label]['cout_affiche']=cout
    return effets


def ordre_impose(position,pid,premier,second,id_second):
    groupe,effet=premier
    if effet['passe']:
        return {'raison':'Le passage termine tes actions pour cette manche.'}
    meilleur=None
    for etat in paiements((position,groupe,effet)):
        trace=etat['derniere_action']
        rivaux=[]
        for j,p in ordre_adverse(etat):
            if statut_adverse(p)!='peut jouer':
                continue
            reponse=meilleure_action(etat,j)
            if reponse is None:
                break
            _,etat,label=reponse
            rivaux.append([p.get('name') or j,label])
        else:
            retour=activer(etat,pid)
            for (g,label),e in generer(retour).items():
                if g!=second or identifiant(g,e)!=id_second:
                    continue
                for fin in paiements((retour,g,e)):
                    score=evaluation(fin,pid)
                    if meilleur is None or score>meilleur[0]:
                        meilleur=score,fin,trace,rivaux,e['cout_affiche']
    if meilleur is None:
        return {'raison':'Aucun enchaînement trouvé avec les réponses adverses et les paiements examinés.'}
    score,fin,trace,rivaux,cout_second=meilleur
    dernier=fin['derniere_action']
    suites=generer(activer(fin,pid))
    disponibles={identifiant(g,e):g+' · '+l for (g,l),e in suites.items()}
    mines=sorted({e['construction'][0] for e in suites.values() if e['construction'] and e['construction'][1]==4})
    return dict(note=round(score-evaluation(position,pid),3),traces=[trace,dernier],
                couts=[effet['cout_affiche'],cout_second],rivaux=rivaux,suites=disponibles,mines=mines)


def comparer(position,selection):
    effets=generer(position)
    a,b=map(tuple,selection)
    if a==b or a not in effets or b not in effets:
        raise ValueError('Sélectionner deux coups distincts du classement actuel.')
    pid=str(position['gamestate']['active_player'])
    resultats=[]
    for x,y in ((a,b),(b,a)):
        resultats.append(ordre_impose(position,pid,(x[0],effets[x]),y[0],identifiant(y[0],effets[y])))
    ensembles=[r.pop('suites',None) for r in resultats]
    for i,choix in enumerate(ensembles):
        if choix is not None:
            autres=ensembles[1-i]
            resultats[i]['nombre']=len(choix)
            resultats[i]['suites_detail']=sorted(label for cle,label in choix.items() if autres is None or cle not in autres)
    return resultats
