// Small, mirrored pixel drawings. Keep only the left half and centre column.
// All copies use the same SVG paths, including the pieces in motion.
const palette={
 k:'#0b0a0a',o:'#651b21',e:'#be232e',r:'#f14340',h:'#ff7a66',
 w:'#fff8e6',t:'#d5d1c9',g:'#999893',s:'#545455',b:'#373639'
}
function sprite(id,art,mirror=true,inks=palette){
 const paths={}
 const rows=art.trim().split('\n')
 rows.forEach((half,y)=>{
  const line=mirror?half+[...half].reverse().slice(1).join(''):half
  for(let x=0;x<line.length;){
   const code=line[x]
   let end=x+1
   while(line[end]===code)end++
   if(code!=='.')paths[code]=(paths[code]||'')+'M'+x+' '+y+'h'+(end-x)+'v1H'+x+'Z'
   x=end
  }
 })
 const colors=Object.entries(paths).map(([code,d])=>'<path fill="'+inks[code]+'" d="'+d+'"/>')
 const width=mirror?rows[0].length*2-1:rows[0].length
 return '<g id="'+id+'" data-width="'+width+'" data-height="'+rows.length+'" shape-rendering="crispEdges">'+colors.join('')+'</g>'
}
$('sprites').innerHTML=sprite('elephant',`
.........kkk
..kkk..kkhrr
.khhhrkhrree
khrrehrreeee
krererrrreee
kreoerreerro
kreoeeokkero
kreoekkwweer
.koeokookkor
.koookerrkor
..kokoreekor
.k.kkooookoo
kwk.kwkookor
kwkktwkookor
.ktwwtkorkoo
..kttk.kreko
...kk..kokor
........kkor
.........koo
.........kor
..........kk
`)+sprite('rhino',`
...........k
.kk.......kw
.kwkk..kkkww
.ktswkkwggkw
..ksstgggskw
...ksggssskw
..ktwwggskwt
..kggttsskwt
..ksgkkebkwt
...kskrekkwt
...kggkkbgwt
....ksggkkwt
....kbkggkwt
....kggskkgg
....kttggskk
....kgtkksgg
.....ksskkss
.....kbgssgg
......ksbbbs
.......kggss
........kkkk
`)+sprite('basalt',`
........kkkkk......
.......ktwwttk.....
......ktggtttsk....
.....ktgggsggsk....
....kktggssggssk...
...ktggsssbggsbsk..
..ktgggsbkbgggssk..
..kggssbkbbggssbk..
.ktgsbkkkbgsssbsbkk
.kgsbkkkkgsssbbbsgk
kgsskkksgsssbbbgssk
kssbbbkgsssbbbssbkk
.kkbbkkkkkkkkkkkk..
...kk..............
`,false)
function crest(p){
 return '<svg viewBox="0 0 23 21" aria-hidden="true"><use href="#'+(p?'rhino':'elephant')+'"/></svg>'
}
function token(c){
 if(c===1)return '<svg class="stone" viewBox="0 0 19 14" aria-hidden="true"><use href="#basalt"/></svg>'
 const camp=+(c>=6)
 return '<svg class="animal '+(camp?'silver':'red')+'" viewBox="0 0 27 27" aria-hidden="true">'+
  '<g transform="rotate('+((c-2)%4*90)+' 13.5 13.5)">'+
  '<path fill="currentColor" shape-rendering="crispEdges" d="M12 0h3v1h2v1h1v1H9V2h1V1h2Z"/>'+
  '<use href="#'+(camp?'rhino':'elephant')+'" x="2" y="4"/></g></svg>'
}
const chevron='<svg class="down" viewBox="0 0 11 6"><path fill="currentColor" d="M0 0h3v1h1v1h1v1h1V2h1V1h1V0h3v2h-1v1H9v1H8v1H7v1H4V5H3V4H2V3H1V2H0z"/></svg>'
const check='<svg class="tick" viewBox="0 0 10 8"><path fill="currentColor" d="M0 3h2v1h1v1h1V4h1V3h1V2h1V1h1V0h2v3H9v1H8v1H7v1H6v1H5v1H3V7H2V6H1V5H0Z"/></svg>'

// Use the same pixel grid for the portraits and the pieces.
function portrait(id,art,colors,mirror=false){
 const rows=art.trim().split('/')
 const width=mirror?rows[0].length*2-1:rows[0].length
 $('sprites').insertAdjacentHTML('beforeend',sprite('portrait'+id,rows.join('\n'),mirror,colors))
 return '<span class="avatar av'+id+'"><svg viewBox="0 0 '+width+' '+rows.length+'" aria-hidden="true"><use href="#portrait'+id+'"/></svg></span>'
}
const shade={k:'#161315',w:'#fff9e6',s:'#b88f81',g:'#888083',d:'#4b4546',o:'#f99316',y:'#ffdc4c',r:'#da2425'}
const avatars=[
 portrait(0,'...kkkkk.......kkkkk.../..kgggggkkkkkkkgggggk../.kwwwwwwwwwwwwwwwwwwwk./.kwgwwkwwwwwwwwwwrrwwk./.kwwwwkwwwwwwwwwwrrwwk./.kwwkkkkkwwwwwwwwwwwwk./kwwwwwkwwwgggwwrrwwwwwk/kwwwwwkwwwwwwwwrrwwwwwk/kwwwwwwgggggggggwwwwwwk/kwgggggkkkkkkkkkgggggwk/kggggkk.........kkggggk/.kkkk.............kkkk.',{...shade,g:'#a79d9a'}),
 portrait(1,'.........../.......kkkk/......khhhh/..kkkkhpppp/.khppkppppp/khppppppppp/khpspppkppp/khpssppkkpp/kppsppppppp/kppspppkkpp/kppssppkkpp/.kppspppppp/.kpppshhppp/..kppskwksr/...kkkwwwkp/......kwksr/.......kkkp/.........kp/.........kk',{...shade,p:'#ff8b89',h:'#ffcdc0',s:'#df5359',r:'#c8414e'},true),
 portrait(2,'......................./...........kkkkk......./.........kkhwwwgk....../........khwwwgggk....../.......khwwgggddgk...../......khwggggdddgk...../.....kkkkkkkkkkkkk..kkk/....krrrrroorrrrrrkkrrk/...krrrrrrrrrrrrrrrkrk./...kkkkkkkkkkkkkkkkkkk./..khggkkgggggggkkggkkrk/..kgggwwkkgggkkwwggk.kr/..kgggwkkgggggkkwgggk.k/.kggddwwwggdggwwwddgk../.kgddddggddddggddddggk./kgddddgdddkkkddddddgdk./kgddggdddkwwwkdddddgbk./kgggdddddddddddddddbbk./.kggdddddddbbbdddbbbk../..kkkkkkkkkkkkkkkkkk...', {...shade,h:'#fff7dd',g:'#9f9590',d:'#716967',b:'#433c40'}),
 portrait(3,'.........../........kkk/......kkwww/.....kwwwww/....kwwwwww/..kkkwwwwww/.kwwwwwwwww/kwbbwwwkbbw/kwbbwwwwkkw/kwbbwwwkkkw/kwbbwwwkkkw/kwbbwwwwbww/.kwbwwwwwww/.kbwwbbkwbb/.kwwwbwkwbw/.kwwbwkkkbw/.kwwbwwwwkb/.kwwwwwwwwb/.kwwwwwwwww/.kwwwbbwwwb/kwwkkbbwwwk/kbk..kkwbkk/kk.....kk..',{...shade,b:'#9a8ecf',w:'#efe8ff',k:'#2a2538'},true),
 portrait(4,'..........k/.........ky/.....k...ky/.....ky.kyy/.....kykyyw/.....kyyyoq/.....kooooo/..kk.kkkkkk/..kwkkggggg/..ktwgggggg/..kgttggggg/...ktgggggk/..ktgkkgkkw/.ktggwwkkkw/.kgggggrkkw/..kgdddkkkw/...kdgggkww/....kdggkww/....kgbggkt/....kgdkkgk/.....kggkkk/.....kgdggg/......kkkkk',{...shade,q:'#f23a23',g:'#878287',t:'#d3cdcb',d:'#645c62',b:'#484148'},true)
]

// Jersey 15 has no arrow glyphs. Draw all four directions on the same pixel grid.
function withArrows(el,text){
 el.replaceChildren()
 for(const part of text.split(/([↑→↓←])/)){
  if(!part)continue
  const d=arrows.indexOf(part)
  if(d<0){el.append(part);continue}
  const icon=document.createElementNS('http://www.w3.org/2000/svg','svg')
  icon.setAttribute('class','arrow')
  icon.setAttribute('viewBox','0 0 9 9')
  icon.setAttribute('aria-hidden','true')
  icon.innerHTML='<path transform="rotate('+(d*90)+' 4.5 4.5)" d="M4 0h1v1h1v1h1v1h1v1H6V3H5V9H4V3H3v1H1V3H2V2H3V1H4Z"/>'
  const label=document.createElement('span')
  label.className='sr';label.textContent=part
  el.append(label,icon)
 }
}
