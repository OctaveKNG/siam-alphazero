// Trace the actual train of contiguous pieces, including displaced animals
// that face sideways. A reserve pusher begins one square outside the grid.
function trajectory(prev,m){
 const dx=[0,1,0,-1][m.d],dy=[1,0,-1,0][m.d]
 const square=n=>[n%5,Math.floor(n/5)]
 const inside=([x,y])=>x>=0&&x<5&&y>=0&&y<5
 const a=square(m.a),slide=[]
 const back=([x,y])=>[x-dx,y-dy]
 const add=(code,from,to,origin=null,spin=0)=>slide.push({code,from,to,origin,spin,out:!inside(to)})
 if(m.k==='push'||m.k==='enter-push'){
  if(m.entry)add(2+4*(prev.moves.length%2)+m.d,back(a),a)
  let pos=a
  while(inside(pos)){
   const i=pos[1]*5+pos[0]
   if(!prev.board[i])break
   const dest=[pos[0]+dx,pos[1]+dy]
   add(prev.board[i],pos,dest,i)
   pos=dest
  }
 }else if(m.k==='enter'||m.k==='exit'){
  const [x,y]=a,edge=[x===0?-1:x===4?5:x,y===0?-1:y===4?5:y]
  if(m.entry)add(2+4*(prev.moves.length%2)+m.d,edge,a)
  else add(prev.board[m.a],a,edge,m.a)
 }else{
  const c=prev.board[m.a],spin=((m.d-(c-2)%4+5)%4-1)*90
  add(c,a,square(m.b),m.a,spin)
 }
 return slide
}
async function animateMove(prev,next){
 if(!prev||next.moves.length!==prev.moves.length+1)return
 const m=parse(next.moves.at(-1)),pieces=trajectory(prev,m)
 // Older pinned servers return the pre-move diagram for terminal actions.
 if(next.winner!==null){
  next.board=prev.board.slice()
  for(const z of pieces)if(z.origin!==null)next.board[z.origin]=0
  for(const z of pieces)if(!z.out)next.board[z.to[1]*5+z.to[0]]=z.code
 }
 if(matchMedia('(prefers-reduced-motion: reduce)').matches||!Element.prototype.animate)return
 const push=m.k.includes('push'),frame=$('frame'),board=$('board')
 const fx=document.createElement('div')
 fx.className='motion';fx.setAttribute('aria-hidden','true')
 const cells=[...board.querySelectorAll('button')]
 const square=i=>cells[20-5*Math.floor(i/5)+i%5]
 const bounds=frame.getBoundingClientRect(),base=square(0).getBoundingClientRect()
 const w=base.width,h=base.height,px=square(1).getBoundingClientRect().left-base.left
 const py=base.top-square(5).getBoundingClientRect().top
 const point=([x,y])=>[base.left-bounds.left-frame.clientLeft+x*px,base.top-bounds.top-frame.clientTop-y*py]
 const layer=(kind,x,y,width=w,height=h)=>{
  const el=document.createElement('div');el.className=kind
  Object.assign(el.style,{left:x+'px',top:y+'px',width:width+'px',height:height+'px'})
  fx.append(el);return el
 }
 const tasks=[],hidden=[]
 function run(el,frames,duration,delay=0,easing='linear'){
  const anim=el.animate(frames,{duration,delay,easing,fill:'both'})
  tasks.push(anim.finished.catch(()=>{}))
 }
 const speed=duel()?pace:1, duration=(push?520:285)/speed
 board.classList.add('animating');frame.append(fx)
 try{
  if(push)for(const z of pieces){
   if(!z.out)run(layer('path',...point(z.to)),[{opacity:0},{opacity:1,offset:.46},{opacity:0}],duration)
  }
  pieces.forEach((z,i)=>{
   const [x,y]=point(z.from),[tx,ty]=point(z.to),dx=tx-x,dy=ty-y
   const el=layer('piece',x,y)
   el.innerHTML=token(z.code)
   if(z.origin!==null){
    const original=square(z.origin).querySelector('svg')
    if(original){original.style.visibility='hidden';hidden.push(original)}
   }
   const transform=(f,scale=1,angle=0)=>'translate3d('+(dx*f)+'px,'+(dy*f)+'px,0) rotate('+angle+'deg) scale('+scale+')'
   const incoming=z.origin===null
   const from={transform:transform(incoming ? .24:0,incoming ? .65:1),opacity:incoming?0:1}
   const wind={transform:transform(incoming ? .09:(i===0?-.07:0),i===0?1.045:1),opacity:1,offset:.19,easing:'ease-in'}
   const contact={transform:transform(.44),opacity:1,offset:.52,easing:'cubic-bezier(.15,.38,.42,1)'}
   const landing={transform:transform(1.025,.98,z.spin),opacity:1,offset:.84}
   const end={transform:transform(1,1,z.spin),opacity:1}
   if(z.out){
    const rock=z.code===1
    run(el,[from,wind,contact,
     {transform:transform(.8,.44,rock?32:0),opacity:.4,offset:.84},
     {transform:transform(.9,.15,rock?58:0),opacity:0}],duration,i*10/speed)
    if(rock){
     const cx=x+w/2+dx*.52,cy=y+h/2+dy*.52,impact=duration*contact.offset+i*10/speed
     for(let k=0;k<15;k++){
      const a=2*Math.PI*k/15,r=w*(.2+.22*(k%4)/3),sz=w*(.034+.016*(k%3))
      const dot=layer('dust',cx,cy,sz,sz*.8)
      if(k%2)dot.style.background='#c4bcb0'
      run(dot,[{opacity:0,transform:'scale(.25)'},{opacity:1,offset:.17},
       {opacity:0,transform:'translate('+Math.cos(a)*r+'px,'+(Math.sin(a)*r+9)+'px) scale(.5)'}],350/speed,impact+k*4/speed,'ease-out')
     }
    }
   }else if(push){
    run(el,[from,wind,contact,landing,end],duration,i*10/speed)
   }else{
    run(el,[from,{transform:transform(.54,1.08,z.spin*.55),opacity:1,offset:.5},end],duration,0,'ease-in-out')
   }
  })
  await Promise.all(tasks)
 }finally{
  fx.remove();board.classList.remove('animating')
  for(const el of hidden)el.style.visibility=''
 }
}
