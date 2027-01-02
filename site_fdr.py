"""Read the canonical FDR export without importing scientific/video dependencies."""
from __future__ import annotations

import json
import math
import os
import re
import time
from threading import Lock
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_FEED = ROOT / "data" / "fdr" / "forecasts.json"
MAX_AGE = timedelta(hours=12)
CANONICAL_MAX_AGE = timedelta(hours=8)
SOURCE = "VORTEX canonical FDR"
FEED_URL = "https://raw.githubusercontent.com/mukundacity-glitch/fpl-site/main/data/fdr/forecasts.json"
_GITHUB_TOKEN_ENV_VARS = ("GITHUB_DATA_TOKEN", "FPL_DATA_READ_TOKEN", "GITHUB_TOKEN")
_ALLOWED_GITHUB_HOSTS = frozenset({"api.github.com", "raw.githubusercontent.com"})

class FDRUnavailable(RuntimeError):
    """A fixture cannot be scored without the fresh canonical model."""

_feed_lock = Lock()
_last_feed = None
_retry_at = 0.0


def _github_auth_headers(url):
    parsed = urlsplit(str(url))
    if parsed.scheme == "https" and parsed.hostname in _ALLOWED_GITHUB_HOSTS:
        for env_name in _GITHUB_TOKEN_ENV_VARS:
            token = (os.environ.get(env_name) or "").strip()
            if token:
                return {"Authorization": f"Bearer {token}"}
    return {}


def _download_feed(url=FEED_URL):
    headers = {
        "Accept": "application/vnd.github.raw+json",
        "User-Agent": "VORTEX-FDR-site",
        "Cache-Control": "no-cache",
    }
    headers.update(_github_auth_headers(url))
    request = Request(url, headers=headers)
    with urlopen(request, timeout=8) as response:
        final_url = response.geturl() if hasattr(response, "geturl") else url
        if isinstance(final_url, str) and final_url and final_url != url:
            final_parsed = urlsplit(final_url)
            if final_parsed.scheme != "https" or final_parsed.hostname not in _ALLOWED_GITHUB_HOSTS:
                raise ValueError("Unexpected response redirect")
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
                # The raw CDN can lag a successful refresh. Read the same file
                # via Contents only on expiry, never bypass row validation.
                if isinstance(payload, dict) and payload.get("as_of_utc"):
                    age = datetime.now(timezone.utc) - instant(payload["as_of_utc"])
                    if age >= (CANONICAL_MAX_AGE if payload.get("format_version") == 2 else MAX_AGE):
                        payload = _download_feed(
                            "https://api.github.com/repos/mukundacity-glitch/fpl-site/"
                            "contents/data/fdr/forecasts.json?ref=main"
                        )
            except (OSError, ValueError):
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

def validated_rows(payload, fixtures, teams, now=None, *, allow_stale=False):
    """Reject stale/replay data, wrong season, changed fixtures and incomplete pairs."""
    now = now or datetime.now(timezone.utc)
    if not isinstance(payload, dict) or payload.get("execution_mode") != "live":
        raise ValueError("Not a fresh live export")
    if payload.get("stale") is not False and not allow_stale:
        raise ValueError("Not a fresh live export")
    for key in ("as_of_utc", "prediction_as_of_utc", "generated_at_utc"):
        stamp = instant(payload[key])
        if stamp > now + timedelta(minutes=5):
            raise ValueError("Forecast timestamp outside freshness window")
        if now - stamp >= (CANONICAL_MAX_AGE if payload.get("format_version") == 2 else MAX_AGE) and not allow_stale:
            raise ValueError("Forecast timestamp outside freshness window")
    canonical = payload.get("format_version") == 2
    if canonical and (payload.get("source") != "MY-FPL-DATA"
            or not re.fullmatch(r"[0-9a-f]{40}", str(payload.get("source_ref", "")))
            or not re.fullmatch(r"[0-9a-f]{64}", str(payload.get("forecast_sha256", "")))):
        raise ValueError("Canonical fixture export provenance missing")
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
            if ((not canonical and (not attack.is_integer() or not defence.is_integer()))
                    or abs(overall - (attack + defence) / 2) > 1e-6):
                invalid.add(fid)
                continue
            if canonical:
                win, draw, loss = (number(r[k], 0, 1) for k in
                                   ("win_probability", "draw_probability", "loss_probability"))
                if abs(win + draw + loss - 1.0) > 1e-6:
                    invalid.add(fid)
                    continue
            rows[(fid, tid)] = {"fdr": overall, "attack_fdr": attack if canonical else int(attack),
                               "defence_fdr": defence if canonical else int(defence), "overall_fdr": overall,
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

def _local_payload():
    path = os.environ.get("VORTEX_FDR_FILE") or DEFAULT_FEED
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_payload(*, allow_stale=False):
    path = os.environ.get("VORTEX_FDR_FILE")
    errors = []
    if path:
        try:
            return json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError) as exc:
            errors.append(exc)
    else:
        try:
            return _remote_payload()
        except (OSError, ValueError, KeyError, TypeError) as exc:
            errors.append(exc)
        try:
            return _local_payload()
        except (OSError, ValueError, TypeError) as exc:
            errors.append(exc)
    raise FDRUnavailable("Fresh VORTEX FDR unavailable; no substitute ratings used") from (errors[0] if errors else None)


def load_rows(fixtures, teams, *, allow_stale=False):
    try:
        payload = load_payload(allow_stale=allow_stale)
        return validated_rows(payload, fixtures, teams, allow_stale=allow_stale)
    except (OSError, ValueError, KeyError, TypeError, OverflowError, FDRUnavailable) as exc:
        raise FDRUnavailable("Fresh VORTEX FDR unavailable; no substitute ratings used") from exc


class BundledTeamEdition:
    """Last verified bundled/canonical FDR rows, used when the live team edition cannot open."""

    def __init__(self, rows, source_ref, calculated_at, gameweek, stale=False, stale_diagnostic=None):
        self.rows = rows
        self.source_ref = source_ref
        self.calculated_at = calculated_at
        self.gameweek = gameweek
        self.stale = stale
        self.stale_diagnostic = stale_diagnostic

    def team_rows(self, team_id, gameweek):
        return self.rows.get((team_id, gameweek), ())


def bundled_team_edition(bootstrap, fixtures, *, now=None):
    """Build a team edition from the last verified data/fdr export."""
    now = now or datetime.now(timezone.utc)
    payload = load_payload(allow_stale=True)
    teams = {int(t["id"]): t for t in bootstrap.get("teams") or []}
    verified = validated_rows(payload, fixtures, teams, now, allow_stale=True)
    if not verified:
        raise FDRUnavailable("Bundled canonical FDR has no current fixture rows")
    by_id = {int(f["id"]): f for f in fixtures if f.get("id") is not None}
    grouped = {}
    for (fixture_id, team_id), row in verified.items():
        fixture = by_id[fixture_id]
        home = int(fixture["team_h"]) == int(team_id)
        opponent = int(fixture["team_a"] if home else fixture["team_h"])
        win = row.get("win_probability")
        draw = None
        loss = None
        source_row = next((r for r in payload.get("rows") or []
                           if int(r.get("fixture_id") or 0) == fixture_id and int(r.get("team_id") or 0) == team_id), {})
        if source_row:
            draw = source_row.get("draw_probability")
            loss = source_row.get("loss_probability")
            if win is None:
                win = source_row.get("win_probability")
        grouped.setdefault((team_id, int(fixture["event"])), []).append({
            "fixture_id": fixture_id,
            "opponent_id": opponent,
            "home": home,
            "gameweek": int(fixture["event"]),
            "attack_fdr": row["attack_fdr"],
            "defence_fdr": row["defence_fdr"],
            "overall_fdr": row["overall_fdr"],
            "projected_goals": row["xg"],
            "clean_sheet_probability": row["cs_probability"],
            "odds": {
                "home_win_probability": win if home else loss,
                "draw_probability": draw if draw is not None else 0.0,
                "away_win_probability": loss if home else win,
            },
            "source": SOURCE,
            "source_ref": payload.get("source_ref") or "bundled-fdr",
        })
    age = now - instant(payload["as_of_utc"])
    stale = age >= (CANONICAL_MAX_AGE if payload.get("format_version") == 2 else MAX_AGE) or payload.get("stale") is True
    diagnostic = None
    if stale:
        diagnostic = {
            "code": "STALE_EDITION",
            "reason": "The last verified canonical FDR export is aged. Fixture difficulty remains available with an explicit stale diagnostic.",
            "source": SOURCE,
            "source_ref": payload.get("source_ref") or "bundled-fdr",
            "consumer": "fpl-site",
            "action": "refresh the canonical FDR feed; keep using this verified export until a newer one is published",
            "blocking": False,
            "age_hours": round(age.total_seconds() / 3600.0, 2),
        }
    gameweek = min((gw for _, gw in grouped), default=1)
    return BundledTeamEdition(grouped, payload.get("source_ref") or "bundled-fdr",
                              payload.get("as_of_utc"), gameweek, stale, diagnostic)

