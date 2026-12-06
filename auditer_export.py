"""Contrôles en lecture seule sur les exports BGA. Voir --help."""
import argparse
import json
import hashlib
import subprocess
from pathlib import Path

from factions import a_passe
from actions import identifiant
from analyse import analyze, ACTIONS_PERSONNELLES
from bga import lire_phase
from conversions import Conversions
from plans import jouer
from objectifs import pistes, technologies

CHAMPS_JOUEUR=('gold','ore','knowledge','qic','power','race5brainstonePos','research',
               'buildings','raceId','score','boosterId','hasPassed','hasUsedAcademyAction',
               'hasUsedPiAction','numAvailGaiaformers','numGaiaformersInGaiaArea',
               'techs','fedTiles','numShuttles','artifacts','activeTinkerTokenId','remainingTinkerTokens')


# Version publique du client BGA citée dans le référentiel.
CLIENT_260921 = {'gpj-actions.js': '0aca36e6677d978f7aaf41da943792c84dd69b8fc581e18615022b7fda200eb0',
 'gpj-bonusTiles.js': '7a12b8101fd037c54d5d91d87c21d585067ff6a8ce4c32de69eab62d1742884c',
 'gpj-factions.js': 'f58acf30d4dca76c985c5b4d40be0e6d3967437a4b36b42a4cdf62b7e280f5a5',
 'gpj-research.js': '5ea126d71d5eb4fc986d9bc82641721f46d4eca227d352c39596a205996045c0'}


def verifier_client(position,dossier):
    modules={}
    for nom,signature in CLIENT_260921.items():
        contenu=(dossier/nom).read_bytes().replace(b'\r\n',b'\n')
        if hashlib.sha256(contenu).hexdigest()!=signature:
            raise ValueError(f'Version du module BGA à examiner : {nom}')
        modules[nom]=contenu.decode()
    # Appeler le calcul du client de référence hors ligne, sur les mêmes joueurs.
    programme="""
    const fs=require('node:fs'),vm=require('node:vm');
    const {sources,players,board}=JSON.parse(fs.readFileSync(0,'utf8'));
    let tiles;
    const ctx={_:text=>text,GPJ:{players,board,FACTION_BAL_TAKS:10,BUILDING_PI:9,
      isLostFleetEnabled:()=>Boolean(board.config?.lostFleet),addSubtitleMessage:()=>{}},
      document:{getElementById:id=>({classList:{add:()=>tiles.add(Number(id.match(/gpj-techTile([0-9]+)/)[1]))}})}};
    for(const source of sources)vm.runInNewContext(source,ctx,{timeout:1000});
    const result={};
    for(const id of Object.keys(players)){
      ctx.GPJ.playerId=Number(id);
      ctx.GPJ.player=players[id];
      tiles=new Set();
      ctx.GPJ.highlightAvailableTechs();
      result[id]={pistes:[false,true].map(advanced=>
        ctx.GPJ.getAvailableResearch(id,false,false,advanced).flatMap((n,i)=>n?[i]:[])),
        technologies:[...tiles].sort((a,b)=>a-b)};
    }
    process.stdout.write(JSON.stringify({joueurs:result,boosters:ctx.GPJ.boosterTileActions}));
    """
    sources=[modules[n] for n in ('gpj-research.js','gpj-actions.js','gpj-bonusTiles.js')]
    sortie=subprocess.run(['node','-e',programme],text=True,capture_output=True,check=True,timeout=10,
        input=json.dumps({'sources':sources,'players':position['players'],'board':position['board']}))
    reference=json.loads(sortie.stdout)
    ecarts={}
    for pid,attendu in reference['joueurs'].items():
        obtenu={'pistes':[pistes(position,pid),pistes(position,pid,1)],
                'technologies':sorted({t for t,_,_ in technologies(position,pid)[0]})}
        if obtenu!=attendu:
            ecarts[pid]={'client':attendu,'moteur':obtenu}
    ids_boosters={str(n):ACTIONS_PERSONNELLES[g] for n,g in
                  [(1,'Booster terraformation'),(2,'Booster portée'),(14,'Booster Projet Gaia')]}
    if reference['boosters']!=ids_boosters:
        ecarts['boosters']={'client':reference['boosters'],'moteur':ids_boosters}
    return {'version':'260921-2211','modules':len(modules),'joueurs':len(reference['joueurs']),'ecarts':ecarts}


def verifier_choix(position):
    position=lire_phase(position)
    etat=position['gamestate']
    effets={}
    analyze(position,effets)
    phase=etat['name']
    if phase=='stateSetupChooseBooster':
        famille='Booster initial'
        attendus=[] if position['players'][str(etat['active_player'])].get('boosterId') else position['board']['availBoosters']
        commande='actionChooseBoosterTile'
    elif phase=='statePlayerTurn':
        famille='Passer'
        attendus=[0] if position['board']['roundNum']==6 else position['board']['availBoosters']
        if a_passe(position['players'][str(etat['active_player'])]):
            attendus=[]
        commande='actionPass'
    else:
        return {'phase':phase,'controle':'Aucun inventaire indépendant des choix pour cette phase'}
    generes=[int(e['booster_suivant'] or 0) for (g,_),e in effets.items() if g==famille]
    if 'possibleactions' in etat and commande not in etat['possibleactions']:
        attendus=[]
    return dict(phase=phase,famille=famille,attendus=sorted(map(int,attendus)),generes=sorted(generes),
                perimetre='phase entière' if phase=='stateSetupChooseBooster' else 'passage uniquement')


def rejouer(avant,conversions,action=None,paiement=None):
    etat=lire_phase(avant)
    pid=str(etat['gamestate']['active_player'])
    p=etat['players'][pid]
    if conversions:
        if etat['gamestate']['name'] not in ('statePlayerTurn','stateConvert','stateExtraMineBuild'):
            raise ValueError('Conversions de tour indisponibles dans cette phase')
        moteur=Conversions(p,bool(etat['board']['config'].get('lostFleet')))
        solde=moteur.depart
        for libelle in conversions:
            possibilites=[s for nom,s in moteur.transitions(solde) if nom==libelle]
            if len(possibilites)!=1:
                raise ValueError(f'Conversion indisponible ou ambiguë : {libelle}')
            solde=possibilites[0]
        joueur=solde.bols.appliquer(p)
        joueur.update(gold=solde.credits,ore=solde.minerai,knowledge=solde.connaissance,
                      qic=solde.qic,numAvailGaiaformers=solde.gaiaformeurs)
        if p['raceId']==10:
            joueur['numGaiaformersInGaiaArea']=p.get('numGaiaformersInGaiaArea',0)+p['numAvailGaiaformers']-solde.gaiaformeurs
        etat={**etat,'players':{**etat['players'],pid:joueur}}
    if action:
        effets={}
        analyze(etat,effets)
        for (g,_),e in effets.items():
            if identifiant(g,e)==action:
                retour=jouer(etat,g,e,indice_paiement=paiement)
                if retour:
                    return retour
        raise ValueError('Coup ou paiement indisponible')
    return etat


def champs_de_jeu(position):
    valeurs={}
    for pid,p in position['players'].items():
        for champ in CHAMPS_JOUEUR:
            if champ in p:
                valeurs[f'joueurs.{pid}.{champ}']=p[champ]
    valeurs['phase']=position['gamestate'].get('name')
    valeurs['joueur_actif']=str(position['gamestate'].get('active_player') or '')
    for nom in ('passOrder','playerorder'):
        valeurs[nom]=list(map(str,position.get(nom,[])))
    valeurs['income']=position.get('income')
    for nom in ('roundNum','usedActions','availBoosters','availFedTokens','advTechs','techs','bonusFedToken','lostFleet'):
        valeurs['plateau.'+nom]=position['board'].get(nom)
    for q,rang in position['map'].items():
        for r,case in rang.items():
            valeurs[f'carte.{q}.{r}']=(case['planetType'],sorted(
                (str(b['playerId']),b['buildingId'],int(b.get('isPartOfFed',0)),int(b.get('hasRing',0)))
                for b in case['buildings']))
    return valeurs


def comparer(avant,apres,conversions,action=None,paiement=None):
    if set(avant['players'])!=set(apres['players']):
        raise ValueError('Les deux exports doivent concerner les mêmes joueurs')
    if any(avant['board'].get(champ)!=apres['board'].get(champ)
           for champ in ('roundBonus','endGameBonus','config')):
        raise ValueError('Les deux exports décrivent des configurations de partie différentes')
    if avant.get('notifications',{}).get('move_nbr',0)>apres.get('notifications',{}).get('move_nbr',0):
        raise ValueError('Les exports sont en ordre chronologique inverse')
    simule=champs_de_jeu(rejouer(avant,conversions,action,paiement))
    observe=champs_de_jeu(apres)
    return {k:{'simule':simule.get(k),'observe':observe.get(k)}
            for k in sorted(simule.keys()|observe.keys()) if simule.get(k)!=observe.get(k)}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('avant',type=Path)
    parser.add_argument('--apres',type=Path,help='Export observé après les décisions indiquées')
    parser.add_argument('--conversion',action='append',default=[],help='Libellé de conversion, dans l’ordre')
    parser.add_argument('--action',help='Identifiant stable du coup à rejouer après les conversions')
    parser.add_argument('--paiement',type=int,help='Indice de paiement à partir de zéro')
    parser.add_argument('--client',type=Path,help='Dossier des quatre modules publics BGA 260921-2211 à comparer')
    args=parser.parse_args()
    avant=json.loads(args.avant.read_text())
    if (args.conversion or args.action or args.paiement is not None) and not args.apres:
        parser.error('Le rejeu nécessite --apres')
    if args.paiement is not None and not args.action:
        parser.error('--paiement nécessite --action')
    if args.client and args.apres:
        parser.error('Choisir le contrôle du client ou le rejeu')
    if args.client:
        resultat=verifier_client(lire_phase(avant),args.client)
        ok=not resultat['ecarts']
    elif args.apres:
        resultat=comparer(avant,json.loads(args.apres.read_text()),args.conversion,args.action,args.paiement)
        ok=not resultat
    else:
        resultat=verifier_choix(avant)
        ok='attendus' in resultat and resultat['attendus']==resultat['generes']
    print(json.dumps(resultat,ensure_ascii=False,indent=2))
    raise SystemExit(0 if ok else 1)
