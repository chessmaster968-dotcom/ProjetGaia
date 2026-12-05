"""Estimation de la réserve en équivalents PV, commune aux coups et aux suites."""
from dataclasses import dataclass, replace
from functools import lru_cache
from objectifs import REVENUS_TECH, scenarios_distance, valeur_distance, prime_distance_securisee, objectifs_fin, compteurs, EFFETS, gains_technologie
from conversions import Reserve
from boosters import BOOST, points_booster, points_passage
from factions import a_passe, qic_income

# Référentiel économique historique partagé. Les prix de menace et de
# renoncement restent des profils distincts, même lorsque des valeurs coïncident.
PRIX_RESSOURCES_REFERENCE = (.3,.75,.8,1.1)
PRIX_CREDIT, PRIX_MINERAI, PRIX_CONNAISSANCE, PRIX_QIC = PRIX_RESSOURCES_REFERENCE
PRIX_PUISSANCE_FILTRE = .22
PRIX_JETON_FILTRE = .25
PRIX_PUISSANCE_RENONCEMENT = .3
GAIN_GENERIQUE_FILTRE = .4
PRIX_MENACE = (.3,.65,.7,.22,.25)  # QIC : soustraction historique à coefficient entier 1.
ACTUALISATION_MANCHE_REFERENCE = .85


def horizon_actualise(debut, fin, origine=0):
    """Somme historique sur [debut, fin), sans arrondi ni formule fermée.
    Les appels conservent leurs horizons propres (revenu, action, accès).
    """
    return sum(ACTUALISATION_MANCHE_REFERENCE**(tour-origine) for tour in range(debut,fin))


def valeur_revenu_tech_reference(minerai,credits,connaissance):
    # Ordre historique distinct de la valorisation du revenu exporté.
    return PRIX_MINERAI*minerai+PRIX_CREDIT*credits+PRIX_CONNAISSANCE*connaissance


def stock_jetons_cycle(b):
    """Stock valorisé historiquement : Gaia et pierre-esprit inclus.
    Ce n'est pas le nombre de jetons immédiatement dépensables.
    """
    return b.i+b.ii+b.iii+b.gaia+int(b.pierre>=0)


@dataclass(frozen=True)
class Evaluation:
    manche: int
    multiplicateur: int
    charge: int
    nouveaux: int
    directs: int
    race: int = 0
    institut: bool = False
    flotte: bool = False
    revenus: tuple = ()
    dynamique: bool = True

    @classmethod
    def position(cls, position, pid):
        joueur = position['players'][pid]
        revenu = (position.get('income') or {}).get(pid) or []
        charge = sum(revenu[4]) if len(revenu)>4 else 0
        nouveaux = sum(revenu[5]) if len(revenu)>5 else 0
        directs = sum(revenu[6]) if len(revenu)>6 else 0
        # L'export donne le revenu du plateau hors booster.
        institut=not joueur['buildings']['9']
        double=joueur['raceId']==13 and institut
        return cls(position['board']['roundNum'], 2 if double else 1, charge, nouveaux, directs,
                   joueur['raceId'], institut, bool(position['board'].get('config',{}).get('lostFleet')),
                   tuple(revenu[:4]) if len(revenu)>=4 else ())

    # Besoin de référence : un petit programme de construction/recherche.
    # Les seuils sont des heuristiques, pas des coûts réglementaires.
    COEFFICIENTS = PRIX_RESSOURCES_REFERENCE
    BESOINS = (10,5,4,2)

    def ressources_reference(self, r):
        if self.manche==6:
            return self.points_ressources_fin(r)
        return PRIX_CREDIT*r.credits+PRIX_MINERAI*r.minerai+PRIX_CONNAISSANCE*r.connaissance+PRIX_QIC*r.qic

    def marginale(self, index, stock):
        base=self.COEFFICIENTS[index]
        besoin=self.BESOINS[index]
        # Le revenu prochain atténue le manque, sans remplacer le stock actuel.
        revenu=max(0,self.revenus[index]) if len(self.revenus)==4 else besoin
        horizon=min(1,max(0,(6-self.manche)/2))
        ratio=(max(0,stock)+.5*revenu*horizon)/besoin
        rarete=max(.60,min(1.65,1.65-.65*ratio))
        return base*rarete

    def ressources(self, r):
        if self.manche==6 or not self.dynamique:
            return self.ressources_reference(r)
        # Intégrale discrète : chaque unité additionnelle vaut moins que la
        # précédente. Dépenser une ressource rare a le même coût marginal
        # que celui que l'on aurait crédité en la gagnant.
        stocks=(r.credits,r.minerai,r.connaissance,r.qic)
        return sum(self.marginale(i,n) for i,stock in enumerate(stocks)
                   for n in range(max(0,stock)))

    def correction_ressources(self, avant, apres):
        return ((self.ressources(apres)-self.ressources(avant))-
                (self.ressources_reference(apres)-self.ressources_reference(avant)))

    def points_ressources_fin(self,r):
        """Conversions avant le décompte, avec plafonds 30/15/15."""
        b=r.bols
        pierre_chargee=b.pierre==3 or (b.pierre==2 and b.ii>0)
        sacrifice_pierre=int(b.pierre==2 and b.ii>0)
        jetons=b.iii+(b.ii-sacrifice_pierre)//2
        puissance=jetons*self.multiplicateur+3*int(pierre_chargee)
        minerai_disponible=r.minerai+r.qic+(r.gaiaformeurs if self.race==10 else 0)
        minerai=min(15,minerai_disponible)
        excedent_minerai=minerai_disponible-minerai
        # Un excédent de minerai peut devenir crédit. Les Hadsch Hallas
        # (institut) et Xenos (extension) peuvent aussi le recycler en connaissance.
        if (self.race==7 and self.institut) or (self.race==3 and self.flotte):
            monnaie=r.credits+puissance+excedent_minerai
            credits=min(30,monnaie)
            reste=monnaie-credits
            ajout=min(15-minerai,reste//3)
            savoir=min(15,r.connaissance+(reste-3*ajout)//4)
            return (credits+minerai+ajout+savoir)//3
        credits=min(30,r.credits+excedent_minerai)
        # Chez les Nevlas, un jeton III donne directement une connaissance.
        cout_savoir=self.multiplicateur if self.race==13 else 4
        meilleur=0
        for savoir in range(min(15-r.connaissance,puissance//cout_savoir)+1):
            reste=puissance-savoir*cout_savoir
            argent=min(30-credits,reste)
            ore=min(15-minerai,(reste-argent)//3)
            meilleur=max(meilleur,(credits+argent+minerai+ore+r.connaissance+savoir)//3)
        return meilleur

    def revenu_technologie(self, tile):
        minerai,credits,connaissance,charge=REVENUS_TECH.get(tile,(0,0,0,0))
        valeur=valeur_revenu_tech_reference(minerai,credits,connaissance)+.15*self.multiplicateur*charge
        return valeur*horizon_actualise(0,6-self.manche)

    def delta_revenu_technologie(self, tech, cover):
        """Gain net de revenu technologique, distinct du gain de PV."""
        return self.revenu_technologie(tech)-self.revenu_technologie(cover)

    def capacite_durable(self,b):
        """Capacité du moteur incluant le retour ultérieur des jetons Gaia."""
        return (b.i+b.ii+b.iii+b.gaia)*self.multiplicateur+3*int(b.pierre>=0)

    @lru_cache(maxsize=16384)
    def acces_puissance(self, b):
        """Première manche où les bols peuvent payer quatre et six puissances."""
        dates = [7,7]
        for manche in range(self.manche,7):
            puissance = b.iii*self.multiplicateur + 3*(b.pierre==3)
            for i,seuil in enumerate((4,6)):
                if puissance>=seuil and dates[i]==7:
                    dates[i]=manche
            if dates[1]<7 or manche==6:
                break
            # Maximiser la charge utilisable : recevoir les nouveaux jetons après
            # la charge si leur arrivée en I empêcherait le passage de II en III.
            options=[]
            for avant in (0,self.nouveaux):
                depart=replace(b,i=b.i+avant,iii=b.iii+self.directs)
                for priorite in (False,True):
                    fin=depart.charger(self.charge,priorite)[0]
                    options.append(replace(fin,i=fin.i+self.nouveaux-avant))
            b=max(options,key=lambda x:(x.iii*self.multiplicateur+3*(x.pierre==3),
                                        x.ii*self.multiplicateur+3*(x.pierre==2)))
            b=replace(b,i=b.i+(0 if self.race==1 else b.gaia),ii=b.ii+(b.gaia if self.race==1 else 0),
                      gaia=0,pierre=1 if b.pierre==0 else b.pierre)
        return tuple(dates)

    def valeur_acces(self,b):
        # Mesurer le handicap de reconstitution uniquement si le stock actif
        # est insuffisant. Dépenser normalement de III vers I préserve le moteur.
        capacite=(b.i+b.ii+b.iii)*self.multiplicateur+3*(b.pierre in (1,2,3))
        manque=0
        for seuil,date,prime in zip((4,6),self.acces_puissance(b),(1.2,.6)):
            if capacite<seuil:
                manque+=prime*horizon_actualise(self.manche,date,self.manche)
        return -manque

    def resilience_puissance(self, b):
        """Prime de capacité durable (heuristique), distincte de la charge disponible.

        Les jetons Gaia reviendront : leur transfert ne détruit pas le stock.
        Le multiplicateur Nevlas et la pierre-esprit augmentent la capacité.
        La rareté croît quadratiquement sous la capacité de référence de 7.
        Les revenus de nouveaux jetons résorbent progressivement le déficit.
        """
        horizon = max(0, 6-self.manche)
        if not horizon:
            return 0.0
        capacite = self.capacite_durable(b)
        cible = 7
        manque = lambda n: max(0, cible-n)**2
        valeur = -.55*manque(capacite)
        for tour in range(1, horizon+1):
            capacite += (self.nouveaux+self.directs)*self.multiplicateur
            valeur -= .30*ACTUALISATION_MANCHE_REFERENCE**(tour-1)*manque(capacite)
        # Horizon stratégique : 100/80/60/40/20/0 % selon la manche.
        return valeur*min(1, horizon/5)

    def reconstruction_jetons(self,b,minerai,n):
        """État reconstruit de n jetons et coût marginal du n-ième minerai.
        Les limites, horizons et agrégations restent propres à chaque profil.
        """
        prix=self.marginale(1,minerai-n) if self.dynamique else self.COEFFICIENTS[1]
        retabli=replace(b,iii=b.iii+n) if self.race==3 and self.flotte else replace(b,i=b.i+n)
        return prix,retabli

    def resilience_reconstituable(self, b, minerai=0):
        """Profil candidat : conserver la pénalité historique, mais autoriser
        une reconstitution volontaire payée au coût marginal des minerais.
        Ne pas présumer de revenus futurs inconnus ni créer de jetons gratuits.
        """
        valeur=self.resilience_puissance(b)
        if self.manche>=6:
            return valeur
        capacite=self.capacite_durable(b)
        cout=0.
        for n in range(1,min(minerai,max(0,(7-capacite+self.multiplicateur-1)//self.multiplicateur))+1):
            prix,retabli=self.reconstruction_jetons(b,minerai,n)
            cout+=prix
            valeur=max(valeur,self.resilience_puissance(retabli)-cout)
        return valeur

    @lru_cache(maxsize=16384)
    def cycle(self, b, minerai=0):
        if self.manche==6:
            return 0
        # Stock de remplacement : le minerai peut recréer un jeton I.
        stock = stock_jetons_cycle(b)
        valeur = .75*min(stock,8)
        # Valeur d'usage distincte du stock. Un jeton II est à mi-chemin.
        valeur += .30*self.multiplicateur*(b.iii+.5*b.ii)
        # Capacité réutilisable : une recharge de I à III coûte deux charges.
        # Scénario à revenus constants, avec rendement futur décroissant.
        for tour in range(1,7-self.manche):
            stock += self.nouveaux+self.directs
            disponibles = min(stock, self.charge/2+self.directs)
            valeur += .55*self.multiplicateur*disponibles*ACTUALISATION_MANCHE_REFERENCE**(tour-1)
        acces=self.valeur_acces(b)
        cout=0
        for n in range(1,min(minerai,6,max(0,6-b.i-b.ii-b.iii))+1):
            prix,retabli=self.reconstruction_jetons(b,minerai,n)
            cout+=prix
            acces=max(acces,self.valeur_acces(retabli)-cout)
        valeur+=acces+self.resilience_puissance(b)
        return valeur

    def cycle_reconstituable(self, b, minerai=0):
        """Comparer un état réel et des états reconstruits, à coût payé une fois.
        L'accès, la résilience et le stock utilisent la même reconstruction.
        Le modèle interne n'ajoute pas une deuxième reconstruction hypothétique.
        """
        meilleur=self.cycle(b,0)
        if self.manche>=6:
            return meilleur
        cout=0.
        for n in range(1,min(minerai,8)+1):
            prix,retabli=self.reconstruction_jetons(b,minerai,n)
            cout+=prix
            meilleur=max(meilleur,self.cycle(retabli,0)-cout)
        return meilleur

    def total(self, reserve):
        return self.ressources(reserve)+self.cycle(reserve.bols,reserve.minerai)


# Politique de notation historique, centralisée sans changement numérique.
# Les profils sont explicites : ne pas les harmoniser sans test différentiel.
def poids_objectifs(manche):
    return (manche+2)/8


def points_coup(coup,manche):
    return coup['pv']+poids_objectifs(manche)*(coup['pv_fin']+coup.get('correction_distance',0)+coup['recherche'])


def estimation_coup(coup,prime_flotte=0):
    """Filtre historique des suites : approximation économique, pas une note finale."""
    cr,o,k,q,pw,jetons,_=coup['cout']
    return (coup['pv']+coup['pv_fin']+coup.get('correction_distance',0)+coup['recherche']+prime_flotte
            -PRIX_CREDIT*cr-PRIX_MINERAI*o-PRIX_CONNAISSANCE*k-PRIX_QIC*q-PRIX_PUISSANCE_FILTRE*pw-PRIX_JETON_FILTRE*jetons
            +sum(coup['gains'].get(r,0)*v for r,v in [('minerai',PRIX_MINERAI),('credits',PRIX_CREDIT),('connaissance',PRIX_CONNAISSANCE),('qic',PRIX_QIC)]))


def estimation_coup_dynamique(position,pid,groupe,coup,modele=None,reserve=None,prime_flotte=0):
    """Profil candidat de présélection : approximation peu coûteuse.
    Ne change pas la politique historique ; utilisé pour mesurer les écarts.
    Valorise les ressources aux marges du même modèle que les états complets.
    """
    modele=modele if modele is not None else Evaluation.position(position,pid)
    reserve=reserve if reserve is not None else Reserve.joueur(position['players'][pid])
    cr,o,k,q,pw,jetons,_=coup['cout']
    cout=0.
    gain=0.
    for i,(nom,stock,depense) in enumerate(zip(
        ('credits','minerai','connaissance','qic'),
        (reserve.credits,reserve.minerai,reserve.connaissance,reserve.qic),(cr,o,k,q))):
        # Un paiement peut nécessiter des conversions : ne pas éliminer une
        # action légale simplement parce que le stock direct est insuffisant.
        cout+=sum(modele.marginale(i,max(0,stock-j-1)) for j in range(depense))
        gain+=sum(modele.marginale(i,max(0,stock-depense)+j)
                  for j in range(max(0,coup['gains'].get(nom,0))))
    valeur=points_coup(coup,modele.manche)+gain-cout-PRIX_PUISSANCE_FILTRE*pw-PRIX_JETON_FILTRE*jetons
    valeur+=.15*modele.multiplicateur*coup.get('charge',0)+.75*coup.get('jetons_i',0)
    valeur+=modele.delta_revenu_technologie(coup.get('tech'),coup.get('cover'))
    if groupe=='Académie':
        valeur+=delta_academie(position,pid,coup)
    if groupe=='Explorer':
        valeur+=prime_flotte
    return valeur


def score_initial(immediate,delta,delta_suite,revenu,valeur_academie,prime_flotte):
    """Composition historique de la note d'un paiement, sans arrondi intermédiaire."""
    return immediate+delta+delta_suite+revenu+valeur_academie+prime_flotte


# Les pénalités de plan ne sont pas des propriétés de l'état du plateau.
AJUSTEMENTS_PLAN = frozenset(('risque_adverse',))


def prolonger_composantes(depart,intermediaire,delta_suite):
    """Combine un delta de plan avec le changement d'état qui le précède.
    Les ajustements propres au plan sont transportés une seule fois.
    Toute composante inconnue reste une erreur explicite.
    """
    if set(depart)!=set(intermediaire):
        raise ValueError('Référentiels de valeur d’état incompatibles')
    if set(depart)-set(delta_suite):
        raise ValueError('Composante de valeur d’état absente du plan')
    inconnues=set(delta_suite)-set(depart)-AJUSTEMENTS_PLAN
    if inconnues:
        raise ValueError(f'Composantes de plan inconnues : {sorted(inconnues)}')
    return {k:(v if k in AJUSTEMENTS_PLAN else v+intermediaire[k]-depart[k])
            for k,v in delta_suite.items()}


def delta_composantes(avant,apres):
    """Différence de deux états sur le même référentiel de composantes."""
    return {k:apres[k]-v for k,v in avant.items()}


# Les filtres historiques ont des profils distincts. Leur regroupement ici
# ne doit pas masquer les différences de coefficients ni d'ordre d'addition.
# Une harmonisation numérique sera évaluée séparément.
def valeur_revenu_reference(revenu):
    return sum(v*c for v,c in zip(revenu[:4],Evaluation.COEFFICIENTS))


def cout_menace_reference(coup):
    c,o,k,q,pw,tokens,_=coup['cout']
    credit,minerai,connaissance,puissance,jeton=PRIX_MENACE
    return credit*c+minerai*o+connaissance*k+q+puissance*pw+jeton*tokens


def estimation_urgence(coup):
    cout=cout_menace_reference(coup)
    return (coup['pv']+coup['recherche']+(coup['pv_fin']+coup.get('correction_distance',0))-cout
            +GAIN_GENERIQUE_FILTRE*sum(coup['gains'].values()))


def estimation_recherche_adverse(coup):
    if coup['passe']:
        return 0
    cout=cout_menace_reference(coup)
    return coup['pv']+(coup['pv_fin']+coup.get('correction_distance',0))+coup['recherche']-cout+GAIN_GENERIQUE_FILTRE*sum(coup['gains'].values())


def estimation_anticipation(e):
    c,o,k,q,pw,tokens,_=e['cout']
    return e['pv']+(e['pv_fin']+e.get('correction_distance',0))+e['recherche']-PRIX_CREDIT*c-PRIX_MINERAI*o-PRIX_CONNAISSANCE*k-PRIX_QIC*q-PRIX_PUISSANCE_FILTRE*pw-PRIX_JETON_FILTRE*tokens+GAIN_GENERIQUE_FILTRE*sum(e['gains'].values())


def estimation_ouverture(coup):
    c,o,k,q,*_=coup['cout']
    return coup['pv']+(coup['pv_fin']+coup.get('correction_distance',0))+coup['recherche']-PRIX_CREDIT*c-PRIX_MINERAI*o-PRIX_CONNAISSANCE*k-PRIX_QIC*q


def estimation_renoncement(c2):
    cr,o,k,q,pw,tokens,_=c2['cout']
    return c2['pv']+(c2['pv_fin']+c2.get('correction_distance',0))+c2['recherche']+GAIN_GENERIQUE_FILTRE*sum(c2['gains'].values())-PRIX_CREDIT*cr-PRIX_MINERAI*o-PRIX_CONNAISSANCE*k-PRIX_QIC*q-PRIX_PUISSANCE_RENONCEMENT*pw-PRIX_JETON_FILTRE*tokens


def estimation_initiative(coup):
    return coup['pv']+coup['pv_fin']+coup.get('correction_distance',0)+coup['recherche']+GAIN_GENERIQUE_FILTRE*sum(coup['gains'].values())-PRIX_CREDIT*coup['cout'][0]-PRIX_MINERAI*coup['cout'][1]-PRIX_CONNAISSANCE*coup['cout'][2]


def valeur_action_academie(joueur, manche):
    """Valeur d'option de l'action personnelle, hors décompte réglementaire."""
    if int(joueur['buildings']['8']):
        return 0.0
    gain=1.2 if joueur['raceId']==10 else 1.1
    disponible=int(not a_passe(joueur) and not joueur.get('hasUsedAcademyAction'))
    return .65*gain*(disponible+horizon_actualise(1,7-manche))


def delta_academie(position,pid,coup):
    """Valeur historique d'une construction/utilisation d'académie en notation initiale.
    Les revenus du premier tour et l'option personnelle sont distincts.
    Ne pas réintégrer ce delta dans la valeur d'un état déjà simulé.
    """
    from actions import variation_revenu
    joueur=position['players'][pid]
    manche=position['board']['roundNum']
    delta=0.0
    if coup.get('construction'):
        _,cote=coup['construction']
        if manche<6:
            variation=variation_revenu(position,joueur,{**coup,'tech':0,'cover':0,'piste':0,'artefact':None})
            delta+=valeur_revenu_reference(variation)
        if cote==8:
            futur={**joueur,'buildings':{**joueur['buildings'],'8':0}}
            delta+=valeur_action_academie(futur,manche)-valeur_action_academie(joueur,manche)
    else:
        futur={**joueur,'hasUsedAcademyAction':1}
        delta+=valeur_action_academie(futur,manche)-valeur_action_academie(joueur,manche)
    return delta


def penalite_renoncement(valeur, deja_compte=0):
    """Ne facturer que la fraction de renoncement non déjà comptabilisée."""
    return round(max(0,valeur-max(0,deja_compte)),2)


def prime_urgence(score,secours,poids):
    """Priorité historique de sécurisation d'une cible disputée."""
    return round(min(4,max(0,score-max(0,secours))*poids*0.5),2)


def penalite_risque_suite(brut,repli):
    """Perte et pénalité historiques de la contestation de la suite."""
    perte=max(0.,brut-repli)
    return perte,round(.5*perte,2)


def delta_anticipation(continuation,reference,incomplet=False):
    """Coefficient historique : conservé jusqu'à calibration différentielle."""
    return 0 if incomplet else 0.65*(continuation-reference)


def potentiel_flotte(position,pid,explorer=None,reserve=None):
    """Valeur d'option marginale des accès, sans recherche de coups imbriquée.
    Les gains sont des avantages nets approximatifs, pas les PV bruts des actions.
    explorer permet une projection légère avant de construire l'état complet.
    """
    board=position['board']
    flotte=board.get('lostFleet') or {}
    if not board.get('config',{}).get('lostFleet'):
        return 0.0
    p=position['players'][pid]
    manche=board['roundNum']
    if manche>=6:
        return 0.0
    r=reserve if reserve is not None else Reserve.joueur(p)
    inc=(position.get('income') or {}).get(pid) or [0,0,0,0]
    horizon=horizon_actualise(0,6-manche)
    qic=min(1.,.35+.20*r.qic+.15*inc[3])
    if not qic_income(p):
        qic*=.55
    puissance=min(1.,.35+.10*(r.bols.iii+r.bols.ii//2)+.10*sum(inc[4] if len(inc)>4 else ()))
    science=min(1.,.4+.12*r.connaissance+.10*inc[2])
    minerai=min(1.,.4+.12*r.minerai+.10*inc[1])
    credit=min(1.,.4+.06*r.credits+.05*inc[0])
    _,metrics=compteurs(position,pid)
    standard=len({int(t.get('techId',0)) for t in p['techs'] if 1<=int(t.get('techId',0))<=9}
                 | {int(t.get('coveredTechId') or 0) for t in p['techs'] if 1<=int(t.get('coveredTechId') or 0)<=9})
    held={int(t.get('techId',0)) for t in p['techs']} | {int(t.get('coveredTechId') or 0) for t in p['techs']}
    vus=0
    valeur=0.
    for ship in flotte.get('ships',[]):
        type_=int(ship['type'])
        occupants=list(map(str,ship.get('playerIds',[])))
        if pid not in occupants and explorer!=type_:
            continue
        vus+=1
        concurrents=len(set(occupants)-{pid})
        partage=1/(1+.40*concurrents)
        actions=board.get('usedActions',[])
        def dispo(i):
            # Une action prise aujourd'hui reste disponible aux manches futures.
            return 1. if i<len(actions) and not actions[i] else .55
        if type_==18:
            recurrent=.85*science*dispo(37)+1.15*qic*bool(p['fedTiles'])*dispo(30)
        elif type_==16:
            recurrent=(.75+.22*min(5,standard))*qic*dispo(31)+1.05*minerai*dispo(35)
            recurrent+=.65*puissance*bool(p.get('numAvailGaiaformers') or p['research'][4]<4)*dispo(38)
        elif type_==15:
            recurrent=1.35*science*puissance*dispo(41)+(.55+.16*min(7,metrics['types']))*qic*dispo(32)+.8*credit*dispo(36)
        elif type_==17:
            recurrent=1.40*qic*dispo(34)+1.05*puissance*minerai*dispo(40)+.45*science*dispo(33)
        else:
            continue
        # Récompenses ponctuelles : uniquement si encore disponibles.
        ponctuel=.65 if ship.get('availFedTokenId') else 0.
        tech=ship.get('availTech')
        if tech and int(tech) not in held:
            ponctuel+=1.15
        if type_==18:
            artefacts=set(map(int,filter(None,ship.get('availArtifacts',[]))))-set(map(int,p.get('artifacts',[])))
            if artefacts:
                stock=r.bols.i+r.bols.ii+r.bols.iii
                faisabilite=min(1.,.25+.08*stock+.08*r.minerai)
                ponctuel+=faisabilite*(1.15+.35*min(3,len(artefacts))+.45*bool(artefacts & {12,13})*(6-manche)/5)
        valeur+=partage*(horizon*recurrent+ponctuel*min(1.,(6-manche)/2))
    if flotte.get('scoreBoard') and board.get('advTechs',[0]*7)[-1] and vus:
        # Accès progressif au seuil des trois navettes, pas la valeur brute de la tuile.
        valeur+=min(vus,3)*.35*min(1.,(6-manche)/2)
    return valeur


# Contrat des deux profils historiques. Le profil complet inclut les revenus
# et le booster ; le profil court conserve exactement les six termes utilisés
# par report et sequences. Aucune conversion implicite entre profils.
COMPOSANTES_COURTES=('pv','recherche','objectifs','ressources','puissance','technologies')
COMPOSANTES_COMPLETES=COMPOSANTES_COURTES+('revenu','booster')


def composantes_detaillees(position, pid, objectifs_arretes=None):
    """Socle nommé : sépare les options stratégiques des revenus technologiques.
    Le regroupement historique est assuré par l'adaptateur ci-dessous.
    """
    joueur = position['players'][pid]
    manche = position['board']['roundNum']
    recherche = 4 * sum(max(0, n-2) for n in joueur['research'][1:7])
    objectifs=0
    for obj in objectifs_fin(position) if objectifs_arretes is None else objectifs_arretes:
        if obj['id']==8 and objectifs_arretes is None:
            scenarios=scenarios_distance(position,obj['compteurs'])
            objectifs+=valeur_distance(scenarios,pid)+prime_distance_securisee(position,pid)
        else:
            objectifs+=obj['pv'][pid]
    poids = poids_objectifs(manche)
    estimation = Evaluation.position(position,pid)
    reserve = Reserve.joueur(joueur)
    passage=0
    if not a_passe(joueur) and manche==6:
        passage=points_passage(position,pid)
    elif not a_passe(joueur):
        tuiles=[t['techId'] for t in joueur['techs'] if not t.get('isCovered')
                and EFFETS.get(t['techId'],('',))[0]=='passage']
        if tuiles:
            metrics=compteurs(position,pid)[1]
            passage=sum(gains_technologie(t,'passage',metrics)['PV'] for t in tuiles)
    return dict(pv=joueur['score']+passage,recherche=poids*recherche,
                objectifs=poids*objectifs,ressources=estimation.ressources(reserve),
                puissance=estimation.cycle(reserve.bols,reserve.minerai),
                technologies=sum(estimation.revenu_technologie(t['techId']) for t in joueur['techs'] if not t.get('isCovered')),
                academies=valeur_action_academie(joueur,manche) if objectifs_arretes is None else 0,
                flotte=potentiel_flotte(position,pid) if objectifs_arretes is None else 0)


def composantes_courtes(position,pid,objectifs_arretes=None):
    detail=composantes_detaillees(position,pid,objectifs_arretes)
    # Préserver exactement le parenthésage historique et les six clés.
    detail['technologies']+=detail.pop('academies')+detail.pop('flotte')
    return detail


def valeur(position,pid,objectifs_arretes=None):
    """Adaptateur historique : tuple ordonné, sans revenu ni booster."""
    return tuple(composantes_courtes(position,pid,objectifs_arretes).values())


def composantes(etat,pid,objectifs_arretes=None):
    base=composantes_courtes(etat,pid,objectifs_arretes)
    pv,recherche,objectifs,ressources,cycle,technologies=base.values()
    p=etat['players'][pid]
    revenu=booster=0
    if etat['board']['roundNum']<6:
        if not a_passe(p):
            pv+=points_booster(etat,pid)
        elif p['boosterId'] in BOOST:
            cr,o,k,q,charge,jetons=BOOST[p['boosterId']]
            if not qic_income(p):
                o+=q
                q=0
            booster=PRIX_CREDIT*cr+PRIX_MINERAI*o+PRIX_CONNAISSANCE*k+PRIX_QIC*q+PRIX_PUISSANCE_FILTRE*charge+PRIX_JETON_FILTRE*jetons
        inc=(etat.get('income') or {}).get(pid)
        if inc:
            revenu=valeur_revenu_reference(inc)
            # Le revenu exporté contient déjà la prochaine perception de ces tuiles.
            for t in p['techs']:
                if not t.get('isCovered'):
                    o,cr,k,_=REVENUS_TECH.get(t['techId'],(0,0,0,0))
                    technologies-=valeur_revenu_tech_reference(o,cr,k)
    return dict(pv=pv,recherche=recherche,objectifs=objectifs,ressources=ressources,
                puissance=cycle,technologies=technologies,revenu=revenu,booster=booster)


def evaluation(etat,pid):
    return sum(composantes(etat,pid).values())
