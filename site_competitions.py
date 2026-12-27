"""Compact Home calendar backed by the original FDR renderer and live export."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import json
import os

import site_fdr
from fpl_fdr.render import average_table, calendar_table, insights_table, rolling_table
from fpl_fdr.schedule import fetch_espn_competitions, validate, instant

ALLOWED = ("EUROPE", "FA_CUP", "LEAGUE_CUP", "CHAMPIONSHIP", "INTERNATIONAL",
           "CLUB_WORLD_CUP", "COMMUNITY_SHIELD", "BREAK")


def render_window(payload, fixtures, teams, start, now=None, *, canonical_verified=None, count=None, interactive=False):
    """Validate the same canonical fixture sides used by the planner before rendering."""
    now = now or datetime.now(timezone.utc)
    if type(start) is not int or not 1 <= start <= 38:
        raise ValueError("Invalid gameweek")
    count = 5 if count is None else count
    if type(count) is not int or not 1 <= count <= 10:
        raise ValueError("Invalid fixture window size")
    weeks = list(range(start, min(start + count, 39)))
    verified = canonical_verified if canonical_verified is not None else site_fdr.validated_rows(payload, fixtures, teams, now)
    expected = {(int(f["id"]), int(f[side]))
                for f in fixtures if f.get("event") in weeks
                and not f.get("started") and not f.get("finished")
                for side in ("team_h", "team_a")}
    if not expected or not expected.issubset(verified):
        raise site_fdr.FDRUnavailable("Fresh canonical window incomplete")
    rows = []
    for r in payload["rows"]:
        key = (int(r["fixture_id"]), int(r["team_id"]))
        if key not in expected:
            continue
        team = teams[key[1]]
        opponent = teams[int(r["opponent_id"])]
        rows.append({**r, "team": team["short_name"], "opponent": opponent["short_name"]})
    schedule = payload.get("supplemental_schedule")
    status = "Cup/European schedule not yet available in the canonical export; coverage unknown."
    if isinstance(schedule, dict):
        try:
            validate(schedule, list(teams.values()), {"allowed_types": ALLOWED})
            age = now - instant(schedule["as_of_utc"])
            if not -timedelta(minutes=5) <= age <= timedelta(hours=24):
                raise ValueError("Expired supplemental schedule")
            status = ("Verified listed competition events; coverage may be incomplete."
                      if schedule["events"] else
                      "No verified supplemental events in the current feed; coverage incomplete.")
        except (ValueError, TypeError, KeyError):
            schedule = None
            status = "Supplemental schedule unavailable or stale; coverage unknown."
    roster = list(teams.values())
    assets = {"badges": {str(t["id"]):
               "https://resources.premierleague.com/premierleague/badges/50/t" + str(int(t["code"])) + ".png"
               for t in roster}}
    data = {"rows": rows, "teams": roster,
            "supplemental_schedule": schedule or {"events": [], "complete_club_coverage": []}}
    html = calendar_table(data, weeks, assets, {}, "calendar", "overall", interactive=interactive)
    return {"weeks": weeks, "html": html, "as_of": payload["as_of_utc"],
            "schedule_status": status, "schedule_available": schedule is not None,
            "source": payload.get("source",site_fdr.SOURCE)}


async def home_calendar(start, *, count=None, interactive=False):
    import asyncio
    import FPL_VORTEX_9_1_0 as vortex
    boot, fixtures = await asyncio.gather(vortex.bootstrap(), vortex.fixtures())
    _, teams = vortex.maps(boot)
    horizon = 5 if count is None else count
    payload,verified=await _canonical_payload(boot,fixtures,teams,start,horizon,include_supplemental=True)
    return render_window(payload,fixtures,teams,start,canonical_verified=verified,count=horizon,interactive=interactive)


def render_rotation(payload, fixtures, teams, start, now=None, *, canonical_verified=None, insights=False, count=None, view_mode=None):
    """Render the selected canonical fixture window."""
    now = now or datetime.now(timezone.utc)
    if type(start) is not int or not 1 <= start <= 38:
        raise ValueError("Invalid gameweek")
    mode_name = view_mode or ('insights' if insights else 'rolling')
    count = (count or 10) if mode_name == 'insights' else (count or 6)
    if type(count) is not int or not 1 <= count <= 10:
        raise ValueError("Invalid fixture window size")
    weeks = list(range(start, min(start + count, 39)))
    verified = canonical_verified if canonical_verified is not None else site_fdr.validated_rows(payload, fixtures, teams, now)
    expected = {(int(f["id"]), int(f[side]))
                for f in fixtures if f.get("event") in weeks
                and not f.get("started") and not f.get("finished")
                for side in ("team_h", "team_a")}
    if not expected or not expected.issubset(verified):
        raise site_fdr.FDRUnavailable("Fresh canonical fixture window incomplete")
    rows = [{**r, "team": teams[int(r["team_id"])]["short_name"],
             "opponent": teams[int(r["opponent_id"])]["short_name"]}
            for r in payload["rows"]
            if (int(r["fixture_id"]), int(r["team_id"])) in expected]
    roster = list(teams.values())
    assets = {"badges": {str(t["id"]):
               "https://resources.premierleague.com/premierleague/badges/50/t" + str(int(t["code"])) + ".png"
               for t in roster}}
    data = {"rows": rows, "teams": roster, "events": payload.get("events", []),
            "calendar": payload.get("calendar", [])}
    if mode_name == 'insights':
        html = insights_table(data, weeks, assets)
    elif mode_name == 'average':
        html = average_table(data, weeks, assets)
    else:
        html = rolling_table(data, weeks, assets, {}, "overall", interactive=True)
    return {"weeks": weeks, "html": html,
            "as_of": payload["as_of_utc"], "source": payload.get("source",site_fdr.SOURCE),
            "source_ref": payload.get("source_ref")}


async def home_rotation(start, *, insights=False, count=None, view_mode=None):
    import asyncio
    import FPL_VORTEX_9_1_0 as vortex
    boot, fixtures = await asyncio.gather(vortex.bootstrap(), vortex.fixtures())
    _, teams = vortex.maps(boot)
    mode_name = view_mode or ('insights' if insights else 'rolling')
    horizon = (count or 10) if mode_name == 'insights' else (count or 6)
    payload,verified=await _canonical_payload(boot,fixtures,teams,start,horizon)
    return render_rotation(payload,fixtures,teams,start,canonical_verified=verified,insights=insights,count=horizon,view_mode=mode_name)


async def home_match_forecast(gameweek):
    import asyncio
    import FPL_VORTEX_9_1_0 as vortex
    from fpl_fdr.render import metric_band, metric_text

    boot, fixtures = await asyncio.gather(vortex.bootstrap(), vortex.fixtures())
    _, teams = vortex.maps(boot)
    payload, rows = await _canonical_payload(boot, fixtures, teams, gameweek, 1)
    metrics = (("fdr", "overall_fdr"), ("goals", "projected_goals"), ("cs", "cs_probability"))
    matches = {}
    for (fixture_id, team_id), row in rows.items():
        sides = matches.setdefault(fixture_id, {})
        sides[team_id] = {
            metric: {"text": metric_text(metric, row[field]), "band": metric_band(metric, row[field])}
            for metric, field in metrics
        }
    return {"gameweek": gameweek, "matches": matches, "source": payload["source"],
            "as_of": payload["as_of_utc"]}


async def _canonical_payload(boot, fixtures, teams, start, horizon, *, include_supplemental=False):
    import asyncio
    from vortex_math_site import fixture_rows
    from vortex_math_bridge import SOURCE_NAME, current_team_edition
    try:
        edition=await asyncio.to_thread(current_team_edition,boot,fixtures)
    except Exception:
        edition=await asyncio.to_thread(site_fdr.bundled_team_edition,boot,fixtures)
    horizon=min(horizon,39-start)
    index=fixture_rows(edition,fixtures,teams,start,horizon)
    byid={f['id']:f for f in fixtures}
    goals_by_side = {(row['fixture_id'], tid): row['xg']
                     for tid, weeks in index.items() for week in weeks for row in week}
    rows=[]
    for tid,weeks in index.items():
        for week in weeks:
            for r in week:
                rows.append({'fixture_id':r['fixture_id'],'gameweek':r['gw'],'team_id':tid,
                    'opponent_id':r['opp'],'venue':'H' if r['home'] else 'A','kickoff':byid[r['fixture_id']]['kickoff_time'],
                    'attack_fdr':r['attack_fdr'],'defence_fdr':r['defence_fdr'],'overall_fdr':r['overall_fdr'],
                    'projected_goals':r['xg'],
                    'projected_goals_against':goals_by_side[r['fixture_id'], r['opp']],
                    'win_probability':r['win_probability'],'draw_probability':r['draw_probability'],
                    'loss_probability':r['loss_probability'],'cs_probability':r['cs_probability'],
                    'status':'current research forecast','started':False,'finished':False})
    verified={(r['fixture_id'],r['team_id']):r for r in rows}
    data={'as_of_utc':edition.calculated_at,'source':SOURCE_NAME,'source_ref':edition.source_ref,
          'rows':rows,'teams':list(teams.values()),
          'events':boot.get('events',[])}
    # Supplemental cup/European schedule is observational, not a competing
    # forecast. Preserve it where independently fresh; never use its FDR rows.
    if include_supplemental:
        import time as _time
        cache_key = (
            min((r.get('kickoff') or '') for r in rows if r.get('kickoff'))[:10] if rows else '',
            max((r.get('kickoff') or '') for r in rows if r.get('kickoff'))[:10] if rows else '',
        )
        sup_cache = getattr(_canonical_payload, '_sup_cache', None)
        if sup_cache is None:
            sup_cache = {}
            _canonical_payload._sup_cache = sup_cache
        cached_sup = sup_cache.get(cache_key)
        if cached_sup and (_time.monotonic() - cached_sup[0]) < 300.0:
            data['supplemental_schedule'] = cached_sup[1]
            return data, verified

        events = []
        coverage = []

        async def _get_remote():
            try:
                return await asyncio.wait_for(asyncio.to_thread(site_fdr._remote_payload), timeout=8.0)
            except Exception:
                return {}

        async def _get_espn():
            kickoffs = [instant(r['kickoff']) for r in rows if r.get('kickoff')]
            if not kickoffs:
                return []
            span_start = min(kickoffs) - timedelta(days=5)
            span_end = max(kickoffs) + timedelta(days=5)
            try:
                return await asyncio.wait_for(
                    asyncio.to_thread(fetch_espn_competitions, list(teams.values()), span_start, span_end),
                    timeout=10.0,
                )
            except Exception:
                return []

        extras, live_events = await asyncio.gather(_get_remote(), _get_espn())
        if isinstance(extras, dict):
            rem_sched = extras.get('supplemental_schedule')
            if isinstance(rem_sched, dict):
                events.extend(rem_sched.get('events') or [])
                coverage.extend(rem_sched.get('complete_club_coverage') or [])
        if isinstance(live_events, list):
            events.extend(live_events)

        deduped = []
        seen_keys = set()
        for ev in events:
            key = (tuple(ev.get('team_codes') or ()), str(ev.get('start_utc', ''))[:10], ev.get('type'), ev.get('competition_code'))
            if key not in seen_keys:
                seen_keys.add(key)
                deduped.append(ev)
        sup_doc = {
            'as_of_utc': datetime.now(timezone.utc).isoformat(),
            'events': deduped,
            'complete_club_coverage': coverage,
        }
        if deduped:
            if len(sup_cache) > 8:
                sup_cache.pop(next(iter(sup_cache)), None)
            sup_cache[cache_key] = (_time.monotonic(), sup_doc)
            _canonical_payload._last_good_sup = sup_doc
            data['supplemental_schedule'] = sup_doc
        else:
            last_good = getattr(_canonical_payload, '_last_good_sup', None)
            data['supplemental_schedule'] = last_good if last_good else sup_doc
    return data,verified
