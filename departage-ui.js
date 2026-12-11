/* global byId, positionAlliance, presenterCoup */
'use strict';
const budgetDepartage=30000;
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
 const zone=byId('departage-resultats');
 zone.replaceChildren();
 function ajouter(parent,tag,texte){
  const el=document.createElement(tag);el.textContent=texte;parent.append(el);return el;
 }
 resultat.plans.forEach((plan,i)=>{
  const card=ajouter(zone,'article','');
  ajouter(card,'h4',(i?'B':'A')+' · '+titreDepartage(choix[i]));
  ajouter(card,'p',resultat.profondeur+' actions simulées');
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
 return texte+' Le classement ne change pas.';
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
 try{worker=new Worker('departage-worker.js?v=2')}
 catch{terminerDepartage('Comparaison indisponible. Le classement reste inchangé.');return}
 const t={worker, resume:''};travailDepartage=t;
 byId('departage-go').disabled=true;byId('departage-stop').hidden=false;
 const conserver=motif=>terminerDepartage(motif+(t.resume
   ? ' Comparaison à 2 actions conservée. '+t.resume
   : ' Aucune comparaison à 2 actions terminée.'));
 const limite=()=>conserver('Limite de 30 secondes atteinte.');
 const montrer=data=>{
   const d=data.profondeur;
   if((d!==2&&d!==3)||data.plans?.length!==2||!data.plans.every(p=>p.actions?.length===d))return false;
   t.resume=afficherResultatDepartage(data,choix);
   return true;
 };
 t.arreter=()=>t.resume?conserver('Calcul arrêté.'):terminerDepartage('Comparaison arrêtée.');
 t.delai=setTimeout(()=>terminerDepartage('Chargement trop long. Le classement reste inchangé.'),30000);
 worker.onerror=()=>{if(travailDepartage===t)conserver('Calcul interrompu.')};
 worker.onmessage=({data})=>{
   if(travailDepartage!==t)return;
   if(data.type==='pret'){
     clearTimeout(t.delai);
     byId('departage-etat').textContent='Comparaison à 2 actions en cours (30 secondes de calcul maximum)…';
     t.echeance=performance.now()+budgetDepartage;
     t.delai=setTimeout(limite,budgetDepartage);
     worker.postMessage({type:'comparer',position:positionAlliance,budget:budgetDepartage/1000,
       selection:choix.map(c=>[c.groupe,c.label,c.indice])});
     return;
   }
   if(t.echeance&&performance.now()>t.echeance){limite();return;}
   if(data.type==='palier'&&data.profondeur===2&&montrer(data)){
     byId('departage-etat').textContent='À 2 actions : '+t.resume+' Calcul à 3 actions en cours…';
     return;
   }
   if(data.type==='resultat'){
     if(data.motif==='delai'){if(!t.resume&&data.profondeur===2)montrer(data);limite();return;}
     if(montrer(data)){
       if(data.profondeur===3)terminerDepartage('À 3 actions : '+t.resume);
       else conserver('La comparaison à 3 actions n’a pas pu aboutir.');
       return;
     }
   }
   conserver(data.raison||'Comparaison indisponible.');
 };
 worker.postMessage({type:'charger'});
}
function brancherDepartage(){
 byId('departage-go').onclick=lancerDepartage;
 byId('departage-stop').onclick=()=>travailDepartage?.arreter();
 for(const id of ['departage-a','departage-b'])byId(id).onchange=()=>{
  terminerDepartage('');byId('departage-resultats').replaceChildren();
 };
}
