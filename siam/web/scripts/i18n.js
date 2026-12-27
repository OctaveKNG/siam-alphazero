const $=id=>document.getElementById(id)
const arrows=['↑','→','↓','←']
const coord=s=>'abcde'[s%5]+(1+Math.floor(s/5))
const botNames=['','Trompinou','Pousse-Caillou','Éléphantôme','RhinocéRoche']
let lang='en', names, words
const t=(key,values={})=>languages[lang][key].replace(/\{(\w+)\}/g,(_,name)=>values[name])
const fmt=n=>n.toLocaleString(document.documentElement.lang).replaceAll('\u202f','\u00a0')
const directionLabel=i=>t(['faceUp','faceRight','faceDown','faceLeft'][i])

function translate(){
 document.title=t('title')
 document.documentElement.lang=lang==='pirate'?'fr':lang
 document.documentElement.dataset.locale=lang
 $('language').value=lang
 $('langCode').textContent=lang==='pirate'?'Pirate':lang.toUpperCase()
 for(const node of document.querySelectorAll('[data-t]'))node.textContent=t(node.dataset.t)
 for(const node of document.querySelectorAll('[data-label]'))node.setAttribute('aria-label',t(node.dataset.label))
 for(const node of document.querySelectorAll('[data-tip]'))node.title=t(node.dataset.tip)
 botNames[0]=t('you')
 names=[t('elephants'),t('rhinos')]
 words={enter:t('entry'),'enter-push':t('forcedEntry'),push:t('push'),move:t('move'),rotate:t('rotation'),exit:t('exit')}
 teachPush()
 if(!state){$('title').textContent=t('loading');return}
 if($('copy').querySelector('span').textContent)$('copy').querySelector('span').textContent=t('copied')
 mountPlayers()
 // Keep the board under the motion layer intact while a move finishes.
 if(!moving)render()
 victory.refresh()
 if(!$('error').hidden)$('title').textContent=t('interrupted')
 if(currentRanking){
  const stage=$('cupStage').value
  reports=[]
  displayRanking(currentRanking)
  if(stage){$('cupStage').value=stage;displayCup()}
 }
}
function initLanguage(){
 try{
  const saved=localStorage.getItem('siam.language')
  if(Object.hasOwn(languages,saved))lang=saved
 }catch{}
 translate()
 $('language').onchange=()=>{
  lang=$('language').value
  try{localStorage.setItem('siam.language',lang)}catch{}
  translate()
 }
}
