// One model for both browser projections and the unattended pregame snapshot.
function playerModel(R,profiles,firstOpen) {
const DAY=86400000, num=x=>Number(x)||0;
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const dateNow=Number(R.gen)||Date.now();
const mean=a=>a.reduce((s,x)=>s+x,0)/Math.max(1,a.length);
const quality=(n,min,age)=>clamp(n/18,0,1)*clamp(min/20,0,1)*clamp(14/Math.max(14,age),0,1);
function samples(p){
 const d=profiles?.[p.n];
 if(!d||d.team!==p.t)return {all:[],n7:0,n15:0,n30:0,confidence:0};
 const all=(d.history||d.series||[]).filter(g=>Number.isFinite(+g[1])&&Number.isFinite(Date.parse(g[0]))&&Date.parse(g[0])<=dateNow);
 const count=days=>all.filter(g=>dateNow-Date.parse(g[0])<days*DAY+DAY).length;
 const age=Math.max(0,(dateNow-Date.parse(d.last||all.at(-1)?.[0]))/DAY);
 return {all,n7:count(7),n15:count(15),n30:count(30),confidence:quality(all.length,d.all?.min||p.m,Number.isFinite(age)?age:99)};
}
const D={};R.def.split('\n').forEach(l=>{const a=l.split('|');D[a[0]]={pa:+a[1],gp:+a[2]}});
const LGA=Object.values(D).reduce((s,x)=>s+x.pa,0)/Object.keys(D).length;
const G={};R.sch.split('\n').forEach(l=>{const[t,r]=l.split(':');G[t]={};if(r)r.split(',').forEach(x=>{const m=x.match(/^(\d+)([v@])(.+)$/);if(m)G[t][m[1]]={h:m[2]=='v',o:m[3]}})});
const plays=(p,d)=>!!(G[p.t]&&G[p.t][d]);
const oppF=(p,d)=>{const g=G[p.t]&&G[p.t][d];if(!g||!D[g.o])return 1;return 1+0.8*(D[g.o].pa/LGA-1)};
/* model */
const P=R.rows.split('\n').map(l=>{const a=l.split('|');return{rookie:a[13]==='0',n:a[0],t:a[1],p:a[2],i:a[3],f:num(a[4]),f7:num(a[5]),f15:num(a[6]),f30:num(a[7]),m:num(a[8]),m7:num(a[9]),gp:num(a[10]),own:+a[11],age:num(a[12]),a26:num(a[14]),g26:num(a[15]),pj:num(a[16]),...(()=>{const sp=x=>{const[q,v]=(x||'').split('/');return[num(q),num(v)]};const[fg,fga]=sp(a[17]),[fg15,fga15]=sp(a[18]),[fg26,fga26]=sp(a[19]);return{fg,fga,fg15,fga15,fg26,fga26}})()}});
P.forEach(p=>{if(p.g26<20)p.a26=0;
{const w1=p.fga*p.gp,w2=p.g26>=20?p.fga26*p.g26:0;p.fgN=w1+w2>0?(p.fg*w1+p.fg26*w2)/(w1+w2):0;p.fgD=p.fg15&&p.fgN?p.fg15-p.fgN:0;p.volOK=p.fga15>=p.fga*0.85}p.ppm=p.m>0?p.f/p.m:0;/* a hurt player's last week (early exits, rest nights) isn't his role: use season minutes for him */p.role=p.ppm&&p.m7>0?p.ppm*(p.i?Math.max(p.m7,p.m):p.m7):0;
p.pjc=p.pj?Math.min(p.pj,Math.max(p.f,p.f30,p.f15,p.a26)+3):0;/* few games this season (back from injury): lean more on last season; injured now: lean less on the last 15 days */
const small=p.gp<12&&p.g26>=20;
const original=[[p.pjc,.25,'ESPN projection'],[p.f,small?.12:.2,'Current season'],[p.role,.15,'Minutes × rate'],[p.a26,small?.3:.15,'Last season'],[p.f30,small?.1:.15,'Last 30 days'],[p.f15,p.i?.05:.1,'Last 15 days']].filter(([v])=>v>0);
const average=parts=>{const w=parts.reduce((s,[,k])=>s+k,0);return w?parts.reduce((s,[v,k])=>s+v*k,0)/w:0};
p.foundation=average(original);
const sample=samples(p),d=profiles?.[p.n],a=d?.all||{},r=d?.recent||{},b=d?.before||{};
p.sample=sample;const roleShift=clamp((Math.abs((r.min||p.m)-(b.min||p.m))/8+Math.abs((r.usg||0)-(b.usg||r.usg||0))/10)*sample.confidence,0,1);
const stableForm=!p.i&&sample.n15>=3&&sample.n30>=5;
const parts=original.map(([v,k,label])=>{
 if(!sample.all.length)return [v,k,label];
 if(label==='Last 15 days')k*=clamp(sample.n15/5,.15,1)*(stableForm?1+.35*roleShift:1);
 if(label==='Last 30 days')k*=clamp(sample.n30/9,.2,1);
 if(label==='Minutes × rate')k*=clamp(sample.n7/3,.25,1)*(p.i?1:1+.22*roleShift);
 return [v,k,label];
});
const prior=R.scouting?.[p.n]?.prior2;
p.a25=Number(prior?.fp)||0;p.g25=Number(prior?.gp)||0;
if(p.a25>0&&p.g25>=20&&!p.rookie)parts.push([p.a25,small?.085:.045,'Two seasons ago']);
const weight=parts.reduce((s,[,k])=>s+k,0);
p.weights=parts.map(([v,k,label])=>({label,value:v,weight:k/Math.max(weight,.0001)}));
p.pg=average(parts);p.ceil=Math.max(p.f,p.pj,p.a26,p.role,p.f15);
p.tracking=R.scouting?.[p.n]?.tracking||null;
p.ageF=!p.age?1:p.age>=36?0.95:p.age>=34?0.97:1;p.v=p.pg*p.ageF;
const tg=D[p.t]?D[p.t].gp:27;p.r27=Math.min(1,p.gp/Math.max(tg,1));p.r26=p.g26?Math.min(1,p.g26/82):null;
{const w=0.15+0.25*Math.min(1,Math.max(0,(0.95-p.r27)/0.25));p.dur=Math.max(0.2,p.r26==null?p.r27:(1-w)*p.r27+w*p.r26)};p.left=D[p.t]?82-D[p.t].gp:55;
p.risk=p.i!='O'&&(p.r27<0.8||(p.r26!=null&&p.r26<0.75&&p.r27<0.75));
{const m=[p.f,p.pj,p.f15].filter(v=>v>0);p.mkt=(m.length?m.reduce((s,v)=>s+v,0)/m.length:0)*(p.i=='D'?0.95:1)}});
/* injury news -> expected return */
const NEWS={};(R.news||'').split('\n').filter(Boolean).forEach(l=>{const[a,b,...c]=l.split('|');NEWS[a]={ts:+b,t:c.join('|')}});
const WN={one:1,two:2,three:3,four:4,five:5,six:6,seven:7,eight:8,nine:9,ten:10,several:3,few:3};
const nv=x=>x==null?null:isNaN(+x)?WN[x]:+x;
function outlook(p){const n=NEWS[p.n];const t=(n?n.t:'').toLowerCase();let days=null,why='';
 const age=n&&n.ts?Math.max(0,(R.gen-n.ts)/DAY):0;
 const m=t.match(/(\d+|one|two|three|four|five|six|seven|eight|nine|ten|several|few)(?:\s*(?:-|to)\s*(\d+|one|two|three|four|five|six|seven|eight|nine|ten))?[- ](week|day)s?/);
 if(/season-ending|out for the season|remainder of the (regular )?season|before the end of the regular season/.test(t)){days=120;why='expected out for the season'}
 else if(m){const a=nv(m[1]),b=nv(m[2]);const k=m[3]=='week'?7:1;days=Math.round(((b?(a+b)/2:a)||2)*k);why=(/re-?evaluat/.test(t)?'re-evaluated in about ':/practice/.test(t)?'could practice in about ':'out about ')+(b?a+' to '+b:a)+' '+m[3]+((b||a)!=1?'s':'');if(/re-?evaluat/.test(t))days+=5;else if(/practice/.test(t))days+=25;else if(/cleared for/.test(t))days+=5}
 else if(/blood clot/.test(t)){days=60;why='blood clot, long absence likely'}
 else if(/indefinitely|no timetable|unclear|did not provide a timetable/.test(t)){days=30;why='no timetable'}
 else if(/multi-week|several weeks/.test(t)){days=21;why='several weeks'}
 if(days!=null){days=Math.round(days-age);if(days<3&&p.i=='O'&&age>7){days=14;why='still out, no recent update'}days=Math.max(1,days)}
 else if(p.i=='O'){days=/doubtful|won't play|ruled out|is out for|out for (thursday|friday|saturday|sunday|monday|tuesday|wednesday)/.test(t)?2:7;why=days==2?'out for the next game':'out, no timeline'}
 else if(p.i=='D'){days=0;why=/doubtful/.test(t)?'doubtful for the next game':/probable/.test(t)?'probable':'questionable for the next game'}
 return {days,why,q:p.i=='D'?(/doubtful/.test(t)?0.25:/probable/.test(t)?0.9:0.6):1}}
P.forEach(p=>{if(p.i){const o=outlook(p);p.retDays=o.days;p.retWhy=o.why;p.q=o.q;p.back=p.i=='O'?firstOpen+Math.max(0,o.days-(firstOpen-R.today)):firstOpen;
 if(p.i=='O'&&G[p.t]){p.missG=Object.keys(G[p.t]).filter(d=>+d>=firstOpen&&+d<p.back).length}}else{p.q=1;p.back=0}});

const adjust=R.accuracy?.adjust||{};
const refine=typeof module==='undefined'?refineValues:require('./valuation.js');
refine(P,profiles,R.gen);
// Tracking is incremental evidence, not a new fantasy scoring formula. Use actual
// optical-tracking data only, with a short-sample and freshness discount.
for(const p of P){
 const t=p.tracking,d=p.detail;
 if(!t?.season||!t?.recent||!d||!p.v||p.i||dateNow-t.at>3*DAY)continue;
 const a=t.season,b=t.recent;const dif=k=>a[k]!=null&&b[k]!=null&&Number.isFinite(+a[k])&&Number.isFinite(+b[k])?+b[k]-+a[k]:0;
 const n=Math.min(5,Number(b.gp)||0),trust=Math.min(1,n/5)*p.sample.confidence;
 // Changes in opportunities rather than made shots. Keep the adjustment modest
 // because minutes, usage, assists and rebounds are already in the foundation.
 const raw=clamp(.18*dif('potentialAssists')+.11*dif('reboundChances')+.028*dif('touches')+.2*dif('timeOfPossession'),-1.5,1.5)*trust;
 const limit=Math.min(4,.12*d.base),next=clamp(p.v+raw,d.base-limit,d.base+limit);
 if(Math.abs(next-p.v)>.01){d.changes.push(['Tracking opportunity',next-p.v]);p.v=next;}
}
for(const p of P){
  p.group=p.rookie?'rookie':p.f15>=p.f+4?'hot':p.f15>0&&p.f15<=p.f-4?'cold':'regular';
  const change=Number(adjust[p.group])||0;
  if(change&&p.v>0){
    const base=p.detail?.base??p.v;
    const limit=Math.min(4,.12*base);
    p.learned=Math.max(base-limit,Math.min(base+limit,p.v+change))-p.v;
    p.v+=p.learned;
    p.detail?.changes.push(['Historical correction',p.learned]);
  }
}
/* back-to-backs: older players often rest the second night */
const b2b=(p,d)=>plays(p,d)&&plays(p,d-1);
/* players whose news says they sit back-to-backs (injury management) are counted out on the second night */
P.forEach(p=>{const n=NEWS[p.n];p.b2bSit=!!(n&&/back-to-back/i.test(n.t)&&/(sit|rest|out|management|won't play|will not play)/i.test(n.t))});
const restF=(p,d)=>!b2b(p,d)?1:p.b2bSit?0:p.age>=33?0.75:p.age>=30?0.92:1;
const per=(p,d)=>{if(d==null)return p.i=='O'?0:p.v;if(p.i=='O'&&d<p.back)return 0;let v=p.v;if(p.i=='D'&&d==firstOpen)v*=p.q;return v};
const context=(typeof module==="undefined"?contextualize:require("./forecast.js"))(R,P,G,NEWS,firstOpen,oppF);
const gameVal=(p,d)=>per(p,d)*oppF(p,d)*restF(p,d)*context.adjust(p,d);
for(const p of P){
 const d=profiles?.[p.n],logs=p.sample.all.map(g=>+g[1]),n=logs.length,avg=mean(logs);
 const observed=d?.sd!=null&&d.team===p.t?Number(d.sd):n>1?Math.sqrt(mean(logs.map(x=>(x-avg)**2))):null;
 const prior=Math.max(3,p.v*.38),trust=n>=4&&Number.isFinite(observed)?p.sample.confidence:0;
 const sd=Math.sqrt(trust*Math.max(1,observed)**2+(1-trust)*prior**2);
 const sigma=clamp(sd,2,Math.max(4,p.v*.85));
 const conf=clamp(.24+.55*p.sample.confidence+.12*Number(p.pjc>0)+.06*Number(p.g26>=20)-.12*Number(!!p.i),.1,.98);
 p.uncertainty={sd:sigma,observed:trust?observed:null,n,confidence:conf,trust,
   floor:Math.max(0,p.v-1.28155*sigma),ceiling:p.v+1.28155*sigma};
}
function gameVariance(p,d,v=gameVal(p,d)){
 if(!(v>0))return 0;
 const q=(p.i==='D'&&d===firstOpen?p.q:1)*restF(p,d);
 const chance=clamp(q,0.01,1),active=v/chance;
 const ratio=(p.uncertainty?.sd||Math.max(2,p.v*.38))/Math.max(1,p.v);
 return chance*(active*ratio)**2+chance*(1-chance)*active**2;
}

return {P,D,G,plays,oppF,NEWS,b2b,restF,per,gameVal,gameVariance,outlook,context};
}

if(typeof module!=='undefined'){
 module.exports=playerModel;
 if(require.main===module){
   const R=JSON.parse(require('fs').readFileSync(0,'utf8'));
   const day=R.firstTip&&R.gen<R.firstTip?R.today:R.today+1;
   const {P,G,gameVal,plays}=playerModel(R,R.depth,day);
   const stamp=n=>new Date(R.todayMs+43200000+(n-R.today)*86400000).toISOString().slice(0,10);
   const lines=[];
   for(const p of P){
     if(!plays(p,day))continue;
     const date=R.returns?.[p.n];
     if(p.i==='O' && date>=stamp(R.today)){
       p.back=R.today+Math.round((Date.parse(date)-Date.parse(stamp(R.today)))/86400000);
     }
     const factor=p.v?gameVal(p,day)/p.v:0;
     lines.push([p.n,p.t,p.group,p.i,+(factor*(p.v-(p.learned||0))).toFixed(2),+gameVal(p,day).toFixed(2),p.i==='O'&&p.back<=day?1:0]);
   }
   process.stdout.write(JSON.stringify({day:stamp(day),lines}));
 }
}

// Shared by the player profile and hypothetical acquisitions.
function rosterRating(p,players,data,benchmark){
 if(p.i==='O'&&p.back&&p.back-data.today>21&&p.v<40)return 'Hold (stash)';
 const regression=p.detail?.changes.find(x=>x[0]==='Shooting regression')?.[1]||0;
 const extraMinutes=p.m7>0&&p.m7>=p.m+4&&players.some(x=>x.n!==p.n&&x.t===p.t&&x.i==='O'&&x.v>=30);
 if(p.v<48&&p.f15>0&&p.f15>=p.f+4&&(regression<-.7||p.fgD>=3||extraMinutes||p.age>=31||(p.pj&&p.pj<p.f15-4)))return 'Sell high';
 if(p.v>=45)return 'Keep';
 if(p.eff<benchmark-1&&p.ceil<benchmark+3)return 'Droppable';
 return 'Hold';
}
