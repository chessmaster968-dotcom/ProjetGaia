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
