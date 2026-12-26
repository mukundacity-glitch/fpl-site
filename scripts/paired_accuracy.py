"""Compare a frozen Vortex edition with the same players in the FPL snapshot."""
import gzip
import hashlib
import json
import math
from datetime import datetime
from statistics import fmean


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def paired_scores(path, season, event, prediction, live):
    if not path.is_file() or not event.get('data_checked'):
        return {}
    archive = json.loads(gzip.decompress(path.read_bytes()))
    data = archive['payload']
    raw = json.dumps(data, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    if hashlib.sha256(raw).hexdigest() != archive['sha256']:
        raise ValueError('Forecast archive checksum mismatch')
    meta = data['metadata']
    deadline = datetime.fromisoformat(event['deadline_time'].replace('Z', '+00:00'))
    gw = event['id']
    if (meta['season'] != season or meta['start_gameweek'] != gw or prediction['gw'] != gw
            or datetime.fromisoformat(meta['target_deadline'].replace('Z', '+00:00')) != deadline
            or datetime.fromisoformat(meta['calculated_at']) >= deadline):
        raise ValueError('Forecast is not from the matching pre-deadline edition')
    if prediction.get('generated') and datetime.fromisoformat(prediction['generated']) >= deadline:
        raise ValueError('Late FPL snapshot')
    actual = {p['id']: p['stats'] for p in live['elements']}
    seen, errors, baseline, minutes = set(), [], [], []
    for row in data['players']:
        if row['gameweek'] != gw or row['coverage'] == 'pending':
            continue
        pid = row['player_id']
        if pid in seen:
            raise ValueError('Duplicate player projection')
        seen.add(pid)
        real = actual.get(pid, {})
        points = real.get('total_points')
        ep = prediction['players'].get(str(pid))
        xp = row['analytical_xpts']
        if all(map(number, (points, ep, xp))):
            errors.append(abs(points - xp))
            baseline.append(abs(points - ep))
            if number(row['expected_minutes']) and number(real.get('minutes')):
                minutes.append(abs(row['expected_minutes'] - real['minutes']))
    if not errors:
        return {}
    return dict(vortex_mae=round(fmean(errors), 4), ep_next_mae_same_players=round(fmean(baseline), 4),
                matched_players=len(errors), minutes_mae=round(fmean(minutes), 4) if minutes else None,
                minutes_matched=len(minutes), forecast_at=meta['calculated_at'],
                forecast_sha256=meta['forecast_sha256'], ep_next_at=prediction.get('generated') or None)
