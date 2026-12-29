"""Website presentation adapter for the canonical Vortex Math edition.

No forecast formula or alternate model lives here. Missing values stay null;
decision inputs are filtered or explicitly blocked before calling optimizers.
"""
from __future__ import annotations

from math import fsum, isfinite
from vortex_math_bridge import (
    current_candidate,
    EditionUnavailable,
    SOURCE_NAME,
    horizon_availability_schedule,
    overlay_availability_factor,
    overlay_live_availability,
)


def available(value):
    return type(value) in (float, int) and isfinite(value)


def coherent_minute_events(fixture):
    """Moment feasibility only: diagnose upstream disagreement without recalculation."""
    m, a, b = (fixture.get(k) for k in ("xmins","appearance_probability","sixty_probability"))
    return (all(available(v) for v in (m,a,b)) and 0<=m<=90 and 0<=a<=1 and 0<=b<=1
            and b<=a+1e-12  # summing 60+ bins can exceed P(play) by a few ulps
            and a+59*b-1e-8<=m<=59*a+31*b+1e-8)


def fixture_rows(edition, fixtures, teams, start, horizon):
    """Map Vortex Math team-side records onto official fixture identities."""
    rows={tid:[[] for _ in range(horizon)] for tid in teams}
    if edition is None:
        raise EditionUnavailable("No canonical team edition")
    for tid in teams:
        for offset in range(horizon):
            gw=start+offset
            if gw<edition.gameweek or gw>38:
                raise EditionUnavailable("Requested window outside current edition",code="STALE_EDITION",source_ref=edition.source_ref)
            for item in edition.team_rows(tid,gw):
                odds=item["odds"]
                side="home" if item["home"] else "away"
                rows[tid][offset].append(dict(fixture_id=item["fixture_id"],gw=gw,
                    opp=item["opponent_id"],opp_short=teams[item["opponent_id"]]["short_name"],home=item["home"],
                    fdr=item["overall_fdr"],attack_fdr=item["attack_fdr"],defence_fdr=item["defence_fdr"],
                    overall_fdr=item["overall_fdr"],xg=item["projected_goals"],cs_probability=item["clean_sheet_probability"],
                    win_probability=odds[side+"_win_probability"],
                    draw_probability=odds["draw_probability"],
                    loss_probability=odds[("away" if item["home"] else "home")+"_win_probability"],
                    source=SOURCE_NAME,source_ref=edition.source_ref))
    expected={(f["id"],f[side]) for f in fixtures if f.get("event") is not None and
        start<=f["event"]<start+horizon and not f.get("started") and not f.get("finished")
        for side in ("team_h","team_a")}
    observed_rows=[(r["fixture_id"],tid) for tid,weeks in rows.items() for week in weeks for r in week]
    observed=set(observed_rows)
    if len(observed_rows)!=len(observed) or expected!=observed:
        raise EditionUnavailable("Missing team fixture context",code="FIXTURE_CHANGED",source_ref=edition.source_ref)
    return rows


def project_window(edition, player_id, team_id, start, horizon, teams, *, minutes_override=None, diagnostic=None, live_player=None, event_deadlines=None, now=None):
    """Retain raw canonical precision and distinguish blank from pending."""
    avail_schedule = (
        horizon_availability_schedule(live_player, start, horizon, event_deadlines=event_deadlines, now=now)
        if live_player is not None and minutes_override is None
        else None
    )
    weeks=[]
    for offset in range(horizon):
        gw=start+offset
        if edition is None:
            rows=dict(coverage="pending",xpts=None,xmins=None,expected_goals=None,expected_assists=None,
                      fixtures=[],diagnostics=[diagnostic] if diagnostic else [])
            team_rows={}
        else:
            rows=edition.project(player_id,gw,minutes_override=minutes_override)
            team_rows={r["fixture_id"]:r for r in edition.team_rows(team_id,gw)}
        items=[]
        for model in rows["fixtures"]:
            team=team_rows[model["fixture_id"]]
            odds=team["odds"];side="home" if team["home"] else "away"
            items.append(dict(model,minute_events_coherent=coherent_minute_events(model),gw=gw,opp=team["opponent_id"],opp_short=teams[team["opponent_id"]]["short_name"],
                home=team["home"],fdr=team["overall_fdr"],attack_fdr=team["attack_fdr"],defence_fdr=team["defence_fdr"],
                overall_fdr=team["overall_fdr"],xg=team["projected_goals"],cs_probability=team["clean_sheet_probability"],
                win_probability=odds[side+"_win_probability"],source=SOURCE_NAME,source_ref=edition.source_ref,
                components={"appearance":model["appearance_points"],"goals":model["goal_points"],
                    "assists":model["assist_points"],"clean_sheet":model["clean_sheet_points"],
                    "saves":model["save_points"],"bonus":model["bonus_points"],
                    "def_contrib":model["defcon_points"],"discipline":model["discipline_points"],
                    "p_play":model["appearance_probability"],"cs_prob":model["clean_sheet_probability"],
                    "adjustments_in_xpts":model["adjustments_in_xpts"]}))
        extra={}
        published=(getattr(edition, "published_rows", None) or {}).get((player_id, gw)) if edition and minutes_override is None else None
        for key in ("minutes_bins","p_min_0","p_min_1_59","p_min_60_89","p_min_90",
                    "congestion_factor","rest_days","congestion_flags","set_piece_role",
                    "price_change_signal","p_appear","appearance_probability","sixty_probability",
                    "sixty_minute_probability"):
            if published and published.get(key) is not None:
                extra[key]=published[key]
            elif key in rows and rows.get(key) is not None:
                extra[key]=rows[key]
            elif items and items[0].get(key) is not None:
                extra[key]=items[0][key]
        scenarios=None
        doc=getattr(edition, "scenarios", None) if edition else None
        if minutes_override is None and doc and doc.get("start_gameweek")==gw:
            packed=[]
            for scenario in doc.get("scenarios") or []:
                item=(scenario.get("players") or {}).get(str(player_id))
                if not isinstance(item, dict) or item.get("minutes") is None or item.get("points") is None:
                    packed=None
                    break
                packed.append({"minutes": item["minutes"], "points": item["points"], "weight": scenario["weight"],
                               "scenario_id": scenario.get("scenario_id")})
            scenarios=packed
        week=dict(gw=gw,coverage=rows["coverage"],xpts=rows["xpts"],xmins=rows["xmins"],
            expected_goals=rows["expected_goals"],expected_assists=rows["expected_assists"],fixtures=items,
            joint_minute_risk_available=bool(scenarios),minute_event_violations=sum(not f["minute_events_coherent"] for f in items),
            diagnostics=rows.get("diagnostics",[]), scenarios=scenarios, **extra)
        if avail_schedule is not None:
            w_spec=avail_schedule["weeks"][offset]
            af=w_spec["factor"]
            if af is not None and af < 0.9999:
                if offset==0:
                    week=overlay_live_availability(week, live_player)
                    if week.get("live_availability_overlay") is None:
                        week=overlay_availability_factor(week, af, reason=w_spec["source"])
                else:
                    overlay_kind = "ruled_out" if af <= 0.0 else w_spec["source"]
                    week=overlay_availability_factor(week, af, reason=overlay_kind)
                items=week.get("fixtures") or items
                for fixture in items:
                    fixture["minute_events_coherent"]=coherent_minute_events(fixture)
                week["minute_event_violations"]=sum(not f["minute_events_coherent"] for f in items)
                week["fixtures"]=items
            week["availability_factor"]=1.0 if af is None else round(float(af), 3)
            week["availability_source"]=w_spec["source"]
            week["availability_note"]=w_spec["note"]
            if offset==0 and edition is not None and getattr(edition, "stale_diagnostic", None):
                week["diagnostics"]=list(week.get("diagnostics") or [])+[edition.stale_diagnostic]
        elif minutes_override is not None:
            week["availability_factor"]=round(max(0.0, min(1.0, float(minutes_override)/90.0)), 3)
            week["availability_source"]="manual_override"
            week["availability_note"]=f"Manual xMins override ({int(round(float(minutes_override)))}')"
        weeks.append(week)
    first=weeks[0]
    pending=any(w["coverage"]=="pending" for w in weeks)
    confidences=[f["minutes_confidence"] for f in first["fixtures"]]
    conf=confidences[0] if confidences and len(set(confidences))==1 else ("mixed" if confidences else first["coverage"])
    if minutes_override is not None:
        avail_summary={
            "is_affected": True,
            "source": "manual_override",
            "status": (live_player or {}).get("status") or "a",
            "chance": _chance_val(live_player) if live_player else None,
            "override_minutes": int(round(float(minutes_override))),
            "return_gw": None,
            "return_date": None,
            "note": f"Manual xMins {int(round(float(minutes_override)))}'",
            "factors": [w.get("availability_factor", 1.0) for w in weeks],
        }
    elif avail_schedule is not None:
        avail_summary={
            "is_affected": bool(avail_schedule["is_affected"]),
            "source": avail_schedule["source"],
            "status": avail_schedule["status"],
            "chance": avail_schedule["chance"],
            "return_gw": avail_schedule["return_gw"],
            "return_date": avail_schedule["return_date"],
            "note": avail_schedule["note"],
            "factors": [w.get("availability_factor", 1.0) for w in weeks],
        }
    else:
        avail_summary=None
    return dict(weeks=weeks,next_xpts=first["xpts"],xmins=first["xmins"],xmins_confidence=conf,
        horizon_xpts=None if pending else fsum(w["xpts"] for w in weeks),
        forecast_coverage="pending" if pending else "complete",forecast_source=SOURCE_NAME,
        xpts_model=SOURCE_NAME,forecast_at=edition.calculated_at if edition else None,
        source_ref=edition.source_ref if edition else None,
        availability_summary=avail_summary,
        diagnostics=([edition.stale_diagnostic] if edition is not None and getattr(edition, "stale_diagnostic", None) else [])+[d for w in weeks for d in w["diagnostics"]],
        scenario="manual_minutes" if minutes_override is not None else "canonical",
        original_xpts=first["xpts"],original_xmins=first["xmins"],original_haul=None,original_confidence=None)


def _chance_val(player):
    if not isinstance(player, dict):
        return None
    val = player.get("chance_of_playing_next_round", player.get("chance"))
    try:
        return None if val is None or val == "" else float(val)
    except (TypeError, ValueError):
        return None


def decision_ready(player, indices):
    weeks=player.get("weeks",[])
    for i in indices:
        if not (0<=i<len(weeks) and weeks[i].get("coverage") in ("complete","blank") and
                available(weeks[i].get("xpts")) and available(weeks[i].get("xmins")) and
                weeks[i]["xmins"]>=0 and (weeks[i]["coverage"]!="blank" or
                (weeks[i]["xpts"]==0 and weeks[i]["xmins"]==0))):
            return False
        week=weeks[i]
        if week.get("coverage")=="blank":
            continue
        fixtures=week.get("fixtures") or []
        if week.get("minute_event_violations"):
            return False
        if any(not coherent_minute_events(fixture) for fixture in fixtures):
            return False
    return True


def decision_pool(pool, indices, *, required=()):
    indices=tuple(indices)
    ids=[p["id"] for p in pool]
    if len(ids)!=len(set(ids)):
        raise EditionUnavailable("Duplicate player identity in decision input",code="ROSTER_CHANGED")
    eligible=[p for p in pool if decision_ready(p,indices)]
    eligible_ids={p["id"] for p in eligible}
    if not eligible and pool and indices:
        # Preserve a shared upstream blocker instead of making unsettled
        # history look like an isolated player-coverage problem.
        diagnostics = [
            (note.get("code"), note.get("source_ref"))
            for p in pool for i in indices if 0 <= i < len(p.get("weeks", []))
            for note in (p["weeks"][i].get("diagnostics") or [{}])
        ]
        if len(diagnostics) == len(pool) * len(indices) and len(set(diagnostics)) == 1:
            code, ref = diagnostics[0]
            if code == "HISTORY_PENDING":
                raise EditionUnavailable("Required gameweek history is unsettled", code=code, source_ref=ref)
    if not eligible or not set(required).issubset(eligible_ids):
        raise EditionUnavailable("DATA NOTE: FPL Data predictions unavailable for required players",
                                 code="COVERAGE_GAP")
    return eligible
