"""Candidate Vortex FPL Data reader for website migration (no live activation).

All forecast values are returned by Vortex Math. This module handles only
immutable input transport, validation, field mapping, and explicit diagnostics.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import gzip
from hashlib import sha256
from importlib.util import find_spec
from io import BytesIO
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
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
LAST_GOOD_CANDIDATE = None
LAST_GOOD_TEAM = None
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
    """Open a verified bank after the engine's 12-hour window, until the deadline.

    Vortex Math refuses a bank once either capture is 12 hours old. The site
    keeps that verified edition available with a stale diagnostic until the
    target deadline, then fails closed.
    """
    limits = [instant(stamp) + timedelta(hours=12) for stamp in stamps if stamp]
    limits.append(deadline if isinstance(deadline, datetime) else instant(deadline))
    limit = min(limits)
    if now < limit:
        return now
    if now < (deadline if isinstance(deadline, datetime) else instant(deadline)):
        return limit - timedelta(seconds=1)
    return now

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


def _get(url, limit):
    request = Request(url, headers={'User-Agent': 'Vortex-FPL-Data-candidate',
                                    'Accept': 'application/vnd.github+json' if url.startswith('https://api.github.com/') else 'application/octet-stream'})
    with urlopen(request, timeout=15) as response:
        if response.geturl() != url:
            raise ValueError('Unexpected response redirect')
        content = response.read(limit + 1)
    if len(content) > limit:
        raise ValueError('Response exceeds declared byte limit')
    return content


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
    url = 'https://raw.githubusercontent.com/' + REPOSITORY + '/' + source_ref + '/' + SCENARIOS
    try:
        return validate_scenarios(_json(fetch(url, 8_000_000), 8_000_000))
    except (OSError, ValueError, TypeError, KeyError):
        return None

def published_player_rows(forecast):
    """Index published player-gameweek rows when the forecast document contains them."""
    try:
        doc = _json(_decompressed(forecast, 100_000_000), 100_000_000)
    except (OSError, ValueError, TypeError, KeyError):
        return {}
    rows = ((doc.get('tables') or {}).get('player_gameweek')) or []
    out = {}
    for row in rows:
        if type(row.get('player_id')) is int and type(row.get('gameweek')) is int:
            out[row['player_id'], row['gameweek']] = row
    return out

def fetch_inputs(fetch=_get, *, include_archive=True):
    """Resolve one hub commit; fetch player history only for player replay."""
    ref = _json(fetch('https://api.github.com/repos/' + REPOSITORY + '/git/ref/heads/main', 64_000), 64_000)
    sha = ref['object']['sha']
    if ref['ref'] != 'refs/heads/main' or ref['object']['type'] != 'commit' or not re.fullmatch(r'[0-9a-f]{40}', sha):
        raise ValueError('Invalid canonical Git ref')
    base = 'https://raw.githubusercontent.com/' + REPOSITORY + '/' + sha + '/'
    result = dict(source_ref=sha, forecast=fetch(base+FORECAST, 20_000_000),
                  forecast_receipt=_json(fetch(base+FORECAST_RECEIPT, 128_000), 128_000))
    if include_archive and not result['forecast_receipt'].get('planning_history'):
        result.update(archive=fetch(base+ARCHIVE, 8_000_000),
                      archive_receipt=_json(fetch(base+ARCHIVE_RECEIPT, 128_000), 128_000))
    return result


def _verified_engine(source_ref):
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


def _forecast_document(forecast, receipt, source_ref, bootstrap, clock):
    raw = _decompressed(forecast, 100_000_000)
    if receipt['schema_version'] != 1 or receipt['scope'] != 'verified_live_draft_no_consumer_activation' or _digest(raw) != receipt['forecast_sha256']:
        raise EditionUnavailable('Invalid forecast receipt', code='RECEIPT_INVALID', source_ref=source_ref)
    doc = _json(raw, 100_000_000)
    meta = doc['metadata']
    keys = ('season', 'start_gameweek', 'through_gameweek', 'calculated_at', 'target_deadline', 'provider_commit', 'selected_math')
    if (meta['scope'] != 'fresh_draft_forecast_no_model_promotion' or any(meta[k] != receipt[k] for k in keys)
            or meta['official_source_sha256'] != receipt['source_sha256']
            or not re.fullmatch(r'[0-9a-f]{40}', receipt['provider_commit'])
            or not re.fullmatch(r'[0-9a-f]{40}', receipt['engine_commit'])
            or receipt['rows'] != {k: len(v) for k, v in doc['tables'].items()}):
        raise EditionUnavailable('Forecast metadata disagrees', code='RECEIPT_INVALID', source_ref=source_ref)
    start = receipt['start_gameweek']
    events = {e['id']: e for e in bootstrap['events']}
    year = int(events[1]['deadline_time'][:4])
    deadline, checked = instant(receipt['target_deadline']), instant(receipt['calculated_at'])
    active = deadline_gameweek(events.values(), now=clock)
    replay = receipt.get('planning_history') is True
    rolling = replay and active == start + 1 and deadline <= clock
    if (type(start) is not int or not 1 <= start <= 38 or receipt['through_gameweek'] != 38
            or (active != start and not rolling)
            or receipt['season'] != f'{year}-{(year+1)%100:02d}' or instant(events[start]['deadline_time']) != deadline
            or not checked < deadline or not checked <= clock):
        raise EditionUnavailable('Wrong team forecast window', code='STALE_EDITION', source_ref=source_ref)
    stale = clock >= checked + MAX_FORECAST_AGE
    if ('planning_history' in doc) != replay:
        raise EditionUnavailable('Planning history receipt disagrees', code='RECEIPT_INVALID', source_ref=source_ref)
    return doc, active, stale


def deadline_gameweek(events, *, now=None):
    clock = now or datetime.now(timezone.utc)
    future = [(instant(e['deadline_time']), e['id']) for e in events
              if e.get('deadline_time') and instant(e['deadline_time']) > clock]
    return min(future)[1] if future else None


def open_team_edition(*, forecast, forecast_receipt, source_ref, bootstrap, fixtures, now=None):
    """Replay current team rows using the pinned library and official future fixtures."""
    try:
        engine = _verified_engine(source_ref)
        receipt = forecast_receipt
        doc, start, stale = _forecast_document(forecast, receipt, source_ref, bootstrap, now or datetime.now(timezone.utc))
        clubs = _identity(bootstrap['teams'], ('code',))
        if receipt.get('planning_history') is True:
            replay=doc['planning_history']
            if replay.get('source_snapshot_at')!=receipt['calculated_at']:
                raise EditionUnavailable('Team snapshot timestamp differs',code='RECEIPT_INVALID',source_ref=source_ref)
            if clubs!=_identity(replay['bootstrap']['teams'], ('code',)):
                raise EditionUnavailable('Official club identities changed',code='ROSTER_CHANGED',source_ref=source_ref)
        scheduled = [f for f in fixtures if f.get('event') is not None and f['event'] >= start and f.get('kickoff_time')]
        official = {f['id']: f for f in scheduled}
        forecasts = [r for r in doc['tables']['team_fixture'] if r['gameweek'] >= start]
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
                result = _plain(engine._team(record, side))
                result.update(opponent_id=opponent, source=SOURCE_NAME, source_ref=source_ref)
                rows[tid, f['event']].append(result)
        edition = TeamEdition(source_ref, receipt['calculated_at'], start, rows)
        object.__setattr__(edition, 'stale', stale)
        object.__setattr__(edition, 'stale_diagnostic', ({
            'code': 'STALE_EDITION',
            'reason': 'The last verified FPL Data edition is older than 8 hours. Forecasts remain available with an explicit stale diagnostic.',
            'source': SOURCE_NAME, 'source_ref': source_ref, 'consumer': 'fpl-site',
            'action': 'refresh FPL Data; keep using this verified edition until a newer one is published',
        } if stale else None))
        return edition
    except (OSError, KeyError, ValueError, TypeError, OverflowError, ImportError) as exc:
        raise EditionUnavailable('Invalid canonical team forecast input', code='RECEIPT_INVALID', source_ref=source_ref) from exc


def current_team_edition(bootstrap, fixtures, *, now=None):
    global LAST_GOOD_TEAM
    try:
        data = fetch_inputs(include_archive=False)
        edition = open_team_edition(**data, bootstrap=bootstrap, fixtures=fixtures, now=now)
        LAST_GOOD_TEAM = edition
        return edition
    except (OSError, KeyError, ValueError, TypeError, OverflowError, ImportError, EditionUnavailable) as exc:
        if LAST_GOOD_TEAM is not None:
            stale = LAST_GOOD_TEAM
            object.__setattr__(stale, 'stale', True)
            object.__setattr__(stale, 'stale_diagnostic', {
                'code': 'STALE_EDITION',
                'reason': 'A refresh failed. The last verified FPL Data team edition is retained with an explicit stale diagnostic.',
                'source': SOURCE_NAME, 'source_ref': stale.source_ref, 'consumer': 'fpl-site',
                'action': 'retry the FPL Data refresh; do not substitute legacy forecasts',
            })
            return stale
        if isinstance(exc, EditionUnavailable):
            raise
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
        return self.bank.metadata['gameweek']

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
        if not self.gameweek <= gameweek <= 38:
            raise ValueError('Gameweek outside candidate edition')
        team_id = self.roster[player_id]['team']
        if player_id in self.changed_availability:
            note = _note('STALE_EDITION','Official player availability changed since capture',
                         gameweek=gameweek,player_id=player_id,source_ref=self.source_ref)
        else:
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
    """Verify both artifacts and live fixture/roster identity; open the canonical player bank."""
    try:
        metrics = _verified_engine(source_ref)
        now = now or datetime.now(timezone.utc)
        doc, gw, stale = _forecast_document(forecast, forecast_receipt, source_ref, bootstrap, now)
        planning_deadline = next(e['deadline_time'] for e in bootstrap['events'] if e['id']==gw)
        if forecast_receipt.get('planning_history') is True:
            replay = doc['planning_history']
            if planning_deadline != next(e['deadline_time'] for e in replay['bootstrap']['events'] if e['id']==gw):
                raise EditionUnavailable('Official planning deadline changed', code='STALE_EDITION', source_ref=source_ref)
            changed = _check_replay_identity(replay, bootstrap, fixtures, gw, source_ref)
            with TemporaryDirectory(prefix='vortex-inputs-') as directory:
                path = Path(directory)/'forecast.gz'
                path.write_bytes(forecast)
                bank = metrics.open_planning_bank(path, forecast_sha256=forecast_receipt['forecast_sha256'],
                                                  season=forecast_receipt['season'], gameweek=gw,
                                                  now=_engine_open_clock(now, (forecast_receipt['calculated_at'],), instant(planning_deadline)))
            edition = CandidateEdition(bank, source_ref, forecast_receipt['calculated_at'],
                                    planning_deadline,{p['id']:p for p in bootstrap['elements']},
                                    changed,{f['id']:f for f in fixtures}, stale,
                                    ({'code':'STALE_EDITION','reason':'The last verified FPL Data edition is older than 8 hours. Forecasts remain available with an explicit stale diagnostic.','source':SOURCE_NAME,'source_ref':source_ref,'consumer':'fpl-site','action':'refresh FPL Data; keep using this verified edition until a newer one is published'} if stale else None))
            return edition

        archive_receipt = dict(archive_receipt)
        forecast_receipt = dict(forecast_receipt)
        if len(archive)>8_000_000 or len(forecast)>20_000_000:
            raise ValueError('Compressed input exceeds declared byte limit')
        review_complete = archive_receipt['review_complete']
        if (archive_receipt['complete'] is not True or type(review_complete) is not bool
                or archive_receipt['sha256'] != _digest(archive)
                or forecast_receipt['scope'] != 'verified_live_draft_no_consumer_activation'):
            raise EditionUnavailable('Archive/forecast receipt invalid', code='RECEIPT_INVALID', source_ref=source_ref)
        if archive_receipt['source_commit'] != forecast_receipt['provider_commit']:
            raise EditionUnavailable('Archive/forecast provider mismatch', code='PROVIDER_MISMATCH', source_ref=source_ref)
        archive_doc = _json(_decompressed(archive, 25_000_000), 25_000_000)
        captured=instant(archive_doc['source_snapshot_at'])
        if not captured<=now:
            raise EditionUnavailable('Settled archive snapshot stale',code='STALE_EDITION',source_ref=source_ref)
        if now>=captured+MAX_FORECAST_AGE:
            stale = True
        if archive_doc['source_commit'] != forecast_receipt['provider_commit']:
            raise EditionUnavailable('Wrong gameweek, deadline, season, or freshness', code='STALE_EDITION', source_ref=source_ref)
        if archive_doc['review_confirmed'] is not True or not review_complete:
            # A partial archive can supply the same settled prefix the forecast
            # used. The engine independently checks every included round.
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
        if archive_receipt['next_gameweek'] != gw or archive_receipt['through_gameweek'] != gw-1:
            code = 'HISTORY_PENDING' if archive_receipt['through_gameweek'] < gw-1 else 'RUN_MISMATCH'
            raise EditionUnavailable('Player archive is for a different cutoff', code=code, source_ref=source_ref)
        model_receipt = archive_doc['model_receipt']
        if (model_receipt['run_id'] != forecast_receipt['run_id']
                or model_receipt['run_attempt'] != forecast_receipt['run_attempt']
                or model_receipt['commit'] != forecast_receipt['engine_commit']):
            raise EditionUnavailable('Archive and forecast run mismatch', code='RUN_MISMATCH', source_ref=source_ref)
        changed = _check_replay_identity(archive_doc, bootstrap, fixtures, gw, source_ref)
        with TemporaryDirectory(prefix='vortex-inputs-') as directory:
            a, f = Path(directory)/'archive.gz', Path(directory)/'forecast.gz'
            a.write_bytes(archive); f.write_bytes(forecast)
            bank = metrics.open_bank(a,f,archive_sha256=archive_receipt['sha256'],
                                     forecast_sha256=forecast_receipt['forecast_sha256'],
                                     season=forecast_receipt['season'],gameweek=gw,
                                     now=_engine_open_clock(now, (forecast_receipt['calculated_at'], archive_doc['source_snapshot_at']),
                                                            instant(forecast_receipt['target_deadline'])))
        diagnostic = ({'code':'STALE_EDITION','reason':'The last verified FPL Data edition is older than 8 hours. Forecasts remain available with an explicit stale diagnostic.','source':SOURCE_NAME,'source_ref':source_ref,'consumer':'fpl-site','action':'refresh FPL Data; keep using this verified edition until a newer one is published'} if stale else None)
        return CandidateEdition(bank,source_ref,forecast_receipt['calculated_at'],
                                forecast_receipt['target_deadline'],{p['id']:p for p in bootstrap['elements']},
                                changed,{f['id']:f for f in fixtures}, stale, diagnostic)
    except (OSError, KeyError, ValueError, TypeError, OverflowError) as exc:
        raise EditionUnavailable('Vortex FPL Data candidate inputs unavailable or invalid: '+str(exc)) from exc


def _check_replay_identity(replay, bootstrap, fixtures, gameweek, source_ref):
    captured = replay['bootstrap']
    fields = ('code','team','element_type')
    if _identity(bootstrap['elements'], fields) != _identity(captured['elements'], fields):
        raise EditionUnavailable('Official player identities changed', code='ROSTER_CHANGED', source_ref=source_ref)
    if _identity(bootstrap['teams'], ('code',)) != _identity(captured['teams'], ('code',)):
        raise EditionUnavailable('Official club identities changed', code='ROSTER_CHANGED', source_ref=source_ref)
    if _fixture_ids(fixtures,gameweek) != _fixture_ids(replay['fixtures'],gameweek):
        raise EditionUnavailable('Official fixture identities changed', code='FIXTURE_CHANGED', source_ref=source_ref)
    availability = ('status','chance_of_playing_next_round')
    captured_availability = _identity(captured['elements'], availability)
    return frozenset(i for i, value in _identity(bootstrap['elements'], availability).items()
                     if value != captured_availability[i])


def current_candidate(bootstrap, fixtures, *, now=None):
    """Open the current FPL Data edition, retaining the last verified edition on a late refresh."""
    global LAST_GOOD_CANDIDATE
    try:
        inputs = fetch_inputs()
        edition = open_candidate(**inputs,bootstrap=bootstrap,fixtures=fixtures,now=now)
        object.__setattr__(edition, 'scenarios', load_scenarios(inputs['source_ref']))
        object.__setattr__(edition, 'published_rows', published_player_rows(inputs['forecast']))
        LAST_GOOD_CANDIDATE = edition
        return edition
    except (OSError, KeyError, ValueError, TypeError, OverflowError, ImportError, EditionUnavailable) as exc:
        if LAST_GOOD_CANDIDATE is not None:
            stale = LAST_GOOD_CANDIDATE
            object.__setattr__(stale, 'stale', True)
            object.__setattr__(stale, 'stale_diagnostic', {
                'code': 'STALE_EDITION',
                'reason': 'A refresh failed. The last verified FPL Data edition is retained with an explicit stale diagnostic.',
                'source': SOURCE_NAME, 'source_ref': stale.source_ref, 'consumer': 'fpl-site',
                'action': 'retry the FPL Data refresh; do not substitute legacy forecasts',
            })
            return stale
        if isinstance(exc, EditionUnavailable):
            raise
        raise EditionUnavailable('FPL Data candidate unavailable') from exc
