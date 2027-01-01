"""Validation gate and bounded 30-second player-forecast cache tests."""
from base64 import b64encode
import io
import json
import os
import unittest
from unittest.mock import patch

import validation_gate
import vortex_web as web


def _auth_env(path, method="GET", query="", body=b""):
    pwd = os.environ.get("VORTEX_PREVIEW_PASSWORD", "")
    if len(pwd) < 24:
        pwd = "x" * 32
        os.environ["VORTEX_PREVIEW_PASSWORD"] = pwd
    return {
        "REQUEST_METHOD": method,
        "PATH_INFO": path,
        "QUERY_STRING": query,
        "HTTP_AUTHORIZATION": "Basic " + b64encode(f"vortex:{pwd}".encode()).decode(),
        "HTTP_ORIGIN": "https://localhost:3000",
        "HTTP_HOST": "localhost:3000",
        "CONTENT_TYPE": "application/json",
        "CONTENT_LENGTH": str(len(body)),
        "wsgi.input": io.BytesIO(body),
    }


def _call(environ):
    captured = {}

    def start_response(status, headers, exc_info=None):
        captured["status"] = status
        captured["headers"] = dict(headers)

    body = b"".join(web.app(environ, start_response))
    return captured["status"], captured["headers"], body


class ValidationGateAndForecastCacheTests(unittest.TestCase):
    def setUp(self):
        web.clear_api_cache()
        self.addCleanup(web.clear_api_cache)

    def test_gate_blocks_current_evidence_and_excludes_ep_next(self):
        report = validation_gate.evaluate_validation_gate()
        self.assertTrue(report["read_only"])
        self.assertEqual(report["status"], "blocked")
        self.assertFalse(report["calibration_allowed"])
        self.assertTrue(report["ep_next_excluded"])
        self.assertFalse(report["holdout_verified"])
        self.assertLess(report["verified_vortex_gws"], report["required_vortex_gws"])

        ep_only_rows = [
            {"gw": gw, "source": "FPL ep_next", "mae": 0.9, "players": 650}
            for gw in range(1, 10)
        ]
        ep_report = validation_gate.evaluate_validation_gate(
            ep_only_rows,
            holdout_evidence={
                "source": "FPL ep_next",
                "verified": True,
                "vortex_mae": 0.9,
                "matched_players": 650,
                "forecast_sha256": "a" * 64,
            },
        )
        self.assertEqual(ep_report["status"], "blocked")
        self.assertFalse(ep_report["calibration_allowed"])
        self.assertEqual(ep_report["verified_vortex_gws"], 0)
        self.assertEqual(ep_report["excluded_ep_next_gws"], list(range(1, 10)))
        self.assertFalse(ep_report["holdout_verified"])
        self.assertIsNone(ep_report["vortex_mean_mae"])

    def test_gate_allows_only_with_verified_vortex_gws_and_holdout(self):
        vortex_rows = [
            {
                "gw": gw,
                "source": "FPL ep_next",
                "mae": 9.9,
                "vortex_mae": 1.05,
                "matched_players": 680,
                "forecast_at": f"2026-12-{10 + gw:02d}T10:00:00+00:00",
                "forecast_sha256": f"{gw:064x}",
            }
            for gw in range(1, 7)
        ]
        blocked = validation_gate.evaluate_validation_gate(vortex_rows)
        self.assertFalse(blocked["calibration_allowed"])
        self.assertEqual(blocked["verified_vortex_gws"], 6)
        self.assertEqual(blocked["vortex_mean_mae"], 1.05)

        ready = validation_gate.evaluate_validation_gate(
            vortex_rows,
            holdout_evidence={
                "source": "MY-FPL-DATA",
                "verified": True,
                "vortex_mae": 1.02,
                "matched_players": 685,
                "forecast_sha256": "b" * 64,
            },
        )
        self.assertEqual(ready["status"], "ready")
        self.assertTrue(ready["calibration_allowed"])
        self.assertTrue(ready["ep_next_excluded"])
        self.assertTrue(ready["holdout_verified"])
        self.assertEqual(ready["vortex_mean_mae"], 1.05)

    def test_read_only_gate_route_and_bounded_30s_player_forecast_cache(self):
        status, _, body = _call(_auth_env("/api/validation-gate", method="GET"))
        self.assertTrue(status.startswith("200"))
        payload = json.loads(body)
        self.assertTrue(payload["read_only"])
        self.assertEqual(payload["status"], "blocked")
        self.assertFalse(payload["calibration_allowed"])
        self.assertTrue(payload["ep_next_excluded"])

        post_status, _, _ = _call(_auth_env("/api/validation-gate", method="POST", body=b"{}"))
        self.assertTrue(post_status.startswith("404"))

        self.assertEqual(web._CACHEABLE_TTL["/api/players"], 30.0)
        self.assertEqual(web._CACHEABLE_TTL["/api/player-stats"], 30.0)

        clock = [100.0]
        calls = [0]

        def fake_do_get(req_self):
            calls[0] += 1
            req_self.code = 200
            req_self.content_type = "application/json; charset=utf-8"
            req_self.wfile.write(json.dumps({"players": [{"id": 1, "call": calls[0]}]}).encode())

        with patch.object(web.time, "monotonic", side_effect=lambda: clock[0]), \
             patch.object(web, "_feed_stamp", return_value=(1, 1)), \
             patch.object(web._Request, "do_GET", fake_do_get):
            s1, h1, b1 = _call(_auth_env("/api/players", query="horizon=8"))
            s2, h2, b2 = _call(_auth_env("/api/players", query="horizon=8"))
            self.assertTrue(s1.startswith("200") and s2.startswith("200"))
            self.assertEqual(h1["Cache-Control"], "private, max-age=30")
            self.assertEqual(b1, b2)
            self.assertEqual(calls[0], 1)

            clock[0] += 31.0
            s3, _, b3 = _call(_auth_env("/api/players", query="horizon=8"))
            self.assertTrue(s3.startswith("200"))
            self.assertEqual(calls[0], 2)
            self.assertNotEqual(b1, b3)

            s4, _, _ = _call(_auth_env("/api/players", query="horizon=8&refresh=1"))
            self.assertTrue(s4.startswith("200"))
            self.assertEqual(calls[0], 3)

    def test_cached_forecast_routes_bypass_preview_slot(self):
        import run_vortex

        self.assertNotIn("/api/player-advanced-stats", web._FORECAST_ROUTES)
        self.assertNotIn("/api/player-advanced-stats", run_vortex._PREVIEW_EXPENSIVE)
        self.assertNotIn("/api/planner-jobs", run_vortex._PREVIEW_EXPENSIVE)

        web._api_cache_put(
            ("/api/team-matrix", "horizon=10"),
            300.0,
            b'{"gw":19,"teams":[]}',
            None,
            "application/json; charset=utf-8",
            "private, max-age=30",
        )
        # Hold the single preview serialization slot to simulate an active solve.
        self.assertTrue(run_vortex._PREVIEW_FORECAST_SLOT.acquire(blocking=False))
        try:
            env = _auth_env("/api/team-matrix", query="horizon=10")
            captured = {}

            def sr(status, headers, exc_info=None):
                captured["status"] = status

            body = b"".join(run_vortex.observed_app(env, sr))
            self.assertTrue(captured["status"].startswith("200"))
            self.assertEqual(json.loads(body), {"gw": 19, "teams": []})
        finally:
            run_vortex._PREVIEW_FORECAST_SLOT.release()


if __name__ == "__main__":
    unittest.main()
