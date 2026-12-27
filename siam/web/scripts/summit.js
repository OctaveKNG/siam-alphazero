// The last mover can give the opponent the win. Walk back from the exit
// through the final row/column and find the nearest animal facing the push.
function winningLine(result){
 const {a,d}=parse(result.moves.at(-1))
 const row=a-a%5
 let i=[20+a%5,row+4,a%5,row][d]
 const path=[]
 for(let n=0;n<5;n++,i-=[5,1,-5,-1][d]){
  const code=result.board[i]
  if(!code)break
  path.push(i)
  if(code>=2&&(code-2)%4===d){
   if(Number(code>=6)!==result.winner)return null
   return {square:i,path,d}
  }
 }
 return null
}

function victoryMessage(winner){
 if(twoPlayers())return t('sideWins',{name:names[winner]})
 return seats[winner]?t('wins',{name:botNames[seats[winner]]}):t('win')
}

// Draw in the prototype's 224-unit coordinate system. The real board
// supplies the 12-unit black rim, so only the 200-unit interior is painted.
function createSummit(){
 let c
 const {sin,cos}=Math
 const black='#151416',gold='#ffb12b',cream='#fff4d8'
 const phase=(v,a,b)=>Math.max(0,Math.min(1,(v-a)/(b-a)))
 const out=v=>1-(1-v)**3
 function fade(v,a,b){
  const p=phase(v,a,b)
  return p*p*(3-2*p)
 }
 function rand(i){
  const n=sin(i*342.73+9)*72941.12
  return n-Math.floor(n)
 }
 function keys(t,points){
  for(let i=1;i<points.length;i++){
   const [a,v]=points[i-1],[b,w]=points[i]
   if(t<=b)return v+(w-v)*phase(t,a,b)
  }
  return points.at(-1)[1]
 }
 function rect(x,y,w,h,fill){
  c.fillStyle=fill
  c.fillRect(x,y,w,h)
 }
 function poly(points,fill){
  c.beginPath()
  c.moveTo(...points[0])
  for(let i=1;i<points.length;i++)c.lineTo(...points[i])
  c.closePath()
  c.fillStyle=fill
  c.fill()
 }
 function local(x,y,s,a,fn){
  c.save();c.translate(x,y);c.rotate(a);c.scale(s,s);fn();c.restore()
 }
 function opacity(v,fn){
  if(v<=0)return
  c.save();c.globalAlpha*=v;fn();c.restore()
 }
 function star(x,y,r,fill){
  if(r<.1)return
  const k=Math.max(.55,r/4)
  rect(x-k/2,y-r,k,r*2,fill)
  rect(x-r,y-k/2,2*r,k,fill)
  rect(x-1.5*k,y-1.5*k,3*k,3*k,fill)
  rect(x-k/2,y-k/2,k,k,'#fffada')
 }
 function ridge(coords,ink){
  for(let i=1;i<coords.length;i++){
    const [ax,ay]=coords[i-1],[bx,by]=coords[i]
    for(let x=ax;x<bx;x+=2){
     const j=Math.round((ay+(by-ay)*(x-ax)/(bx-ax))/2)*2
     rect(x,j,2,225-j,ink)
    }
  }
 }
 function peak(x,y,w,h,tone){
  const [shade,rock,light,sun]=tone
  const outline=[[0,.99],[.05,.95],[.10,.81],[.22,.78],[.28,.6],[.34,.57],[.4,.31],[.46,.27],[.5,0],[.57,.14],[.60,.14],[.69,.45],[.75,.48],[.83,.72],[.87,.74],[1,.99]]
  const at=o=>o.map(([a,b])=>[Math.round(x+w*(a-.5)),Math.round(y+h*b)])
  poly(at(outline),shade)
  poly(at([[.5,0],[.57,.14],[.60,.14],[.69,.45],[.75,.48],[.83,.72],[.87,.74],[1,1],[.58,.99],[.58,.74],[.52,.56],[.56,.54],[.54,.31],[.51,.3]]),rock)
  poly(at([[.5,.04],[.48,.3],[.44,.36],[.43,.57],[.35,.67],[.4,.31],[.46,.27]]),light)
  poly(at([[.5,0],[.57,.14],[.6,.14],[.66,.35],[.6,.28],[.58,.25],[.56,.27],[.55,.18],[.52,.13],[.52,.22],[.5,.27],[.47,.38],[.485,.17]]),sun)
  poly(at([[.68,.46],[.75,.48],[.79,.61],[.71,.56],[.67,.61]]),light)
  poly(at([[.28,.6],[.34,.57],[.31,.68],[.24,.75]]),rock)
 }
 function plane(draw,width=224,height=224){
  const ctx=c,buf=document.createElement('canvas')
  buf.width=width;buf.height=height;c=buf.getContext('2d');c.imageSmoothingEnabled=false
  draw();c=ctx;return buf
 }
 const sky=plane(()=>{
  let colors=['#fa5927','#ff6726','#ff7928','#ff8a2c','#ff9d35','#ffb03d','#ffbf4a','#ffcd57','#ffdd75','#ffe893','#fff1ac']
  colors.forEach((v,i)=>rect(0,i*12,224,i===10?105:12,v))
 })
 const sunset=plane(()=>{
  for(let y=-55;y<55;y+=2){
   const x=2*Math.round(Math.sqrt(55*55-(y+1)**2)/2)
   rect(112-x,97+y,2*x,2,'#fff6ca')
  }
  for(let y=107;y<149;y+=8)rect(54,y,116,1+(y-107)/8,'#ffde72')
 })
 const far=plane(()=>{
  ridge([[0,109],[24,96],[34,105],[48,91],[74,115],[86,111],[110,130],[123,125],[145,117],[160,101],[174,108],[198,82],[224,105]],'#ffac44')
  ridge([[0,102],[14,110],[20,108],[34,117],[40,117],[70,92],[100,130],[122,124],[144,110],[166,120],[190,104],[206,110],[224,98]],'#f6772c')
 })
 const hills=plane(()=>{
  ridge([[0,109],[90,163],[118,156],[158,132],[200,122],[224,114]],'#cb3c23')
  for(const [x,y,w,h] of [[-5,98,110,62],[37,110,118,69],[186,103,116,70],[227,92,80,74]])peak(x,y,w,h,['#a62926','#da4221','#f86c24','#ffa239'])
  ridge([[0,119],[20,137],[36,130],[75,167],[117,196],[142,158],[182,132],[197,138],[218,127],[224,119]],'#711a26')
 })
 const mountain=plane(()=>{
  const rock=['#2a2029','#53414a','#83605e','#efa563']
  peak(61,131,116,82,['#261e28','#3a2a35','#6d444b','#be5638'])
  peak(169,137,123,73,['#261e28','#412d35','#8b4b42','#d76038'])
  peak(110,100,173,104,rock)
  ridge([[0,153],[22,166],[35,158],[52,168],[68,149],[79,143],[85,157],[97,139],[110,137],[115,153],[130,153],[143,143],[154,146],[171,171],[185,165],[192,167],[218,151],[224,148]],'#18141b')
  poly([[85,135],[90,115],[96,108],[96,104],[116,102],[126,119],[133,133],[123,134],[105,153]],'#2a2029')
  poly([[103,105],[121,107],[126,119],[132,131],[121,121],[118,122],[117,115],[111,116],[111,110],[106,112]],'#896962')
  poly([[88,126],[90,115],[96,108],[108,103],[104,110],[99,111],[96,117],[94,117],[90,126]],'#ce7052')
  rect(96,102,23,4,'#35262c');rect(97,100,19,3,cream);rect(94,105,10,3,'#ff9b35')
  rect(112,104,7,3,'#ffbf68');rect(116,107,5,3,'#f59640')
  // Split the face of the peak into crags with warm edges facing the sun.
  poly([[107,107],[113,108],[109,115],[110,119],[101,126],[99,137],[95,141],[96,132],[91,135],[95,127],[100,124],[103,116]],'#4e3b46')
  poly([[96,118],[104,109],[102,117],[98,120],[96,124],[90,127]],'#876064')
  poly([[117,110],[126,119],[130,123],[138,144],[128,142],[123,134],[120,134],[114,119],[120,123]],'#745563')
  poly([[120,111],[127,116],[132,128],[136,132],[139,140],[133,133],[129,131],[125,121],[121,120]],'#f19c50')
  poly([[86,134],[94,127],[91,138],[84,138],[74,153],[79,139]],'#352839')
  poly([[95,143],[98,137],[102,135],[111,120],[106,139],[101,141],[98,148]],'#463544')
  poly([[110,138],[114,133],[112,129],[116,121],[120,132],[120,138],[126,149],[116,148]],'#57404e')
  poly([[123,120],[124,125],[129,130],[124,130],[121,123]],'#c18971')
  rect(92,117,3,2,'#ffb869');rect(96,114,4,2,'#ffcb78');rect(95,124,3,2,'#b77754')
  for(const [x,y] of [[22,169],[45,180],[58,177],[77,164],[128,157],[173,171],[201,158],[63,158]]){
   rect(x,y,5,2,'#4c3239');rect(x+4,y-2,3,2,'#6d4140')
  }
 })

 // Rasterize the same vector paths as the board and picker once per celebration.
 // A human vs. bot game uses the controller or the bot portrait as flag bearer.
 function picture(id){
  const group=$(id)
  const w=Number(group.dataset.width),h=Number(group.dataset.height)
  return plane(()=>{
   c.scale(4,4)
   for(const path of group.children){
    c.fillStyle=path.getAttribute('fill')
    c.fill(new Path2D(path.getAttribute('d')))
   }
  },w*4,h*4)
 }
 function stamp(img,x,y,w){
  const h=w*img.height/img.width
  c.drawImage(img,x-w/2,y-h/2,w,h)
 }

 const crown=plane(()=>{
  const rows=[
   '..........kkk..........',
   '.........kwwyk.........',
   '.........kyyok.........',
   '.kk.......kyk.......kk.',
   'kwwk.....kywyk.....kwwk',
   'kwyyk...kywwyyk...kyyyk',
   '.kwyyk.kyyyryyyk.kyyok.',
   '.kyyyykyyyrrryyykyyyok.',
   '..kyoyyyyyyryyyyyoyok..',
   '..kyoooyyyyooyyoooyok..',
   '..koyyyyyyyyyyyyyyyok..',
   '..kkkkkkkkkkkkkkkkkkk..',
   '..kwyyryyyyryyyyryyok..',
   '..koooooooooooooooook..',
   '..kkkkkkkkkkkkkkkkkkk..'
  ]
  const inks={k:black,w:'#fff9c1',y:'#ffce30',o:'#ef7818',r:'#dd2220'}
  rows.forEach((row,y)=>[...row].forEach((ch,x)=>{
   if(ch!=='.')rect(x,y,1,1,inks[ch])
  }))
 },23,15)

 const flags=[0,1].map(side=>plane(()=>{
  rect(0,0,80,56,black)
  rect(3,3,74,50,side?'#413f47':'#e22026')
  rect(3,3,74,2,side?'#a1a1aa':'#ff7745')
  rect(3,51,74,2,side?'#262429':'#94121c')
  for(const x of [6,72])rect(x,5,2,46,side?'#d8cbb1':'#ffb937')
 },80,56))

 const wave=(x,u)=>(.6+3*x/80)*sin(x*.084-u*5.3)
 function drawFlag(scene,u){
  // The hand and pole rise with the near ridge. Unfurl before the animal lands.
  const lift=out(phase(u,.42,1.04))
  const y=95*(1-lift)-2*sin(phase(u,.91,1.18)*Math.PI)
  local(0,y,1,0,()=>{
   rect(100,22,6,80,black);rect(102,22,2,78,'#f8ae39')
   rect(99,20,8,7,black);rect(101,21,4,4,gold)
   const open=fade(u,.62,1.31)
   if(open>0)for(let i=0;i<80;i++){
    const x=105+i*open,top=27+wave(i,u)+i*.24*(1-open)
    c.drawImage(flags[scene.side],i,0,1,56,x,top,open+.2,56)
    const shade=.14*Math.max(0,-sin(i*.084-u*5.3+.8))
    rect(x,top+3,open+.2,50,'rgba(20,8,10,'+shade+')')
   }
   if(!scene.bearer)return
   // A mitten wraps around the shaft. Its thumb crosses the pole on the left.
   const float=.64*sin(4*u)
   // Anchor the feet to the rock, including for the wider controller portrait.
   rect(69,99,23,2,'#92633b')
   for(const foot of [71,82]){
    rect(foot,88,8,11,black);rect(foot-1,96,10,4,black)
    rect(foot+2,95,4,2,'#65525a')
   }
   rect(66,84,9,10,black);rect(64,89,10,8,black)
   rect(66,90,6,5,cream);rect(66,94,5,1,'#d7ad81')
   rect(72,81,18,14,black);rect(74,83,14,9,scene.side?'#82777c':'#d02923')
   rect(87,82,16,8,black);rect(89,84,12,3,'#937464')
   const w=Math.min(37,34*scene.bearer.width/scene.bearer.height)
   stamp(scene.bearer,78,78+float,w)
   rect(97,79,11,13,black);rect(94,82,6,8,black)
   rect(99,81,7,9,cream);rect(96,84,6,4,cream)
   rect(102,83,4,1,'#a7846e');rect(102,86,4,1,'#a7846e')
   rect(99,88,7,2,'#d7ad81')
  })
 }

 const px=s=>32+40*(s%5),py=s=>192-40*Math.floor(s/5)
 function highlight(scene,t){
  const {path,square,d}=scene
  const x=px(square),y=py(square)
  const glow=fade(t,0,.32)
  opacity(glow,()=>{
   rect(12,12,200,200,'#ffffff8c')
   rect(x-20,y-20,40,40,'#ffecb6')
   // Trace the actual exit, including rocks and sideways animals in the line.
   const dx=[0,1,0,-1][d],dy=[-1,0,1,0][d]
   const distance=40*path.length-20
   for(let n=4;n<distance-12;n+=6){
    const f=phase(t,.025,.42)-n/distance
    if(f<0)continue
    rect(x+(distance-n)*dx-1.6,y+(distance-n)*dy-1.6,3.2,3.2,'#db2825')
   }
   const r=19
   for(const xx of [-1,1])for(const yy of [-1,1]){
    const ax=x+xx*r,ay=y+yy*r
    rect(ax,ay,-xx*9,-yy*2,'#dc2324')
    rect(ax,ay,-xx*2,-yy*9,'#dc2324')
   }
  })
 }
 function celebrate(x,y,t){
  const k=t-.69
  if(k<=0||k>1.5)return
  for(let n=0;n<33;n++){
   const time=k-.12*rand(n)
   if(time<0)continue
   const side=n%2?-1:1,dx=side*(21+rand(n+30)*79),dy=74+rand(n+43)*72
   const speed=1-Math.exp(-time*2.7)
   const cx=x+dx*speed,cy=y-10-dy*time+128*time*time
   const s=1-fade(time,.55,1.28)
   if(s>0)local(cx,cy,s,n+time*side*6,()=>rect(-1.4,-1,2.8,1.6,[gold,'#f93727',cream,black][n%4]))
  }
  for(let n=0;n<10;n++){
   const angle=n*Math.PI/5
   const r=18+26*out(phase(k,0,.64))
   star(x+r*cos(angle),y-13+r*sin(angle),4.6*sin(Math.PI*phase(k,0,.74)),gold)
  }
 }

 // Keep the animal and its crown on one continuous path. Ease its endpoints
 // into the board pose and the moving cloth, even on an edge or corner.
 function flight(scene,t){
  const pick=fade(t,.12,.6),fly=fade(t,1.52,3.04),arc=sin(Math.PI*fly)
  const turn=(scene.d===3?-1:scene.d)*Math.PI/2
  const startX=px(scene.square),startY=py(scene.square)
  const x=startX+(145-startX)*fly+arc*(startX>145?-12:12)
  // Leave room for the crown on the top rank without leaving the cell.
  const y0=startY+Math.max(0,37-startY)*pick
  const height=Math.min(44,Math.max(0,y0-50)*.5)
  const y=(1-fly)*y0+fly*(62+wave(40,t-1.52))-height*arc+
   2.3*sin(phase(t,1.27,1.59)*Math.PI)
  const crownedScale=startY<40 ? .81 : 1.10
  const scale=1+(crownedScale-1)*pick+.19*arc+(1.01-crownedScale)*fly+.07*sin(phase(t,2.94,3.25)*Math.PI)
  return {x,y,scale,turn:turn*(1-pick)+.095*arc*Math.sign(145-startX)}
 }
 function drawAnimal(scene,t){
  const {x,y,scale,turn}=flight(scene,t)
  const u=t-1.52
  if(t>1.55&&t<3.51){
   for(let i=1;i<=12;i++){
    const q=flight(scene,t-i*.035)
    const r=(1-i/13)*3.2*fade(t,1.55,1.92)*(1-fade(t,2.85,3.42))
    star(q.x+4*sin(i*3),q.y+5*cos(i*4),r,i%2?gold:cream)
   }
  }
  const drop=phase(t,.34,.72)
  const bounce=sin(phase(t,.72,.95)*Math.PI)*3.3+sin(phase(t,.95,1.11)*Math.PI)*.9
  const dy=-20-16*(1-drop*drop)-bounce
  const settle=fade(t,2.84,3.05)
  local(x,y,scale,turn,()=>{
   opacity(1-fade(t,.08,.28),()=>{
    const ink=scene.side?black:'#d92528'
    rect(-5.4,-15.6,10.8,1.32,ink);rect(-4.1,-16.89,8.2,1.35,ink);rect(-2,-18.1,4,1.32,ink)
   })
   const cy=1.25*(1-fade(t,.09,.38))
   c.save()
   if(settle>0){
    c.shadowColor=cream
    for(const [a,b] of [[-1,0],[1,0],[0,-1],[0,1]]){
     c.shadowOffsetX=4*a*settle;c.shadowOffsetY=4*b*settle
     stamp(scene.animal,0,cy,29.3)
    }
   }else stamp(scene.animal,0,cy,29.3)
   c.restore()
   const crownScale=out(phase(t,.34,.56))
   if(crownScale>0){
    local(0,dy,crownScale,.12*(drop-1)+.022*settle*sin(u*5.3),()=>stamp(crown,0,0,24))
    star(7,dy-5,4.2*Math.max(0,cos((t-1.02)*4))**6,'#fff9ce')
   }
  })
 }
 // Wrap beyond the edges so clouds and the whole flock can drift past indefinitely.
 const skyX=x=>((x+40)%304+304)%304-40
 function cloud(x,y,s){
  local(skyX(x),y,s,0,()=>{
   rect(-26,0,52,2,cream);rect(-20,-2,32,2,cream);rect(-8,-5,13,3,cream)
   rect(-1,-7,4,2,cream);rect(28,0,5,2,cream);rect(-17,5,9,1,cream)
  })
 }

 function background(scene,u,message){
  if(u<=0)return
  c.save();c.beginPath()
  const rise=phase(u,0,.92)
  for(let i=0;i<20;i++){
    const column=12+i*10
    const h=200*fade(rise,.14*rand(i)+.08*Math.abs(i-9.5)/9.5,.79+.2*rand(i))
    c.rect(column,212-h,10.06,h)
  }
  c.clip()
  c.drawImage(sky,0,0)
  c.drawImage(sunset,0,(46*(1-out(phase(u,.34,1.55)))))
  cloud(12+u*3,63,.95);cloud(52+u*2,76,.6);cloud(200-u*4,40,.75)
  cloud(179-u*2,84,1.3);cloud(72+u*4,35,.49)
  c.drawImage(far,0,(25*(1-out(phase(u,.21,.78)))))
  c.drawImage(hills,0,(54*(1-out(phase(u,.27,.87)))))
  const flock=skyX(8+u*13)
  for(let i=0;i<3;i++){
   const bx=flock+i*11,by=46+sin(i+u*2)*4+i*4
   const wing=sin(9*u+i)>0?-2:1
   rect(bx,by,2,2,black)
   rect(bx-3,by+wing,3,1.6,black);rect(bx+2,by+wing,3,1.6,black)
  }
  const h=103*(1-out(phase(u,.27,.93)))
  c.drawImage(mountain,0,h)
  if(scene.bearer){
   // A ledge for the winning player's portrait.
   local(0,h,1,0,()=>{
    poly([[41,162],[52,137],[61,117],[67,105],[78,101],[98,101],[100,119],[95,145],[101,152],[94,170],[68,167]],'#302533')
    poly([[54,138],[66,104],[80,102],[72,110],[70,121],[64,123]],'#99635b')
    poly([[74,132],[80,109],[90,106],[81,121],[82,124]],'#5a424c')
    poly([[64,142],[76,114],[85,106],[81,121],[68,144]],'#53414a')
    poly([[48,150],[53,137],[61,121],[56,136],[60,141]],'#83605e')
    poly([[58,162],[67,142],[72,137],[66,151],[74,148],[81,136],[89,133],[83,145],[99,151],[103,172],[56,174]],'#18141b')
    poly([[81,111],[86,107],[93,105],[87,113],[77,131]],'#8b6459')
    poly([[69,105],[76,105],[66,115],[58,132],[63,115]],'#ffac54')
    rect(65,102,35,3,'#e58d47')
    rect(68,100,34,2,cream)
   })
  }
  c.save();c.beginPath();c.rect(12,12,200,89+h);c.clip()
  drawFlag(scene,u)
  c.restore()
  for(const [x,y,k] of [[48,85,0],[171,96,1],[85,51,2],[190,48,3],[47,117,4],[131,92,5]]){
     star(x,y,fade(u,1.1,1.43)*Math.max(0,cos(u*5+k*1.6))*4.3,cream)
  }
  opacity(fade(u,1.37,1.75),()=>{
    const p=1-out(phase(u,1.36,1.78))
    const ty=182+22*p
    c.font='26px "Jersey 15",monospace'
    const width=c.measureText(message).width
    if(width>164)c.font=(26*164/width)+'px "Jersey 15",monospace'
    const offset=c.measureText(message).width/2+9
    c.textAlign='center';c.textBaseline='middle'
    c.fillStyle='#d72924';c.fillText(message,112,ty+1)
    c.fillStyle='#fff6da';c.fillText(message,112,ty-1)
    star(112-offset,ty-2,4.7,gold);star(112+offset,ty-2,4.7,gold)
  })
  c.restore()
 }
 function prepare(result){
  const line=winningLine(result)
  if(!line)return null
  const side=result.winner,emblem=side?'rhino':'elephant'
  const holder=twoPlayers()?null:'portrait'+seats[side]
  return {...line,side,emblem,holder,animal:picture(emblem),bearer:holder?picture(holder):null}
 }
 function paint(ctx,scene,seconds,message){
  c=ctx
  c.clearRect(12,12,200,200)
  if(seconds<2.5)highlight(scene,seconds)
  background(scene,seconds-1.52,message)
  celebrate(px(scene.square),py(scene.square),seconds)
  drawAnimal(scene,seconds)
 }
 return {prepare,paint}
}

// A celebration is disposable. It never waits on or changes the game state.
const victory=(()=>{
 const layer=$('victory')
 let landscape,frame,timer,refresh
 function hide(){
  if(layer.hidden)return
  cancelAnimationFrame(frame)
  clearTimeout(timer)
  $('board').classList.remove('celebrating')
  $('board').querySelector('.crowned')?.classList.remove('crowned')
  layer.hidden=true
  $('replay').textContent=t('replayVictory')
  refresh=null
 }
 function show(){
  hide()
  if(busy||state?.winner==null)return
  const ctx=layer.querySelector('canvas').getContext('2d')
  if(!ctx)return
  landscape??=createSummit()
  const scene=landscape.prepare(state)
  if(!scene)return
  layer.dataset.emblem=scene.emblem
  layer.dataset.holder=scene.holder||''
  layer.dataset.square=coord(scene.square)
  layer.hidden=false
  ctx.setTransform(3,0,0,3,-36,-36)
  ctx.imageSmoothingEnabled=false
  let seconds=0,message
  function draw(){landscape.paint(ctx,scene,seconds,message)}
  refresh=()=>{
   $('board').classList.add('celebrating')
   const n=scene.square
   $('board').children[20-5*Math.floor(n/5)+n%5].classList.add('crowned')
   $('replay').textContent=t('showBoard')
   message=victoryMessage(scene.side)
   layer.setAttribute('aria-label',message+' · '+t('showBoard'))
   draw()
  }
  refresh()
  if(matchMedia('(prefers-reduced-motion: reduce)').matches){
   seconds=1.15;draw()
   timer=setTimeout(()=>{seconds=4.2;draw()},1700)
   return
  }
  const start=performance.now()
  function tick(now){
   seconds=(now-start)/1000
   draw()
   frame=requestAnimationFrame(tick)
  }
  frame=requestAnimationFrame(tick)
 }
 // Consume the first input before it can also start a new game or undo a move.
 function dismiss(e){
  if(layer.hidden||document.querySelector('dialog[open]'))return
  e.preventDefault()
  e.stopPropagation()
  if(!e.repeat&&!e.isComposing)hide()
 }
 document.addEventListener('keydown',dismiss,true)
 document.addEventListener('click',dismiss,true)
 return {show,hide,refresh:()=>refresh?.()}
})()
