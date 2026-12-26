"""Bounded, versioned read of published player and team forecasts."""
import gzip
import unittest

from vortex_math_bridge import ReconciledBank, _uses_reconciled_tables, _decompressed
from vortex_math_site import coherent_minute_events


class ReconciledEditionTests(unittest.TestCase):
    def setUp(self):
        stamp = '2026-08-20T10:00:00Z'
        deadline = '2026-08-21T10:00:00Z'
        kickoff = '2026-08-22T10:00:00Z'
        self.receipt = dict(start_gameweek=2, season='2026-27', calculated_at=stamp,
                            forecast_sha256='a'*64, target_deadline=deadline, planning_history=True,
                            selected_math=dict(player_forecast='VORTEX-V3-LIVE-ROLE-VERIFIED-DEFCON'))
        replay = dict(schema_version=1, next_gameweek=2, source_snapshot_at=stamp, live={'1': {}},
                      bootstrap=dict(elements=[dict(id=7, team=1)],
                                     events=[dict(id=1, data_checked=True), dict(id=2, deadline_time=deadline)]),
                      fixtures=[dict(id=9, event=2, team_h=1, team_a=2, kickoff_time=kickoff,
                                     started=False, finished=False)])
        self.team = dict(gameweek=2, fixture_id=9, home_team_id=1, away_team_id=2,
                         kickoff_time=kickoff, home_win_probability=.5, draw_probability=.3,
                         away_win_probability=.2, home_clean_sheet_probability=.4,
                         away_clean_sheet_probability=.25, model_lambda_home=1.4, model_lambda_away=.8,
                         attack_fdr_home=2, attack_fdr_away=4, defence_fdr_home=3, defence_fdr_away=4,
                         overall_fdr_home=2, overall_fdr_away=4)
        self.week = dict(gameweek=2, player_id=7, team_id=1, coverage='complete', xpts=4, xmins=70)
        fixture = dict(self.week, fixture_id=9, xpts_reconciled=True, defcon_points=.7)
        self.doc = dict(metadata=dict(settled_history_gameweeks=[1]), planning_history=replay,
                        tables=dict(player_gameweek=[self.week], player_fixture=[fixture], team_fixture=[self.team]))

    def bank(self):
        return ReconciledBank(self.doc, self.receipt, 2, None)

    def test_read_preserves_reconciled_total(self):
        self.assertTrue(_uses_reconciled_tables(self.receipt))
        self.assertFalse(_uses_reconciled_tables(dict(self.receipt, selected_math={})))
        bank = self.bank()
        self.assertEqual(bank.team(1, 2)[0]['odds']['home_win_probability'], .5)
        row = bank.player(7, 2)
        self.assertEqual(row['xpts'], 4)
        self.assertTrue(row['fixtures'][0]['adjustments_in_xpts'])

    def test_reject_inconsistent_totals_and_odds(self):
        self.week['xpts'] += .7
        with self.assertRaises(ValueError):
            self.bank().player(7, 2)
        self.team['draw_probability'] = .6
        with self.assertRaises(ValueError):
            self.bank()

    def test_replay_must_be_settled(self):
        self.doc['planning_history']['live']['2'] = {}
        with self.assertRaises(ValueError):
            self.bank()

    def test_bounded_gzip_and_probability_rounding(self):
        with self.assertRaises(ValueError):
            _decompressed(gzip.compress(b'123') + gzip.compress(b'4'), 3)
        row = dict(xmins=35, appearance_probability=.5, sixty_probability=.5000000000000001)
        self.assertTrue(coherent_minute_events(row))
        self.assertFalse(coherent_minute_events(dict(row, sixty_probability=.501)))
