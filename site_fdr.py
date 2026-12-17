"""Read the canonical FDR export without importing scientific/video dependencies."""
from __future__ import annotations

import json
import math
import os
import time
from threading import Lock
from urllib.request import HTTPRedirectHandler, Request, build_opener
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_FEED = ROOT / "data" / "fdr" / "forecasts.json"
MAX_AGE = timedelta(hours=12)
SOURCE = "VORTEX canonical FDR"
FEED_URL = ("https://api.github.com/repos/mukundacity-glitch/fpl-site/"
            "contents/data/fdr/forecasts.json?ref=main")
TOKEN_ENV = "VORTEX_GITHUB_READ_TOKEN"

class FDRUnavailable(RuntimeError):
    """A fixture cannot be scored without the fresh canonical model."""

_feed_lock = Lock()
_last_feed = None
_retry_at = 0.0


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward the repository credential to another URL.
        return None


def _download_feed():
    token = os.environ.get(TOKEN_ENV, "").strip()
    if not token:
        raise ValueError("Private FDR read credential not configured")
    request = Request(FEED_URL, headers={
        "Accept": "application/vnd.github.raw+json",
        "Authorization": "Bearer " + token,
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "VORTEX-FDR-site",
        "Cache-Control": "no-cache",
    })
    with build_opener(_NoRedirect()).open(request, timeout=8) as response:
        data = response.read(2_000_001)
    if len(data) > 2_000_000:
        raise ValueError("Forecast feed exceeds size limit")
    return json.loads(data)

def _remote_payload():
    """Share a single refresh and revalidate cached data against each fixture list."""
    global _last_feed, _retry_at
    with _feed_lock:
        now = time.monotonic()
        if now >= _retry_at:
            try:
                payload = _download_feed()
                # The Contents endpoint reads the current private main feed.
                # Reject stale or malformed refreshes before replacing the cache.
                if not isinstance(payload, dict) or payload.get("execution_mode") != "live" or payload.get("stale") is not False:
                    raise ValueError("Not a fresh live export")
                for key in ("as_of_utc", "prediction_as_of_utc", "generated_at_utc"):
                    stamp = instant(payload[key])
                    checked_at = datetime.now(timezone.utc)
                    if stamp > checked_at + timedelta(minutes=5) or checked_at - stamp > MAX_AGE:
                        raise ValueError("Forecast timestamp outside freshness window")
            except (OSError, ValueError, KeyError, TypeError, OverflowError):
                _retry_at = now + 20
                if _last_feed is None:
                    raise
            else:
                _last_feed = payload
                _retry_at = now + 60
        if _last_feed is None:
            raise ValueError("Forecast service cooling down")
        return _last_feed


def instant(value):
    result = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("Naive timestamp")
    return result.astimezone(timezone.utc)

def number(value, minimum, maximum):
    if isinstance(value, bool):
        raise ValueError("Boolean is not a forecast")
    value = float(value)
    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError("Invalid forecast value")
    return value

def validated_rows(payload, fixtures, teams, now=None):
    """Reject stale/replay data, wrong season, changed fixtures and incomplete pairs."""
    now = now or datetime.now(timezone.utc)
    if not isinstance(payload, dict) or payload.get("execution_mode") != "live" or payload.get("stale") is not False:
        raise ValueError("Not a fresh live export")
    for key in ("as_of_utc", "prediction_as_of_utc", "generated_at_utc"):
        stamp = instant(payload[key])
        if stamp > now + timedelta(minutes=5) or now - stamp > MAX_AGE:
            raise ValueError("Forecast timestamp outside freshness window")
    expected = {int(t["id"]): int(t["code"]) for t in teams.values()}
    observed = {int(t["id"]): int(t["code"]) for t in payload["teams"]}
    if expected != observed:
        raise ValueError("FPL club identities do not match")
    fixtures_by_id = {int(f["id"]): f for f in fixtures
                      if f.get("id") is not None and f.get("event") is not None
                      and not f.get("finished") and not f.get("started")}
    rows = {}
    invalid = set()
    for r in payload["rows"]:
        try:
            fid, tid = int(r["fixture_id"]), int(r["team_id"])
            f = fixtures_by_id.get(fid)
            if f is None:
                continue
            if (fid, tid) in rows:
                invalid.add(fid)
                continue
            h, a = int(f["team_h"]), int(f["team_a"])
            venue, opponent = ("H", a) if tid == h else ("A", h) if tid == a else (None, None)
            if (venue is None or r["venue"] != venue or int(r["opponent_id"]) != opponent
                    or int(r["gameweek"]) != int(f["event"]) or r.get("finished") or r.get("started")
                    or instant(r["kickoff"]) != instant(f["kickoff_time"])
                    or r.get("status") != "current research forecast"):
                invalid.add(fid)
                continue
            attack = number(r["attack_fdr"], 1, 5)
            defence = number(r["defence_fdr"], 1, 5)
            overall = number(r["overall_fdr"], 1, 5)
            if not attack.is_integer() or not defence.is_integer() or abs(overall - (attack + defence) / 2) > 1e-6:
                invalid.add(fid)
                continue
            rows[(fid, tid)] = {"fdr": overall, "attack_fdr": int(attack),
                               "defence_fdr": int(defence), "overall_fdr": overall,
                               "xg": number(r["projected_goals"], 0, 20),
                               "cs_probability": number(r["cs_probability"], 0, 1),
                               **({"win_probability": number(r["win_probability"], 0, 1)} if r.get("win_probability") is not None else {}),
                               "source": SOURCE}
        except (KeyError, ValueError, TypeError, OverflowError):
            if isinstance(r, dict) and str(r.get("fixture_id", "")).isdigit():
                invalid.add(int(r["fixture_id"]))
    return {key: row for key, row in rows.items()
            if key[0] not in invalid and all((key[0], int(fixtures_by_id[key[0]][side])) in rows
                                             for side in ("team_h", "team_a"))}

def load_rows(fixtures, teams):
    path = os.environ.get("VORTEX_FDR_FILE")
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8")) if path else _remote_payload()
        return validated_rows(payload, fixtures, teams)
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
        raise FDRUnavailable("Fresh VORTEX FDR unavailable; no substitute ratings used") from exc
