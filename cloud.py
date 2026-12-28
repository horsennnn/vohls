"""Fast read-only ESPN checks between full model refreshes. Only sealed output leaves the runner."""
import json
import os
import time
from pathlib import Path
from pull import BASE, LID, SEASON, j, pf

def health(player):
    return {'ACTIVE':'', 'OUT':'O', 'SUSPENSION':'O', 'INJURY_RESERVE':'O',
            'DAY_TO_DAY':'D'}.get(player.get('injuryStatus'))

def snapshot(previous, read=j):
    league = read(BASE+'?view=mTeam&view=mMatchupScore&view=mStatus&view=mRoster', auth=True, tries=1)
    if league.get('id', LID) != LID or league.get('seasonId', SEASON) != SEASON:
        raise ValueError('Unexpected league')
    day = league['status']['latestScoringPeriod']
    cmp = league['status']['currentMatchupPeriod']
    next_day = read(BASE+'?view=mRoster&scoringPeriodId='+str(day+1), auth=True, tries=1)
    teams, slots, players, scores = [], [], [], []
    for team in league['teams']:
        tid = team['id']
        totals = team['transactionCounter'].get('matchupAcquisitionTotals') or {}
        teams.append([tid, totals.get(str(cmp),0)])
        for entry in team['roster']['entries']:
            slots.append([entry['playerId'], tid, entry['lineupSlotId']])
    for team in next_day['teams']:
        for entry in team['roster']['entries']:
            player = (entry.get('playerPoolEntry') or {}).get('player') or {}
            players.append([entry['playerId'], team['id'], health(player)])
    for match in league['schedule']:
        if match['matchupPeriodId'] != cmp:
            continue
        for side in [match.get('home'), match.get('away')]:
            if side and side.get('teamId'):
                points = side.get('totalPoints') or 0
                live = side.get('totalPointsLive')
                scores.append([side['teamId'], points, points if live is None else live])
    ids = {row[0] for row in teams}
    if len(ids)<6 or any({r[1] for r in group} != ids for group in (slots,players)) or not scores:
        raise ValueError('Incomplete response')
    now = int(time.time()*1000)
    free = previous.get('free', [])
    checked = previous.get('checked', 0)
    if now-checked>=45000 or sorted(players)!=previous.get('players'):
        try:
            pool = read(BASE+'?view=kona_player_info',pf(['FREEAGENT','WAIVERS'],140),True,tries=1)
            free = sorted([[item['player']['id'], -1 if item['status']=='WAIVERS' else 0,
                           health(item['player']), item.get('waiverProcessDate') or 0]
                          for item in pool['players'] if item.get('status') in ('FREEAGENT','WAIVERS')])
            checked = now
        except Exception:
            if now-checked>120000:
                free = []
    packet = dict(day=day,cmp=cmp,teams=sorted(teams),scores=sorted(scores),
                  slots=sorted(slots),players=sorted(players),free=free)
    same = all(packet[k]==previous.get(k) for k in ('day','cmp','players','slots','free'))
    changed = not same or any(packet[k]!=previous.get(k) for k in ('teams','scores'))
    revision = previous['revision'] if same else now
    publish = changed or now-previous.get('at',0)>=120000
    packet.update(revision=revision, at=now if publish else previous['at'], checked=checked)
    return packet, publish

def run():
    root = Path(os.environ['RUNNER_TEMP'])
    cache = root/'vohls-current.json'
    previous = json.loads(cache.read_text()) if cache.exists() else {}
    if os.getenv("MODEL_CHANGED") == "1":
        previous["at"] = 0
    packet, publish = snapshot(previous)
    cache.write_text(json.dumps(packet,separators=(',',':')))
    return publish

if __name__=='__main__':
    try:
        publish = run()
    except Exception as error:
        print('Live check deferred',type(error).__name__)
        raise SystemExit(2)
    raise SystemExit(0 if publish else 1)
