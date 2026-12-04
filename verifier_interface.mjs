// Node >= 18 : vérifie les fonctions réelles du script HTML sans démarrer Pyodide.
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const h=readFileSync(new URL('./index.html',import.meta.url),'utf8');
const w=readFileSync(new URL('./lecteur.js',import.meta.url),'utf8');
new Function(h.split('<script>').pop().split('</script>')[0]);
new Function(w);
const extract=(s,start,end)=>s.slice(s.indexOf(start),s.indexOf(end,s.indexOf(start)));
const harness=['const rows=[],notes={}; const status={}; const byId=()=>status; const render=()=>{};',
 extract(h,'function appendMove(','function afficherCoups('),
 extract(h,'function signatureDecision(','function render('),
 extract(h,'function afficherSequences(','function showExampleError('),
 'return {rows,notes,appendMove,signatureDecision,variantesAffichables,afficherSequences};'].join('\n');
const api=new Function(harness)();
const d1={signature:['Alliance','tracé',[[0,0],[3,0]],[[1,0],[2,0]]],cases:[[0,0],[1,0],[2,0],[3,0]]};
const d2={signature:['Alliance','tracé',[[0,0],[3,0]],[[1,-1],[2,-1]]],cases:[[0,0],[1,-1],[2,-1],[3,0]]};
api.appendMove('Alliance','(0, 0) · tuile 1','2 jetons','direct',null,null,d1);
api.appendMove('Alliance','(0, 0) · tuile 2','2 jetons','direct',null,null,d1);
api.appendMove('Alliance','(0, 0) · autre tracé','2 jetons','direct',null,null,d2);
api.appendMove('Laboratoire','(1, 0) · technologie 4','3 min','direct');
api.appendMove('Laboratoire','(1, 0) · technologie 5','3 min','direct');
assert.equal(api.signatureDecision(api.rows[0]),api.signatureDecision(api.rows[1]));
assert.notEqual(api.signatureDecision(api.rows[0]),api.signatureDecision(api.rows[2]));
assert.equal(api.rows.filter(r=>r.cases.includes('1,-1')).length,1);
assert.notEqual(api.signatureDecision(api.rows[3]),api.signatureDecision(api.rows[4]));
api.notes.Alliance={A:{id:'same'},B:{id:'same'}};
api.afficherSequences({coups:[{groupe:'Alliance',coup:'A',id:'same',plan:10},{groupe:'Alliance',coup:'B',id:'same',plan:11}],traites:2,total:2});
assert.equal(api.notes.Alliance.A.plan,10);
assert.equal(api.notes.Alliance.B.plan,11);
const noteFor=r=>api.notes[r.group]?.[r.label];
api.notes.Alliance[api.rows[0].label]={plan:5};
api.notes.Alliance[api.rows[1].label]={raison_plan:'Non simulable'};
assert.equal(api.variantesAffichables(api.rows,noteFor,true,false).length,1);
assert.equal(api.variantesAffichables(api.rows,noteFor,true,true).length,5);
assert.equal(api.variantesAffichables(api.rows,noteFor,false,false).length,5);
api.afficherSequences({coups:[{groupe:'Alliance',coup:'B',raison:'Non simulable'}],traites:2,total:2});
assert.equal(api.notes.Alliance.B.plan,undefined);
api.afficherSequences({coups:[{groupe:'Alliance',coup:'B',plan:11}],traites:2,total:2});
assert.equal(api.notes.Alliance.B.raison_plan,undefined);
console.log('Interface : syntaxe et 11 assertions isolées OK.');
