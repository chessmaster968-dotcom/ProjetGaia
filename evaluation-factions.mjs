// F1/F2 : diagnostic géographique indépendant, sans modifier la position.
export const WEIGHTS=Object.freeze({geographie:25,economie:20,objectifs:20,recherche:15,concurrence:10,flotte:10});
const NAMES=['','Terraniens','Lantides','Xenos','Gleens','Taklons','Ambas','Hadsch Hallas','Ivits','Géodens','Bal T’aks','Firaks','Bescods','Nevlas','Itars','Tinkéroïdes','Darkaniens','Moweyds','Géants de l’espace'];
const HOME=[0,1,1,4,4,5,5,2,2,3,3,6,6,7,7,11,11,12,12];
export function distance(a,b){const q=a.q-b.q,r=a.r-b.r;return Math.max(Math.abs(q),Math.abs(r),Math.abs(q+r));}
export function analyzeSetup(d){
 const phase=d?.gamestate?.name, board=d?.board;
 if(!board || Number(board.roundNum)!==0 || !['stateSetupChooseRace','stateSetupDraft','stateSetupAddDraft','stateSetupBanRace'].includes(phase))throw Error('Export hors phase de sélection des factions.');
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
// Extension, p. 8 : couleurs adverses puis premières couleurs restantes.
// Exact seulement avec composition définitive et une seule faction à plateau spécial.
export function expensiveTypes(d,id,ids){
 if(![15,17].includes(id)||d.gamestate?.name!=='stateSetupDraft'||ids.length!==Object.keys(d.players??{}).length||ids.filter(x=>[15,17].includes(x)).length!==1)return null;
 const order=d.board?.lostFleet?.MTTerraBoard;
 if(!Array.isArray(order)||order.length!==7||new Set(order).size!==7||order.some(x=>!Number.isInteger(x)||x<1||x>7))return null;
 const colors=[...new Set(ids.filter(x=>x>=1&&x<=14).map(x=>HOME[x]))];
 return [...colors,...order.filter(x=>!colors.includes(x))].slice(0,3);
}
export function compareSetup(d){
 const result=analyzeSetup(d), b=d.board;
 const cells=Object.values(d.map).flatMap(Object.values);
 const ordinary=cells.filter(c=>c.planetType>=1&&c.planetType<=7&&!c.buildings?.length);
 const ships=cells.filter(c=>c.planetType>=15&&c.planetType<=18);
 const finals=b.endGameBonus??[], rounds=(b.roundBonus??[]).slice(1);
 const traits={
 1:{eco:7,ecoWhy:'Recyclage de puissance Gaia et conversions avec institut.',research:7,researchWhy:'Conversion Gaia en connaissances possible.',round:[2,7,8],final:[4],why:'Cycle Gaia.'},
 2:{eco:6,ecoWhy:'Cohabitation dépendante des constructions adverses.',research:6,researchWhy:'Connaissances liées à la cohabitation après institut.',round:[3,2],final:[1],why:'Cohabitation favorise les constructions mais ne compte pas comme un nouveau type, secteur ou bâtiment dans le décompte final des bâtiments.'},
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
  const homes=cells.filter(c=>c.planetType===home&&!c.buildings?.length);
  // Ne pas extrapoler les coûts spéciaux sans règle de plateau vérifiée.
  const expensive=expensiveTypes(d,id,result.rows.map(r=>r.id));
  const cost=p=>id<=14?Math.min(Math.abs(p.planetType-home),7-Math.abs(p.planetType-home)):id===16?1:id===18?2:expensive?(expensive.includes(p.planetType)?3:1):null;
  const nearby=homes.map(h=>({h,cheap:ordinary.filter(p=>p!==h&&distance(h,p)<=2&&cost(p)!==null&&cost(p)<=1).length}));
  nearby.sort((a,b)=>b.cheap-a.cheap);
  const best=nearby[0], scoredCost=id<=14||id===16||id===18||expensive!==null;
  const geo=scoredCost?mark(homes.length+1.5*(best?.cheap??0),homes.length+' sites natals libres ; '+(best?.cheap??0)+' planètes ordinaires à 0–1 étape dans un rayon de 2 du meilleur site'+(best?' '+hex(best.h):'')+'. Rayon indicatif, pas une portée légale.'+(expensive?' Types à 3 étapes : '+expensive.join(', ')+'.':'')):unknown(homes.length+' sites natals ; coût spécial du plateau à vérifier.');
  // Draft : les autres factions sont les rivales certaines. Choix ordinaire :
  // seules les factions déjà attribuées sont certaines ; ne pas assimiler 17 options à 17 joueurs.
  const rivals=result.phase==='stateSetupDraft'?result.rows.filter(x=>x.id!==id).map(x=>x.id):Object.values(d.players??{}).map(p=>p.raceId).filter(x=>x>0&&x!==id);
  const rivalHomes=cells.filter(c=>rivals.some(r=>HOME[r]===c.planetType));
  const overlapping=homes.filter(h=>rivalHomes.some(c=>c!==h&&distance(h,c)<=2)).length;
  const sharedTargets=ordinary.filter(p=>cost(p)!==null&&cost(p)<=1&&homes.some(h=>distance(h,p)<=2)&&rivalHomes.some(h=>distance(h,p)<=2)).length;
  const interaction=homes.length?overlapping/homes.length:0;
  const competition=!homes.length?unknown('Aucun site natal libre.'):mark(rivals.length?(id===2?5+3*interaction:8-3*interaction-Math.min(2,sharedTargets*.4)):5,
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
  const fleet=result.fleet?(nearest?mark((alliance+access)/2+artBonus,fleetReason+' Vaisseau le plus proche : '+nearest.dist+' case(s). '+(arts.length?'Crépuscule : '+arts.map(a=>artLabels[a]??('artefact '+a)).join(', ')+'. ':'')+(artBonus?'Synergie d’artefact indicative. ':'')+' Accès et formation non simulés.'):unknown(fleetReason+' Vaisseaux non localisés.')):mark(alliance,fleetReason+' Jeu de base : alliances seules.');
  const matchedRounds=t?rounds.flatMap((x,i)=>t.round.includes(x)?['M'+(i+1)+' '+roundLabels[x]]:[]):[], matchedFinals=t?finals.filter(x=>t.final.includes(x)).map(x=>finalLabels[x]):[]; const hits=matchedRounds.length,end=matchedFinals.length;
  const advanced=b.advTechs??[];
  const techLabels={13:'mines',15:'secteurs',16:'Gaia',17:'alliances',18:'comptoirs',19:'alliances au passage',20:'laboratoires au passage',21:'types au passage',22:'recherche',23:'mines',24:'comptoirs',30:'instituts/ académies',31:'secteurs lointains',32:'secteurs lointains au passage',33:'astéroïdes au passage',34:'terraformation',35:'actions QIC'};
  const affinity={1:[16],2:[13,23],3:[13,17,19,23],4:[16,17],6:[17],8:[17,19],9:[21],10:[35],11:[18,20,22,24],12:[22],13:[22],14:[22],15:[34],16:[15,31,32],17:[17,19],18:[13,23,30]};
  const matching=advanced.filter(x=>(affinity[id]??[]).includes(x));
  const knowledge=(b.techs??[]).includes(7);
  const research=t?mark(t.research+(matching.length?0.5:0),t.researchWhy+' Avancées pertinentes : '+(matching.map(x=>techLabels[x]).join(', ')||'aucune synergie directe retenue')+'. '+(knowledge?'Standard revenu connaissance/charge présente. ':'')+' Accès non garanti.'):unknown('Profil recherche à documenter.');
  const criteria={geographie:geo,economie:t?mark(t.eco,t.ecoWhy+' Note experte provisoire.'):unknown('Profil économique à documenter.'),objectifs:t?mark(4+hits+2*end,'Manches favorables : '+(matchedRounds.join(', ')||'aucune synergie directe retenue')+' ; fin : '+(matchedFinals.join(', ')||'aucune synergie directe retenue')+'. '+t.why):unknown('Synergies à documenter.'),recherche:research,concurrence:competition,flotte:fleet};
  const known=Object.entries(criteria).filter(([,v])=>v.score!==null);
  const coverage=known.reduce((s,[k])=>s+WEIGHTS[k],0);
  return {...row,criteria,coverage,total:coverage===100?Math.round(known.reduce((s,[k,v])=>s+WEIGHTS[k]*v.score,0))/100:null};
 });
 const comparison={...result,rows:candidates};
 return {...comparison,bid:recommendBid(comparison)};
}

// Conversion indicative d'un écart de note en budget d'enchère.
// Barème heuristique non calibré : 1 point sur 10 = 15 PV ; plafond volontaire de 25 PV.
// Ce n'est ni une prévision de score final, ni une limite réglementaire de BGA.
export function recommendBid(result){
 const rows=result?.rows;
 if(result?.phase!=='stateSetupDraft'||!Array.isArray(rows)||rows.length<2||
    rows.some(r=>r.total===null||!Number.isFinite(r.total)||r.coverage!==100))return null;
 const ordered=[...rows].sort((a,b)=>b.total-a.total);
 const gap100=Math.max(0,Math.round(100*ordered[0].total)-Math.round(100*ordered[1].total));
 const maxPV=Math.min(25,Math.floor(gap100*15/100));
 if(gap100===0)return {factionId:null,maxPV:0,gap:0,reason:'Égalité en tête : aucun supplément d’enchère justifié.'};
 return {factionId:ordered[0].id,maxPV,gap:gap100/100,
  reason:'Avantage sur '+ordered[1].name+' : '+(gap100/100).toFixed(2).replace('.',',')+' point(s) sur 10. Barème offensif : 15 PV par point d’écart, arrondi inférieur, plafond indicatif de 25 PV. Les enchères adverses restent inconnues.'};
}
