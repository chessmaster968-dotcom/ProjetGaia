/* Comparaison de départs hypothétiques sur la carte du draft, sans simuler l'ordre de pose. */

// Plateaux BGA, gpj-factions.js, getFactionStartingResources, version 260921-2211.
// Les réserves imprimées précèdent les gains de recherche initiale et le premier revenu.
const MINERAIS = [0,4,4,4,4,4,4,4,4,4,4,3,4,4,5,4,7,6,6];
const PORTEE = 1;
const COUT_ETAPE = 3;
const COUT_MINE = {credits:2,minerai:1};
const CONDITION_POSE = 'Les cases libres de l’export définissent les départs possibles. L’ordre de pose reste inconnu.';
const CONDITION_MINE = 'Première mine sur terrain ordinaire, portée initiale de 1 et 3 minerais par étape de terraformation. '
  +'Crédits et minerais imprimés sur le plateau, hors gains de recherche initiale, revenus, boosters et conversions.';

function coordonnees(a,b){
 return a.q-b.q||a.r-b.r;
}

function distance(a,b){
 const q=a.q-b.q,r=a.r-b.r;
 return Math.max(Math.abs(q),Math.abs(r),Math.abs(q+r));
}

function libres(cells){
 const parCoordonnee=new Map();
 for(const cell of cells){
  if(!cell||cell.q==null||cell.r==null)continue;
  const q=Number(cell.q),r=Number(cell.r),planetType=Number(cell.planetType);
  if(![q,r,planetType].every(Number.isInteger))continue;
  const key=q+','+r;
  const libre=Array.isArray(cell.buildings)&&cell.buildings.length===0;
  // En cas de doublon contradictoire la case n'est pas considérée libre.
  if(parCoordonnee.has(key)){
   if(!libre||parCoordonnee.get(key)?.planetType!==planetType)parCoordonnee.set(key,null);
  }else parCoordonnee.set(key,libre?{q,r,planetType,sector:cell.tileNum??cell.sector??null}:null);
 }
 return [...parCoordonnee.values()].filter(Boolean).sort(coordonnees);
}

function* groupes(cases,n,index=0,deja=[]){
 if(!n){yield deja;return;}
 for(let i=index;i<=cases.length-n;i++)yield* groupes(cases,n-1,i+1,[...deja,cases[i]]);
}

export function coutTerrain(faction,natal,cellule,expensive=null){
 if(faction===16)return 1;
 if(faction===18)return 2;
 if(faction===15||faction===17)return expensive?(expensive.includes(cellule.planetType)?3:1):null;
 const ecart=Math.abs(cellule.planetType-natal);
 return Math.min(ecart,7-ecart);
}

function mine(cible,sites,etapes,budget,geant){
 let origine=sites[0],dist=distance(origine,cible);
 for(const site of sites.slice(1)){
  const mesure=distance(site,cible);
  if(mesure<dist){origine=site;dist=mesure;}
 }
 if(!dist)return null;
 // Règles de base p. 11, un QIC achète deux hexagones de portée.
 const qic=Math.max(0,Math.ceil((dist-PORTEE)/2));
 if(qic>budget.qic||COUT_MINE.credits>budget.credits)return null;
 // Extension p. 11 et 13, action des Géants avec exactement deux étapes offertes.
 const ordinaire=COUT_MINE.minerai+COUT_ETAPE*etapes;
 const etapesOffertes=geant&&etapes===2&&ordinaire>budget.minerai?2:0;
 const minerai=ordinaire-COUT_ETAPE*etapesOffertes;
 if(minerai>budget.minerai)return null;
 return {...cible,origine:{q:origine.q,r:origine.r},distance:dist,etapes,etapesOffertes,
  action:etapesOffertes?'géants':'ordinaire',cout:{credits:COUT_MINE.credits,minerai,qic}};
}

function ordreMines(a,b){
 return a.cout.qic-b.cout.qic||a.cout.minerai-b.cout.minerai||a.distance-b.distance||coordonnees(a,b);
}

function ordreDeparts(a,b){
 const ecart=b.nombreExtensions-a.nombreExtensions;
 if(ecart)return ecart;
 return a.extension?ordreMines(a.extension,b.extension):0;
}

function meilleursDeparts(sitesLibres,minimumSites,cibles,budget,geant){
 const meilleurs=[];
 for(const sites of groupes(sitesLibres,minimumSites)){
  const mines=cibles.map(({cible,etapes})=>mine(cible,sites,etapes,budget,geant)).filter(Boolean).sort(ordreMines);
  const depart={sites,extension:mines[0]??null,alternative:mines[1]??null,nombreExtensions:mines.length};
  meilleurs.push(depart);
  meilleurs.sort(ordreDeparts);
  if(meilleurs.length>3)meilleurs.pop();
 }
 return meilleurs;
}

export function calculerDeparts(d,row,{cells=Object.values(d?.map??{}).flatMap(Object.values),cout}={}){
 const {id,homeType}=row;
 // Base p. 19 et extension p. 7–8 et 13. Les groupes sont non ordonnés.
 const typePiece=id===8||id===15?'institut':'mine';
 const minimumSites=id===3?3:id>=15||id===8?1:2;
 const cases=libres(cells);
 const sites=cases.filter(cell=>cell.planetType===homeType);
 const commun={minimumSites,typePiece,sitesLibres:sites.length,condition:CONDITION_POSE};
 if(sites.length<minimumSites)return {...commun,statut:'incomplet',scenarios:[]};

 // Base p. 7 et 11. Les niveaux de recherche d'installation 0 et 1 ont le même
 // coût d'étape et la même portée ordinaire. Le QIC est un budget conditionnel.
 const ordinaire=cases.filter(cell=>cell.planetType>=1&&cell.planetType<=7);
 const etapesParTerrain=new Map();
 for(let planetType=1;planetType<=7;planetType++){
  const cellule=ordinaire.find(c=>c.planetType===planetType)??{planetType};
  const valeur=cout?cout(cellule):coutTerrain(id,homeType,cellule);
  if(Number.isInteger(valeur)&&valeur>=0&&valeur<=3)etapesParTerrain.set(planetType,valeur);
 }
 const inconnu=etapesParTerrain.size!==7;
 const cibles=inconnu?[]:ordinaire.map(cible=>({cible,etapes:etapesParTerrain.get(cible.planetType)}));
 const scenarios=(inconnu||id===4?[0]:[0,1]).map(qic=>{
  const budget={credits:id===2?13:15,minerai:MINERAIS[id],qic};
  return {id:qic?'avec-qic':'sans-qic',condition:qic?'Avec 1 QIC disponible':'Sans QIC disponible',
   portee:PORTEE,coutEtape:COUT_ETAPE,budget,
   departs:meilleursDeparts(sites,minimumSites,cibles,budget,id===18)};
 });
 return {...commun,statut:inconnu?'terraformation-inconnue':'complet',
  condition:inconnu?CONDITION_POSE:CONDITION_POSE+' '+CONDITION_MINE,scenarios};
}
