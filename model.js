// One model for both browser projections and the unattended pregame snapshot.
function playerModel(R,profiles,firstOpen) {
const DAY=86400000, num=x=>Number(x)||0;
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
const small=p.gp<12&&p.g26>=20;const parts=[[p.pjc,.25],[p.f,small?.12:.2],[p.role,.15],[p.a26,small?.3:.15],[p.f30,small?.1:.15],[p.f15,p.i?.05:.1]].filter(([v])=>v>0);const w=parts.reduce((s,[,k])=>s+k,0);
p.pg=w?parts.reduce((s,[v,k])=>s+v*k,0)/w:0;p.ceil=Math.max(p.f,p.pj,p.a26,p.role,p.f15);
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

return {P,D,G,plays,oppF,NEWS,b2b,restF,per,gameVal,outlook,context};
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
