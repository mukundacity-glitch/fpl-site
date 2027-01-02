"""Authenticated VORTEX web adapter. All computation completes in the request.

The original local app remains unchanged. Browser-side calls replace process-local
job polling, so a second invocation never needs the first invocation's memory.
"""
import gzip
from functools import lru_cache
import hashlib
import hmac
import io
import json
import math
import os
import re
import threading
import time
from base64 import b64encode
from http import HTTPStatus
from urllib.error import HTTPError, URLError
from urllib.parse import quote, parse_qs, urlsplit
import urllib.request

import FPL_VORTEX_9_1_0 as vortex
import home_pitch_matrix
import home_premium
import home_history
import graphic_share
import rival_tracker
import mini_league
import team_state
import plan_pitch_controls
import asyncio
import site_competitions
import site_market
import home_live_tracker
import player_advanced_stats
import vortex_continuity
from pathlib import Path

# Fast-revert toggle for the isolated Home tab (#pitch) redesign stylesheet.
# Set to False (or delete ui_upgrade/home-redesign.css) to revert instantly.
HOME_REDESIGN_ENABLED = True
# Fast-revert toggle for Home tab "fix 1" (ui_upgrade/home-fix-1.css).
# Set to False to revert fix 1 instantly without touching other tabs.
HOME_FIX_1_ENABLED = True
# Fast-revert toggle for Home tab "fix 2" (ui_upgrade/home-fix-2.css — pitch head-crop fix only).
HOME_FIX_2_ENABLED = True
# Fast-revert toggle for Home tab "fix 3" (Spotlight Fixture OPP[H/A] + team logo only).
HOME_FIX_3_ENABLED = True
# Fast-revert toggle for Home tab Premier League light theme (ui_upgrade/home-pl-light.css).
HOME_PL_LIGHT_ENABLED = True
# Fast-revert toggle for Fixtures tab "fix 4" (ui_upgrade/fixtures-fix-4.css — Fixtures tab only).
FIXTURES_FIX_4_ENABLED = True
# Fast-revert toggle for Fixtures tab Premier League light theme (ui_upgrade/fixtures-pl-light.css).
FIXTURES_PL_LIGHT_ENABLED = True
# Fast-revert toggle for remaining tabs & global PL shell chrome (ui_upgrade/pages-pl-light.css).
PAGES_PL_LIGHT_ENABLED = True
# Fast-revert toggle for Plan tab "fix 5" (ui_upgrade/plan-fix-5.css — Plan tab only).
# Set to False to revert fix 5 instantly without touching other tabs.
PLAN_FIX_5_ENABLED = True
# Fast-revert toggle for Plan tab "fix 6" (ui_upgrade/plan-fix-6.css — exact 1-page pitch fit only).
# Set to False to revert fix 6 instantly without touching fix 5 or other tabs.
PLAN_FIX_6_ENABLED = True
# Fast-revert toggle for Rival Tracker tab "fix 7" (ui_upgrade/rivals-fix-7.css — Rival Tracker only).
# Set to False to revert fix 7 instantly without touching other tabs.
RIVALS_FIX_7_ENABLED = True
# Fast-revert toggle for Rival Tracker tab "fix 8" (ui_upgrade/rivals-fix-8.css — Rival Tracker only).
# Set to False to revert fix 8 instantly without touching fix 7 or other tabs.
RIVALS_FIX_8_ENABLED = True
# Fast-revert toggle for Rival Tracker tab "Fix A" (ui_upgrade/rivals-fix-a.css — Rival Tracker only).
# Set to False to revert Fix A instantly without touching Fix 7/8 or other tabs.
RIVALS_FIX_A_ENABLED = False
# Fast-revert toggle for Rival Tracker tab "Fix B" (ui_upgrade/rivals-fix-b.css — Rival Tracker only).
# Set to False to revert Fix B instantly without touching Fix 7/8 or other tabs.
RIVALS_FIX_B_ENABLED = True
# Fast-revert toggle for Rival Tracker tab "Fix C" (ui_upgrade/rivals-fix-c.css — Rival Tracker only).
# Set to False to revert Fix C instantly without touching Fix 7/8/B or other tabs.
RIVALS_FIX_C_ENABLED = True
# Fast-revert toggle for Mini-Leagues tab "Fix ML-A" (ui_upgrade/minileague-fix-a.css — Mini-Leagues only).
# Set to False to revert Fix ML-A instantly without touching any other tab.
MINILEAGUE_FIX_A_ENABLED = False
# Fast-revert toggle for Mini-Leagues tab "Fix ML-B" (ui_upgrade/minileague-fix-b.css — Mini-Leagues only).
# Set to False to revert Fix ML-B instantly without touching any other tab.
MINILEAGUE_FIX_B_ENABLED = True
# Fast-revert toggle for Mini-Leagues tab "Fix AC" (ui_upgrade/minileague-fix-ac.css — Mini-Leagues only).
# Set to False to revert Fix AC instantly back to Fix ML-B without touching any other tab.
MINILEAGUE_FIX_AC_ENABLED = True
# Fast-revert toggle for Mini-Leagues tab "AT" (ui_upgrade/minileague-fix-at.css — Mini-Leagues only).
# Set to False to revert AT instantly back to Fix AC without touching any other tab.
MINILEAGUE_FIX_AT_ENABLED = True
# Fast-revert toggle for Mini-Leagues tab "XY" (ui_upgrade/minileague-fix-xy.css — Mini-Leagues only).
# Set to False ("revert XY" / "xr") to revert XY instantly without touching AT or any other tab.
MINILEAGUE_FIX_XY_ENABLED = True
# Fast-revert toggle for Mini-Leagues desktop/web view fix (ui_upgrade/minileague-fix-bb.css — >= 1024px only).
# Set to False ("revert bb") to revert Mini-Leagues desktop fix instantly without touching mobile or any other tab.
MINILEAGUE_FIX_BB_ENABLED = True
# Fast-revert toggle for Mini-Leagues Premium Light redesign (ui_upgrade/minileague-redesign.css — #minileague only).
MINILEAGUE_REDESIGN_ENABLED = True
# Fast-revert toggle for "TASK ZZ" (ui_upgrade/ui-zz.css — remove 5 unused Analytics & Tools tabs + heading parity).
# Set to False ("revert ZZ") to revert ZZ instantly without touching XY or any other tab.
UI_ZZ_ENABLED = True
# Fast-revert toggle for "TASK A1" (ui_upgrade/a1-light.css — unified light mode matching reference dashboard).
# Set to False ("Revert A1") to revert Task A1 cleanly without affecting dark mode.
UI_A1_ENABLED = False
# Fast-revert toggle for "TASK A2 / Fix 2" (ui_upgrade/a2-light-fixes.css — subheading hover & pop-up table header/footer contrast fixes).
# Set to False ("revert 2") to revert Fix 2 cleanly without affecting Task A1 or dark mode.
UI_A2_ENABLED = False
# Fast-revert toggle for "TEST 100" (ui_upgrade/test-100-light.css — global subtle-lavender Light Mode).
# Set to False ("Revert 100") to revert TEST 100 instantly without affecting dark mode or pitch cards.
UI_TEST_100_ENABLED = True
# Fast-revert toggle for "TEST BB" (ui_upgrade/test-bb-rank.css + test-bb-rank.js — Home Current GW only).
# Set to False ("revert BB") to revert TEST BB instantly without affecting anything else.
UI_TEST_BB_ENABLED = True
# Fast-revert toggle for "Fix C" (ui_upgrade/fix-c-prices.css + fix-c-prices.js — Prices page only).
# Set to False ("revert C") to revert Fix C instantly without affecting anything else.
UI_FIX_C_ENABLED = True
# Fast-revert toggle for "Fix BB" (ui_upgrade/fix-bb-optimize.css + fix-bb-optimize.js — Optimize tab #planner only).
# Set to False ("Revert BB") to revert Fix BB instantly without touching any other tab or file behavior.
UI_FIX_BB_ENABLED = True
# Fast-revert toggle for "Task GG2" (Optimize tab FT unification, incomplete-history estimation, and manual FT override).
# Set to False ("revert gg2") to revert Task GG2 Optimize UI enhancements cleanly.
UI_GG2_ENABLED = True
# Fast-revert toggle for "FIX 100" (ui_upgrade/fix-100-share.css + gated hooks in graphic_share.py — Home & Plan share + Home mobile order only).
# Set to False ("REVERT 100") to revert instantly back to exact prior condition.
UI_FIX_100_ENABLED = False

def _yt_feed_five(xml, cid):
    """Keep the five newest unique uploads from the configured channel."""
    import xml.etree.ElementTree as ET
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
    rows = []
    for entry in ET.fromstring(xml).findall("a:entry", ns):
        vid = entry.findtext("yt:videoId", default="", namespaces=ns)
        owner = entry.findtext("yt:channelId", default="", namespaces=ns)
        if owner != cid or not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
            continue
        rows.append({"video_id": vid, "title": entry.findtext("a:title", default="FPL VORTEX", namespaces=ns),
                     "published": entry.findtext("a:published", default="", namespaces=ns),
                     "channel_id": cid, "stale": False})
    rows.sort(key=lambda row: row["published"], reverse=True)
    unique = list({row["video_id"]: row for row in reversed(rows)}.values())
    unique.sort(key=lambda row: row["published"], reverse=True)
    if not unique:
        raise ValueError("No public uploads returned")
    return {**unique[0], "videos": unique[:5]}


vortex._yt_feed_latest = _yt_feed_five


_slots = threading.BoundedSemaphore(16)
_forecast_slots = threading.BoundedSemaphore(1)
_FORECAST_ROUTES = frozenset({
    "/api/players", "/api/player-stats",
    "/api/team-matrix", "/api/plan-fixture-matrix", "/api/home-history",
    "/api/home-competition-fdr", "/api/home-rotation-fdr", "/api/rivals-market",
    "/api/rivals/rank-ladder", "/api/planner-paths", "/api/hub/vortex-math-candidate",
    "/api/hub/metrics", "/api/squad", "/api/optimize", "/api/transfers", "/api/chips",
    "/api/chip-strategy", "/api/chip-strategy-recalc", "/api/chip-candidates", "/api/backtest",
})
_home_fixture_slot = threading.BoundedSemaphore(6)
# Historical safety lookups must not occupy interactive analytical request slots.
_safety_slots = threading.BoundedSemaphore(8)
_history_lock = threading.Lock()
_history_cache = None
_history_raw = None
_history_gz = None
_history_cached_at = 0.0
_api_cache_lock = threading.Lock()
_api_cache = {}
# Bound actual retained response bytes, including compressed copies. A count-only
# limit admitted up to 97 large player/squad responses and kept expired payloads
# indefinitely until eviction. This budget is independent of forecast mathematics.
_API_CACHE_MAX_BYTES = 24 * 1024 * 1024
_API_CACHE_MAX_ENTRIES = 96


def _api_cache_size(entry):
    return len(entry[3]) + (len(entry[4]) if entry[4] is not None else 0)


def _api_cache_prune(now, stamp):
    # Call with the lock held.
    for key, entry in list(_api_cache.items()):
        if entry[0] <= now or entry[2] != stamp:
            _api_cache.pop(key, None)


def _api_cache_get(key):
    now, stamp = time.monotonic(), _feed_stamp()
    with _api_cache_lock:
        _api_cache_prune(now, stamp)
        entry = _api_cache.pop(key, None)
        if entry is not None:
            _api_cache[key] = entry  # most recently used
            return entry[3:]
    return None


def _api_cache_put(key, ttl, raw, compressed, content_type, cache_control):
    now, stamp = time.monotonic(), _feed_stamp()
    entry = (now + ttl, now, stamp, raw, compressed, content_type, cache_control)
    size = _api_cache_size(entry)
    with _api_cache_lock:
        _api_cache_prune(now, stamp)
        _api_cache.pop(key, None)
        if size > _API_CACHE_MAX_BYTES or ttl <= 0:
            return
        used = sum(_api_cache_size(item) for item in _api_cache.values())
        while _api_cache and (len(_api_cache) >= _API_CACHE_MAX_ENTRIES
                              or used + size > _API_CACHE_MAX_BYTES):
            expired = _api_cache.pop(next(iter(_api_cache)))
            used -= _api_cache_size(expired)
        _api_cache[key] = entry

_CACHEABLE_TTL = {
    "/api/players": 30.0,
    "/api/player-stats": 30.0,
    "/api/player-advanced-stats": 300.0,
    "/api/team-matrix": 300.0,
    "/api/plan-fixture-matrix": 300.0,
    "/api/home-bootstrap": 180.0,
    "/api/catalog": 300.0,
    "/api/rivals-market": 120.0,
    "/api/rivals/rank-ladder": 300.0,
    "/api/fantasy-deadlines": 300.0,
    "/api/home-competition-fdr": 300.0,
    "/api/home-rotation-fdr": 180.0,
    "/api/gw-stats": 8.0,
    "/api/home-fixtures": 8.0,
    "/api/live-prices": 15.0,
}


def clear_api_cache():
    with _api_cache_lock:
        _api_cache.clear()


def bust_live_caches(clear_history=True, min_age=0.0):
    import vortex_math_bridge as vmb
    global _history_cache, _history_raw, _history_gz, _history_cached_at
    now = time.time()
    if min_age <= 0:
        vortex.CACHE.clear()
        vortex.CACHE_META.clear()
        vortex._FPL_RETRY_AFTER.clear()
    else:
        for k in list(vortex.CACHE.keys()):
            ts = vortex.CACHE.get(k, (0,))[0]
            age = now - (ts or 0)
            limit = max(min_age, 10.0) if k in ("bootstrap-static/", "fixtures/") else min_age
            if age > limit:
                vortex.CACHE.pop(k, None)
                vortex.CACHE_META.pop(k, None)
                vortex._FPL_RETRY_AFTER.pop(k, None)
    vmb.refresh_published_head()
    clear_api_cache()
    try:
        _web_html_bytes.cache_clear()
    except Exception:
        pass
    if clear_history:
        with _history_lock:
            _history_cache = None
            _history_raw = None
            _history_gz = None
            _history_cached_at = 0.0


def is_public_mode():
    return os.environ.get("VORTEX_PUBLIC_MODE", "").strip().lower() in ("1", "true", "yes")


_RATE_LOCK = threading.Lock()
_RATE_BUCKETS = {}
_RATE_MAX_CLIENTS = 4096
_RATE_LIMITS = {
    "compute": (15, 60.0),
    "refresh": (4, 60.0),
    "api": (120, 60.0),
}
_REFRESH_COOLDOWN_SEC = 20.0
_last_global_refresh = 0.0


def _client_ip(environ):
    if os.environ.get("VERCEL") == "1":
        for hdr in ("HTTP_X_VERCEL_FORWARDED_FOR", "HTTP_X_REAL_IP"):
            val = (environ.get(hdr) or "").split(",")[0].strip()
            if val:
                return val[:64]
    xff = (environ.get("HTTP_X_FORWARDED_FOR") or "").strip()
    if xff:
        parts = [p.strip() for p in xff.split(",") if p.strip()]
        if parts:
            if os.environ.get("K_SERVICE") or os.environ.get("RENDER") or os.environ.get("VORTEX_TRUST_PROXY") == "1":
                return parts[-1][:64]
            return parts[0][:64]
    return (environ.get("REMOTE_ADDR") or "unknown").strip()[:64] or "unknown"


def check_rate_limit(environ, path, method):
    rate_on = is_public_mode() or os.environ.get("VORTEX_RATE_LIMIT", "").strip().lower() in ("1", "true", "yes")
    if not rate_on or not path.startswith("/api/") or path == "/api/preview-health":
        return True, 0
    if path == "/api/refresh":
        kind = "refresh"
    elif method == "POST" and (path in _POST or path == "/api/planner-jobs"):
        kind = "compute"
    else:
        kind = "api"
    limit, window = _RATE_LIMITS[kind]
    ip = _client_ip(environ)
    key = (kind, ip)
    now = time.monotonic()
    with _RATE_LOCK:
        cutoff = now - window
        hits = [t for t in _RATE_BUCKETS.get(key, ()) if t > cutoff]
        if len(hits) >= limit:
            retry_after = max(1, math.ceil(window - (now - hits[0])))
            _RATE_BUCKETS[key] = hits
            return False, retry_after
        if key not in _RATE_BUCKETS and len(_RATE_BUCKETS) >= _RATE_MAX_CLIENTS:
            for k in list(_RATE_BUCKETS):
                _, w = _RATE_LIMITS[k[0]]
                kept = [t for t in _RATE_BUCKETS[k] if t > now - w]
                if kept:
                    _RATE_BUCKETS[k] = kept
                else:
                    del _RATE_BUCKETS[k]
            if len(_RATE_BUCKETS) >= _RATE_MAX_CLIENTS:
                _RATE_BUCKETS.pop(next(iter(_RATE_BUCKETS)), None)
        hits.append(now)
        _RATE_BUCKETS[key] = hits
        return True, 0


def claim_refresh_slot():
    global _last_global_refresh
    now = time.monotonic()
    with _RATE_LOCK:
        remaining = _REFRESH_COOLDOWN_SEC - (now - _last_global_refresh)
        if _last_global_refresh > 0.0 and remaining > 0.0:
            return False, max(1, math.ceil(remaining))
        _last_global_refresh = now
        return True, 0


_CLIENT_FIXTURE_KEYS = frozenset({
    "gw", "opp", "opp_short", "home", "fdr", "xg",
    "cs_pct", "cs_probability", "clean_sheet_probability", "win_probability",
    "xpts", "xmins", "expected_goals", "expected_assists",
    "blank", "label", "projected_goals_raw",
    "goal_points", "assist_points", "clean_sheet_points", "save_points", "bonus_points", "defcon_points",
})


_STRIP_WEEK_KEYS = (
    "scenarios", "minutes_bins", "congestion_flags", "diagnostics",
    "p_min_0", "p_min_1_59", "p_min_60_89", "p_min_90",
    "congestion_factor", "rest_days", "set_piece_role", "price_change_signal",
    "p_appear", "appearance_probability", "sixty_probability", "sixty_minute_probability",
    "joint_minute_risk_available", "minute_event_violations", "live_availability_overlay",
)


def _strip_player_scenarios(raw_bytes):
    try:
        data = json.loads(raw_bytes)
        players = data.get("players")
        if isinstance(players, list):
            for p in players:
                if not isinstance(p, dict):
                    continue
                p.pop("photo_urls", None)
                p.pop("badge_urls", None)
                p.pop("display_fixtures", None)
                for w in p.get("weeks") or ():
                    if isinstance(w, dict):
                        for wk in _STRIP_WEEK_KEYS:
                            w.pop(wk, None)
                        fxs = w.get("fixtures")
                        if isinstance(fxs, list):
                            w["fixtures"] = [
                                {k: fv for k, fv in fx.items() if k in _CLIENT_FIXTURE_KEYS}
                                if isinstance(fx, dict) else fx
                                for fx in fxs
                            ]
        return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    except Exception:
        return raw_bytes


def _feed_stamp():
    return (
        int(vortex.CACHE_META.get("bootstrap-static/", 0)) // 300,
        int(vortex.CACHE_META.get("fixtures/", 0)) // 300,
    )


def _send_precompressed(environ, start_response, code, raw_body, gz_body, content_type, extra=(), cache_control="no-store"):
    headers = [("Content-Type", content_type), ("Cache-Control", cache_control),
               ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"),
               ("Referrer-Policy", "no-referrer")]
    body = raw_body
    if gz_body is not None and "gzip" in environ.get("HTTP_ACCEPT_ENCODING", "").lower() and ("json" in content_type or "text/" in content_type):
        body = gz_body
        headers.extend([("Content-Encoding", "gzip"), ("Vary", "Accept-Encoding")])
    headers.append(("Content-Length", str(len(body))))
    start_response(f"{code} {HTTPStatus(code).phrase}", headers + list(extra))
    return [b"" if environ.get("REQUEST_METHOD") == "HEAD" else body]

_MAX_BODY = 128 * 1024
_POST = {"/api/squad", "/api/optimize", "/api/transfers", "/api/planner-paths",
         "/api/chips", "/api/chip-strategy", "/api/chip-strategy-recalc", "/api/chip-candidates", "/api/backtest"}
_INSIGHT_PLAYER_FIELDS = frozenset("""
id code photo first_name second_name web_name team element_type status removed
now_cost cost_change_event selected_by_percent chance_of_playing_next_round news news_added
transfers_in_event transfers_out_event price_change_calibrating price_change_hourly_rate
price_change_locked_until price_change_percent price_change_projections
total_points minutes goals_scored assists clean_sheets defensive_contribution saves bonus bps
yellow_cards red_cards expected_goals expected_assists expected_goal_involvements
""".split())
vortex.CACHE_DIR = "/tmp/vortex-cache"
os.makedirs(vortex.CACHE_DIR, exist_ok=True)


def _replace_once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError("VORTEX web integration anchor changed")
    return text.replace(old, new, 1)


def _replace_between(text, start, end, replacement):
    if text.count(start) != 1:
        raise RuntimeError("VORTEX web integration start changed")
    i = text.index(start)
    j = text.index(end, i)
    return text[:i] + replacement + text[j:]


PREMIUM_STYLE = r"""
/* VORTEX premium visual system — presentation only.
   Data-cell fills, player photography, pitch art, status and action semantics
   retain their established component styles. No markup, data or JS changes. */
:root {
  --bg:#0B101D;
  --panel:#0E1525;
  --panel2:#141D30;
  --line:rgba(255,255,255,0.08);
  --text:#F8FAFC;
  --muted:#94A3B8;
  --vx-surface:#0B101D;
  --vx-control:#151F33;
  --vx-control-edge:rgba(255,255,255,0.14);
  --vx-accent:#F5C451;
  --vx-action:#087d60;
  --vx-blue:#205fb7;
  --vx-danger:#be2340;
  --vx-confirm:#43df8c;
  --vx-radius:10px;
  --vx-panel-radius:14px;
  --vx-gap:8px;
  --vx-font:'Inter',system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;
}
@media (prefers-color-scheme: light){
  html:not([data-theme="dark"]){
    --bg:#F2F0F9;
    --panel:#FFFFFF;
    --panel2:#F6F4FC;
    --line:#D9DCE8;
    --text:#24324B;
    --muted:#536079;
    --vx-surface:#F2F0F9;
    --vx-control:#F0EEF8;
    --vx-control-edge:#BFC5D9;
    --vx-accent:#3949AB;
    --ds-header-bg:rgba(255,255,255,0.95);
    --ds-dock-bg:rgba(255,255,255,0.96);
    background:#F2F0F9;
    color:#24324B;
    color-scheme:light;
  }
}
html[data-theme="light"]{
  --bg:#F2F0F9;
  --panel:#FFFFFF;
  --panel2:#F6F4FC;
  --line:#D9DCE8;
  --text:#24324B;
  --muted:#536079;
  --vx-surface:#F2F0F9;
  --vx-control:#F0EEF8;
  --vx-control-edge:#BFC5D9;
  --vx-accent:#3949AB;
  --ds-header-bg:rgba(255,255,255,0.95);
  --ds-dock-bg:rgba(255,255,255,0.96);
  background:#F2F0F9;
  color:#24324B;
  color-scheme:light;
}
html,body{font-family:var(--vx-font);-webkit-font-smoothing:antialiased}
body{line-height:1.4}
button,input,select,textarea{font-family:inherit}
button,summary,a,input,select,textarea{-webkit-tap-highlight-color:transparent}
.top{background:var(--ds-header-bg,rgba(10,14,23,0.86));border-bottom:1px solid var(--line);box-shadow:0 4px 16px rgba(0,0,0,0.18);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px)}
html[data-theme="light"] .top{background:rgba(255,255,255,0.95);border-bottom:1px solid #D9DCE8;box-shadow:0 1px 4px rgba(19,27,56,0.06)}
.top .brand{align-items:center}
.top .wordmark{letter-spacing:.055em!important;font-weight:900}
.top .brandText small{letter-spacing:.12em!important;color:var(--muted)!important}
.top .mp-top-title{color:var(--vx-accent);text-shadow:none}
.top .themeSw{background:var(--vx-control);border-color:var(--vx-control-edge);border-radius:var(--vx-radius);gap:3px;padding:3px;box-shadow:none}
html[data-theme=light] .top .themeSw{background:#F6F4FC;border-color:#BFC5D9}
html[data-theme=light] .top .themeSw button{color:#536079}
html[data-theme=light] .top .themeSw button.on{background:#E9E7FA;color:#3949AB}
.top .themeSw i{display:none}
.top .themeSw button{display:grid;place-items:center;flex:0 0 auto;min-width:40px;width:40px;height:40px;padding:0;border-radius:8px;color:var(--muted);opacity:1;font-size:0;position:relative}
.top .themeSw button svg{display:block;width:20px;height:20px;flex:none}
.top #themeToggle{border:1px solid var(--vx-control-edge);border-radius:50%;background:var(--vx-control);box-shadow:0 1px 3px rgba(0,0,0,0.16)}
.top #themeToggle .vx-theme-moon{display:none}
html[data-theme=light] .top #themeToggle .vx-theme-sun{display:none}
html[data-theme=light] .top #themeToggle .vx-theme-moon{display:block}
.top .themeSw button.on{background:var(--vx-control-edge);color:var(--vx-accent)}
.top .themeSw button:not(.on):hover{color:var(--vx-accent)}
.top .themeSw button:focus-visible{outline:2px solid var(--vx-accent);outline-offset:1px}
@media(max-width:420px){.top .themeSw button{min-width:36px;width:36px;height:36px}}
@media(min-width:1024px){.footer,nav.footer{display:none!important}}
.footer:has(#tabsBottom:empty){display:none}
@media(max-width:560px){
 .footer #tabsBottom{display:grid;grid-template-columns:1fr 1fr 1.2fr 1.2fr 1.7fr 1fr;gap:2px}
 .footer #tabsBottom button.tab{min-width:0;padding-inline:0;text-transform:none;letter-spacing:0;font-size:clamp(8px,2.4vw,11px)!important}
}
.footer{background:var(--ds-dock-bg,rgba(17,24,39,0.88));border-color:var(--line);box-shadow:0 -4px 18px rgba(0,0,0,0.22);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px)}
html[data-theme="light"] .footer,html[data-theme="light"] nav.footer{background:rgba(255,255,255,0.96);border-top:1px solid #D9DCE8;box-shadow:0 -4px 16px rgba(19,27,56,0.08)}
html[data-theme="light"] .footer #tabsBottom .tab,html[data-theme="light"] .footer #tabsBottom #moreBtn{background:#F0EEF8;border-color:#D9DCE8;color:#17243D}
html[data-theme="light"] .footer #tabsBottom .tab.active,html[data-theme="light"] .footer #tabsBottom .tab[data-tab=pitch].active,html[data-theme="light"] .footer #tabsBottom #moreBtn.active{background:#E9E7FA;border-color:#3949AB;color:#3949AB;box-shadow:inset 0 -3px #3949AB}
html[data-theme="light"] .toast{background:#FFFFFF;border-color:#D9DCE8;color:#131B38;box-shadow:0 10px 26px rgba(19,27,56,0.12)}
html[data-theme="light"] #vxCommunityStrip{background:#FFFFFF;border:1px solid #D9DCE8;color:#131B38}
html[data-theme="light"] .plannerLoading,html[data-theme="light"] .tpLoading,html[data-theme="light"] .tpEmpty{background:#FAF9FE;border-color:#D9DCE8;color:#536079}
html[data-theme="light"] .modal{background:rgba(19,27,56,0.42)}
.footer #tabsBottom .tab{background:var(--vx-control);border-color:var(--vx-control-edge);border-radius:var(--vx-radius);color:var(--text);font-weight:750;letter-spacing:.02em;box-shadow:none}
.footer #tabsBottom .tab.active,.footer #tabsBottom .tab[data-tab=pitch].active{background:var(--ds-cyan-soft,rgba(34,211,238,0.14));border-color:var(--nav-accent,var(--vx-accent));box-shadow:inset 0 -3px var(--nav-accent,var(--vx-accent));color:var(--vx-accent)}
.page .card,#pitch .vxHomeGrid .hp,#pitch .homeSquad,#pitch .homeMatrix,#pitch .hpCard,#manualplan .mp-main,#manualplan .mp-market,#manualplan .mp-grid>.mp-fixturepanel,#players .vx-panel,#planner .tp90Landing,#planner .tp90Control,#planner .tp90Paths,#planner .tp90Market,#planner .tp90Draft,#rivals .rv-panel,#minileague .ml-panel{
  background:var(--panel);border-color:var(--line);border-radius:var(--vx-panel-radius);box-shadow:var(--shadow-sm,0 3px 10px rgba(0,0,0,0.16))
}
.page .card{padding:12px;margin-block:9px}
.page .sectionHead,.page .hpHead,.page .mp-sectionbar,.page .vx-heading,.page .ml-heading{gap:var(--vx-gap)}
.page .sectionHead h2,.page .card>h2,.page .card>h3,.page .hpHead h3,#manualplan .mp-sectionbar h3,#players .vx-heading h2,#planner .tp90Hero h2,#planner .tp90Head h2,#planner .tp90ControlTitle h3,#planner .tp90Paths h3,#planner .tp90Market h3,#minileague h2,#minileague h3{
  color:var(--vx-accent);font-weight:850;letter-spacing:.015em;line-height:1.2
}
.page .card>h2,.page .sectionHead h2{font-size:clamp(16px,1.4vw,22px)}
.page .card>h3{font-size:clamp(14px,1.15vw,19px)}
#rivals h2{background:none;color:var(--vx-accent);letter-spacing:.035em}
#rivals h3:not(.rv-history-heading){color:var(--vx-accent)}
#minileague h2{color:var(--vx-accent)}
#manualplan .mp-sectionbar h3{font-size:clamp(14px,1.25vw,19px)}
/* Unadorned controls share the same surface and text. Status-specific,
   destructive, history, chip, forecast and provider-brand colors are excluded. */
.page .btn:where(:not(.primary,.gold,.red,.mp-history,.rv-compare-btn,.rv-remove-btn,.rv-filter-active,.ml-active,.tpNew)),
#rivals .btn:where(:not(.primary,.gold,.red,.rv-compare-btn,.rv-remove-btn,.rv-filter-active,.ml-active)),
#minileague .btn:where(:not(.primary,.gold,.red,.ml-active)),
#players .vx-btn:not(.vx-on),.page .iconBtn,.page .hpChip:not(.on),.page .hpSeg button:not(.on){
  background:var(--vx-control);color:var(--text);border-color:var(--vx-control-edge);box-shadow:none
}
.page .btn,.page .iconBtn,#rivals .btn,#minileague .btn,#players .vx-btn,.page .hpChip,.page .hpSeg button,#manualplan .mp-plan-actions .mp-more summary{
  border-radius:8px;font-weight:750;line-height:1.2
}
.page .btn.primary:not(.mp-history),#rivals .btn.primary,#minileague .btn.primary{
  background:var(--vx-action);border:1px solid #2cac8a;color:#fff;box-shadow:none
}
#players .vx-btn.vx-on,.page .hpChip.on,.page .hpSeg button.on{background:var(--ds-cyan,#22D3EE);border-color:var(--ds-cyan,#22D3EE);color:#06121E}
html[data-theme="light"] #players .vx-btn.vx-on,html[data-theme="light"] .page .hpChip.on,html[data-theme="light"] .page .hpSeg button.on{background:#3949AB;border-color:#3949AB;color:#FFFFFF}
#manualplan .mp-plan-actions .mp-history{background:var(--vx-blue)!important;color:#fff!important}
#manualplan .mp-plan-actions .mp-more summary{background:var(--vx-control);color:var(--text)}
.page .btn:not(:disabled):hover,.page .iconBtn:not(:disabled):hover,#players .vx-btn:not(:disabled):hover{border-color:var(--vx-accent);box-shadow:0 0 0 1px var(--ds-cyan-soft,rgba(34,211,238,0.14))}
.page .btn:disabled,.page .iconBtn:disabled,#players .vx-btn:disabled{cursor:not-allowed}
.page .input,.page input:not([type]):not(.mp-search),.page input[type=text],.page input[type=number],.page input[type=search],.page select,.page textarea{
  background:var(--ds-bg-deep,#06090F);color:var(--text);border-color:var(--vx-control-edge);border-radius:8px
}
.page input::placeholder,.page textarea::placeholder{color:var(--muted)}
.page input[type=checkbox],.page input[type=radio],.page input[type=range]{accent-color:var(--vx-accent)}
.page .tableWrap,.page .mp-tablewrap,.page .rv-scroll,.page .ml-scroll,.page .vx-scroll{border-color:var(--line);scrollbar-color:var(--vx-control-edge) var(--vx-surface)}
.page table{font-variant-numeric:tabular-nums}
#pitch .vxHomeTable{font-family:var(--vx-font)}
#pitch .vxHomeGrid .hpHead{background:var(--panel);border-color:var(--line)}
#pitch .vxHomeTable th{background:var(--panel);color:var(--muted)}
#pitch .vxHomeTable td,#pitch .vxHomeTable th{border-bottom-color:var(--line)}
#pitch .vxTable-forecast .vxForecastPoints{font-size:clamp(14px,1.3vw,20px)!important;font-weight:850}
#pitch .scorebar{height:auto;min-height:39px;align-items:stretch}
#pitch .scorebar .miniK{background:var(--panel);border:1px solid var(--line);box-shadow:none;padding:6px 2px}
#pitch .scorebar .miniK b{font-variant-numeric:tabular-nums}
#pitch .scorebar .miniK span{color:var(--muted);font-size:9px;letter-spacing:.03em}
#pitch .scorebar .vxNetBreakdown{display:block;font-size:clamp(9px,1vw,13px);font-weight:750;line-height:1.2;color:var(--muted);white-space:normal;overflow-wrap:normal;font-variant-numeric:tabular-nums}

.page th{border-bottom-color:var(--line)}
.page td{border-bottom-color:var(--line)}
.page :is(.sectionHead,.hpHead,.mp-sectionbar) h3{line-height:1.2}
.page .miniK,.page .detailStat,.page .chipCard,.page .candRow,.page .rv-metric,.page .ml-kpi,#planner .tp90 .tpKpis>div{
  border-color:var(--line);border-radius:var(--vx-radius);background:var(--panel2)
}
.page .muted,.page .tiny{color:var(--muted)}
.sheet,.mp-profileinner,.mp-popover,.toast,#mpResetDialog{border-radius:var(--vx-panel-radius);border-color:var(--line)}
.sheet{background:var(--panel);border-radius:var(--vx-panel-radius) var(--vx-panel-radius) 0 0}
:where(button,a,input,select,textarea,summary,[tabindex]):focus-visible{outline:2px solid var(--vx-accent);outline-offset:2px}
@media(prefers-reduced-motion:reduce){.page button,.page a,.footer .tab{transition:none!important;animation:none!important}}
@media(max-width:450px){.page .card{padding:8px;margin-block:7px}.page .sectionHead,.page .hpHead,.page .mp-sectionbar,.page .vx-heading,.page .ml-heading{gap:5px}.page .sectionHead h2,.page .card>h2{font-size:16px}.footer #tabsBottom .tab{border-radius:8px}}

/* Audit refinements: preserve compact, information-dense table and pitch
   controls while using the full-size control standard for standalone actions. */
.page .card>.row .btn,.page .card>.filters+.row .btn,#planner .tp90LandingActions .btn,#rivals .rv-controls>.btn,#minileague .ml-tools>.btn{min-height:40px}
.page .btn,.page .iconBtn,.page .hpChip,.page .hpSeg button,#players .vx-btn{transition:background-color .16s ease,border-color .16s ease,box-shadow .16s ease}
.page .btn.red{background:var(--vx-danger);color:#fff;border-color:#e05a72}
#mpResetDialog button{flex:1;min-width:0;font-weight:750;min-height:44px}
#mpResetDialog .mp-dialog-actions{justify-content:stretch}
#mpResetDialog h3{font-weight:800;color:var(--text)}
#mpResetDialog p{color:var(--muted)}
@media(prefers-reduced-motion:reduce){.page button,.page a,.footer .tab{transition:none!important;animation:none!important}}
html body #rivals .rv-vs{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:8px;margin:8px 0}
html body #rivals .rv-vs-card{border:1px solid var(--line);border-radius:var(--vx-panel-radius);background:var(--panel);padding:10px 12px}
html body #rivals .rv-vs-head{display:flex;justify-content:space-between;gap:8px;align-items:flex-start;border-bottom:1px solid var(--line);padding-bottom:6px}
html body #rivals .rv-vs-head strong{display:block;font-size:15px}
html body #rivals .rv-vs-head span{font-size:12px;color:var(--muted)}
html body #rivals .rv-vs-head b{border:1px solid var(--vx-accent);color:var(--vx-accent);border-radius:8px;padding:2px 8px;font-size:11px;white-space:nowrap}
html body #rivals .rv-vs-grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:4px;margin-top:8px;text-align:center}
html body #rivals .rv-vs-grid small{display:block;font-size:10px;color:var(--muted)}
html body #rivals .rv-vs-grid strong{font-size:14px}
html body #rivals .rv-vs-badge{width:34px;height:34px;border-radius:50%;display:grid;place-items:center;font-style:normal;font-weight:900;font-size:12px;border:1px solid var(--vx-control-edge);background:var(--vx-control)}
@media(max-width:700px){html body #rivals .rv-vs{grid-template-columns:1fr}html body #rivals .rv-vs-badge{justify-self:center}html body #rivals .rv-status{margin-left:0;width:100%}}
html body #rivals .rv-vs-head{flex-wrap:wrap;overflow-wrap:anywhere}
@media(max-width:420px){html body #rivals .rv-vs-grid{grid-template-columns:repeat(3,minmax(0,1fr))}}
html body #players table .vx-person small{display:flex!important;flex-wrap:nowrap;align-items:center;gap:1px 4px;white-space:normal!important;font-size:10.5px!important;line-height:1.2}
html body #players table .vx-person small .vxTeamBadge{display:inline-block!important;width:12px!important;height:12px!important;margin:0!important}
html body #players table .vx-person small .vxTeamTrigger{display:none!important}
html body #players table .vx-person small .vx-pos{white-space:nowrap}
@media(max-width:560px){html body #players table .vx-photo{width:32px!important;height:32px!important}html body #players table .vx-person{gap:6px!important}html body #players table .vx-person small{font-size:10px!important}}
"""


def apply_premium_theme(page):
    """Append a CSS-only presentation layer; leave the rendered document intact."""
    return _replace_once(page, "</style></head>", "\n/* VORTEX_PREMIUM_BEGIN */\n" + PREMIUM_STYLE + "\n/* VORTEX_PREMIUM_END */\n</style></head>")


def apply_shared_theme_toggle(page):
    """Replace the legacy pair with one accessible, persistent theme control."""
    old = """<div class="themeSw" id="themeSw" role="group" aria-label="Theme"><button type="button" data-th="light" aria-label="Light mode" aria-pressed="false" onclick="setTheme('light')"><svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/></svg></button><button type="button" data-th="dark" aria-label="Dark mode" aria-pressed="false" onclick="setTheme('dark')"><svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20.5 15.1A9 9 0 0 1 8.9 3.5a9.2 9.2 0 1 0 11.6 11.6Z"/></svg></button></div>"""
    new = """<div class="themeSw" id="themeSw"><button id="themeToggle" type="button" aria-label="Switch to light mode" onclick="setTheme(document.documentElement.getAttribute('data-theme')==='light'?'dark':'light')"><svg class="vx-theme-sun" aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42"/></svg><svg class="vx-theme-moon" aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M20.9 13.35A9 9 0 0 1 10.65 3.1 9 9 0 1 0 20.9 13.35Z"/></svg></button></div>"""
    page = _replace_once(page, old, new)
    return _replace_once(page,
        "document.querySelectorAll('#themeSw button').forEach(b=>{let on=b.dataset.th===t;b.classList.toggle('on',on);b.setAttribute('aria-pressed',String(on))});",
        "let toggle=document.getElementById('themeToggle');if(toggle)toggle.setAttribute('aria-label',t==='light'?'Switch to dark mode':'Switch to light mode');")



def apply_header_branding(page):
    """Use the HD logo as the sole wordmark, with a compact lockup and no duplicate channel text."""
    old = '<div class="brand"><img class="brandLogo" src="/logo.png" alt="FPL VORTEX logo"><div class="brandText"><h1 class="wordmark">FPL VORTEX</h1><small>LIVE SQUAD INTELLIGENCE</small></div></div>'
    new = '<div class="brand vxBrand"><div class="vxBrandLockup"><img class="brandLogo" src="/assets/aistudio/logo_988005b6.png" alt="FPL VORTEX" width="2172" height="724" decoding="async" fetchpriority="high"></div></div>'
    page = _replace_once(page, old, new)
    page = _replace_once(page, '<button id="installBtn"', '<div id="vxDeadline" class="vxDeadline" aria-label="Official FPL deadline"><small id="vxDeadlineTitle">FPL DEADLINE</small><div id="vxDeadlineClock">—</div></div><button id="installBtn"')
    css = """
.top #liveBadge{display:none!important}
.top .topActions{gap:5px!important;flex-wrap:nowrap!important;min-width:0}
.top .vxDeadline{flex:0 0 auto;min-width:99px;box-sizing:border-box;display:grid;gap:2px;text-align:center;padding:5px 7px;border:1px solid var(--ds-border-control,rgba(255,255,255,0.16));border-radius:8px;background:var(--panel2);color:var(--text)}
.top .vxDeadline small{font-size:9px;line-height:1.05;font-weight:850;letter-spacing:.3px;color:var(--ds-mint,#34D399);white-space:nowrap}
.top .vxDeadline #vxDeadlineClock{font-size:15px;line-height:1.1;font-weight:900;font-variant-numeric:tabular-nums;white-space:nowrap}
@media(max-width:400px){.top .vxDeadline{min-width:86px;padding:4px}.top .vxDeadline small{font-size:8px}.top .vxDeadline #vxDeadlineClock{font-size:12px}.top .topActions{gap:3px!important}}
.top:has(.vxBrand){display:grid!important;grid-template-columns:minmax(0,225px) minmax(0,1fr) auto;grid-template-areas:"logo tagline actions";height:80px!important;min-height:0!important;padding-block:2px!important;padding-left:0!important;align-items:center;gap:6px!important;flex-wrap:nowrap!important}
.top .vxBrand{grid-area:logo;display:flex!important;align-items:center!important;justify-content:flex-start!important;min-width:0;width:100%;height:100%;gap:0!important}
.top .vxBrandLockup{display:flex;align-items:center;justify-content:flex-start;min-width:0;width:100%;height:100%}
.top .vxBrand .brandLogo{display:block;width:100%!important;max-width:225px!important;height:auto!important;max-height:100%!important;aspect-ratio:3/1;object-fit:contain!important;object-position:left center;filter:none!important;background:transparent}
html[data-theme=light] .top .vxBrandLockup{height:auto;background:#0F1B3D;border-radius:8px}
.top .vxBrandTagline{grid-area:tagline;justify-self:start;display:block;max-width:100%;margin:0!important;padding:0;background:transparent;color:var(--muted)!important;font-size:10px!important;font-weight:850;letter-spacing:.025em!important;text-align:left;white-space:normal;line-height:1.2!important}
.top:has(.vxBrand)>.topActions{grid-area:actions;justify-self:end}
@media(max-width:650px){
 .top:has(.vxBrand){grid-template-columns:minmax(0,1fr) auto;grid-template-rows:auto auto;grid-template-areas:"logo tagline" "logo actions";height:60px!important;gap:1px 5px!important;align-content:center}
 .top .vxBrand .brandLogo{max-width:165px!important}
 .top .vxBrandTagline{justify-self:end;align-self:end;text-align:right;font-size:8px!important;white-space:nowrap}
 .top:has(.vxBrand)>.topActions{align-self:start}
}
@media(max-width:350px){.top:has(.vxBrand){height:58px!important}.top .vxBrand .brandLogo{max-width:156px!important}.top .vxBrandTagline{font-size:7px!important}}
@media(max-width:650px){body:has(#pitch.active) .top:has(.vxBrand){height:48px!important;padding-block:1px!important}body:has(#pitch.active) .top .vxBrand .brandLogo{max-width:132px!important}body:has(#pitch.active) .top .vxBrandTagline{font-size:7px!important}}

"""
    return _replace_once(page, "</style></head>", css + "\n</style></head>")


def web_html(local_jobs=False):
    page = apply_shared_theme_toggle(home_pitch_matrix.apply(vortex.HTML))
    if not local_jobs:
        page = _replace_between(page, "    let job, savedJob=null; const signature=JSON.stringify(body);",
            "    const data = status.result;",
            """    run.message='Computing VORTEX paths · keep this tab open';tpUpdateProgress(run);
        const result=await api('/api/planner-paths',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body),timeout:295000,retries:2,signal:run.abortCtrl?.signal});
        if(run.cancelled)return;
        const status={result};run.percent=100;run.message='Analysis complete';tpUpdateProgress(run);
    """)
    page = _replace_between(page, "let job=await api('/api/planner-jobs',", "if(!final.result?.paths?.length)",
        "let final={result:await api('/api/planner-paths',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body),timeout:295000,retries:2})};")
    page = _replace_between(page, "  try{let failures=0,first=true;", "  }catch(e){v.refreshMessage='Refresh failed",
        """  try{
    if(!force&&v.rows?.length>=100&&v.updated&&(Date.now()/1000-v.updated)<180){v.refreshMessage='';drawPlayerDb();return}
    let data=typeof window.vxFetchPlayerStats==='function'?await window.vxFetchPlayerStats(force):await api('/api/player-stats'+(force?'?refresh=1':''),{timeout:295000,retries:0});
    if(data&&Array.isArray(data.players)){
      v.rows=data.players;v.meta=data;v.updated=Date.now()/1000;state.playerDb=v.rows;window._vxCompactDb=v.rows;
      state.forecastDiagnostic=data.stale_diagnostic?.reason||'';state.forecastStale=!!data.stale;
      if(data.matrix){state.teamMatrix=data.matrix;HOME.tm=data.matrix;try{renderTeamMatrix();homeRender()}catch(e){console.warn('Home matrix repaint',e)}}
    }
    v.refreshMessage='';drawPlayerDb();
    if(force&&typeof toast==='function')toast('Insights stats & projections refreshed');
""")
    page = _replace_once(page, "let {timeout=22000,retries=0,...fetchOpt}=opt;",
        "let {timeout=295000,retries=0,...fetchOpt}=opt;")
    page = _replace_once(page, "if(e.httpStatus&&e.httpStatus<500)throw e;", "if(e.httpStatus&&e.httpStatus<500&&e.httpStatus!==429)throw e;")
    page = _replace_once(page, "Math.min(5000,700*2**attempt)", "Math.min(12000,2500*2**attempt)")
    page = _replace_once(page, "let {timeout=295000,retries=0,...fetchOpt}=opt;", "let {timeout=60000,retries=1,...fetchOpt}=opt;if(fetchOpt.method==='POST'&&opt.retries===undefined)retries=0;")
    # Coalesce simultaneous Home/Plan matrix loads without changing the data source.
    page = _replace_once(page, "async function ensureTeamMatrix(force=false){", """let vxMatrixRequest=null;
async function ensureTeamMatrix(force=false){
 if(vxMatrixRequest)return vxMatrixRequest;
 if(state.teamMatrix&&!force)return state.teamMatrix;
 vxMatrixRequest=vxLoadTeamMatrix(force);
 try{return await vxMatrixRequest}finally{vxMatrixRequest=null}
}
async function vxLoadTeamMatrix(force=false){""")
    page = page.replace("Check the VORTEX server in Terminal.", "Retry after the server finishes or check the deployment logs.")
    page = page.replace("Check that VORTEX is still running in Terminal.", "Check the network or deployment status.")
    page = _replace_between(page, "navigator.serviceWorker.register('/sw.js?v=", ".catch(()=>{})",
        "navigator.serviceWorker.getRegistrations().then(rs=>Promise.all(rs.map(r=>r.unregister())))")
    # Live rank sampling has separate state and remains explicitly unavailable in this hosted beta.
    page = _replace_once(page, "async function liveRankStart(){",
        "async function liveRankStart(){toast('Live-rank sampling requires a durable worker and is not available in the hosted beta.');return;")
    page = home_live_tracker.apply(apply_header_branding(home_premium.apply(apply_premium_theme(plan_pitch_controls.apply(mini_league.apply(rival_tracker.apply(graphic_share.apply(page))))))))
    # Perform naming and display substitutions only after all original layout
    # anchors have been applied. Null probabilities are unavailable, not 0%.
    for old,new in (("VORTEX Advanced (next GW)","Vortex FPL Data"),("VORTEX Estimated","Vortex FPL Data"),
                    ("VORTEX Advanced","Vortex FPL Data"),("Portable v5","Vortex FPL Data"),
                    ("Running VORTEX chip simulation…","Calculating chip recommendations…"),
                    ("Math.round((m.start_prob||0)*100)","(m.start_prob==null?'—':Math.round(m.start_prob*100))"),
                    ("Math.round((m.p10plus||0)*100)","(m.p10plus==null?'—':Math.round(m.p10plus*100))"),
                    ("Math.round((m.p15plus||0)*100)","(m.p15plus==null?'—':Math.round(m.p15plus*100))"),
                    ("(+m.p90||0).toFixed(1)","(m.p90==null?'—':Number(m.p90).toFixed(1))"),
                    ("sim.p10??0","sim.p10??'—'"),("sim.p90??0","sim.p90??'—'"),
                    ("Math.round((sim.p70plus||0)*100)","(sim.p70plus==null?'—':Math.round(sim.p70plus*100))"),
                    ("Math.round((sim.p80plus||0)*100)","(sim.p80plus==null?'—':Math.round(sim.p80plus*100))"),
                    ("Math.round((sim.p90plus||0)*100)","(sim.p90plus==null?'—':Math.round(sim.p90plus*100))"),
                    ("(+p.next_xpts||0).toFixed(1)","(p.next_xpts==null?'—':Number(p.next_xpts).toFixed(1))"),
                    ("(+p.horizon_xpts||0).toFixed(1)","(p.horizon_xpts==null?'—':Number(p.horizon_xpts).toFixed(1))"),
                    ("(m.start_prob||0)<.70","m.start_prob!=null&&m.start_prob<.70"),
                    ("${p.xmins}m","${p.xmins==null?'—':p.xmins+'m'}")):
        page=page.replace(old,new)
    page = apply_navigation_accessibility(apply_forecast_availability(page))
    if UI_ZZ_ENABLED:
        for removed_sec in (
            '<section id="solver" class="page"></section>',
            '<section id="chips" class="page"></section>',
            '<section id="insights" class="page"></section>',
            '<section id="settings" class="page"></section>',
        ):
            page = page.replace(removed_sec, "")
        page = _replace_once(
            page,
            "function showTab(id){",
            "function showTab(id){if(window.VX_UI_ZZ&&['videos','solver','chips','insights','settings'].includes(id))id='pitch';",
        )
    return page


def apply_navigation_accessibility(page):
    page = _replace_once(page, '<nav class="footer">', '<nav class="footer" aria-label="Primary navigation">')
    more_filter = (
        "const _zzSkip=new Set(['videos','solver','chips','insights','settings']);"
        "panel.innerHTML=TABS.filter(([id])=>!PRIMARY_TABS.includes(id)&&!_zzSkip.has(id)).map(([id,label])=>item(id,label,'moreItem')).join('');"
        if UI_ZZ_ENABLED
        else "panel.innerHTML=TABS.filter(([id])=>!PRIMARY_TABS.includes(id)).map(([id,label])=>item(id,label,'moreItem')).join('');"
    )
    tpl = """function tabs(){
 const labels=Object.fromEntries(TABS);
 const item=(id,label,style)=>`<button class="${style}" data-tab="${id}" aria-controls="${id}">${label}</button>`;
 const footer=document.querySelector('.footer');
 $('#tabsBottom').innerHTML=PRIMARY_TABS.map(id=>item(id,labels[id],'tab')).join('')
  +'<button class="tab" id="moreBtn" aria-expanded="false" aria-controls="moreMenu">More ▴</button>';
 let panel=$('#moreMenu');
 if(!panel){
  panel=document.createElement('div');
  panel.id='moreMenu';
  panel.className='moreMenu';
  footer.prepend(panel);
 }
 __MORE_FILTER__
 const more=$('#moreBtn');
 more.onclick=()=>{
  const open=panel.classList.toggle('open');
  more.setAttribute('aria-expanded',String(open));
  if(open)(panel.querySelector('[aria-current="page"]')||panel.querySelector('button'))?.focus();
 };
 panel.onkeydown=event=>{
  if(event.key!=='Escape')return;
  event.preventDefault();
  event.stopPropagation();
  panel.classList.remove('open');
  more.setAttribute('aria-expanded','false');
  more.focus();
 };
 footer.querySelectorAll('[data-tab]').forEach(button=>{
  button.onclick=()=>showTab(button.dataset.tab);
 });
 moreSync(document.querySelector('main > .page.active')?.id||'pitch');
}
"""
    page = _replace_between(page, "function tabs(){", "function moreSync(", tpl.replace("__MORE_FILTER__", more_filter))
    return _replace_between(page, "function moreSync(", "function showTab(", """function moreSync(id){
 const panel=$('#moreMenu'),more=$('#moreBtn');
 if(panel?.contains(document.activeElement))more?.focus();
 panel?.classList.remove('open');
 if(more){
  more.setAttribute('aria-expanded','false');
  more.classList.toggle('active',!PRIMARY_TABS.includes(id));
 }
 document.querySelectorAll('.footer [data-tab]').forEach(button=>{
  const current=button.dataset.tab===id;
  button.classList.toggle('active',current);
  if(current)button.setAttribute('aria-current','page');
  else button.removeAttribute('aria-current');
 });
}
""")


def apply_forecast_availability(page):
    """Use verified player forecasts in the hosted views and preserve missing values."""
    page = _replace_between(page, "function fallbackPlayerDb(){", "function teamCountAfterOut(",
        """let vxPlayersRequest=null,vxPlayersAt=0;
window._vxPlayerStatsPromise=window._vxPlayerStatsPromise||null;
window.vxFetchPlayerStats=async function vxFetchPlayerStats(force=false){
 if(!force&&window._vxPlayerStatsPromise)return window._vxPlayerStatsPromise;
 if(!force&&vxStats?.rows?.length>=100&&vxStats.updated&&(Date.now()/1000-vxStats.updated)<180){
  return vxStats.meta||{players:vxStats.rows};
 }
 const p=api('/api/player-stats'+(force?'?refresh=1':''),{timeout:295000,retries:0,cache:force?'no-store':'default'}).then(data=>{
  if(data&&Array.isArray(data.players)&&data.players.length){
   if(vxStats){vxStats.rows=data.players;vxStats.meta=data;vxStats.updated=Date.now()/1000}
   state.playerDb=data.players;window._vxCompactDb=data.players;vxPlayersAt=Date.now();
   state.forecastDiagnostic=data.stale_diagnostic?.reason||'';state.forecastStale=!!data.stale;
   if(data.matrix){state.teamMatrix=data.matrix;HOME.tm=data.matrix}
  }
  return data;
 }).finally(()=>{if(window._vxPlayerStatsPromise===p)window._vxPlayerStatsPromise=null});
 window._vxPlayerStatsPromise=p;
 return p;
};
async function ensurePlayerDb(force=false){
 if(!force&&vxStats?.rows?.length>=100&&(vxStats.rows[0]?.weeks?.length||0)>=8){
   state.playerDb=vxStats.rows;
   window._vxCompactDb=vxStats.rows;
   vxPlayersAt=vxPlayersAt||Date.now();
   return state.playerDb;
 }
 if(!force&&window._vxCompactDb?.length>=100&&(window._vxCompactDb[0]?.weeks?.length||0)>=8){
   state.playerDb=window._vxCompactDb;
   vxPlayersAt=vxPlayersAt||Date.now();
   return state.playerDb;
 }
 if(!force&&window._vxPlayerStatsPromise){
   const d=await window._vxPlayerStatsPromise.catch(()=>null);
   if(Array.isArray(d?.players)&&d.players.length)return d.players;
 }
 if(vxPlayersRequest&&!force)return vxPlayersRequest;
 if(!force&&state.playerDb?.length&&Date.now()-vxPlayersAt<60000)return state.playerDb;
 vxPlayersRequest=api('/api/players?horizon=8'+(force?'&refresh=1':'')).then(data=>{
   if(!Array.isArray(data.players))throw Error('Verified player data unavailable.');
   state.playerDb=data.players;
   window._vxCompactDb=data.players;
   vxPlayersAt=Date.now();
   state.forecastDiagnostic=data.stale_diagnostic?.reason||'';
   state.forecastStale=!!data.stale;
   return state.playerDb;
 });
 try{return await vxPlayersRequest}
 catch(error){if(!force)state.playerDb=null;throw error}
 finally{vxPlayersRequest=null}
}
""")
    page = _replace_between(page, "function horizonXP(", "function vortexMetricRound(",
        """function vxForecastSum(values){
 return values.length&&values.every(Number.isFinite)?values.reduce((sum,n)=>sum+n,0):null;
}
function vxForecastLabel(value,digits=1){return Number.isFinite(value)?value.toFixed(digits):'—'}
function vxForecastPercent(value){return Number.isFinite(value)?Math.round(value*100)+'%':'—'}
function horizonXP(player,weeks=6){
 const rows=player?.weeks??[];
 return weeks>0&&rows.length>=weeks?vxForecastSum(rows.slice(0,weeks).map(w=>w.xpts)):null;
}
""")
    page = _replace_between(page, "function projectedScore(){", "function liveScore(){",
        """function projectedScore(){
 const lineup=currentLineup(),starters=lineup.starters??[],captain=starters.find(p=>p.id===capId());
 if(starters.length!==11)return null;
 const values=[...starters.map(p=>p.next_xpts),captain?.next_xpts];
 if(state.activeChip==='BB'){
   if(lineup.bench?.length!==4)return null;
   values.push(...lineup.bench.map(p=>p.next_xpts));
 }
 if(state.activeChip==='TC')values.push(captain?.next_xpts);
 return vxForecastSum(values);
}
""")
    page = _replace_between(page, "async function insLoad(){", "function insStamp(){",
        """async function insLoad(force=false){
 state.insDb=await ensurePlayerDb(force);
 state.insAt=Date.now();
 state.insLive=true;
 return state.insDb;
}
""")
    page = _replace_between(page, "function insSum(", "function insAvail(",
        """function insSum(p,wi,key){
 const week=p.weeks?.[wi];
 if(!Number.isFinite(week?.xpts))return null;
 if(week.coverage==='blank')return 0;
 return vxForecastSum((week.fixtures??[]).map(f=>f.components?.[key]));
}
function insXp(p,n){return horizonXP(p,n)}
""")
    replacements = (
        ("display:gross.toFixed(1),detail:''", "display:vxForecastLabel(sc.value),detail:''"),
        ("arr=(state.playerDb||[]).filter(p=>p.element_type===out.element_type&&!sids.has(p.id));",
         "arr=(state.playerDb||[]).filter(p=>p.element_type===out.element_type&&!sids.has(p.id)&&horizonXP(p,6)!==null);"),
        ('<div class="candList">${rows}</div><div class="row" style="margin-top:10px"><button class="btn" onclick="openPlayer',
         '<div class="candList">${rows||\'<p class="tiny" role="status">Verified six-gameweek player forecasts are unavailable for these replacements.</p>\'}</div><div class="row" style="margin-top:10px"><button class="btn" onclick="openPlayer'),
        ("All ${out.position} players · ranked by projected points over next 6 GWs",
         "${out.position} players with verified forecasts · ranked by projected points over next 6 GWs"),
        ("const nx=p=>(+p.next_xpts||insXp(p,1)||0);", "const nx=p=>insXp(p,1);"),
        ("mine=squad.map(p=>by.get(p.id)||p)", "mine=squad.map(p=>by.get(p.id)||{...p,weeks:[],xmins:null})"),
        ("const caps=pool.map(p=>({id:p.id,name:p.name,xpts:nx(p),score:nx(p)*insAvail(p),flag:insFlagText(p)}))",
         "const caps=(pool.every(p=>nx(p)!==null)?pool:[]).map(p=>({id:p.id,name:p.name,xpts:nx(p),score:nx(p),flag:insFlagText(p)}))"),
        ("mine.filter(p=>insAvail(p)<1||(+p.xmins||0)<60)",
         "mine.filter(p=>insAvail(p)<1||(Number.isFinite(p.xmins)&&p.xmins<60))"),
        ("if(insAvail(c)<0.75||(+c.xmins||0)<55)return;\n      const gain=insXp(c,horizon)-insXp(o,horizon);",
         """if(insAvail(c)<0.75||!Number.isFinite(c.xmins)||c.xmins<55)return;
      const incoming=insXp(c,horizon),outgoing=insXp(o,horizon);
      if(incoming===null||outgoing===null)return;
      const gain=incoming-outgoing;"""),
        ("return {captains:caps,risks,swaps:swaps.slice(0,3),horizon};",
         "return {captains:caps,risks,swaps:swaps.slice(0,3),horizon,pending:mine.some(p=>insXp(p,horizon)===null)};"),
        ("const ok=p=>insAvail(p)>=0.5,byMin=(a,b)=>(+b.xmins||0)-(+a.xmins||0);",
         "const ok=p=>insAvail(p)>=0.5&&Number.isFinite(p.xmins),byMin=(a,b)=>b.xmins-a.xmins;"),
        ("const out=[gk[0],...chosen[2],...chosen[3],...chosen[4]],ids=new Set(out.map(p=>p.id));",
         """const out=[gk[0],...chosen[2],...chosen[3],...chosen[4]],ids=new Set(out.map(p=>p.id));
  if(out.length!==11||chosen[2].length<3||chosen[3].length<2||chosen[4].length<1)return {xi:[],bench:[],formation:''};"""),
        ("xpts:insXp(p,h),xmins:+p.xmins||0,goals:", "xpts:insXp(p,h),xmins:p.xmins,goals:"),
        ("const key=o.sort||'xpts';rows.sort((a,b)=>(b[key]-a[key])||(b.xpts-a.xpts));",
         "const key=o.sort||'xpts', compare=(a,b)=>a==null?(b==null?0:1):b==null?-1:b-a;rows.sort((a,b)=>compare(a[key],b[key])||compare(a.xpts,b.xpts));"),
        ("+p.xmins||0,...gws.map((g,i)=>ws[i]?(+ws[i].xpts||0).toFixed(2):''),insXp(p,99).toFixed(2)",
         "p.xmins??'',...gws.map((g,i)=>Number.isFinite(ws[i]?.xpts)?ws[i].xpts.toFixed(2):''),insXp(p,n)?.toFixed(2)??''"),
        ("join(''):'<div class=\"tiny\">No swap improves your team within budget.</div>';",
         "join(''):(b.pending?'<p class=\"tiny\" role=\"status\">Verified player forecasts are pending.</p>':'<div class=\"tiny\">No swap improves your team within budget.</div>');"),
        ("</h2></div>${cap}</div><div class=\"card\"><div class=\"sectionHead\"><h2>Risks",
         """</h2></div>${cap||'<p class="tiny" role="status">Verified captain projections are pending.</p>'}</div><div class="card"><div class="sectionHead"><h2>Risks"""),
    )
    for old, new in replacements:
        page = _replace_once(page, old, new)
    for key in ("xmins", "xpts", "goals", "assists", "xcs", "bonus", "defcon"):
        digits = 0 if key == "xmins" else 2 if key == "xcs" else 1
        old = "${r.xmins}" if key == "xmins" else f"${{r.{key}.toFixed({digits})}}"
        page = _replace_once(page, old, f"${{vxForecastLabel(r.{key},{digits})}}")
    for metric in ("m.start_prob", "m.p10plus", "m.p15plus", "sim.p70plus", "sim.p80plus", "sim.p90plus"):
        page = _replace_once(page, f"${{({metric}==null?'—':Math.round({metric}*100))}}%",
                             f"${{vxForecastPercent({metric})}}")
    for metric in ("c.strategy.start_prob", "c.strategy.p10plus"):
        page = _replace_once(page, f"${{Math.round(({metric}||0)*100)}}%",
                             f"${{vxForecastPercent({metric})}}")
    page = _replace_between(page, '<label>Risk profile<select id="strategyRisk"', '<label>Bench policy', '')
    page = _replace_once(page, "function strategyRisk(){return $('#strategyRisk')?.value||'balanced'}",
                         "function strategyRisk(){return 'balanced'}")
    page = _replace_once(page,
        "Uses the same VORTEX xPts/xMins engine, official FPL rules and main-pitch assets. Balanced is recommended; Aggressive adds controlled one-week ceiling/CoVar without forcing weak stacks.",
        "Recommendations use expected points. Start and haul probabilities, score ranges and club correlations are pending validation.")
    page = _replace_once(page, "${Math.round((corr.largest_team_share||0)*100)}%",
                         "${vxForecastPercent(corr.largest_team_share)}")
    page = _replace_once(page, "Club exposure: ${esc(exp||'diversified')} · CoVar adjustment ${(+corr.adjustment||0).toFixed(2)}.",
                         "Club exposure: ${esc(exp||'—')}.")
    page = _replace_once(page,
        'localStorage.getItem("vortex_theme")==="light"?"light":"dark"',
        '(()=>{let s=localStorage.getItem("vortex_theme");return s==="light"||s==="dark"?s:(window.matchMedia&&window.matchMedia("(prefers-color-scheme: light)").matches?"light":"dark")})()')
    page = _replace_once(page,
        "function setTheme(t){t=t==='light'?'light':'dark';document.documentElement.setAttribute('data-theme',t);try{localStorage.setItem('vortex_theme',t)}catch(e){}",
        "function setTheme(t,persist=true){t=t==='light'?'light':'dark';document.documentElement.setAttribute('data-theme',t);if(persist){try{localStorage.setItem('vortex_theme',t)}catch(e){}}")
    page = _replace_once(page,
        "function homeAfter(){setTheme(document.documentElement.getAttribute('data-theme'));",
        "function homeAfter(){setTheme(document.documentElement.getAttribute('data-theme'),false);")
    page = _replace_once(page,
        "document.addEventListener('DOMContentLoaded',()=>setTheme(document.documentElement.getAttribute('data-theme')));",
        "document.addEventListener('DOMContentLoaded',()=>setTheme(document.documentElement.getAttribute('data-theme'),false));")
    page = page.replace("m.setAttribute('content',t==='light'?'#ffffff':'#061426')", "m.setAttribute('content',t==='light'?'#F2F0F9':'#0A1122')")
    page = page.replace('<meta name="theme-color" content="#061426">', '<meta name="theme-color" content="#0A1122">')
    ui_head = (
        '<meta name="description" content="FPL VORTEX delivers live Fantasy Premier League squad intelligence, fixture difficulty ratings, projected goals, clean-sheet odds, planner tools, and rival tracking.">'
        '<meta property="og:type" content="website">'
        '<meta property="og:site_name" content="FPL VORTEX">'
        '<meta property="og:title" content="FPL VORTEX — Live Squad Intelligence &amp; FDR">'
        '<meta property="og:description" content="Plan your Gameweek with VORTEX fixture difficulty ratings, projected goals, clean-sheet probabilities, transfer tools, and live rival tracking.">'
        '<meta name="twitter:card" content="summary_large_image">'
        '<meta name="twitter:title" content="FPL VORTEX — Live Squad Intelligence &amp; FDR">'
        '<meta name="twitter:description" content="Fantasy Premier League fixture difficulty ratings, projected goals, clean-sheet odds, and squad planning tools.">'
        '<script type="application/ld+json">{"@context":"https://schema.org","@type":"WebApplication","name":"FPL VORTEX","applicationCategory":"SportsApplication","operatingSystem":"All","description":"Fantasy Premier League fixture difficulty ratings, projected goals, clean-sheet odds, squad planner, and rival tracker."}</script>'
        '<link rel="preconnect" href="https://fonts.googleapis.com">'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
        '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=Inter:wght@400;500;600;700;800;900&display=swap">'
        '<link rel="stylesheet" href="/design-system.css?v=63">'
        + ('<link rel="stylesheet" href="/home-redesign.css?v=7">' if HOME_REDESIGN_ENABLED else '')
        + f'<script>window.VX_HOME_REDESIGN={"true" if HOME_REDESIGN_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/home-fix-1.css?v=5">' if HOME_FIX_1_ENABLED else '')
        + f'<script>window.VX_HOME_FIX_1={"true" if HOME_FIX_1_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/home-fix-2.css?v=2">' if HOME_FIX_2_ENABLED else '')
        + ('<link rel="stylesheet" href="/home-fix-3.css?v=1">' if HOME_FIX_3_ENABLED else '')
        + f'<script>window.VX_HOME_FIX_3={"true" if HOME_FIX_3_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/fixtures-fix-4.css?v=3">' if FIXTURES_FIX_4_ENABLED else '')
        + ('<link rel="stylesheet" href="/plan-fix-5.css?v=3">' if PLAN_FIX_5_ENABLED else '')
        + ('<link rel="stylesheet" href="/plan-fix-6.css?v=1">' if PLAN_FIX_6_ENABLED else '')
        + ('<link rel="stylesheet" href="/rivals-fix-7.css?v=3">' if RIVALS_FIX_7_ENABLED else '')
        + ('<link rel="stylesheet" href="/rivals-fix-8.css?v=1">' if RIVALS_FIX_8_ENABLED else '')
        + f'<script>window.VX_RIVALS_FIX_8={"true" if RIVALS_FIX_8_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/rivals-fix-a.css?v=1">' if RIVALS_FIX_A_ENABLED else '')
        + f'<script>window.VX_RIVALS_FIX_A={"true" if RIVALS_FIX_A_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/rivals-fix-b.css?v=2">' if RIVALS_FIX_B_ENABLED else '')
        + ('<link rel="stylesheet" href="/rivals-fix-c.css?v=5">' if RIVALS_FIX_C_ENABLED else '')
        + f'<script>window.VX_RIVALS_FIX_C={"true" if RIVALS_FIX_C_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/minileague-fix-a.css?v=2">' if MINILEAGUE_FIX_A_ENABLED else '')
        + f'<script>window.VX_MINILEAGUE_FIX_A={"true" if MINILEAGUE_FIX_A_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/minileague-fix-b.css?v=1">' if MINILEAGUE_FIX_B_ENABLED else '')
        + f'<script>window.VX_MINILEAGUE_FIX_B={"true" if MINILEAGUE_FIX_B_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/minileague-fix-ac.css?v=1">' if MINILEAGUE_FIX_AC_ENABLED else '')
        + f'<script>window.VX_MINILEAGUE_FIX_AC={"true" if MINILEAGUE_FIX_AC_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/minileague-fix-at.css?v=2">' if MINILEAGUE_FIX_AT_ENABLED else '')
        + f'<script>window.VX_MINILEAGUE_FIX_AT={"true" if MINILEAGUE_FIX_AT_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/minileague-fix-xy.css?v=3">' if MINILEAGUE_FIX_XY_ENABLED else '')
        + f'<script>window.VX_MINILEAGUE_FIX_XY={"true" if MINILEAGUE_FIX_XY_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/ui-zz.css?v=3">' if UI_ZZ_ENABLED else '')
        + f'<script>window.VX_UI_ZZ={"true" if UI_ZZ_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/a1-light.css?v=1">' if UI_A1_ENABLED else '')
        + f'<script>window.VX_UI_A1={"true" if UI_A1_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/a2-light-fixes.css?v=1">' if UI_A2_ENABLED else '')
        + f'<script>window.VX_UI_A2={"true" if UI_A2_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/test-100-light.css?v=3">' if UI_TEST_100_ENABLED else '')
        + f'<script>window.VX_UI_TEST_100={"true" if UI_TEST_100_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/test-bb-rank.css?v=3">' if UI_TEST_BB_ENABLED else '')
        + f'<script>window.VX_UI_TEST_BB={"true" if UI_TEST_BB_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/fix-c-prices.css?v=1">' if UI_FIX_C_ENABLED else '')
        + f'<script>window.VX_UI_FIX_C={"true" if UI_FIX_C_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/fix-bb-optimize.css?v=3">' if UI_FIX_BB_ENABLED else '')
        + f'<script>window.VX_UI_FIX_BB={"true" if UI_FIX_BB_ENABLED else "false"};</script>'
        + f'<script>window.VX_UI_GG2={"true" if UI_GG2_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/fix-100-share.css?v=4">' if UI_FIX_100_ENABLED else '')
        + f'<script>window.VX_UI_FIX_100={"true" if UI_FIX_100_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/home-pl-light.css?v=1">' if HOME_PL_LIGHT_ENABLED else '')
        + f'<script>window.VX_HOME_PL_LIGHT={"true" if HOME_PL_LIGHT_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/fixtures-pl-light.css?v=1">' if FIXTURES_PL_LIGHT_ENABLED else '')
        + f'<script>window.VX_FIXTURES_PL_LIGHT={"true" if FIXTURES_PL_LIGHT_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/pages-pl-light.css?v=1">' if PAGES_PL_LIGHT_ENABLED else '')
        + f'<script>window.VX_PAGES_PL_LIGHT={"true" if PAGES_PL_LIGHT_ENABLED else "false"};</script>'
        + ('<link rel="stylesheet" href="/minileague-redesign.css?v=1">' if MINILEAGUE_REDESIGN_ENABLED else '')
        + f'<script>window.VX_MINILEAGUE_REDESIGN={"true" if MINILEAGUE_REDESIGN_ENABLED else "false"};</script>'
        + '<script src="/enhancements.js?v=42" defer></script>'
        '<script src="/optimize_tab.js?v=13" defer></script>'
        + ('<script src="/test-bb-rank.js?v=3" defer></script>' if UI_TEST_BB_ENABLED else '')
        + ('<script src="/fix-c-prices.js?v=1" defer></script>' if UI_FIX_C_ENABLED else '')
        + ('<script src="/fix-bb-optimize.js?v=3" defer></script>' if UI_FIX_BB_ENABLED else '')
    )
    if '</head>' in page and '/design-system.css' not in page:
        page = page.replace('</head>', ui_head + '</head>', 1)
    return vortex_continuity.apply_shell(page)


@lru_cache(maxsize=2)
def _web_html_bytes(local_jobs=False):
    return web_html(local_jobs=local_jobs).encode()


def home_current_ft(data):
    """Opening free transfers for the current active GW from published FPL history (estimates if incomplete)."""
    gw = data.get("gw")
    entry = data.get("entry") or {}
    history = data.get("history") or {}
    first = entry.get("started_event")
    if type(gw) is not int or not 1 <= gw <= 38:
        return None
    if type(first) is int and gw < first:
        return None
    pick_gw = data.get("pick_gw") if type(data.get("pick_gw")) is int else gw
    res = team_state.resolve_free_transfers(
        history,
        gw,
        first if type(first) is int else 1,
        entry_history=data.get("entry_history"),
        pick_gw=pick_gw,
        active_chip=data.get("active_chip"),
    )
    return res.get("ft")


def home_next_ft_meta(data):
    """Resolve next/planning-GW FT with entry_history merge, incomplete-history estimation, and pending subtraction."""
    if not data.get("public_picks_available"):
        return {"ft": None, "opening_ft": None, "pending_transfers": 0, "estimated": False, "reason": "picks_unavailable"}
    gw = data.get("gw")
    target = data.get("planning_gw")
    if type(target) is not int or not 1 <= target <= 38:
        target = (gw + 1) if (type(gw) is int and 1 <= gw < 38) else None
    if target is None:
        return {"ft": None, "opening_ft": None, "pending_transfers": 0, "estimated": False, "reason": "season_complete"}
    entry = data.get("entry") or {}
    history = data.get("history") or {}
    first = entry.get("started_event")
    if type(first) is not int or not 1 <= first <= 38:
        first = 1
    pick_gw = data.get("pick_gw") if type(data.get("pick_gw")) is int else gw
    return team_state.resolve_free_transfers(
        history,
        target,
        first,
        transfers=data.get("transfers"),
        entry_history=data.get("entry_history"),
        pick_gw=pick_gw,
        active_chip=data.get("active_chip"),
    )


def home_next_ft(data):
    """Opening FT for next/planning GW after subtracting transfers already made for that GW."""
    return home_next_ft_meta(data).get("ft")


def _response(environ, start_response, code, body, content_type="application/json; charset=utf-8", extra=(), cache_control="no-store"):
    headers = [("Content-Type", content_type), ("Cache-Control", cache_control),
               ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"),
               ("Referrer-Policy", "no-referrer")]
    if len(body) > 16384 and "gzip" in environ.get("HTTP_ACCEPT_ENCODING", "").lower() and ("json" in content_type or "text/" in content_type):
        body = gzip.compress(body, compresslevel=3)
        headers.extend([("Content-Encoding", "gzip"), ("Vary", "Accept-Encoding")])
    headers.append(("Content-Length", str(len(body))))
    start_response(f"{code} {HTTPStatus(code).phrase}", headers + list(extra))
    return [b"" if environ.get("REQUEST_METHOD") == "HEAD" else body]


def _error(environ, start_response, code, message, extra=()):
    return _response(environ, start_response, code, json.dumps({"error": message}).encode(), extra=extra)


class _Request(vortex.VortexHandler):
    def _headers(self, code=200, ctype="application/json; charset=utf-8", length=None):
        self.code, self.content_type = code, ctype


def _validate_payload(data):
    if not isinstance(data, dict) or len(data) > 32:
        raise ValueError("Expected a bounded JSON object")
    for key, value in data.items():
        if isinstance(value, list) and len(value) > 100:
            raise ValueError("Too many list entries")
        if key != "external_predictions" and isinstance(value, dict) and len(value) > 100:
            raise ValueError("Too many mapping entries")
    bounds = {"horizon": (1,15), "start_gw": (0,38), "runs": (0,50),
              "budget": (0,2000), "bank": (0,2000), "free_transfers": (0,5),
              "max_hits": (0,2), "min_xmins": (0,90)}
    for key, (lo,hi) in bounds.items():
        if key in data and (type(data[key]) is not int or not lo <= data[key] <= hi):
            raise ValueError("Invalid " + key)
    if "rank_mode" in data and str(data["rank_mode"]).lower() not in ("protect", "balanced", "chase", "safe", "aggressive", "shield", "upside"):
        raise ValueError("Invalid rank_mode")
    return data


async def home_fixture_feed(gameweek=None):
    boot, games = await asyncio.gather(vortex.bootstrap(), vortex.fixtures(ttl=12))
    current_week = vortex.current_or_next_gw(boot)
    if gameweek is None:
        gameweek = current_week
    score_fields = ("id", "event", "team_h", "team_a", "kickoff_time", "started",
                    "finished", "finished_provisional", "team_h_score", "team_a_score")
    fixtures = [{key: f.get(key) for key in score_fields} for f in games if f.get("event") == gameweek]
    team_ids = {f[key] for f in fixtures for key in ("team_h", "team_a")}
    teams = [{key: t.get(key) for key in ("id", "name", "short_name", "code")}
             for t in boot.get("teams", []) if t.get("id") in team_ids]
    if team_ids != {t["id"] for t in teams}:
        raise ValueError("Published team identities are incomplete.")
    stamp = vortex.CACHE_META.get("fixtures/", 0)
    from vortex_math_bridge import deadline_gameweek
    events = boot.get("events", [])
    next_week = deadline_gameweek(events)
    if not any(e.get("deadline_time") for e in events):
        next_week = next((e["id"] for e in events if e.get("is_next")), None)
    return {"gameweek": gameweek, "current_gameweek": current_week, "next_gameweek": next_week,
            "deadline_time": next((e.get("deadline_time") for e in events if e.get("id") == gameweek), None),
            "fixtures": fixtures, "teams": teams,
            "fetched_at": stamp or None, "stale": not stamp or time.time() - stamp > 180,
            "source": "Official FPL"}


def _is_same_origin_post(environ):
    origin = (environ.get("HTTP_ORIGIN") or "").strip()
    sec_fetch_site = (environ.get("HTTP_SEC_FETCH_SITE") or "").strip().lower()
    allowed_hosts = set()
    for hdr in ("HTTP_HOST", "HTTP_X_FORWARDED_HOST"):
        val = (environ.get(hdr) or "").split(",")[0].strip().lower()
        if val:
            allowed_hosts.add(val)
    if origin:
        parsed = urlsplit(origin)
        origin_host = parsed.netloc.lower()
        if not origin_host or origin_host not in allowed_hosts:
            return False
        if parsed.scheme == "https":
            return True
        if parsed.scheme == "http" and environ.get("VERCEL") != "1":
            return True
        return False
    return sec_fetch_site not in ("cross-site", "same-site")


def app(environ, start_response):
    global _history_cache, _history_raw, _history_gz, _history_cached_at
    err = lambda code, msg, extra=(): _error(environ, start_response, code, msg, extra)
    # Vercel Standard Protection authenticates allowlisted project traffic at the edge.
    # Do not enable this path on a public deployment or another hosting platform.
    vercel_projects = {
        "prj_TnVh4fWpTcoLHSsa3JdVspTMscbU",
        "prj_4a5EcSLCLs7rttuB4hZ3zZMCLOmw",
    }
    vercel_hosted = (os.environ.get("VERCEL") == "1"
                     and os.environ.get("VERCEL_ENV") in ("preview", "production")
                     and os.environ.get("VERCEL_PROJECT_ID") in vercel_projects)
    public_mode = is_public_mode()
    if not vercel_hosted and not public_mode:
        password = os.environ.get("VORTEX_PREVIEW_PASSWORD", "")
        if len(password) < 24:
            return err(503, "Preview access is not configured.")
        expected = "Basic " + b64encode(("vortex:" + password).encode()).decode()
        supplied = environ.get("HTTP_AUTHORIZATION", "")
        if not hmac.compare_digest(supplied.encode(), expected.encode()):
            return err(401, "Preview login required.", [("WWW-Authenticate", 'Basic realm="VORTEX preview", charset="UTF-8"')])

    method = environ.get("REQUEST_METHOD", "GET")
    path = environ.get("PATH_INFO", "/")
    query = environ.get("QUERY_STRING", "")
    if len(path) + len(query) > 4096:
        return err(414, "Request URL too long.")
    if method not in ("GET", "HEAD", "POST"):
        return err(405, "Method not allowed.", [("Allow", "GET, HEAD, POST")])
    if method in ("GET", "HEAD") and path == "/api/preview-health":
        return _response(environ, start_response, 200, b'{"ok":true,"service":"vortex-web","kind":"liveness"}')
    allowed_rate, retry_after = check_rate_limit(environ, path, method)
    if not allowed_rate:
        return err(429, "Too many requests. Please slow down and retry shortly.", [("Retry-After", str(retry_after))])
    if method in ("GET", "HEAD") and path == "/api/preview-forecast-status":
        return _response(environ, start_response, 200, json.dumps(vortex_continuity._preview_forecast_status(), separators=(",", ":")).encode())
    if method in ("GET", "HEAD") and path == "/api/validation-gate":
        import validation_gate
        return _response(environ, start_response, 200, json.dumps(validation_gate.evaluate_validation_gate(), separators=(",", ":")).encode())
    local_jobs = environ.get("vortex.local_persistent_worker") is True
    is_planner_job = path == "/api/planner-jobs" or path.startswith("/api/planner-jobs/")
    if path == "/api/player-stats-job" or path.startswith("/api/live-rank/") or (is_planner_job and not local_jobs):
        return err(503, "This endpoint requires a persistent worker or is disabled in hosted mode.")
    if path == "/api/refresh" and method in ("GET", "HEAD", "POST"):
        if (method == "POST" or public_mode) and not _is_same_origin_post(environ):
            return err(403, "Cross-origin request rejected.")
        if public_mode:
            ok_refresh, cooldown_left = claim_refresh_slot()
            if not ok_refresh:
                return err(429, "Refresh cooldown active. Please retry shortly.", [("Retry-After", str(cooldown_left))])
        try:
            bust_live_caches(clear_history=True)
            async def _refresh_feeds():
                return await asyncio.gather(vortex.bootstrap(), vortex.fixtures())
            boot, games = asyncio.run(_refresh_feeds())
            gw = vortex.current_or_next_gw(boot)
            return _response(environ, start_response, 200, json.dumps({
                "ok": True,
                "refreshed": True,
                "source": "Official FPL",
                "gw": gw,
                "fixtures_count": len(games),
                "fetched_at": time.time(),
            }).encode())
        except Exception as exc:
            return err(502, f"Live FPL refresh failed: {type(exc).__name__}")
    body = b""
    parsed_post = None
    if method == "POST":
        if path not in _POST and not (local_jobs and (path == "/api/planner-jobs" or re.fullmatch(r"/api/planner-jobs/[0-9a-f]{32}/cancel", path))):
            return err(404, "Unknown route.")
        if not _is_same_origin_post(environ):
            return err(403, "Cross-origin request rejected.")
        if environ.get("CONTENT_TYPE", "").split(";")[0].strip().lower() != "application/json":
            return err(415, "JSON required.")
        try:
            length = int(environ.get("CONTENT_LENGTH") or "0")
            if not 0 < length <= _MAX_BODY:
                return err(413, "Invalid request size.")
            body = environ["wsgi.input"].read(length)
            parsed_post = _validate_payload(json.loads(body, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x))))
        except (ValueError, TypeError, KeyError, UnicodeError, RecursionError):
            return err(400, "Invalid JSON request.")
    # Local persistent workers return a fast acknowledgement and short status
    # polls. Reuse the existing bounded/deduplicated planner queue, never the
    # synchronous reverse-proxy timeout path. The hosted server stays stateless.
    if local_jobs and is_planner_job:
        if path=="/api/planner-jobs" and method=="POST":
            job_id=vortex._start_planner_job(json.loads(body))
            if job_id is None:return err(409,"A Solver analysis is already running.")
            return _response(environ,start_response,202,json.dumps({"job_id":job_id}).encode())
        if method == "POST" and re.fullmatch(r"/api/planner-jobs/[0-9a-f]{32}/cancel", path):
            jid = path.split("/")[-2]
            job = vortex.cancel_planner_job(jid)
            if not job:
                return err(404, "This analysis expired.")
            return _response(environ, start_response, 200, json.dumps({"ok": True, "cancelled": True, "status": job.get("status", "cancelled")}).encode())
        if method in ("GET","HEAD") and re.fullmatch(r"/api/planner-jobs/[0-9a-f]{32}",path):
            jid=path.rsplit("/",1)[-1]
            with vortex._planner_jobs_lock:
                job=dict(vortex._planner_jobs.get(jid,{}))
            if not job:return err(404,"This analysis expired. Start a new analysis.")
            job.pop("request",None)
            if parse_qs(query).get("result")!=["1"]:job.pop("result",None)
            return _response(environ,start_response,200,json.dumps(job,ensure_ascii=False,allow_nan=False).encode())
        return err(404,"Unknown Solver job route.")
    # Authenticated static assets and the immutable shell require no upstream I/O.
    # Serve them independently of the bounded analytical request queue.
    if method in ("GET", "HEAD"):
        if path == "/":
            return _response(environ, start_response, 200, _web_html_bytes(local_jobs), "text/html; charset=utf-8")
        _ui_dir = Path(__file__).resolve().parent / "ui_upgrade"
        _ui_map = {
            "/premium-readability.css": ("premium-readability.css", "text/css; charset=utf-8", "no-cache"),
            "/design-system.css": ("design-system.css", "text/css; charset=utf-8", "no-cache"),
            "/home-redesign.css": ("home-redesign.css", "text/css; charset=utf-8", "no-cache"),
            "/home-fix-1.css": ("home-fix-1.css", "text/css; charset=utf-8", "no-cache"),
            "/home-fix-2.css": ("home-fix-2.css", "text/css; charset=utf-8", "no-cache"),
            "/home-fix-3.css": ("home-fix-3.css", "text/css; charset=utf-8", "no-cache"),
            "/fixtures-fix-4.css": ("fixtures-fix-4.css", "text/css; charset=utf-8", "no-cache"),
            "/plan-fix-5.css": ("plan-fix-5.css", "text/css; charset=utf-8", "no-cache"),
            "/plan-fix-6.css": ("plan-fix-6.css", "text/css; charset=utf-8", "no-cache"),
            "/rivals-fix-7.css": ("rivals-fix-7.css", "text/css; charset=utf-8", "no-cache"),
            "/rivals-fix-8.css": ("rivals-fix-8.css", "text/css; charset=utf-8", "no-cache"),
            "/rivals-fix-a.css": ("rivals-fix-a.css", "text/css; charset=utf-8", "no-cache"),
            "/rivals-fix-b.css": ("rivals-fix-b.css", "text/css; charset=utf-8", "no-cache"),
            "/rivals-fix-c.css": ("rivals-fix-c.css", "text/css; charset=utf-8", "no-cache"),
            "/minileague-fix-a.css": ("minileague-fix-a.css", "text/css; charset=utf-8", "no-cache"),
            "/minileague-fix-b.css": ("minileague-fix-b.css", "text/css; charset=utf-8", "no-cache"),
            "/minileague-fix-ac.css": ("minileague-fix-ac.css", "text/css; charset=utf-8", "no-cache"),
            "/minileague-fix-at.css": ("minileague-fix-at.css", "text/css; charset=utf-8", "no-cache"),
            "/minileague-fix-xy.css": ("minileague-fix-xy.css", "text/css; charset=utf-8", "no-cache"),
            "/ui-zz.css": ("ui-zz.css", "text/css; charset=utf-8", "no-cache"),
            "/a1-light.css": ("a1-light.css", "text/css; charset=utf-8", "no-cache"),
            "/a2-light-fixes.css": ("a2-light-fixes.css", "text/css; charset=utf-8", "no-cache"),
            "/test-100-light.css": ("test-100-light.css", "text/css; charset=utf-8", "no-cache"),
            "/test-bb-rank.css": ("test-bb-rank.css", "text/css; charset=utf-8", "no-cache"),
            "/fix-c-prices.css": ("fix-c-prices.css", "text/css; charset=utf-8", "no-cache"),
            "/fix-bb-optimize.css": ("fix-bb-optimize.css", "text/css; charset=utf-8", "no-cache"),
            "/fix-100-share.css": ("fix-100-share.css", "text/css; charset=utf-8", "no-cache"),
            "/home-pl-light.css": ("home-pl-light.css", "text/css; charset=utf-8", "no-cache"),
            "/fixtures-pl-light.css": ("fixtures-pl-light.css", "text/css; charset=utf-8", "no-cache"),
            "/pages-pl-light.css": ("pages-pl-light.css", "text/css; charset=utf-8", "no-cache"),
            "/minileague-redesign.css": ("minileague-redesign.css", "text/css; charset=utf-8", "no-cache"),
            "/enhancements.js": ("enhancements.js", "application/javascript; charset=utf-8", "no-cache"),
            "/optimize_tab.js": ("optimize_tab.js", "application/javascript; charset=utf-8", "no-cache"),
            "/test-bb-rank.js": ("test-bb-rank.js", "application/javascript; charset=utf-8", "no-cache"),
            "/fix-c-prices.js": ("fix-c-prices.js", "application/javascript; charset=utf-8", "no-cache"),
            "/fix-bb-optimize.js": ("fix-bb-optimize.js", "application/javascript; charset=utf-8", "no-cache"),
            "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json; charset=utf-8", "private, max-age=3600"),
            "/manifest.json": ("manifest.webmanifest", "application/manifest+json; charset=utf-8", "private, max-age=3600"),
            "/sw.js": ("sw.js", "application/javascript; charset=utf-8", "no-cache"),
            "/icons/maskable-icon.svg": ("maskable-icon.svg", "image/svg+xml; charset=utf-8", "private, max-age=86400"),
        }
        if path in _ui_map:
            _fname, _ctype, _cc = _ui_map[path]
            _fpath = _ui_dir / _fname
            if _fpath.is_file():
                raw = vortex_continuity._preview_lazy_asset(path, _fpath.read_bytes())
                return _response(environ, start_response, 200, raw, _ctype, cache_control=_cc)
        if path == "/assets/solver-crowd.ogg": return _response(environ, start_response, 200, (Path(__file__).resolve().parent / "WWS_FootballAustriavs.Sweden.ogg").read_bytes(), "audio/ogg", cache_control="public, max-age=86400")
        if path in (
            "/1.png",
            "/logo.png",
            "/logo-icon.png",
            "/public/assets/aistudio/logo_988005b6.png",
            "/assets/aistudio/logo_988005b6.png",
            "/public/assets/aistudio/1_f8d802d1.png",
            "/assets/aistudio/1_f8d802d1.png",
        ):
            _root = Path(__file__).resolve().parent
            _logo_path = _root / "public" / "assets" / "aistudio" / "logo_988005b6.png"
            if not _logo_path.is_file():
                _logo_path = _root / "public" / "assets" / "aistudio" / "1_f8d802d1.png"
            if not _logo_path.is_file():
                _logo_path = _root / "1.png"
            return _response(environ, start_response, 200, _logo_path.read_bytes(), "image/png", cache_control="public, max-age=3600")
        _chip_paths = set(home_premium.home_chip_images().values()) | {f"/assets/chips/{c}.png" for c in ("WC", "BB", "TC", "FH")}
        if path in _chip_paths and method in ("GET", "HEAD"):
            _chip_name = path.rsplit("/", 1)[-1]
            _chips_dir = Path(__file__).resolve().parent / "assets" / "chips"
            image = _chips_dir / _chip_name
            if not image.is_file() and _chip_name.endswith("-144.png"):
                image = _chips_dir / _chip_name.replace("-144.png", ".png")
            if not image.is_file():
                return err(404, "Chip artwork unavailable.")
            return _response(environ, start_response, 200, image.read_bytes(), "image/png", cache_control="private, max-age=86400")
        _crest_m = re.fullmatch(r"/crest/(\d{1,5})\.png", path)
        if _crest_m:
            _crest_code = int(_crest_m.group(1))
            if _crest_code > 0:
                _crest_body = None
                _crest_ctype = "image/png"
                for _csize in ("100", "70", "50", "20"):
                    _curl = f"https://resources.premierleague.com/premierleague/badges/{_csize}/t{_crest_code}.png"
                    try:
                        _creq = urllib.request.Request(_curl, headers={"User-Agent": "FPL-Vortex-Site/1.0"})
                        with urllib.request.urlopen(_creq, timeout=5) as _cresp:
                            if _cresp.status == 200:
                                _cdata = _cresp.read(256 * 1024)
                                if _cdata:
                                    _crest_body = _cdata
                                    _crest_ctype = _cresp.headers.get("Content-Type", "image/png")
                                    break
                    except (HTTPError, URLError, OSError, TimeoutError):
                        continue
                if _crest_body is not None:
                    return _response(environ, start_response, 200, _crest_body, _crest_ctype, cache_control="public, max-age=86400")
                return err(404, "Crest unavailable.")
    _cache_ttl = _CACHEABLE_TTL.get(path) if method in ("GET", "HEAD") else None
    if _cache_ttl is None and method == "GET":
        if re.fullmatch(r"/api/manager/[1-9][0-9]{0,7}", path):
            _cache_ttl = 20.0
        elif re.fullmatch(r"/api/rivals/[1-9][0-9]{0,7}", path):
            _cache_ttl = 15.0
        elif re.fullmatch(r"/api/rivals/[1-9][0-9]{0,7}/gw/[1-9][0-9]?", path):
            _cache_ttl = 60.0
    _qs = parse_qs(query, keep_blank_values=True) if query else {}
    _is_refresh = _qs.get("refresh") == ["1"]
    if _is_refresh and public_mode and path.startswith("/api/"):
        _allow_refresh, _ = claim_refresh_slot()
        if not _allow_refresh:
            _is_refresh = False
    if _is_refresh and path.startswith("/api/") and path != "/api/home-fixtures":
        bust_live_caches(clear_history=(path == "/api/home-history"), min_age=3.0)
    _cache_key = None
    if method == "POST" and path == "/api/planner-paths" and isinstance(parsed_post, dict) and parsed_post.get("baseline_only") is True and not _is_refresh:
        _cache_ttl = 60.0
        _cache_key = (
            "POST:/api/planner-paths:baseline",
            hashlib.sha256(json.dumps(parsed_post, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest(),
        )
        _hit = _api_cache_get(_cache_key)
        if _hit is not None:
            _c_raw, _c_gz, _c_type, _c_cc = _hit
            return _send_precompressed(environ, start_response, 200, _c_raw, _c_gz, _c_type, cache_control=_c_cc)
    if _cache_key is None and _cache_ttl is not None and method in ("GET", "HEAD") and not _is_refresh:
        _cache_key = (path, query)
        _hit = _api_cache_get(_cache_key)
        if _hit is not None:
            _c_raw, _c_gz, _c_type, _c_cc = _hit
            return _send_precompressed(environ, start_response, 200, _c_raw, _c_gz, _c_type, cache_control=_c_cc)
    if path == "/api/home-fixtures" and method in ("GET", "HEAD"):
        try:
            qs = parse_qs(query, keep_blank_values=True)
            if _is_refresh:
                for ck in ("bootstrap-static/", "fixtures/"):
                    vortex.CACHE.pop(ck, None)
                    vortex.CACHE_META.pop(ck, None)
                    vortex._FPL_RETRY_AFTER.pop(ck, None)
                clear_api_cache()
            raw = qs.get("gw", [])
            if raw and (len(raw) != 1 or not re.fullmatch(r"[1-9]\d?", raw[0]) or int(raw[0]) > 38):
                return err(400, "Invalid gameweek.")
            gameweek = int(raw[0]) if raw else None
            if not _home_fixture_slot.acquire(timeout=2):
                return err(429, "Fixture feed busy. Refresh shortly.")
            try:
                data = asyncio.run(home_fixture_feed(gameweek))
            finally:
                _home_fixture_slot.release()
            raw_bytes = json.dumps(data, separators=(",", ":")).encode()
            cc = "no-store" if data["stale"] else "private, max-age=5"
            gz_bytes = gzip.compress(raw_bytes, compresslevel=3) if len(raw_bytes) > 4096 else None
            if _cache_key is not None and not data.get("stale"):
                _api_cache_put(_cache_key, _cache_ttl, raw_bytes, gz_bytes, "application/json; charset=utf-8", cc)
            return _send_precompressed(environ, start_response, 200, raw_bytes, gz_bytes, "application/json; charset=utf-8", cache_control=cc)
        except (OSError, RuntimeError, ValueError, KeyError, TypeError):
            return err(502, "Official fixtures temporarily unavailable.")
    forecast_route = path in _FORECAST_ROUTES or (
        bool(re.fullmatch(r"/api/manager/[1-9][0-9]{0,7}", path)) and _qs.get("roster_only") != ["1"]
    )
    slots = (_forecast_slots if forecast_route and not local_jobs else
             _safety_slots if path.startswith("/api/home-safety/") and method == "GET" else _slots)
    slot_timeout = 35 if slots is _forecast_slots else 5
    if not slots.acquire(timeout=slot_timeout):
        return err(429, "Hosted preview is busy. Retry shortly.", [("Retry-After", "5")])
    def _cached_ok(body_bytes, content_type="application/json; charset=utf-8", cache_control="private, max-age=30"):
        gz_bytes = gzip.compress(body_bytes, compresslevel=3) if len(body_bytes) > 4096 and ("json" in content_type or "text/" in content_type) else None
        if _cache_key is not None:
            _api_cache_put(_cache_key, _cache_ttl, body_bytes, gz_bytes, content_type, cache_control)
        return _send_precompressed(environ, start_response, 200, body_bytes, gz_bytes, content_type, cache_control=cache_control)
    try:
        # Isolated authenticated migration probe. It cannot activate any existing
        # forecast page or select the former models as a fallback.
        if path in ("/api/hub/vortex-math-candidate","/api/hub/metrics") and method in ("GET", "HEAD"):
            from vortex_math_bridge import current_candidate, EditionUnavailable, SOURCE_NAME, ENGINE_COMMIT
            try:
                boot = asyncio.run(vortex.bootstrap())
                fixtures = asyncio.run(vortex.fixtures())
                candidate = current_candidate(boot, fixtures)
                gw = candidate.gameweek
                from vortex_math_bridge import overlay_live_availability
                players = [overlay_live_availability(candidate.project(int(p["id"]), gw), p) for p in boot["elements"]]
                team_sides = [r for t in boot["teams"] for r in candidate.team_rows(int(t["id"]), gw)]
                diagnostic = getattr(candidate, "stale_diagnostic", None)
                if not isinstance(diagnostic, dict):
                    diagnostic = None
                payload = dict(status="stale" if diagnostic else ("partial" if any(p["coverage"]=="pending" for p in players) else "ok"),
                               release_status="candidate_not_production", model=SOURCE_NAME,
                               engine_commit=ENGINE_COMMIT, source_ref=candidate.source_ref,
                               gameweek=gw, calculated_at=candidate.calculated_at,
                               target_deadline=candidate.deadline, players=players, team_sides=team_sides,
                               stale=bool(diagnostic), stale_diagnostic=diagnostic)
                return _response(environ, start_response, 200, json.dumps(payload, allow_nan=False).encode())
            except (EditionUnavailable, OSError, RuntimeError, ValueError, KeyError, TypeError, ImportError) as exc:
                diagnostic = (exc if isinstance(exc, EditionUnavailable) else EditionUnavailable("Candidate unavailable")).diagnostic
                payload = dict(status="unavailable", release_status="candidate_not_production", model=SOURCE_NAME,
                               diagnostics=[diagnostic],
                               data_note=diagnostic["reason"]+" No legacy forecast substituted.")
                return _response(environ, start_response, 503, json.dumps(payload, allow_nan=False).encode())
        if UI_FIX_BB_ENABLED and path == "/api/optimize-repo-intel" and method in ("GET", "HEAD"):
            _root = Path(__file__).resolve().parent
            _acc_rows = []
            _acc_file = _root / "data" / "history" / "accuracy.json"
            if _acc_file.is_file():
                try:
                    _acc_rows = json.loads(_acc_file.read_text(encoding="utf-8"))
                except Exception:
                    _acc_rows = []
            _upd_ts = ""
            _upd_file = _root / "data" / "2026-2027" / "UPDATE_LOG.txt"
            if _upd_file.is_file():
                try:
                    _upd_lines = [ln.strip() for ln in _upd_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
                    _upd_ts = _upd_lines[0] if _upd_lines else ""
                except Exception:
                    _upd_ts = ""
            _fdr_meta = {}
            _fdr_file = _root / "data" / "fdr" / "forecasts.json"
            if _fdr_file.is_file():
                try:
                    _fdr_raw = json.loads(_fdr_file.read_text(encoding="utf-8"))
                    _fdr_meta = {
                        "as_of_utc": _fdr_raw.get("as_of_utc"),
                        "execution_mode": _fdr_raw.get("execution_mode"),
                        "rows_count": len(_fdr_raw.get("rows") or []),
                        "stale": bool(_fdr_raw.get("stale")),
                    }
                except Exception:
                    _fdr_meta = {}
            _intel_out = {
                "accuracy": _acc_rows if isinstance(_acc_rows, list) else [],
                "repo_updated_utc": _upd_ts,
                "fdr": _fdr_meta,
            }
            return _cached_ok(json.dumps(_intel_out, ensure_ascii=False, separators=(",", ":")).encode())
        # Plan-only season fixture range; reuse the canonical Home matrix builder.
        # The default ten-GW route and every projection/replay path stay unchanged.
        if path == "/api/home-rotation-fdr" and method in ("GET", "HEAD"):
            params = parse_qs(query, keep_blank_values=True)
            req_view = (params.get("view") or ["rolling"])[0]
            insights = req_view == "insights"
            home = req_view == "home"
            market = req_view == "market"
            raw_start = params.get("gw", [])
            raw_count = params.get("weeks", ["6"])
            if len(raw_start) != 1 or not re.fullmatch(r"[1-9]\d?", raw_start[0]) or not 1 <= int(raw_start[0]) <= 38:
                return err(400, "Invalid gameweek.")
            if not home and not market and (len(raw_count) != 1 or not re.fullmatch(r"[1-9]|10", raw_count[0])):
                return err(400, "Choose from 1 to 10 gameweeks.")
            from vortex_math_bridge import EditionUnavailable
            try:
                start = int(raw_start[0])
                if market:
                    result = asyncio.run(site_market.home_market_board(start))
                elif home:
                    result = asyncio.run(site_competitions.home_match_forecast(start))
                else:
                    v_mode = "average" if req_view == "average" else ("insights" if insights else "rolling")
                    result = asyncio.run(site_competitions.home_rotation(
                        start, insights=insights, count=int(raw_count[0]), view_mode=v_mode))
            except EditionUnavailable as exc:
                return _response(environ,start_response,503,json.dumps({
                    "error":exc.diagnostic["reason"],"diagnostics":[exc.diagnostic]}).encode())
            except Exception:
                if market:
                    return err(503, "No verified market odds for this gameweek.")
                return err(502, "Fresh canonical rotation FDR unavailable.")
            return _cached_ok(json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode())
        if path == "/api/fantasy-deadlines" and method in ("GET", "HEAD"):
            try:
                boot = asyncio.run(vortex.bootstrap())
                stamp = vortex.CACHE_META.get("bootstrap-static/", 0)
                events = [{"id": e["id"], "deadline_time": e["deadline_time"]}
                          for e in boot.get("events", []) if e.get("deadline_time")]
                if not stamp or time.time() - stamp > 1800 or not events:
                    return err(502, "Fresh official FPL deadline unavailable.")
                return _cached_ok(json.dumps({"events": events, "source": "Official FPL", "fetched_at": stamp}, separators=(",", ":")).encode())
            except Exception:
                return err(502, "Official FPL deadline unavailable.")
        if path == "/api/home-competition-fdr" and method in ("GET", "HEAD"):
            try:
                qs = parse_qs(query, keep_blank_values=True)
                start = int(qs.get("gw", ["0"])[0])
                if not 1 <= start <= 38:
                    return err(400, "Invalid gameweek.")
                raw_weeks = qs.get("weeks", [])
                if raw_weeks and (len(raw_weeks) != 1 or not re.fullmatch(r"[1-9]|10", raw_weeks[0])):
                    return err(400, "Choose from 1 to 10 gameweeks.")
                count = int(raw_weeks[0]) if raw_weeks else None
                interactive = qs.get("interactive", ["0"])[0] == "1"
                result = asyncio.run(site_competitions.home_calendar(start, count=count, interactive=interactive))
            except Exception:
                return err(502, "Fresh canonical all-competitions FDR unavailable.")
            raw_comp = json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode()
            if "cup-slot-head" in result.get("html", ""):
                return _cached_ok(raw_comp)
            return _send_precompressed(environ, start_response, 200, raw_comp, None, "application/json; charset=utf-8", cache_control="no-store")
        if path == "/api/plan-fixture-matrix" and method in ("GET", "HEAD"):
            try:
                result = asyncio.run(vortex.team_matrix(38, plan_season=True))
            except Exception:
                return err(502, "Fresh canonical VORTEX fixture difficulty unavailable.")
            return _cached_ok(json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode())
        if path.startswith("/api/mini-leagues/") and method == "GET":
            parts = path.removeprefix("/api/mini-leagues/").split("/")
            if not parts or not rival_tracker.valid_id(parts[0]):
                return err(400, "Invalid manager.")
            try:
                qs = parse_qs(query, keep_blank_values=True)
                if len(parts) == 1:
                    result = asyncio.run(mini_league.directory(int(parts[0])))
                elif len(parts) == 2 and parts[1] == "workspace":
                    cat = (qs.get("category") or ["league"])[0]
                    kind = (qs.get("kind") or ["classic"])[0]
                    lid = (qs.get("id") or ["314"])[0]
                    raw_page = (qs.get("page") or ["1"])[0]
                    raw_gw = (qs.get("gw") or [""])[0]
                    page_num = int(raw_page) if raw_page.isdigit() and 1 <= int(raw_page) <= mini_league.MAX_PAGE else 1
                    req_gw = int(raw_gw) if raw_gw.isdigit() and 1 <= int(raw_gw) <= 38 else None
                    result = asyncio.run(mini_league.workspace(int(parts[0]), cat, kind, lid, page=page_num, gw=req_gw))
                elif len(parts) == 3 and parts[1] == "team" and rival_tracker.valid_id(parts[2]):
                    raw_gw = (qs.get("gw") or [""])[0]
                    req_gw = int(raw_gw) if raw_gw.isdigit() and 1 <= int(raw_gw) <= 38 else None
                    result = asyncio.run(mini_league.single_team(int(parts[0]), int(parts[2]), gw=req_gw))
                elif len(parts) == 5 and parts[1] in ("classic","h2h") and rival_tracker.valid_id(parts[2]) and all(p.isdigit() and len(p)<=7 for p in parts[3:]):
                    result = asyncio.run(mini_league.standings(int(parts[0]),parts[1],int(parts[2]),int(parts[3]),int(parts[4])))
                else:
                    return err(400, "Invalid league request.")
            except ValueError:
                return err(404, "Published league data unavailable.")
            except Exception:
                return err(502, "Official FPL league temporarily unavailable.")
            return _response(environ,start_response,200,json.dumps(result,ensure_ascii=False).encode())
        if path == "/api/rivals-market" and method != "POST":
            try:
                result = asyncio.run(rival_tracker.market_snapshot())
            except Exception:
                return err(502, "Official FPL transfer market temporarily unavailable.")
            return _cached_ok(json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode())
        if path.startswith("/api/home-safety/") and method == "GET":
            parts=path.removeprefix("/api/home-safety/").split("/")
            if len(parts)!=2 or not rival_tracker.valid_id(parts[0]) or not parts[1].isdigit() or not 1<=int(parts[1])<=38:
                return err(400, "Invalid manager or gameweek.")
            try:
                args=(int(parts[0]),int(parts[1]))
                if parse_qs(query).get("summary")==["1"]:
                    result=asyncio.run(home_live_tracker.completed_safety(*args,summary_only=True))
                else:
                    result=asyncio.run(home_live_tracker.completed_safety(*args))
            except Exception:
                return err(502, "Official finalized gameweek history unavailable.")
            return _response(environ,start_response,200,json.dumps(result,ensure_ascii=False).encode())
        if path.startswith("/api/home-live-tracker/") and method == "GET":
            mid = path.rsplit("/", 1)[-1]
            if not rival_tracker.valid_id(mid):
                return err(400, "Invalid manager.")
            try:
                result = asyncio.run(home_live_tracker.snapshot(int(mid)))
            except Exception:
                return err(502, "Official live tracker data unavailable.")
            return _response(environ, start_response, 200, json.dumps(result, ensure_ascii=False).encode())
        if path == "/api/rivals/rank-ladder" and method != "POST":
            try:
                force = parse_qs(query).get("refresh") == ["1"]
                result = asyncio.run(rival_tracker.rank_ladder_snapshot(force=force))
            except Exception:
                return err(502, "Official FPL rank ladder temporarily unavailable.")
            return _cached_ok(json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode())
        if path.startswith("/api/rivals/") and method != "POST":
            parts = path.removeprefix("/api/rivals/").split("/")
            if len(parts) == 2 and parts[0] == "template-team":
                if parts[1] not in ("100", "1000", "10000", "50000", "100000"):
                    return err(400, "Invalid rank cohort.")
                try:
                    force = parse_qs(query).get("refresh") == ["1"]
                    result = asyncio.run(rival_tracker.template_team_snapshot(int(parts[1]), force=force))
                except ValueError:
                    return err(404, "Template team unavailable.")
                except Exception:
                    return err(502, "Official FPL cohort data temporarily unavailable.")
                return _cached_ok(json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode())
            if len(parts) == 2 and parts[1] == "season-insights":
                if not rival_tracker.valid_id(parts[0]):
                    return err(400, "Invalid FPL manager ID.")
                try:
                    result = asyncio.run(rival_tracker.season_insights_snapshot(int(parts[0])))
                except ValueError:
                    return err(404, "Season insights unavailable.")
                except Exception:
                    return err(502, "Public FPL season insights temporarily unavailable.")
                return _response(environ, start_response, 200, json.dumps(result, ensure_ascii=False).encode())
            if len(parts) == 3 and parts[1] == "rank-insights":
                if not rival_tracker.valid_id(parts[0]) or parts[2] not in ("100", "1000", "10000", "50000", "100000"):
                    return err(400, "Invalid manager or rank group.")
                try:
                    result = asyncio.run(rival_tracker.rank_snapshot(int(parts[0]), int(parts[2])))
                except ValueError:
                    return err(404, "Published rank insights unavailable.")
                except Exception:
                    return err(502, "Official FPL rank data temporarily unavailable.")
                return _response(environ, start_response, 200, json.dumps(result, ensure_ascii=False).encode())
            if len(parts) == 3 and parts[1] == "transfers":
                if not rival_tracker.valid_id(parts[0]) or not parts[2].isdigit() or len(parts[2]) > 2 or not 1 <= int(parts[2]) <= 38:
                    return err(400, "Invalid FPL manager ID or gameweek.")
                try:
                    result = asyncio.run(rival_tracker.transfer_snapshot(int(parts[0]), int(parts[2])))
                except ValueError:
                    return err(404, "Published transfers unavailable.")
                except Exception:
                    return err(502, "Public FPL transfer data temporarily unavailable.")
                return _response(environ, start_response, 200, json.dumps(result, ensure_ascii=False).encode())
            if len(parts) == 3 and parts[1] == "gw":
                if not rival_tracker.valid_id(parts[0]) or not parts[2].isdigit() or len(parts[2]) > 2 or not 1 <= int(parts[2]) <= 38:
                    return err(400, "Invalid FPL manager ID or gameweek.")
                try:
                    result = asyncio.run(rival_tracker.historical_snapshot(int(parts[0]), int(parts[2])))
                except ValueError:
                    return err(404, "Historical squad unavailable.")
                except Exception:
                    return err(502, "Public FPL historical data temporarily unavailable.")
                return _cached_ok(json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode())
            mid = path.removeprefix("/api/rivals/")
            if not rival_tracker.valid_id(mid):
                return err(400, "Invalid FPL manager ID.")
            try:
                result = asyncio.run(rival_tracker.manager_snapshot(int(mid)))
            except ValueError:
                return err(404, "Manager unavailable.")
            except Exception:
                return err(502, "Public FPL manager data temporarily unavailable.")
            return _cached_ok(json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode(), cache_control="private, max-age=10")
        if path == "/api/share-image" and method != "POST":
            image_url = parse_qs(query).get("url", [""])[0]
            if not graphic_share.allowed_image(image_url):
                return err(400, "Unsupported image URL.")
            try:
                data, mime = graphic_share.fetch_image(image_url)
                return _response(environ, start_response, 200, data, mime)
            except Exception:
                return err(502, "Image unavailable.")
        if path == "/api/home-bootstrap" and method != "POST":
            boot = asyncio.run(vortex.bootstrap())
            from datetime import datetime, timezone
            stamp = vortex.CACHE_META.get("bootstrap-static/", 0)
            meta = {"fetched_at": datetime.fromtimestamp(stamp, timezone.utc).isoformat() if stamp else None,
                    "stale": not stamp or time.time() - stamp > 1800}
            if parse_qs(query).get("compact") == ["1"]:
                boot = {
                    "elements": [{k: v for k, v in player.items() if k in _INSIGHT_PLAYER_FIELDS}
                                 for player in boot.get("elements", [])],
                    "teams": boot.get("teams", []),
                    "events": boot.get("events", []),
                }
            return _cached_ok(
                json.dumps({**boot, "_vortex_source": meta}, ensure_ascii=False, separators=(",", ":")).encode()
            )
        if path == "/api/live-prices" and method in ("GET", "HEAD"):
            from datetime import datetime, timezone
            def _num_or_none(val):
                if val is None or isinstance(val, bool):
                    return None
                try:
                    n = float(str(val).strip())
                    return n if math.isfinite(n) else None
                except (TypeError, ValueError):
                    return None
            if _is_refresh:
                vortex.CACHE.pop("bootstrap-static/", None)
                vortex.CACHE_META.pop("bootstrap-static/", None)
                vortex._FPL_RETRY_AFTER.pop("bootstrap-static/", None)
            boot = asyncio.run(vortex.bootstrap(ttl=15 if not _is_refresh else 0))
            stamp = vortex.CACHE_META.get("bootstrap-static/", 0)
            game_cfg = boot.get("game_config") or {}
            cfg_settings = game_cfg.get("settings") or {}
            cfg_status = game_cfg.get("status") or {}
            deadlines = [str(d) for d in (cfg_settings.get("price_change_deadlines") or []) if d]
            last_updated = cfg_status.get("price_change_last_updated")
            now_dt = datetime.now(timezone.utc)
            hrs_to_dl = None
            ref_dt = now_dt
            if isinstance(last_updated, str) and last_updated.strip():
                try:
                    ref_dt = datetime.fromisoformat(last_updated.strip().replace("Z", "+00:00"))
                except ValueError:
                    ref_dt = now_dt
            for dl in deadlines:
                try:
                    dl_dt = datetime.fromisoformat(dl.strip().replace("Z", "+00:00"))
                    if dl_dt > ref_dt:
                        hrs_to_dl = (dl_dt - ref_dt).total_seconds() / 3600.0
                        break
                except ValueError:
                    continue
            pos_map = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}
            teams_by_id = {}
            teams_out = []
            for t in boot.get("teams", []):
                tid = t.get("id")
                if tid is None:
                    continue
                tid_int = int(tid)
                teams_by_id[tid_int] = t
                teams_out.append({
                    "id": tid_int,
                    "name": t.get("name") or "",
                    "short_name": t.get("short_name") or "",
                    "code": int(t.get("code") or 0),
                })
            teams_out.sort(key=lambda x: str(x["name"]))
            elements_out = []
            for e in boot.get("elements", []):
                if e.get("removed"):
                    continue
                tid = int(e.get("team") or 0)
                team_obj = teams_by_id.get(tid, {})
                pct = _num_or_none(e.get("price_change_percent"))
                projs = e.get("price_change_projections") or []
                p0 = _num_or_none(projs[0].get("projected_percent")) if len(projs) > 0 and isinstance(projs[0], dict) else None
                p1 = _num_or_none(projs[1].get("projected_percent")) if len(projs) > 1 and isinstance(projs[1], dict) else None
                p2 = _num_or_none(projs[2].get("projected_percent")) if len(projs) > 2 and isinstance(projs[2], dict) else None
                proj_pct = p0 if p0 is not None else pct
                if p2 is not None and p0 is not None:
                    hr_change = round((p2 - p0) / 48.0, 2)
                elif p1 is not None and p0 is not None:
                    hr_change = round((p1 - p0) / 24.0, 2)
                elif p0 is not None and pct is not None and hrs_to_dl and hrs_to_dl > 0.05:
                    hr_change = round((p0 - pct) / hrs_to_dl, 2)
                else:
                    hr_change = 0.0
                if hr_change == -0.0:
                    hr_change = 0.0
                elements_out.append({
                    "id": int(e.get("id") or 0),
                    "code": int(e.get("code") or 0),
                    "photo": e.get("photo") or "",
                    "name": e.get("web_name") or "",
                    "first_name": e.get("first_name") or "",
                    "second_name": e.get("second_name") or "",
                    "team": tid,
                    "team_short": team_obj.get("short_name") or "",
                    "team_name": team_obj.get("name") or "",
                    "team_code": int(team_obj.get("code") or 0),
                    "badge_urls": vortex.badge_candidates(team_obj) if team_obj else [],
                    "element_type": int(e.get("element_type") or 0),
                    "position": pos_map.get(int(e.get("element_type") or 0), ""),
                    "price_tenths": int(e.get("now_cost") or 0),
                    "selected_by_percent": round(_num_or_none(e.get("selected_by_percent")) or 0.0, 1),
                    "price_change_percent": pct,
                    "projected_percent": proj_pct,
                    "hourly_change": hr_change,
                    "price_change_hourly_rate": e.get("price_change_hourly_rate"),
                    "cost_change_event": int(e.get("cost_change_event") or 0),
                    "transfers_in_event": int(e.get("transfers_in_event") or 0),
                    "transfers_out_event": int(e.get("transfers_out_event") or 0),
                    "status": e.get("status") or "a",
                    "news": e.get("news") or "",
                    "chance_of_playing_next_round": e.get("chance_of_playing_next_round"),
                    "calibrating": bool(e.get("price_change_calibrating")),
                    "locked_until": e.get("price_change_locked_until"),
                })
            payload = {
                "source": "Official FPL Live",
                "server_time": time.time(),
                "fetched_at": datetime.fromtimestamp(stamp, timezone.utc).isoformat() if stamp else None,
                "last_updated": last_updated,
                "deadlines": deadlines,
                "teams": teams_out,
                "elements": elements_out,
            }
            return _cached_ok(
                json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode(),
                cache_control="no-store",
            )
        if path == "/api/player-advanced-stats" and method in ("GET", "HEAD"):
            finished_gw = None
            try:
                boot = asyncio.run(vortex.bootstrap())
                finished_gw = max(
                    (int(e["id"]) for e in boot.get("events", []) if e.get("finished") or e.get("is_current")),
                    default=None,
                )
            except Exception:
                finished_gw = None
            data = player_advanced_stats.get_player_advanced_stats(finished_gw)
            return _cached_ok(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode())
        if path == "/api/home-history" and method != "POST":
            with _history_lock:
                now = time.monotonic()
                if _is_refresh or _history_cache is None or now - _history_cached_at >= 1800:
                    data = asyncio.run(home_history.home_history())
                    if not data.get("available"):
                        if _history_cache is None:
                            return err(502, "Official gameweek history temporarily unavailable.")
                    elif _is_refresh or _history_cache is None or len(data["available"]) >= len(_history_cache["available"]):
                        _history_cache = data
                        _history_raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
                        _history_gz = gzip.compress(_history_raw, compresslevel=3)
                        _history_cached_at = now
                h_raw, h_gz = _history_raw, _history_gz
            return _send_precompressed(environ, start_response, 200, h_raw, h_gz, "application/json; charset=utf-8", cache_control="private, max-age=60")
        request = object.__new__(_Request)
        request.path = quote(path, safe="/:@-._~") + ("?" + query if query else "")
        request.headers = {"Content-Length": str(len(body))}
        request.rfile = io.BytesIO(body)
        request.wfile = io.BytesIO()
        request.code = 500
        request.content_type = "application/json; charset=utf-8"
        if method == "POST":
            request.do_POST()
        else:
            request.do_GET()
        if request.code == 503:
            # Handler emits a sanitized canonical DATA NOTE; preserve it.
            return _response(environ,start_response,503,request.wfile.getvalue(),request.content_type)
        if request.code >= 500:
            return err(502, "VORTEX could not complete the request.")
        response_body = request.wfile.getvalue()
        if method in ("GET", "HEAD") and request.code == 200 and path in ("/api/players", "/api/player-stats") and _qs.get("include_scenarios") != ["1"]:
            response_body = _strip_player_scenarios(response_body)
        if method == "GET" and request.code == 200 and re.fullmatch(r"/api/manager/[1-9][0-9]{0,7}", path):
            data = json.loads(response_body)
            data["home_current_ft"] = home_current_ft(data)
            ft_meta = home_next_ft_meta(data)
            data["home_next_ft"] = ft_meta.get("ft")
            data["home_next_ft_estimated"] = bool(ft_meta.get("estimated"))
            if data.get("public_picks_available"):
                data["free_transfers_at_deadline"] = ft_meta.get("ft")
                data["free_transfers_remaining"] = ft_meta.get("ft")
                data["opening_free_transfers"] = ft_meta.get("opening_ft")
                data["pending_transfers_count"] = ft_meta.get("pending_transfers", 0)
                data["free_transfers_estimated"] = bool(ft_meta.get("estimated"))
                data["free_transfers_reason"] = ft_meta.get("reason")
            response_body = json.dumps(data, ensure_ascii=False).encode()
        if request.code == 200 and _cache_key is not None and (method in ("GET", "HEAD") or (method == "POST" and path == "/api/planner-paths")):
            cc = "no-store" if path == "/api/gw-stats" else "private, max-age=30"
            return _cached_ok(response_body, request.content_type, cache_control=cc)
        return _response(environ, start_response, request.code, response_body, request.content_type)
    except Exception:
        return err(500, "Hosted request failed.")
    finally:
        slots.release()

