import {calculerDeparts,coutTerrain} from './departs-factions.mjs';

// Diagnostic géographique indépendant, sans modifier la position.
export const WEIGHTS=Object.freeze({geographie:25,economie:20,objectifs:20,recherche:15,concurrence:10,flotte:10});
const NAMES=['','Terraniens','Lantides','Xenos','Gleens','Taklons','Ambas','Hadsch Hallas','Ivits','Géodens','Bal T’aks','Firaks','Bescods','Nevlas','Itars','Tinkéroïdes','Darkaniens','Moweyds','Géants de l’espace'];
const HOME=[0,1,1,4,4,5,5,2,2,3,3,6,6,7,7,11,11,12,12];
const PHASES=['stateSetupChooseRace','stateSetupDraft','stateSetupAddDraft','stateSetupBanRace'];
const objet=valeur=>valeur!==null&&typeof valeur==='object'&&!Array.isArray(valeur);
function entier(valeur){
 if(typeof valeur==='string'&&/^-?\d+$/.test(valeur.trim()))valeur=Number(valeur);
 return Number.isSafeInteger(valeur)?valeur:null;
}
const nombres=valeur=>Array.isArray(valeur)?valeur.map(entier):null;

export function estPhaseChoixFaction(nom){return PHASES.includes(nom);}

export function normaliserSetup(d){
 const state=d?.gamestate, board=d?.board;
 const nomCatalogue=d?.gamestates?.[state?.id]?.name;
 if(state?.name&&nomCatalogue&&state.name!==nomCatalogue)throw Error('Le nom de la phase diffère de son identifiant dans l’export.');
 const phase=state?.name||nomCatalogue;
 if(!objet(board)||entier(board.roundNum)!==0||!estPhaseChoixFaction(phase)){
  throw Error('Export hors phase de sélection des factions.');
 }
 const valFlotte=board.config?.lostFleet;
 const indicateur=typeof valFlotte==='boolean'?Number(valFlotte):entier(valFlotte);
 const config={...board.config,lostFleet:[0,1].includes(indicateur)?Boolean(indicateur):null};
 const normalise={...board,roundNum:0,config};
 for(const cle of ['draftRaces','bannedRaces','roundBonus','endGameBonus','techs','advTechs','availFedTokens','availBoosters']){
  if(cle in board)normalise[cle]=nombres(board[cle]);
 }
 if(objet(board.lostFleet)){
  const flotte=board.lostFleet;
  normalise.lostFleet={...flotte,MTTerraBoard:nombres(flotte.MTTerraBoard),
   ships:Array.isArray(flotte.ships)?flotte.ships.map(s=>({...s,type:entier(s?.type),
    availFedTokenId:entier(s?.availFedTokenId),availArtifacts:nombres(s?.availArtifacts)})):null};
 }
 const players=Object.fromEntries(Object.entries(d.players??{}).map(([id,p])=>[id,{...p,raceId:entier(p?.raceId)}]));
 const map=Object.fromEntries(Object.entries(d.map??{}).map(([colonne,ligne])=>[colonne,
  Object.fromEntries(Object.entries(ligne??{}).map(([rang,c])=>{
   const q=entier(c?.q??colonne),r=entier(c?.r??rang),planetType=entier(c?.planetType);
   if(q===null||r===null||planetType===null||planetType<0||planetType>18)throw Error('La carte contient une case invalide.');
   const buildings=Array.isArray(c.buildings)?c.buildings.map(b=>({...b,buildingId:entier(b?.buildingId)})):null;
   return [rang,{...c,q,r,planetType,tileNum:entier(c.tileNum),buildings}];
  }))]));
 if(!Object.values(map).some(ligne=>Object.keys(ligne).length))throw Error('Carte absente.');
 return {...d,board:normalise,players,map,gamestate:{...state,name:phase}};
}

export function distance(a,b){const q=a.q-b.q,r=a.r-b.r;return Math.max(Math.abs(q),Math.abs(r),Math.abs(q+r));}
const libre=caseCarte=>Array.isArray(caseCarte.buildings)&&caseCarte.buildings.length===0;
function offreFactions(d){
 const {name:phase}=d.gamestate, board=d.board;
 const max=board.config.lostFleet?18:14;
 const valide=id=>Number.isSafeInteger(id)&&id>=1&&id<=max;
 const inscrits=board.draftRaces??[];
 const joueurs=Object.values(d.players).map(p=>p.raceId);
 const attribuees=joueurs.filter(valide);
 const interdites=new Set(board.bannedRaces??[]);
 const couleurs=new Set(attribuees.map(id=>HOME[id]));
 const encheres=phase==='stateSetupDraft';
 if(!encheres)for(const id of inscrits.filter(valide))couleurs.add(HOME[id]);
 const source=encheres?inscrits:Array.from({length:max},(_,i)=>i+1);
 const candidats=[...new Set(source)].filter(id=>valide(id)&&!interdites.has(id)&&!couleurs.has(HOME[id]));
 const inscriptionsValides=inscrits.every(valide)&&new Set(inscrits.map(id=>HOME[id])).size===inscrits.length;
 const joueursConnus=joueurs.length>=1&&joueurs.length<=4&&joueurs.every(id=>id===0||valide(id));
 const draftComplet=encheres&&joueursConnus&&joueurs.length>=2&&attribuees.length===0&&inscriptionsValides&&candidats.length===joueurs.length;
 const warnings=[];
 if(!joueursConnus)warnings.push('Liste des joueurs ou factions attribuées incomplète.');
 const draftAttendu=['stateSetupAddDraft','stateSetupBanRace'].includes(phase)||'draftRaces' in board;
 if((draftAttendu&&!Array.isArray(board.draftRaces))||!inscriptionsValides){
  warnings.push('Inscriptions au draft incomplètes ou couleurs en double.');
 }
 if('bannedRaces' in board&&(!Array.isArray(board.bannedRaces)||board.bannedRaces.some(id=>!valide(id))))warnings.push('Liste des factions bannies invalide.');
 if(encheres&&!draftComplet)warnings.push('Le draft doit contenir exactement une faction disponible de couleur distincte par joueur.');
 return {candidats,attribuees,draftComplet,warnings};
}

function lireSetup(d){
 const {name:phase}=d.gamestate, board=d.board;
 const fleet=board.config.lostFleet===true;
 const offre=offreFactions(d);
 const cells=Object.values(d.map).flatMap(Object.values);
 const planets=cells.filter(c=>[1,2,3,4,5,6,7,8,9,11,12].includes(c.planetType));
 const rows=offre.candidats.map(id=>{
  const homes=planets.filter(c=>c.planetType===HOME[id]&&libre(c));
  const sites=homes.map(c=>({q:c.q,r:c.r,sector:c.tileNum,nearby:planets.filter(p=>p!==c&&distance(c,p)<=2).length}));
  sites.sort((a,b)=>b.nearby-a.nearby||a.q-b.q||a.r-b.r);
  return {id,name:NAMES[id],homeType:HOME[id],homeCount:homes.length,sites,nearbyMax:sites[0]?.nearby??0};
 });
 const result={phase,fleet,rows,weights:WEIGHTS,roundBonus:board.roundBonus,endGameBonus:board.endGameBonus};
 return {result,offre,cells};
}

export function analyzeSetup(d){
 return lireSetup(normaliserSetup(d)).result;
}

// Notes heuristiques sur 10 : aucune simulation, aucune projection de PV.
// Les critères non documentés restent null et interdisent un classement global.
const clamp=n=>Math.max(0,Math.min(10,n));
const mark=(score,reason)=>({score:Math.round(clamp(score)*10)/10,reason});
const unknown=reason=>({score:null,reason});
const hex=(c)=>'('+c.q+', '+c.r+')';
// Extension, p. 8 : couleurs adverses puis premières couleurs restantes.
// Exact seulement avec composition définitive et une seule faction à plateau spécial.
export function expensiveTypes(d,id,ids){
 if(![15,17].includes(id)||d.gamestate?.name!=='stateSetupDraft'||ids.length!==Object.keys(d.players??{}).length||ids.filter(x=>[15,17].includes(x)).length!==1)return null;
 const order=d.board?.lostFleet?.MTTerraBoard;
 if(!Array.isArray(order)||order.length!==7||new Set(order).size!==7||order.some(x=>!Number.isInteger(x)||x<1||x>7))return null;
 const colors=[...new Set(ids.filter(x=>x>=1&&x<=14).map(x=>HOME[x]))];
 return [...colors,...order.filter(x=>!colors.includes(x))].slice(0,3);
}
function controleDonnees(d,result,cells){
 const b=d.board;
 const unique=(ids,n,autorise)=>Array.isArray(ids)&&ids.length===n&&new Set(ids).size===n&&ids.every(autorise);
 const planetes=cells.filter(c=>c.planetType>=1&&c.planetType<=12);
 const coordonnees=new Set(cells.map(c=>c.q+','+c.r));
 const occupationValide=c=>Array.isArray(c.buildings)&&c.buildings.every(x=>Number.isSafeInteger(x.buildingId)&&x.buildingId>=1&&x.buildingId<=9);
 const infos={
  configuration:b.config.lostFleet!==null,
  carte:planetes.length>0&&coordonnees.size===cells.length&&
   planetes.every(c=>occupationValide(c)&&c.tileNum!==null)&&
   cells.filter(c=>c.buildings?.length).every(occupationValide),
  manches:b.roundBonus?.length===7&&unique(b.roundBonus.slice(1),6,id=>id>=1&&id<=13),
  fin:unique(b.endGameBonus,2,id=>id>=1&&id<=(result.fleet?9:6)),
  standard:unique(b.techs,9,id=>id>=1&&id<=9),
  avancees:unique(!result.fleet&&b.advTechs?.at(6)===0?b.advTechs.slice(0,6):b.advTechs,result.fleet?7:6,
   id=>(id>=13&&id<=24)||(id>=30&&id<=35)),
  tuiles:b.availFedTokens?.length>=7&&b.availFedTokens.every(n=>Number.isSafeInteger(n)&&n>=0),
  vaisseaux:!result.fleet||[15,16,17,18].every(type=>{
   const metadonnees=b.lostFleet?.ships?.filter(s=>s.type===type);
   if(cells.filter(c=>c.planetType===type).length!==1||metadonnees?.length!==1)return false;
   const ship=metadonnees[0];
   return Number.isSafeInteger(ship.availFedTokenId)&&ship.availFedTokenId>=0&&
    (type!==18||Array.isArray(ship.availArtifacts)&&ship.availArtifacts.every(a=>Number.isSafeInteger(a)&&a>=0));
  }),
 };
 const libelles={configuration:'Configuration du jeu de base ou de La Flotte perdue inconnue.',carte:'Carte incomplète ou incohérente. Vérifie les planètes, les coordonnées, l’occupation et les secteurs.',manches:'Bonus de manche incomplets.',
  fin:'Objectifs finaux incomplets.',standard:'Technologies standard incomplètes.',avancees:'Technologies avancées incomplètes.',
  tuiles:'Stock des tuiles Alliance incomplet.',vaisseaux:'Position ou récompenses des vaisseaux incomplètes.'};
 return {infos,warnings:Object.keys(infos).filter(cle=>!infos[cle]).map(cle=>libelles[cle])};
}

export function compareSetup(exportBga){
 const d=normaliserSetup(exportBga), b=d.board;
 const {result,offre,cells}=lireSetup(d);
 const {infos,warnings}=controleDonnees(d,result,cells);
 const ordinary=cells.filter(c=>c.planetType>=1&&c.planetType<=7&&libre(c));
 const ships=cells.filter(c=>c.planetType>=15&&c.planetType<=18);
 const finals=b.endGameBonus??[], rounds=(b.roundBonus??[]).slice(1);
 const traits={
 1:{eco:7,ecoWhy:'Recyclage de puissance Gaia et conversions avec institut.',research:7,researchWhy:'Conversion Gaia en connaissances possible.',round:[2,7,8],final:[4],why:'Cycle Gaia.'},
 2:{eco:6,ecoWhy:'Cohabitation dépendante des constructions adverses.',research:6,researchWhy:'Après l’institut, connaissances liées à la cohabitation et, à deux joueurs avec l’extension, aux mines sur la planète natale.',round:[3,2],final:[1],why:'Une mine en cohabitation compte comme structure. La colonisation des types de planètes et des planètes Gaia se compte à part.'},
 3:{eco:7,ecoWhy:'Troisième mine de départ et conversion minerai en puissance III avec extension.',research:5,researchWhy:'Pas de gain direct de recherche retenu.',round:[3,4],final:[1,2],why:'Troisième mine et seuil d’alliance réduit avec institut.'},
 4:{eco:7,ecoWhy:'Colonisation Gaia spécifique ; conversion des QIC limitée avant académie.',research:5,researchWhy:'Pas de gain direct de recherche retenu.',round:[7,8,4],final:[4],why:'Affinité Gaia et tuile Alliance de l’institut.'},
 5:{eco:8,ecoWhy:'Pierre-esprit : efficacité des dépenses de puissance.',research:6,researchWhy:'Puissance convertible en ressources dont connaissances.',round:[],final:[],why:'Moteur de puissance polyvalent.'},
 6:{eco:6,ecoWhy:'Échange institut-mine : flexibilité de placement.',research:5,researchWhy:'Pas de gain direct de recherche retenu.',round:[4],final:[1,8],why:'Mobilité de l’institut pour alliances et distance.'},
 7:{eco:8,ecoWhy:'Conversions payées en crédits avec institut.',research:6,researchWhy:'Conversions de crédits en ressources utiles à la recherche.',round:[],final:[],why:'Économie flexible.'},
 8:{eco:7,ecoWhy:'Institut initial et stations spatiales.',research:5,researchWhy:'Pas de gain direct de recherche retenu.',round:[4,11],final:[1,6],why:'Réseau d’alliance extensible et stations.'},
 9:{eco:7,ecoWhy:'Connaissances lors de colonisation de nouveaux types après institut.',research:8,researchWhy:'Gain spécifique de connaissances.',round:[12,2],final:[3],why:'Diversification planétaire.'},
 10:{eco:6,ecoWhy:'Conversion de gaiaformeurs en QIC, navigation verrouillée avant institut.',research:5,researchWhy:'Restriction initiale de navigation.',round:[],final:[],why:'QIC et gaiaformeurs, contraintes de portée.'},
 11:{eco:7,ecoWhy:'Rétrogradation laboratoire en comptoir.',research:8,researchWhy:'Progression de recherche par rétrogradation.',round:[2,5,6,13],final:[],why:'Cycle comptoir–laboratoire.'},
 12:{eco:6,ecoWhy:'Arbre de construction spécifique.',research:8,researchWhy:'Progression sur une piste au niveau le plus bas.',round:[2,4],final:[1],why:'Puissance accrue sur planète natale avec institut.'},
 13:{eco:8,ecoWhy:'Valeur de dépense doublée des jetons avec institut.',research:8,researchWhy:'Conversion jeton III en connaissance.',round:[2],final:[],why:'Moteur puissance et recherche.'},
 14:{eco:7,ecoWhy:'Valorisation des jetons Gaia avec institut.',research:9,researchWhy:'Technologies supplémentaires via quatre jetons Gaia avec institut.',round:[2],final:[],why:'Recherche et accès aux technologies.'},
 15:{eco:7,ecoWhy:'Tuiles de bricolage et terraformation spécifique.',research:6,researchWhy:'Actions de bricolage selon les tuiles.',round:[1],final:[],why:'Coût de terraformation spécifique.'},
 16:{eco:7,ecoWhy:'Prime du premier établissement dans un secteur avec institut.',research:5,researchWhy:'Pas de gain direct de recherche retenu.',round:[11],final:[5,9],why:'Expansion dans les secteurs.'},
 17:{eco:6,ecoWhy:'Anneau de puissance : renforce la valeur des structures, pas un revenu direct.',research:5,researchWhy:'Pas de bonus de recherche attribué à ce stade.',round:[4],final:[1],why:'Anneau utile aux alliances.'},
 18:{eco:7,ecoWhy:'Action spéciale de construction ; terraformation à deux étapes sur les planètes ordinaires.',research:7,researchWhy:'Technologie lors de la construction de l’institut.',round:[3,10],final:[2],why:'Construction spéciale et développement de structures.'}
 };
 const roundLabels=['','Terraformation','Recherche','Mines','Alliances','Comptoirs','Comptoirs','Mines Gaia','Mines Gaia','Académie/institut','Académie/institut','Nouveaux secteurs','Nouveaux types','Laboratoires'];
 const finalLabels=['','Bâtiments en alliance','Bâtiments','Types de planètes','Planètes Gaia','Secteurs ordinaires','Satellites/stations','Astéroïdes','Distance institut–académie','Secteurs lointains'];
 const candidates=result.rows.map(row=>{
  const id=row.id, home=HOME[id], t=traits[id];
  const homes=cells.filter(c=>c.planetType===home&&libre(c));
  // Ne pas extrapoler les coûts spéciaux sans règle de plateau vérifiée.
  const expensive=offre.draftComplet?expensiveTypes(d,id,offre.candidats):null;
  const cost=p=>coutTerrain(id,home,p,expensive);
  const departs=calculerDeparts(d,row,{cells,cout:cost});
  const meilleur=departs.scenarios.find(s=>s.id==='sans-qic')?.departs[0];
  const geo=infos.carte&&departs.statut==='complet'&&meilleur
   ? mark(homes.length+1.5*meilleur.nombreExtensions,homes.length+' sites natals libres. Depuis la meilleure combinaison '+
      meilleur.sites.map(hex).join(' et ')+' · '+meilleur.nombreExtensions+' extension(s) payables dans le scénario sans QIC.'+
      (expensive?' Types à 3 étapes : '+expensive.join(', ')+'.':''))
   : unknown(!infos.carte?'Carte incomplète ou incohérente.':departs.statut==='incomplet'
    ? departs.sitesLibres+' site(s) natal(aux) libre(s) sur les '+departs.minimumSites+' nécessaires au départ.'
    : departs.condition);
  // Draft : les autres factions sont les rivales certaines. Choix ordinaire :
  // seules les factions déjà attribuées sont certaines ; ne pas assimiler 17 options à 17 joueurs.
  const rivals=(offre.draftComplet?offre.candidats:offre.attribuees).filter(x=>x!==id);
  const rivalHomes=cells.filter(c=>rivals.some(r=>HOME[r]===c.planetType));
  const overlapping=homes.filter(h=>rivalHomes.some(c=>c!==h&&distance(h,c)<=2)).length;
  const sharedTargets=ordinary.filter(p=>cost(p)!==null&&cost(p)<=1&&homes.some(h=>distance(h,p)<=2)&&rivalHomes.some(h=>distance(h,p)<=2)).length;
  const interaction=homes.length?overlapping/homes.length:0;
  const competition=!infos.carte?unknown('Occupation de la carte incomplète.'):!homes.length?unknown('Aucun site natal libre.'):mark(rivals.length?(id===2?5+3*interaction:8-3*interaction-Math.min(2,sharedTargets*.4)):5,
    rivals.length?overlapping+'/'+homes.length+' sites natals proches des couleurs rivales ; '+sharedTargets+' cibles ordinaires bon marché proches des deux camps. '+(id===2?'Proximité favorable à la cohabitation.':'Proximité à la fois source de charge et risque de concurrence.'): 'Rivaux non attribués : note neutre, sans présumer leur choix.');
  const compact=homes.length?Math.max(...homes.map(h=>ordinary.filter(p=>distance(h,p)<=2&&p!==h&&cost(p)!==null&&cost(p)<=2).length)):0;
  const allianceBonus=([3,8,12,17].includes(id)?1:0);
  const commonTokens=(b.availFedTokens??[]).filter((n,i)=>i>0&&n>0).length;
  const alliance=clamp(4+Math.min(3,compact*.5)+allianceBonus+(commonTokens>0?.5:0));
  const shipData=b.lostFleet?.ships??[];
  const options=ships.map(h=>({h,dist:homes.length?Math.min(...homes.map(c=>distance(h,c))):Infinity,reward:shipData.find(x=>x.type===h.planetType)})).filter(x=>Number.isFinite(x.dist));
  options.sort((a,b)=>a.dist-b.dist);
  const nearest=options[0];
  const twilight=options.find(x=>x.h.planetType===18);
  const arts=(twilight?.reward?.availArtifacts??[]).filter(Boolean);
  const artLabels={1:'mine virtuelle astéroïde',2:'mine virtuelle proto',8:'3 connaissances + 1 QIC (ou minerai Gleens)',9:'3 crédits + 3 minerais',10:'5 crédits + 2 minerais',11:'réactivation d’une alliance'};
  const relevant=arts.filter(a=>a===11?[3,8,12,17].includes(id):a===8?[1,9,11,12,13,14,18].includes(id):[1,2].includes(a)?[9,15,16,17,18].includes(id):false);
  const access=nearest?clamp(9-1.5*Math.max(0,nearest.dist-1)+(nearest.reward?.availFedTokenId ? .5 : 0)):null;
  const artBonus=twilight&&twilight.dist<=4&&relevant.length ? .5 : 0;
  const fleetReason='Potentiel local : '+compact+' cibles ordinaires à ≤2 étapes dans un rayon de 2 ; '+commonTokens+' types de tuiles Alliance communs disponibles.'+(allianceBonus?' Pouvoir favorable aux alliances.':'');
  const fleet=!infos.configuration||!infos.tuiles||!infos.vaisseaux||!infos.carte
   ? unknown('Potentiel des alliances et de la flotte à établir avec les données complètes.')
   : result.fleet?(nearest?mark((alliance+access)/2+artBonus,fleetReason+' Vaisseau le plus proche : '+nearest.dist+' case(s). '+(arts.length?'Crépuscule : '+arts.map(a=>artLabels[a]??('artefact '+a)).join(', ')+'. ':'')+(artBonus?'Synergie d’artefact indicative. ':'')+' Accès et formation non simulés.'):unknown(fleetReason+' Vaisseaux non localisés.')):mark(alliance,fleetReason+' Jeu de base : alliances seules.');
  const matchedRounds=t?rounds.flatMap((x,i)=>t.round.includes(x)?['M'+(i+1)+' '+roundLabels[x]]:[]):[], matchedFinals=t?finals.filter(x=>t.final.includes(x)).map(x=>finalLabels[x]):[]; const hits=matchedRounds.length,end=matchedFinals.length;
  const advanced=b.advTechs??[];
  const techLabels={13:'mines',15:'secteurs',16:'Gaia',17:'alliances',18:'comptoirs',19:'alliances au passage',20:'laboratoires au passage',21:'types au passage',22:'recherche',23:'mines',24:'comptoirs',30:'instituts/ académies',31:'secteurs lointains',32:'secteurs lointains au passage',33:'astéroïdes au passage',34:'terraformation',35:'actions QIC'};
  const affinity={1:[16],2:[13,23],3:[13,17,19,23],4:[16,17],6:[17],8:[17,19],9:[21],10:[35],11:[18,20,22,24],12:[22],13:[22],14:[22],15:[34],16:[15,31,32],17:[17,19],18:[13,23,30]};
  const matching=advanced.filter(x=>(affinity[id]??[]).includes(x));
  const knowledge=(b.techs??[]).includes(7);
  const research=infos.standard&&infos.avancees?mark(t.research+(matching.length?0.5:0),t.researchWhy+' Avancées pertinentes : '+(matching.map(x=>techLabels[x]).join(', ')||'aucune synergie directe retenue')+'. '+(knowledge?'Standard revenu connaissance/charge présente. ':'')+' Accès non garanti.'):unknown('Technologies standard ou avancées incomplètes.');
  const objectifs=infos.manches&&infos.fin?mark(4+hits+2*end,'Manches favorables : '+(matchedRounds.join(', ')||'aucune synergie directe retenue')+' ; fin : '+(matchedFinals.join(', ')||'aucune synergie directe retenue')+'. '+t.why):unknown('Bonus de manche ou objectifs finaux incomplets.');
  const criteria={geographie:geo,economie:mark(t.eco,t.ecoWhy+' Note experte provisoire.'),objectifs,recherche:research,concurrence:competition,flotte:fleet};
  const known=Object.entries(criteria).filter(([,v])=>v.score!==null);
  const coverage=known.reduce((s,[k])=>s+WEIGHTS[k],0);
  const sommePonderee=known.reduce((s,[k,v])=>s+WEIGHTS[k]*v.score,0);
  const noteDisponible=coverage?Math.round(sommePonderee*100/coverage)/100:null;
  return {...row,departs,criteria,coverage,noteDisponible,total:coverage===100?Math.round(sommePonderee)/100:null};
 });
 const alertes=[...offre.warnings,...warnings];
 if(!candidates.length)alertes.push('Aucune faction disponible dans cet export.');
 if(candidates.some(r=>r.departs.statut==='incomplet'))alertes.push('Certains candidats n’ont pas assez de sites natals libres pour leur départ.');
 if(candidates.some(r=>r.departs.statut==='terraformation-inconnue'))alertes.push('Le coût de terraformation de certains candidats reste à déterminer.');
 const complet=candidates.length>0&&candidates.every(r=>r.coverage===100);
 const classement=complet&&alertes.length===0;
 const ranking={available:classement,reason:classement?'Préférence ordinale selon les critères du comparatif.':'Données insuffisantes pour une préférence commune à toutes les factions.'};
 const preference=classement?preferenceOrdinale(candidates):null;
 return {...result,rows:candidates,warnings:alertes,ranking,preference,bid:preparerEncheres(result.phase,offre,classement)};
}

export function preferenceOrdinale(rows){
 if(rows.length<2||rows.some(r=>!Number.isFinite(r.total)))return null;
 const [premier,deuxieme,...autres]=[...rows].sort((a,b)=>b.total-a.total);
 const ecart=(Math.round(premier.total*100)-Math.round(deuxieme.total*100))/100;
 if(ecart===0)return {factionId:null,ecart,stable:false,concurrent:deuxieme.id};
 const borne=5;
 const stable=[deuxieme,...autres].every(rival=>{
  // Minimiser l’écart en déplaçant les points de poids vers les critères les plus favorables au rival.
  const ecarts=Object.entries(WEIGHTS).map(([k,poids])=>[poids,Math.round(premier.criteria[k].score*10)-Math.round(rival.criteria[k].score*10)])
   .sort((a,b)=>a[1]-b[1]);
  let reste=borne*ecarts.length,minimum=0;
  for(const [poids,delta] of ecarts){
   const ajoute=Math.min(2*borne,reste);
   minimum+=(poids-borne+ajoute)*delta;
   reste-=ajoute;
  }
  return minimum>0;
 });
 return {factionId:premier.id,ecart,stable,concurrent:deuxieme.id};
}

function preparerEncheres(phase,offre,classement){
 if(phase!=='stateSetupDraft')return null;
 const ready=offre.draftComplet&&classement;
 const reason=ready?'Indique ton plafond de PV pour chaque faction, selon ta préférence et tes replis.':
  'La préparation des enchères demande un draft complet et des données comparables pour chaque faction.';
 return {ready,reason,factionIds:ready?offre.candidats:[]};
}

export function verifierPlafondsEnchere(bid,plafonds={}){
 const ceilings={}, invalidIds=[];
 if(!bid?.ready)return {complete:false,ceilings,invalidIds};
 for(const id of bid.factionIds){
  const plafond=entier(plafonds?.[id]);
  if(plafond===null||plafond<0)invalidIds.push(id);
  else ceilings[id]=plafond;
 }
 return {complete:invalidIds.length===0,ceilings,invalidIds};
}
