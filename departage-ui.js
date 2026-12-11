/* global byId, positionAlliance, presenterCoup */
'use strict';
let optionsDepartage=[], travailDepartage=null, cleDepartage='';
function terminerDepartage(message){
 const t=travailDepartage;
 if(t){clearTimeout(t.delai);t.worker.terminate();travailDepartage=null;}
 byId('departage-stop').hidden=true;
 byId('departage-go').disabled=false;
 if(message!==undefined)byId('departage-etat').textContent=message;
}
function viderDepartage(){
 terminerDepartage('');
 optionsDepartage=[];cleDepartage='';
 byId('departage').hidden=true;
 byId('departage-resultats').replaceChildren();
}
function titreDepartage(c){
 const titre=presenterCoup(c.label).titre;
 return 'N°'+c.rang+' · '+(titre.startsWith(c.groupe)?titre:c.groupe+' · '+titre);
}
function afficherChoixDepartage(coups){
 byId('departage').hidden=coups.length<2;
 const cle=JSON.stringify(coups);
 if(cle===cleDepartage)return;
 terminerDepartage('');
 byId('departage-resultats').replaceChildren();
 cleDepartage=cle;optionsDepartage=coups;
 for(const id of ['departage-a','departage-b']){
  const select=byId(id);
  select.replaceChildren(...coups.map((c,i)=>new Option(titreDepartage(c),String(i))));
 }
 byId('departage-a').selectedIndex=0;
 byId('departage-b').selectedIndex=1;
}
function choisirDepartage(index){
 terminerDepartage('');
 byId('departage-resultats').replaceChildren();
 byId('departage-a').selectedIndex=index;
 if(byId('departage-b').selectedIndex===index)byId('departage-b').selectedIndex=index===0?1:0;
 byId('departage').scrollIntoView({block:'start'});
 byId('departage-b').focus({preventScroll:true});
}
function afficherResultatDepartage(resultat,choix){
 const format=new Intl.NumberFormat('fr-FR',{maximumFractionDigits:2,signDisplay:'exceptZero'});
 const [a,b]=resultat.plans;
 const ecart=Math.round((a.note-b.note)*100)/100;
 const cause={pv:'points de victoire',recherche:'recherche',objectifs:'objectifs finaux',ressources:'réserves',
              puissance:'puissance',technologies:'technologies',revenu:'revenus',booster:'booster'};
 const contributions=Object.keys(cause).map(k=>[k,a.composantes[k]-b.composantes[k]])
   .filter(([,v])=>ecart*v>0).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1]));
 let texte='Égalité sur les suites examinées.';
 if(ecart){
  const nom=ecart>0?'Le coup A':'Le coup B';
  texte=nom+' ressort devant de '+format.format(Math.abs(ecart)).replace(/^\+/,'')+' PV équiv. sur les suites examinées.';
  if(contributions.length)texte+=' Principal avantage dans le calcul : '+cause[contributions[0][0]]+'.';
 }
 byId('departage-etat').textContent=texte+' Le top 10 ne change pas.';
 const zone=byId('departage-resultats');
 function ajouter(parent,tag,texte){
  const el=document.createElement(tag);el.textContent=texte;parent.append(el);return el;
 }
 resultat.plans.forEach((plan,i)=>{
  const card=ajouter(zone,'article','');
  ajouter(card,'h4',(i?'B':'A')+' · '+titreDepartage(choix[i]));
  ajouter(card,'strong',format.format(plan.note)+' PV équiv. estimés · '+format.format(plan.pv)+' PV simulés au compteur');
  const liste=ajouter(card,'ol','');
  for(const action of plan.actions){
   const li=ajouter(liste,'li',action.coup);
   if(action.rivaux.length){
    const d=ajouter(li,'details','');ajouter(d,'summary','Réponses adverses avant cette action');
    for(const [nom,coup] of action.rivaux)ajouter(d,'p',nom+' · '+coup);
   }
   if(action.paiement.length){
    const d=ajouter(li,'details','');ajouter(d,'summary','Préparation et paiement');
    ajouter(d,'p',action.paiement.join(' → '));
   }
  }
 });
}
function lancerDepartage(){
 const ids=['departage-a','departage-b'];
 const choix=ids.map(id=>optionsDepartage[byId(id).selectedIndex]);
 byId('departage-resultats').replaceChildren();
 if(!positionAlliance||choix.some(c=>!c)||choix[0]===choix[1]){
  terminerDepartage('Sélectionne deux coups différents.');return;
 }
 terminerDepartage('Préparation de la comparaison…');
 let worker;
 try{worker=new Worker('departage-worker.js?v=1')}
 catch{terminerDepartage('Comparaison indisponible. Le classement reste inchangé.');return}
 const t={worker};travailDepartage=t;
 byId('departage-go').disabled=true;byId('departage-stop').hidden=false;
 t.delai=setTimeout(()=>terminerDepartage('Chargement trop long. Le classement reste inchangé.'),30000);
 worker.onerror=()=>{if(travailDepartage===t)terminerDepartage('Comparaison indisponible. Le classement reste inchangé.')};
 worker.onmessage=({data})=>{
  if(travailDepartage!==t)return;
  if(data.type==='pret'){
   clearTimeout(t.delai);
   byId('departage-etat').textContent='Simulation à trois actions (5 secondes maximum)…';
   t.echeance=performance.now()+5000;
   t.delai=setTimeout(()=>terminerDepartage('Limite de 5 secondes : aucun résultat partiel affiché.'),5000);
   worker.postMessage({type:'comparer',position:positionAlliance,selection:choix.map(c=>[c.groupe,c.label,c.indice])});
   return;
  }
  if(t.echeance&&performance.now()>t.echeance){
   terminerDepartage('Limite de 5 secondes : aucun résultat partiel affiché.');return;
  }
  terminerDepartage();
  if(data.type==='resultat'&&data.plans?.length===2)afficherResultatDepartage(data,choix);
  else byId('departage-etat').textContent=data.raison||'Comparaison indisponible. Le classement reste inchangé.';
 };
 worker.postMessage({type:'charger'});
}
function brancherDepartage(){
 byId('departage-go').onclick=lancerDepartage;
 byId('departage-stop').onclick=()=>terminerDepartage('Comparaison annulée. Le classement reste inchangé.');
 for(const id of ['departage-a','departage-b'])byId(id).onchange=()=>{
  terminerDepartage('');byId('departage-resultats').replaceChildren();
 };
}
