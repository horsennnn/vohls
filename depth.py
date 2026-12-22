"""Completed NBA games only. All requests are public and independent of league credentials."""
import base64, concurrent.futures, datetime as dt, gzip, json, math, statistics as st
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/'
ET = ZoneInfo('America/New_York')


def game(data):
    event = data['header']['competitions'][0]
    if str(event['id']) == '401909456':  # NBA Cup final excluded from fantasy standings
        return
    if not event['status']['type']['completed'] or data['header']['season']['type'] != 2:
        return
    day = dt.datetime.fromisoformat(event['date']).astimezone(ET).date().isoformat()
    # Mark only sustained late blowouts. A close finish is never treated as garbage time.
    plays = data.get('plays', [])
    late = {}
    for play in reversed(plays):
        if play['period']['number'] != 4 or abs(play['homeScore']-play['awayScore']) < 20:
            break
        m, s = map(float, play['clock']['displayValue'].split(':')) if ':' in play['clock']['displayValue'] else (0, 0)
        if m*60+s > 360:
            break
        for part in play.get('participants', []):
            if 'athlete' in part:
                late[part['athlete']['id']] = True
    teams = {}
    for team in data['boxscore']['players']:
        box = team['statistics'][0]
        rows = {}
        for a in box['athletes']:
            if a.get('didNotPlay') or not a.get('stats'):
                continue
            x = dict(zip(box['labels'], a['stats']))
            if x.get('MIN') == '--':
                continue
            fg, fga = map(int, x['FG'].split('-'))
            three, att = map(int, x['3PT'].split('-'))
            ft, fta = map(int, x['FT'].split('-'))
            mins, pts, reb, ast, tov, steal, blk = [int(x[k]) for k in ('MIN','PTS','REB','AST','TO','STL','BLK')]
            fp = pts + 2*fg - fga + three + ft - fta + reb + 2*ast - 2*tov + 4*(steal+blk)
            rows[a['athlete']['displayName']] = [mins,fp,int(a['starter']),fg,fga,three,att,ft,fta,reb,ast,tov,steal+blk,int(a['athlete']['id'] in late)]
        if sum(r[0] for r in rows.values()) < 230:
            return
        teams[team['team']['abbreviation']] = rows
    if len(teams)==2:
        return [day,teams]


def pack(x):
    return gzip.compress(json.dumps(x,separators=(',',':')).encode(),compresslevel=4,mtime=0)


def refresh(prev, out, fetch):
    now = out['gen']
    if prev.get('depth') and now-prev.get('depthAt',0)<600000 and prev.get('live_teams')==out['live_teams']:
        for k in ('depth','depthAt','boxCache','finals'):
            out[k]=prev.get(k)
        return
    games = json.loads(gzip.decompress(Path(__file__).with_name('season.gz').read_bytes()))
    extra = json.loads(gzip.decompress(base64.b64decode(prev['boxCache']))) if prev.get('boxCache') else {}
    today = dt.datetime.fromtimestamp(now/1000,ET).date()
    start = dt.date.fromisoformat(max(v[0] for v in [*games.values(),*extra.values()]))
    days = [today-dt.timedelta(i) for i in range(min(8,max(2,(today-start).days+1)))]
    def read(url):
        return fetch(BASE+url,tries=1)
    def load(key):
        try:
            return game(read('summary?event='+key))
        except (ValueError,KeyError,IndexError,TypeError):
            return None
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        boards = pool.map(read,['scoreboard?dates='+d.strftime('%Y%m%d') for d in days])
        ids = sorted({e['id'] for b in boards for e in b.get('events',[]) if e['season']['type']==2
                      and e['status']['type']['completed'] and e['id'] not in games and e['id'] not in extra})
        for key, result in zip(ids,pool.map(load,ids)):
            if result:
                extra[key]=result
    # Keep the data branch below GitHub's 1 MB contents API limit.
    extra={k:v for k,v in extra.items() if (today-dt.date.fromisoformat(v[0])).days<=90}
    games.update(extra)
    games={k:v for k,v in games.items() if (today-dt.date.fromisoformat(v[0])).days<=90}
    finals={}
    for date,teams in games.values():
        if (today-dt.date.fromisoformat(date)).days<=7:
            for team,lines in teams.items():
                finals.setdefault(date,{})[team]={n:r[1] for n,r in lines.items()}
    out['finals']=finals
    out['depth']=profiles(games,out)
    out['boxCache']=base64.b64encode(pack(extra)).decode()
    out['depthAt']=now


def ratio(x,y):
    return x/y if y else 0


def profile(log):
    # Each entry includes the player's line and team totals, both from the same game.
    n=len(log)
    line=[sum(col) for col in zip(*(g[1] for g in log))]
    m,fp,starts,fg,fga,threes,ta,ft,fta,reb,ast,to,stocks,late=line
    pts=2*fg+threes+ft
    used=fga+.44*fta+to
    team_used=sum(g[2] for g in log)
    misses=sum(g[3] for g in log)
    mate_att=sum(g[4] for g in log)
    mate_makes=sum(g[5] for g in log)
    result=dict(n=n,min=m/n,fp=fp/n,starts=starts,late=late,ppm=ratio(fp,m),
                usg=100*ratio(used,team_used),ts=50*ratio(pts,fga+.44*fta),
                fga=fga/n,fta=fta/n,tov=to/n,ast=ast/n,reb=reb/n,stocks=stocks/n,
                creation=ratio(ast*mate_att,mate_makes*n) if mate_makes>ast else None,
                misses=misses/n,share=100*ratio(reb,misses),a36=ratio(ast*36,m),
                r36=ratio(reb*36,m),to36=ratio(to*36,m),stocks36=ratio(stocks*36,m),
                two=fg-threes,twoA=fga-ta,three=threes,threeA=ta,ft=ft,ftA=fta)
    return {k:round(v,3) if isinstance(v,float) else v for k,v in result.items()}


def quantile(values,q):
    x=sorted(values)
    i=q*(len(x)-1)
    return round(x[int(i)]+(x[math.ceil(i)]-x[int(i)])*(i%1),1)


def profiles(games,out):
    schedules={}
    for date,teams in sorted(games.values(),key=lambda g:g[0]):
        for team,lines in teams.items():
            other=next(v for k,v in teams.items() if k!=team)
            minutes,_,_,fg,fga,_,_,_,fta,_,_,to,*_=map(sum,zip(*lines.values()))
            misses=fga-fg+sum(r[4]-r[3] for r in other.values())
            entries={}
            for name,r in lines.items():
                prop=min(1,r[0]*5/minutes)
                entries[name]=(date,r,(fga+.44*fta+to)*prop,misses*prop,
                               max(0,fga*prop-r[4]),max(0,fg*prop-r[3]))
            schedules.setdefault(team,[]).append(entries)
    result={}
    for row in out['rows'].splitlines():
        name,team,*_=row.split('|')
        sched=schedules.get(team,[])
        log=[g[name] for g in sched if name in g]
        if not log:
            continue
        n=len(log)
        fp=[g[1][1] for g in log]
        recent=log[-7:]
        def split(a):
            if not a:
                return None
            return [len(a),round(st.mean(g[1][1] for g in a),1),round(st.mean(g[1][0] for g in a),1)]
        def pair(j):
            return [split([g for g in log if g[1][j]==v]) for v in (1,0)]
        # Limit comparisons to the period when both players were on this NBA team.
        comparisons=[]
        for mate in sorted(set().union(*sched)-{name}):
            both=[g[name] for g in sched if name in g and mate in g]
            if len(both)<4:
                continue
            first=next(i for i,g in enumerate(sched) if mate in g)
            without=[g[name] for g in sched[first:] if name in g and mate not in g]
            if len(without)>=2:
                comparisons.append([mate,split(both),split(without)])
        idx=[i for i,g in enumerate(sched) if name in g]
        gaps=[b-a-1 for a,b in zip(idx,idx[1:]) if b-a>1]
        gaps.append(len(sched)-idx[-1]-1)
        days=[dt.date.fromisoformat(g[0]) for g in log]
        b2b=[g for i,g in enumerate(log) if i and (days[i]-days[i-1]).days==1]
        result[name]=dict(team=team,all=profile(log),recent=profile(recent),
            before=profile(log[:-7]) if n>7 else None,range=[quantile(fp,q) for q in (.2,.5,.8)],
            sd=round(st.pstdev(fp),2),role=pair(2),late=pair(13),mates=comparisons,
            absences=[sum(x>=2 for x in gaps),sum(gaps),max(gaps)],b2b=split(b2b),
            last=log[-1][0],minutes7=sum(g[1][0] for g in log if (days[-1]-dt.date.fromisoformat(g[0])).days<7),
            history=[[g[0],g[1][1],g[1][0],g[1][2],g[1][4],g[1][9],g[1][10],g[1][13]] for g in log],
            series=[[g[0],g[1][1],g[1][0],g[1][2],g[1][13]] for g in log[-12:]])
    return result
