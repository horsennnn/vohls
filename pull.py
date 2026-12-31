#!/usr/bin/env python3
"""Pull the ESPN league and write data.json in the format the site reads.
Usage: ESPN_S2=... SWID=... python3 pull.py [out_path] [old_data.json]
Mirrors espn_pull.js exactly. Read-only: only GET requests."""
import json, os, sys, time, re, datetime, concurrent.futures as cf
from zoneinfo import ZoneInfo
import urllib.request

LID, SEASON, ME = 214711890, 2027, 1
TZ = ZoneInfo('America/Denver')
BASE = f'https://lm-api-reads.fantasy.espn.com/apis/v3/games/fba/seasons/{SEASON}/segments/0/leagues/{LID}'
S2, SWID = os.environ['ESPN_S2'], os.environ['SWID']
CK = f'espn_s2={S2}; SWID={SWID}'


def j(url, headers=None, auth=False, tries=3):
    h = {'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'}
    if headers: h.update(headers)
    if auth: h['Cookie'] = CK
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30) as r:
                return json.loads(r.read().decode())
        except Exception as e:
            if k == tries - 1:
                if auth: raise
                return {}
            time.sleep(1.5)


def projected_returns(report):
    dates = {}
    for team in report.get('injuries') or []:
        for injury in team.get('injuries') or []:
            name = (injury.get('athlete') or {}).get('displayName')
            date = (injury.get('details') or {}).get('returnDate')
            if name and isinstance(date, str):
                try:
                    dates[name] = datetime.date.fromisoformat(date).isoformat()
                except ValueError:
                    continue
    return dates


def pf(st, lim):
    return {'x-fantasy-filter': json.dumps({'players': {'filterStatus': {'value': st}, 'filterSlotIds': {'value': list(range(12))},
            'sortPercOwned': {'sortPriority': 1, 'sortAsc': False}, 'limit': lim}})}


def r1(x):
    if x is None: return ''
    v = round(x * 10) / 10
    return str(int(v)) if v == int(v) else str(v)


def fgs(x):
    if not x or not x.get('averageStats'): return ''
    a = x['averageStats']; m, t = a.get('13'), a.get('14')
    if not t or t <= 0: return ''
    return r1(m / t * 100) + '/' + r1(t)


def S(pl, s, sp, src):
    for x in pl.get('stats') or []:
        if x.get('seasonId') == s and x.get('statSplitTypeId') == sp and x.get('statSourceId') == src: return x
    return None


# Opportunistic public NBA tracking and a second historical season. The
# authenticated ESPN league snapshot remains the primary data source.
def scouting_refresh(prev, out, players, now_ms):
    import math, unicodedata
    from urllib.parse import urlencode
    def norm(name):
        return ''.join(c for c in unicodedata.normalize('NFKD', name.lower())
                       if c.isalnum())
    names = {norm(x['player']['fullName']): x['player']['fullName'] for x in players}
    data = {k: dict(v) for k, v in (prev.get('scouting') or {}).items() if k in names.values()}
    # First prefer ESPN's explicitly league-scored historical stat if provided.
    for x in players:
        pl = x['player']; old = S(pl, SEASON - 2, 0, 0)
        if old:
            gp = (old.get('stats') or {}).get('42') or 0; fp = old.get('appliedAverage')
            if gp >= 20 and isinstance(fp, (int,float)) and math.isfinite(fp) and fp > 0:
                data.setdefault(pl['fullName'], {})['prior2'] = dict(fp=round(fp,2),gp=gp,source='ESPN')
    out['scouting'] = data
    out['scoutingAt'] = prev.get('scoutingAt', 0)
    if now_ms - out['scoutingAt'] < 6 * 3600_000:
        return
    out['scoutingAt'] = now_ms
    basic = {k: '' for k in ('College','Conference','Country','DateFrom','DateTo','Division','DraftPick','DraftYear',
             'GameScope','Height','Location','Outcome','PORound','PlayerExperience','PlayerPosition','SeasonSegment',
             'StarterBench','TeamID','VsConference','VsDivision','Weight')}
    basic.update(LeagueID='00', Month=0, OpponentTeamID=0, PerMode='PerGame', SeasonType='Regular Season')
    def season(n): return f'{n-1}-{str(n)[-2:]}'
    def table(kind, last):
        params = dict(basic, LastNGames=last)
        if kind == 'prior2':
            params.update(Season=season(SEASON-2), MeasureType='Base', PaceAdjust='N',
                PlusMinus='N', Rank='N', Period=0, GameSegment='', ShotClockRange='', TwoWay='')
            endpoint = 'leaguedashplayerstats'
        else:
            params.update(Season=season(SEASON),PlayerOrTeam='Player',PtMeasureType=kind)
            endpoint = 'leaguedashptstats'
        req = urllib.request.Request('https://stats.nba.com/stats/'+endpoint+'?'+urlencode(params),
            headers={'User-Agent':'Mozilla/5.0','Accept':'application/json','Referer':'https://www.nba.com/',
                     'Origin':'https://www.nba.com'})
        try:
            with urllib.request.urlopen(req, timeout=7) as res:
                payload=json.load(res)
            tables=payload.get('resultSets') or payload.get('resultSet') or []
            if isinstance(tables,dict): tables=[tables]
            return [dict(zip(t['headers'],r)) for t in tables for r in t.get('rowSet',[])
                    if 'PLAYER_NAME' in t.get('headers',[])]
        except Exception:
            return []
    tasks=[(kind,last) for kind in ('Passing','Possessions','Rebounding') for last in (0,5)]
    if any(not data.get(n,{}).get('prior2') for n in names.values()):
        tasks.append(('prior2',0))
    with cf.ThreadPoolExecutor(4) as pool:
        results=list(pool.map(lambda x:table(*x),tasks))
    fields={'Passing':{'POTENTIAL_AST':'potentialAssists'},'Possessions':{'TOUCHES':'touches','TIME_OF_POSS':'timeOfPossession'},
            'Rebounding':{'REB_CHANCES':'reboundChances'}}
    new={}
    for (kind,last),rows in zip(tasks,results):
        for row in rows:
            name=names.get(norm(str(row.get('PLAYER_NAME',''))))
            if not name: continue
            if kind=='prior2':
                if data.get(name,{}).get('prior2'): continue
                keys=('PTS','FGM','FGA','FG3M','FTM','FTA','REB','AST','TOV','STL','BLK','GP')
                if all(isinstance(row.get(k),(int,float)) and math.isfinite(row[k]) for k in keys) and row['GP']>=20:
                    pts,fg,fga,three,ft,fta,reb,ast,to,stl,blk,gp=(row[k] for k in keys)
                    fp=pts+2*fg-fga+three+ft-fta+reb+2*ast-2*to+4*(stl+blk)
                    if fp>0: data.setdefault(name,{})['prior2']=dict(fp=round(fp,2),gp=gp,source='NBA box scores')
                continue
            target=new.setdefault(name,{}).setdefault('recent' if last else 'season',{})
            for a,b in fields[kind].items():
                v=row.get(a)
                if isinstance(v,(int,float)) and math.isfinite(v) and v>=0: target[b]=round(v,2)
            gp=row.get('GP',row.get('G'))
            if isinstance(gp,(int,float)) and gp>0:target['gp']=min(gp,target.get('gp',gp))
    # A partial fetch is fine for display; only matching season/recent metrics
    # enter the projection. Never stamp a previously cached result as fresh.
    for name,t in new.items():
        if any(k!='gp' for group in t.values() for k in group):
            t['at']=now_ms
            data.setdefault(name,{})['tracking']=t
    out['scouting']=data


def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else 'data.json'
    # reuse slow-changing parts of the previous pull (ages every 12h, injury news every 10 min) so a pull takes a few seconds
    prev = {}
    try: prev = json.load(open(out_path))
    except Exception: pass
    now_ms = int(time.time() * 1000)
    old_age = {} if now_ms - (prev.get('agesAt') or 0) > 12 * 3600e3 else {r.split('|')[0]: r.split('|')[12:14] for r in (prev.get('rows') or '').split('\n') if r}
    TP = j(BASE + '?view=mStatus', auth=True)['status']['latestScoringPeriod']
    with cf.ThreadPoolExecutor(8) as ex:
        fut = [ex.submit(j, BASE + '?view=mTeam&view=mMatchupScore&view=mSettings&view=mStatus', None, True),
               ex.submit(j, BASE + '?view=mRoster&scoringPeriodId=' + str(TP + 1), None, True),
               ex.submit(j, BASE + '?view=kona_player_info', pf(['ONTEAM'], 220), True),
               ex.submit(j, BASE + '?view=kona_player_info', pf(['FREEAGENT', 'WAIVERS'], 140), True),
               ex.submit(j, f'https://lm-api-reads.fantasy.espn.com/apis/v3/games/fba/seasons/{SEASON}?view=proTeamSchedules_wl'),
               ex.submit(j, 'https://site.api.espn.com/apis/v2/sports/basketball/nba/standings')]
        lg, rost, own, fa, pro, stn = [f.result() for f in fut]
    if not lg.get('teams') or not own.get('players'):
        raise SystemExit('ESPN returned no league data: the espn_s2/SWID cookies are probably expired.')
    today, cmp = lg['status']['latestScoringPeriod'], lg['status']['currentMatchupPeriod']
    ab = {t['id']: t['abbrev'] for t in pro['settings']['proTeams']}
    owner = {}
    for t in rost['teams']:
        for e in t['roster']['entries']: owner[e['playerId']] = t['id']
    posN = {0: 'PG', 1: 'SG', 2: 'SF', 3: 'PF', 4: 'C'}
    injN = {'OUT': 'O', 'DAY_TO_DAY': 'D', 'SUSPENSION': 'O', 'INJURY_RESERVE': 'O'}
    seen, allp = set(), []
    for p in own['players'] + fa['players']:
        if p['player']['id'] in seen: continue
        seen.add(p['player']['id']); allp.append(p)

    def age(p):
        a = j('https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/athletes/' + str(p['player']['id']))
        return p['player']['id'], [a.get('age') or '', (a.get('experience') or {}).get('years', '') if a.get('experience') else '']
    need = [p for p in allp if p['player']['fullName'] not in old_age or not old_age[p['player']['fullName']][0]]
    with cf.ThreadPoolExecutor(16) as ex:
        ages = dict(ex.map(age, need))
    for p in allp:
        if p['player']['id'] not in ages and p['player']['fullName'] in old_age: ages[p['player']['id']] = old_age[p['player']['fullName']]
    ages_at = prev.get('agesAt') if not need or len(need) < len(allp) // 2 else now_ms
    if not prev.get('agesAt') or now_ms - prev.get('agesAt', 0) > 12 * 3600e3: ages_at = now_ms

    rows = []
    for p in allp:
        pl = p['player']
        s0, s1, s2, s3, pr, l = S(pl, SEASON, 0, 0), S(pl, SEASON, 1, 0), S(pl, SEASON, 2, 0), S(pl, SEASON, 3, 0), S(pl, SEASON, 0, 1), S(pl, SEASON - 1, 0, 0)
        av = (s0 or {}).get('averageStats') or {}
        o = owner.get(pl['id']) or (-1 if p.get('status') == 'WAIVERS' else 0)
        ag = ages.get(pl['id'], ['', ''])
        aa = lambda x: x.get('appliedAverage') if x else None
        r = [pl['fullName'], ab.get(pl.get('proTeamId'), 'FA'), '/'.join(posN[x] for x in pl.get('eligibleSlots', []) if x < 5),
             injN.get(pl.get('injuryStatus'), ''), r1(aa(s0)), r1(aa(s1)), r1(aa(s2)), r1(aa(s3)), r1(av.get('40')),
             r1(((s1 or {}).get('averageStats') or {}).get('40')), r1(((s0 or {}).get('stats') or {}).get('42') or 0), str(o),
             str(ag[0]), str(ag[1]), r1(aa(l)), r1(((l or {}).get('stats') or {}).get('42') or 0), r1(aa(pr)), fgs(s0), fgs(s2), fgs(l)]
        if o > 0 or float(r[4] or 0) >= 15: rows.append('|'.join(r))

    # A game in progress makes ESPN count a half-finished game in the averages. Keep each player's stats
    # exactly as they were before tip-off (saved as 'pre') until his game is over, then take the new numbers.
    SF = list(range(4, 11)) + [17, 18]
    live_teams, later_teams = set(), set()
    for t in pro['settings']['proTeams']:
        for g in (t.get('proGamesByScoringPeriod') or {}).get(str(today), []):
            if not g.get('date'): continue
            if g['date'] > now_ms: later_teams.add(ab.get(t['id']))
            elif now_ms < g['date'] + 4 * 3600e3 and not g.get('statsOfficial'): live_teams.add(ab.get(t['id']))
    prev_rows = {r.split('|')[0]: r.split('|') for r in (prev.get('rows') or '').split('\n') if r}
    prev_pre = prev.get('pre') or {}
    pre = {}
    for i, r in enumerate(rows):
        a = r.split('|')
        if a[1] in later_teams:
            pre[a[0]] = [a[k] for k in SF]
        elif a[1] in live_teams:
            keep = prev_pre.get(a[0]) or ([prev_rows[a[0]][k] for k in SF] if a[0] in prev_rows else None)
            if keep:
                pre[a[0]] = keep
                for n, k in enumerate(SF): a[k] = keep[n]
                rows[i] = '|'.join(a)
    first = min((g['date'] for t in pro['settings']['proTeams'] for g in (t.get('proGamesByScoringPeriod') or {}).get(str(today), [])), default=None)
    sch = []
    for t in pro['settings']['proTeams']:
        if not t['id']: continue
        gs = []
        for k, v in (t.get('proGamesByScoringPeriod') or {}).items():
            if today <= int(k) <= today + 150 and v:
                g = v[0]; h = g['homeProTeamId'] == t['id']
                gs.append((int(k), k + ('v' if h else '@') + ab[g['awayProTeamId'] if h else g['homeProTeamId']]))
        sch.append(ab[t['id']] + ':' + ','.join(x for _, x in sorted(gs)))
    deff = []
    records = {}
    for c in stn['children']:
        for e in c['standings']['entries']:
            g = lambda k: next(x['value'] for x in e['stats'] if x['name'] == k)
            records[e["team"]["abbreviation"]]=[int(g("wins")),int(g("losses"))]
            deff.append(f"{e['team']['abbreviation']}|{g('avgPointsAgainst'):.1f}|{int(g('wins') + g('losses'))}")
    cur = [[m.get('home', {}).get('teamId'), round(m.get('home', {}).get('totalPoints') or 0), m['away']['teamId'] if m.get('away') else 0,
            round((m.get('away') or {}).get('totalPoints') or 0)] for m in lg['schedule'] if m['matchupPeriodId'] == cmp]
    live = [[m.get('home', {}).get('teamId'), round(m.get('home', {}).get('totalPointsLive') or m.get('home', {}).get('totalPoints') or 0), m['away']['teamId'] if m.get('away') else 0,
             round((m.get('away') or {}).get('totalPointsLive') or (m.get('away') or {}).get('totalPoints') or 0)] for m in lg['schedule'] if m['matchupPeriodId'] == cmp]
    mu = ','.join(f"{m['matchupPeriodId']}:{m.get('home', {}).get('teamId')}v{m['away']['teamId'] if m.get('away') else 0}"
                  for m in lg['schedule'] if m['matchupPeriodId'] > cmp and m.get('playoffTierType') == 'NONE')
    meT = next(t for t in lg['teams'] if t['id'] == ME)
    inj = [p for p in allp if p['player'].get('injuryStatus') and p['player']['injuryStatus'] != 'ACTIVE'
           and (owner.get(p['player']['id']) or ((S(p['player'], SEASON, 0, 0) or {}).get('appliedAverage') or 0) >= 22)]

    def news(p):
        n = j('https://site.api.espn.com/apis/fantasy/v2/games/fba/news/players?limit=2&playerId=' + str(p['player']['id']))
        f = (n.get('feed') or [None])[0]
        if not f: return None
        ts = 0
        try: ts = int(datetime.datetime.fromisoformat(f['published'].replace('Z', '+00:00')).timestamp() * 1000)
        except Exception: pass
        txt = ((f.get('headline') or '') + ' ' + re.sub(r'<[^>]+>', '', f.get('story') or ''))
        txt = re.sub(r'[|\n]', ' ', txt)[:180]
        return f"{p['player']['fullName']}|{ts}|{txt}"
    if prev.get('news') is not None and now_ms - (prev.get('newsAt') or 0) < 10 * 60e3:
        nw = [x for x in prev['news'].split('\n') if x]; news_at = prev.get('newsAt')
    else:
        with cf.ThreadPoolExecutor(16) as ex:
            nw = [x for x in ex.map(news, inj) if x]
        news_at = now_ms

    returns = prev.get('returns', {})
    if news_at != prev.get('newsAt') or 'returns' not in prev:
        report = j('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries', tries=1)
        if report.get('injuries'):
            returns = projected_returns(report)

    base_dt = datetime.datetime.fromtimestamp(first / 1000, TZ) if first else datetime.datetime.now(TZ)
    mid = base_dt.replace(hour=0, minute=0, second=0, microsecond=0)
    tx = lambda t: ((t.get('transactionCounter') or {}).get('matchupAcquisitionTotals') or {}).get(str(cmp), 0)
    mp = lg['settings']['scheduleSettings']['matchupPeriods']
    out = {'gen': int(time.time() * 1000), 'today': today, 'firstTip': first or 0, 'todayMs': int(mid.timestamp() * 1000), 'cmp': cmp, 'me': ME,
           'league': lg['settings']['name'],
           'teams': [[t['id'], t['name'], t['record']['overall']['wins'], t['record']['overall']['losses'], round(t['record']['overall']['pointsFor']), tx(t)] for t in lg['teams']],
           'weeks': {'map': mp, 'cur': (mp.get(str(cmp)) or [cmp])[0], 'monday': today - mid.weekday(),
                     'po': sorted({m['matchupPeriodId'] for m in lg['schedule'] if m.get('playoffTierType') and m['playoffTierType'] != 'NONE'})},
           'news': '\n'.join(nw), 'returns': returns, 'cur': cur, 'live': live, 'wv': {p['player']['fullName']: p.get('waiverProcessDate') for p in allp if p.get('status') == 'WAIVERS' and p.get('waiverProcessDate')}, 'mu': mu, 'acq': tx(meT), 
           'deadline': (lg['settings'].get('tradeSettings') or {}).get('deadlineDate') or 0,
           'rows': '\n'.join(rows), 'agesAt': ages_at, 'newsAt': news_at, 'def': '\n'.join(deff), 'sch': '\n'.join(sch), 'src': 'cloud', 'live_teams': sorted(x for x in live_teams if x), 'pre': pre}
    from pickups import limits
    out.update(limits(lg["settings"],cmp,prev,out["weeks"],pro["settings"]["proTeams"]))
    try:
        from depth import refresh
        refresh(prev, out, j)
    except Exception as error:
        print('Box score update unavailable', type(error).__name__)
        for key in ('depth', 'depthAt', 'boxCache', 'finals'):
            if key in prev:
                out[key] = prev[key]
    try:
        from history import collect, archive, season_context
        season_context(prev,out,lg)
        out['nbaRecords']=records
        collect(prev,out,allp,lambda h:j(BASE+'?view=mTransactions2',h,True,tries=1))
        archive(prev,out,lambda day:j(BASE+'?view=mRoster&scoringPeriodId='+str(day),auth=True,tries=1))
    except Exception as error:
        print('History refresh unavailable',type(error).__name__)
        for key in ('observations','transactions','results','playerNames','txAt','daily','pastRosters','completed','nbaChanges','recovered'):
            if key in prev:out[key]=prev[key]
    try:
        scouting_refresh(prev,out,allp,now_ms)
    except Exception as error:
        print('Optional scouting refresh unavailable',type(error).__name__)
        for key in ('scouting','scoutingAt'):
            if key in prev:out[key]=prev[key]
    try:
        from tracker import update
        update(prev,out)
    except Exception as error:
        print('Forecast update unavailable', type(error).__name__)
        if prev.get('accuracy'):
            out['accuracy']=prev['accuracy']
    assert len(rows) > 100 and len(out['teams']) >= 6 and all(len(r.split('|')) == 20 for r in rows) and len(sch) >= 30
    json.dump(out, open(out_path, 'w'), separators=(',', ':'))
    print('League refresh complete')


if __name__ == '__main__':
    main()
