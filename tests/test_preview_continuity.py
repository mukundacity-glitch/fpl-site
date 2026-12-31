import datetime as dt
import os
import unittest
from unittest.mock import patch
from pathlib import Path
import run_vortex as runner

class ForecastContinuity(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime(2026,12,30,22,tzinfo=dt.timezone.utc)
        self.boot={"elements":[{"id":i} for i in range(1,696)],"events":[{"id":19,"deadline_time":"2027-01-01T18:30:00Z"}]}
        self.receipt={"rows":{"player_horizon":692},"forecast_sha256":"a"*64,"schema_version":1,"through_gameweek":38,"start_gameweek":19,"calculated_at":"2026-12-30T19:38:00Z","target_deadline":"2027-01-01T18:30:00Z","season":"2026-27"}
    def hint(self):
        return runner._preview_receipt_hint(self.receipt,self.boot,now=self.now)
    def test_mismatched_publication_never_eligible(self):
        self.assertEqual(self.hint()["code"],"ROSTER_CHANGED")
        self.assertEqual(self.hint()["official_players"],695)
    def test_matching_hint_is_not_a_forecast(self):
        self.receipt["rows"]["player_horizon"]=695
        self.assertEqual(self.hint()["status"],"eligible")
        self.assertNotIn("players",self.hint())
    def test_wrong_gameweek(self):
        self.receipt["start_gameweek"]=18
        self.assertEqual(self.hint()["code"],"GAMEWEEK_CHANGED")
    def test_expired_or_future(self):
        self.receipt["rows"]["player_horizon"]=695
        for timestamp in ["2026-12-30T01:00:00Z","2026-12-30T23:00:00Z"]:
            self.receipt["calculated_at"]=timestamp
            self.assertEqual(self.hint()["code"],"STALE_EDITION")
    def test_duplicate_id(self):
        self.boot["elements"].append({"id":1})
        with self.assertRaises(ValueError):self.hint()
    def test_invalid_digest(self):
        self.receipt["forecast_sha256"]="fake"
        with self.assertRaises(ValueError):self.hint()
    def test_auth_before_root_cache_and_status(self):
        env={"REQUEST_METHOD":"GET","PATH_INFO":"/api/preview-forecast-status","QUERY_STRING":""}
        statuses=[]
        with patch.object(runner,"_LOCAL_PREVIEW_AUTH",None),patch.dict(os.environ,{"VORTEX_PREVIEW_PASSWORD":"x"*32}),patch.object(runner,"_preview_forecast_status") as fetch:
            list(runner.observed_app(env,lambda status,headers:statuses.append(status)))
            self.assertTrue(statuses[0].startswith("401"))
            fetch.assert_not_called()
    def test_health_has_no_forecast_dependency(self):
        statuses=[]
        with patch.object(runner,"_preview_forecast_status",side_effect=AssertionError("expensive")):
            body=b"".join(runner.observed_app({"REQUEST_METHOD":"GET","PATH_INFO":"/api/preview-health"},lambda status,headers:statuses.append(status)))
        self.assertTrue(statuses[0].startswith("200"))
        self.assertIn(b"liveness",body)
    def test_styles_loaded_after_previous_layer(self):
        html=runner._inject_upgrade_layer(b"<html><head></head><body></body></html>").decode()
        self.assertIn("/premium-readability.css?v=1",html)
        self.assertGreater(html.index("/premium-readability.css?v=1"),html.index("/design-system.css"))
        self.assertIn("VORTEX preview: official workspace",html)

if __name__=="__main__":unittest.main()
