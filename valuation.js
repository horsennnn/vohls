// All adjustments are fantasy points per appearance. Availability is applied separately.
function refineValues(players, profiles, asOf) {
  const clip = (x, limit) => Math.max(-limit, Math.min(x, limit));
  const byName = new Map(players.map(p => [p.n, p]));
  for (const p of players) {
    const d = profiles?.[p.n];
    if (!d || d.team !== p.t || !p.v) continue;
    const {all:a, recent:r, before:b} = d;
    const age = Math.max(0,(asOf-Date.parse(d.last))/86400000);
    const confidence = Math.min(1,a.n/25) * Math.min(1,a.min/20)
      * Math.min(1,10/Math.max(1,age)) * (p.i ? .65 : 1);
    p.detail = {...d, base:p.v, confidence, changes:[], projectedTS:null};
    const detail = p.detail;
    detail.splits = d.mates.map(([name,on,off]) => ({mate:byName.get(name),on,off}))
      .filter(x=>x.mate?.t===p.t).sort((x,y)=>y.mate.f-x.mate.f);
    if (!b || b.n<4 || age>30 || !b.min || !r.min) continue;
    const add = (label,points,limit) => {
      if (Number.isFinite(points)) detail.changes.push([label,clip(points,limit)*confidence]);
    };
    // Regress each type of shot separately so a change in shot mix survives.
    const expected = (key, prior, attempts) => {
      const rate = (b[key]+prior*attempts)/(b[key+'A']+attempts);
      return r[key+'A']*(rate*attempts+r[key])/(attempts+r[key+'A']);
    };
    const twos=expected('two',.54,75), threes=expected('three',.36,125), ft=expected('ft',.78,45);
    const volume=r.fga+.44*r.fta;
    detail.projectedTS=volume ? 50*(2*twos+3*threes+ft)/(r.n*volume) : null;
    // A make instead of a miss changes ESPN points by 4, 6 or 2 respectively.
    add('Shooting regression',.22*(4*(twos-r.two)+6*(threes-r.three)+2*(ft-r.ft))/r.n,2.5);
    const per36=r.min/36;
    const startShift=r.starts/r.n-b.starts/b.n;
    const minutes=clip(r.min-b.min,9);
    const roleShift=minutes*(p.i && minutes<0 ? 0 : .13)*a.ppm;
    add('Minutes and starts',roleShift + (startShift*minutes>0 ? .55*startShift : 0),1.8);
    add('Usage and turnovers',.13*(r.usg-b.usg)-.28*(r.to36-b.to36)*per36,1.5);
    add('Playmaking and boards',(.36*(r.a36-b.a36)+.17*(r.r36-b.r36))*per36,1.4);
    add('Steals and blocks regression',-.6*(r.stocks36-b.stocks36)*per36,1.2);
    const [late,normal]=d.late;
    if (late?.[0]>=2 && normal?.[0]>=5 && r.late)
      add('Late blowout exposure',-.16*r.late/r.n*Math.max(0,late[1]-normal[1]),.8);
    const out=detail.splits.find(x=>x.mate.i==='O' && x.off[0]>=4 && x.on[0]>=5 && x.mate.f>=28);
    if (out && out.mate.retDays>0) {
      const share=Math.min(1,out.mate.retDays/Math.max(1,p.left*1.8));
      add('Absence of '+out.mate.n,(out.off[1]-out.on[1])*share*.35,1);
    }
    const raw=detail.changes.reduce((s,x)=>s+x[1],0);
    const delta=clip(raw,Math.min(4,p.v*.12));
    if (delta!==raw) detail.changes.push(['Adjustment limit',delta-raw]);
    p.v+=delta;
  }
}

if(typeof module!=='undefined')module.exports=refineValues;
