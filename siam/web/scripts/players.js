const defaults=[0,32,32,128,512], seats=[0,4], levels=[0,512]
let roster=[], running=false, pace=1, timer=0, revision=0, moving=false
const duel=()=>me<0
const twoPlayers=()=>seats[0]===0&&seats[1]===0
const playerName=p=>twoPlayers()?t('localPlayer',{n:p+1}):botNames[seats[p]]
const over=()=>state.winner!==null||(duel()&&state.moves.length>=200)
const modelFor=p=>roster[seats[p]]

// Freeze the actual arena IDs for the entire game, including undo and retries.
// Never give one set of weights several names when the arena is incomplete.
function lineup(table,opening){
 const list=[{}]
 if(!table?.champion){
  if(opening.opponent)throw Error('No ranking available')
  list[4]={key:null,iteration:opening.iteration}
  return list
 }
 const available=Object.entries(table.scores).map(([key,score])=>({key,...score}))
 const champion=available.find(m=>m.key===table.champion)
 list[4]=champion
 const others=available.filter(m=>m.key!==champion.key&&m.elo<champion.elo).sort((a,b)=>a.elo-b.elo)
 const anchors=[1,676,2100]
 const tiers=others.length<3?(others.length===2?[1,3]:[1]):[1,2,3]
 let first=0
 for(const [index,id] of tiers.entries()){
  const last=others.length-(tiers.length-index)
  if(first>last)break
  const exact=others.findIndex(m=>m.iteration===anchors[id-1])
  const fallback=Math.round((id-1)*last/2)
  const i=exact>=first&&exact<=last?exact:Math.min(last,Math.max(first,fallback))
  list[id]=others[i]
  first=i+1
 }
 return list
}
function rankLabel(id){
 if(!id)return ''
 if(!roster[id].key)return t('model')+' '+fmt(roster[id].iteration)
 return t(['','beginner','amateur','expert','champion'][id])
}
function modelLabel(id){
 const bot=roster[id]
 return !id?t('you'):t('model')+' '+fmt(bot.iteration)+(bot.elo==null?'':' · '+fmt(bot.elo)+' Elo')
}
function closePicker(refocus=false){
 const open=document.querySelector('.picker.open')
 if(!open)return
 open.classList.remove('open')
 open.querySelector('.sheet').hidden=true
 const pick=open.querySelector('.pick')
 pick.setAttribute('aria-expanded','false')
 if(refocus)pick.focus({preventScroll:true})
}
for(const event of ['pointerdown','focusin']){
 document.addEventListener(event,e=>{if(!e.target.closest('.picker.open'))closePicker()})
}
document.addEventListener('keydown',e=>{if(e.key==='Escape')closePicker(true)})

function mountPlayers(){
 for(const p of [0,1]){
  const el=$(p===(me===1?1:0)?'bottom':'top'), id=seats[p]
  const choices=roster.map((bot,i)=>'<button class="profile" data-profile="'+i+'" aria-pressed="'+(i===id)+'">'+
   avatars[i]+'<b>'+(!i&&twoPlayers()?playerName(p):botNames[i])+'</b><small>'+rankLabel(i)+'</small><span class="mark">'+(i===id?check:'')+'</span></button>').join('')
  const localChoice=id&&!seats[1-p]?'<button class="localPlay">'+t('localGame')+'</button>':''
  const budget='<div class="budget"><small>'+t('simulations')+'</small><div class="segments" role="group" aria-label="'+t('simulations')+' · '+names[p]+'">'+
   [32,128,512].map(n=>'<button data-sims="'+n+'" aria-pressed="'+(levels[p]===n)+'">'+n+'</button>').join('')+'</div></div>'
  el.dataset.side=p
  el.classList.toggle('herd',p===0)
  el.innerHTML='<div class="camp">'+crest(p)+'<div><b>'+names[p]+'</b><span class="reserve" role="img"></span></div></div>'+
   '<div class="picker"><button class="pick" aria-expanded="false" aria-controls="choices'+p+'">'+avatars[id]+
   '<span class="identity"><b>'+playerName(p)+'</b>'+(id?'<small>'+rankLabel(id)+'</small>':'')+'</span>'+chevron+'</button>'+
   '<div class="sheet" role="group" aria-label="'+t('player')+' · '+names[p]+'" id="choices'+p+'" hidden>'+choices+localChoice+'</div></div>'+(id?budget:'')
  const box=el.querySelector('.picker'),pick=box.querySelector('.pick'),sheet=box.querySelector('.sheet')
  pick.title=twoPlayers()?playerName(p):modelLabel(id)
  pick.setAttribute('aria-label',names[p]+' · '+playerName(p)+' '+rankLabel(id)+' · '+t('switchPlayer'))
  pick.onclick=()=>{
   if(!sheet.hidden){closePicker(true);return}
   if(running)pause()
   if(busy)return
   closePicker()
   sheet.hidden=false;box.classList.add('open');pick.setAttribute('aria-expanded','true')
   sheet.querySelector('[aria-pressed=true]').focus({preventScroll:true})
   sheet.scrollIntoView({block:'nearest'})
  }
  box.onkeydown=e=>{
   if(!['ArrowDown','ArrowUp','Home','End'].includes(e.key))return
   e.preventDefault()
   if(sheet.hidden){pick.click();return}
   const buttons=[...sheet.children], n=buttons.length, i=buttons.indexOf(document.activeElement)
   buttons[e.key==='Home'?0:e.key==='End'?n-1:(i+(e.key==='ArrowDown'?1:-1)+n)%n].focus({preventScroll:true})
  }
  for(const item of sheet.children){
   if(item.classList.contains('localPlay')){
    item.onclick=()=>{
     closePicker(true)
     if(busy)return
     seats[p]=0;levels[p]=0;me=0
     start()
    }
    continue
   }
   const next=+item.dataset.profile
   item.title=(!next&&twoPlayers()?playerName(p):modelLabel(next))+(next===id?'':' · '+t('new'))
   item.onclick=()=>{
    closePicker(true)
    if(id===next||busy)return
    if(next===0&&me>=0){
     seats[me]=id
     levels[me]=levels[p]
    }
    seats[p]=next;levels[p]=defaults[next]
    me=seats.indexOf(0)
    start()
   }
  }
  for(const button of el.querySelectorAll('[data-sims]')){
   button.title=t('perMove',{n:button.dataset.sims})
   button.onclick=()=>{
    levels[p]=+button.dataset.sims
    for(const choice of button.parentElement.children)choice.setAttribute('aria-pressed',String(choice===button))
   }
  }
 }
}
function controls(){
 const done=over()
 $('humanActions').hidden=duel()
 $('duel').hidden=!duel()
 $('duel').classList.toggle('finished',done)
 $('copy').disabled=!state.moves.length
 $('undo').disabled=busy||state.moves.length<=me
 $('new').disabled=busy
 $('again').disabled=moving||busy&&!running
 $('toggle').disabled=done||(busy&&!running)
 $('toggle').querySelector('span').textContent=t(running?'pause':state.moves.length?'resume':'start')
 for(const [i,icon] of $('toggle').querySelectorAll('svg').entries())icon.toggleAttribute('hidden',running?i===0:i===1)
 $('step').disabled=running||busy||done
 for(const item of document.querySelectorAll('.pick,.profile,.localPlay'))item.disabled=moving||(busy&&!running)
 for(const el of document.querySelectorAll('.player')){
  const p=+el.dataset.side
  const n=state.board.filter(c=>c>=2&&Math.floor((c-2)/4)===p).length
  const stock=el.querySelector('.reserve')
  stock.title=t('reserve',{n:5-n})
  stock.setAttribute('aria-label',stock.title)
  stock.innerHTML='<i></i>'.repeat(5-n)+'<i class="used"></i>'.repeat(n)
 }
}
function duelMessage(){
 const {moves,winner}=state, p=moves.length%2
 const name=botNames[seats[p]]
 const draw=over()&&winner===null
 $('title').classList.toggle('ready',winner===null&&!draw)
 $('title').textContent=draw?t('draw'):winner!==null?t('wins',{name:botNames[seats[winner]]}):
   t(running?'duelOn':busy?'computing':moves.length?'duelPaused':'duel')
 const hint=$('hint')
 hint.className=draw?'':'duo'+((winner??p)===0?' herd':'')
 hint.textContent=draw?t('drawHint'):winner!==null?
   names[winner]+' · '+t('moveCount',{n:moves.length})+'.':
   t(busy?'thinking':'turnOf',{name}).replace('Au tour de É','Au tour d’É')
}
