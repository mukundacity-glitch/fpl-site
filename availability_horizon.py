"""Optimize-page horizon availability curves, return-date parsing, and xMins overrides (TASK GG2 Phase 2)."""
from __future__ import annotations

import math
import re
from datetime import date, datetime
from typing import Any

MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

# Recovery curve for unknown-return injury (status 'i' or chance == 0) across GW+1..GW+10
UNKNOWN_INJURY_CURVE = (0.0, 0.20, 0.45, 0.65, 0.80, 0.90, 0.95, 1.0, 1.0, 1.0)
# Unknown-return suspension typically lasts 1-3 matches
UNKNOWN_SUSPENSION_CURVE = (0.0, 0.35, 0.70, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0)

_PERMANENT_RE = re.compile(
    r"\b(permanently|on loan|rest of (?:the )?season|out for (?:the )?season|departed|free agent|transferred out|left the club)\b",
    re.IGNORECASE,
)
_DATE_RE = re.compile(
    r"(?:expected back|back|until|return(?:ing)?(?: on)?|from)\s+(\d{1,2})\s+([A-Za-z]{3,9})\b|\b(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\b",
    re.IGNORECASE,
)
_WEEKS_RE = re.compile(r"\b(?:out|sidelined|miss(?:ing)?)\s+(?:for\s+)?(?:(\d+)\s*[-–]\s*)?(\d+)\s*(week|wk|month|game|match)s?\b", re.IGNORECASE)


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        f = float(v)
        return f if math.isfinite(f) else default
    except (TypeError, ValueError):
        return default


def _parse_iso_date(raw: Any) -> date | None:
    s = str(raw or "").strip()
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).date()
    except ValueError:
        try:
            return date.fromisoformat(s[:10])
        except ValueError:
            return None


def parse_return_signal(news: str, ref_date: date | None = None) -> dict[str, Any]:
    """Extract permanent-out, explicit return date, or relative duration from FPL news text."""
    text = str(news or "").strip()
    if not text:
        return {"permanent": False, "return_date": None, "weeks_out": None}

    if _PERMANENT_RE.search(text):
        return {"permanent": True, "return_date": None, "weeks_out": None}

    m_date = _DATE_RE.search(text)
    if m_date:
        day_str = m_date.group(1) or m_date.group(3)
        mon_str = (m_date.group(2) or m_date.group(4) or "").lower()[:3]
        month = MONTH_MAP.get(mon_str)
        if day_str and month:
            day = int(day_str)
            anchor = ref_date or date.today()
            year = anchor.year
            # Roll across year boundary (e.g. Dec -> Jan/Feb/Mar/Apr/May)
            if anchor.month >= 8 and month <= 6:
                year += 1
            elif anchor.month <= 6 and month >= 8:
                year -= 1
            try:
                return {"permanent": False, "return_date": date(year, month, day), "weeks_out": None}
            except ValueError:
                pass

    m_wks = _WEEKS_RE.search(text)
    if m_wks:
        lo = int(m_wks.group(1) or m_wks.group(2))
        hi = int(m_wks.group(2))
        avg = (lo + hi) / 2.0
        unit = m_wks.group(3).lower()
        if unit.startswith("month"):
            weeks_out = max(1, int(round(avg * 4)))
        else:
            weeks_out = max(1, int(round(avg)))
        return {"permanent": False, "return_date": None, "weeks_out": weeks_out}

    return {"permanent": False, "return_date": None, "weeks_out": None}


def _gw_deadline_dates(
    start_gw: int,
    horizon: int,
    gw_deadlines: dict[Any, Any] | None = None,
) -> list[date]:
    dl_map: dict[int, date] = {}
    if isinstance(gw_deadlines, dict):
        for k, v in gw_deadlines.items():
            try:
                gi = int(k)
            except (TypeError, ValueError):
                continue
            dt = _parse_iso_date(v)
            if dt is not None:
                dl_map[gi] = dt
    base = dl_map.get(start_gw)
    if base is None:
        # Infer from earliest known deadline if available, otherwise today
        known = sorted(dl_map.items())
        if known:
            ref_gw, ref_dt = known[0]
            from datetime import timedelta
            base = ref_dt + timedelta(days=7 * (start_gw - ref_gw))
        else:
            base = date.today()

    from datetime import timedelta
    out: list[date] = []
    for i in range(horizon):
        gw = start_gw + i
        out.append(dl_map.get(gw) or (base + timedelta(days=7 * i)))
    return out


def horizon_availability_schedule(
    player: dict[str, Any],
    start_gw: int,
    horizon: int,
    gw_deadlines: dict[Any, Any] | None = None,
) -> dict[str, Any]:
    """Compute availability factors [0..1] across GW+1..GW+horizon and a user-facing flag."""
    status = str(player.get("status") or "a").strip().lower()
    raw_chance = player.get("chance")
    if raw_chance is None:
        raw_chance = player.get("chance_of_playing_next_round")
    chance = None if raw_chance is None else max(0, min(100, int(round(_safe_float(raw_chance, 100.0)))))
    news = str(player.get("news") or "").strip()

    is_healthy = status == "a" and (chance is None or chance >= 100) and not news
    if is_healthy:
        return {"factors": [1.0] * horizon, "flag": None}

    dl_dates = _gw_deadline_dates(start_gw, horizon, gw_deadlines)
    sig = parse_return_signal(news, ref_date=dl_dates[0] if dl_dates else None)
    is_susp = status == "s" or "suspend" in news.lower()

    factors: list[float] = []
    return_gw: int | None = None
    return_text = ""

    if status == "u" or sig["permanent"]:
        factors = [0.0] * horizon
        code = "OUT"
        label = "OUT"
        return_text = "Unavailable across horizon"
    elif sig["return_date"] is not None:
        ret_dt: date = sig["return_date"]
        first_back_idx: int | None = None
        for i, d_dt in enumerate(dl_dates):
            if d_dt < ret_dt:
                factors.append(0.0)
            else:
                if first_back_idx is None:
                    first_back_idx = i
                    return_gw = start_gw + i
                    if is_susp:
                        factors.append(1.0)
                    else:
                        gap_days = (d_dt - ret_dt).days
                        factors.append(0.75 if gap_days <= 2 else 0.85)
                else:
                    factors.append(1.0)
        code = "SUSP" if is_susp else ("INJ" if (chance == 0 or status == "i") else "DOUBT")
        label = f"{code} · Back GW{return_gw}" if return_gw else code
        return_text = f"Expected back GW{return_gw}" if return_gw else "Beyond current horizon"
    elif sig["weeks_out"] is not None:
        wks = int(sig["weeks_out"])
        for i in range(horizon):
            if i < wks:
                factors.append(0.0)
            elif i == wks:
                return_gw = start_gw + i
                factors.append(1.0 if is_susp else 0.80)
            else:
                factors.append(1.0)
        code = "SUSP" if is_susp else "INJ"
        label = f"{code} · Back GW{return_gw}" if return_gw else f"{code} · {wks}w"
        return_text = f"~{wks}w out"
    elif is_susp:
        for i in range(horizon):
            factors.append(UNKNOWN_SUSPENSION_CURVE[i] if i < len(UNKNOWN_SUSPENSION_CURVE) else 1.0)
        code = "SUSP"
        label = "SUSP"
        return_text = "Suspension curve"
    elif status == "i" or chance == 0:
        for i in range(horizon):
            factors.append(UNKNOWN_INJURY_CURVE[i] if i < len(UNKNOWN_INJURY_CURVE) else 1.0)
        code = "INJ"
        label = "INJ 0%"
        return_text = "Recovery curve (unknown return)"
    elif status == "d" or (chance is not None and chance < 100):
        p0 = (chance / 100.0) if chance is not None else 0.75
        for i in range(horizon):
            if i == 0:
                factors.append(round(p0, 3))
            else:
                factors.append(round(min(1.0, 1.0 - (1.0 - p0) * (0.45 ** i)), 3))
        code = "DOUBT"
        pct = int(round(p0 * 100))
        label = f"DOUBT {pct}%"
        return_text = f"{pct}% next GW · recovery curve"
    else:
        # News text present with status == 'a' and chance == 100 (informational)
        factors = [1.0] * horizon
        return {"factors": factors, "flag": None}

    return {
        "factors": factors,
        "flag": {
            "code": code,
            "label": label,
            "returnGw": return_gw,
            "returnText": return_text,
            "news": news,
            "chance": chance,
        },
    }


def apply_horizon_availability_to_player(
    player: dict[str, Any],
    start_gw: int,
    horizon: int,
    gw_deadlines: dict[Any, Any] | None = None,
    xmins_override: float | None = None,
) -> dict[str, Any]:
    """Return horizon-adjusted per-GW (xpts, xmins) and availability flag without mutating input."""
    weeks_raw = player.get("weeks") or []
    sched = horizon_availability_schedule(player, start_gw, horizon, gw_deadlines=gw_deadlines)
    factors = sched["factors"]
    flag = sched["flag"]

    by_gw: dict[int, dict[str, Any]] = {}
    for idx, w in enumerate(weeks_raw):
        if isinstance(w, dict):
            wgw = int(round(_safe_float(w.get("gw"), start_gw + idx)))
            by_gw[wgw] = w

    override_val: float | None = None
    if xmins_override is not None:
        try:
            ov = float(xmins_override)
            if math.isfinite(ov):
                override_val = max(0.0, min(90.0, ov))
        except (TypeError, ValueError):
            override_val = None

    # Estimate healthy per-minute scoring rate so manual xMins > 0 can revive a 0-min flagged player
    healthy_rates = []
    for i in range(horizon):
        gw = start_gw + i
        w = by_gw.get(gw) or (weeks_raw[i] if i < len(weeks_raw) and isinstance(weeks_raw[i], dict) else None)
        if not w:
            continue
        wxm = _safe_float(w.get("xmins"), 0.0)
        wxp = _safe_float(w.get("xpts"), 0.0)
        if wxm > 10.0 and wxp > 0.0:
            healthy_rates.append(wxp / wxm)
    fallback_rate = (
        (sum(healthy_rates) / len(healthy_rates))
        if healthy_rates
        else (_safe_float(player.get("ep_next"), 2.0) / 90.0)
    )

    adjusted_weeks: list[dict[str, Any]] = []
    for i in range(horizon):
        gw = start_gw + i
        w = by_gw.get(gw) or (weeks_raw[i] if i < len(weeks_raw) and isinstance(weeks_raw[i], dict) else None)
        is_blank = bool(w and w.get("coverage") == "blank")
        raw_xp = _safe_float((w or {}).get("xpts"), _safe_float(player.get("next_xpts") if i == 0 else player.get("ep_next"), 0.0))
        raw_xm = _safe_float((w or {}).get("xmins"), _safe_float(player.get("xmins"), 0.0))
        raw_xp = max(0.0, raw_xp)
        raw_xm = max(0.0, raw_xm)

        if is_blank:
            adjusted_weeks.append({"gw": gw, "xpts": 0.0, "xmins": 0.0, "avail": 0.0})
            continue

        if override_val is not None:
            if override_val <= 0.0:
                new_xp, new_xm, av = 0.0, 0.0, 0.0
            elif raw_xm > 1e-6:
                scale = override_val / raw_xm
                new_xp = round(max(0.0, raw_xp * scale), 3)
                new_xm = round(override_val, 1)
                av = round(min(1.0, override_val / 90.0), 3)
            else:
                fx_cnt = max(1, len((w or {}).get("fixtures") or []))
                new_xp = round(max(0.0, fallback_rate * override_val * fx_cnt), 3)
                new_xm = round(override_val * fx_cnt, 1)
                av = round(min(1.0, override_val / 90.0), 3)
            adjusted_weeks.append({"gw": gw, "xpts": new_xp, "xmins": new_xm, "avail": av})
            continue

        # Check if week 0 already had live availability applied by vortex_math_site.overlay_live_availability
        already_overlaid_w0 = (
            i == 0
            and w is not None
            and (
                bool(w.get("live_availability_overlay"))
                or (flag is not None and factors[0] == 0.0 and raw_xp == 0.0 and raw_xm == 0.0)
                or (flag is not None and flag["code"] == "DOUBT" and raw_xm <= 90.0 * factors[0] + 2.0 and raw_xm < 80.0)
            )
        )
        fac = 1.0 if already_overlaid_w0 else factors[i]
        new_xp = round(max(0.0, raw_xp * fac), 3)
        new_xm = round(max(0.0, raw_xm * fac), 1)
        adjusted_weeks.append({"gw": gw, "xpts": new_xp, "xmins": new_xm, "avail": factors[i]})

    if override_val is not None:
        ovr_int = int(round(override_val))
        flag = {
            "code": "OVR",
            "label": f"xMins {ovr_int}m",
            "returnGw": None,
            "returnText": f"Manual override: {ovr_int} min/GW",
            "news": flag["news"] if flag else str(player.get("news") or ""),
            "chance": flag["chance"] if flag else player.get("chance"),
        }

    return {
        "weeks": adjusted_weeks,
        "factors": factors,
        "flag": flag,
        "xmins_override": override_val,
    }
