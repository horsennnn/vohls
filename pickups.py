"""ESPN can set a flat cap or multiply a rate by the matchup's active NBA dates."""
def limits(settings, period, previous, calendar=None, pro_teams=()):
    cfg=settings.get('acquisitionSettings') or {}
    def valid(x):
        return type(x) in (int,float) and x>=0 and int(x)==x
    base=cfg.get('matchupAcquisitionLimit')
    by_day=cfg.get('matchupLimitPerScoringPeriod') is True
    caps={}
    counts={}
    if by_day and valid(base) and calendar:
        # Include elapsed days. The abbreviated schedule in the client starts today.
        active={int(k) for t in pro_teams if t.get('id') for k,games in
                (t.get('proGamesByScoringPeriod') or {}).items() if games}
        monday=calendar['monday']
        long=calendar.get('long',[18])
        for key,weeks in calendar['map'].items():
            if not weeks or min(weeks)<calendar['cur']:continue
            dates=set()
            for week in weeks:
                start=monday+sum(14 if w in long else 7 for w in range(calendar['cur'],week))
                dates.update(range(start,start+(14 if week in long else 7)))
            count=len(active & dates)
            if count:
                counts[str(key)]=count
                caps[str(key)]=count*int(base)
    for key in ('matchupAcquisitionLimits','matchupAcquisitionLimitOverrides','matchupAcquisitionLimitByMatchupPeriod'):
        items=cfg.get(key)
        if isinstance(items,dict):
            caps.update({str(k):int(v) for k,v in items.items() if valid(v)})
    current=caps.get(str(period),None if by_day else base)
    source='ESPN'
    fallback=int(base) if valid(base) and not by_day else previous.get('defaultLimit',7)
    if not valid(current):
        if previous.get('cmp')==period and previous.get('limitSource') in ('ESPN','last known'):
            current=previous.get('lim')
            source='last known'
        if not valid(current):
            current=6 if period==10 else fallback
            source='estimated'
    return dict(lim=int(current),limitSource=source,periodLimits=caps,scoringDays=counts,
                defaultLimit=fallback,perDayLimit=int(base) if by_day and valid(base) else None)
