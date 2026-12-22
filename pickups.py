"""Read ESPN matchup caps. Keep period overrides distinct from the league default."""
def limits(settings, period, previous):
    cfg=settings.get('acquisitionSettings') or {}
    def valid(x):
        return type(x) is int and x>=0
    base=cfg.get('matchupAcquisitionLimit')
    overrides={}
    for key in ('matchupAcquisitionLimits','matchupAcquisitionLimitOverrides','matchupAcquisitionLimitByMatchupPeriod'):
        items=cfg.get(key)
        if isinstance(items,dict):
            overrides.update({str(k):v for k,v in items.items() if valid(v)})
    current=overrides.get(str(period),base)
    source='ESPN'
    if not valid(current):
        if previous.get('cmp')==period and previous.get('limitSource') in ('ESPN','last known'):
            current=previous.get('lim')
            source='last known'
        if not valid(current):
            current=6 if period==10 else previous.get('defaultLimit',7)
            source='estimated'
    return dict(lim=current,limitSource=source,periodLimits=overrides,
                defaultLimit=base if valid(base) else previous.get('defaultLimit',7))
