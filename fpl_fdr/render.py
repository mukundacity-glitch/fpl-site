"""One HTML renderer for interactive sheets and exact 1920×1080 PNG exports."""
from __future__ import annotations

import csv
import html
import json
import os
from pathlib import Path
from statistics import mean
from decimal import Decimal, ROUND_HALF_DOWN
from datetime import timedelta
from .schedule import instant



SOCIAL_MARKS = {
    "x": '<path d="M18.9 2H22l-6.8 7.8L23.2 22h-6.3L12 14.6 5.5 22H2.3l7.9-9L.8 2h6.5l4.5 6.8L18.9 2Zm-1.1 18h1.8L6.3 3.9H4.4L17.8 20Z"/>',
    "youtube": '<path d="M23.5 6.2a3 3 0 0 0-2.1-2.1C19.5 3.6 12 3.6 12 3.6s-7.5 0-9.4.5A3 3 0 0 0 .5 6.2 31 31 0 0 0 0 12a31 31 0 0 0 .5 5.8 3 3 0 0 0 2.1 2.1c1.9.5 9.4.5 9.4.5s7.5 0 9.4-.5a3 3 0 0 0 2.1-2.1A31 31 0 0 0 24 12a31 31 0 0 0-.5-5.8ZM9.6 15.6V8.4l6.3 3.6-6.3 3.6Z"/>',
    "instagram": '<rect x="3" y="3" width="18" height="18" rx="5" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="12" r="4" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="17.5" cy="6.5" r="1.2"/>'
}


def aggregate(rows: list[dict], weeks: list[int], mode: str = "overall") -> dict:
    """Average FDR/CS per fixture, goals per gameweek including real blank zeros."""
    return {"fdr": mean(r[mode + "_fdr"] for r in rows) if rows else None,
            "goals": sum(r["projected_goals"] for r in rows) / len(weeks),
            "cs": mean(r["cs_probability"] for r in rows) if rows else None}


def rating(row: dict, mode: str) -> float | None:
    """Official ratings may be missing; do not silently substitute VORTEX."""
    return row.get('official_fdr') if mode == 'official' else row.get(mode + '_fdr')


def ordered_teams(payload: dict, weeks: list[int], kind: str, mode: str = 'overall') -> list[dict]:
    """Sort on remaining fixtures for the season map; blanks remain undefined."""
    from .views import eligible
    def key(team):
        values = [rating(r,mode) for r in eligible(payload['rows'],kind) if r['team_id']==team['id'] and (kind=='season' or r['gameweek'] in weeks) and rating(r,mode) is not None]
        if kind in ('cs','goals'):
            rows = [r for r in payload['rows'] if r['team_id']==team['id'] and r['gameweek'] in weeks]
            score = mean(r['cs_probability' if kind=='cs' else 'projected_goals'] for r in rows) if rows else 0
            return (not rows, -score, team['name'])
        return (not values, mean(values) if values else 0, team['name'])
    return sorted(payload['teams'], key=key)


def rounded_metric(metric, value):
    """Display precision first; exact halfway values round to the lower number."""
    if value is None:
        return None
    d = Decimal(str(value))
    if metric == 'cs':
        return (d * 100).quantize(Decimal('1'), rounding=ROUND_HALF_DOWN)
    return d.quantize(Decimal('.1' if metric == 'fdr' else '.01'), rounding=ROUND_HALF_DOWN)


def metric_band(metric, value):
    v = rounded_metric(metric, value)
    if v is None:
        return 'unknown'
    if metric == 'fdr':
        return 'green' if v <= Decimal('2.6') else 'cyan' if v <= Decimal('3.5') else 'grey' if v <= Decimal('4.0') else 'red'
    if metric == 'goals':
        # The specified 1.01–1.09 gap stays in the lower numerical grey band.
        return 'green' if v > Decimal('1.50') else 'cyan' if v >= Decimal('1.10') else 'grey' if v >= Decimal('.61') else 'red'
    if metric == 'cs':
        return 'green' if v > 40 else 'cyan' if v >= 29 else 'grey' if v >= 16 else 'red'
    raise ValueError(metric)


def metric_text(metric, value):
    v = rounded_metric(metric, value)
    return '—' if v is None else str(v) + ('%' if metric == 'cs' else '')


def fixture_cell(row: dict, mode: str, config: dict, schedule: bool = False, kind: str = 'rolling') -> str:
    """Opponent, explicit venue and number carry meaning independently of colour."""
    value = rating(row, mode)
    metric = 'cs' if kind == 'cs' else 'goals' if kind == 'goals' else 'fdr'
    shown_value = row['cs_probability'] if metric == 'cs' else row['projected_goals'] if metric == 'goals' else value
    colour = metric_band(metric, shown_value)
    if kind == 'favourable' and colour not in ('green', 'cyan'):
        colour = 'muted-fixture'
    label = f"{row['opponent']} [{row['venue']}]" if kind not in ('season','rolling-fdr') else f"{row['opponent']}[{row['venue']}]"
    tooltip = f"{row['team']} vs {row['opponent']} · venue {row['venue']} · VORTEX A {row['attack_fdr']:g} / D {row['defence_fdr']:g} / overall {row['overall_fdr']:g} · Official {row.get('official_fdr') or 'unknown'} · xG {row['projected_goals']:.2f} for / {row['projected_goals_against']:.2f} against · W/D/L {row['win_probability']:.0%}/{row['draw_probability']:.0%}/{row['loss_probability']:.0%} · CS {row['cs_probability']:.0%} · {row['status']} · {row.get('rest_basis','unknown')}"
    if row.get('finished'):
        tooltip += f" · FT {row.get('actual_goals_for','?')}–{row.get('actual_goals_against','?')}"
    if kind == 'rolling-fdr-only':
        tooltip = f"{row['team']} vs {row['opponent']} · venue {row['venue']} · VORTEX A {row['attack_fdr']:g} / D {row['defence_fdr']:g} / overall {row['overall_fdr']:g} · Official {row.get('official_fdr') or 'unknown'} · xG {row['projected_goals']:.2f} for / {row['projected_goals_against']:.2f} against · CS {row['cs_probability']:.0%}"
        label = f"{row['opponent']}[{row['venue']}]"
        return (
            f'<button class="fixture fdr-only-card {colour}{" played" if row.get("finished") else ""}" '
            f'data-tip="{html.escape(tooltip, quote=True)}" aria-label="{html.escape(tooltip, quote=True)}">'
            f'<b>{html.escape(label)}</b><span class="fdr-sep" aria-hidden="true">-</span><span class="fdr-value">{metric_text("fdr", shown_value)}</span></button>'
        )
    content = f'<b>{html.escape(label)}</b><span class="fdr-value">{metric_text(metric, shown_value)}</span>'
    if kind == 'rolling':
        content += f'<span class="stack-metric {metric_band("cs", row["cs_probability"])}">{metric_text("cs", row["cs_probability"])}</span>'
        content += f'<span class="stack-metric {metric_band("goals", row["projected_goals"])}">{metric_text("goals", row["projected_goals"])}</span>'
    if kind == 'season':
        content += '<span class="season-metrics">' + f'<span class="{metric_band("goals", row["projected_goals"])}">{metric_text("goals", row["projected_goals"])}</span><span class="{metric_band("cs", row["cs_probability"])}">{metric_text("cs", row["cs_probability"])}</span></span>'
    if row.get('finished') and kind not in ('rolling', 'season', 'rolling-fdr'):
        content += f'<small>FT {row.get("actual_goals_for","?")}–{row.get("actual_goals_against","?")}</small>'
    if schedule:
        date = (row.get('kickoff') or '')
        content += f'<small>{date[8:10]}/{date[5:7]} {date[11:16]} UTC</small>' if date else '<small>DATE TBC</small>'
        days = row.get('rest_days')
        text = 'REST ?' if days is None else f'{days:.2f}d · ' + ('ALL CLUB' if row['rest_basis']=='all club competitions' else 'PL / KNOWN')
        content += f'<small class="{"risk" if row.get("short_rest") else "rest"}">{text}' + (' · &lt;3d RISK' if row.get('short_rest') else '') + '</small>'
        for event in row.get('schedule_events',[]):
            tip = f"{event['type']}: {event.get('opponent','window')} · {event['start_utc']} · {event['source']}"
            content += f'<small class="event" data-type="{event["type"]}" title="{html.escape(tip,quote=True)}">{html.escape(event["type"])} {event["start_utc"][8:10]}/{event["start_utc"][5:7]} {html.escape(event.get("opponent", ""))} {html.escape(event.get("venue",""))}</small>'
    return f'<button class="fixture {colour}{" played" if row.get("finished") else ""}" data-tip="{html.escape(tooltip,quote=True)}" aria-label="{html.escape(tooltip,quote=True)}">{content}</button>'


def rolling_table(payload, weeks, assets, config, mode, interactive=False):
    """Eight-GW broadcast board: separate FDR, goals and CS columns per week."""
    from .views import next_gameweek
    current = next_gameweek(payload)
    if interactive:
        w_club = 1.65
        w_fdr, w_xg, w_cs = 1.85, 0.95, 0.95
        w_avg_xg, w_avg_cs, w_avg_fdr = 1.05, 1.05, 1.10
        total_w = w_club + len(weeks) * (w_fdr + w_xg + w_cs) + w_avg_xg + w_avg_cs + w_avg_fdr
        pct = lambda w: f'{w / total_w * 100:.2f}%'
        colgroup = (
            '<colgroup>'
            f'<col class="col-club" style="width:{pct(w_club)}">'
            + ''.join(
                f'<col class="col-fdr" style="width:{pct(w_fdr)}">'
                f'<col class="col-xg" style="width:{pct(w_xg)}">'
                f'<col class="col-cs" style="width:{pct(w_cs)}">'
                for _ in weeks
            )
            + f'<col class="col-avg" style="width:{pct(w_avg_xg)}">'
            + f'<col class="col-avg" style="width:{pct(w_avg_cs)}">'
            + f'<col class="col-avg-fdr" style="width:{pct(w_avg_fdr)}">'
            + '</colgroup>'
        )
    else:
        colgroup = ''

    club_label = '<button type="button" data-sort="name" aria-label="Sort by club name">Club</button>' if interactive else f'RANK / CLUB / {len(payload["teams"])}'
    head = f'<thead><tr><th rowspan="2" scope="col" class="team">{club_label}</th>'
    for week in weeks:
        group = f' scope="colgroup" data-rotation-group="{week}"' if interactive else ''
        label = (f'<button type="button" data-sort="fdr{week}" aria-label="Sort by gameweek {week} FDR">GW {week}</button>'
                 if interactive else f'GW{week}')
        head += f'<th colspan="3" class="gw-head {"current" if week==current else ""}"{group}>{label}</th>'
    if interactive:
        head += ''.join(
            f'<th class="avg{" summary-start" if key=="goals" else ""}{" avg-fdr-head" if key=="fdr" else " avg-plain-head"}" scope="col" rowspan="2" data-rotation-group="summary">'
            f'<button type="button" data-sort="{key}">{label}</button></th>'
            for key, label in (("goals", "Avg<br>xG"), ("cs", "Avg<br>CS%"), ("fdr", "Avg<br>FDR"))
        ) + '</tr><tr>'
        head += ''.join(
            f'<th scope="col" class="{"gw-start col-fdr-h" if key=="fdr" else "col-xg-h" if key=="goals" else "col-cs-h"}" data-rotation-group="{week}">'
            f'<button type="button" data-sort="{key}{week}">{label}</button></th>'
            for week in weeks
            for key, label in (("fdr", "FDR"), ("goals", "xG"), ("cs", "CS%"))
        )
    else:
        head += '<th class="avg summary-start" rowspan="2">AVG<br>FDR</th><th class="avg" rowspan="2">Σ<br>GOALS</th><th class="avg" rowspan="2">AVG<br>CS %</th></tr><tr>'
        head += ''.join('<th class="gw-start">FDR</th><th>PROJ<br>GOALS</th><th>CS<br>ODDS %</th>' for _ in weeks)
    head += '</tr></thead><tbody>'
    body = []
    for team in ordered_teams(payload,weeks,'rolling',mode):
        rows = [r for r in payload['rows'] if r['team_id']==team['id'] and r['gameweek'] in weeks]
        values = [rating(r,mode) for r in rows if rating(r,mode) is not None]
        avg = mean(values) if values else None
        goals = sum(r['projected_goals'] for r in rows) if rows else None
        avg_goals = mean(r['projected_goals'] for r in rows) if rows else None
        cs = mean(r['cs_probability'] for r in rows) if rows else None
        badge = assets['badges'].get(str(team['id']))
        logo = f'<img src="{badge}" alt="">' if badge else ''
        sort_attrs = ""
        if interactive:
            for week in weeks:
                games = [r for r in rows if r["gameweek"] == week]
                ratings = [rating(r,mode) for r in games if rating(r,mode) is not None]
                for key, value in (("fdr",mean(ratings) if ratings else None),
                                   ("goals",mean(r["projected_goals"] for r in games) if games else None),
                                   ("cs",mean(r["cs_probability"] for r in games) if games else None)):
                    sort_attrs += f' data-{key}{week}="{value if value is not None else ""}"'
        goals_attr = (avg_goals if interactive else goals)
        short_code = (team.get("short_name") or team["name"][:3]).upper()
        club_cell = (
            f'<th class="team" scope="row" title="{html.escape(team["name"],quote=True)}">{logo}<span>{html.escape(short_code)}</span></th>'
            if interactive else
            f'<th class="team" scope="row"><span class="rank" aria-hidden="true"></span>{logo}<span>{html.escape(team["name"])}</span></th>'
        )
        line = (
            f'<tr data-team="{team["id"]}" data-name="{html.escape(team["name"],quote=True)}" '
            f'data-fdr="{avg if avg is not None else ("" if interactive else 99)}" '
            f'data-goals="{goals_attr if goals_attr is not None else ("" if interactive else -1)}" '
            f'data-cs="{cs if cs is not None else ("" if interactive else -1)}"{sort_attrs}>'
            f'{club_cell}'
        )
        for week in weeks:
            group = f' data-rotation-group="{week}"' if interactive else ''
            games = sorted((r for r in rows if r['gameweek']==week),key=lambda r:r.get('kickoff') or '')
            if not games:
                cal = next((c for c in payload.get('calendar',[]) if c['team_id']==team['id'] and c['gameweek']==week),{})
                label = ('-' if interactive else 'BLANK') if not cal.get('unassigned_fixture_ids') else 'TBC'
                line += f'<td colspan="3" class="blank gw-start {label.lower() if label!="-" else "dash"}"{group}>{label}</td>'
                continue
            n = len(games)
            fdr_kind = 'rolling-fdr-only' if interactive else 'rolling-fdr'
            line += f'<td class="rolling-metric gw-start col-fdr-cell" data-count="{n}"{group}>' + ''.join(fixture_cell(r,mode,config,kind=fdr_kind) for r in games) + '</td>'
            for metric, key in (('goals','projected_goals'),('cs','cs_probability')):
                if interactive:
                    line += f'<td class="rolling-metric" data-count="{n}"{group}>' + ''.join(f'<span class="number metric-plain">{metric_text(metric,r[key])}</span>' for r in games) + '</td>'
                else:
                    line += f'<td class="rolling-metric" data-count="{n}"{group}>' + ''.join(f'<span class="number {metric_band(metric,r[key])}">{metric_text(metric,r[key])}</span>' for r in games) + '</td>'
        if interactive:
            summaries = (('goals', avg_goals, None), ('cs', cs, None), ('fdr', avg, metric_band('fdr', avg)))
            for index, (metric, value, band_cls) in enumerate(summaries):
                extra_cls = f'avg-fdr {band_cls}' if band_cls else 'avg-plain'
                line += f'<td class="avg {"summary-start " if index==0 else ""}{extra_cls}" data-rotation-group="summary">{metric_text(metric, value)}</td>'
        else:
            summaries = (('fdr',avg,avg),('goals',goals,avg_goals),('cs',cs,cs))
            for index,(metric,value,band_value) in enumerate(summaries):
                line += f'<td class="avg {"summary-start" if index==0 else ""} {metric_band(metric,band_value)}">{metric_text(metric,value)}</td>'
        body.append(line+'</tr>')
    return '<table class="rolling-grid' + (' vxDetailGrid' if interactive else '') + '">' + colgroup + head + ''.join(body) + '</tbody></table>'


def insights_table(payload, weeks, assets):
    """One column per week with Drive/fpl_fdr-style cards, sortable subheadings, and Average last."""
    captions = (("goals", "xG"), ("cs", "CS%"), ("fdr", "FDR"))
    metric_titles = {"fdr": "Fixture difficulty", "goals": "Projected goals", "cs": "Clean-sheet odds"}

    head_top = '<th rowspan="2" scope="col" class="team"><button type="button" data-sort="name" aria-label="Sort by club name">Club</button></th>' + ''.join(
        f'<th scope="col" data-rotation-group="{week}"><button type="button" data-sort="fdr{week}" '
        f'aria-label="Sort by gameweek {week} difficulty">GW {week}</button></th>' for week in weeks
    )
    head_top += '<th scope="col" colspan="3" class="avg summary-start" data-rotation-group="summary">Average</th>'
    head_sub = ''.join(
        f'<th scope="col" class="vxSubHead" data-rotation-group="{week}">'
        f'<div class="vxSubSortBar">'
        f'<button type="button" data-sort="fdr{week}" aria-label="Sort GW {week} by FDR">FDR</button>'
        f'<button type="button" data-sort="goals{week}" aria-label="Sort GW {week} by projected goals">xG</button>'
        f'<button type="button" data-sort="cs{week}" aria-label="Sort GW {week} by clean-sheet odds">CS</button>'
        f'</div></th>'
        for week in weeks
    ) + ''.join(
        f'<th scope="col" class="avg vxSubAvg{" summary-start" if key=="goals" else ""}" data-rotation-group="summary">'
        f'<button type="button" data-sort="{key}" aria-label="Sort by average {metric_titles[key].lower()}">{label}</button></th>'
        for key, label in captions
    )

    index = {}
    for row in payload["rows"]:
        index.setdefault((row["team_id"], row["gameweek"]), []).append(row)
    body = []
    for team in ordered_teams(payload, weeks, "rolling"):
        tid, name = team["id"], html.escape(team["name"], quote=True)
        window = {week: sorted(index.get((tid, week), []), key=lambda row: row["kickoff"] or "") for week in weeks}
        fixtures = [row for games in window.values() for row in games]
        avg = aggregate(fixtures, weeks) if fixtures else {k: None for k, _ in captions}
        attrs = ''.join(f' data-{key}="{avg[key] if avg[key] is not None else ""}"' for key, _ in captions)
        for week, games in window.items():
            fdr_w = mean(r["overall_fdr"] for r in games) if games else None
            goals_w = sum(r["projected_goals"] for r in games) if games else None
            cs_w = mean(r["cs_probability"] for r in games) if games else None
            attrs += (
                f' data-fdr{week}="{fdr_w if fdr_w is not None else ""}"'
                f' data-goals{week}="{goals_w if goals_w is not None else ""}"'
                f' data-cs{week}="{cs_w if cs_w is not None else ""}"'
            )
        badge = assets["badges"].get(str(tid))
        logo = f'<img src="{html.escape(badge, quote=True)}" alt="" loading="lazy">' if badge else ""
        parts = [f'<tr data-team="{tid}" data-name="{name}"{attrs}><th scope="row" class="team"><span class="rank" aria-hidden="true"></span>{logo}<span>{name}</span></th>']
        for week, games in window.items():
            cells = ''.join(
                f'<div class="vxFxCard">'
                f'<div class="vxFxTop {metric_band("fdr", r["overall_fdr"])}" title="{html.escape(r["team"], quote=True)} vs {html.escape(r["opponent"], quote=True)} ({html.escape(r["venue"])}) · FDR {metric_text("fdr", r["overall_fdr"])} · xG {metric_text("goals", r["projected_goals"])} · CS {metric_text("cs", r["cs_probability"])}">'
                f'<b>{html.escape(r["opponent"])} [{html.escape(r["venue"])}]</b>'
                f'<span class="vxFxFdr">{metric_text("fdr", r["overall_fdr"])}</span>'
                f'</div>'
                f'<div class="vxFxSub">'
                f'<span class="{metric_band("goals", r["projected_goals"])}" aria-label="Projected goals {metric_text("goals", r["projected_goals"])}">{metric_text("goals", r["projected_goals"])}</span>'
                f'<span class="{metric_band("cs", r["cs_probability"])}" aria-label="Clean-sheet odds {metric_text("cs", r["cs_probability"])}">{metric_text("cs", r["cs_probability"])}</span>'
                f'</div></div>'
                for r in games
            )
            parts.append(f'<td data-rotation-group="{week}">' + (cells or '<span class="vxBoardBlank">—</span>') + '</td>')
        for key, _ in captions:
            val = avg.get(key)
            parts.append(f'<td class="avg{" summary-start" if key=="goals" else ""} {metric_band(key, val)}" data-rotation-group="summary">{metric_text(key, val)}</td>')
        body.append(''.join(parts) + '</tr>')
    return '<table class="rolling-grid vxTenWeekGrid"><thead><tr>' + head_top + '</tr><tr>' + head_sub + '</tr></thead><tbody>' + ''.join(body) + '</tbody></table>'


def average_table(payload, weeks, assets, mode='overall'):
    """Easy Fixtures view sorted by most green fixtures in the window, with FDR, xG and CS% columns."""
    index = {}
    for row in payload["rows"]:
        index.setdefault((row["team_id"], row["gameweek"]), []).append(row)

    head = (
        '<thead><tr>'
        '<th rowspan="2" scope="col" class="team"><button type="button" data-sort="name" aria-label="Sort by club name">Club</button></th>'
        '<th rowspan="2" scope="col" class="tier-head"><button type="button" data-sort="easy" aria-label="Sort by green fixture count">Easy Run</button></th>'
        + ''.join(
            f'<th colspan="3" class="gw-head" scope="colgroup" data-rotation-group="{w}">'
            f'<button type="button" data-sort="fdr{w}" aria-label="Sort by GW {w} FDR">GW {w}</button></th>'
            for w in weeks
        )
        + ''.join(
            f'<th class="avg{" summary-start" if key=="goals" else ""}{" avg-fdr-head" if key=="fdr" else " avg-plain-head"}" scope="col" rowspan="2" data-rotation-group="summary">'
            f'<button type="button" data-sort="{key}">{label}</button></th>'
            for key, label in (("goals", "Avg<br>xG"), ("cs", "Avg<br>CS%"), ("fdr", "Avg<br>FDR"))
        )
        + '</tr><tr>'
        + ''.join(
            f'<th scope="col" class="{"gw-start col-fdr-h" if key=="fdr" else "col-xg-h" if key=="goals" else "col-cs-h"}" data-rotation-group="{w}">'
            f'<button type="button" data-sort="{key}{w}">{label}</button></th>'
            for w in weeks
            for key, label in (("fdr", "FDR"), ("goals", "xG"), ("cs", "CS%"))
        )
        + '</tr></thead>'
    )
    team_records = []
    for team in ordered_teams(payload, weeks, "rolling", mode):
        tid = team["id"]
        window = {week: sorted(index.get((tid, week), []), key=lambda row: row["kickoff"] or "") for week in weeks}
        fixtures = [row for games in window.values() for row in games]
        vals = [rating(r, mode) for r in fixtures if rating(r, mode) is not None]
        avg_fdr = mean(vals) if vals else None
        avg_goals = mean(r["projected_goals"] for r in fixtures) if fixtures else None
        avg_cs = mean(r["cs_probability"] for r in fixtures) if fixtures else None
        green_count = sum(1 for r in fixtures if metric_band("fdr", rating(r, mode)) == "green")
        cyan_count = sum(1 for r in fixtures if metric_band("fdr", rating(r, mode)) == "cyan")
        team_records.append((team, window, fixtures, avg_fdr, avg_goals, avg_cs, green_count, cyan_count))

    team_records.sort(key=lambda item: (-item[6], -(item[6] + item[7]), item[3] if item[3] is not None else 99.0, item[0]["name"]))

    body = []
    for team, window, fixtures, avg_fdr, avg_goals, avg_cs, green_count, cyan_count in team_records:
        tid, name = team["id"], html.escape(team["name"], quote=True)
        total_fx = len(fixtures)
        avg_band = metric_band("fdr", avg_fdr)
        majority = max(1, (total_fx + 1) // 2)
        if total_fx and green_count >= majority:
            tier_band = "green"
            tier_label = "Very Easy" if green_count >= max(3, total_fx - 1) else "Mostly Green"
        elif green_count >= 2 or avg_band == "cyan":
            tier_band = "green" if avg_band == "green" else "cyan"
            tier_label = "Good"
        elif green_count >= 1 or avg_band == "grey":
            tier_band = "grey"
            tier_label = "Balanced"
        else:
            tier_band = avg_band if avg_band in ("green", "cyan", "grey", "red") else "red"
            tier_label = "Tough"
        attrs = (
            f' data-fdr="{avg_fdr if avg_fdr is not None else ""}"'
            f' data-easy="{green_count}"'
            f' data-goals="{avg_goals if avg_goals is not None else ""}"'
            f' data-cs="{avg_cs if avg_cs is not None else ""}"'
        )
        for week, games in window.items():
            ratings = [rating(r, mode) for r in games if rating(r, mode) is not None]
            for key, value in (("fdr", mean(ratings) if ratings else None),
                               ("goals", mean(r["projected_goals"] for r in games) if games else None),
                               ("cs", mean(r["cs_probability"] for r in games) if games else None)):
                attrs += f' data-{key}{week}="{value if value is not None else ""}"'
        badge = assets["badges"].get(str(tid))
        logo = f'<img src="{badge}" alt="">' if badge else ""
        parts = [
            f'<tr data-team="{tid}" data-name="{name}"{attrs}>'
            f'<th scope="row" class="team"><span class="rank" aria-hidden="true"></span>{logo}<span>{name}</span></th>'
            f'<td class="avg-tier"><span class="tier-pill {tier_band}">{tier_label}</span><small>{green_count}/{total_fx} Green</small></td>'
        ]
        for week, games in window.items():
            group = f' data-rotation-group="{week}"'
            if not games:
                parts.append(f'<td colspan="3" class="blank gw-start dash"{group}>-</td>')
                continue
            n = len(games)
            parts.append(
                f'<td class="rolling-metric gw-start col-fdr-cell" data-count="{n}"{group}>'
                + ''.join(fixture_cell(r, mode, {}, kind='rolling-fdr-only') for r in games)
                + '</td>'
            )
            for metric, key in (('goals', 'projected_goals'), ('cs', 'cs_probability')):
                parts.append(
                    f'<td class="rolling-metric" data-count="{n}"{group}>'
                    + ''.join(f'<span class="number metric-plain">{metric_text(metric, r[key])}</span>' for r in games)
                    + '</td>'
                )
        parts.append(f'<td class="avg summary-start avg-plain" data-rotation-group="summary">{metric_text("goals", avg_goals)}</td>')
        parts.append(f'<td class="avg avg-plain" data-rotation-group="summary">{metric_text("cs", avg_cs)}</td>')
        parts.append(f'<td class="avg avg-fdr {avg_band}" data-rotation-group="summary">{metric_text("fdr", avg_fdr)}</td>')
        body.append(''.join(parts) + '</tr>')
    return '<table class="rolling-grid avg-fdr-grid">' + head + '<tbody>' + ''.join(body) + '</tbody></table>'


def table(payload: dict, weeks: list[int], assets: dict, config: dict, kind: str = 'rolling', mode: str = 'overall') -> str:
    """Three coordinated views, honest summaries and stable identities after sorting."""
    from .views import eligible, next_gameweek
    if kind in ('calendar','timeline') and weeks:
        return calendar_table(payload, weeks, assets, config, kind, mode)
    if not weeks:
        return '<p class="empty">Season complete. Rolling planning resumes when the next season fixtures are published.</p>'
    if kind == 'rolling':
        return rolling_table(payload,weeks,assets,config,mode)
    span = 1
    current = next_gameweek(payload)
    header = f'<thead><tr><th rowspan="2" class="team">CLUB / {len(payload["teams"])}</th>'
    for week in weeks:
        header += f'<th colspan="{span}" class="{"current" if week==current else ""}">GW{week}' + (' · NOW' if week==current and kind!='season' else '') + '</th>'
    summary_label = 'AVG<br>CS %' if kind=='cs' else 'AVG<br>GOALS' if kind=='goals' else 'AVG<br>FDR'
    summary_headers = f'<th class="avg summary-start" rowspan="2">{summary_label}</th>' + ('<th class="avg" rowspan="2">AVG<br>CS %</th><th class="avg" rowspan="2">AVG<br>GOALS</th>' if kind=='rolling' else '')
    header += summary_headers + '</tr><tr>' + ''.join('<th>OPP / FDR<br>CS % / GOALS</th>' if kind=='rolling' else '<th>Fixture / rest</th>' if kind=='schedule' else '<th>CS ODDS %</th>' if kind=='cs' else '<th>PROJ GOALS</th>' if kind=='goals' else '<th>OPP / FDR<br>G / CS</th>' for _ in weeks) + '</tr></thead><tbody>'
    body=[]
    for team in ordered_teams(payload,weeks,kind,mode):
        rows=[r for r in payload['rows'] if r['team_id']==team['id'] and r['gameweek'] in weeks]
        counted=eligible([r for r in payload['rows'] if r['team_id']==team['id']],kind) if kind=='season' else rows
        values=[rating(r,mode) for r in counted if rating(r,mode) is not None]
        avg=mean(values) if values else None;goals=mean(r['projected_goals'] for r in counted) if counted else None;cs=mean(r['cs_probability'] for r in counted) if counted else None
        image=assets['badges'].get(str(team['id']))
        logo=f'<img src="{image}" alt="">' if image else ''
        line=f'<tr data-team="{team["id"]}" data-name="{html.escape(team["name"],quote=True)}" data-fdr="{avg if avg is not None else 99}" data-goals="{goals if goals is not None else -1}" data-cs="{cs if cs is not None else -1}"><th scope="row" class="team">{logo}<span>{html.escape(team["name"])}</span></th>'
        for week in weeks:
            fixtures=sorted([r for r in rows if r['gameweek']==week],key=lambda r:r['kickoff'] or '')
            edge=payload.get('swings',{}).get(f"{team['id']}:{week}",{}).get('direction','')
            if not fixtures:
                cal=next((c for c in payload.get('calendar',[]) if c['team_id']==team['id'] and c['gameweek']==week),{})
                blank='TBC' if cal.get('unassigned_fixture_ids') else 'BLANK'
                line+=f'<td colspan="{span}" class="blank {blank.lower()}">{blank}</td>';continue
            cell=''.join(fixture_cell(r,mode,config,kind=='schedule',kind) for r in fixtures)
            line+=f'<td class="metric group-start {"current" if week==current else ""}" data-swing="{edge}">' + cell + '</td>'

        summary_metric, summary_value = ('cs', cs) if kind=='cs' else ('goals', goals) if kind=='goals' else ('fdr', avg)
        line+=f'<td class="avg summary-start {metric_band(summary_metric, summary_value)}">'+(f'{metric_text(summary_metric, summary_value)}<small>{len(counted)} FX</small>' if summary_value is not None else '—')+'</td>'
        if kind=='rolling':line+=f'<td class="avg {metric_band("cs", cs)}">{metric_text("cs", cs)}</td><td class="avg {metric_band("goals", goals)}">{metric_text("goals", goals)}</td>'
        body.append(line+'</tr>')
    return '<table>'+header+''.join(body)+'</tbody></table>'


def competition_label(kind, event):
    """Use explicit competition identity; never infer a competition from a blank."""
    if kind == 'EUROPE':
        competition = ' '.join(str(event.get('competition_code') or event.get('competition') or event.get('competition_name') or '').upper().split())
        return {'UCL':'UCL','UEFA CHAMPIONS LEAGUE':'UCL','CHAMPIONS LEAGUE':'UCL',
                'UEL':'UEL','UEFA EUROPA LEAGUE':'UEL','EUROPA LEAGUE':'UEL',
                'UEC':'UEC','UECL':'UEC','ECL':'UEC','UEFA CONFERENCE LEAGUE':'UEC',
                'UEFA EUROPA CONFERENCE LEAGUE':'UEC','CONFERENCE LEAGUE':'UEC'}.get(competition,'EUR')
    return {'FA_CUP':'FAC','LEAGUE_CUP':'EFL','CHAMPIONSHIP':'CHP',
            'INTERNATIONAL':'INT','CLUB_WORLD_CUP':'CWC','COMMUNITY_SHIELD':'FCS',
            'BREAK':'BRK'}.get(kind,'TBD')


def _interactive_calendar_table(payload, weeks, assets, mode):
    """Chronological round-based All Competitions board matching 3-col GW layout + Cup + Rest Days."""
    rows = [r for r in payload['rows'] if r['gameweek'] in weeks and r.get('kickoff')]
    known = payload.get('supplemental_schedule', {}).get('events', [])
    if not rows:
        return '<p class="empty">Upcoming competition schedule unavailable.</p>'

    first = min(instant(r['kickoff']).date() for r in rows)
    last = max(instant(r['kickoff']).date() for r in rows)

    slots = []
    for w in weeks:
        w_rows = [r for r in rows if r['gameweek'] == w]
        if not w_rows:
            continue
        dates = sorted({instant(r['kickoff']).date() for r in w_rows})
        sub = f'{dates[0]:%d.%m}' if dates[0] == dates[-1] else f'{dates[0]:%d}–{dates[-1]:%d.%m}'
        slots.append({
            'kind': 'PL',
            'gw': w,
            'label': f'GW {w}',
            'sub': sub,
            'start_d': dates[0],
            'end_d': dates[-1],
            'start_dt': min(instant(r['kickoff']) for r in w_rows),
            'end_dt': max(instant(r['kickoff']) for r in w_rows),
            'pl_rows': w_rows,
            'cup_events': [],
        })

    # Cluster non-PL competition events within the window into chronological cup/Euro rounds
    cup_raw = []
    for e in known:
        if e.get('type') in ('INTERNATIONAL', 'BREAK'):
            continue
        ko = instant(e['start_utc'])
        d = ko.date()
        if first - timedelta(days=2) <= d <= last + timedelta(days=5):
            code = competition_label(e['type'], e)
            disp_code = 'FA' if code == 'FAC' else code
            cup_raw.append((d, ko, disp_code, e))
    cup_raw.sort(key=lambda x: (x[1], x[2]))

    cup_groups = []
    for d, ko, disp_code, ev in cup_raw:
        fam = 'EUR' if disp_code in ('UCL', 'UEL', 'UEC', 'EUR') else disp_code
        if (
            cup_groups
            and cup_groups[-1]['fam'] == fam
            and (d - cup_groups[-1]['end_d']).days <= 3
        ):
            cup_groups[-1]['end_d'] = max(cup_groups[-1]['end_d'], d)
            cup_groups[-1]['start_dt'] = min(cup_groups[-1]['start_dt'], ko)
            cup_groups[-1]['end_dt'] = max(cup_groups[-1]['end_dt'], ko)
            cup_groups[-1]['codes'].add(disp_code)
            cup_groups[-1]['events'].append((disp_code, ev))
        else:
            cup_groups.append({
                'fam': fam,
                'start_d': d,
                'end_d': d,
                'start_dt': ko,
                'end_dt': ko,
                'codes': {disp_code},
                'events': [(disp_code, ev)],
            })

    for cg in cup_groups:
        codes = sorted(cg['codes'], key=lambda c: {'UCL': 0, 'UEL': 1, 'UEC': 2, 'FA': 3, 'EFL': 4}.get(c, 5))
        label = '/'.join(codes[:2]) if len(codes) <= 2 else 'EUR/CUP'
        sub = f'{cg["start_d"]:%d.%m}' if cg['start_d'] == cg['end_d'] else f'{cg["start_d"]:%d}–{cg["end_d"]:%d.%m}'
        slots.append({
            'kind': 'CUP',
            'gw': None,
            'label': label,
            'sub': sub,
            'start_d': cg['start_d'],
            'end_d': cg['end_d'],
            'start_dt': cg['start_dt'],
            'end_dt': cg['end_dt'],
            'pl_rows': [],
            'cup_events': cg['events'],
        })

    slots.sort(key=lambda s: (s['start_dt'], 0 if s['kind'] == 'PL' else 1))

    w_club = 2.10
    w_fdr, w_xg, w_cs = 1.68, 0.86, 0.86
    w_cup = 1.44
    w_avg_xg, w_avg_cs, w_avg_fdr = 0.98, 0.98, 1.04
    total_w = (
        w_club
        + sum((w_fdr + w_xg + w_cs) if sl['kind'] == 'PL' else w_cup for sl in slots)
        + w_avg_xg + w_avg_cs + w_avg_fdr
    )
    pct = lambda val: f'{val / total_w * 100:.2f}%'
    colgroup = '<colgroup>' + f'<col class="col-club" style="width:{pct(w_club)}">'
    for sl in slots:
        if sl['kind'] == 'PL':
            colgroup += (
                f'<col class="col-cal-fdr" style="width:{pct(w_fdr)}">'
                f'<col class="col-cal-xg" style="width:{pct(w_xg)}">'
                f'<col class="col-cal-cs" style="width:{pct(w_cs)}">'
            )
        else:
            colgroup += f'<col class="col-cal-cup" style="width:{pct(w_cup)}">'
    colgroup += (
        f'<col class="col-avg" style="width:{pct(w_avg_xg)}">'
        f'<col class="col-avg" style="width:{pct(w_avg_cs)}">'
        f'<col class="col-avg-fdr" style="width:{pct(w_avg_fdr)}">'
        '</colgroup>'
    )

    head_top = '<thead><tr><th rowspan="2" class="team" scope="col"><button type="button" data-sort="name" aria-label="Sort by club name">CLUB</button></th>'
    head_sub = []
    for idx, sl in enumerate(slots):
        if sl['kind'] == 'PL':
            gw = sl['gw']
            head_top += (
                f'<th colspan="3" scope="colgroup" class="gw-head pl-slot-head" data-rotation-group="{gw}">'
                f'<button type="button" data-sort="fdr{gw}" aria-label="Sort by {html.escape(sl["label"], quote=True)}">'
                f'{html.escape(sl["label"])}<small>{html.escape(sl["sub"])}</small></button></th>'
            )
            head_sub.append(
                f'<th scope="col" class="gw-start col-fdr-h cal-sub-th" data-rotation-group="{gw}"><button type="button" data-sort="fdr{gw}">Fixture / FDR</button></th>'
                f'<th scope="col" class="col-xg-h cal-sub-th" data-rotation-group="{gw}"><button type="button" data-sort="goals{gw}">xG</button></th>'
                f'<th scope="col" class="col-cs-h cal-sub-th" data-rotation-group="{gw}"><button type="button" data-sort="cs{gw}">CS%</button></th>'
            )
        else:
            head_top += (
                f'<th rowspan="2" scope="col" class="cup-slot-head"><button type="button" data-sort="c{idx}" '
                f'aria-label="Sort by {html.escape(sl["label"], quote=True)}">{html.escape(sl["label"])}<small>{html.escape(sl["sub"])}</small></button></th>'
            )
    head_top += (
        '<th rowspan="2" class="avg summary-start avg-plain-head" scope="col"><button type="button" data-sort="goals" aria-label="Sort by average projected goals">AVG<br>XG</button></th>'
        '<th rowspan="2" class="avg avg-plain-head" scope="col"><button type="button" data-sort="cs" aria-label="Sort by average clean-sheet odds">AVG<br>CS%</button></th>'
        '<th rowspan="2" class="avg avg-fdr-head" scope="col"><button type="button" data-sort="fdr" aria-label="Sort by average FDR">AVG<br>FDR</button></th>'
        '</tr>'
    )
    header = head_top + ('<tr>' + ''.join(head_sub) + '</tr>' if head_sub else '') + '</thead>'

    body = []
    for t in ordered_teams(payload, weeks, 'rolling', mode):
        tid = t['id']
        tcode = t.get('short_name')
        badge = assets['badges'].get(str(tid))
        logo = f'<img src="{badge}" alt="">' if badge else ''
        name = html.escape(t['name'])
        short_code = html.escape((tcode or t['name'][:3]).upper())
        teamrows = [r for r in rows if r['team_id'] == tid]
        avg_fdr = mean(rating(r, mode) for r in teamrows if rating(r, mode) is not None) if teamrows else None
        avg_goals = mean(r['projected_goals'] for r in teamrows) if teamrows else None
        avg_cs = mean(r['cs_probability'] for r in teamrows) if teamrows else None

        all_matches = sorted(
            [(instant(r['kickoff']), f'PL {r["opponent"]} ({r["venue"]})') for r in teamrows]
            + [(instant(ev['start_utc']), f'{disp_code} {ev.get("opponent_code") or ev.get("opponent","")}')
               for _, _, disp_code, ev in cup_raw if tcode in ev.get('team_codes', [])],
            key=lambda x: x[0],
        )

        slot_attrs = ''
        cells_html = []
        shown_gaps = set()
        for idx, sl in enumerate(slots):
            if sl['kind'] == 'PL':
                gw = sl['gw']
                games = sorted([r for r in sl['pl_rows'] if r['team_id'] == tid], key=lambda r: r['kickoff'] or '')
                if games:
                    vals = [rating(r, mode) for r in games if rating(r, mode) is not None]
                    fdr_w = mean(vals) if vals else None
                    goals_w = mean(r['projected_goals'] for r in games)
                    cs_w = mean(r['cs_probability'] for r in games)
                    slot_attrs += (
                        f' data-fdr{gw}="{fdr_w if fdr_w is not None else ""}"'
                        f' data-goals{gw}="{goals_w}"'
                        f' data-cs{gw}="{cs_w}"'
                    )
                    n = len(games)
                    fdr_badges = ''.join(
                        f'<div class="cal-pl-badge {metric_band("fdr", rating(r, mode))}" title="{html.escape(t["name"], quote=True)} vs {html.escape(r["opponent"], quote=True)} ({html.escape(r["venue"])}) · FDR {metric_text("fdr", rating(r, mode))} · xG {metric_text("goals", r["projected_goals"])} · CS {metric_text("cs", r["cs_probability"])}">'
                        f'<b>{html.escape(r["opponent"])}({html.escape(r["venue"])})</b>'
                        f'<span class="fdr-value">{metric_text("fdr", rating(r, mode))}</span>'
                        f'</div>'
                        for r in games
                    )
                    xg_vals = ''.join(f'<span class="cal-metric-val">{metric_text("goals", r["projected_goals"])}</span>' for r in games)
                    cs_vals = ''.join(f'<span class="cal-metric-val">{metric_text("cs", r["cs_probability"])}</span>' for r in games)
                    cells_html.append(
                        f'<td class="day cal-pl-fdr-td gw-start" data-count="{n}">{fdr_badges}</td>'
                        f'<td class="day cal-pl-xg-td" data-count="{n}">{xg_vals}</td>'
                        f'<td class="day cal-pl-cs-td" data-count="{n}">{cs_vals}</td>'
                    )
                    continue
                slot_attrs += f' data-fdr{gw}="" data-goals{gw}="" data-cs{gw}=""'
                cells_html.append('<td colspan="3" class="day blank dash gw-start">-</td>')
                continue

            # Cup/Europe slot: check cup events for this club
            team_cups = [(disp_code, ev) for disp_code, ev in sl['cup_events'] if tcode in ev.get('team_codes', [])]
            if team_cups:
                slot_attrs += f' data-c{idx}="0.5"'
                cup_cards = []
                for disp_code, ev in team_cups:
                    opponent = str(ev.get('opponent') or '').strip()
                    code = str(ev.get('opponent_code') or '').strip().upper()
                    if len(code) != 3 or not code.isalnum():
                        code = ''.join(ch for ch in opponent.upper() if ch.isalnum())[:3] or 'TBC'
                    venue = ev.get('venue')
                    matchup = html.escape(code + (f'({venue})' if venue in ('H', 'A', 'N') else ''))
                    tip = html.escape(f'{disp_code} · {opponent or code} ({venue}) · {ev["start_utc"][:16].replace("T", " ")} UTC', quote=True)
                    cup_cards.append(
                        f'<span class="day-card event" data-type="{html.escape(ev["type"], quote=True)}" data-competition="{html.escape(disp_code, quote=True)}" title="{tip}">'
                        f'<span class="cup-head"><b>{matchup}</b></span>'
                        f'<span class="cup-label">{html.escape(disp_code)}</span>'
                        f'</span>'
                    )
                cells_html.append('<td class="day cal-cup-td">' + ''.join(cup_cards) + '</td>')
                continue

            # Rest days between surrounding matches across ALL competitions (All Competitions only: red <=4d, blue 5-6d, green >=7d)
            before = [m for m in all_matches if m[0] < sl['start_dt']]
            after = [m for m in all_matches if m[0] > sl['end_dt']]
            if before and after:
                prev_ko, prev_lbl = before[-1]
                next_ko, next_lbl = after[0]
                gap_key = (prev_ko, next_ko)
                gap_days = (next_ko - prev_ko).total_seconds() / 86400.0
                if gap_days >= 1.5 and gap_key not in shown_gaps:
                    shown_gaps.add(gap_key)
                    days_int = int(round(gap_days))
                    rest_cls = 'rest-easy' if days_int >= 7 else 'rest-med' if days_int >= 5 else 'rest-low'
                    slot_attrs += f' data-c{idx}="{10 + gap_days:.1f}"'
                    tip = html.escape(f'{gap_days:.1f} days rest ({prev_lbl} -> {next_lbl})', quote=True)
                    cells_html.append(
                        f'<td class="day cal-rest-td"><span class="rest-block {rest_cls}" title="{tip}">{days_int}d Rest</span></td>'
                    )
                    continue
            slot_attrs += f' data-c{idx}=""'
            cells_html.append('<td class="day blank dash">-</td>')

        line = (
            f'<tr data-team="{tid}" data-name="{name}" '
            f'data-fdr="{avg_fdr if avg_fdr is not None else ""}" '
            f'data-goals="{avg_goals if avg_goals is not None else ""}" '
            f'data-cs="{avg_cs if avg_cs is not None else ""}"{slot_attrs}>'
            f'<th class="team" scope="row" title="{name}"><span class="rank" aria-hidden="true"></span>{logo}<span>{short_code}</span></th>'
            + ''.join(cells_html)
            + f'<td class="avg summary-start avg-plain">{metric_text("goals", avg_goals)}</td>'
            + f'<td class="avg avg-plain">{metric_text("cs", avg_cs)}</td>'
            + f'<td class="avg avg-fdr {metric_band("fdr", avg_fdr)}">{metric_text("fdr", avg_fdr)}</td>'
            + '</tr>'
        )
        body.append(line)

    return '<table class="rolling-grid date-grid calendar-grid">' + colgroup + header + '<tbody>' + ''.join(body) + '</tbody></table>'


def calendar_table(payload, weeks, assets, config, kind, mode, interactive=False):
    """Chronological match-day and recovery boards, from verified dates only."""
    if interactive and kind == 'calendar':
        return _interactive_calendar_table(payload, weeks, assets, mode)
    rows = [r for r in payload['rows'] if r['gameweek'] in weeks and r.get('kickoff')]
    if rows:
        first = min(instant(r['kickoff']).date() for r in rows)
        last = max(instant(r['kickoff']).date() for r in rows)
        if (last-first).days > 90:
            raise ValueError('Date window too wide for daily calendar')
        dates = [first+timedelta(days=i) for i in range((last-first).days+1)]
    else:
        dates = []
    known = payload.get('supplemental_schedule',{}).get('events',[])
    by_day = {}
    for r in rows:
        day = instant(r['kickoff']).date()
        by_day.setdefault((r['team_id'],day),[]).append(('PL',r))
    for t in payload['teams']:
        for e in known:
            if t.get('short_name') not in e.get('team_codes',[]):
                continue
            day = instant(e['start_utc']).date()
            if day in dates:
                by_day.setdefault((t['id'],day),[]).append((e['type'],e))
    if kind=='calendar':
        dates = [d for d in dates if any(k[1]==d for k in by_day)]
    header = '<thead><tr><th class="team">RANK / CLUB / '+str(len(payload['teams']))+'</th>'
    for d in dates:
        gws=sorted({r['gameweek'] for r in rows if instant(r['kickoff']).date()==d})
        head=' / '.join('GW'+str(g) for g in gws) if gws else 'CUP/EUR'
        header+=f'<th>{d:%d.%m}<br>{head}</th>'
    if not dates:
        header+='<th>DATES UNAVAILABLE</th>'
    body=[]
    for rank,t in enumerate(ordered_teams(payload,weeks,'rolling',mode),1):
        badge=assets['badges'].get(str(t['id']))
        logo=f'<img src="{badge}" alt="">' if badge else ''
        name=html.escape(t['name'])
        teamrows=[r for r in rows if r['team_id']==t['id']]
        avg_val=mean(r['overall_fdr'] for r in teamrows) if teamrows else None
        avg=avg_val if avg_val is not None else 99
        line=f'<tr data-team="{t["id"]}" data-name="{html.escape(t["name"],quote=True)}" data-fdr="{avg}" data-goals="0" data-cs="0"><th class="team"><span class="rank">{rank:02d}</span>{logo}<span>{name}</span></th>'
        matchdays=sorted(d for d in dates if any(k not in ('INTERNATIONAL','BREAK') for k,r in by_day.get((t['id'],d),[])))
        for d in dates:
            items=by_day.get((t['id'],d),[])
            if items:
                content=[]
                for k,r in items:
                    if k=='PL':
                        value=rating(r,mode)
                        if kind == 'calendar':
                            content.append(f'<span class="day-card pl-card {metric_band("fdr",value)}"><b>{html.escape(r["opponent"])}[{html.escape(r["venue"])}]</b><span>{metric_text("fdr",value)}</span><span class="day-metrics"><span class="{metric_band("goals",r["projected_goals"])}">{metric_text("goals",r["projected_goals"])}</span><span class="{metric_band("cs",r["cs_probability"])}">{metric_text("cs",r["cs_probability"])}</span></span></span>')
                        else:
                            content.append(f'<span class="day-card {metric_band("fdr",value)}">{html.escape(r["opponent"])} [{html.escape(r["venue"])}]<br>{metric_text("fdr",value)}</span>')
                    else:
                        label = competition_label(k, r)
                        opponent = str(r.get('opponent') or '').strip()
                        code = str(r.get('opponent_code') or '').strip().upper()
                        if len(code)!=3 or not code.isalnum():
                            code = ''.join(c for c in opponent.upper() if c.isalnum())[:3] or 'TBC'
                        venue = r.get('venue')
                        tip = html.escape(f'{k} · {opponent or "TBC"} · {r["start_utc"]} · {r["source"]}',quote=True)
                        matchup = html.escape(code + (f' [{venue}]' if venue in ('H','A','N') else ''))
                        if k == 'BREAK':
                            content.append(f'<span class="day-card event break-label" data-type="BREAK" title="{tip}">BRK</span>')
                        else:
                            content.append(f'<span class="day-card event" data-type="{html.escape(k,quote=True)}" data-competition="{label}" title="{tip}">{matchup}<br><span class="cup-label">{label}</span></span>')
                line+='<td class="day">'+''.join(content)+'</td>'
            elif kind=='timeline':
                before=[m for m in matchdays if m<d];after=[m for m in matchdays if m>d]
                if before and after:
                    gap=(min(after)-max(before)).days
                    band='rest5' if gap>=5 else 'rest4' if gap>=4 else 'rest3' if gap>=3 else 'rest2'
                    line+=f'<td class="day recovery {band}" title="KNOWN MATCH-DATE INTERVAL: {gap} DAYS">{gap}D</td>'
                else:
                    line+='<td class="day blank">—</td>'
            else:
                covered = any(c.get('team_code') == t.get('short_name')
                              and instant(c['from_utc']).date() <= d
                              and instant(c['from_utc']) <= instant(d.isoformat()+'T00:00:00Z')
                              and instant(c['through_utc']) >= instant((d+timedelta(days=1)).isoformat()+'T00:00:00Z')
                              for c in payload.get('supplemental_schedule',{}).get('complete_club_coverage',[]))
                label = 'REST' if covered else 'TBD'
                tip = 'Verified coverage: no scheduled club match' if covered else 'No verified match; other competitions unknown'
                line+=f'<td class="day blank" title="{tip}">{label}</td>'
        if not dates:
            line+='<td class="blank">DATE TBC</td>'
        body.append(line+'</tr>')
    return '<table class="date-grid calendar-grid">'+header+'</tr></thead><tbody>'+''.join(body)+'</tbody></table>'


def page(payload: dict, weeks: list[int], assets: dict, config: dict, *, kind: str = 'rolling', capture: bool = False, title: str = '', width: int | None = None, height: int | None = None) -> str:
    """Use one design system in full HTML and sharp, fixed-aspect exports."""
    stamp=payload.get('generated_at_utc',payload['as_of_utc'])[:19].replace('T',' ')
    period=f'GW{weeks[0]}–{weeks[-1]}' if weeks else 'SEASON COMPLETE'
    footer=''.join(f'<span><svg viewBox="0 0 24 24" aria-label="{key}">{SOCIAL_MARKS[key]}</svg>{html.escape(value)}</span>' for key,value in config['socials'].items())
    css=Path(__file__).with_name('style.css').read_text()
    css+=f':root{{--body:{config["body_font_px"]}px;--canvas-w:{width or config["width"]}px;--canvas-h:{height or config["height"]}px}}'
    if kind=='season':css+=':root{--fixture-width:84px}'
    controls='' if capture or kind in ('cs','goals','calendar','timeline') else '<nav aria-label="Table controls">'+''.join(f'<button data-mode="{m}" aria-pressed="{str(m=="overall").lower()}">{label}</button>' for m,label in [('overall','VORTEX overall'),('attack','Attack'),('defence','Defence'),('official','Official FPL')])+'<label>Team <input id="team-filter" placeholder="Filter clubs"></label><label>Sort <select id="sort"><option value="fdr">Easiest first</option><option value="goals">Most projected goals</option><option value="cs">Highest CS odds</option><option value="name">Club name</option></select></label></nav>'
    modes=['overall'] if capture else (['overall'] if kind in ('cs','goals','calendar','timeline') else ['overall','attack','defence','official'])
    grid=''.join(f'<section data-panel="{mode}" {"hidden" if mode!="overall" else ""}>'+table(payload,weeks,assets,config,kind,mode)+'</section>' for mode in modes)
    odds=payload.get('odds_updated_utc');odds='Odds updated '+odds[:19].replace('T',' ')+' UTC' if odds else 'ODDS UNAVAILABLE · MODEL ONLY'
    context=('RANKED BY REMAINING FIXTURES · HISTORICAL FORECASTS RECONSTRUCTED · FT AVAILABLE IN TOOLTIP' if kind=='season' else '20 CLUBS / RANKED BY AVERAGE FDR / GOALS SUMMED · FDR & CS PER FIXTURE' if kind=='rolling' else html.escape(payload.get('schedule_status','PL-only: supplemental fixtures unavailable')) if kind in ('schedule','calendar','timeline') else '8-GW HORIZON · PER-FIXTURE MODEL ESTIMATES · ALL CLUBS')
    keys = [('green','FDR 1.0–2.6 / GOALS &gt;1.50 / CS &gt;40%'), ('cyan','FDR 2.7–3.5 / GOALS 1.10–1.50 / CS 29–40%'), ('grey','FDR 3.6–4.0 / GOALS 0.61–1.00 / CS 16–28%'), ('red','FDR 4.1–5.0 / GOALS 0–0.60 / CS 0–15%'), ('blank','BLANK GW'), ('tbc','TBC'), ('unknown','UNKNOWN')]
    if kind not in ('rolling','season','calendar'):
        keys = [(colour,label.split(' / GOALS')[0]) for colour,label in keys]
    legend = ''.join(f'<span class="key {colour}">{label}</span>' for colour,label in keys)
    if kind == 'favourable':
        legend += '<span class="key unknown">OTHER FIXTURES / UNKNOWN</span>'
    if kind in ('schedule','calendar','timeline'):
        legend += ''.join(f'<span class="key event" data-type="{event}">{label}</span>' for event,label in [('EUROPE','EUR · EUROPE'),('FA_CUP','FAC · FA CUP'),('LEAGUE_CUP','EFL · LEAGUE CUP'),('CHAMPIONSHIP','CHP · CHAMPIONSHIP'),('INTERNATIONAL','INT · INTERNATIONAL'),('BREAK','BRK · BREAK')])
        if kind == 'calendar':
            legend += ''.join(f'<span class="key event" data-competition="{code}">{code} · {name}</span>' for code,name in [('UCL','CHAMPIONS LEAGUE'),('UEL','EUROPA LEAGUE'),('UEC','CONFERENCE LEAGUE'),('CWC','CLUB WORLD CUP'),('FCS','COMMUNITY SHIELD')])
        else:
            legend += '<span class="key risk">&lt;3D CONGESTION</span>'
    if kind=='timeline':
        legend += '<span class="key rest5">5+ DAYS</span><span class="key rest4">4 DAYS</span><span class="key rest3">3 DAYS</span><span class="key rest2">UNDER 3 DAYS</span>'
    if kind in ('calendar','timeline'):
        context += ' · KNOWN MATCHES ONLY; NON-PL FDR NOT ESTIMATED'
    if kind=='calendar':
        context += ' · TBD = UNVERIFIED / REST = NO SCHEDULED CLUB MATCH'
    if kind=='calendar':
        odds = 'BLACK / GOLD = NON-PL EVENTS'
    background = assets.get('background')
    if background:
        css += ':root{--approved-template:url("' + background + '")}'
    canvas_class = (' full-season' if kind=='season' and len(weeks)>15 else '') + (' wide' if (width or config['width'])>1920 else '')
    if background:
        canvas_class += ' approved-template'
    state='STALE INPUTS · ' if payload.get('stale') else ''
    definitions_text = ('MODEL ESTIMATES · H/A = HOME/AWAY · TOTAL GOALS COLOUR BASED ON PER-FIXTURE AVERAGE · GOALS 1.01–1.09 GREY' if kind=='rolling' else 'G = PROJECTED GOALS · CS = CLEAN SHEET PROBABILITY · H/A = HOME/AWAY · SEASON AVG EXCLUDES PLAYED FIXTURES' if kind=='season' else 'H HOME / A AWAY / N NEUTRAL · PL: OPPONENT / FDR / GOALS / CS% · NON-PL: VERIFIED COMPETITION ONLY · UTC DATES')
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FPL VORTEX {html.escape(title)} {period}</title><style>{css}</style><body class="{'capture' if capture else ''}"><main class="sheet {kind}{canvas_class}"><header><img class="vortex-logo" src="{assets['vortex']}" alt="FPL VORTEX"><div><p class="eyebrow">FPL VORTEX / {payload['season']}</p><h1>{html.escape(title)} <em>{period}</em></h1><p>{state}Updated {stamp} UTC · Source {payload['as_of_utc'][:19].replace('T',' ')} UTC</p></div><img class="epl-logo" src="{assets['epl']}" alt="Premier League"></header>{controls}<div class="context">{context}<span>{html.escape(odds)}</span></div><div class="scroll" tabindex="0" aria-label="{html.escape(title)} fixture table">{grid}</div><p id="empty-filter" hidden>No clubs match this filter.</p><div class="legend">{legend}</div><div class="definitions">{definitions_text}</div><footer>{footer}<small>{payload['model_version']} · {config['export_version']}</small></footer></main><dialog id="tooltip"><p></p><button id="close-tip">Close</button></dialog><script>{Path(__file__).with_name('table.js').read_text()}</script></body></html>'''


def caption(payload: dict, weeks: list[int], title: str, config: dict) -> str:
    """Include hashtags within the configured X character budget."""
    period=f'GW{weeks[0]}–{weeks[-1]}' if weeks else 'season complete'
    text=f"FPL VORTEX {payload['season']} {period}: {title.lower()}. Compare fixtures and plan transfers, Wildcard or Free Hit. Model estimates; check schedule coverage. {config['hashtags']}"
    if len(text)>config['caption_limit']:raise ValueError('Caption exceeds X limit')
    return text


def export(payload: dict, assets: dict, output: Path, config: dict) -> list[dict]:
    """Keep every club together. Enlarge the 16:9 canvas rather than paginate clubs."""
    from .views import definitions
    from playwright.sync_api import sync_playwright
    output.mkdir(parents=True,exist_ok=True)
    old_manifest = json.loads((output/'image_manifest.json').read_text()) if (output/'image_manifest.json').exists() else []
    manifest=[];captions=[]
    with sync_playwright() as playwright:
        options={'headless':True,'args':['--no-sandbox']}
        if os.getenv('FPL_FDR_CHROMIUM'):options['executable_path']=os.environ['FPL_FDR_CHROMIUM']
        browser=playwright.chromium.launch(**options)
        tab=browser.new_page(device_scale_factor=1)
        views = definitions(payload,config)
        views[0]['title'] = 'SEASON FIXTURE MAP'
        views[1]['title'] = 'FIXTURE INTELLIGENCE'
        views[2].update(slug='03-all-competitions',kind='calendar', title='ALL COMPETITIONS INTELLIGENCE')
        for view in views:
            slug,kind,weeks,title=view['slug'],view['kind'],view['weeks'],view['title']
            (output/f'{slug}.html').write_text(page(payload,weeks,assets,config,kind=kind,title=title))
            width,height=(config['full_season_width'],config['full_season_height']) if kind in ('season','rolling','calendar') else (config['width'],config['height'])
            if assets.get('background') and kind not in ('season','rolling','calendar'):
                width,height=max(width,3200),max(height,1800)
            pending=[(slug,weeks,payload,width,height)]
            while pending:
                name,window,shown,width,height=pending.pop(0)
                tab.set_viewport_size({'width':width,'height':height})
                tab.set_content(page(shown,window,assets,config,kind=kind,title=title,capture=True,width=width,height=height),wait_until='load')
                tab.evaluate('document.fonts.ready')
                overflow=tab.evaluate("""() => [...document.querySelectorAll('.sheet,.scroll,.team,.fixture,.number,.day-card,header>div,.legend,.context')].some(e => e.scrollHeight>e.clientHeight+2 || e.scrollWidth>e.clientWidth+2)""")
                if overflow:
                    if width >= 7680:
                        raise ValueError(f'Full-club image content overflow: {name}')
                    pending.insert(0, (name,window,shown,width+640,height+360))
                    continue
                count=tab.locator('tbody tr[data-team]').count()
                if window and count != len(payload['teams']):
                    raise ValueError(f'Club coverage failure: {name}: {count}')
                if width*9 != height*16:
                    raise ValueError(f'Invalid aspect ratio: {name}')
                tab.screenshot(path=str(output/f'{name}.png'))
                text=caption(payload,window,title,config)
                (output/f'{name}-caption.txt').write_text(text)
                (output/f'{name}-hashtags.txt').write_text(config['hashtags'])
                captions.append({'image':name+'.png','caption':text,'hashtags':config['hashtags']})
                manifest.append({'file':name+'.png','view':kind,'width':width,'height':height,'weeks':window,'team_ids':[t['id'] for t in shown['teams']]})
        browser.close()
    with (output/'captions.csv').open('w',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=['image','caption','hashtags']);writer.writeheader();writer.writerows(captions)
    keep={r['file'] for r in manifest}
    for name in ('03-rolling-schedule','04-favourable-runs','05-projected-goals','06-clean-sheet-odds','07-all-competition','08-recovery-timeline'):
        for suffix in ('.html','.png','-caption.txt','-hashtags.txt'):
            (output/(name+suffix)).unlink(missing_ok=True)
    for old in old_manifest:
        name=old['file']
        if name not in keep and Path(name).name==name and name.endswith('.png'):
            for suffix in ('.png','-caption.txt','-hashtags.txt'):
                (output/(name[:-4]+suffix)).unlink(missing_ok=True)
    (output/'image_manifest.json').write_text(json.dumps(manifest,indent=2))
    return manifest
