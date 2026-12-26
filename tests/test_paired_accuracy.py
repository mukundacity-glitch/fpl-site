import gzip
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from scripts.paired_accuracy import paired_scores


class PairedAccuracyTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path = Path(root.name)/'gw01.json.gz'
        self.meta = dict(season='2026-27', start_gameweek=1, target_deadline='2026-08-10T12:00:00Z',
                         calculated_at='2026-08-10T11:30:00Z', forecast_sha256='a'*64)
        self.event = dict(id=1, data_checked=True, deadline_time=self.meta['target_deadline'])
        self.pred = dict(gw=1, players={'1': 2.5, '2': 8, '3': None})
        self.live = dict(elements=[dict(id=i, stats=dict(minutes=0, total_points=0)) for i in (1,2,3)])

    def evaluate(self):
        data = dict(metadata=self.meta, players=[
            dict(gameweek=1, player_id=i, analytical_xpts=1, expected_minutes=20,
                 coverage='pending' if i == 2 else 'complete') for i in (1,2,3)])
        digest = hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        self.path.write_bytes(gzip.compress(json.dumps(dict(payload=data, sha256=digest)).encode()))
        return paired_scores(self.path,'2026-27', self.event, self.pred, self.live)

    def test_matched_only_including_dnp(self):
        scored = self.evaluate()
        self.assertEqual(scored['matched_players'],1)
        self.assertEqual(scored['vortex_mae'],1)
        self.assertEqual(scored['ep_next_mae_same_players'],2.5)
        self.assertEqual(scored['minutes_mae'],20)

    def test_ignore_pending_and_reject_late(self):
        self.event['data_checked'] = False
        self.assertEqual(self.evaluate(), {})
        self.event['data_checked'] = True
        self.meta['calculated_at'] = self.meta['target_deadline']
        with self.assertRaises(ValueError):
            self.evaluate()
