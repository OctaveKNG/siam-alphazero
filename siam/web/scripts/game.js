let state, me=0, busy=false, src=null, dst=null
function parse(label){
 const [k,s,t,u]=label.split(' '), a=+s
 const b=k==='move'?+t:k==='push'?a+[5,1,-5,-1][+t]:a
 const d=k==='move'?+u:+t
 return {label,k,a,b,d,entry:k.startsWith('enter'),desc:words[k]+' '+coord(a)+(a!==b?' → '+coord(b):'')+(k==='exit'?'':' '+arrows[d])}
}
function option(text,fn){
 const b=document.createElement('button');withArrows(b,text);b.onclick=fn
 if(arrows.includes(text)){
  b.className='direction'
  b.setAttribute('aria-label',directionLabel(arrows.indexOf(text)))
 }
 if(text==='×')b.setAttribute('aria-label',t('cancel'))
 $('options').append(b)
 return b
}
function render(){
 const {board,moves,winner}=state, end=over()
 const humanTurn=!busy&&!end&&!seats[moves.length%2]
 const legal=humanTurn?state.legal:[]
 $('count').textContent=end?t('finish'):t('turn')+' '+String(moves.length+1).padStart(2,'0')
 controls()
 const all=legal.map(parse), selected=all.filter(m=>!m.entry&&m.a===src)
 const choices=all.filter(m=>src===null?m.entry&&m.a===dst:!m.entry&&m.a===src&&m.b===(dst??src))
 const last=moves.length?parse(moves.at(-1)):null
 $('log').replaceChildren()
 moves.slice().reverse().forEach((m,i)=>{
  const div=document.createElement('div'), n=moves.length-i
  const mine=(n-1)%2===me
  const idx=document.createElement('span'),who=document.createElement('b')
  idx.className='turnIndex';idx.textContent=String(n).padStart(2,'0')
  if(duel()||twoPlayers()){
   const p=(n-1)%2
   who.innerHTML=crest(p)
   who.title=names[p]+' · '+playerName(p)
   who.setAttribute('aria-label',who.title)
  }else{who.className=mine?'mine':'';who.textContent=mine?t('you'):t('bot')}
  const parsed=parse(m),action=document.createElement('span'),coordinates=document.createElement('span')
  action.textContent=words[parsed.k]
  withArrows(coordinates,parsed.desc.slice(action.textContent.length+1))
  div.append(idx,who,action,coordinates);$('log').append(div)
 })
 if(!moves.length)$('log').textContent=t('emptyLog')
 withArrows($('lastMove'),!duel()&&!twoPlayers()&&last&&last.k.includes('push')?((moves.length-1)%2===me?t('you'):t('bot'))+' · '+last.desc:'')
 $('board').replaceChildren()
 for(let j=0;j<25;j++){
  const i=20-5*Math.floor(j/5)+j%5,c=board[i], el=document.createElement('button')
  const own=all.some(m=>!m.entry&&m.a===i)
  const target=src===null?all.some(m=>m.entry&&m.a===i):selected.some(m=>m.b===i&&i!==src)
  el.className=[c?'occupied':'',target&&!busy?'target':'',own&&!busy?'own':'',i===src||i===dst?'selected':'',last?.b===i?'last':''].join(' ')
  el.setAttribute('aria-label',coord(i)+' '+(c===0?t('empty'):c===1?t('rock'):names[+(c>=6)]+' '+arrows[(c-2)%4]))
  el.innerHTML=c?token(c):''
  if(i<5)el.insertAdjacentHTML('beforeend','<span class="file">'+coord(i)[0]+'</span>')
  if(i%5===0)el.insertAdjacentHTML('beforeend','<span class="rank">'+coord(i)[1]+'</span>')
  el.disabled=!humanTurn
  el.onclick=()=>{
   if(!humanTurn||busy)return
   if(src!==null&&target)dst=i
   else if(own&&src!==i){src=i;dst=null}
   else{src=null;dst=all.some(m=>m.entry&&m.a===i)?i:null}
   render()
  }
  $('board').append(el)
 }
 $('options').replaceChildren()
 if(winner!==null&&!busy)option(t('replayVictory'),victory.show).id='replay'
 if(duel()){duelMessage();return}
 $('hint').className=''
 const ready=humanTurn&&src===null&&dst===null
 $('title').classList.toggle('ready',ready)
 const turn=twoPlayers()?t('localTurn',{name:names[moves.length%2]}):t('ready')
 const result=end?(twoPlayers()?victoryMessage(winner):t(winner===me?'win':'loss')):null
 $('title').textContent=end?result:(ready||busy&&twoPlayers())?turn:!humanTurn?t('waiting'):
   dst!==null?t('square',{cell:coord(dst)}):t('animal',{cell:coord(src)})
 $('hint').classList.toggle('sr',ready&&moves.length>0)
 $('hint').textContent=end?names[winner]+' · '+t('moveCount',{n:moves.length})+'.':
   !humanTurn&&!twoPlayers()?botNames[seats[1-me]]+' · '+levels[1-me]+' '+t('simulations').toLowerCase():
   t(dst!==null?'confirm':src!==null?'select':moves.length<2?'chooseEdge':'choosePiece')
 if(!humanTurn)return
 if(src!==null&&dst===null){
  for(const m of all.filter(m=>m.entry&&m.a===src))option(t('enterAction')+' '+arrows[m.d],()=>play(m.label))
 }
 for(const m of choices)option(m.k==='exit'?t('exitAction'):m.k==='rotate'?t('turnAction')+' '+arrows[m.d]:m.k==='push'?t('pushAction')+' '+arrows[m.d]:m.k==='enter-push'?t('forceAction')+' '+arrows[m.d]:arrows[m.d],()=>play(m.label))
 if(src!==null||dst!==null)option('×',()=>{src=dst=null;render()})
}
async function request(moves,bot=0,opponent=null){
 const res=await fetch('/turn',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({moves,bot,opponent})})
 if(!res.ok)throw Error('HTTP '+res.status)
 return res.json()
}
let budgets=[],pending=null
$('copy').onclick=async()=>{
 const players=seats.map((id,p)=>({name:playerName(p),iteration:id?modelFor(p).iteration:null}))
 const text=JSON.stringify({engine:'solver-v3',iteration:duel()||twoPlayers()?null:modelFor(1-me).iteration,
  human:duel()||twoPlayers()?null:me,players,simulations:budgets,moves:state.moves})
 try{
  await navigator.clipboard.writeText(text)
  const span=$('copy').querySelector('span')
  span.textContent=t('copied')
  setTimeout(()=>{span.textContent=''},2200)
 }catch(e){window.prompt(t('copyPrompt'),text)}
}
function fail(retry){
 busy=moving=running=false
 pending=null
 if(state)controls()
 $('error').hidden=false
 $('retry').onclick=retry
 $('title').textContent=t('interrupted')
 $('title').classList.remove('ready')
 $('hint').textContent=''
}
function schedule(){
 clearTimeout(timer)
 if(over()||busy||!seats[state.moves.length%2])return
 if(duel()&&!running)return
 timer=setTimeout(computer,duel()?900/pace:0)
}
async function start(){
 victory.hide()
 clearTimeout(timer)
 const ticket=++revision
 busy=true;running=moving=false
 src=dst=pending=null
 $('error').hidden=true
 if(state){controls();$('copy').disabled=true}
 try{
  const [opening,table]=await Promise.all([request([]),getRanking()])
  if(ticket!==revision)return
  roster=lineup(table,opening)
  for(const p of [0,1]){
   if(!roster[seats[p]]){seats[p]=4;levels[p]=defaults[4]}
  }
  budgets=[];state=opening;busy=false
  mountPlayers()
  render()
  displayRanking(table)
  schedule()
 }catch(e){if(ticket===revision){console.error(e);fail(start)}}
}
// A pause during search keeps the result for a single step or resume.
// Never apply a response to a different position, player or search budget.
async function update(history,sims,key){
 victory.hide()
 const ticket=++revision
 busy=true;src=dst=null
 $('error').hidden=true
 $('options').replaceChildren()
 controls()
 if(duel())duelMessage()
 else if(sims)render()
 try{
  let next
  if(sims){
   if(pending?.position!==state||pending.key!==key||pending.sims!==sims){
    pending={position:state,key,sims,result:request(history,sims,key)}
   }
   next=await pending.result
  }else next=await request(history,0,key)
  if(ticket!==revision)return
  pending=null
  moving=true
  controls()
  await animateMove(state,next)
  if(ticket!==revision)return
  moving=false
  if(next.moves.length>state.moves.length)budgets.push(sims||null)
  else budgets.length=next.moves.length
  state=next
  busy=false
  if(over())running=false
  render()
  schedule()
 }catch(e){
  if(ticket===revision){console.error(e);fail(()=>update(history,sims,key))}
  return
 }
 // A rendering problem after a win must never retry the completed move.
 if(state.winner!==null)victory.show()
}
function computer(){
 if(busy||over())return
 const p=state.moves.length%2
 if(!seats[p])return
 update(state.moves,levels[p],modelFor(p).key)
}
function play(label){
 if(busy||over()||seats[state.moves.length%2])return
 update([...state.moves,label],0,twoPlayers()?null:modelFor(1-me).key)
}
function pause(){
 if(!running)return
 running=false
 clearTimeout(timer)
 if(!moving&&busy){revision++;busy=false}
 controls();duelMessage()
}
$('toggle').onclick=()=>{
 if(running){pause();return}
 if(busy||over())return
 running=true;computer()
}
$('step').onclick=()=>{if(!running)computer()}
$('new').onclick=$('again').onclick=start
$('undo').onclick=()=>{
 clearTimeout(timer)
 const count=!twoPlayers()&&state.moves.length%2===me?2:1
 update(state.moves.slice(0,-count),0,twoPlayers()?null:modelFor(1-me).key)
}
for(const button of document.querySelectorAll('[data-speed]')){
 button.onclick=()=>{
  pace=+button.dataset.speed
  for(const b of button.parentElement.children)b.setAttribute('aria-pressed',String(b===button))
  if(running&&!busy)schedule()
 }
}
initLanguage()
start()
