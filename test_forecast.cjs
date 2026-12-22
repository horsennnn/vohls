const assert=require('node:assert/strict'),init=require('./forecast')
const R={today:1,todayMs:Date.parse('2026-01-01'),depth:{A:{all:{fga:12,ast:4,reb:6}}}}
const base={p:'C',t:'NY',m:30,f:36,v:36,ppm:1.2,dur:1}
const a={...base,n:'A',i:'O',back:2},b={...base,n:'B'}
const G={NY:Object.fromEntries([1,2,3,4,5,6].map(d=>[d,{h:true}]))}
const x=init(R,[a,b],G,{A:{ts:R.todayMs,t:'return from calf strain'}},1,()=>1)
assert(x.ramp(a,2)<x.ramp(a,3))
assert.equal(x.ramp(a,6),1)
assert.equal(x.adjust(b,2),1)
assert(x.adjust(b,1)>1)
assert.deepEqual(b.context.shares[0].values,[12,4,6])
