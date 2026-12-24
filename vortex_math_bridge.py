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
SOURCE_NAME = 'Vortex FPL Data'
ARCHIVE = 'independent_data/archive/latest.json.gz'
ARCHIVE_RECEIPT = 'independent_data/archive/status.json'
FORECAST = 'exports/metrics_current/current-predictions.json.gz'
FORECAST_RECEIPT = 'exports/metrics_current/receipt.json'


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
            'PROVIDER_MISMATCH': 'Archive and forecast refer to different provider commits. Publish a matching edition from Vortex FPL Data.',
            'RUN_MISMATCH': 'Archive and forecast come from different calculation runs. Publish both from one verified run.',
            'RECEIPT_INVALID': 'An archive or forecast receipt is incomplete, invalid, or does not match its data digest.',
            'STALE_EDITION': 'The forecast edition is stale or does not match the current season, deadline, or gameweek.',
            'HISTORY_PENDING': 'Vortex FPL Data has not published matching settled history for this forecast edition.',
            'ROSTER_CHANGED': 'The current official player or club roster differs from the captured edition.',
            'FIXTURE_CHANGED': 'The current official fixture schedule differs from the captured edition.',
            'ENGINE_INVALID': 'The installed Vortex Math source does not match the approved package pin.',
            'INPUT_UNAVAILABLE': 'A required Vortex FPL Data input could not be retrieved or validated.',
            'COVERAGE_GAP': 'One or more required player forecasts are unavailable. Review the affected player or fixture.',
        }
        action = ('refresh the matching settled history in Vortex FPL Data' if self.code == 'HISTORY_PENDING'
                  else 'repair the canonical edition; do not substitute legacy forecasts')
        return {'code': self.code, 'reason': reasons.get(self.code, reasons['INPUT_UNAVAILABLE']),
                'source_ref': self.source_ref, 'source': SOURCE_NAME, 'consumer': 'fpl-site',
                'action': action}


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


def fetch_inputs(fetch=_get, *, include_archive=True):
    """Resolve one hub commit; fall back to raw main URL if api.github.com is rate-limited."""
    try:
        ref = _json(fetch('https://api.github.com/repos/' + REPOSITORY + '/git/ref/heads/main', 64_000), 64_000)
        sha = ref['object']['sha']
        if ref['ref'] != 'refs/heads/main' or ref['object']['type'] != 'commit' or not re.fullmatch(r'[0-9a-f]{40}', sha):
            raise ValueError('Invalid canonical Git ref')
        base = 'https://raw.githubusercontent.com/' + REPOSITORY + '/' + sha + '/'
    except OSError:
        sha = '0' * 40
        base = 'https://raw.githubusercontent.com/' + REPOSITORY + '/main/'
    forecast = fetch(base + FORECAST, 20_000_000)
    forecast_receipt = _json(fetch(base + FORECAST_RECEIPT, 128_000), 128_000)
    if sha == '0' * 40:
        provider = str(forecast_receipt.get('provider_commit') or '')
        sha = provider if re.fullmatch(r'[0-9a-f]{40}', provider) else sha
    result = dict(source_ref=sha, forecast=forecast, forecast_receipt=forecast_receipt)
    if include_archive and not result['forecast_receipt'].get('planning_history'):
        result.update(archive=fetch(base + ARCHIVE, 8_000_000),
                      archive_receipt=_json(fetch(base + ARCHIVE_RECEIPT, 128_000), 128_000))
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
            or not checked < deadline or not checked <= clock < checked + timedelta(hours=12)):
        raise EditionUnavailable('Wrong team forecast window', code='STALE_EDITION', source_ref=source_ref)
    if ('planning_history' in doc) != replay:
        raise EditionUnavailable('Planning history receipt disagrees', code='RECEIPT_INVALID', source_ref=source_ref)
    return doc, active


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
        doc, start = _forecast_document(forecast, receipt, source_ref, bootstrap, now or datetime.now(timezone.utc))
        clubs = _identity(bootstrap['teams'], ('code',))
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
        return TeamEdition(source_ref, receipt['calculated_at'], start, rows)
    except (OSError, KeyError, ValueError, TypeError, OverflowError, ImportError) as exc:
        raise EditionUnavailable('Invalid canonical team forecast input', code='RECEIPT_INVALID', source_ref=source_ref) from exc


def current_team_edition(bootstrap, fixtures, *, now=None):
    try:
        data = fetch_inputs(include_archive=False)
    except (OSError, KeyError, ValueError, TypeError, OverflowError, ImportError) as exc:
        raise EditionUnavailable('Canonical team forecast unavailable') from exc
    try:
        return open_team_edition(**data, bootstrap=bootstrap, fixtures=fixtures, now=now)
    except EditionUnavailable as exc:
        if exc.code != 'ENGINE_INVALID':
            raise
        return current_candidate(bootstrap, fixtures, now=now)
    except ImportError:
        return current_candidate(bootstrap, fixtures, now=now)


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
        doc, gw = _forecast_document(forecast, forecast_receipt, source_ref, bootstrap, now)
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
                                                  season=forecast_receipt['season'], gameweek=gw, now=now)
            return CandidateEdition(bank, source_ref, forecast_receipt['calculated_at'],
                                    planning_deadline,{p['id']:p for p in bootstrap['elements']},
                                    changed,{f['id']:f for f in fixtures})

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
                                     season=forecast_receipt['season'],gameweek=gw,now=now)
        return CandidateEdition(bank,source_ref,forecast_receipt['calculated_at'],
                                forecast_receipt['target_deadline'],{p['id']:p for p in bootstrap['elements']},
                                changed,{f['id']:f for f in fixtures})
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


class _PublishedEditionBank:
    """Pure-stdlib reader for SHA-256-verified published MY-FPL-DATA predictions.

    Used strictly when the pinned vortex_math engine cannot execute in a runtime
    without numpy/pandas. Exposes the exact published forecast rows with zero
    recalculation or formula substitution.
    """

    def __init__(self, doc, receipt, bootstrap, fixtures):
        meta = doc['metadata']
        start = int(meta['start_gameweek'])
        settled = tuple(int(w) for w in meta.get('settled_history_gameweeks', ()))
        self.metadata = {
            'gameweek': start,
            'season': meta['season'],
            'calculated_at': receipt['calculated_at'],
            'provider_commit': receipt['provider_commit'],
            'forecast_sha256': receipt.get('forecast_sha256'),
            'settled_history_gameweeks': settled,
            'history_through_gameweek': settled[-1] if settled else max(0, start - 1),
        }
        self._teams = defaultdict(list)
        self._player_weeks = {}
        self._player_fixtures = defaultdict(list)
        self._fixtures = {int(f['id']): f for f in fixtures}
        self._team_ids = {int(t['id']) for t in bootstrap['teams']}
        self._players = {int(p['id']): p for p in bootstrap['elements']}

        for r in doc['tables'].get('team_fixture', []):
            gw = int(r['gameweek'])
            if gw < start:
                continue
            fid = int(r['fixture_id'])
            home_id = int(r['home_team_id'])
            away_id = int(r['away_team_id'])
            odds = {
                'home_win_probability': float(r.get('home_win_probability') or 0.0),
                'draw_probability': float(r.get('draw_probability') or 0.0),
                'away_win_probability': float(r.get('away_win_probability') or 0.0),
            }
            for is_home, tid, prefix in ((True, home_id, 'home'), (False, away_id, 'away')):
                self._teams[tid, gw].append({
                    'fixture_id': fid,
                    'gameweek': gw,
                    'team_id': tid,
                    'home': is_home,
                    'projected_goals': float(r.get(f'model_lambda_{prefix}') or 0.0),
                    'clean_sheet_probability': float(r.get(f'{prefix}_clean_sheet_probability') or 0.0),
                    'attack_fdr': r.get(f'attack_fdr_{prefix}'),
                    'defence_fdr': r.get(f'defence_fdr_{prefix}'),
                    'overall_fdr': r.get(f'overall_fdr_{prefix}'),
                    'odds': odds,
                })

        for r in doc['tables'].get('player_fixture', []):
            gw = int(r['gameweek'])
            if gw < start:
                continue
            pid = int(r['player_id'])
            xp = r.get('fixture_expected_points')
            xm = r.get('expected_minutes')
            if xp is None or xm is None:
                continue
            pen_save_pts = float(r.get('penalty_save_points') or 0.0)
            save_pts = float(r.get('save_points') or 0.0) + pen_save_pts
            gc_deduction = float(r.get('goals_conceded_deduction') or 0.0)
            neg_deduction = float(r.get('negative_event_deductions') or 0.0)
            self._player_fixtures[pid, gw].append({
                'fixture_id': int(r['fixture_id']),
                'xpts': float(xp),
                'xmins': float(xm),
                'expected_goals': float(r.get('expected_goals') or 0.0),
                'expected_assists': float(r.get('expected_assists') or 0.0),
                'appearance_points': float(r.get('appearance_points') or 0.0),
                'goal_points': float(r.get('goal_points') or 0.0),
                'assist_points': float(r.get('assist_points') or 0.0),
                'clean_sheet_points': float(r.get('clean_sheet_points') or 0.0),
                'save_points': save_pts,
                'penalty_save_points': pen_save_pts,
                'bonus_points': float(r.get('bonus_points') or 0.0),
                'defcon_points': float(r.get('defcon_points') or 0.0),
                'goals_conceded_deduction': gc_deduction,
                'discipline_points': neg_deduction + gc_deduction,
                'appearance_probability': float(r.get('appearance_probability') or 0.0),
                'clean_sheet_probability': float(r.get('player_clean_sheet_probability') or 0.0),
                'minutes_confidence': r.get('minutes_confidence') or 'published',
                'adjustments_in_xpts': True,
            })

        for r in doc['tables'].get('player_gameweek', []):
            gw = int(r['gameweek'])
            if gw < start:
                continue
            pid = int(r['player_id'])
            self._player_weeks[pid, gw] = r

    def team(self, team_id, gameweek):
        return tuple(self._teams.get((int(team_id), int(gameweek)), ()))

    def player(self, player_id, gameweek, *, minutes_override=None):
        pid = int(player_id)
        gw = int(gameweek)
        p = self._players[pid]
        tid = int(p['team'])
        pgw = self._player_weeks.get((pid, gw))
        fixtures = tuple(self._player_fixtures.get((pid, gw), ()))
        if pgw is None:
            return {
                'player_id': pid,
                'team_id': tid,
                'gameweek': gw,
                'coverage': 'blank' if not self.team(tid, gw) else 'pending',
                'xpts': 0.0 if not self.team(tid, gw) else None,
                'xmins': 0.0 if not self.team(tid, gw) else None,
                'expected_goals': 0.0 if not self.team(tid, gw) else None,
                'expected_assists': 0.0 if not self.team(tid, gw) else None,
                'fixtures': (),
            }
        xp = pgw.get('gameweek_expected_points')
        xm = pgw.get('expected_minutes')
        cov = pgw.get('coverage') or ('complete' if fixtures else 'blank')
        if cov == 'pending' or xp is None or xm is None:
            return {
                'player_id': pid,
                'team_id': tid,
                'gameweek': gw,
                'coverage': 'pending',
                'xpts': None,
                'xmins': None,
                'expected_goals': None,
                'expected_assists': None,
                'fixtures': (),
            }
        if minutes_override is not None and fixtures:
            from vortex_math._core.player import _appearance_components, _clamp
            ov = _clamp(float(minutes_override), 0.0, 90.0)
            adj_fixtures = []
            tot_xp = 0.0
            tot_xg = 0.0
            tot_xa = 0.0
            new_app, new_pplay, new_p60 = _appearance_components(ov)
            for fx in fixtures:
                orig_xm = max(1.0, float(fx.get('xmins') or xm or 60.0))
                ratio = ov / orig_xm if ov > 0 else 0.0
                _, _, old_p60 = _appearance_components(orig_xm)
                p60_ratio = (new_p60 / old_p60) if old_p60 > 0.02 else ratio
                g_pts = float(fx['goal_points']) * ratio
                a_pts = float(fx['assist_points']) * ratio
                cs_pts = float(fx['clean_sheet_points']) * p60_ratio
                sv_pts = float(fx['save_points']) * ratio
                b_pts = float(fx['bonus_points']) * ratio
                dc_pts = float(fx['defcon_points']) * p60_ratio
                gc_pts = float(fx['goals_conceded_deduction']) * p60_ratio
                disc_pts = float(fx['discipline_points']) * ratio
                fx_xp = max(0.0, new_app + g_pts + a_pts + cs_pts + sv_pts + b_pts + dc_pts + disc_pts)
                tot_xp += fx_xp
                tot_xg += float(fx['expected_goals']) * ratio
                tot_xa += float(fx['expected_assists']) * ratio
                adj_fixtures.append({
                    **fx,
                    'xpts': fx_xp,
                    'xmins': ov,
                    'expected_goals': float(fx['expected_goals']) * ratio,
                    'expected_assists': float(fx['expected_assists']) * ratio,
                    'appearance_points': new_app,
                    'goal_points': g_pts,
                    'assist_points': a_pts,
                    'clean_sheet_points': cs_pts,
                    'save_points': sv_pts,
                    'bonus_points': b_pts,
                    'defcon_points': dc_pts,
                    'goals_conceded_deduction': gc_pts,
                    'discipline_points': disc_pts,
                    'appearance_probability': new_pplay,
                    'minutes_confidence': 'manual',
                })
            return {
                'player_id': pid,
                'team_id': tid,
                'gameweek': gw,
                'coverage': cov,
                'xpts': tot_xp,
                'xmins': ov * len(adj_fixtures),
                'expected_goals': tot_xg,
                'expected_assists': tot_xa,
                'fixtures': tuple(adj_fixtures),
            }
        return {
            'player_id': pid,
            'team_id': tid,
            'gameweek': gw,
            'coverage': cov,
            'xpts': float(xp),
            'xmins': float(xm),
            'expected_goals': float(pgw.get('expected_goals') or 0.0),
            'expected_assists': float(pgw.get('expected_assists') or 0.0),
            'fixtures': fixtures,
        }


_PUBLISHED_CACHE = {'at': 0.0, 'inputs': None, 'edition': None}


def clear_published_cache():
    _PUBLISHED_CACHE['at'] = 0.0
    _PUBLISHED_CACHE['inputs'] = None
    _PUBLISHED_CACHE['edition'] = None


def current_candidate(bootstrap, fixtures, *, now=None):
    """Canonical edition reader with pure-stdlib verified-table fallback when numpy/pin is absent."""
    import time as _time
    now = now or datetime.now(timezone.utc)
    if _PUBLISHED_CACHE['edition'] is not None and (_time.time() - _PUBLISHED_CACHE['at']) < 600:
        return _PUBLISHED_CACHE['edition']
    try:
        inputs = fetch_inputs(include_archive=False)
        forecast = inputs['forecast']
        receipt = inputs['forecast_receipt']
        source_ref = inputs['source_ref']
        try:
            _verified_engine(source_ref)
        except (EditionUnavailable, ImportError) as eng_exc:
            if isinstance(eng_exc, EditionUnavailable) and eng_exc.code != 'ENGINE_INVALID':
                raise
            doc, gw = _forecast_document(forecast, receipt, source_ref, bootstrap, now)
            deadline = next((e['deadline_time'] for e in bootstrap['events'] if e['id'] == gw), doc['metadata'].get('target_deadline', ''))
            changed = frozenset()
            if receipt.get('planning_history') is True:
                replay = doc['planning_history']
                if deadline != next((e['deadline_time'] for e in replay['bootstrap']['events'] if e['id'] == gw), deadline):
                    raise EditionUnavailable('Official planning deadline changed', code='STALE_EDITION', source_ref=source_ref)
                changed = _check_replay_identity(replay, bootstrap, fixtures, gw, source_ref)
            bank = _PublishedEditionBank(doc, receipt, bootstrap, fixtures)
            edition = CandidateEdition(
                bank,
                source_ref,
                receipt['calculated_at'],
                deadline,
                {int(p['id']): p for p in bootstrap['elements']},
                changed,
                {int(f['id']): f for f in fixtures},
            )
            _PUBLISHED_CACHE.update(at=_time.time(), inputs=inputs, edition=edition)
            return edition
        full_inputs = fetch_inputs(include_archive=True)
        edition = open_candidate(**full_inputs, bootstrap=bootstrap, fixtures=fixtures, now=now)
        _PUBLISHED_CACHE.update(at=_time.time(), inputs=full_inputs, edition=edition)
        return edition
    except (OSError, KeyError, ValueError, TypeError, OverflowError, ImportError) as exc:
        raise EditionUnavailable('Vortex FPL Data candidate unavailable') from exc
