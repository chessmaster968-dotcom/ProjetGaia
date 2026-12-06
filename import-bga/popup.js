const simulateur='https://chessmaster968-dotcom.github.io/ProjetGaia/';
const champ=document.querySelector('#url');
const statut=document.querySelector('#status');
function adresse(texte){
 const url=new URL(texte);
 if(url.protocol!=='https:' || !/(^|\.)boardgamearena\.com$/.test(url.hostname)
    || !/\/(gaiaproject|tableview|gamepanel|table)\/?$/.test(url.pathname) || !/^\d+$/.test(url.searchParams.get('table')||''))
   throw Error('Ouvre la partie, puis copie l’adresse du plateau de Projet Gaia.');
 return url;
}
chrome.tabs.query({active:true,currentWindow:true}).then(([tab])=>{
 try{if(!champ.value)champ.value=adresse(tab.url).href}catch{}
});
function extraire(){
 let d=window.gameui?.gamedatas;
 if(!d){for(const f of document.querySelectorAll('iframe')){try{const candidate=f.contentWindow?.gameui?.gamedatas;if(candidate?.board && candidate.map && candidate.players && candidate.gamestate){d=candidate;break}}catch{}}}
 if(!d?.board || !d.map || !d.players || !d.gamestate)return null;
 const champs=['board','map','players','gamestate','gamestates','income','passOrder','playerorder','playerList'];
 const position=Object.fromEntries(champs.filter(k=>k in d).map(k=>[k,d[k]]));
 position.notifications={move_nbr:d.notifications?.move_nbr};
 return JSON.stringify(position);
}
async function attendre(id,fonction,monde,args=[]){
 for(let essai=0;essai<90;essai++){
  const tab=await chrome.tabs.get(id);
  if(tab.status==='complete'){
   const cadres=await chrome.scripting.executeScript({target:{tabId:id,allFrames:fonction===extraire},world:monde,func:fonction,args});
   const r=cadres.find(r=>r.result);
   if(r?.result)return r.result;
  }
  await new Promise(resolve=>setTimeout(resolve,500));
 }
 throw Error(fonction===extraire?'Extraction BGA impossible : données du plateau introuvables.':'Transfert impossible : le formulaire JSON du simulateur ne répond pas.');
}
document.querySelector('form').onsubmit=async e=>{
 e.preventDefault();
 const bouton=e.target.querySelector('button');bouton.disabled=true;
 try{
  const url=adresse(champ.value);
  // Une page fraîche contient l’état serveur du dernier coup enregistré.
  statut.textContent='Lecture du plateau… Garde cette fenêtre ouverte.';
  let source;
  const [active]=await chrome.tabs.query({active:true,currentWindow:true});
  if(active?.url){
   try{
    const ouverte=adresse(active.url);
    if(ouverte.searchParams.get('table')===url.searchParams.get('table')){
     const direct=await chrome.scripting.executeScript({target:{tabId:active.id},world:'MAIN',func:extraire});
     source=direct.find(r=>r.result)?.result;
     if(!source){const cadres=await chrome.scripting.executeScript({target:{tabId:active.id,allFrames:true},world:'MAIN',func:extraire});source=cadres.find(r=>r.result)?.result;}
    }
   }catch{}
  }
  if(!source){
   const partie=await chrome.tabs.create({url:url.href,active:false});
   try{source=await attendre(partie.id,extraire,'MAIN')}finally{await chrome.tabs.remove(partie.id)}
  }
  statut.textContent='Position extraite ('+source.length+' caractères). Transfert vers le simulateur…';
  const destination=new URL(simulateur);destination.searchParams.set('import',Date.now().toString());
  const cible=await chrome.tabs.create({url:destination.href,active:false});
  await attendre(cible.id,(json)=>{
   const input=document.querySelector('#import');
   if(!input?.onchange||!document.querySelector('#faction-comparison-panel'))return false;
   const transfert=new DataTransfer();
   transfert.items.add(new File([json],'position-bga.json',{type:'application/json'}));
   input.files=transfert.files;input.dispatchEvent(new Event('change',{bubbles:true}));
   return true;
  },'MAIN',[source]);
  await chrome.tabs.update(cible.id,{active:true});
 }catch(err){statut.textContent=err.message}finally{bouton.disabled=false}
};
