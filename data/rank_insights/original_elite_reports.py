def elite_reports(players,gw,league_id='314',cache=None,now=None):
    """Independent public FPL endpoints. Current top 100 cohort, latest deadline-passed squads/transfers.
    Daily cache to avoid 200+ requests on every scheduled check. No manager identifiers published.
    """
    league_id=league_id or '314'
    now=now or datetime.now(ET); today=now.astimezone(ET).date().isoformat()
    strict=os.getenv('VORTEX_STRICT')=='1'
    fresh_cache=not strict or (cache and cache.get('collected_at') and timedelta(0)<=now-dt(cache['collected_at'])<=timedelta(minutes=30))
    if fresh_cache and cache and cache.get('gw')==gw and cache.get('date')==today and str(cache.get('league_id'))==str(league_id) and cache.get('sample')==100 and cache.get('schema')==2: return cache
    if not league_id or not gw: return None
    entries=[]
    for page in (1,2):
        r=get(f'leagues-classic/{int(league_id)}/standings/',{'page_standings':page})
        batch=r['standings']['results']
        if len(batch)!=50: raise ValueError('Overall standings page incomplete')
        entries.extend(v['entry'] for v in batch)
    if len(set(entries))!=100: raise ValueError('Standings changed during sampling; retry next check')
    valid={p['id'] for p in players}
    def read(e):
        picks=get(f'entry/{e}/event/{gw}/picks/')['picks']; transfers=get(f'entry/{e}/transfers/')
        if len(picks)!=15 or len({r['element'] for r in picks})!=15 or any(r['element'] not in valid for r in picks): raise ValueError('Incomplete or mismatched squad')
        captains=[r['element'] for r in picks if r.get('is_captain')]
        if len(captains)!=1: raise ValueError('Missing captain identity')
        moves=[(t['element_in'],t['element_out']) for t in transfers if t['event']==gw]
        if any(a not in valid or b not in valid for a,b in moves): raise ValueError('Unmatched transfer identity')
        return picks,captains,moves
    own=collections.Counter(); ins=collections.Counter(); outs=collections.Counter(); starts=collections.Counter(); caps=collections.Counter(); eo=collections.Counter()
    with ThreadPoolExecutor(max_workers=3) as pool:
        for picks,captains,transfers in pool.map(read,entries):
            own.update(r['element'] for r in picks); starts.update(r['element'] for r in picks if r['position']<=11); caps.update(captains)
            for r in picks: eo[r['element']]+=r['multiplier']
            ins.update({a for a,b in transfers}); outs.update({b for a,b in transfers})
    return {'schema':2,'gw':gw,'date':today,'collected_at':now.astimezone(timezone.utc).isoformat(),'league_id':str(league_id),'sample':100,'own':dict(own),'in':dict(ins),'out':dict(outs),'starts':dict(starts),'captains':dict(caps),'eo':dict(eo)}
