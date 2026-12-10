import {verifierPlafondsEnchere} from './evaluation-factions.mjs?v=3';

const criteres={geographie:'Carte et terraformation',economie:'Économie',objectifs:'Objectifs',
               recherche:'Recherche et technologies',concurrence:'Concurrence',flotte:'Flotte et alliances'};
const phases={
 stateSetupChooseRace:['Choix d’une faction','Choisis ensuite ta faction sur BGA.'],
 stateSetupDraft:['Enchères de factions'],
 stateSetupAddDraft:['Composition du draft','Choisis la faction à ajouter sur BGA.'],
 stateSetupBanRace:['Exclusion de factions','Choisis la faction à exclure sur BGA.'],
};
const planetes=['','Terra','Oxyde','Volcanique','Désert','Marais','Titane','Glace','Gaia','Transdim',
                'Planète perdue','Astéroïde','Protoplanète'];
const decimal=new Intl.NumberFormat('fr-FR',{maximumFractionDigits:2});

function el(tag,texte,classe){
 const node=document.createElement(tag);
 if(texte!==undefined)node.textContent=texte;
 if(classe)node.className=classe;
 return node;
}
const note=n=>Number.isFinite(n)?decimal.format(n)+' / 10':'—';
const pluriel=(n,singulier,pluriel=singulier+'s')=>n+' '+(n>1?pluriel:singulier);
const coord=({q,r})=>'('+q+', '+r+')';

function aideEnchere({bid},lignes){
 const info=el('details',undefined,'faction-bid-disclosure');
 info.append(el('summary','Préparer mes enchères'));
 if(!bid.ready){info.append(el('p',bid.reason));return info;}

 const formulaire=el('form',undefined,'faction-bids');
 formulaire.noValidate=true;
 formulaire.append(el('p','Fixe tes plafonds ici, puis saisis tes enchères sur BGA. Entre 0 pour ne proposer aucun PV.'));
 const groupe=el('fieldset',undefined,'faction-bid-fields');
 groupe.append(el('legend','Plafonds personnels en PV'));
 const champs=new Map();
 for(const ligne of lignes.filter(r=>bid.factionIds.includes(r.id))){
  const label=el('label',ligne.name), input=el('input');
  input.type='number'; input.min='0'; input.step='1';
  label.append(input);groupe.append(label);champs.set(ligne.id,input);
 }
 const verifier=el('button','Vérifier mes plafonds');
 verifier.type='submit';
 const retour=el('p');
 retour.id='faction-bid-status';retour.setAttribute('role','status');
 formulaire.append(groupe,verifier,retour);
 formulaire.addEventListener('input',event=>{
  event.target.removeAttribute('aria-invalid');
  retour.textContent='';
 });
 formulaire.addEventListener('submit',event=>{
  event.preventDefault();
  const valeurs=Object.fromEntries([...champs].map(([id,input])=>[id,input.value]));
  const {complete,invalidIds}=verifierPlafondsEnchere(bid,valeurs);
  for(const [id,input] of champs)input.setAttribute('aria-invalid',String(invalidIds.includes(id)));
  retour.textContent=complete?'Plafonds saisis. Saisis tes enchères directement sur BGA.'
    :'Renseigne un nombre entier de PV à partir de 0 pour chaque faction.';
  if(!complete)[...champs].find(([id])=>invalidIds.includes(id))?.[1].focus();
 });
 info.append(formulaire);
 return info;
}

function afficherResume(root,comparison,lignes,classement){
 const [phase,action]=phases[comparison.phase]??['Mise en place',''];
 const entete=el('div',undefined,'faction-summary-head');
 entete.append(el('h2','Choix des factions'),el('p',phase+' · '+(comparison.fleet?'La Flotte perdue':'Jeu de base'),'faction-phase'));
 const statut=el('p',undefined,'faction-summary-result');
 statut.id='faction-comparison-status';statut.setAttribute('role','status');
 root.replaceChildren(entete,statut);
 const tete=lignes[0], suivante=lignes[1];
 if(!tete){
  statut.textContent='Aucune faction candidate dans cette position.';
 }else if(classement){
  const premiers=lignes.filter(l=>l.total===tete.total);
  if(premiers.length>1){
   statut.textContent='Égalité en tête · '+premiers.map(l=>l.name).join(', ')+' · '+note(tete.total);
  }else if(suivante){
   statut.textContent=tete.name+' en tête du comparatif · '+note(tete.total);
   const ecarts=Object.entries(comparison.weights).map(([k,poids])=>[k,(tete.criteria[k].score-suivante.criteria[k].score)*poids/100]);
   const [critere,contribution]=ecarts.sort((a,b)=>b[1]-a[1])[0]??[];
   const raison=contribution>0?' · Écart principal sur « '+criteres[critere]+' »':'';
   root.append(el('p','+'+decimal.format(tete.total-suivante.total)+' point sur '+suivante.name+raison));
  }else{
   statut.textContent=tete.name+' · Seule faction candidate · '+note(tete.total);
  }
  if(comparison.preference?.factionId===tete.id){
   const stable=comparison.preference.stable;
   root.append(el('p',stable?'Première place stable lorsque les poids varient de ±5 points.':
    'Classement sensible aux poids · la première place peut changer si les poids varient de ±5 points.',
    stable?'faction-context':'faction-caution'));
  }
  root.append(el('p','Comparatif indicatif sur 10.','faction-context'));
 }else{
  statut.textContent='Évaluation incomplète · '+pluriel(lignes.length,'faction candidate','factions candidates');
  if(comparison.ranking?.reason)root.append(el('p',comparison.ranking.reason));
 }
 if(comparison.warnings?.length){
  const raisons=el('ul',undefined,'faction-warnings');
  for(const texte of [...new Set(comparison.warnings)])raisons.append(el('li',texte));
  root.append(raisons);
 }
 if(action&&!comparison.bid)root.append(el('p',action,'faction-context'));
 if(comparison.bid)root.append(aideEnchere(comparison,lignes));
}

function ressources({credits,minerai,qic}){
 return [pluriel(credits,'crédit'),pluriel(minerai,'minerai'),qic?`${qic} QIC`:null].filter(Boolean).join(' · ');
}

function coutMine(mine){
 const terrain=planetes[mine.planetType]??'Planète';
 const cout=el('span',terrain+' · '+ressources(mine.cout));
 if(mine.etapesOffertes)cout.append(el('small',pluriel(mine.etapesOffertes,'étape offerte','étapes offertes')+' avec le pouvoir des Géants'));
 return cout;
}

function carteDepart(depart,rang,faction,calculMines,onLocate){
 const carte=el('li',undefined,'faction-opening');
 const entete=el('div',undefined,'faction-opening-head');
 const bouton=el('button','Localiser le départ','faction-locate');
 bouton.type='button';bouton.setAttribute('aria-label',`Localiser le départ ${rang} de ${faction}`);
 bouton.setAttribute('aria-pressed','false');
 bouton.addEventListener('click',()=>onLocate(depart,bouton));
 entete.append(el('strong','Départ '+rang),bouton);carte.append(entete);
 if(calculMines&&Number.isInteger(depart.nombreExtensions)){
  const n=depart.nombreExtensions;
  carte.append(el('p',n?pluriel(n,'site de mine payable','sites de mine payables'):'Aucun site de mine payable dans cette hypothèse','faction-opening-metric'));
 }
 const couts=el('dl',undefined,'faction-opening-costs');
 for(const [titre,mine] of [['Première cible',depart.extension],['Repli',depart.alternative]]){
  if(!mine)continue;
  const valeur=el('dd');valeur.append(coutMine(mine));
  couts.append(el('dt',titre),valeur);
 }
 if(couts.childElementCount)carte.append(couts);
 const reperes=el('details',undefined,'faction-opening-positions');
 reperes.append(el('summary','Coordonnées et portée'),el('p','Sites de départ · '+depart.sites.map(coord).join(' · ')));
 for(const [titre,mine] of [['Cible',depart.extension],['Repli',depart.alternative]]){
  if(mine)reperes.append(el('p',`${titre} ${coord(mine)} depuis ${coord(mine.origine)} · `+
    pluriel(mine.distance,'case')+' · '+pluriel(mine.etapes,'étape de terraformation','étapes de terraformation')));
 }
 carte.append(reperes);
 return carte;
}

function afficherDeparts(root,lignes,localiser){
 root.replaceChildren(el('h3','Départs à comparer'));
 if(!lignes.length){root.append(el('p','Aucun départ disponible pour cette position.'));return;}
 const label=el('label','Faction'), select=el('select');
 select.id='faction-choice';label.htmlFor=select.id;
 for(const ligne of lignes)select.add(new Option(ligne.name,ligne.id));
 const contenu=el('div');root.append(label,select,contenu);
 let actif=null;
 function repere(depart,bouton){
  const deselection=actif===bouton;
  actif?.setAttribute('aria-pressed','false');
  actif=deselection?null:bouton;
  if(actif)actif.setAttribute('aria-pressed','true');
  localiser(actif?depart:null);
 }
 function choisirFaction(){
  contenu.replaceChildren();
  const ligne=lignes.find(r=>String(r.id)===select.value);
  const donnees=ligne?.departs;
  if(!donnees){contenu.append(el('p','Départs indisponibles pour cette faction.'));return;}
  const calculMines=donnees.statut==='complet';
  const piece=donnees.typePiece==='institut'?'institut':'mine';
  contenu.append(el('p','Placement initial · '+pluriel(donnees.minimumSites,piece),'faction-opening-metric'));
  if(donnees.statut==='incomplet'){
   contenu.append(el('p',pluriel(donnees.sitesLibres,'site natal libre','sites natals libres')+' · Aucun ensemble de départ complet dans cet export.'));
   return;
  }
  if(!calculMines)contenu.append(el('p','Coûts de terraformation indisponibles pour cette faction. Les sites de départ restent localisables.'));
  if(!donnees.scenarios.length)return;
  const options=el('select');options.id='faction-scenario';
  for(const scenario of donnees.scenarios){
   const libelle=scenario.id==='avec-qic'?'Avec 1 QIC disponible':scenario.id==='sans-qic'?'Sans QIC':'Placements de départ';
   options.add(new Option(libelle,scenario.id));
  }
  if(calculMines&&donnees.scenarios.length>1){
   const hypothese=el('label','Hypothèse de ressources');hypothese.htmlFor=options.id;
   contenu.append(hypothese,options);
  }
  const zone=el('div');contenu.append(zone);
  if(donnees.condition){
   const hypothese=el('details',undefined,'faction-opening-positions');
   hypothese.append(el('summary','Hypothèses de calcul'),el('p',donnees.condition),
    el('p','Les cibles proposées sont des achats indépendants à partir du même départ.'));
   contenu.append(hypothese);
  }
  function montrerScenario(){
   const scenario=donnees.scenarios.find(s=>s.id===options.value);
   zone.replaceChildren();
   if(calculMines)zone.append(el('p','Réserve prise en compte · '+ressources(scenario.budget),'faction-context'));
   if(!scenario.departs.length){zone.append(el('p','Aucun départ proposé dans cette hypothèse.'));return;}
   const liste=el('ol',undefined,'faction-opening-list');
   scenario.departs.slice(0,3).forEach((depart,i)=>liste.append(carteDepart(depart,i+1,ligne.name,calculMines,repere)));
   zone.append(liste);
  }
  options.addEventListener('change',()=>{actif=null;localiser(null);montrerScenario();});
  montrerScenario();
 }
 select.addEventListener('change',()=>{actif=null;localiser(null);choisirFaction();});
 choisirFaction();
}

function afficherDetails(root,comparison,lignes){
 root.replaceChildren();
 if(!lignes.length)return;
 const details=el('details',undefined,'faction-comparison');
 details.append(el('summary','Comparer les critères'));
 const selection=el('fieldset',undefined,'faction-picker');
 selection.append(el('legend','Choisis jusqu’à trois factions'));
 const filtres=el('div',undefined,'faction-picker-options');selection.append(filtres);
 const region=el('div',undefined,'faction-table-scroll');
 region.setAttribute('aria-label','Tableau comparatif des factions');region.setAttribute('role','region');
 region.tabIndex=0;
 const table=el('table');table.id='faction-comparison-table';
 const annonce=el('p',undefined,'faction-context');annonce.setAttribute('aria-live','polite');
 region.append(table);details.append(selection,annonce,region);root.append(details);
 const cases=lignes.map((ligne,i)=>{
  const champ=el('input');champ.type='checkbox';champ.checked=i<3;
  const label=el('label');label.append(champ,ligne.name);filtres.append(label);
  return champ;
 });
 function afficherTable(){
  const affichees=lignes.filter((_,i)=>cases[i].checked);
  cases.forEach(champ=>{champ.disabled=!champ.checked&&affichees.length>=3;});
  annonce.textContent=affichees.length?pluriel(affichees.length,'faction comparée','factions comparées'):'Sélectionne les factions à comparer.';
  region.hidden=!affichees.length;
  table.replaceChildren();
  if(!affichees.length)return;
  table.createCaption().textContent='Notes et justifications';
  const enTete=table.createTHead().insertRow();
  for(const nom of ['Critère et poids',...affichees.map(l=>l.name)]){
   const titre=el('th',nom);titre.scope='col';enTete.append(titre);
  }
  const corps=table.createTBody();
  const totaux=corps.insertRow();
  const total=el('th','Note finale pondérée');total.scope='row';totaux.append(total);
  for(const r of affichees){
   const cellule=totaux.insertCell();
   cellule.append(el('strong',note(r.total??r.noteDisponible)));
   if(r.coverage<100)cellule.append(el('small',
    r.coverage?`Provisoire · ${r.coverage} % des critères pondérés`:'Aucun critère renseigné.'));
  }
  for(const [k,poids] of Object.entries(comparison.weights)){
   const ligne=corps.insertRow();
   const critere=el('th',criteres[k]??k);critere.scope='row';
   critere.append(el('small',poids+' %'));ligne.append(critere);
   for(const r of affichees){
    const valeur=r.criteria[k], cellule=ligne.insertCell();
    cellule.append(el('strong',note(valeur?.score)),el('small',valeur?.reason??'Donnée indisponible.'));
   }
  }
 }
 selection.addEventListener('change',afficherTable);
 afficherTable();
}

export function afficherChoixFactions(comparison,{resume,departs,details,localiser}){
 const lignes=[...comparison.rows];
 const classement=lignes.length>0&&lignes.every(r=>Number.isFinite(r.total))&&comparison.ranking?.available!==false;
 if(classement)lignes.sort((a,b)=>b.total-a.total);
 resume.classList.add('faction-summary');
 departs.classList.add('faction-departs');
 details.classList.add('faction-details');
 afficherResume(resume,comparison,lignes,classement);
 afficherDeparts(departs,lignes,localiser);
 afficherDetails(details,comparison,lignes);
}
