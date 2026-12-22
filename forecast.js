// Player context shared by the interactive view and unattended forecasts.
function contextualize(R,P,G,NEWS,first,oppF){
 const sum=a=>a.reduce((x,v)=>x+v,0),mean=a=>sum(a)/(a.length||1),cap=(x,l,h)=>Math.max(l,Math.min(h,x))
 const report=p=>R.depth?.[p.n]||{}, dates=p=>Object.keys(G[p.t]||{}).map(Number).filter(d=>d>=first)
 const day=86400000,stamp=new Date(R.todayMs+6*3600000).toISOString().slice(0,10)
 const period=date=>R.today+Math.round((Date.parse(date)-Date.parse(stamp))/day)
 for(const p of P){
  const back=period(R.returns?.[p.n])
  if(p.i==='O'&&back>=R.today){p.back=back;p.missG=dates(p).filter(d=>d<back).length}
 }
 for(const p of P){
  const d=report(p),a=d.all||{},r=d.recent||{},history=d.history||d.series||[]
  const change=R.nbaChanges?.[p.n], news=NEWS[p.n], text=news&&R.gen-news.ts<10*day?news.t.toLowerCase():''
  const recovered=R.recovered?.[p.n],last=period(recovered?.[1]||d.last),games=dates(p)
  const minuteCap=Number(text.match(/(?:limit(?:ed)? (?:of |to )?|restriction (?:of )?)(\d{2})[- ]?min/)?.[1])||0
  const restricted=minuteCap||(!/no (?:minutes? )?(?:limit|restriction)/.test(text)&&/minutes? (?:limit|restriction)|limited minutes/.test(text))
  const absence=Math.max(0,((p.i==='O'?p.back:recovered?.[0])||first)-(last||first))
  const serious=/surgery|torn|fracture|rupture|achilles|acl /.test(text)
  const strain=/hamstring|groin|calf|sprain|strain/.test(text)
  const load=(p.i==='O'||recovered||restricted)?cap(.025+Math.min(45,absence)*.005+.1*!!restricted+.08*serious+.035*strain,0,.42):0
  const prior=history.filter((g,i)=>i&&Date.parse(g[0])-Date.parse(history[i-1][0])>=8*day)
  const dip=prior.length&&p.m?cap(1-mean(prior.map(g=>g[2]))/p.m,0,.4):load
  const penalty=load?.75*load+.25*dip:0
  const progressed=recovered&&p.i!=='O'?history.filter(g=>period(g[0])>=recovered[0]).length:0
  const teammates=P.filter(q=>q.t===p.t&&q!==p)
  const shares=[]
  for(const out of teammates.filter(q=>q.i==='O'&&q.back>first)){
   const group=teammates.concat(p).filter(q=>q.i!=='O')
   const increments=['fga','ast','reb'].map(k=>{
    const weight=q=>((report(q).all?.[k]||0)+.25)*(q.p.split('/').some(x=>out.p.split('/').includes(x))?1.5:1)
    return (report(out).all?.[k]||0)*weight(p)/(sum(group.map(weight))||1)
   })
   shares.push({name:out.n,until:out.back,values:increments})
  }
  const volume=sh=>sh.values[0]+sh.values[1]*2+sh.values[2]
  const healthyMin=p.m||a.min||0,startRate=(r.starts||0)/(r.n||1)
  const newRole=change&&a.n?cap((a.min-change[3])*.4,-4,4):0
  const vacated=Object.values(R.nbaChanges||{}).filter(c=>c[1]===p.t&&R.today-c[0]<10)
  const competition=Object.values(R.nbaChanges||{}).filter(c=>c[2]===p.t&&R.today-c[0]<10)
  const rotation=change?newRole:cap((sum(vacated.map(c=>c[3]))-sum(competition.map(c=>c[3])))*healthyMin/480,-3,3)
  const minutes=cap(.55*healthyMin+.45*(p.i?Math.max(r.min||0,healthyMin):r.min||healthyMin)+2*(startRate-(a.starts||0)/(a.n||1))+rotation,0,42)
  const rotationModel=minutes*(a.ppm||p.ppm),recent=history.slice(-5),long=history.slice(0,-5)
  const models=[['Season',p.f],['Minutes × rate',rotationModel],['Recent five',mean(recent.map(g=>g[1]))],['ESPN',p.pj],['Prior season',p.a26],['Vohls',p.v]].filter(x=>x[1]>0)
  const spread=models.length?Math.max(...models.map(x=>x[1]))-Math.min(...models.map(x=>x[1])):0
  const typical=mean(long.map(g=>g[1]))||p.f, jump=(r.fp||p.f)-typical
  const roleSupport=((r.min||healthyMin)-(d.before?.min||healthyMin))*(a.ppm||0)+.45*((r.usg||0)-(d.before?.usg||0))
  const stability=Math.round(cap(94-2.8*Math.abs(jump-roleSupport)-.85*spread-18*(d.sd||0)/Math.max(10,p.v)-Math.max(0,10-history.length)*3,5,98))
  const archetype=shares.some(s=>volume(s)>3)?'Temporary opportunity':p.i||p.dur<.7?'Availability risk':(d.sd||0)>p.v*.43?'High variance':roleSupport>3?'Growing role':stability>=68?'Reliable floor':'Balanced'
  const weighted=history.filter(g=>g[7]||(!d.history&&g[4])),normal=history.filter(g=>!weighted.includes(g))
  const garbage=weighted.length&&normal.length>=4?cap((mean(weighted.map(g=>g[1]))-mean(normal.map(g=>g[1])))*weighted.length/history.length*.3,0,1.5):0
  const extra=Math.max(0,garbage+Math.min(0,blowoutAdjustment(p)))
  const adj=cap(rotation*(a.ppm||p.ppm)*.4-extra,-3,3)
  if(adj){p.v=Math.max(0,p.v+adj);p.detail?.changes.push(['Rotation and blowout adjustment',adj])}
  let previous=p.t,lastDate=-100
  const schedule=games.map(date=>{
   const g=G[p.t][date],venue=g.h?p.t:g.o,travel=previous!==venue&&date-lastDate<=2,back=date-lastDate===1
   previous=venue;lastDate=date
   return {date,travel,back,factor:oppF(p,date)*(travel?.986:1)*(back?.985:1)}
  })
  const factors={}
  for(const x of schedule)factors[x.date]=x.travel?.986:1
  p.context={shares,minutes,models,spread,stability,archetype,change,rotation,garbage,penalty,progressed,minuteCap,absence,schedule,factors,load,prior:prior.length,
   sos:mean(schedule.map(x=>x.factor)),travel:schedule.filter(x=>x.travel).length,backs:schedule.filter(x=>x.back).length}
 }
 function blowoutAdjustment(p){return p.detail?.changes.find(x=>x[0]==='Late blowout exposure')?.[1]||0}
 function ramp(p,d){
  const c=p.context
  if(!c.penalty)return 1
  const start=p.i==='O'?p.back:first
  const i=c.progressed+c.schedule.filter(x=>x.date>=start&&x.date<d).length
  return Math.min(1-c.penalty*Math.max(0,1-i/4)**1.6,c.minuteCap&&i<2?cap(c.minuteCap/Math.max(1,c.minutes),.25,1):1)
 }
 function adjust(p,d){
  const c=p.context
  const increase=sum(c.shares.filter(sh=>d<sh.until).map(sh=>sh.values[0]+sh.values[1]*2+sh.values[2]))
  return ramp(p,d)*(c.factors[d]||1)*(1+Math.min(.09,.38*increase/Math.max(p.v,12)))
 }
 return {ramp,adjust}
}
if(typeof module!=='undefined')module.exports=contextualize
