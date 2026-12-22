// Matched simulations use the same team/period draws on both sides of a decision.
function seasonEngine({R,team,weekTeam,sim,firstOpen,WEEKS,REC,NOW,SC,FIN,ME,OPP,pwr,freeA,Phi}) {
  const ids=R.teams.map(t=>t[0]), N=10000;
  const weeks=R.weeks, long=weeks.long||[18];
  function period(k){
    const days=[];
    for(const w of weeks.map[k]||[]){
      let start=weeks.monday;
      for(let i=weeks.cur;i<w;i++)start+=long.includes(i)?14:7;
      for(let j=0;j<(long.includes(w)?14:7);j++)if(start+j>=firstOpen)days.push(start+j);
    }
    return days;
  }
  const schedule=R.mu.split(',').filter(Boolean).map(x=>{
    const [k,m]=x.split(':');return [+k,...m.split('v').map(Number)];
  });
  const last=Math.max(R.cmp,...schedule.map(x=>x[0]));
  const rounds=Object.keys(weeks.map).map(Number).filter(k=>k>last).sort((a,b)=>a-b);
  const pairs=R.cur.map(([i,,j])=>[R.cmp,i,j]).concat(schedule).filter(([,a,b])=>a&&b);
  const periods=[...new Set(pairs.map(x=>x[0])),...rounds];
  const days=new Map(periods.map(k=>[k,period(k)]));
  const playable=rounds.length===2&&rounds.every(k=>days.get(k).length);
  let seed=31273;
  function uniform(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return (seed+.5)/4294967296}
  const z=new Float32Array(periods.length*ids.length*N);
  for(let i=0;i<z.length;i+=2){
    const radius=Math.sqrt(-2*Math.log(uniform())),theta=2*Math.PI*uniform();
    z[i]=radius*Math.cos(theta);z[i+1]=radius*Math.sin(theta);
  }
  const offset=Object.fromEntries(periods.map((k,j)=>[k,Object.fromEntries(ids.map((id,i)=>[id,(j*ids.length+i)*N]))]));
  const base=Object.fromEntries(ids.map(id=>[id,weekTeam(id)]));
  // A missed future start can be partially covered by the bench or waivers.
  const replacement=freeA().filter(p=>!p.i).sort((a,b)=>b.v-a.v).slice(0,10).reduce((s,p)=>s+p.v,0)/10;
  const future=r=>r.map(p=>{
    const availability=Math.min(1,(p.i==='O'?p.dur:p.da)/.9);
    return {...p,v:p.v-(1-availability)*Math.max(0,p.v-replacement*.75)};
  });
  function forecast(r,prior,when,entries){
    const after=future(r),before=future(prior);
    const prediction={};
    function total(ds,later){
      let tot=0,vr=0;
      for(const d of ds){
        const active=entries&&WEEKS[0].includes(d)?entries.filter(e=>e.from<=d&&d<=e.to).map(e=>e.p)
          :d<when?(later?before:prior):(later?after:r);
        const s=sim(active,[d]);tot+=s.tot;vr+=s.vr;
      }
      return {tot,vr};
    }
    for(const [k,ds] of days){
      const later=k>R.cmp+Number(FIN);
      const x=total(ds,later);
      if(later)x.vr+=(x.tot*.06)**2;
      prediction[k]=x;
    }
    const flagged=r.filter(p=>p.i==='O'||p.risk).length;
    return {prediction,weekly:total(WEEKS[0],false),strength:pwr(r),risk:flagged,
      points:rounds.reduce((sum,k)=>sum+prediction[k].tot,0)};
  }
  const initial=Object.fromEntries(ids.map(id=>[id,forecast(base[id],base[id],firstOpen)]));
  const currentScore=i=>FIN?SC(i):NOW[i]||0;
  function run(inputs){
    const result={};
    for(const i of ids){
      const f=inputs[i];
      result[i]={...f,title:0,final:0,playoff:0,seed:0,meanSeed:0,wins:0,rank:1+ids.filter(j=>inputs[j].strength>f.strength).length};
    }
    if(OPP){
      const a=inputs[ME].weekly,b=inputs[OPP].weekly;
      result[ME].win=Phi(((FIN?0:NOW[ME]-NOW[OPP])+a.tot-b.tot)/(Math.sqrt(a.vr+b.vr)||1));
    }
    if(!playable)return result;
    const matches=pairs.map(([k,a,b])=>[k,a,b,inputs[a].prediction[k],inputs[b].prediction[k]]);
    const wins=[],pf=[];
    for(let s=0;s<N;s++){
      for(const i of ids){wins[i]=REC[i][0];pf[i]=REC[i][2]}
      for(const [k,a,b,fa,fb] of matches){
        const x=(k===R.cmp?currentScore(a):0)+fa.tot+Math.sqrt(fa.vr)*z[offset[k][a]+s];
        const y=(k===R.cmp?currentScore(b):0)+fb.tot+Math.sqrt(fb.vr)*z[offset[k][b]+s];
        pf[a]+=x;pf[b]+=y;wins[x>y?a:b]++;
      }
      const order=ids.slice().sort((a,b)=>wins[b]-wins[a]||pf[b]-pf[a]);
      order.forEach((i,j)=>{result[i].meanSeed+=(j+1)/N;result[i].wins+=wins[i]/N});
      result[order[0]].seed++;
      for(let j=0;j<4;j++)result[order[j]].playoff++;
      function winner(a,b,k){
        const x=inputs[a].prediction[k],y=inputs[b].prediction[k];
        return x.tot+Math.sqrt(x.vr)*z[offset[k][a]+s]>y.tot+Math.sqrt(y.vr)*z[offset[k][b]+s]?a:b;
      }
      const left=winner(order[0],order[3],rounds[0]),right=winner(order[1],order[2],rounds[0]);
      result[left].final++;result[right].final++;
      result[winner(left,right,rounds[1])].title++;
    }
    for(const i of ids)for(const key of ['title','final','playoff','seed'])result[i][key]/=N;
    return result;
  }
  const baseline=run(initial);
  function compare(changes,when=firstOpen,entries=null){
    const inputs={...initial},notes=[];
    const incoming=new Set(Object.values(changes).flat().map(p=>p.n));
    const pool=freeA().filter(p=>!p.i&&p.own===0&&!incoming.has(p.n)).sort((a,b)=>b.eff-a.eff);
    for(const [id,list] of Object.entries(changes)){
      const size=base[id].length;
      const roster=list.map(p=>p.scenario?p:base[p.own]?.find(x=>x.n===p.n)??p);
      while(roster.length<size&&pool.length){
        const add=pool.shift();roster.push(add);notes.push([id,'fills an open slot with',add.n]);
      }
      while(roster.length>size){
        const cut=roster.filter(p=>p.own==id&&p.i!=='O').sort((a,b)=>a.eff-b.eff)[0]??roster.at(-1);
        roster.splice(roster.indexOf(cut),1);notes.push([id,'drops',cut.n]);
      }
      inputs[id]=forecast(roster,base[id],when,+id===ME?entries:null);
    }
    return {after:run(inputs),notes};
  }
  return {baseline,compare,ids,playable,base,rounds};
}
if(typeof module!=="undefined")module.exports=seasonEngine
