// Same cell alphabet as engine.rules.from_str and the exact pieces used in play.
function diagram(element,line){
 element.replaceChildren()
 for(const symbol of line){
  const cell=document.createElement('i')
  if(symbol==='*')cell.className='marked'
  else if(symbol!=='.')cell.innerHTML=token('.#NESWnesw'.indexOf(symbol))
  if(String(element.children.length)===element.dataset.winner)cell.className='winner'
  element.append(cell)
 }
}
for(const row of document.querySelectorAll('[data-line]')){
 row.setAttribute('aria-hidden','true')
 diagram(row,row.dataset.line+(row.classList.contains('eject')?'#':''))
}
diagram($('mini'),'******...**###**...******')
for(const next of document.querySelectorAll('#rules .next'))withArrows(next,'→')

let facing=0
function teachPush(){
 diagram($('sample'),'E'+'nesw'[facing]+'##.')
 const total=1+[0,1,0,-1][facing]
 const label=t('forceTotal',{sum:total})
 $('sample').setAttribute('aria-label',t('experiment')+' · '+names[1]+' '+arrows[facing]+' · '+label)
 const strength=document.createElement('b')
 strength.textContent=label
 $('verdict').classList.toggle('pass',total===2)
 $('verdict').replaceChildren(strength,t(['forceAgainst','forceSide','forceYes'][total]))
 for(const [d,button] of [...$('orient').children].entries()){
  button.setAttribute('aria-pressed',String(facing===d))
  button.setAttribute('aria-label',directionLabel(d))
 }
}
arrows.forEach((arrow,d)=>{
 const button=document.createElement('button')
 withArrows(button,arrow)
 button.onclick=()=>{facing=d;teachPush()}
 $('orient').append(button)
})
for(const lesson of $('book').querySelectorAll('details')){
 lesson.ontoggle=()=>{
  if(lesson.open){
   const book=$('book')
   const offset=lesson.getBoundingClientRect().top-book.getBoundingClientRect().top
   if(offset<0||offset+lesson.offsetHeight>book.clientHeight)book.scrollTop+=offset
  }
 }
}
$('help').onclick=()=>{pause();$('rules').showModal()}
$('closeRules').onclick=()=>$('rules').close()
