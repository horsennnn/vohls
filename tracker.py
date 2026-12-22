"""Freeze daily predictions at the first tip. Score final box scores once."""
import base64
import datetime as dt
import gzip
import json
from pathlib import Path
import statistics
import subprocess

from depth import pack

DAY = 86400000
GROUPS = ('rookie', 'hot', 'cold', 'regular')


def learn(rows):
    """Train on earlier results, test on the most recent quarter of dates."""
    dates = sorted({r[0] for r in rows})
    if len(dates) < 7 or len(rows) < 60:
        return 0
    split = dates[int(len(dates)*.75)]
    train = [r[6]-r[4] for r in rows if r[0] < split]
    test = [r[6]-r[4] for r in rows if r[0] >= split]
    if len(test) < 12 or len(train) < 40:
        return 0
    delta = max(-1.5, min(1.5, statistics.median(train)*.5))
    improvement = statistics.mean(abs(x)-abs(x-delta) for x in test)
    return round(delta, 2) if improvement >= .1 else 0


def update(prev, out):
    now = out['gen']
    old = prev.get('accuracy', {})
    # Use a new snapshot on each scoring day and refresh throughout pregame.
    day = out['today'] + int(not out['firstTip'] or now >= out['firstTip'])
    if old.get('period') == day and now-old.get('at',0)<15*60000 and old.get('depthAt')==out.get('depthAt'):
        out['accuracy']=old
        return
    history = json.loads(gzip.decompress(base64.b64decode(old['log']))) if old.get('log') else {}
    pending = history.get('pending', {})
    rows = history.get('rows', [])
    today = dt.datetime.fromtimestamp(now/1000,dt.timezone.utc).date()
    cutoff = (today-dt.timedelta(days=45)).isoformat()
    for date,lines in list(pending.items()):
        remaining=[]
        for name,team,group,status,raw,pred,due in lines:
            box=out.get('finals',{}).get(date,{}).get(team)
            if box is None:
                remaining.append([name,team,group,status,raw,pred,due])
            else:
                rows.append([date,name,group,status,raw,pred,box.get(name),due])
        if remaining and date>=(today-dt.timedelta(days=7)).isoformat():
            pending[date]=remaining
        else:
            del pending[date]
    rows=[r for r in rows if r[0]>=cutoff]
    # Only fit per-appearance scoring on healthy players who actually appeared.
    scored=[r for r in rows if r[6] is not None and r[5]>0]
    healthy=[r for r in scored if not r[3]]
    adjust=old.get('adjust',{})
    trained=old.get('trained',0)
    if now-trained>=7*DAY and len({r[0] for r in healthy})>=7:
        adjust={g:learn([r for r in healthy if r[2]==g]) for g in GROUPS}
        trained=now
    def stats(batch):
        if not batch:
            return [0,None,None,None]
        return [len(batch)]+[round(statistics.mean(v),2) for v in (
            [abs(r[5]-r[6]) for r in batch], [r[5]-r[6] for r in batch],
            [abs(r[4]-r[6]) for r in batch])]
    summary={g:stats([r for r in healthy if r[2]==g]) for g in GROUPS}
    summary['all']=stats(scored)
    due=[r for r in rows if r[7]]
    a=dict(at=now,depthAt=out.get('depthAt'),period=day,adjust=adjust,trained=trained,
           summary=summary,returns=[sum(r[6] is not None for r in due),len(due)],
           recent=sorted(scored,key=lambda x:x[0],reverse=True)[:40],
           daily=[[date,*stats([r for r in scored if r[0]==date])] for date in
                  sorted({r[0] for r in scored},reverse=True)[:14]])
    model=Path(__file__).with_name('model.js')
    snapshot=json.loads(subprocess.check_output(['node',str(model)],
        input=json.dumps({**out,'accuracy':a}).encode(),timeout=15))
    # Never replace a scored day, including when ESPN rolls the scoring period late.
    if snapshot['day'] not in out.get('finals',{}) and snapshot['lines']:
        pending[snapshot['day']]=snapshot['lines']
    a['upcoming']=snapshot['day']
    a['predictions']=pending.get(snapshot['day'],[])
    a['log']=base64.b64encode(pack(dict(pending=pending,rows=rows))).decode()
    out['accuracy']=a
