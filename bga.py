"""Lecture de la phase depuis le catalogue livré avec chaque export BGA."""
from boosters import BOOSTERS

PHASES = {
    'statePlayerTurn', 'stateConvert', 'stateSetupPlacePI', 'stateSetupPlaceMine',
    'stateIncome', 'stateIncomeChoice', 'stateSetupChooseBooster', 'stateGainTech',
    'stateChargePwr', 'stateGaiaRace14', 'stateGaiaRace1', 'stateResearchAdv',
    'stateExtraMineBuild', 'statePlaceLost',
}


def lire_phase(position):
    etat=position['gamestate']
    nom=etat.get('name')
    numero=etat.get('id')
    catalogue=position.get('gamestates')
    entree={}
    if catalogue is not None and numero is not None:
        entree=catalogue.get(str(numero)) if isinstance(catalogue,dict) else None
        if not entree or not entree.get('name'):
            raise ValueError(f'Identifiant de phase BGA absent du catalogue : {numero}.')
        if nom and nom!=entree['name']:
            raise ValueError(f"Phase BGA incohérente : {numero} désigne {entree['name']}, export reçu avec {nom}.")
        nom=entree['name']
    if nom not in PHASES:
        if nom in ('gameEnd','stateScoring'):
            raise ValueError('Décompte final ou partie terminée : aucun coup à proposer.')
        if etat.get('type',entree.get('type')) in ('game','manager'):
            raise ValueError(f'Étape automatique BGA : {nom}. Attendre la prochaine décision de joueur.')
        raise ValueError(f'Phase BGA non simulée : {nom or "inconnue"} (identifiant {numero}).')
    board=position.get('board',{})
    selection=[*board.get('availBoosters',[]),*(p.get('boosterId') for p in position.get('players',{}).values())]
    for numero_booster in selection:
        if numero_booster and numero_booster not in BOOSTERS:
            raise ValueError(f'Identifiant de booster BGA non reconnu : {numero_booster}.')
    return {**position,'gamestate':{**etat,'name':nom}}
