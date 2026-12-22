"""Keep completed player moves, scores and player names only in the sealed feed."""
import json

def ownership(rows):
    return {x[0]:int(x[11]) for x in (row.split('|') for row in rows.splitlines()) if len(x)>11 and int(x[11])>0}

def collect(prev,out,players,fetch):
    names={**prev.get('playerNames',{}),**{str(p['player']['id']):p['player']['fullName'] for p in players}}
    out['playerNames']=names
    old=ownership(prev.get('rows',''))
    now=ownership(out['rows'])
    observations=prev.get('observations',[])[:]
    if old and now and old!=now:
        moves=[[n,old.get(n,0),now.get(n,0)] for n in sorted(set(old)|set(now)) if old.get(n)!=now.get(n)]
        observations.append([out['gen'],moves])
    out['observations']=observations[-500:]
    tx=prev.get('transactions',{}).copy()
    out['txAt']=prev.get('txAt',0)
    if out['gen']-out['txAt']>900000 or now!=old:
        try:
            query={'transactions':{'filterType':{'value':['TRADE_ACCEPT','TRADE','WAIVER','FREEAGENT','ROSTER']},'limit':500,'sortExecDate':{'sortPriority':1,'sortAsc':False}}}
            response=fetch({'x-fantasy-filter':json.dumps(query)})
            for t in response['transactions']:
                if t.get('status')!='EXECUTED' or not t.get('executionDate'):continue
                changes=[]
                for i in t.get('items',[]):
                    if i.get('type') not in ('ADD','DROP','TRADE'):continue
                    before=max(0,i.get('fromTeamId') or 0)
                    after=max(0,i.get('toTeamId') or 0)
                    if before!=after:
                        changes.append([str(i.get('playerId')),before,after])
                if changes:tx[str(t['id'])]=[t['executionDate'],changes]
            out['txAt']=out['gen']
        except Exception:
            pass
    out['transactions']=tx
    # Preserve scored performances even when a player leaves the active pool.
    results=prev.get('results',{})
    for name,p in out.get('depth',{}).items():
        results.setdefault(name,{}).update({r[0]:r[1] for r in p['series']})
    out['results']=results
