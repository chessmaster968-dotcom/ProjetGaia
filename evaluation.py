"""Estimation de la réserve en équivalents PV, commune aux coups et aux suites."""
from dataclasses import dataclass
from objectifs import REVENUS_TECH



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
                   joueur['raceId'], institut, bool(position['board'].get('config',{}).get('lostFleet')))

    def ressources(self, r):
        if self.manche==6:
            return self.points_ressources_fin(r)
        return .3*r.credits+.75*r.minerai+.8*r.connaissance+1.1*r.qic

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
        valeur=.75*minerai+.3*credits+.8*connaissance+.15*self.multiplicateur*charge
        return valeur*sum(.85**tour for tour in range(6-self.manche))

    def cycle(self, b):
        if self.manche==6:
            return 0
        # Stock de remplacement : le minerai peut recréer un jeton I.
        stock = b.i+b.ii+b.iii+b.gaia+int(b.pierre>=0)
        valeur = .75*min(stock,8)
        # Valeur d'usage distincte du stock. Un jeton II est à mi-chemin.
        valeur += .30*self.multiplicateur*(b.iii+.5*b.ii)
        # Capacité réutilisable : une recharge de I à III coûte deux charges.
        # Scénario à revenus constants, avec rendement futur décroissant.
        for tour in range(1,7-self.manche):
            stock += self.nouveaux+self.directs
            disponibles = min(stock, self.charge/2+self.directs)
            valeur += .55*self.multiplicateur*disponibles*.85**(tour-1)
            # Un faible stock limite aussi les actions à 4 ou 6 puissances
            # et les dépenses qui requièrent de défausser plusieurs jetons.
            valeur += .35*min(stock,6)*.85**(tour-1)
        return valeur

    def total(self, reserve):
        return self.ressources(reserve)+self.cycle(reserve.bols)
