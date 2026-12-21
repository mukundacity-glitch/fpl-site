import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from site_fdr import FDRUnavailable, SOURCE, load_rows, validated_rows
from FPL_VORTEX_9_1_0 import fixture_index
from vortex_math_bridge import EditionUnavailable, SOURCE_NAME


class _StubEdition:
    def __init__(self, source_ref="test-v5"):
        self.gameweek = 12
        self.source_ref = source_ref

    def team_rows(self, tid, gw):
        if gw != 12:
            return []
        if tid == 1:
            return [{
                "fixture_id": 99,
                "opponent_id": 2,
                "home": True,
                "attack_fdr": 2,
                "defence_fdr": 4,
                "overall_fdr": 3,
                "projected_goals": 1.7,
                "clean_sheet_probability": 0.3,
                "odds": {"home_win_probability": 0.48, "draw_probability": 0.27, "away_win_probability": 0.25},
            }]
        if tid == 2:
            return [{
                "fixture_id": 99,
                "opponent_id": 1,
                "home": False,
                "attack_fdr": 4,
                "defence_fdr": 2,
                "overall_fdr": 3,
                "projected_goals": 1.1,
                "clean_sheet_probability": 0.22,
                "odds": {"home_win_probability": 0.48, "draw_probability": 0.27, "away_win_probability": 0.25},
            }]
        return []


class FDRIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        stamp = self.now.isoformat()
        kickoff = (self.now + timedelta(days=1)).isoformat()
        self.teams = {1: {"id": 1, "code": 11, "short_name": "AAA"}, 2: {"id": 2, "code": 22, "short_name": "BBB"}}
        self.fx = [{
            "id": 99,
            "event": 12,
            "team_h": 1,
            "team_a": 2,
            "team_h_difficulty": 4,
            "team_a_difficulty": 2,
            "kickoff_time": kickoff,
            "finished": False,
            "started": False,
        }]
        self.payload = {
            "execution_mode": "live",
            "stale": False,
            "as_of_utc": stamp,
            "prediction_as_of_utc": stamp,
            "generated_at_utc": stamp,
            "teams": list(self.teams.values()),
            "rows": [],
        }
        for tid, oid, venue, att, deff in [(1, 2, "H", 2, 4), (2, 1, "A", 4, 2)]:
            self.payload["rows"].append({
                "fixture_id": 99,
                "gameweek": 12,
                "team_id": tid,
                "opponent_id": oid,
                "venue": venue,
                "kickoff": kickoff,
                "status": "current research forecast",
                "finished": False,
                "started": False,
                "attack_fdr": att,
                "defence_fdr": deff,
                "overall_fdr": 3,
                "projected_goals": 1.7,
                "cs_probability": 0.3,
            })

    def test_matches_both_sides(self):
        rows = validated_rows(self.payload, self.fx, self.teams, self.now)
        self.assertEqual(rows[(99, 1)]["fdr"], 3)
        self.assertEqual(rows[(99, 1)]["attack_fdr"], 2)
        self.assertEqual(rows[(99, 2)]["defence_fdr"], 2)

    def test_stale_rejected(self):
        self.payload["as_of_utc"] = (self.now - timedelta(hours=13)).isoformat()
        with self.assertRaises(ValueError):
            validated_rows(self.payload, self.fx, self.teams, self.now)

    def test_moved_fixture_rejected(self):
        self.fx[0]["event"] = 13
        self.assertEqual(validated_rows(self.payload, self.fx, self.teams, self.now), {})

    def test_missing_side_rejected(self):
        self.payload["rows"].pop()
        self.assertEqual(validated_rows(self.payload, self.fx, self.teams, self.now), {})

    def test_wrong_team_identity_rejected(self):
        self.payload["teams"] = [dict(t) for t in self.payload["teams"]]
        self.payload["teams"][0]["code"] = 999
        with self.assertRaises(ValueError):
            validated_rows(self.payload, self.fx, self.teams, self.now)

    def test_shared_index_and_fallback(self):
        result = fixture_index(self.fx, self.teams, 12, 1, edition=_StubEdition())
        self.assertEqual(result[1][0][0]["fdr"], 3)
        self.assertEqual(result[1][0][0]["attack_fdr"], 2)
        self.assertEqual(result[1][0][0]["source"], SOURCE_NAME)
        with self.assertRaises(EditionUnavailable):
            fixture_index(self.fx, self.teams, 12, 1, edition=None)

        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "forecasts.json"
            path.write_text(json.dumps(self.payload))
            with patch.dict(os.environ, {"VORTEX_FDR_FILE": str(path)}):
                rows = load_rows(self.fx, self.teams)
                self.assertEqual(rows[(99, 1)]["fdr"], 3)
                self.assertEqual(rows[(99, 1)]["source"], SOURCE)
                path.unlink()
                with self.assertRaises(FDRUnavailable):
                    load_rows(self.fx, self.teams)


if __name__ == "__main__":
    unittest.main()
