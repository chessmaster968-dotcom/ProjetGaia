// F1/F2 : diagnostic géographique indépendant, sans modifier la position.
export const WEIGHTS=Object.freeze({geographie:25,economie:20,objectifs:20,recherche:15,concurrence:10,flotte:10});
const NAMES=['','Terraniens','Lantides','Xenos','Gleens','Taklons','Ambas','Hadsch Hallas','Ivits','Géodens','Bal T’aks','Firaks','Bescods','Nevlas','Itars','Tinkéroïdes','Darkaniens','Moweyds','Géants de l’espace'];
const HOME=[0,1,1,4,4,5,5,2,2,3,3,6,6,7,7,11,11,12,12];
export function distance(a,b){const q=a.q-b.q,r=a.r-b.r;return Math.max(Math.abs(q),Math.abs(r),Math.abs(q+r));}
export function analyzeSetup(d){
 const phase=d?.gamestate?.name, board=d?.board;
 if(!board || board.roundNum!==0 || !['stateSetupChooseRace','stateSetupDraft','stateSetupAddDraft','stateSetupBanRace'].includes(phase))throw Error('Export hors phase de sélection des factions.');
 const fleet=!!board.config?.lostFleet, max=fleet?18:14;
 const assigned=Object.values(d.players??{}).map(p=>p.raceId).filter(Boolean);
 const banned=new Set(board.bannedRaces??[]);
 const candidates=phase==='stateSetupDraft'?(board.draftRaces??[]):Array.from({length:max},(_,i)=>i+1).filter(id=>!assigned.some(a=>HOME[a]===HOME[id])&&!banned.has(id));
 const cells=Object.values(d.map??{}).flatMap(Object.values);
 if(!cells.length)throw Error('Carte absente.');
 const planets=cells.filter(c=>[1,2,3,4,5,6,7,8,9,11,12].includes(c.planetType));
 const rows=[...new Set(candidates)].filter(id=>Number.isInteger(id)&&id>=1&&id<=max).map(id=>{
  const homes=planets.filter(c=>c.planetType===HOME[id]&&!c.buildings?.length);
  const sites=homes.map(c=>({q:c.q,r:c.r,sector:c.tileNum,nearby:planets.filter(p=>p!==c&&distance(c,p)<=2).length}));
  sites.sort((a,b)=>b.nearby-a.nearby||a.q-b.q||a.r-b.r);
  return {id,name:NAMES[id],homeType:HOME[id],homeCount:homes.length,sites,nearbyMax:sites[0]?.nearby??0};
 });
 return {phase,fleet,rows,weights:WEIGHTS,roundBonus:board.roundBonus,endGameBonus:board.endGameBonus};
}

// Notes heuristiques sur 10 : aucune simulation, aucune projection de PV.
// Les critères non documentés restent null et interdisent un classement global.
const clamp=n=>Math.max(0,Math.min(10,n));
const mark=(score,reason)=>({score:Math.round(clamp(score)*10)/10,reason});
const unknown=reason=>({score:null,reason});
const hex=(c)=>'('+c.q+', '+c.r+')';
export function compareSetup(d){
 const result=analyzeSetup(d), b=d.board;
 const cells=Object.values(d.map).flatMap(Object.values);
 const ordinary=cells.filter(c=>c.planetType>=1&&c.planetType<=7&&!c.buildings?.length);
 const ships=cells.filter(c=>c.planetType>=15&&c.planetType<=18);
 const finals=b.endGameBonus??[], rounds=(b.roundBonus??[]).slice(1);
 const traits={
 2:{eco:6,ecoWhy:'Cohabitation après institut : dépend des constructions adverses.',research:6,researchWhy:'Connaissances liées à la cohabitation après institut.',round:[3,2],final:[1,2],why:'Cohabitation favorise les constructions mais ne compte pas comme un nouveau type ou secteur.'},
 14:{eco:8,ecoWhy:'Conversion des jetons Gaia en technologies avec institut.',research:9,researchWhy:'Technologies supplémentaires via quatre jetons Gaia avec institut.',round:[2,7,8],final:[4],why:'Cycle Gaia et technologies supplémentaires.'},
 17:{eco:7,ecoWhy:'Anneau de puissance : renforce la valeur des structures, pas un revenu direct.',research:5,researchWhy:'Pas de bonus de recherche attribué à ce stade.',round:[12,11],final:[9,8],why:'Anneau utile aux alliances ; coût de terraformation spécifique.'}
 };
 const candidates=result.rows.map(row=>{
  const id=row.id, home=HOME[id], t=traits[id];
  const homes=cells.filter(c=>c.planetType===home&&!c.buildings?.length);
  // Ne pas extrapoler les coûts spéciaux sans règle de plateau vérifiée.
  const cost=p=>id<=14?Math.min(Math.abs(p.planetType-home),7-Math.abs(p.planetType-home)):id===16?1:id===18?2:null;
  const nearby=homes.map(h=>({h,cheap:ordinary.filter(p=>p!==h&&distance(h,p)<=2&&cost(p)!==null&&cost(p)<=1).length}));
  nearby.sort((a,b)=>b.cheap-a.cheap);
  const best=nearby[0], scoredCost=id<=14||id===16||id===18;
  const geo=scoredCost?mark(homes.length+1.5*(best?.cheap??0),homes.length+' sites natals libres ; '+(best?.cheap??0)+' planètes ordinaires à 0–1 étape dans un rayon de 2 du meilleur site'+(best?' '+hex(best.h):'')+'. Rayon indicatif, pas une portée légale.'):unknown(homes.length+' sites natals ; coût spécial du plateau à vérifier.');
  const rivals=result.rows.filter(x=>x.id!==id);
  const contested=homes.filter(h=>rivals.some(r=>cells.some(c=>c.planetType===HOME[r.id]&&distance(h,c)<=2))).length;
  const competition=rivals.length&&homes.length?mark(10-6*contested/homes.length,contested+'/'+homes.length+' sites natals à proximité d’une planète natale d’une faction candidate. Proximité = interaction potentielle, pas blocage certain.'):unknown('Concurrence non déterminable.');
  const ds=homes.flatMap(h=>ships.map(s=>distance(h,s)));
  const fleet=result.fleet&&ds.length?mark(10-1.5*Math.max(0,Math.min(...ds)-1),'Vaisseau le plus proche à '+Math.min(...ds)+' case(s) d’un site natal ; artefacts et alliances non évalués.'):unknown('Pas de distance exploitable vers un vaisseau.');
  const hits=t?rounds.filter(x=>t.round.includes(x)).length:0, end=t?finals.filter(x=>t.final.includes(x)).length:0;
  const criteria={geographie:geo,economie:t?mark(t.eco,t.ecoWhy+' Note experte provisoire.'):unknown('Profil économique à documenter.'),objectifs:t?mark(4+hits+2*end,hits+' bonus de manche et '+end+' objectif(s) final(aux) identifiés comme favorables (heuristique). '+t.why):unknown('Synergies à documenter.'),recherche:t?mark(t.research,t.researchWhy+' Tuiles disponibles non évaluées.'):unknown('Profil recherche à documenter.'),concurrence:competition,flotte:fleet};
  const known=Object.entries(criteria).filter(([,v])=>v.score!==null);
  const coverage=known.reduce((s,[k])=>s+WEIGHTS[k],0);
  return {...row,criteria,coverage,total:coverage===100?Math.round(known.reduce((s,[k,v])=>s+WEIGHTS[k]*v.score,0))/100:null};
 });
 return {...result,rows:candidates};
}
