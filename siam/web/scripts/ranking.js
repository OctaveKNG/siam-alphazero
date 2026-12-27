let reports=[],currentRanking=null
function showTab(cup){
 $('cups').hidden=!cup;$('elos').hidden=cup
 $('cupTab').classList.toggle('active',cup);$('eloTab').classList.toggle('active',!cup)
}
$('cupTab').onclick=()=>showTab(true)
$('eloTab').onclick=()=>showTab(false)
function displayCup(){
 const report=reports.find(c=>String(c.stage)===$('cupStage').value)
 if(!report)return
 const draws=report.matches.reduce((total,m)=>total+m[3],0)
 $('cupInfo').textContent=t('cupInfo',{games:fmt(report.games),draws,sims:report.simulations})
 $('cupTable').replaceChildren()
 report.standings.forEach((s,i)=>{
  const row=$('cupTable').insertRow()
  if(!i)row.className='best'
  for(const item of [i+1,fmt(s.step),s.wins,s.draws,s.losses,fmt(s.points)])row.insertCell().textContent=item
 })
 $('fixtures').replaceChildren()
 for(const [a,b,w,d,l] of report.matches){
  const row=$('fixtures').insertRow()
  for(const item of [fmt(a)+' vs '+fmt(b),w,d,l])row.insertCell().textContent=item
 }
}
$('cupStage').onchange=displayCup
function showReports(cups){
 if(cups.length===reports.length&&$('cupStage').options.length)return
 reports=cups
 $('cupStage').replaceChildren()
 $('cupTab').disabled=!cups.length
 if(!cups.length){showTab(false);return}
 for(const c of cups.slice().reverse())$('cupStage').add(new Option(t('iteration')+' '+fmt(c.stage),c.stage))
 displayCup()
 if(!$('league').open)showTab(true)
}
async function getRanking(){
 const response=await fetch('/ranking')
 if(!response.ok)throw Error('No ranking available')
 return response.json()
}
async function refreshRanking(){
 const id=revision
 const table=await getRanking()
 if(state&&id===revision)displayRanking(table)
}
function displayRanking(table){
 currentRanking=table
 $('notice').textContent=''
 $('rank').hidden=!table.champion
 if(!table.champion)return
 showReports(table.cups||[])
 if(['#tournaments','#tournois'].includes(location.hash)&&reports.length){
  showTab(true)
  if(!$('league').open)$('league').showModal()
  window.history.replaceState(null,'',location.pathname+location.search)
 }
 const {scores,champion,last}=table
 if(roster[4]?.key!==champion&&seats.includes(4)){
  $('notice').textContent=t('newChampion',{n:fmt(scores[champion].iteration)})
 }
 $('match').textContent=last.against?
  t('lastMatch',{a:last.iteration,b:scores[last.against].iteration,w:last.wins,d:last.draws,l:last.losses}):t('pending')
 $('ratings').replaceChildren()
 for(const [key,score] of Object.entries(scores).sort((a,b)=>b[1].elo-a[1].elo)){
  const row=$('ratings').insertRow()
  if(key===champion)row.className='best'
  const role=[key===champion?t('champion'):'',seats.some(id=>roster[id]?.key===key)?t('playing'):''].filter(Boolean).join(' · ')
  for(const value of [score.iteration,score.elo,role])row.insertCell().textContent=value
 }
}
$('rank').onclick=()=>{pause();refreshRanking().catch(()=>{});$('league').showModal()}
$('close').onclick=()=>$('league').close()


setInterval(()=>refreshRanking().catch(()=>{}),30000)
