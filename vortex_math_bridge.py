"""Candidate Vortex FPL Data reader for website migration (no live activation).

All forecast values are returned by Vortex Math. This module handles only
immutable input transport, validation, field mapping, and explicit diagnostics.
"""
from __future__ import annotations

from collections import defaultdict
from copy import deepcopy
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import gzip
from hashlib import sha256
from importlib.util import find_spec
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import threading
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

REPOSITORY = 'mukundacity-glitch/MY-FPL-DATA'
ENGINE_COMMIT = '8f41a94074d2eefc5ba7ccd84d2ee0dfaa0ea62a'
# SHA-256 calculated from source bytes independently matched to every Git blob
# at ENGINE_COMMIT. Pinning a package version alone is insufficient.
_ENGINE_FILES = {
    '__init__.py': '4a53f93c7f66c234f411f54b3ba0e899905be3b56c5bed62ce54cdc796c923df',
    '_core/__init__.py': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
    '_core/day3_news_context.py': '89be6cb2dfa6e26c253a8faa1d59990f9e7bdfbca29b3efc34104507db8c99d6',
    '_core/day3_team_forecast.py': '718674895eca0e8866aecf51679a77396d5942b2deb963eb088482dbc9ab5467',
    '_core/day3_team_goal_components.py': 'fa3a66b108c5d1a6c25551b6b054d8b77d5400105f958e7656cc33ce9117e033',
    '_core/day3_team_odds.py': 'a252297585c3ba6d3ee2214d21488eda77e7867bcda5fc235caf01d47450dba4',
    '_core/day3_team_prior.py': 'a508c475f304890212676ad15dc4a6dad470e25524d1b76e88622c7041fe83fb',
    '_core/fpl_scoring.py': '971896f8ca997c5f5feebab2146cdab9f5cf5947f3c3bfb7d6fa6666720b912a',
    '_core/player.py': '0903272602d79a04acd4c3d8f0614767ce6e945eb7a5c0b46e8191aba6c74079',
    '_core/point_in_time.py': '357b8e679aad203222cfa1b5955d320c9f954f70e3e29f25b3d5c3aa91cc6bb3',
    'metrics.py': '7465162337f2cd4dfaeaaf37d6612eb7e422cdc547ebbdb8161f3d6eeb2851f6',
}
SOURCE_NAME = 'FPL Data'
MAX_FORECAST_AGE = timedelta(hours=8)
# Phase 2 editions are ~12 MB compressed / ~130 MB JSON. Keep generous headroom
# while remaining bounded for Vercel Serverless Function memory and latency.
MAX_FORECAST_COMPRESSED_BYTES = 50_000_000
MAX_FORECAST_JSON_BYTES = 300_000_000
MAX_ARCHIVE_COMPRESSED_BYTES = 16_000_000
MAX_ARCHIVE_JSON_BYTES = 50_000_000
MAX_SCENARIOS_BYTES = 16_000_000
MAX_RECEIPT_BYTES = 128_000
MAX_GITHUB_JSON_BYTES = 64_000
MAX_GITHUB_COMMITS_BYTES = 512_000
FALLBACK_COMMIT_LIMIT = 12
LAST_GOOD_CANDIDATE = None
LAST_GOOD_TEAM = None
LAST_GOOD_CANDIDATE_INPUTS = None
LAST_GOOD_TEAM_INPUTS = None
_CANDIDATE_LOCK = threading.Lock()
_TEAM_LOCK = threading.Lock()
_FAST_TTL_SECONDS = 120.0
_HEAD_SHA_CACHE = {'sha': None, 'checked_at': 0.0}
_INPUTS_BY_SHA = {}
_SCENARIOS_BY_SHA = {}
_CANDIDATE_MEM_CACHE = None
_CANDIDATE_FAILURE = None  # short-lived roster-mismatch diagnostic, never a forecast
_TEAM_MEM_CACHE = None
_TEAM_ROWS_MEM_CACHE = None
RULED_OUT_STATUS = frozenset({'i', 's', 'u'})
CACHE_DIR = Path(os.environ.get('VORTEX_FPL_DATA_CACHE', '/tmp/vortex-fpl-data-cache'))
ARCHIVE = 'independent_data/archive/latest.json.gz'
ARCHIVE_RECEIPT = 'independent_data/archive/status.json'
FORECAST = 'exports/metrics_current/current-predictions.json.gz'
FORECAST_RECEIPT = 'exports/metrics_current/receipt.json'
SCENARIOS = 'exports/metrics_current/scenarios.json'
SCENARIO_SCHEMA = 'fpl_data_scenarios_v1'


class EditionUnavailable(RuntimeError):
    """A candidate input cannot safely be used; caller displays a diagnostic."""
    def __init__(self, message, *, code='INPUT_UNAVAILABLE', source_ref=None):
        super().__init__(message)
        self.code = code
        self.source_ref = source_ref

    @property
    def diagnostic(self):
        # Stable public messages only: do not expose arbitrary HTTP exceptions,
        # secrets, filesystem paths, or unverifiable values from raw input.
        reasons = {
            'PROVIDER_MISMATCH': 'Archive and forecast refer to different provider commits. Publish a matching edition from FPL Data.',
            'RUN_MISMATCH': 'Archive and forecast come from different calculation runs. Publish both from one verified run.',
            'RECEIPT_INVALID': 'An archive or forecast receipt is incomplete, invalid, or does not match its data digest.',
            'STALE_EDITION': 'The forecast edition is stale or does not match the current season, deadline, or gameweek.',
            'HISTORY_PENDING': 'FPL Data has not published matching settled history for this forecast edition.',
            'ROSTER_CHANGED': 'The current official player or club roster differs from the captured edition.',
            'FIXTURE_CHANGED': 'The current official fixture schedule differs from the captured edition.',
            'ENGINE_INVALID': 'The installed Vortex Math source does not match the approved package pin.',
            'INPUT_UNAVAILABLE': 'A required FPL Data input could not be retrieved or validated.',
            'COVERAGE_GAP': 'One or more required player forecasts are unavailable. Review the affected player or fixture.',
        }
        action = ('refresh the matching settled history in FPL Data' if self.code == 'HISTORY_PENDING'
                  else 'repair the canonical edition; do not substitute legacy forecasts')
        return {'code': self.code, 'reason': reasons.get(self.code, reasons['INPUT_UNAVAILABLE']),
                'source_ref': self.source_ref, 'source': SOURCE_NAME, 'consumer': 'fpl-site',
                'action': action}


def _engine_open_clock(now, stamps, deadline):
    """Open a verified bank after the engine's 12-hour window or deadline.

    Vortex Math refuses a bank once either capture is 12 hours old or the
    edition deadline has passed. The site keeps that verified edition available
    with a stale diagnostic so recommendations continue while FPL Data refreshes.
    """
    parsed = [instant(stamp) for stamp in stamps if stamp]
    close = deadline if isinstance(deadline, datetime) else instant(deadline)
    limits = [stamp + timedelta(hours=12) for stamp in parsed]
    limits.append(close)
    limit = min(limits)
    if now < limit and (not parsed or now >= max(parsed)):
        return now
    rewind = limit - timedelta(seconds=1)
    if parsed:
        rewind = max(rewind, max(parsed))
    return rewind


def _age_hours(checked, clock):
    return max(0.0, (clock - checked).total_seconds() / 3600.0)


def stale_diagnostic(source_ref, *, age_hours=None, reason=None):
    age = None if age_hours is None else round(float(age_hours), 2)
    text = reason or (
        'The last verified FPL Data edition is older than 8 hours. Forecasts remain available with an explicit stale diagnostic.'
        if age is None else
        f'The last verified FPL Data edition is {age:g} hours old. Forecasts remain available with an explicit stale diagnostic.'
    )
    payload = {
        'code': 'STALE_EDITION',
        'reason': text,
        'source': SOURCE_NAME,
        'source_ref': source_ref,
        'consumer': 'fpl-site',
        'action': 'refresh FPL Data; keep using this verified edition until a newer one is published',
        'blocking': False,
    }
    if age is not None:
        payload['age_hours'] = age
    return payload

def instant(value):
    dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if dt.tzinfo is None:
        raise ValueError('Unzoned input timestamp')
    return dt


def _digest(data):
    return sha256(data).hexdigest()


def _json(raw, limit):
    if len(raw) > limit:
        raise ValueError('Input exceeds declared byte limit')
    return json.loads(raw)


def _decompressed(raw, limit):
    with gzip.GzipFile(fileobj=BytesIO(raw)) as f:
        decoded = f.read(limit + 1)
    if len(decoded) > limit:
        raise ValueError('Decoded input exceeds declared byte limit')
    return decoded


_GITHUB_TOKEN_ENV_VARS = ('GITHUB_DATA_TOKEN', 'FPL_DATA_READ_TOKEN', 'GITHUB_TOKEN')
_ALLOWED_GITHUB_HOSTS = frozenset({'api.github.com', 'raw.githubusercontent.com'})


def _github_auth_headers(url):
    parsed = urlsplit(str(url))
    if parsed.scheme == 'https' and parsed.hostname in _ALLOWED_GITHUB_HOSTS:
        for env_name in _GITHUB_TOKEN_ENV_VARS:
            token = (os.environ.get(env_name) or '').strip()
            if token:
                return {'Authorization': f'Bearer {token}'}
    return {}


def _get(url, limit):
    headers = {
        'User-Agent': 'Vortex-FPL-Data-candidate',
        'Accept': 'application/vnd.github+json' if url.startswith('https://api.github.com/') else 'application/octet-stream',
    }
    headers.update(_github_auth_headers(url))
    request = Request(url, headers=headers)
    last_error = None
    for attempt in range(3):
        try:
            with urlopen(request, timeout=20) as response:
                final = response.geturl()
                if final != url and not (
                        url.startswith('https://raw.githubusercontent.com/')
                        and final.startswith('https://raw.githubusercontent.com/')):
                    raise ValueError('Unexpected response redirect')
                content = response.read(limit + 1)
            if len(content) > limit:
                raise ValueError('Response exceeds declared byte limit')
            return content
        except (OSError, TimeoutError, ValueError) as exc:
            last_error = exc
            if attempt == 2:
                break
            time.sleep(0.4 * (attempt + 1))
    raise last_error


def validate_scenarios(doc):
    """Accept a published FPL Data scenarios document or return None."""
    if not isinstance(doc, dict) or doc.get('schema') != SCENARIO_SCHEMA:
        return None
    if doc.get('status') == 'unavailable':
        return None
    rows = doc.get('scenarios')
    if not isinstance(rows, list) or not rows:
        return None
    weights = []
    for row in rows:
        if not isinstance(row, dict) or type(row.get('weight')) not in (int, float):
            return None
        weight = float(row['weight'])
        if weight < 0 or not (weight == weight):
            return None
        players = row.get('players')
        if not isinstance(players, dict) or not players:
            return None
        weights.append(weight)
    total = sum(weights)
    if abs(total - 1.0) > 1e-6:
        return None
    return doc

def load_scenarios(source_ref, fetch=_get):
    """Read scenarios.json from the same hub commit. Missing files fall back cleanly."""
    if not re.fullmatch(r'[0-9a-f]{40}', source_ref or ''):
        return None
    if fetch is _get and source_ref in _SCENARIOS_BY_SHA:
        return _SCENARIOS_BY_SHA[source_ref]
    url = 'https://raw.githubusercontent.com/' + REPOSITORY + '/' + source_ref + '/' + SCENARIOS
    try:
        doc = validate_scenarios(_json(fetch(url, MAX_SCENARIOS_BYTES), MAX_SCENARIOS_BYTES))
        if fetch is _get:
            if len(_SCENARIOS_BY_SHA) > 4:
                _SCENARIOS_BY_SHA.clear()
            _SCENARIOS_BY_SHA[source_ref] = doc
        return doc
    except (OSError, ValueError, TypeError, KeyError):
        return None

def published_player_rows(forecast):
    """Index published player-gameweek rows when the forecast document contains them."""
    try:
        doc = _json(_decompressed(forecast, MAX_FORECAST_JSON_BYTES), MAX_FORECAST_JSON_BYTES)
    except (OSError, ValueError, TypeError, KeyError):
        return {}
    rows = ((doc.get('tables') or {}).get('player_gameweek')) or []
    out = {}
    for row in rows:
        if type(row.get('player_id')) is int and type(row.get('gameweek')) is int:
            out[row['player_id'], row['gameweek']] = row
    return out

def _head_sha(fetch=_get):
    now_m = time.monotonic()
    if fetch is _get and _HEAD_SHA_CACHE['sha'] and (now_m - _HEAD_SHA_CACHE['checked_at']) < _FAST_TTL_SECONDS:
        return _HEAD_SHA_CACHE['sha']
    ref = _json(fetch('https://api.github.com/repos/' + REPOSITORY + '/git/ref/heads/main', MAX_GITHUB_JSON_BYTES), MAX_GITHUB_JSON_BYTES)
    sha = ref['object']['sha']
    if ref['ref'] != 'refs/heads/main' or ref['object']['type'] != 'commit' or not re.fullmatch(r'[0-9a-f]{40}', sha):
        raise ValueError('Invalid canonical Git ref')
    if fetch is _get:
        _HEAD_SHA_CACHE['sha'] = sha
        _HEAD_SHA_CACHE['checked_at'] = now_m
    return sha

def fetch_inputs_at(sha, fetch=_get, *, include_archive=True):
    """Fetch one immutable hub commit."""
    if not re.fullmatch(r'[0-9a-f]{40}', sha or ''):
        raise ValueError('Invalid canonical Git ref')
    if fetch is _get:
        cached = _INPUTS_BY_SHA.get(sha)
        if cached and (not include_archive or cached.get('archive') is not None or cached['forecast_receipt'].get('planning_history')):
            return cached
        for kind in ('candidate', 'team'):
            disk = load_last_good(kind)
            if disk and disk.get('source_ref') == sha:
                if not include_archive or disk.get('archive') is not None or disk['forecast_receipt'].get('planning_history'):
                    _INPUTS_BY_SHA.clear()
                    _INPUTS_BY_SHA[sha] = disk
                    return disk
    base = 'https://raw.githubusercontent.com/' + REPOSITORY + '/' + sha + '/'
    result = dict(source_ref=sha, forecast=fetch(base+FORECAST, MAX_FORECAST_COMPRESSED_BYTES),
                  forecast_receipt=_json(fetch(base+FORECAST_RECEIPT, MAX_RECEIPT_BYTES), MAX_RECEIPT_BYTES))
    if include_archive and not result['forecast_receipt'].get('planning_history'):
        result.update(archive=fetch(base+ARCHIVE, MAX_ARCHIVE_COMPRESSED_BYTES),
                      archive_receipt=_json(fetch(base+ARCHIVE_RECEIPT, MAX_RECEIPT_BYTES), MAX_RECEIPT_BYTES))
    if fetch is _get:
        _INPUTS_BY_SHA.clear()
        _INPUTS_BY_SHA[sha] = result
    return result


def fetch_inputs(fetch=_get, *, include_archive=True):
    """Resolve one hub commit; fetch player history only for player replay."""
    sha = _head_sha(fetch)
    return fetch_inputs_at(sha, fetch, include_archive=include_archive)


def recent_main_commits(fetch=_get, *, limit=FALLBACK_COMMIT_LIMIT):
    """Return a bounded list of recent MY-FPL-DATA main commit SHAs."""
    count = FALLBACK_COMMIT_LIMIT if limit is None else int(limit)
    count = min(max(count, 1), FALLBACK_COMMIT_LIMIT)
    url = ('https://api.github.com/repos/' + REPOSITORY +
           '/commits?sha=main&per_page=' + str(count))
    rows = _json(fetch(url, MAX_GITHUB_COMMITS_BYTES), MAX_GITHUB_COMMITS_BYTES)
    if not isinstance(rows, list):
        raise ValueError('Invalid canonical commit list')
    found = []
    for row in rows[:count]:
        sha = row.get('sha') if isinstance(row, dict) else None
        if re.fullmatch(r'[0-9a-f]{40}', sha or '') and sha not in found:
            found.append(sha)
    return found


def iter_prior_main_inputs(fetch=_get, *, include_archive=True, skip=()):
    """Yield immutable inputs from recent main commits, skipping already tried SHAs."""
    skipped = {sha for sha in skip if sha}
    try:
        candidates = recent_main_commits(fetch)
    except (OSError, ValueError, TypeError, KeyError):
        return
    for sha in candidates:
        if sha in skipped:
            continue
        try:
            yield fetch_inputs_at(sha, fetch, include_archive=include_archive)
        except (OSError, ValueError, TypeError, KeyError, EditionUnavailable):
            continue


def _cache_root(kind):
    path = CACHE_DIR / kind
    path.mkdir(parents=True, exist_ok=True)
    return path


def persist_last_good(kind, inputs):
    """Keep the last verified edition bytes so a later refresh cannot block solves."""
    try:
        root = _cache_root(kind)
        (root / 'source_ref').write_text(inputs['source_ref'], encoding='utf-8')
        (root / 'forecast.gz').write_bytes(inputs['forecast'])
        (root / 'forecast_receipt.json').write_text(json.dumps(inputs['forecast_receipt']), encoding='utf-8')
        if inputs.get('archive') is not None:
            (root / 'archive.gz').write_bytes(inputs['archive'])
            (root / 'archive_receipt.json').write_text(json.dumps(inputs['archive_receipt']), encoding='utf-8')
    except OSError:
        return


def load_last_good(kind):
    try:
        root = CACHE_DIR / kind
        sha = (root / 'source_ref').read_text(encoding='utf-8').strip()
        result = dict(source_ref=sha, forecast=(root / 'forecast.gz').read_bytes(),
                      forecast_receipt=json.loads((root / 'forecast_receipt.json').read_text(encoding='utf-8')))
        archive = root / 'archive.gz'
        receipt = root / 'archive_receipt.json'
        if archive.is_file() and receipt.is_file():
            result.update(archive=archive.read_bytes(),
                          archive_receipt=json.loads(receipt.read_text(encoding='utf-8')))
        return result
    except (OSError, ValueError, TypeError, KeyError):
        return None


def _verified_engine(source_ref):
    """Return the optional local engine when it matches the historical pin.

    Published MY-FPL-DATA tables are the website source of truth. A missing or
    drifted package must never block verified forecasts.
    """
    spec = find_spec('vortex_math')
    if spec is None or not spec.origin:
        raise EditionUnavailable('Pinned package missing', code='ENGINE_INVALID', source_ref=source_ref)
    root = Path(spec.origin).parent
    if {str(p.relative_to(root)) for p in root.rglob('*.py')} != set(_ENGINE_FILES):
        raise EditionUnavailable('Unexpected package inventory', code='ENGINE_INVALID', source_ref=source_ref)
    for rel, digest in _ENGINE_FILES.items():
        if _digest((root/rel).read_bytes()) != digest:
            raise EditionUnavailable('Package digest mismatch', code='ENGINE_INVALID', source_ref=source_ref)
    from vortex_math import metrics
    if not re.fullmatch(r'[0-9a-f]{40}', source_ref) or metrics.VERSION != '6.0.0':
        raise EditionUnavailable('Unexpected source or engine identity', code='ENGINE_INVALID', source_ref=source_ref)
    return metrics


def _optional_engine(source_ref):
    try:
        return _verified_engine(source_ref)
    except (EditionUnavailable, ImportError, ModuleNotFoundError, OSError, ValueError):
        return None


def _manual_minutes(value):
    if value is None:
        return None
    if type(value) not in (int, float) or not _finite(value) or not 0 <= value <= 90:
        raise ValueError('Manual expected minutes must be finite and between 0 and 90 per fixture')
    return int(round(value))


def _published_team_side(record, side):
    home = side == 'home'
    opponent = 'away' if home else 'home'
    return {
        'team_id': record[side + '_team_id'],
        'home': home,
        'gameweek': record['gameweek'],
        'fixture_id': record['fixture_id'],
        'projected_goals': record['model_lambda_' + side],
        'attack_fdr': record['attack_fdr_' + side],
        'defence_fdr': record['defence_fdr_' + side],
        'overall_fdr': record['overall_fdr_' + side],
        'clean_sheet_probability': record[side + '_clean_sheet_probability'],
        'odds': {
            'home_win_probability': record['home_win_probability'],
            'draw_probability': record['draw_probability'],
            'away_win_probability': record['away_win_probability'],
            side + '_win_probability': record[side + '_win_probability'],
            opponent + '_win_probability': record[opponent + '_win_probability'],
        },
    }


_FIXTURE_KEEP_KEYS = (
    'fixture_id', 'player_id', 'team_id', 'gameweek', 'opponent_team_id',
    'home', 'venue', 'start_probability', 'goals_conceded_deduction',
    'penalty_save_points', 'congestion_factor', 'congestion_flags',
    'rest_days', 'set_piece_role', 'calculation_status', 'decision_ready',
    'model_version', 'xpts_reconciled', 'forecast_timestamp',
    'minutes_bins', 'p_min_0', 'p_min_1_59', 'p_min_60_89', 'p_min_90',
)

_GAMEWEEK_KEEP_KEYS = (
    'player_id', 'team_id', 'gameweek', 'minutes_bins', 'p_min_0', 'p_min_1_59',
    'p_min_60_89', 'p_min_90', 'congestion_factor', 'rest_days', 'congestion_flags',
    'set_piece_role', 'price_change_signal',
)


def _map_player_fixture(row):
    appear = row.get('appearance_probability', row.get('p_appear'))
    sixty = row.get('sixty_probability', row.get('sixty_minute_probability', row.get('p_60+')))
    mapped = {k: row[k] for k in _FIXTURE_KEEP_KEYS if k in row}
    mapped.update(
        xpts=row.get('xpts', row.get('fixture_expected_points', row.get('analytical_xpts'))),
        xmins=row.get('xmins', row.get('expected_minutes')),
        expected_goals=row.get('expected_goals'),
        expected_assists=row.get('expected_assists'),
        appearance_probability=appear,
        p_appear=appear,
        sixty_probability=sixty if not (_finite(appear) and _finite(sixty) and sixty > appear) else appear,
        sixty_minute_probability=sixty if not (_finite(appear) and _finite(sixty) and sixty > appear) else appear,
        clean_sheet_probability=row.get(
            'clean_sheet_probability',
            row.get('player_clean_sheet_probability', row.get('team_clean_sheet_probability'))),
        appearance_points=row.get('appearance_points', 0.0),
        goal_points=row.get('goal_points', 0.0),
        assist_points=row.get('assist_points', 0.0),
        clean_sheet_points=row.get('clean_sheet_points', 0.0),
        save_points=row.get('save_points', row.get('gk_save_points', 0.0)),
        bonus_points=row.get('bonus_points', 0.0),
        defcon_points=row.get('defcon_points', 0.0),
        discipline_points=row.get('discipline_points', row.get('negative_event_deductions', 0.0)),
        adjustments_in_xpts=bool(row.get('adjustments_in_xpts', row.get('xpts_reconciled', True))),
        minutes_confidence=row.get('minutes_confidence', 'published'),
    )
    bins = _read_bins(mapped)
    if bins:
        _write_bins(mapped, bins)
    return mapped


def _map_player_gameweek(row, fixtures):
    mapped = {k: row[k] for k in _GAMEWEEK_KEEP_KEYS if k in row}
    mapped.update(
        xpts=row.get('xpts', row.get('gameweek_expected_points', row.get('analytical_xpts'))),
        xmins=row.get('xmins', row.get('expected_minutes')),
        expected_goals=row.get('expected_goals'),
        expected_assists=row.get('expected_assists'),
        coverage=row.get('coverage') or ('complete' if fixtures else 'blank'),
        fixtures=fixtures,
        appearance_probability=row.get('appearance_probability', row.get('appearance_any_probability', row.get('p_appear'))),
        sixty_probability=row.get('sixty_probability', row.get('sixty_any_probability', row.get('sixty_minute_probability'))),
    )
    bins = _read_bins(mapped)
    if bins:
        _write_bins(mapped, bins)
    return mapped


class PublishedBank:
    """Serve verified MY-FPL-DATA tables without replaying a pinned engine."""

    def __init__(self, doc, metadata):
        tables = doc.get('tables') or {}
        self.metadata = dict(metadata)
        self._players = {}
        self._gameweeks = {}
        self._fixtures = defaultdict(list)
        self._teams = defaultdict(list)
        self._ids = set()
        for row in tables.get('player_gameweek') or []:
            pid, gw = row.get('player_id'), row.get('gameweek')
            if type(pid) is int and type(gw) is int:
                self._gameweeks[pid, gw] = row
                self._ids.add(pid)
                if type(row.get('team_id')) is int:
                    self._players[pid] = {'id': pid, 'team': row['team_id']}
        for row in tables.get('player_fixture') or []:
            pid, gw = row.get('player_id'), row.get('gameweek')
            if type(pid) is int and type(gw) is int:
                self._fixtures[pid, gw].append(row)
                self._ids.add(pid)
                if pid not in self._players and type(row.get('team_id')) is int:
                    self._players[pid] = {'id': pid, 'team': row['team_id']}
        for record in tables.get('team_fixture') or []:
            if type(record.get('gameweek')) is not int:
                continue
            for side in ('home', 'away'):
                mapped = _published_team_side(record, side)
                self._teams[mapped['team_id'], mapped['gameweek']].append(mapped)
        self.player_ids = tuple(sorted(self._ids))

    def team(self, team_id, gameweek):
        start = self.metadata['gameweek']
        if not start <= gameweek <= 38:
            raise KeyError((team_id, gameweek))
        return tuple(self._teams.get((team_id, gameweek), ()))

    def player(self, player_id, gameweek, *, minutes_override=None):
        minutes_override = _manual_minutes(minutes_override)
        if player_id not in self._players and player_id not in self._ids:
            raise KeyError(player_id)
        start = self.metadata['gameweek']
        if not start <= gameweek <= 38:
            raise ValueError('Gameweek outside candidate edition')
        team_id = (self._players.get(player_id) or {}).get('team')
        fixtures = [_map_player_fixture(row) for row in self._fixtures.get((player_id, gameweek), ())]
        source = self._gameweeks.get((player_id, gameweek))
        if source is None and not fixtures:
            row = dict(player_id=player_id, team_id=team_id, gameweek=gameweek, coverage='blank',
                       xpts=0, xmins=0, expected_goals=0.0, expected_assists=0.0, fixtures=[])
        elif source is None:
            row = dict(player_id=player_id, team_id=team_id, gameweek=gameweek,
                       coverage='complete' if fixtures else 'blank',
                       xpts=sum(float(f['xpts']) for f in fixtures if _finite(f.get('xpts'))),
                       xmins=sum(float(f['xmins']) for f in fixtures if _finite(f.get('xmins'))),
                       expected_goals=sum(float(f['expected_goals']) for f in fixtures if _finite(f.get('expected_goals'))),
                       expected_assists=sum(float(f['expected_assists']) for f in fixtures if _finite(f.get('expected_assists'))),
                       fixtures=fixtures)
        else:
            row = _map_player_gameweek(source, fixtures)
            row.setdefault('player_id', player_id)
            row.setdefault('team_id', team_id)
            row.setdefault('gameweek', gameweek)
        if minutes_override is None:
            return row
        return _apply_minutes_override(row, minutes_override)


def _apply_minutes_override(row, minutes_override):
    updated = deepcopy(row)
    fixtures = updated.get('fixtures') or []
    if minutes_override == 0:
        _zero_minutes_row(updated)
        updated['scenario'] = 'manual_minutes'
        updated['scenario_minutes_per_fixture'] = 0
        return updated
    published = updated.get('xmins')
    if not fixtures:
        # A blank gameweek remains blank regardless of per-fixture overrides.
        updated['scenario'] = 'manual_minutes'
        updated['scenario_minutes_per_fixture'] = minutes_override
        return updated
    # Manual minutes are fixed per fixture. Scale the published rates once.
    bins = {'0': 0.0, '1-59': float(minutes_override < 60),
            '60-89': float(60 <= minutes_override < 90), '90': float(minutes_override == 90)}
    _write_bins(updated, bins)
    for fixture in fixtures:
        _write_bins(fixture, bins)
        current = fixture.get('xmins')
        if _finite(current) and current > 0:
            factor = minutes_override / float(current)
            fixture['xmins'] = float(minutes_override)
            for key in ('xpts', 'expected_goals', 'expected_assists',
                        'appearance_points', 'goal_points', 'assist_points', 'clean_sheet_points',
                        'save_points', 'bonus_points', 'defcon_points', 'discipline_points'):
                _scale_metric(fixture, key, factor)
        else:
            fixture['xmins'] = float(minutes_override)
    if fixtures and all(_finite(f.get('xpts')) and _finite(f.get('xmins')) for f in fixtures):
        updated['xpts'] = sum(float(f['xpts']) for f in fixtures)
        updated['xmins'] = sum(float(f['xmins']) for f in fixtures)
        updated['expected_goals'] = sum(float(f.get('expected_goals') or 0.0) for f in fixtures)
        updated['expected_assists'] = sum(float(f.get('expected_assists') or 0.0) for f in fixtures)
    elif _finite(published) and published > 0:
        factor = (minutes_override * max(1, len(fixtures))) / float(published)
        for key in ('xpts', 'xmins', 'expected_goals', 'expected_assists'):
            _scale_metric(updated, key, factor)
    updated['scenario'] = 'manual_minutes'
    updated['scenario_minutes_per_fixture'] = minutes_override
    updated['fixtures'] = fixtures
    return updated


def _published_metadata(doc, receipt, planning):
    history = list((doc.get('metadata') or {}).get('settled_history_gameweeks') or [])
    through = history[-1] if history else max(0, planning - 1)
    return dict(version='published-tables', season=receipt['season'], gameweek=planning,
                forecast_sha256=receipt['forecast_sha256'],
                settled_history_gameweeks=tuple(history),
                history_through_gameweek=through,
                engine_commit=receipt.get('engine_commit'))


def _validate_planning_history(doc, receipt):
    replay = doc['planning_history']
    # Legacy V3 tables have an identity snapshot only, with no results to replay.
    if (receipt['selected_math'].get('player_forecast') == 'VORTEX-V3'
            and 'live' not in replay and 'schema_version' not in replay
            and replay['source_snapshot_at'] == receipt['calculated_at']):
        return
    history = tuple(doc['metadata']['settled_history_gameweeks'])
    events = {e['id']: e for e in replay['bootstrap']['events']}
    issued = receipt['start_gameweek']
    captured = instant(receipt['calculated_at'])
    if (replay['schema_version'] != 1 or replay['next_gameweek'] != issued
            or replay['source_snapshot_at'] != receipt['calculated_at']
            or instant(events[issued]['deadline_time']) != instant(receipt['target_deadline'])
            or captured >= instant(receipt['target_deadline'])
            or not history or history[-1] >= issued or history != tuple(range(1, history[-1] + 1))
            or set(replay['live']) != {str(w) for w in history}
            or any(events[w].get('data_checked') is not True for w in history)):
        raise ValueError('Forecast history mismatch')
    for f in replay['fixtures']:
        if f['event'] in history and (
                not (f['finished'] or f.get('started') and f.get('finished_provisional'))
                or any(type(f[k]) is not int or f[k] < 0 for k in ('team_h_score', 'team_a_score'))
                or instant(f['kickoff_time']) >= captured):
            raise ValueError('Unverified historical fixture')


def _open_published_bank(doc, receipt, planning):
    if receipt.get('planning_history') is True:
        _validate_planning_history(doc, receipt)
    tables = doc.get('tables') or {}
    if not tables.get('player_gameweek') or not tables.get('team_fixture'):
        raise EditionUnavailable('Published forecast tables missing', code='INPUT_UNAVAILABLE')
    return PublishedBank(doc, _published_metadata(doc, receipt, planning))


@dataclass(frozen=True)
class TeamEdition:
    source_ref: str
    calculated_at: str
    gameweek: int
    rows: dict
    stale: bool = False
    stale_diagnostic: dict | None = None

    def team_rows(self, team_id, gameweek):
        return self.rows.get((team_id, gameweek), ())


def _edition_covers(doc, gameweek):
    tables = doc.get('tables') or {}
    weeks = {row.get('gameweek') for row in (tables.get('player_gameweek') or []) if type(row.get('gameweek')) is int}
    weeks.update(row.get('gameweek') for row in (tables.get('team_fixture') or []) if type(row.get('gameweek')) is int)
    return gameweek in weeks or (not weeks and 1 <= gameweek <= 38)


def provider_history_pending(receipt):
    """Verify the producer's optional single-gameweek training deferral."""
    pending = receipt.get('provider_history_pending')
    if pending is None:
        return None
    start = receipt.get('start_gameweek')
    if (not isinstance(pending, dict) or type(start) is not int or start < 3
            or pending.get('policy') != 'defer_single_latest_gameweek'
            or type(pending.get('gameweek')) is not int or pending['gameweek'] != start - 1
            or not isinstance(pending.get('match_id'), str) or not pending['match_id']
            or not isinstance(pending.get('missing'), list) or not pending['missing']
            or not all(k in ('player_match','shots') for k in pending['missing'])):
        raise ValueError('Invalid provider history deferral')
    return pending


def _forecast_document(forecast, receipt, source_ref, bootstrap, clock):
    raw = _decompressed(forecast, MAX_FORECAST_JSON_BYTES)
    if receipt['schema_version'] != 1 or receipt['scope'] != 'verified_live_draft_no_consumer_activation' or _digest(raw) != receipt['forecast_sha256']:
        raise EditionUnavailable('Invalid forecast receipt', code='RECEIPT_INVALID', source_ref=source_ref)
    doc = _json(raw, MAX_FORECAST_JSON_BYTES)
    meta = doc['metadata']
    keys = ('season', 'start_gameweek', 'through_gameweek', 'calculated_at', 'target_deadline', 'provider_commit', 'selected_math')
    if (meta['scope'] != 'fresh_draft_forecast_no_model_promotion' or any(meta[k] != receipt[k] for k in keys)
            or meta['official_source_sha256'] != receipt['source_sha256']
            or not re.fullmatch(r'[0-9a-f]{40}', receipt['provider_commit'])
            or not re.fullmatch(r'[0-9a-f]{40}', receipt['engine_commit'])
            or receipt['rows'] != {k: len(v) for k, v in doc['tables'].items()}):
        raise EditionUnavailable('Forecast metadata disagrees', code='RECEIPT_INVALID', source_ref=source_ref)
    try:
        pending = provider_history_pending(receipt)
    except ValueError as exc:
        raise EditionUnavailable('Invalid provider history receipt', code='RECEIPT_INVALID', source_ref=source_ref) from exc
    if (meta.get('provider_history_pending') != pending or (pending is not None and
            (meta.get('settled_history_gameweeks') != list(range(1, pending['gameweek']))
             or meta.get('excluded_history_gameweeks') != [pending['gameweek']]))):
        raise EditionUnavailable('Provider history provenance disagrees', code='RECEIPT_INVALID', source_ref=source_ref)
    start = receipt['start_gameweek']
    events = {e['id']: e for e in bootstrap['events']}
    year = int(events[1]['deadline_time'][:4])
    deadline, checked = instant(receipt['target_deadline']), instant(receipt['calculated_at'])
    active = deadline_gameweek(events.values(), now=clock) or start
    replay = receipt.get('planning_history') is True
    rolling = replay and active == start + 1 and deadline <= clock
    delayed = type(start) is int and type(active) is int and start < active <= 38 and _edition_covers(doc, active)
    if (type(start) is not int or not 1 <= start <= 38 or receipt['through_gameweek'] != 38
            or receipt['season'] != f'{year}-{(year+1)%100:02d}'
            or start not in events or not checked <= clock):
        raise EditionUnavailable('Wrong team forecast window', code='STALE_EDITION', source_ref=source_ref)
    if instant(events[start]['deadline_time']) != deadline and not delayed:
        raise EditionUnavailable('Wrong team forecast window', code='STALE_EDITION', source_ref=source_ref)
    if active != start and not rolling and not delayed:
        raise EditionUnavailable('Wrong team forecast window', code='STALE_EDITION', source_ref=source_ref)
    age_hours = _age_hours(checked, clock)
    stale = clock >= checked + MAX_FORECAST_AGE or delayed or deadline <= clock
    if ('planning_history' in doc) != replay:
        raise EditionUnavailable('Planning history receipt disagrees', code='RECEIPT_INVALID', source_ref=source_ref)
    planning = active if (rolling or delayed) else start
    return doc, start, planning, stale, age_hours


def deadline_gameweek(events, *, now=None):
    clock = now or datetime.now(timezone.utc)
    future = [(instant(e['deadline_time']), e['id']) for e in events
              if e.get('deadline_time') and instant(e['deadline_time']) > clock]
    return min(future)[1] if future else None


def open_team_edition(*, forecast, forecast_receipt, source_ref, bootstrap, fixtures, now=None):
    """Open verified published team-fixture rows against official future fixtures."""
    try:
        receipt = forecast_receipt
        clock = now or datetime.now(timezone.utc)
        doc, start, planning, stale, age_hours = _forecast_document(forecast, receipt, source_ref, bootstrap, clock)
        clubs = _identity(bootstrap['teams'], ('code',))
        if receipt.get('planning_history') is True:
            replay=doc['planning_history']
            if replay.get('source_snapshot_at')!=receipt['calculated_at']:
                raise EditionUnavailable('Team snapshot timestamp differs',code='RECEIPT_INVALID',source_ref=source_ref)
            if clubs!=_identity(replay['bootstrap']['teams'], ('code',)):
                raise EditionUnavailable('Official club identities changed',code='ROSTER_CHANGED',source_ref=source_ref)
        scheduled = [f for f in fixtures if f.get('event') is not None and f['event'] >= planning and f.get('kickoff_time')]
        official = {f['id']: f for f in scheduled}
        forecasts = [r for r in doc['tables']['team_fixture'] if r['gameweek'] >= planning]
        if len(official) != len(scheduled) or len(forecasts) != len(official) or {r['fixture_id'] for r in forecasts} != set(official):
            raise EditionUnavailable('Team forecast schedule has changed', code='FIXTURE_CHANGED', source_ref=source_ref)
        rows = defaultdict(list)
        for record in forecasts:
            f = official[record['fixture_id']]
            home, away = f['team_h'], f['team_a']
            if (f.get('started') or f.get('finished') or home == away or home not in clubs or away not in clubs
                    or (f['event'], home, away) != (record['gameweek'], record['home_team_id'], record['away_team_id'])
                    or instant(f['kickoff_time']) != instant(record['kickoff_time'])):
                raise EditionUnavailable('Team forecast fixture identity changed', code='FIXTURE_CHANGED', source_ref=source_ref)
            for side, tid, opponent in (('home', home, away), ('away', away, home)):
                result = _published_team_side(record, side)
                result.update(opponent_id=opponent, source=SOURCE_NAME, source_ref=source_ref)
                rows[tid, f['event']].append(result)
        edition = TeamEdition(source_ref, receipt['calculated_at'], planning, rows)
        object.__setattr__(edition, 'stale', stale)
        object.__setattr__(edition, 'stale_diagnostic', stale_diagnostic(source_ref, age_hours=age_hours) if stale else None)
        return edition
    except EditionUnavailable:
        raise
    except (OSError, KeyError, ValueError, TypeError, OverflowError, ImportError) as exc:
        raise EditionUnavailable('Invalid canonical team forecast input', code='RECEIPT_INVALID', source_ref=source_ref) from exc


def _retain_team(edition, *, reason):
    object.__setattr__(edition, 'stale', True)
    object.__setattr__(edition, 'stale_diagnostic', stale_diagnostic(
        edition.source_ref, reason=reason))
    return edition


def _team_sig(bootstrap, fixtures):
    clubs = tuple(sorted((t.get('id'), t.get('code')) for t in bootstrap.get('teams', ())))
    fxs = tuple(sorted((f.get('id'), f.get('event'), f.get('kickoff_time'),
                        f.get('team_h'), f.get('team_a'), bool(f.get('started')),
                        bool(f.get('finished'))) for f in fixtures))
    gameweek = deadline_gameweek(bootstrap.get('events', ()))
    return (clubs, fxs, gameweek)


def _boot_sig(bootstrap, fixtures):
    clubs, fxs, gameweek = _team_sig(bootstrap, fixtures)
    players = tuple(sorted((p.get('id'), p.get('code'), p.get('team'), p.get('element_type'),
                            p.get('status'), p.get('chance_of_playing_next_round'))
                           for p in bootstrap.get('elements', ())))
    return (clubs, players, fxs, gameweek)


def _fresh_cache_edition(edition, bootstrap):
    """Never extend a fresh label past the deadline or forecast age limit."""
    clock = datetime.now(timezone.utc)
    if edition.stale:
        return False
    try:
        active = deadline_gameweek(bootstrap.get('events', ()), now=clock)
        return ((active is None or active == edition.gameweek)
                and clock < instant(edition.calculated_at) + MAX_FORECAST_AGE)
    except (KeyError, ValueError, TypeError, AttributeError):
        return False


def _team_edition_from_candidate(candidate):
    bank = getattr(candidate, 'bank', None)
    if isinstance(bank, PublishedBank):
        rows = defaultdict(list)
        for (tid, gw), items in bank._teams.items():
            for item in items:
                fx = candidate.fixtures.get(item['fixture_id'])
                if not fx:
                    continue
                home = bool(item['home'])
                opp = fx['team_a'] if home else fx['team_h']
                row = dict(item)
                row.update(opponent_id=opp, source=SOURCE_NAME, source_ref=candidate.source_ref)
                rows[tid, gw].append(row)
        edition = TeamEdition(candidate.source_ref, candidate.calculated_at, candidate.gameweek, rows)
        object.__setattr__(edition, 'stale', candidate.stale)
        object.__setattr__(edition, 'stale_diagnostic', candidate.stale_diagnostic)
        return edition
    return None


def _remember_edition_failure(errors, exc):
    """Retain only the first diagnostic, never the failed edition's frame graph."""
    # Each traceback can retain the complete decompressed forecast document.
    # The caller only raises errors[0]; all subsequent attempts need no object.
    code = exc.code if isinstance(exc, EditionUnavailable) else type(exc).__name__
    print("[VORTEX DATA] edition_attempt_failed " + code, flush=True)
    if not errors:
        exc.__traceback__ = None
        exc.__cause__ = None
        exc.__context__ = None
        errors.append(exc)


def current_team_edition(bootstrap, fixtures, *, now=None, fetch=_get):
    global LAST_GOOD_TEAM, LAST_GOOD_TEAM_INPUTS, _TEAM_MEM_CACHE
    with _TEAM_LOCK:
        if fetch is _get and now is None:
            tsig = _team_sig(bootstrap, fixtures)
            if _TEAM_MEM_CACHE is not None:
                c_sha, c_sig, c_at, c_ed = _TEAM_MEM_CACHE
                if (c_sig == tsig and (time.monotonic() - c_at) < _FAST_TTL_SECONDS
                        and (c_ed.stale or _fresh_cache_edition(c_ed, bootstrap))):
                    return c_ed
            if _CANDIDATE_MEM_CACHE is not None:
                cand_sha, cand_sig, cand_at, cand_ed = _CANDIDATE_MEM_CACHE
                if (cand_sig is not None and (cand_sig[0], cand_sig[2], cand_sig[3]) == tsig
                        and (time.monotonic() - cand_at) < _FAST_TTL_SECONDS
                        and _fresh_cache_edition(cand_ed, bootstrap)):
                    derived = _team_edition_from_candidate(cand_ed)
                    if derived is not None:
                        _TEAM_MEM_CACHE = (cand_sha, tsig, time.monotonic(), derived)
                        LAST_GOOD_TEAM = derived
                        return derived
        errors = []
        attempted = []
        try:
            data = fetch_inputs(fetch, include_archive=False)
            attempted.append(data.get('source_ref'))
            if fetch is _get and now is None and _TEAM_MEM_CACHE is not None:
                c_sha, c_sig, _, c_ed = _TEAM_MEM_CACHE
                if (c_sha == data.get('source_ref') and c_sig == _team_sig(bootstrap, fixtures)
                        and _fresh_cache_edition(c_ed, bootstrap)):
                    _TEAM_MEM_CACHE = (c_sha, c_sig, time.monotonic(), c_ed)
                    return c_ed
            edition = open_team_edition(**data, bootstrap=bootstrap, fixtures=fixtures, now=now)
            LAST_GOOD_TEAM = edition
            LAST_GOOD_TEAM_INPUTS = data
            persist_last_good('team', data)
            if fetch is _get and now is None:
                _TEAM_MEM_CACHE = (data.get('source_ref'), _team_sig(bootstrap, fixtures), time.monotonic(), edition)
            return edition
        except (OSError, KeyError, ValueError, TypeError, OverflowError, ImportError, EditionUnavailable) as exc:
            _remember_edition_failure(errors, exc)
        cached = LAST_GOOD_TEAM_INPUTS or load_last_good('team')
        if cached is not None:
            try:
                edition = open_team_edition(**cached, bootstrap=bootstrap, fixtures=fixtures, now=now)
                LAST_GOOD_TEAM = edition
                LAST_GOOD_TEAM_INPUTS = cached
                retained = _retain_team(edition, reason='A refresh failed. The last verified FPL Data team edition is retained with an explicit stale diagnostic.')
                if fetch is _get and now is None:
                    _TEAM_MEM_CACHE = (cached.get('source_ref'), _team_sig(bootstrap, fixtures), time.monotonic(), retained)
                return retained
            except (OSError, KeyError, ValueError, TypeError, OverflowError, ImportError, EditionUnavailable) as exc:
                _remember_edition_failure(errors, exc)
        if LAST_GOOD_TEAM is not None:
            return _retain_team(LAST_GOOD_TEAM, reason='A refresh failed. The last verified FPL Data team edition is retained with an explicit stale diagnostic.')
        for data in iter_prior_main_inputs(fetch, include_archive=False, skip=attempted):
            attempted.append(data.get('source_ref'))
            try:
                edition = open_team_edition(**data, bootstrap=bootstrap, fixtures=fixtures, now=now)
                LAST_GOOD_TEAM = edition
                LAST_GOOD_TEAM_INPUTS = data
                persist_last_good('team', data)
                retained = _retain_team(edition, reason='The latest FPL Data edition could not be loaded. A prior verified FPL Data team edition is retained with an explicit stale diagnostic.')
                if fetch is _get and now is None:
                    _TEAM_MEM_CACHE = (data.get('source_ref'), _team_sig(bootstrap, fixtures), time.monotonic(), retained)
                return retained
            except (OSError, KeyError, ValueError, TypeError, OverflowError, ImportError, EditionUnavailable) as exc:
                _remember_edition_failure(errors, exc)
        if not errors:
            raise EditionUnavailable('Canonical team forecast unavailable')
        exc = errors[0]
        if isinstance(exc, EditionUnavailable):
            raise exc
        raise EditionUnavailable('Canonical team forecast unavailable') from exc


def _identity(rows, fields):
    result = {p['id']: tuple(p[k] for k in fields) for p in rows}
    if len(result) != len(rows):
        raise ValueError('Duplicate entity identity')
    return result


def _fixture_ids(rows, gw):
    return _identity([f for f in rows if f['event'] is None or f['event'] >= gw],
                     ('event','team_h','team_a','kickoff_time','finished','started'))


def _plain(value):
    if hasattr(value, 'items'):
        return {k:_plain(v) for k,v in value.items()}
    if isinstance(value, (list,tuple)):
        return [_plain(v) for v in value]
    return value


def _finite(value):
    return type(value) in (int, float) and value == value and abs(value) != float('inf')


def _chance_of_playing(player):
    value = None if player is None else player.get('chance_of_playing_next_round', player.get('chance'))
    if value is None or value == '':
        return None
    try:
        chance = float(value)
    except (TypeError, ValueError):
        return None
    return chance if chance == chance else None


def live_ruled_out(player):
    status = str((player or {}).get('status') or 'a')
    chance = _chance_of_playing(player)
    return status in RULED_OUT_STATUS or chance == 0


def _read_bins(row):
    if not isinstance(row, dict):
        return None
    bins = row.get('minutes_bins') if isinstance(row.get('minutes_bins'), dict) else {}
    values = {
        '0': bins.get('0', bins.get(0, row.get('p_min_0'))),
        '1-59': bins.get('1-59', bins.get('1_59', row.get('p_min_1_59'))),
        '60-89': bins.get('60-89', bins.get('60_89', row.get('p_min_60_89'))),
        '90': bins.get('90', bins.get(90, row.get('p_min_90'))),
    }
    if any(not _finite(values[key]) for key in values):
        return None
    parsed = {key: min(1.0, max(0.0, float(values[key]))) for key in values}
    total = sum(parsed.values())
    if total <= 0:
        return None
    if abs(total - 1.0) > 1e-9:
        parsed = {key: val / total for key, val in parsed.items()}
    return parsed


def implied_availability(row):
    bins = _read_bins(row)
    if bins:
        return 1.0 - bins['0']
    fixtures = row.get('fixtures') or []
    miss, seen = 1.0, False
    for fixture in fixtures:
        prob = fixture.get('appearance_probability', fixture.get('p_appear'))
        if _finite(prob):
            miss *= 1.0 - min(1.0, max(0.0, float(prob)))
            seen = True
    if seen:
        return 1.0 - miss
    prob = row.get('appearance_probability', row.get('p_appear'))
    if _finite(prob):
        return min(1.0, max(0.0, float(prob)))
    xmins = row.get('xmins')
    if _finite(xmins) and xmins > 0:
        return 1.0 if xmins >= 89 else min(1.0, float(xmins) / 60.0)
    return 0.0


def _write_bins(row, bins):
    row['minutes_bins'] = dict(bins)
    row['p_min_0'] = bins['0']
    row['p_min_1_59'] = bins['1-59']
    row['p_min_60_89'] = bins['60-89']
    row['p_min_90'] = bins['90']
    row['appearance_probability'] = 1.0 - bins['0']
    row['p_appear'] = row['appearance_probability']
    row['sixty_probability'] = bins['60-89'] + bins['90']
    row['sixty_minute_probability'] = row['sixty_probability']


def _scale_metric(row, key, factor):
    if _finite(row.get(key)):
        row[key] = float(row[key]) * factor


def _zero_minutes_row(row):
    for key in ('xpts', 'xmins', 'expected_goals', 'expected_assists',
                'appearance_points', 'goal_points', 'assist_points', 'clean_sheet_points',
                'save_points', 'bonus_points', 'defcon_points', 'discipline_points'):
        if key in row or key in ('xpts', 'xmins', 'expected_goals', 'expected_assists'):
            row[key] = 0 if key in ('xpts', 'xmins') else 0.0
    _write_bins(row, {'0': 1.0, '1-59': 0.0, '60-89': 0.0, '90': 0.0})
    if row.get('coverage') not in ('pending', 'blank'):
        row['coverage'] = 'complete'
    for fixture in row.get('fixtures') or []:
        _zero_minutes_row(fixture)
    scenarios = row.get('scenarios')
    if isinstance(scenarios, list):
        row['scenarios'] = [dict(item, minutes=0, points=0.0) for item in scenarios]


def _scale_minutes_row(row, live_avail, snap_avail):
    factor = 0.0 if snap_avail <= 0 else live_avail / snap_avail
    for key in ('xpts', 'xmins', 'expected_goals', 'expected_assists',
                'appearance_probability', 'p_appear', 'sixty_probability', 'sixty_minute_probability',
                'appearance_points', 'goal_points', 'assist_points', 'clean_sheet_points',
                'save_points', 'bonus_points', 'defcon_points', 'discipline_points'):
        _scale_metric(row, key, factor)
    bins = _read_bins(row)
    if bins:
        play = 1.0 - bins['0']
        scaled = {'0': 1.0 - live_avail, '1-59': 0.0, '60-89': 0.0, '90': 0.0}
        if play > 0:
            share = live_avail / play
            scaled['1-59'] = bins['1-59'] * share
            scaled['60-89'] = bins['60-89'] * share
            scaled['90'] = bins['90'] * share
        total = sum(scaled.values())
        if abs(total - 1.0) > 1e-12:
            scaled = {key: val / total for key, val in scaled.items()}
        _write_bins(row, scaled)
    else:
        row['appearance_probability'] = live_avail
        row['p_appear'] = live_avail
        if _finite(row.get('sixty_probability')):
            row['sixty_probability'] = min(live_avail, float(row['sixty_probability']))
    for fixture in row.get('fixtures') or []:
        _scale_minutes_row(fixture, live_avail, implied_availability(fixture) or snap_avail)
    scenarios = row.get('scenarios')
    if isinstance(scenarios, list):
        row['scenarios'] = [dict(item,
                                 minutes=0 if not _finite(item.get('minutes')) else float(item['minutes']) * factor,
                                 points=0.0 if not _finite(item.get('points')) else float(item['points']) * factor)
                            for item in scenarios]


def overlay_availability_factor(row, avail_factor, *, reason=None):
    """Apply an explicit [0.0, 1.0] availability factor to a verified minutes/xPts row."""
    if not isinstance(row, dict) or row.get('coverage') in ('pending', 'blank') or avail_factor is None:
        return row
    try:
        factor = float(avail_factor)
    except (TypeError, ValueError):
        return row
    if not math.isfinite(factor):
        return row
    factor = max(0.0, min(1.0, factor))
    if factor >= 0.9999:
        return row
    updated = deepcopy(row)
    if factor <= 0.0:
        _zero_minutes_row(updated)
        updated['live_availability_overlay'] = reason or 'ruled_out'
        return updated
    snap_avail = implied_availability(updated)
    if factor + 1e-12 < snap_avail:
        _scale_minutes_row(updated, factor, snap_avail)
        fixtures = updated.get('fixtures') or []
        if fixtures and all(_finite(f.get('xpts')) and _finite(f.get('xmins')) for f in fixtures):
            updated['xpts'] = sum(float(f['xpts']) for f in fixtures)
            updated['xmins'] = sum(float(f['xmins']) for f in fixtures)
            updated['expected_goals'] = sum(float(f.get('expected_goals') or 0.0) for f in fixtures)
            updated['expected_assists'] = sum(float(f.get('expected_assists') or 0.0) for f in fixtures)
        updated['live_availability_overlay'] = reason or 'scaled'
    return updated


def overlay_live_availability(row, player):
    """Apply live official availability to a verified FPL Data minutes/xPts row."""
    if not isinstance(row, dict) or row.get('coverage') == 'pending' or player is None:
        return row
    updated = deepcopy(row)
    if live_ruled_out(player):
        _zero_minutes_row(updated)
        updated['live_availability_overlay'] = 'ruled_out'
        return updated
    chance = _chance_of_playing(player)
    if chance in (25.0, 50.0, 75.0):
        live_avail = chance / 100.0
        snap_avail = implied_availability(updated)
        if live_avail + 1e-12 < snap_avail:
            _scale_minutes_row(updated, live_avail, snap_avail)
            fixtures = updated.get('fixtures') or []
            if fixtures and all(_finite(f.get('xpts')) and _finite(f.get('xmins')) for f in fixtures):
                updated['xpts'] = sum(float(f['xpts']) for f in fixtures)
                updated['xmins'] = sum(float(f['xmins']) for f in fixtures)
            updated['live_availability_overlay'] = 'scaled'
    return updated


_MONTH_MAP = {
    'jan': 1, 'january': 1, 'feb': 2, 'february': 2, 'mar': 3, 'march': 3,
    'apr': 4, 'april': 4, 'may': 5, 'jun': 6, 'june': 6,
    'jul': 7, 'july': 7, 'aug': 8, 'august': 8, 'sep': 9, 'sept': 9, 'september': 9,
    'oct': 10, 'october': 10, 'nov': 11, 'november': 11, 'dec': 12, 'december': 12,
}
_UNKNOWN_INJURY_CURVE = (0.0, 0.15, 0.35, 0.55, 0.75, 0.90)


def _safe_parse_dt(raw):
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw if raw.tzinfo else raw.replace(tzinfo=timezone.utc)
    try:
        dt = datetime.fromisoformat(str(raw).strip().replace('Z', '+00:00'))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return None


def _infer_year_date(day, month, year_opt, ref_date):
    if year_opt is not None:
        year = int(year_opt)
        if year < 100:
            year += 2000
    else:
        year = ref_date.year
        if month < ref_date.month - 2:
            year += 1
        elif month > ref_date.month + 9:
            year -= 1
    try:
        return date(year, int(month), int(day))
    except ValueError:
        return None


def parse_availability_news(player, *, now=None):
    """Parse structured return dates, suspension counts, and durations from official FPL news."""
    status = str((player or {}).get('status') or 'a').strip().lower()
    news = str((player or {}).get('news') or '').strip()
    news_l = news.lower()
    chance = _chance_of_playing(player)
    ref_dt = _safe_parse_dt((player or {}).get('news_added')) or _safe_parse_dt(now) or datetime.now(timezone.utc)
    ref_date = ref_dt.date()

    is_suspension = (
        status in ('s', 'n')
        or any(tok in news_l for tok in ('suspend', 'match ban', '-match', 'red card', 'yellow card', 'ineligible', 'parent club'))
    )
    season_out = any(tok in news_l for tok in (
        'out for the season', 'rest of the season', 'remainder of the season',
        'season-ending', 'season ending', 'left the club', 'loaned out', 'no longer with',
    ))

    return_date = None
    m_named = re.search(
        r'\b(?:expected\s+back|back|until|return(?:ing)?(?:\s+on)?)\s+(\d{1,2})(?:st|nd|rd|th)?\s+([a-z]{3,9})(?:\s+(\d{2,4}))?\b',
        news_l,
    )
    if m_named and m_named.group(2) in _MONTH_MAP:
        return_date = _infer_year_date(int(m_named.group(1)), _MONTH_MAP[m_named.group(2)], m_named.group(3), ref_date)
    if return_date is None:
        m_num = re.search(
            r'\b(?:expected\s+back|back|until|return(?:ing)?(?:\s+on)?)\s+(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b',
            news_l,
        )
        if m_num:
            return_date = _infer_year_date(int(m_num.group(1)), int(m_num.group(2)), m_num.group(3), ref_date)

    ban_matches = None
    m_ban = re.search(
        r'\b(?:suspended?\s+for\s+|for\s+|serve[sd]?\s+(?:a\s+)?)?(\d+)\s*[-\s]?\s*(?:match|game)(?:es|s)?(?:\s+ban)?\b',
        news_l,
    )
    if not m_ban:
        m_ban = re.search(r'\b(\d+)\s*[-\s]?(?:match|game)\s+(?:ban|suspension)\b', news_l)
    if m_ban:
        ban_matches = max(1, min(20, int(m_ban.group(1))))
    elif 'one-match' in news_l or '1-match' in news_l:
        ban_matches = 1
    elif 'three-match' in news_l or '3-match' in news_l or 'violent conduct' in news_l or 'straight red' in news_l:
        ban_matches = 3

    out_days = None
    m_dur = re.search(r'\b(\d+(?:\.\d+)?)\s*(?:[-–to]+\s*(\d+(?:\.\d+)?)\s*)?(week|day|month)s?\b', news_l)
    if m_dur and ('out' in news_l or 'miss' in news_l or 'sidelined' in news_l or 'until' in news_l or 'approx' in news_l or 'back' in news_l):
        lo = float(m_dur.group(1))
        hi = float(m_dur.group(2)) if m_dur.group(2) else lo
        span = (lo + hi) * 0.5
        unit = m_dur.group(3)
        mult = 7.0 if unit == 'week' else (30.0 if unit == 'month' else 1.0)
        out_days = max(1.0, span * mult)

    news_chance = None
    m_pct = re.search(r'\b(\d{1,3})\s*%\s*(?:chance)?', news_l)
    if m_pct:
        pct = float(m_pct.group(1))
        if 0.0 <= pct <= 100.0:
            news_chance = pct

    unknown_signal = ('unknown return' in news_l or 'no return date' in news_l or 'to be assessed' in news_l)
    return {
        'status': status,
        'chance': chance,
        'news': news,
        'ref_date': ref_date,
        'is_suspension': is_suspension,
        'season_out': season_out,
        'return_date': return_date,
        'ban_matches': ban_matches,
        'out_days': out_days,
        'news_chance': news_chance,
        'unknown_signal': unknown_signal,
    }


def _doubtful_recovery_curve(q0, horizon):
    q0 = max(0.0, min(1.0, float(q0)))
    factors = [q0]
    for offset in range(1, horizon):
        if q0 >= 0.70:
            val = 0.90 if offset == 1 else 1.0
        elif q0 >= 0.40:
            val = 0.75 if offset == 1 else (0.90 if offset == 2 else 1.0)
        else:
            val = 0.50 if offset == 1 else (0.75 if offset == 2 else (0.90 if offset == 3 else 1.0))
        factors.append(val)
    return factors


def horizon_availability_schedule(player, start_gw, horizon, *, event_deadlines=None, now=None):
    """Build per-GW availability factors and explanation across GW+1..GW+horizon."""
    horizon = max(1, int(horizon))
    if player is None:
        return {
            'is_affected': False, 'status': 'a', 'chance': 100,
            'source': 'clean', 'return_gw': None, 'return_date': None, 'note': '',
            'weeks': [{'gw': start_gw + k, 'factor': None, 'source': 'clean', 'note': ''} for k in range(horizon)],
        }
    parsed = parse_availability_news(player, now=now)
    status = parsed['status']
    chance = parsed['chance']
    news = parsed['news']
    is_flagged = status != 'a' or (chance is not None and chance < 100.0)
    if not is_flagged:
        return {
            'is_affected': False, 'status': status, 'chance': chance if chance is not None else 100,
            'source': 'clean', 'return_gw': None, 'return_date': None, 'note': news,
            'weeks': [{'gw': start_gw + k, 'factor': None, 'source': 'clean', 'note': ''} for k in range(horizon)],
        }

    # Resolve reference deadline dates per GW for accurate return-date mapping.
    base_dt = _safe_parse_dt(now) or _safe_parse_dt((event_deadlines or {}).get(start_gw)) or datetime.combine(parsed['ref_date'], datetime.min.time(), tzinfo=timezone.utc)
    gw_dates = []
    for k in range(horizon):
        gw = start_gw + k
        dt = _safe_parse_dt((event_deadlines or {}).get(gw))
        if dt is None:
            dt = base_dt + timedelta(days=7 * k)
        gw_dates.append(dt.date())

    factors = [None] * horizon
    source = 'recovery_curve'
    return_gw = None
    return_date_iso = None
    eff_chance = chance if chance is not None else parsed['news_chance']
    is_susp_non_inj = (status == 's') or (status == 'n') or (parsed['is_suspension'] and status != 'i')

    if parsed['season_out']:
        factors = [0.0] * horizon
        source = 'season_out'
    elif parsed['return_date'] is not None:
        rdate = parsed['return_date']
        return_date_iso = rdate.isoformat()
        source = 'suspension' if is_susp_non_inj else 'return_date'
        ret_idx = next((idx for idx, gdate in enumerate(gw_dates) if gdate >= rdate), None)
        if ret_idx is not None:
            return_gw = start_gw + ret_idx
        for k in range(horizon):
            if ret_idx is None or k < ret_idx:
                if k == 0 and status == 'd' and eff_chance is not None and 0 < eff_chance < 100:
                    factors[k] = round(eff_chance / 100.0, 3)
                else:
                    factors[k] = 0.0
            else:
                if is_susp_non_inj:
                    factors[k] = None
                else:
                    dist = k - ret_idx
                    if ret_idx == 0:
                        q0 = (eff_chance / 100.0) if (eff_chance is not None and 0 < eff_chance < 100) else 0.75
                        factors[k] = _doubtful_recovery_curve(q0, horizon)[k]
                    elif ret_idx == 1:
                        factors[k] = 0.75 if dist == 0 else (0.92 if dist == 1 else None)
                    else:
                        factors[k] = 0.60 if dist == 0 else (0.85 if dist == 1 else None)
        if ret_idx == 0 and live_ruled_out(player):
            factors[0] = 0.0
    elif is_susp_non_inj and not parsed['season_out']:
        source = 'suspension'
        ban_n = parsed['ban_matches']
        if ban_n is None:
            ban_n = 1
        for k in range(horizon):
            factors[k] = 0.0 if k < ban_n else None
        if ban_n < horizon:
            return_gw = start_gw + ban_n
    elif parsed['out_days'] is not None:
        source = 'duration'
        rdate = parsed['ref_date'] + timedelta(days=int(round(parsed['out_days'])))
        return_date_iso = rdate.isoformat()
        ret_idx = next((idx for idx, gdate in enumerate(gw_dates) if gdate >= rdate), None)
        if ret_idx is None and event_deadlines is None:
            miss_gws = max(1, math.ceil(parsed['out_days'] / 7.0))
            ret_idx = miss_gws if miss_gws < horizon else None
        elif ret_idx == 0 and live_ruled_out(player):
            miss_gws = max(1, math.ceil(parsed['out_days'] / 7.0))
            ret_idx = miss_gws if miss_gws < horizon else None
        if ret_idx is not None:
            return_gw = start_gw + ret_idx
        for k in range(horizon):
            if ret_idx is None or k < ret_idx:
                if k == 0 and status == 'd' and eff_chance is not None and 0 < eff_chance < 100:
                    factors[k] = round(eff_chance / 100.0, 3)
                else:
                    factors[k] = 0.0
            else:
                dist = k - ret_idx
                factors[k] = 0.65 if dist == 0 else (0.88 if dist == 1 else None)
    elif status in ('i', 'u') or eff_chance == 0.0:
        source = 'recovery_curve'
        for k in range(horizon):
            val = _UNKNOWN_INJURY_CURVE[k] if k < len(_UNKNOWN_INJURY_CURVE) else 1.0
            factors[k] = None if val >= 0.999 else val
        if 1 < horizon:
            return_gw = start_gw + 2
    else:
        source = 'recovery_curve'
        q0 = (eff_chance / 100.0) if (eff_chance is not None and eff_chance < 100.0) else 0.50
        curve = _doubtful_recovery_curve(q0, horizon)
        for k in range(horizon):
            factors[k] = None if curve[k] >= 0.999 else curve[k]
        first_full = next((k for k, f in enumerate(factors) if f is None), None)
        if first_full is not None:
            return_gw = start_gw + first_full

    # Guarantee week 0 stays <= live official chance if chance is specified.
    if eff_chance is not None and eff_chance < 100.0:
        cap0 = max(0.0, min(1.0, eff_chance / 100.0))
        if factors[0] is None or factors[0] > cap0:
            factors[0] = cap0
    elif live_ruled_out(player):
        factors[0] = 0.0

    note = news or (
        f'Season-ending / unavailable' if source == 'season_out'
        else (f'Suspended' if source == 'suspension'
              else (f'Expected back GW{return_gw}' if return_gw else 'Recovery curve'))
    )
    weeks = []
    for k in range(horizon):
        fval = factors[k]
        weeks.append({
            'gw': start_gw + k,
            'factor': None if fval is None else round(float(fval), 3),
            'source': source if fval is not None else 'clean',
            'note': note if fval is not None else '',
        })
    return {
        'is_affected': True,
        'status': status,
        'chance': chance,
        'source': source,
        'return_gw': return_gw,
        'return_date': return_date_iso,
        'note': note,
        'weeks': weeks,
    }


def _note(code, reason, *, gameweek, player_id=None, source_ref=None):
    return {'status':'partial','code':code,'source':SOURCE_NAME,'consumer':'fpl-site',
            'gameweek':gameweek,'player_id':player_id,'source_ref':source_ref,
            'reason':reason,'action':'omit affected forecast; retain independently verified observations',
            'retryable':False}


@dataclass(frozen=True)
class CandidateEdition:
    bank: object
    source_ref: str
    calculated_at: str
    deadline: str
    roster: dict
    changed_availability: frozenset
    fixtures: dict
    stale: bool = False
    stale_diagnostic: dict | None = None

    @property
    def gameweek(self):
        return getattr(self, 'planning_gameweek', None) or self.bank.metadata['gameweek']

    def team_rows(self, team_id, gameweek):
        """Map canonical team values; venue and opponent are official identities."""
        rows = []
        for result in self.bank.team(team_id, gameweek):
            fx = self.fixtures[result['fixture_id']]
            home = result['home']
            row = _plain(result)
            row.update(opponent_id=fx['team_a'] if home else fx['team_h'],
                       source=SOURCE_NAME, source_ref=self.source_ref)
            rows.append(row)
        return rows

    def project(self, player_id, gameweek, *, minutes_override=None):
        """Single canonical player/week prediction; failures never substitute old math."""
        if player_id not in self.roster:
            raise KeyError(player_id)
        start = self.bank.metadata['gameweek']
        if not start <= gameweek <= 38:
            raise ValueError('Gameweek outside candidate edition')
        team_id = self.roster[player_id]['team']
        try:
            row = _plain(self.bank.player(player_id, gameweek, minutes_override=minutes_override))
            if row['coverage'] != 'pending':
                return dict(row, source=SOURCE_NAME, source_ref=self.source_ref, diagnostics=[])
            note = _note('COVERAGE_GAP','Missing settled player history or unresolved fixture',
                         gameweek=gameweek,player_id=player_id,source_ref=self.source_ref)
        except (KeyError, ValueError, TypeError, OverflowError):
            note = _note('INVALID_METRIC','Vortex Math rejected player or fixture input',
                         gameweek=gameweek,player_id=player_id,source_ref=self.source_ref)
        return dict(player_id=player_id,team_id=team_id,gameweek=gameweek,coverage='pending',
                    xpts=None,xmins=None,expected_goals=None,expected_assists=None,fixtures=[],
                    source=SOURCE_NAME,source_ref=self.source_ref,diagnostics=[note])


def open_candidate(*, forecast, forecast_receipt, source_ref, bootstrap, fixtures,
                   archive=None, archive_receipt=None, now=None):
    """Verify the published edition and serve player/team forecasts from its tables."""
    try:
        now = now or datetime.now(timezone.utc)
        doc, start, gw, stale, age_hours = _forecast_document(forecast, forecast_receipt, source_ref, bootstrap, now)
        planning_deadline = next(e['deadline_time'] for e in bootstrap['events'] if e['id']==gw)
        diagnostic = stale_diagnostic(source_ref, age_hours=age_hours) if stale else None
        changed = frozenset()
        tables = doc.get('tables') or {}
        published_ready = bool(tables.get('player_gameweek') and tables.get('player_fixture') and tables.get('team_fixture'))
        if forecast_receipt.get('planning_history') is True:
            replay = doc['planning_history']
            if planning_deadline != next(e['deadline_time'] for e in replay['bootstrap']['events'] if e['id']==gw):
                raise EditionUnavailable('Official planning deadline changed', code='STALE_EDITION', source_ref=source_ref)
            changed = _check_replay_identity(replay, bootstrap, fixtures, gw, source_ref)
        elif archive is not None or archive_receipt is not None:
            # Published tables can stand alone. If an archive is supplied, its
            # identity, review status and cutoff must agree before either path.
            if archive is None or archive_receipt is None:
                raise EditionUnavailable('Incomplete archive receipt', code='RECEIPT_INVALID', source_ref=source_ref)
            archive_receipt = dict(archive_receipt)
            forecast_receipt = dict(forecast_receipt)
            if len(archive)>MAX_ARCHIVE_COMPRESSED_BYTES or len(forecast)>MAX_FORECAST_COMPRESSED_BYTES:
                raise ValueError('Compressed input exceeds declared byte limit')
            review_complete = archive_receipt['review_complete']
            if (archive_receipt['complete'] is not True or type(review_complete) is not bool
                    or archive_receipt['sha256'] != _digest(archive)
                    or forecast_receipt['scope'] != 'verified_live_draft_no_consumer_activation'):
                raise EditionUnavailable('Archive/forecast receipt invalid', code='RECEIPT_INVALID', source_ref=source_ref)
            if archive_receipt['source_commit'] != forecast_receipt['provider_commit']:
                raise EditionUnavailable('Archive/forecast provider mismatch', code='PROVIDER_MISMATCH', source_ref=source_ref)
            archive_doc = _json(_decompressed(archive, MAX_ARCHIVE_JSON_BYTES), MAX_ARCHIVE_JSON_BYTES)
            captured=instant(archive_doc['source_snapshot_at'])
            if not captured<=now:
                raise EditionUnavailable('Settled archive snapshot stale',code='STALE_EDITION',source_ref=source_ref)
            if now>=captured+MAX_FORECAST_AGE:
                stale = True
                diagnostic = stale_diagnostic(source_ref, age_hours=max(age_hours, _age_hours(captured, now)))
            if archive_doc['source_commit'] != forecast_receipt['provider_commit']:
                raise EditionUnavailable('Wrong gameweek, deadline, season, or freshness', code='STALE_EDITION', source_ref=source_ref)
            if archive_doc['review_confirmed'] is not True or not review_complete:
                period = archive_doc.get('period') or {}
                pending = archive_receipt.get('pending_fixture_ids')
                if (archive_doc['review_confirmed'] is not False or period.get('provisional') is not True
                        or not isinstance(pending, list) or pending != period.get('pending_fixture_ids')
                        or review_complete != (not pending)
                        or any(archive_doc[key] != archive_receipt[key] for key in ('through_gameweek', 'next_gameweek'))):
                    raise EditionUnavailable('Archive review metadata disagrees', code='RECEIPT_INVALID', source_ref=source_ref)
                history = doc['metadata']['settled_history_gameweeks']
                if not history or history[-1] >= archive_doc['through_gameweek']:
                    raise EditionUnavailable('No settled history for the forecast cutoff', code='HISTORY_PENDING', source_ref=source_ref)
            if archive_receipt['next_gameweek'] != start or archive_receipt['through_gameweek'] != start-1:
                code = 'HISTORY_PENDING' if archive_receipt['through_gameweek'] < start-1 else 'RUN_MISMATCH'
                raise EditionUnavailable('Player archive is for a different cutoff', code=code, source_ref=source_ref)
            model_receipt = archive_doc['model_receipt']
            if (model_receipt['run_id'] != forecast_receipt['run_id']
                    or model_receipt['run_attempt'] != forecast_receipt['run_attempt']
                    or model_receipt['commit'] != forecast_receipt['engine_commit']):
                raise EditionUnavailable('Archive and forecast run mismatch', code='RUN_MISMATCH', source_ref=source_ref)
            changed = _check_replay_identity(archive_doc, bootstrap, fixtures, gw, source_ref)
        if published_ready:
            bank = _open_published_bank(doc, forecast_receipt, gw)
            edition = CandidateEdition(bank, source_ref, forecast_receipt['calculated_at'],
                                    planning_deadline,{p['id']:p for p in bootstrap['elements']},
                                    changed,{f['id']:f for f in fixtures}, stale, diagnostic)
            object.__setattr__(edition, 'planning_gameweek', gw)
            return edition

        metrics = _optional_engine(source_ref)
        if metrics is None:
            raise EditionUnavailable('Published forecast tables missing', code='INPUT_UNAVAILABLE', source_ref=source_ref)
        if forecast_receipt.get('planning_history') is True:
            start_deadline = next(e['deadline_time'] for e in bootstrap['events'] if e['id']==start)
            open_gw = gw if gw in (start, start + 1) else start
            open_deadline = planning_deadline if open_gw == gw else start_deadline
            with TemporaryDirectory(prefix='vortex-inputs-') as directory:
                path = Path(directory)/'forecast.gz'
                path.write_bytes(forecast)
                bank = metrics.open_planning_bank(path, forecast_sha256=forecast_receipt['forecast_sha256'],
                                                  season=forecast_receipt['season'], gameweek=open_gw,
                                                  now=_engine_open_clock(now, (forecast_receipt['calculated_at'],), instant(open_deadline)))
            edition = CandidateEdition(bank, source_ref, forecast_receipt['calculated_at'],
                                    planning_deadline,{p['id']:p for p in bootstrap['elements']},
                                    changed,{f['id']:f for f in fixtures}, stale, diagnostic)
            object.__setattr__(edition, 'planning_gameweek', gw)
            return edition

        if archive is None or archive_receipt is None:
            raise EditionUnavailable('No archive for engine replay', code='HISTORY_PENDING', source_ref=source_ref)
        with TemporaryDirectory(prefix='vortex-inputs-') as directory:
            a, f = Path(directory)/'archive.gz', Path(directory)/'forecast.gz'
            a.write_bytes(archive); f.write_bytes(forecast)
            bank = metrics.open_bank(a,f,archive_sha256=archive_receipt['sha256'],
                                     forecast_sha256=forecast_receipt['forecast_sha256'],
                                     season=forecast_receipt['season'],gameweek=start,
                                     now=_engine_open_clock(now, (forecast_receipt['calculated_at'], archive_doc['source_snapshot_at']),
                                                            instant(forecast_receipt['target_deadline'])))
        edition = CandidateEdition(bank,source_ref,forecast_receipt['calculated_at'],
                                forecast_receipt['target_deadline'],{p['id']:p for p in bootstrap['elements']},
                                changed,{f['id']:f for f in fixtures}, stale, diagnostic)
        object.__setattr__(edition, 'planning_gameweek', gw)
        return edition
    except EditionUnavailable:
        raise
    except (OSError, KeyError, ValueError, TypeError, OverflowError) as exc:
        raise EditionUnavailable('Vortex FPL Data candidate inputs unavailable or invalid: '+str(exc)) from exc


def _check_replay_identity(replay, bootstrap, fixtures, gameweek, source_ref):
    captured = replay['bootstrap']
    fields = ('code','team','element_type')
    live_ids = _identity(bootstrap['elements'], fields)
    captured_ids = _identity(captured['elements'], fields)
    if live_ids != captured_ids:
        added = live_ids.keys() - captured_ids.keys()
        removed = captured_ids.keys() - live_ids.keys()
        changed = {i for i in live_ids.keys() & captured_ids.keys() if live_ids[i] != captured_ids[i]}
        print("[VORTEX DATA] roster_mismatch " + json.dumps({
            "added": len(added), "removed": len(removed), "changed": len(changed),
            "added_ids": sorted(added)[:8], "removed_ids": sorted(removed)[:8],
            "changed_ids": sorted(changed)[:8],
        }, separators=(",", ":")), flush=True)
        raise EditionUnavailable('Official player identities changed', code='ROSTER_CHANGED', source_ref=source_ref)
    if _identity(bootstrap['teams'], ('code',)) != _identity(captured['teams'], ('code',)):
        raise EditionUnavailable('Official club identities changed', code='ROSTER_CHANGED', source_ref=source_ref)
    if _fixture_ids(fixtures,gameweek) != _fixture_ids(replay['fixtures'],gameweek):
        raise EditionUnavailable('Official fixture identities changed', code='FIXTURE_CHANGED', source_ref=source_ref)
    availability = ('status','chance_of_playing_next_round')
    captured_availability = _identity(captured['elements'], availability)
    return frozenset(i for i, value in _identity(bootstrap['elements'], availability).items()
                     if value != captured_availability[i])


def _attach_published(edition, inputs, fetch=_get):
    object.__setattr__(edition, 'scenarios', load_scenarios(inputs['source_ref'], fetch=fetch))
    bank = getattr(edition, 'bank', None)
    if isinstance(bank, PublishedBank):
        object.__setattr__(edition, 'published_rows', bank._gameweeks)
    else:
        object.__setattr__(edition, 'published_rows', published_player_rows(inputs['forecast']))
    return edition


def _retain_candidate(edition, bootstrap, *, reason):
    object.__setattr__(edition, 'stale', True)
    object.__setattr__(edition, 'stale_diagnostic', stale_diagnostic(edition.source_ref, reason=reason))
    object.__setattr__(edition, 'roster', {p['id']: p for p in bootstrap['elements']})
    return edition


def refresh_published_head():
    """Recheck the immutable source on refresh without reparsing an identical edition.

    Keep the last verified inputs and model for continuity. A new source SHA,
    changed official roster/schedule, stale result or deadline transition still
    goes through the full verification path.
    """
    global _CANDIDATE_MEM_CACHE, _TEAM_MEM_CACHE, _CANDIDATE_FAILURE
    _HEAD_SHA_CACHE['checked_at'] = float('-inf')
    _CANDIDATE_FAILURE = None
    if _CANDIDATE_MEM_CACHE is not None:
        sha, sig, _, edition = _CANDIDATE_MEM_CACHE
        _CANDIDATE_MEM_CACHE = (sha, sig, float('-inf'), edition)
    if _TEAM_MEM_CACHE is not None:
        sha, sig, _, edition = _TEAM_MEM_CACHE
        _TEAM_MEM_CACHE = (sha, sig, float('-inf'), edition)


def clear_published_cache():
    """Drop retained editions so the hosted refresh endpoint reloads FPL Data."""
    global LAST_GOOD_CANDIDATE, LAST_GOOD_TEAM, LAST_GOOD_CANDIDATE_INPUTS, LAST_GOOD_TEAM_INPUTS
    global _CANDIDATE_MEM_CACHE, _TEAM_MEM_CACHE, _CANDIDATE_FAILURE
    _CANDIDATE_FAILURE = None
    LAST_GOOD_CANDIDATE = None
    LAST_GOOD_TEAM = None
    LAST_GOOD_CANDIDATE_INPUTS = None
    LAST_GOOD_TEAM_INPUTS = None
    _HEAD_SHA_CACHE['sha'] = None
    _HEAD_SHA_CACHE['checked_at'] = 0.0
    _INPUTS_BY_SHA.clear()
    _SCENARIOS_BY_SHA.clear()
    _CANDIDATE_MEM_CACHE = None
    _TEAM_MEM_CACHE = None


def current_candidate(bootstrap, fixtures, *, now=None, fetch=_get):
    """Open the current FPL Data edition, retaining the last verified edition on a late refresh."""
    global LAST_GOOD_CANDIDATE, LAST_GOOD_CANDIDATE_INPUTS, _CANDIDATE_MEM_CACHE, _CANDIDATE_FAILURE
    with _CANDIDATE_LOCK:
        bsig = _boot_sig(bootstrap, fixtures) if (fetch is _get and now is None) else None
        if bsig is not None and _CANDIDATE_FAILURE is not None:
            failed_sig, failed_at, failed_ref = _CANDIDATE_FAILURE
            if failed_sig == bsig and time.monotonic() - failed_at < _FAST_TTL_SECONDS:
                raise EditionUnavailable('Current official roster differs from the verified forecast edition',
                                         code='ROSTER_CHANGED', source_ref=failed_ref)
        if fetch is _get and now is None and _CANDIDATE_MEM_CACHE is not None:
            c_sha, c_sig, c_at, c_ed = _CANDIDATE_MEM_CACHE
            if (c_sig == bsig and (time.monotonic() - c_at) < _FAST_TTL_SECONDS
                    and (c_ed.stale or _fresh_cache_edition(c_ed, bootstrap))):
                return c_ed
        errors = []
        attempted = []
        try:
            inputs = fetch_inputs(fetch)
            attempted.append(inputs.get('source_ref'))
            if fetch is _get and now is None and _CANDIDATE_MEM_CACHE is not None:
                c_sha, c_sig, _, c_ed = _CANDIDATE_MEM_CACHE
                if (c_sha == inputs.get('source_ref') and c_sig == bsig
                        and _fresh_cache_edition(c_ed, bootstrap)):
                    _CANDIDATE_MEM_CACHE = (c_sha, c_sig, time.monotonic(), c_ed)
                    return c_ed
            edition = open_candidate(**inputs,bootstrap=bootstrap,fixtures=fixtures,now=now)
            _attach_published(edition, inputs, fetch=fetch)
            LAST_GOOD_CANDIDATE = edition
            LAST_GOOD_CANDIDATE_INPUTS = inputs
            persist_last_good('candidate', inputs)
            if fetch is _get and now is None:
                _CANDIDATE_MEM_CACHE = (inputs.get('source_ref'), bsig, time.monotonic(), edition)
            return edition
        except (OSError, KeyError, ValueError, TypeError, OverflowError, ImportError, EditionUnavailable) as exc:
            _remember_edition_failure(errors, exc)
        cached = LAST_GOOD_CANDIDATE_INPUTS or load_last_good('candidate')
        if cached is not None:
            try:
                edition = open_candidate(**cached,bootstrap=bootstrap,fixtures=fixtures,now=now)
                _attach_published(edition, cached, fetch=fetch)
                LAST_GOOD_CANDIDATE = edition
                LAST_GOOD_CANDIDATE_INPUTS = cached
                retained = _retain_candidate(edition, bootstrap, reason='A refresh failed. The last verified FPL Data edition is retained with an explicit stale diagnostic.')
                if fetch is _get and now is None:
                    _CANDIDATE_MEM_CACHE = (cached.get('source_ref'), bsig, time.monotonic(), retained)
                return retained
            except (OSError, KeyError, ValueError, TypeError, OverflowError, ImportError, EditionUnavailable) as exc:
                _remember_edition_failure(errors, exc)
        if LAST_GOOD_CANDIDATE is not None:
            return _retain_candidate(LAST_GOOD_CANDIDATE, bootstrap, reason='A refresh failed. The last verified FPL Data edition is retained with an explicit stale diagnostic.')
        roster_rejections = 0
        for inputs in iter_prior_main_inputs(fetch, include_archive=True, skip=attempted):
            attempted.append(inputs.get('source_ref'))
            try:
                edition = open_candidate(**inputs,bootstrap=bootstrap,fixtures=fixtures,now=now)
                _attach_published(edition, inputs, fetch=fetch)
                LAST_GOOD_CANDIDATE = edition
                LAST_GOOD_CANDIDATE_INPUTS = inputs
                persist_last_good('candidate', inputs)
                retained = _retain_candidate(edition, bootstrap, reason='The latest FPL Data edition could not be loaded. A prior verified FPL Data edition is retained with an explicit stale diagnostic.')
                if fetch is _get and now is None:
                    _CANDIDATE_MEM_CACHE = (inputs.get('source_ref'), bsig, time.monotonic(), retained)
                return retained
            except (OSError, KeyError, ValueError, TypeError, OverflowError, ImportError, EditionUnavailable) as exc:
                _remember_edition_failure(errors, exc)
                if (isinstance(errors[0], EditionUnavailable) and errors[0].code == 'ROSTER_CHANGED'
                        and isinstance(exc, EditionUnavailable) and exc.code == 'ROSTER_CHANGED'):
                    roster_rejections += 1
                    # Older publications with the same identity mismatch cannot
                    # help the current roster. Retain strict validation and
                    # avoid scanning the entire history on every page load.
                    if roster_rejections >= 2:
                        break
        if not errors:
            raise EditionUnavailable('FPL Data candidate unavailable')
        exc = errors[0]
        if isinstance(exc, EditionUnavailable):
            if bsig is not None and exc.code == 'ROSTER_CHANGED':
                _CANDIDATE_FAILURE = (bsig, time.monotonic(), exc.source_ref)
            raise exc
        raise EditionUnavailable('FPL Data candidate unavailable') from exc

