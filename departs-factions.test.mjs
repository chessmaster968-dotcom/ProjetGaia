import assert from 'node:assert/strict';
import test from 'node:test';
import {calculerDeparts} from './departs-factions.mjs';

const caseLibre=(q,r,planetType,tileNum=1,buildings=[])=>({q,r,planetType,tileNum,buildings});

function carte(cells){
 const map={};
 for(const cell of cells)(map[cell.q]??={})[cell.r]=cell;
 return {map};
}

test('deux mines, meilleure origine et repli abordables séparément',()=>{
 const d=carte([caseLibre(0,0,1),caseLibre(5,0,1),caseLibre(1,0,2),caseLibre(4,0,7),caseLibre(4,1,3)]);
 const avant=JSON.stringify(d),r={id:1,homeType:1};
 const result=calculerDeparts(d,r);
 assert.equal(result.statut,'complet');
 assert.equal(result.typePiece,'mine');
 const [scenario]=result.scenarios;
 assert.deepEqual(scenario.budget,{credits:15,minerai:4,qic:0});
 const [depart]=scenario.departs;
 assert.deepEqual(depart.sites.map(({q,r})=>[q,r]),[[0,0],[5,0]]);
 assert.equal(depart.nombreExtensions,2);
 assert.deepEqual(depart.extension,{q:1,r:0,planetType:2,sector:1,origine:{q:0,r:0},distance:1,
  etapes:1,etapesOffertes:0,action:'ordinaire',cout:{credits:2,minerai:4,qic:0}});
 assert.deepEqual(depart.alternative.origine,{q:5,r:0});
 assert.equal(depart.alternative.q,4);
 assert.equal(depart.alternative.cout.minerai,4);
 assert.equal(JSON.stringify(d),avant);
 assert.deepEqual(r,{id:1,homeType:1});
});

test('0 QIC exclut la distance 2, 1 QIC ouvre les distances 2 et 3 mais pas 4',()=>{
 const d=carte([caseLibre(0,0,1),caseLibre(10,0,1),caseLibre(2,0,2),caseLibre(3,0,2),caseLibre(4,0,2)]);
 const [sans,avec]=calculerDeparts(d,{id:1,homeType:1}).scenarios;
 assert.equal(sans.departs[0].nombreExtensions,0);
 assert.equal(sans.departs[0].extension,null);
 assert.equal(sans.departs[0].alternative,null);
 assert.equal(avec.departs[0].nombreExtensions,2);
 assert.equal(avec.departs[0].extension.distance,2);
 assert.equal(avec.departs[0].alternative.distance,3);
 assert.deepEqual(avec.departs[0].extension.cout,{credits:2,minerai:4,qic:1});
 assert.equal(avec.departs[0].alternative.cout.qic,1);
});

test('ensembles de pose complets et distincts, y compris les trois mines Xenos',()=>{
 const site=Array.from({length:5},(_,i)=>caseLibre(i*3,0,4));
 const result=calculerDeparts(carte(site),{id:3,homeType:4});
 assert.equal(result.minimumSites,3);
 const departs=result.scenarios[0].departs;
 assert.equal(departs.length,3);
 assert.equal(new Set(departs.map(d=>JSON.stringify(d.sites))).size,3);
 for(const {sites,extension} of departs){
  assert.equal(sites.length,3);
  assert.equal(new Set(sites.map(({q,r})=>`${q},${r}`)).size,3);
  assert.equal(extension,null);
 }
 for(const [id,homeType,typePiece] of [[8,2,'institut'],[15,11,'institut'],[16,11,'mine'],[17,12,'mine'],[18,12,'mine']]){
  const result=calculerDeparts(carte([caseLibre(0,0,homeType)]),{id,homeType});
  assert.equal(result.minimumSites,1);
  assert.equal(result.typePiece,typePiece);
  assert.equal(result.scenarios[0].departs[0].sites.length,1);
 }
});

test('un site occupé, un doublon contradictoire et une occupation inconnue ne complètent pas la pose',()=>{
 const cells=[caseLibre(0,0,1),caseLibre(1,0,1,1,[{buildingId:4}]),
  caseLibre(2,0,1),caseLibre('2','0','3'),{q:3,r:0,planetType:1}];
 const before=JSON.stringify(cells);
 const result=calculerDeparts({},{id:1,homeType:1},{cells});
 assert.equal(result.statut,'incomplet');
 assert.equal(result.sitesLibres,1);
 assert.deepEqual(result.scenarios,[]);
 assert.equal(JSON.stringify(cells),before);
});

test('un plateau spécial non résolu conserve les poses mais ne fabrique aucun coût',()=>{
 const d=carte([caseLibre(0,0,11),caseLibre(1,0,2)]), row={id:15,homeType:11};
 const inconnu=calculerDeparts(d,row);
 assert.equal(inconnu.statut,'terraformation-inconnue');
 assert.equal(inconnu.scenarios.length,1);
 assert.equal(inconnu.scenarios[0].departs[0].extension,null);
 const connu=calculerDeparts(d,row,{cout:({planetType})=>[1,3,7].includes(planetType)?3:1});
 assert.equal(connu.statut,'complet');
 assert.deepEqual(connu.scenarios[0].departs[0].extension.cout,{credits:2,minerai:4,qic:0});
 assert.equal(connu.scenarios[0].departs[0].alternative,null);
});

test('réserves imprimées, absence de QIC Gleens et deux étapes offertes des Géants',()=>{
 const d=carte([caseLibre(0,0,12),caseLibre(1,0,2)]);
 const [geant]=calculerDeparts(d,{id:18,homeType:12}).scenarios;
 assert.equal(geant.budget.minerai,6);
 const {extension}=geant.departs[0];
 assert.equal(extension.action,'géants');
 assert.equal(extension.etapes,2);
 assert.equal(extension.etapesOffertes,2);
 assert.deepEqual(extension.cout,{credits:2,minerai:1,qic:0});
 const [firak]=calculerDeparts(carte([caseLibre(0,0,6),caseLibre(5,0,6),caseLibre(1,0,7)]),{id:11,homeType:6}).scenarios;
 assert.equal(firak.budget.minerai,3);
 assert.equal(firak.departs[0].nombreExtensions,0);
 const gleens=calculerDeparts(carte([caseLibre(0,0,4),caseLibre(5,0,4),caseLibre(2,0,3)]),{id:4,homeType:4});
 assert.equal(gleens.scenarios.length,1);
 assert.equal(gleens.scenarios[0].departs[0].extension,null);
});
