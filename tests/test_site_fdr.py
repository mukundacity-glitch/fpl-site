import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

from site_fdr import validated_rows, SOURCE, FDRUnavailable
from FPL_VORTEX_9_1_0 import fixture_index

class FDRIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        stamp = self.now.isoformat()
        kickoff = (self.now + timedelta(days=1)).isoformat()
        self.teams = {1: {"id":1,"code":11,"short_name":"AAA"},2: {"id":2,"code":22,"short_name":"BBB"}}
        self.fx = [{"id":99,"event":12,"team_h":1,"team_a":2,"team_h_difficulty":4,
                    "team_a_difficulty":2,"kickoff_time":kickoff,"finished":False,"started":False}]
        self.payload = {"execution_mode":"live","stale":False,"as_of_utc":stamp,
                        "prediction_as_of_utc":stamp,"generated_at_utc":stamp,
                        "teams":list(self.teams.values()),"rows":[]}
        for tid,oid,venue,att,deff in [(1,2,"H",2,4),(2,1,"A",4,2)]:
            self.payload["rows"].append({"fixture_id":99,"gameweek":12,"team_id":tid,
                "opponent_id":oid,"venue":venue,"kickoff":kickoff,"status":"current research forecast",
                "finished":False,"started":False,"attack_fdr":att,"defence_fdr":deff,
                "overall_fdr":3,"projected_goals":1.7,"cs_probability":0.3})
    def test_rate_limit_reuses_only_fresh_matching_data(self):
        from site_fdr import load_rows
        with patch.dict(os.environ, {"VORTEX_FDR_FILE": ""}), \
             patch("site_fdr._last_feed", None), patch("site_fdr._retry_at", 0), \
             patch("site_fdr.time.monotonic", side_effect=[1, 65, 66, 67]), \
             patch("site_fdr._download_feed", side_effect=[self.payload, OSError()]) as fetch:
            self.assertEqual(len(load_rows(self.fx, self.teams)), 2)
            self.assertEqual(len(load_rows(self.fx, self.teams)), 2)
            self.assertFalse(load_rows([dict(self.fx[0], event=13)], self.teams))
            self.payload["as_of_utc"] = (self.now - timedelta(hours=13)).isoformat()
            with self.assertRaises(FDRUnavailable):
                load_rows(self.fx, self.teams)
            self.assertEqual(fetch.call_count, 2)

    def test_expired_private_feed_rejected(self):
        from site_fdr import load_rows
        old = dict(self.payload, as_of_utc=(self.now-timedelta(hours=13)).isoformat())
        with patch.dict(os.environ, {"VORTEX_FDR_FILE": ""}), \
             patch("site_fdr._last_feed", None), patch("site_fdr._retry_at", 0), \
             patch("site_fdr._download_feed", return_value=old) as fetch:
            with self.assertRaises(FDRUnavailable):
                load_rows(self.fx, self.teams)
            fetch.assert_called_once_with()

    def test_private_feed_uses_scoped_authorization(self):
        from site_fdr import _download_feed, FEED_URL, TOKEN_ENV, _NoRedirect
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(self.payload).encode()
        with patch.dict(os.environ, {TOKEN_ENV: "test-only-token"}), \
             patch("site_fdr.build_opener") as opener:
            opener.return_value.open.return_value = response
            self.assertEqual(_download_feed(), self.payload)
            req = opener.return_value.open.call_args.args[0]
            self.assertEqual(req.full_url, FEED_URL)
            self.assertEqual(req.get_header("Authorization"), "Bearer test-only-token")
            self.assertEqual(req.get_header("Accept"), "application/vnd.github.raw+json")
            self.assertIsInstance(opener.call_args.args[0], _NoRedirect)
            self.assertIsNone(_NoRedirect().redirect_request(req, None, 302, "", {}, "https://example.invalid/"))
            response.__enter__.return_value.read.assert_called_once_with(2_000_001)

    def test_missing_token_never_makes_unauthenticated_request(self):
        from site_fdr import _download_feed, TOKEN_ENV
        with patch.dict(os.environ, {TOKEN_ENV: ""}), patch("site_fdr.build_opener") as opener:
            with self.assertRaises(ValueError):
                _download_feed()
            opener.assert_not_called()

    def test_private_feed_size_limit(self):
        from site_fdr import _download_feed, TOKEN_ENV
        with patch.dict(os.environ, {TOKEN_ENV: "test-only-token"}), patch("site_fdr.build_opener") as opener:
            opener.return_value.open.return_value.__enter__.return_value.read.return_value = b"x" * 2_000_001
            with self.assertRaises(ValueError):
                _download_feed()

    def test_failed_refresh_does_not_replace_valid_cache(self):
        from site_fdr import load_rows
        invalid = dict(self.payload, stale=True)
        with patch.dict(os.environ, {"VORTEX_FDR_FILE": ""}), \
             patch("site_fdr._last_feed", None), patch("site_fdr._retry_at", 0), \
             patch("site_fdr.time.monotonic", side_effect=[1, 65]), \
             patch("site_fdr._download_feed", side_effect=[self.payload, invalid]):
            self.assertEqual(len(load_rows(self.fx, self.teams)), 2)
            self.assertEqual(len(load_rows(self.fx, self.teams)), 2)

    def test_matches_both_sides(self):
        rows=validated_rows(self.payload,self.fx,self.teams,self.now)
        self.assertEqual(rows[(99,1)]["fdr"],3)
        self.assertEqual(rows[(99,1)]["attack_fdr"],2)
        self.assertEqual(rows[(99,2)]["defence_fdr"],2)
    def test_stale_rejected(self):
        self.payload["as_of_utc"]=(self.now-timedelta(hours=13)).isoformat()
        with self.assertRaises(ValueError):
            validated_rows(self.payload,self.fx,self.teams,self.now)
    def test_moved_fixture_rejected(self):
        self.fx[0]["event"]=13
        self.assertEqual(validated_rows(self.payload,self.fx,self.teams,self.now),{})
    def test_missing_side_rejected(self):
        self.payload["rows"].pop()
        self.assertEqual(validated_rows(self.payload,self.fx,self.teams,self.now),{})
    def test_wrong_team_identity_rejected(self):
        self.payload["teams"]=[dict(t) for t in self.payload["teams"]]
        self.payload["teams"][0]["code"]=999
        with self.assertRaises(ValueError):
            validated_rows(self.payload,self.fx,self.teams,self.now)
    def test_shared_index_rejects_missing_canonical_feed(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"forecasts.json"
            path.write_text(json.dumps(self.payload))
            with patch.dict(os.environ,{"VORTEX_FDR_FILE":str(path)}):
                result=fixture_index(self.fx,self.teams,12,2)
                self.assertEqual(result[1][0][0]["fdr"],3)
                self.assertEqual(result[1][0][0]["attack_fdr"],2)
                self.assertEqual(result[1][0][0]["source"],SOURCE)
                path.unlink()
                with self.assertRaises(FDRUnavailable):
                    fixture_index(self.fx,self.teams,12,2)
if __name__ == "__main__":
    unittest.main()
