"""Check planner choices through the same API used by Optimize."""
import asyncio
import unittest
from unittest.mock import AsyncMock, patch
import FPL_VORTEX_9_1_0 as app
import vortex_agent as va
from test_ev_multiplan import _build_fixture_pool


class Advice(unittest.TestCase):
    def setUp(self):
        self.squad, self.pool = _build_fixture_pool()
        self.ids = [p['id'] for p in self.squad]

    def api(self, used=None, ft=1, **cfg):
        with patch.object(app, 'planner_source_pool', new_callable=AsyncMock,
                          return_value=(self.pool, 17, 5, {})):
            return asyncio.run(app.planner_paths(dict(
                ids=self.ids, bank=0, horizon=5, free_transfers=ft, used=used,
                custom_solver=dict(solver_mode='ev', **cfg))))

    def test_unknown_chip_history_never_assumed_unused(self):
        r = self.api(auto_chips=True)
        self.assertEqual(r['decision']['chip_status'], 'history_missing')
        self.assertEqual(r['decision']['chip_events'], [])

    def test_official_history_and_both_chip_pools(self):
        used = [dict(name='freehit', event=9), dict(name='wildcard', event=10)]
        r = self.api(used=used, auto_chips=True)
        d = r['decision']
        self.assertEqual(d['chip_status'], 'auto')
        self.assertIsNotNone(d['vs_no_chips'])
        self.assertGreaterEqual(d['vs_no_chips']['objective_gain'], 0)
        weeks = [e['gw'] for e in d['chip_events']]
        self.assertEqual(len(set(weeks)), len(weeks))
        self.assertFalse(any(e['gw'] <= 19 and e['chip'] in ('FH', 'WC') for e in d['chip_events']))

    def test_repeated_chip_type_survives_boundary(self):
        events = [dict(chip='TC',gw=19,gain=6), dict(chip='TC',gw=20,gain=7)]
        with patch.object(va, 'solve_joint_chip_sequence', return_value=dict(chip_events=events)):
            r = self.api(used=[], auto_chips=True)
        self.assertEqual(r['decision']['chip_events'], [dict(chip='TC',gw=19),dict(chip='TC',gw=20)])

    def test_rolling_keeps_future_chips_and_no_hit_cover(self):
        events = [dict(chip='BB',gw=17,gain=8), dict(chip='TC',gw=18,gain=7)]
        with patch.object(va, 'solve_joint_chip_sequence', return_value=dict(chip_events=events)):
            r = self.api(used=[], auto_chips=True, ft=0)
        roll = next(p for p in r['paths'] if p.get('is_roll'))
        self.assertEqual(roll['weeks'][1]['active_chip'], 'TC')
        self.assertEqual(r['solver_revision'], 'vortex-counted-v2')
        self.assertEqual(r['decision']['vs_no_hit_now']['chip'], 'BB')

    def test_invalid_or_used_manual_chip(self):
        for cp in ({'BB':18, 'TC':18}, {'FH':22}, {'BB':17}):
            with self.subTest(cp=cp), self.assertRaises(ValueError):
                self.api(used=[dict(name='bboost', event=3)], chip_plan=cp)

    def test_fh_preserves_bank_squad_and_transfers(self):
        p = self.api(used=[], ft=3, chip_plan={'FH':17})['paths'][1]
        self.assertEqual(p['weeks'][0]['ft_after'],3)
        self.assertEqual(p['weeks'][0]['hits'],0)
        before = set(self.ids)
        for m in p['weeks'][1]['transfers']:
            before.remove(m['out_id'])
            before.add(m['in_id'])
        self.assertEqual(before, {q['id'] for q in p['weeks'][1]['all_players']})

    def test_paid_moves_show_net_gain_over_free_alternative(self):
        r = self.api(ft=0, max_hits=1)
        d = r['decision']
        self.assertEqual(d['opening_hit_cost'], 4)
        self.assertEqual(d['verdict'], 'HIT')
        self.assertEqual(d['vs_no_hit_now']['net_gain'], d['net_points_vs_roll'])
        best = r['paths'][1]
        self.assertAlmostEqual(best['gross_score'] - best['horizon_score'], best['hits'] * 4)
        self.assertEqual(self.api(ft=0, max_hits=0)['decision']['verdict'], 'ROLL')

    def test_free_hits_cannot_be_consecutive(self):
        # Make GWs 19 and 20 the only attractive free hits.
        options = {wi: dict(score=1000 if wi in (2,3) else 0, gain=900 if wi in (2,3) else 0,
                            players=[], player_ids=[]) for wi in range(5)}
        res = va.solve_joint_chip_sequence(self.pool, self.ids, 0, horizon=5, precomputed_fh=options,
            used=dict(BB=[], TC=[], WC=[5,21], FH=[]))
        self.assertEqual(sum(e['chip']=='FH' for e in res['chip_events']),1)
