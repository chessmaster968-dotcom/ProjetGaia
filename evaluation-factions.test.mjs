import test from 'node:test';
import assert from 'node:assert/strict';
import {analyzeSetup,distance,WEIGHTS} from './evaluation-factions.mjs';
const d={gamestate:{name:'stateSetupDraft'},board:{roundNum:0,config:{lostFleet:1},draftRaces:[17,2,14]},players:{a:{raceId:0}},map:{0:{0:{q:0,r:0,planetType:12,tileNum:1,buildings:[]},1:{q:0,r:1,planetType:1,tileNum:1,buildings:[]}},2:{0:{q:2,r:0,planetType:7,tileNum:2,buildings:[]}}}};
test('draft, extension, géométrie, immutabilité',()=>{const before=JSON.stringify(d),r=analyzeSetup(d);assert.deepEqual(r.rows.map(x=>x.id),[17,2,14]);assert.deepEqual(r.rows.map(x=>x.homeCount),[1,1,1]);assert.equal(r.rows[0].nearbyMax,2);assert.equal(JSON.stringify(d),before);assert.equal(distance({q:0,r:0},{q:1,r:1}),2);assert.equal(Object.values(WEIGHTS).reduce((a,b)=>a+b),100)});
test('refus hors setup',()=>assert.throws(()=>analyzeSetup({...d,gamestate:{name:'statePlayerTurn'}})));
test('choix normal hors extension et exclusion des couleurs',()=>{const r=analyzeSetup({...d,gamestate:{name:'stateSetupChooseRace'},players:{a:{raceId:2}},board:{...d.board,config:{lostFleet:0},bannedRaces:[3]}});assert.equal(r.rows.length,11);assert.ok(!r.rows.some(x=>[1,2,3].includes(x.id)||x.id>14))});

import {compareSetup} from './evaluation-factions.mjs';
test('tableau : six critères, notes bornées, aucun classement inventé',()=>{
 const r=compareSetup({...d,board:{...d.board,roundBonus:[0,10,2,12,11,8,1],endGameBonus:[9,8]}});
 assert.equal(r.rows.length,3);
 for(const row of r.rows){assert.deepEqual(Object.keys(row.criteria),Object.keys(WEIGHTS));for(const c of Object.values(row.criteria)){assert.ok(c.score===null||(c.score>=0&&c.score<=10));assert.ok(c.reason.length>0)}assert.equal(row.total,null)}
});
