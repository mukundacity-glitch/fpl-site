"""Byte-limit headroom and cold-start recovery for verified FPL Data editions."""
from datetime import datetime, timezone
import gzip
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import vortex_math_bridge as bridge
from vortex_math_bridge import EditionUnavailable


NOW = datetime(2026, 12, 25, 15, 30, tzinfo=timezone.utc)
DEADLINE = "2026-12-26T11:00:00Z"
KICKOFF = "2026-12-26T15:00:00Z"


HEAD = "a" * 40
PRIOR = "b" * 40
LIVE_PHASE2_JSON_BYTES = 129_475_151
LEGACY_JSON_LIMIT = 100_000_000
LEGACY_COMPRESSED_LIMIT = 20_000_000


def _commit_list(*shas):
    return json.dumps([{"sha": sha} for sha in shas]).encode()


def _ref(sha):
    return json.dumps({"ref": "refs/heads/main", "object": {"sha": sha, "type": "commit"}}).encode()


def _receipt(raw, **extra):
    receipt = {
        "schema_version": 1,
        "scope": "verified_live_draft_no_consumer_activation",
        "forecast_sha256": sha256(raw).hexdigest(),
        "season": "2026-27",
        "start_gameweek": 17,
        "through_gameweek": 38,
        "calculated_at": "2026-12-25T14:34:06.926661+00:00",
        "target_deadline": DEADLINE,
        "provider_commit": "7d8f6d2029b9214e6f3009a0c12f40b45f716dac",
        "engine_commit": "a76a415d91d087a77c656cf3ba59ff39dd625295",
        "source_sha256": {"bootstrap-static/": "a" * 64},
        "selected_math": {"player_forecast": "VORTEX-V3"},
        "rows": {},
        "planning_history": False,
    }
    receipt.update(extra)
    return receipt


def edition_bytes():
    tables = {
        "player_gameweek": [{
            "player_id": 1, "team_id": 1, "gameweek": 17, "coverage": "complete",
            "gameweek_expected_points": 4.2, "analytical_xpts": 4.2, "expected_minutes": 82.0,
            "expected_goals": 0.2, "expected_assists": 0.1,
            "minutes_bins": {"0": 0.05, "1-59": 0.10, "60-89": 0.25, "90": 0.60},
            "p_min_0": 0.05, "p_min_1_59": 0.10, "p_min_60_89": 0.25, "p_min_90": 0.60,
            "appearance_any_probability": 0.95, "sixty_any_probability": 0.85,
        }, {
            "player_id": 2, "team_id": 2, "gameweek": 17, "coverage": "complete",
            "gameweek_expected_points": 3.1, "analytical_xpts": 3.1, "expected_minutes": 70.0,
            "expected_goals": 0.2, "expected_assists": 0.1,
            "minutes_bins": {"0": 0.05, "1-59": 0.10, "60-89": 0.25, "90": 0.60},
            "p_min_0": 0.05, "p_min_1_59": 0.10, "p_min_60_89": 0.25, "p_min_90": 0.60,
            "appearance_any_probability": 0.95, "sixty_any_probability": 0.85,
        }],
        "player_fixture": [{
            "player_id": 1, "team_id": 1, "gameweek": 17, "fixture_id": 163,
            "fixture_expected_points": 4.2, "analytical_xpts": 4.2, "expected_minutes": 82.0,
            "expected_goals": 0.2, "expected_assists": 0.1,
            "appearance_probability": 0.95, "sixty_minute_probability": 0.85,
            "appearance_points": 1.9, "goal_points": 0.8, "assist_points": 0.3,
            "clean_sheet_points": 0.2, "save_points": 0.0, "bonus_points": 0.2,
            "defcon_points": 0.1, "negative_event_deductions": -0.05,
            "player_clean_sheet_probability": 0.27, "minutes_confidence": 0.8,
            "xpts_reconciled": True,
            "minutes_bins": {"0": 0.05, "1-59": 0.10, "60-89": 0.25, "90": 0.60},
            "p_min_0": 0.05, "p_min_1_59": 0.10, "p_min_60_89": 0.25, "p_min_90": 0.60,
        }, {
            "player_id": 2, "team_id": 2, "gameweek": 17, "fixture_id": 163,
            "fixture_expected_points": 3.1, "analytical_xpts": 3.1, "expected_minutes": 70.0,
            "expected_goals": 0.2, "expected_assists": 0.1,
            "appearance_probability": 0.95, "sixty_minute_probability": 0.85,
            "appearance_points": 1.9, "goal_points": 0.8, "assist_points": 0.3,
            "clean_sheet_points": 0.2, "save_points": 0.0, "bonus_points": 0.2,
            "defcon_points": 0.1, "negative_event_deductions": -0.05,
            "player_clean_sheet_probability": 0.27, "minutes_confidence": 0.8,
            "xpts_reconciled": True,
            "minutes_bins": {"0": 0.05, "1-59": 0.10, "60-89": 0.25, "90": 0.60},
            "p_min_0": 0.05, "p_min_1_59": 0.10, "p_min_60_89": 0.25, "p_min_90": 0.60,
        }],
        "player_horizon": [{"player_id": 1}, {"player_id": 2}],
        "team_fixture": [{
            "fixture_id": 163, "gameweek": 17, "home_team_id": 1, "away_team_id": 2,
            "kickoff_time": KICKOFF,
            "model_lambda_home": 1.4, "model_lambda_away": 1.1,
            "attack_fdr_home": 2.5, "defence_fdr_home": 3.1, "overall_fdr_home": 2.8,
            "attack_fdr_away": 3.4, "defence_fdr_away": 2.7, "overall_fdr_away": 3.05,
            "home_clean_sheet_probability": 0.33, "away_clean_sheet_probability": 0.25,
            "home_win_probability": 0.45, "draw_probability": 0.27, "away_win_probability": 0.28,
        }],
    }
    doc = {
        "metadata": {
            "scope": "fresh_draft_forecast_no_model_promotion",
            "season": "2026-27",
            "start_gameweek": 17,
            "through_gameweek": 38,
            "calculated_at": "2026-12-25T14:34:06.926661+00:00",
            "target_deadline": DEADLINE,
            "provider_commit": "7d8f6d2029b9214e6f3009a0c12f40b45f716dac",
            "selected_math": {"player_forecast": "VORTEX-V3"},
            "official_source_sha256": {"bootstrap-static/": "a" * 64},
            "settled_history_gameweeks": list(range(1, 17)),
        },
        "tables": tables,
    }
    raw = json.dumps(doc, separators=(",", ":")).encode()
    receipt = _receipt(raw, rows={k: len(v) for k, v in tables.items()})
    bootstrap = {
        "events": [
            {"id": 1, "deadline_time": "2026-08-15T10:00:00Z"},
            {"id": 17, "deadline_time": DEADLINE, "is_next": True},
        ],
        "teams": [{"id": 1, "code": 3, "short_name": "ARS"}, {"id": 2, "code": 7, "short_name": "AVL"}],
        "elements": [
            {"id": 1, "code": 11, "team": 1, "element_type": 1, "status": "a",
             "chance_of_playing_next_round": 100, "web_name": "Raya"},
            {"id": 2, "code": 22, "team": 2, "element_type": 4, "status": "i",
             "chance_of_playing_next_round": 0, "web_name": "Injured"},
        ],
    }
    fixtures = [{
        "id": 163, "event": 17, "team_h": 1, "team_a": 2, "kickoff_time": KICKOFF,
        "started": False, "finished": False,
    }]
    return gzip.compress(raw), receipt, bootstrap, fixtures, raw


def planning_edition():
    """Published tables with planning_history so the loader skips the archive."""
    forecast, receipt, bootstrap, fixtures, raw = edition_bytes()
    doc = json.loads(raw)
    doc["planning_history"] = {
        "source_snapshot_at": receipt["calculated_at"],
        "bootstrap": bootstrap,
        "fixtures": fixtures,
    }
    raw = json.dumps(doc, separators=(",", ":")).encode()
    receipt = dict(receipt, forecast_sha256=sha256(raw).hexdigest(), planning_history=True,
                   rows={k: len(v) for k, v in doc["tables"].items()})
    return gzip.compress(raw), receipt, bootstrap, fixtures, raw


class ForecastLimitTests(unittest.TestCase):
    def setUp(self):
        self.forecast, self.receipt, self.bootstrap, self.fixtures, self.raw = edition_bytes()

    def open(self, **extra):
        inputs = dict(forecast=self.forecast, forecast_receipt=self.receipt, source_ref=PRIOR,
                      bootstrap=self.bootstrap, fixtures=self.fixtures, now=NOW)
        inputs.update(extra)
        return bridge.open_candidate(**inputs)

    def test_named_limits_cover_live_phase2_edition_with_headroom(self):
        self.assertGreaterEqual(bridge.MAX_FORECAST_COMPRESSED_BYTES, 50_000_000)
        self.assertGreaterEqual(bridge.MAX_FORECAST_JSON_BYTES, 300_000_000)
        self.assertGreater(LIVE_PHASE2_JSON_BYTES, LEGACY_JSON_LIMIT)
        self.assertLessEqual(LIVE_PHASE2_JSON_BYTES, bridge.MAX_FORECAST_JSON_BYTES)
        self.assertGreater(bridge.MAX_FORECAST_COMPRESSED_BYTES, LEGACY_COMPRESSED_LIMIT)
        self.assertGreaterEqual(bridge.MAX_ARCHIVE_COMPRESSED_BYTES, 16_000_000)
        self.assertGreaterEqual(bridge.MAX_ARCHIVE_JSON_BYTES, 50_000_000)
        self.assertGreaterEqual(bridge.MAX_SCENARIOS_BYTES, 16_000_000)

    def test_updated_json_limit_loads_verified_edition_and_legacy_cap_would_reject_it(self):
        padded = self.raw + (b" " * 64)
        forecast = gzip.compress(padded)
        receipt = dict(self.receipt, forecast_sha256=sha256(padded).hexdigest())
        with patch.object(bridge, "MAX_FORECAST_JSON_BYTES", len(padded) - 1):
            with self.assertRaises(EditionUnavailable) as failure:
                self.open(forecast=forecast, forecast_receipt=receipt)
            self.assertEqual(failure.exception.code, "INPUT_UNAVAILABLE")
        edition = self.open(forecast=forecast, forecast_receipt=receipt)
        row = edition.project(1, 17)
        self.assertEqual(row["coverage"], "complete")
        self.assertEqual(row["xpts"], 4.2)
        decoded = bridge._decompressed(forecast, bridge.MAX_FORECAST_JSON_BYTES)
        self.assertEqual(decoded, padded)
        with self.assertRaises(ValueError) as overflow:
            bridge._decompressed(forecast, len(padded) - 1)
        self.assertIn("Decoded input exceeds declared byte limit", str(overflow.exception))

    def test_fetch_inputs_uses_raised_compressed_forecast_limit(self):
        seen = []

        def fetch(url, limit):
            seen.append((url, limit))
            if url.endswith("/git/ref/heads/main"):
                return _ref(PRIOR)
            if url.endswith(bridge.FORECAST):
                return self.forecast
            if url.endswith(bridge.FORECAST_RECEIPT):
                return json.dumps(self.receipt).encode()
            if url.endswith(bridge.ARCHIVE):
                return b"archive"
            if url.endswith(bridge.ARCHIVE_RECEIPT):
                return b"{}"
            raise AssertionError(url)

        values = bridge.fetch_inputs(fetch)
        self.assertEqual(values["source_ref"], PRIOR)
        forecast_limits = [limit for url, limit in seen if url.endswith(bridge.FORECAST)]
        self.assertEqual(forecast_limits, [bridge.MAX_FORECAST_COMPRESSED_BYTES])


class ColdStartFallbackTests(unittest.TestCase):
    def setUp(self):
        self.forecast, self.receipt, self.bootstrap, self.fixtures, self.raw = planning_edition()
        self.cache = TemporaryDirectory()
        self.addCleanup(self.cache.cleanup)
        self.cache_patch = patch.object(bridge, "CACHE_DIR", Path(self.cache.name))
        self.cache_patch.start()
        self.addCleanup(self.cache_patch.stop)
        bridge.clear_published_cache()
        self.addCleanup(bridge.clear_published_cache)

    def _files(self, sha, *, forecast=None, receipt=None):
        forecast = self.forecast if forecast is None else forecast
        receipt = self.receipt if receipt is None else receipt
        base = "https://raw.githubusercontent.com/" + bridge.REPOSITORY + "/" + sha + "/"
        return {
            base + bridge.FORECAST: forecast,
            base + bridge.FORECAST_RECEIPT: json.dumps(receipt).encode(),
            base + bridge.SCENARIOS: b"{}",
        }

    def fetch_for(self, files, *, commits, head=HEAD):
        payload = {
            "https://api.github.com/repos/" + bridge.REPOSITORY + "/git/ref/heads/main": _ref(head),
            "https://api.github.com/repos/" + bridge.REPOSITORY + "/commits?sha=main&per_page="
            + str(bridge.FALLBACK_COMMIT_LIMIT): _commit_list(*commits),
        }
        payload.update(files)

        def fetch(url, limit):
            if url not in payload:
                raise OSError("missing " + url)
            body = payload[url]
            if len(body) > limit:
                raise ValueError("Response exceeds declared byte limit")
            return body

        return fetch

    def test_cold_start_recovers_prior_verified_commit_when_head_fails_receipt(self):
        bad_receipt = dict(self.receipt, forecast_sha256="0" * 64)
        files = {}
        files.update(self._files(HEAD, receipt=bad_receipt))
        files.update(self._files(PRIOR))
        fetch = self.fetch_for(files, commits=(HEAD, PRIOR))
        edition = bridge.current_candidate(self.bootstrap, self.fixtures, now=NOW, fetch=fetch)
        self.assertEqual(edition.source_ref, PRIOR)
        self.assertTrue(edition.stale)
        self.assertEqual(edition.stale_diagnostic["code"], "STALE_EDITION")
        self.assertFalse(edition.stale_diagnostic["blocking"])
        row = edition.project(1, 17)
        self.assertEqual(row["coverage"], "complete")
        self.assertEqual(row["xpts"], 4.2)
        cached = bridge.load_last_good("candidate")
        self.assertEqual(cached["source_ref"], PRIOR)

    def test_cold_start_recovers_prior_commit_when_head_exceeds_json_limit(self):
        files = {}
        files.update(self._files(HEAD))
        files.update(self._files(PRIOR))
        fetch = self.fetch_for(files, commits=(HEAD, PRIOR))
        original = bridge._forecast_document

        def gated(forecast, receipt, source_ref, bootstrap, clock):
            if source_ref == HEAD:
                raise ValueError("Decoded input exceeds declared byte limit")
            return original(forecast, receipt, source_ref, bootstrap, clock)

        with patch.object(bridge, "_forecast_document", side_effect=gated):
            edition = bridge.current_candidate(self.bootstrap, self.fixtures, now=NOW, fetch=fetch)
        self.assertEqual(edition.source_ref, PRIOR)
        self.assertEqual(edition.stale_diagnostic["code"], "STALE_EDITION")
        self.assertEqual(edition.project(1, 17)["xpts"], 4.2)

    def test_cold_start_skips_unverified_prior_commit(self):
        bad_receipt = dict(self.receipt, forecast_sha256="0" * 64)
        files = {}
        files.update(self._files(HEAD, receipt=bad_receipt))
        files.update(self._files(PRIOR, receipt=bad_receipt))
        good = "c" * 40
        files.update(self._files(good))
        fetch = self.fetch_for(files, commits=(HEAD, PRIOR, good))
        edition = bridge.current_candidate(self.bootstrap, self.fixtures, now=NOW, fetch=fetch)
        self.assertEqual(edition.source_ref, good)
        self.assertEqual(edition.project(1, 17)["xpts"], 4.2)

    def test_team_cold_start_recovers_prior_verified_commit(self):
        bad_receipt = dict(self.receipt, forecast_sha256="0" * 64)
        files = {}
        files.update(self._files(HEAD, receipt=bad_receipt))
        files.update(self._files(PRIOR))
        fetch = self.fetch_for(files, commits=(HEAD, PRIOR))
        edition = bridge.current_team_edition(self.bootstrap, self.fixtures, now=NOW, fetch=fetch)
        self.assertEqual(edition.source_ref, PRIOR)
        self.assertTrue(edition.stale)
        self.assertEqual(edition.stale_diagnostic["code"], "STALE_EDITION")
        self.assertTrue(edition.team_rows(1, 17))

    def test_fallback_commit_walk_is_bounded(self):
        self.assertLessEqual(bridge.FALLBACK_COMMIT_LIMIT, 12)
        shas = bridge.recent_main_commits(
            lambda url, limit: _commit_list(*(["d" * 40] * 20)),
            limit=50,
        )
        self.assertEqual(len(shas), 1)
        many = [f"{i:040x}" for i in range(20)]
        bounded = bridge.recent_main_commits(lambda url, limit: _commit_list(*many), limit=50)
        self.assertEqual(bounded, many[:bridge.FALLBACK_COMMIT_LIMIT])


if __name__ == "__main__":
    unittest.main()
