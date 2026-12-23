"use strict";
let cookbookOffer = null;
let cookbookShowing = false;
const cookbookWords = {
 SK: {button:"Kuchárka", title:"Moja offline kuchárka", privateHint:"Súkromné recepty ostávajú v počítači. V bežnom chate stačí napísať: Daj mi recept na názov jedla.", list:"Moje recepty", local:"Nájsť lokálny recept", find:"Nájsť", add:"Pridať vlastný recept", name:"Názov", aliases:"Iné názvy (aj v druhom jazyku, jeden na riadok)", ingredients:"Suroviny a množstvá (jeden riadok na položku)", steps:"Postup (jeden krok na riadok)", notes:"Poznámky / porcie", preview:"Skontrolovať pred uložením", public:"Verejný recept cez Envoy", publicHint:"Napíš výlučne verejný názov jedla. Pred odoslaním si vyžiadam súhlas.", publicName:"Verejný názov jedla", publicButton:"Pripraviť vyhľadanie", yes:"ÁNO", no:"NIE", save:"Uložiť offline?", search:"Povoliť verejné vyhľadanie?", language:"Zobraziť pôvodný jazyk?", error:"Kuchárka nie je dostupná.", empty:"Zatiaľ nemáš uložený recept."},
 EN: {button:"Cookbook", title:"My offline cookbook", privateHint:"Your private recipes stay on this computer. In chat, simply type: Give me a recipe for a dish.", list:"My recipes", local:"Find a local recipe", find:"Find", add:"Add your own recipe", name:"Name", aliases:"Other names (including another language, one per line)", ingredients:"Ingredients and quantities (one per line)", steps:"Directions (one step per line)", notes:"Notes / servings", preview:"Review before saving", public:"Public recipe via Envoy", publicHint:"Enter only a public dish name. Permission is required before sending.", publicName:"Public dish name", publicButton:"Prepare lookup", yes:"YES", no:"NO", save:"Save offline?", search:"Approve public lookup?", language:"Show the original language?", error:"Cookbook unavailable.", empty:"You have no saved recipes yet."}
};
function cookbookLang(){return localStorage.getItem("sirius_language")==="EN"?"EN":"SK";}
function translateCookbook(lang){
 const t=cookbookWords[lang]||cookbookWords.SK;
 const ids={ "btn-cookbook":"button","cookbook-title":"title","cookbook-private-hint":"privateHint","cookbook-list-button":"list","cookbook-local-label":"local","cookbook-find-button":"find","cookbook-add-label":"add","cookbook-name-label":"name","cookbook-alias-label":"aliases","cookbook-ingredients-label":"ingredients","cookbook-steps-label":"steps","cookbook-notes-label":"notes","cookbook-preview-button":"preview","cookbook-public-label":"public","cookbook-public-hint":"publicHint","cookbook-public-name-label":"publicName","cookbook-public-button":"publicButton","cookbook-confirm-yes":"yes","cookbook-confirm-no":"no"};
 for(const [id,key] of Object.entries(ids)) document.getElementById(id).textContent=t[key];
 document.getElementById("cookbook-panel").setAttribute("aria-label",t.title);
}
function hideCookbookButtons(){
 cookbookOffer=null;
 document.getElementById("cookbook-confirmation").hidden=true;
}
function clearPrivateForm(){
 for(const id of ["cookbook-name","cookbook-aliases","cookbook-ingredients","cookbook-steps","cookbook-notes","cookbook-local-title","cookbook-public-title"]){
   document.getElementById(id).value="";
 }
}
function cancelCookbookLocal(){
 const lang=cookbookLang();
 hideCookbookButtons();
 cookbookShowing=false;
 clearPrivateForm();
 document.getElementById("cookbook-list").replaceChildren();
 fetch("http://127.0.0.1:18787/cookbook",{method:"POST",headers:{"Content-Type":"application/json","X-Sirius-Token":window.pywebview?.token||""},
 body:JSON.stringify({action:"cancel",language:lang,payload:{}})}).catch(()=>{});
}
function previewCookbook(){
 const val=id=>document.getElementById(id).value;
 const list=id=>val(id).split(/\r?\n/).filter(s=>s.trim());
 cookbookRequest("draft",{title:val("cookbook-name"),language:cookbookLang(),aliases:list("cookbook-aliases"),
 ingredients:list("cookbook-ingredients"),steps:list("cookbook-steps"),notes:val("cookbook-notes")});
}
function cookbookConfirm(choice){
 const offer=cookbookOffer;
 if(!offer||offer.lang!==cookbookLang()||offer.version!==responseVersion||!["yes","no"].includes(choice))return;
 hideCookbookButtons();
 cookbookRequest("confirm",{id:offer.id,choice});
}
function renderCookbook(result,lang,version){
 if(version!==responseVersion||lang!==cookbookLang())return;
 hideLocalButtons(); hideEnvoyButtons(); hideCookbookButtons();
 const t=cookbookWords[lang];
 cookbookShowing=true;
 document.getElementById("output").textContent=result.message||t.error;
 document.getElementById("output-window").scrollTop=0;
 showAnswerSource(typeof result.source_details==="string"?result.source_details:null);
 renderAnswerState(result.answer_state,lang);
 const list=document.getElementById("cookbook-list");
 if (Array.isArray(result.recipes)){
   list.replaceChildren();
   if(!result.recipes.length)list.textContent=t.empty;
   for(const recipe of result.recipes){
     if(!recipe||typeof recipe.title!=="string"||!["SK","EN"].includes(recipe.language)||typeof recipe.id!=="string"||!/^[a-f0-9]{32}$/.test(recipe.id))continue;
     const b=document.createElement("button");b.type="button";b.textContent=recipe.title+" ("+recipe.language+")";b.addEventListener("click",()=>cookbookRequest("open",{id:recipe.id}));list.append(b);
   }
   document.getElementById("cookbook-panel").hidden=false;
 }
 const o=result.cookbook_confirmation;
 if(result.status==="NEEDS_CONFIRMATION"&&o&&typeof o.id==="string"&&/^[a-f0-9]{32}$/.test(o.id)&&["save","language","search"].includes(o.kind)){
    cookbookOffer={id:o.id,kind:o.kind,lang,version};
    document.getElementById("cookbook-confirm-label").textContent=t[o.kind];
    document.getElementById("cookbook-confirmation").hidden=false;
 }
 if(result.status==="OK"&&result.recipe) clearPrivateForm();
}
function cookbookRequest(action,payload){
 const lang=cookbookLang(),t=cookbookWords[lang];
 hideCookbookButtons();hideEnvoyButtons();hideLocalButtons();showAnswerSource(null);
 const version=++responseVersion;
 document.getElementById("output").textContent=lang==="EN"?"Working locally…":"Spracúvam…";
 fetch("http://127.0.0.1:18787/cookbook",{method:"POST",headers:{"Content-Type":"application/json","X-Sirius-Token":window.pywebview?.token||""},
 body:JSON.stringify({action,language:lang,payload})})
 .then(r=>{if(!r.ok)throw Error("cookbook");return r.json();})
 .then(data=>{const result=data.dispatcher_result?.data;if(!result?.private_cookbook)throw Error("cookbook");renderCookbook(result,lang,version);})
 .catch(()=>{if(version===responseVersion){document.getElementById("output").textContent=t.error;hideCookbookButtons();renderAnswerState("error",lang);}});
}
