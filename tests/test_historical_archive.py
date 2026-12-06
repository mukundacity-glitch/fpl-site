import json
import sqlite3
import unittest
from pathlib import Path
from unittest.mock import patch

import historical_archive as archive


class HistoricalArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Use the actual recovered repository archives, not synthetic data.
        with patch("urllib.request.urlopen", side_effect=AssertionError("Network forbidden")):
            cls.db, cls.report = archive.build_database()

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def test_source_integrity_and_original_model_coverage(self):
        self.assertGreaterEqual(self.report["files"], 86)
        self.assertEqual(len(self.report["checksums"]), self.report["files"])
        self.assertTrue(all(len(h) == 64 for h in self.report["checksums"].values()))
        self.assertEqual(self.db.execute("SELECT count(*) FROM prediction WHERE family='phase12'").fetchone()[0], 675)
        self.assertEqual(self.db.execute("SELECT count(*) FROM fdr_archive").fetchone()[0], 260)
        self.assertEqual(self.db.execute("SELECT count(*) FROM fixture_archive").fetchone()[0], 380)
        self.assertGreater(self.report["counts"]["actual_player"], 0)
        self.assertGreaterEqual(self.report["counts"]["match_result"], 3040)
        self.assertEqual(self.report["unmapped_provider_gameweeks"], 92)
        self.assertEqual(self.db.execute("SELECT count(*) FROM match_result WHERE season='2019-20' AND gw IS NULL AND source_gameweek BETWEEN 39 AND 47").fetchone()[0], 92)

    def test_authentic_mean_missing_values_and_coverage(self):
        result = archive.historical_average(self.db, "2026-27", 15)
        self.assertEqual(result["available_gameweeks"], [13])
        self.assertEqual(result["expected_gameweeks"], 14)
        self.assertEqual(len(result["players"]), 675)
        self.assertEqual(sum(r["sample_count"] for r in result["players"].values()), 632)
        self.assertEqual(sum(r["avg"] is None for r in result["players"].values()), 43)
        seed = json.loads((archive.ROOT / archive.PREFIX / "2026-27/phase12/gw13/player_gameweek_forecast.json").read_text())
        for player in seed:
            r = result["players"][f"{player['player_id']}:{player['player_code']}"]
            self.assertEqual(r["avg"], player["gameweek_expected_points"])
            self.assertEqual(r["missing_count"], 14 - r["sample_count"])

    def test_no_future_or_cross_season_leakage(self):
        self.assertEqual(archive.historical_average(self.db, "2025-26", 15)["players"], {})
        self.assertEqual(archive.historical_average(self.db, "2026-27", 13)["players"], {})
        with self.assertRaises(ValueError):
            archive.historical_average(self.db, "2026-28", 15)
        with self.assertRaises(ValueError):
            archive.historical_average(self.db, "2026-27", 40)

    def test_latest_whole_snapshot_not_double_weighted(self):
        db = sqlite3.connect(":memory:")
        archive.schema(db)
        db.execute("INSERT INTO completed_week VALUES ('2026-27',1,'2026-08-21T17:30:00+00:00')")
        base = ("2026-27", 1, "phase12", archive.ADVANCED_MODEL)
        deadline = "2026-08-21T17:30:00+00:00"
        archive.store_predictions(db, (*base, "earlier", "2026-08-21T11:00:00+00:00", deadline, "old", "research_only"),
                                  [(1, 10, 7, 90), (2, 20, 4, 50)])
        archive.store_predictions(db, (*base, "later", "2026-08-21T12:00:00+00:00", deadline, "new", "research_only"),
                                  [(1, 10, 3, 80), (2, 20, None, 0)])
        result = archive.historical_average(db, "2026-27", 2)
        self.assertEqual(result["players"]["1:10"]["avg"], 3)
        self.assertIsNone(result["players"]["2:20"]["avg"])
        self.assertEqual(result["players"]["1:10"]["sample_count"], 1)
        with self.assertRaises(ValueError):
            archive.store_predictions(db, (*base, "late", deadline, deadline, "late", "research_only"), [(1, 10, 9, 90)])
        with self.assertRaises(sqlite3.IntegrityError):
            archive.store_predictions(db, (*base, "later", "2026-08-21T12:00:00+00:00", deadline, "new", "research_only"), [(1, 10, 3, 80)])
        db.close()

    def test_append_rejects_original_overwrite_without_network(self):
        from scripts.refresh_historical_archive import append, index_entry
        import tempfile
        from shutil import copytree
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            copytree(archive.ROOT / archive.PREFIX, root / archive.PREFIX)
            original = (root / archive.PREFIX / "source_index.json").read_bytes()
            index = json.loads(original)
            e = index["entries"][0]
            raw = b"not the original"
            modified = index_entry(e["path"], raw, e["source_repository"], e["source_commit"], e["source_path"], e["kind"])
            with self.assertRaises(ValueError):
                append(root, [(modified, raw)])
            self.assertEqual((root / archive.PREFIX / "source_index.json").read_bytes(), original)
            self.assertEqual(archive.git_blob_sha((root / e["path"]).read_bytes()), e["git_blob_sha"])

    def test_checksum_tampering_and_naive_timestamps_rejected(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / archive.PREFIX / "tampered.json"
            p.parent.mkdir(parents=True)
            p.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                archive.verified_bytes(d, {"path": archive.PREFIX + "tampered.json", "git_blob_sha": archive.git_blob_sha(b"original")})
        with self.assertRaises(ValueError):
            archive.instant("2026-12-01T18:30:00")

    def test_model_families_remain_separate(self):
        versions = self.report["model_coverage"]
        self.assertTrue(any(r["family"] == "typescript" for r in versions))
        # Same date/model at the boundary of two gameweeks is not a duplicate.
        self.assertEqual(self.db.execute("SELECT count(*) FROM snapshot WHERE family='typescript'").fetchone()[0], 41)
        self.assertEqual(self.report["quarantined"], [])
        self.assertEqual(self.db.execute("SELECT count(DISTINCT gw) FROM snapshot WHERE family='typescript'").fetchone()[0], 6)
        self.assertTrue(any(r["family"] == "phase12" for r in versions))
        for row in self.db.execute("SELECT family,version FROM snapshot"):
            self.assertEqual(row[0] == "typescript", row[1].startswith("typescript-mechanistic-"))
