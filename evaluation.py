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

    @classmethod
    def position(cls, position, pid):
        joueur = position['players'][pid]
        revenu = (position.get('income') or {}).get(pid) or []
        charge = sum(revenu[4]) if len(revenu)>4 else 0
        nouveaux = sum(revenu[5]) if len(revenu)>5 else 0
        directs = sum(revenu[6]) if len(revenu)>6 else 0
        # Au passage le booster actuel est rendu. Ne pas promettre son revenu.
        booster = joueur.get('boosterId')
        charge = max(0, charge - {2:2, 9:4, 14:2}.get(booster,0))
        nouveaux = max(0, nouveaux - (2 if booster==4 else 0))
        double = joueur['raceId']==13 and not joueur['buildings']['9']
        return cls(position['board']['roundNum'], 2 if double else 1, charge, nouveaux, directs)

    def ressources(self, r):
        if self.manche==6:
            return (r.credits+r.minerai+r.connaissance+r.qic)//3
        return .3*r.credits+.75*r.minerai+.8*r.connaissance+1.1*r.qic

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
