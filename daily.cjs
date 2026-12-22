// Reuse the same scoring, lineup and simulation assumptions as the private client.
process.env.TZ='America/Denver'
const playerModel=require('./model.js'),seasonEngine=require('./season.js')
const R=JSON.parse(require('node:fs').readFileSync(0,'utf8')),ME=R.me,DAY=86400000,profiles=R.depth
let ACQ=R.acq
const TEAMS={},REC={},NOW={};R.teams.forEach(([id,n,w,l,pf])=>{TEAMS[id]=n;REC[id]=[w,l,pf]});
let OPP=0;R.cur.forEach(([a,x,b,y])=>{NOW[a]=x;if(b)NOW[b]=y;if(a==ME)OPP=b;if(b==ME)OPP=a});
const OTH=R.teams.map(t=>t[0]).filter(i=>i!=ME);
const firstOpen=R.firstTip&&R.gen<R.firstTip?R.today:R.today+1;
const dOf=d=>new Date(R.todayMs+(d-R.today)*DAY);
const WEEKS=[[],[],[]];{let w=0;for(let d=firstOpen;d<=R.today+24&&w<3;d++){WEEKS[w].push(d);if(dOf(d).getDay()==0)w++}}
/* last day of a matchup with its games already under way: "this week" becomes next week's matchup, starting from 0-0 with 7 fresh pickups */
const curEnd=(()=>{let d=R.today;for(let i=0;i<7&&dOf(d).getDay()!=0;i++)d++;return d})();const FIN=firstOpen>curEnd&&!!OPP;const CUROPP=OPP;
if(FIN){const nx=(R.mu||'').split(',').filter(x=>x.startsWith((R.cmp+1)+':')).map(x=>x.split(':')[1].split('v').map(Number)).find(([a,b])=>a==ME||b==ME);OPP=nx?(nx[0]==ME?nx[1]:nx[0]):0;ACQ=0}
const PNOW=t=>FIN?0:(NOW[t]||0);
const LIVE={};(R.live||[]).forEach(([a,x,b,y])=>{LIVE[a]=x;if(b)LIVE[b]=y});const SC=t=>LIVE[t]??NOW[t];
const {P,D,G,plays,oppF,NEWS,b2b,restF,per,gameVal,outlook}=playerModel(R,profiles,firstOpen);
const RPL0=(()=>{const f=P.filter(p=>p.own<=0&&!p.i).map(p=>p.v).sort((a,b)=>b-a).slice(0,10);return f.length?f.reduce((s,v)=>s+v,0)/f.length:28})();
const RPL=RPL0*1.1;/* a streaming spot beats a free agent you hold: you pick the best schedules and matchups each week */
P.forEach(p=>{/* past missed games predict the future only partly: a player who is healthy right now is pulled 30% back toward normal availability */
{const base=p.age&&p.age<30?0.7*p.dur+0.3*0.9:p.dur;p.da=p.i=='O'?base*Math.max(0,1-(p.missG||0)/Math.max(1,p.left)):base}/* older players' injuries tend to be chronic, so their history counts in full */const d=p.da;p.eff=d*p.v+(1-d)*RPL-Math.max(0,0.8-d)*0.4*p.v;/* extra hit for players who miss lots of games: the risk of losing them for weeks */p.ros=Math.max(0,p.eff-RPL)*p.left});
const team=id=>P.filter(p=>p.own==id),freeA=()=>P.filter(p=>p.own<=0);
const ord=n=>n+(n==1?'st':n==2?'nd':n==3?'rd':'th');const pwr=r=>r.map(p=>p.eff).sort((a,b)=>b-a).slice(0,10).reduce((s,v)=>s+v,0);
const SL=[['PG'],['SG'],['SF'],['PF'],['C'],['PG','SG'],['SF','PF'],0,0,0];
P.forEach(p=>{p.pos=(p.p||'').split('/')});
function lineup(c){const own=Array(10).fill(-1);let tot=0,n=0;const el=(p,s)=>!SL[s]||SL[s].some(x=>p.pos.includes(x));
 const aug=(i,vis)=>{for(let s=0;s<10;s++){if(vis[s]||!el(c[i].p,s))continue;vis[s]=1;if(own[s]<0||aug(own[s],vis)){own[s]=i;return true}}return false};
 for(let i=0;i<c.length;i++)if(aug(i,[])){tot+=c[i].v;n++}return{tot,n,own}}
function sim(roster,days,skip){let tot=0;const out=days.map(d=>{const c=roster.filter(p=>plays(p,d)&&!(skip&&skip(p,d))).map(p=>({p,v:gameVal(p,d)})).filter(x=>x.v>0).sort((a,b)=>b.v-a.v);const L=lineup(c);tot+=L.tot;const vr=L.own.reduce((s,i)=>i<0?s:s+(0.38*c[i].v)**2,0);return{d,n:c.length,open:10-L.n,pts:L.tot,vr}});return{tot,out,vr:out.reduce((s,o)=>s+o.vr,0)}}
const leagueDate=new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Denver'}).format(R.todayMs);
const weekTeam=id=>team(id).map(p=>{
 if(p.i!='O')return p;
 const date=R.returns?.[p.n];
 const delta=(Date.parse(date)-Date.parse(leagueDate))/DAY;
 if(!Number.isInteger(delta)||delta<0)return p;
 return {...p,back:R.today+delta,retWhy:'ESPN return estimate'};
});
const erf=x=>{const t=1/(1+0.3275911*Math.abs(x)),y=1-(((((1.061405429*t-1.453152027)*t)+1.421413741)*t-0.284496736)*t+0.254829592)*t*Math.exp(-x*x);return x>=0?y:-y};
const Phi=x=>0.5*(1+erf(x/Math.SQRT2));
const championship=seasonEngine({R,team,weekTeam,sim,firstOpen,WEEKS,REC,NOW,SC,FIN,ME,OPP,pwr,freeA,Phi});
const daily={}
if(championship.playable) for(const id of championship.ids){
 const {title,rank,points,risk}=championship.baseline[id]
 daily[id]={date:leagueDate,title,rank,pts:points,risk,record:REC[id].slice(0,2).join('–'),roster:team(id).map(p=>p.n)}
}
process.stdout.write(JSON.stringify(daily))
