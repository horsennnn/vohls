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
            query={'transactions':{'filterStatus':{'value':['EXECUTED']},'limit':500}}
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

def archive(prev,out,get_rosters):
    import subprocess
    daily=prev.get('daily',{})
    out['daily']=daily
    day=str(out['today'])
    if day not in daily:
        try:
            lineup=json.loads(subprocess.check_output(['node','daily.cjs'],input=json.dumps(out).encode(),stderr=subprocess.DEVNULL,timeout=25))
            if lineup:daily[day]=lineup
        except Exception:
            pass
    rosters=prev.get('pastRosters',{})
    out['pastRosters']=rosters
    # Backfill one completed scoring period per refresh, then keep up daily.
    period=next((i for i in range(out['today']-1,0,-1) if str(i) not in rosters),None)
    if not period:return
    try:
        teams=get_rosters(period)['teams']
        if len(teams)!=len(out['teams']):return
        rows={}
        for t in teams:
            if len(t['roster']['entries'])<6:return
            for e in t['roster']['entries']:
                key=str(e['playerId'])
                name=e.get('playerPoolEntry',{}).get('player',{}).get('fullName') or out['playerNames'].get(key)
                if name:
                    out['playerNames'][key]=name
                    rows[key]=t['id']
        if len(rows)>=len(teams)*7:rosters[str(period)]=rows
    except Exception:
        pass


def season_context(prev,out,league):
    # Completed head-to-head games only. Exclude unpaired bye teams.
    games=[]
    for m in league['schedule']:
        a,b=m.get('home'),m.get('away')
        if not a or not b or m['matchupPeriodId']>=out['cmp']:continue
        if m.get('playoffTierType','NONE')!='NONE':continue
        if a.get('totalPoints') is None or b.get('totalPoints') is None:continue
        games.append([m['matchupPeriodId'],a['teamId'],a['totalPoints'],b['teamId'],b['totalPoints']])
    out['completed']=games or prev.get('completed',[])
    old={r[0]:r for r in (v.split('|') for v in prev.get('rows','').splitlines())}
    changes=prev.get('nbaChanges',{}).copy()
    recovered=prev.get('recovered',{}).copy()
    for line in out['rows'].splitlines():
        row=line.split('|')
        name=row[0]
        if name not in old:continue
        before=old[name]
        if row[1]!=before[1] and before[1] and row[1]:
            changes[name]=[out['today'],before[1],row[1],float(before[8] or 0),float(before[4] or 0)]
        if before[3]=='O' and row[3]!='O':
            recovered[name]=[out['today'],prev.get('depth',{}).get(name,{}).get('last')]
    out['nbaChanges']={k:v for k,v in changes.items() if out['today']-v[0]<=35}
    out['recovered']={k:v for k,v in recovered.items() if out['today']-v[0]<=14}
