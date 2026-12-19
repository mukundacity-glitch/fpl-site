"""Opt-in candidate parity gate against the immutable Vortex Math GW16 fixture.

Not part of deployed forecasts. In migration CI, provide the pinned source
checkout through VORTEX_CANDIDATE_FIXTURES and install the exact ENGINE_COMMIT.
"""
from datetime import datetime, timedelta
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
from math import isclose
import unittest

from vortex_math_bridge import open_candidate, open_team_edition, EditionUnavailable, fetch_inputs, REPOSITORY

FIXTURES = os.environ.get('VORTEX_CANDIDATE_FIXTURES')


class TransportTests(unittest.TestCase):
    def test_immutable_ref(self):
        calls=[]; sha='a'*40
        def fetch(url, limit):
            calls.append(url)
            if '/git/ref/' in url:
                return json.dumps({'ref':'refs/heads/main','object':{'sha':sha,'type':'commit'}}).encode()
            if url.endswith('.json'):
                return b'{}'
            return b'gzip'
        values=fetch_inputs(fetch)
        self.assertEqual(values['source_ref'],sha)
        self.assertEqual(len(calls),5)
        self.assertTrue(all('/'+sha+'/' in x for x in calls[1:]))
        self.assertTrue(all(REPOSITORY in x for x in calls))
        calls.clear()
        team_inputs=fetch_inputs(fetch, include_archive=False)
        self.assertEqual(set(team_inputs),{'source_ref','forecast','forecast_receipt'})
        self.assertEqual(len(calls),3)


@unittest.skipUnless(FIXTURES, 'Run the pinned candidate parity job before enabling this migration')
class CandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root=Path(FIXTURES)
        archive=(root/'independent_data/archive/latest.json.gz').read_bytes()
        doc=json.loads(gzip.decompress(archive))
        cls.inputs=dict(archive=archive,
                        archive_receipt=json.loads((root/'independent_data/archive/status.json').read_bytes()),
                        forecast=(root/'exports/metrics_current/current-predictions.json.gz').read_bytes(),
                        forecast_receipt=json.loads((root/'exports/metrics_current/receipt.json').read_bytes()),
                        source_ref='1f1b4d1d93526e71b0f4cff01a5e242b2757afc5',
                        bootstrap=doc['bootstrap'], fixtures=doc['fixtures'],
                        now=datetime.fromisoformat('2026-12-18T15:55:00+00:00'))
        cls.edition=open_candidate(**cls.inputs)

    def test_all_players_fixtures_and_horizons_match_canonical_bank(self):
        count=0
        for pid in self.edition.bank.player_ids:
            for gw in range(16,39):
                result=self.edition.project(pid,gw)
                direct=self.edition.bank.player(pid,gw)
                self.assertEqual(result['coverage'], direct['coverage'])
                for k in ('xpts','xmins','expected_goals','expected_assists'):
                    self.assertEqual(result[k], direct[k])
                self.assertEqual([x['fixture_id'] for x in result['fixtures']],
                                 [x['fixture_id'] for x in direct['fixtures']])
                if result['coverage']=='complete':
                    self.assertTrue(isclose(result['xpts'],sum(f['xpts'] for f in result['fixtures']),abs_tol=1e-9))
                count+=1
        self.assertEqual(count,15709)

    def test_team_rows(self):
        all_sides=0
        for team in self.inputs['bootstrap']['teams']:
            for week in range(16,39):
                rows=self.edition.team_rows(team['id'],week)
                direct=self.edition.bank.team(team['id'],week)
                for r,d in zip(rows,direct):
                    for k in ('fixture_id','attack_fdr','defence_fdr','overall_fdr','projected_goals','clean_sheet_probability'):
                        self.assertEqual(r[k],d[k])
                    self.assertIn(r['opponent_id'],range(1,21))
                all_sides += len(rows)
        self.assertEqual(all_sides,460)

    def test_team_forecasts_remain_available_without_settled_player_archive(self):
        inputs = {k: v for k, v in self.inputs.items() if k not in ('archive', 'archive_receipt')}
        teams = open_team_edition(**inputs)
        for t in self.inputs['bootstrap']['teams']:
            for gw in range(16, 39):
                self.assertEqual(list(teams.team_rows(t['id'], gw)), self.edition.team_rows(t['id'], gw))
        lagged = dict(self.inputs['archive_receipt'], through_gameweek=14, next_gameweek=15)
        with self.assertRaises(EditionUnavailable) as result:
            open_candidate(**{**self.inputs, 'archive_receipt': lagged})
        self.assertEqual(result.exception.code, 'HISTORY_PENDING')

    def test_team_forecast_rejects_mismatched_schedule_or_receipt(self):
        inputs = {k: v for k, v in self.inputs.items() if k not in ('archive', 'archive_receipt')}
        changed = [dict(f, kickoff_time='2026-12-25T12:00:00Z') if f['event']==16 else f for f in inputs['fixtures']]
        with self.assertRaises(EditionUnavailable) as result:
            open_team_edition(**{**inputs, 'fixtures': changed})
        self.assertEqual(result.exception.code, 'FIXTURE_CHANGED')
        with self.assertRaises(EditionUnavailable) as result:
            open_team_edition(**{**inputs, 'forecast_receipt': dict(inputs['forecast_receipt'],forecast_sha256='a'*64)})
        self.assertEqual(result.exception.code, 'RECEIPT_INVALID')

    def test_provisional_archive_blocks_player_replay_without_marking_team_data_unavailable(self):
        original = self.inputs['archive_receipt']
        for pending in ([151, 154], []):
            with self.subTest(pending=pending):
                doc = json.loads(gzip.decompress(self.inputs['archive']))
                doc['review_confirmed'] = False
                doc['period'] = dict(doc.get('period', {}), provisional=True, pending_fixture_ids=pending)
                archive = gzip.compress(json.dumps(doc).encode())
                receipt = dict(original, review_complete=not pending, pending_fixture_ids=pending,
                               sha256=sha256(archive).hexdigest())
                inputs = dict(self.inputs, archive=archive, archive_receipt=receipt)
                with self.assertRaises(EditionUnavailable) as blocked:
                    open_candidate(**inputs)
                self.assertEqual(blocked.exception.code, 'HISTORY_PENDING')
                self.assertIn('wait for official settlement', blocked.exception.diagnostic['action'])
                with self.assertRaises(EditionUnavailable) as corrupt:
                    open_candidate(**dict(inputs, archive_receipt=dict(receipt, sha256='0'*64)))
                self.assertEqual(corrupt.exception.code, 'RECEIPT_INVALID')
                with self.assertRaises(EditionUnavailable) as disagree:
                    open_candidate(**dict(inputs, archive_receipt=dict(receipt, pending_fixture_ids=[160])))
                self.assertEqual(disagree.exception.code, 'RECEIPT_INVALID')

    def test_manual_scenario_and_unavailable(self):
        default=self.edition.project(1,16)
        zero=self.edition.project(1,16,minutes_override=0)
        self.assertEqual((zero['xpts'],zero['xmins'],zero['scenario']),(0,0,'manual_minutes'))
        self.assertEqual(self.edition.project(1,16),default)
        invalid=self.edition.project(1,16,minutes_override=91)
        self.assertEqual(invalid['coverage'],'pending')
        self.assertIsNone(invalid['xpts'])
        self.assertEqual(invalid['diagnostics'][0]['code'],'INVALID_METRIC')

    def test_bad_provenance_stale_and_fixture_identity(self):
        variants=[
            dict(archive_receipt={**self.inputs['archive_receipt'],'sha256':'0'*64}),
            dict(forecast_receipt={**self.inputs['forecast_receipt'],'run_id':'different'}),
            dict(now=self.inputs['now']+timedelta(hours=13)),
            dict(fixtures=[dict(f,kickoff_time='2026-12-25T12:00:00Z') if f['event']==16 else f for f in self.inputs['fixtures']]),
        ]
        for change in variants:
            with self.subTest(keys=list(change)),self.assertRaises(EditionUnavailable):
                open_candidate(**{**self.inputs,**change})

    def test_provider_mismatch_has_actionable_diagnostic(self):
        receipt=dict(self.inputs['archive_receipt'],source_commit='f'*40)
        with self.assertRaises(EditionUnavailable) as failure:
            open_candidate(**{**self.inputs,'archive_receipt':receipt})
        self.assertEqual(failure.exception.code,'PROVIDER_MISMATCH')
        self.assertIn('different provider commits',failure.exception.diagnostic['reason'])
        self.assertEqual(failure.exception.diagnostic['source_ref'],self.inputs['source_ref'])

    def test_changed_availability_is_partial_not_legacy_fallback(self):
        boot=dict(self.inputs['bootstrap'])
        boot['elements']=[dict(p,status='i' if p['status']!='i' else 'a') if p['id']==1 else p for p in boot['elements']]
        edition=open_candidate(**{**self.inputs,'bootstrap':boot})
        row=edition.project(1,16)
        self.assertEqual(row['coverage'],'pending')
        self.assertIsNone(row['xpts'])
        self.assertEqual(row['diagnostics'][0]['code'],'STALE_EDITION')
        self.assertEqual(edition.project(2,16),self.edition.project(2,16))


if __name__=='__main__':
    unittest.main()
