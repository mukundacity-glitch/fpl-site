"""Tests for opt-in VORTEX_PUBLIC_MODE (off by default), rate limits, and refresh cooldown."""
import io
import json
import unittest
from unittest.mock import AsyncMock, patch
from wsgiref.util import setup_testing_defaults

import run_vortex
import vortex_web as web


def _call_app(wsgi_app, path="/", method="GET", env_overrides=None, headers=None, body=b"", remote_addr="198.51.100.10"):
    environ = {}
    setup_testing_defaults(environ)
    environ.update(
        PATH_INFO=path,
        REQUEST_METHOD=method,
        HTTP_HOST="fpl-vortex.test",
        REMOTE_ADDR=remote_addr,
    )
    if headers:
        environ.update(headers)
    environ["wsgi.input"] = io.BytesIO(body)
    if body:
        environ["CONTENT_LENGTH"] = str(len(body))
        environ.setdefault("CONTENT_TYPE", "application/json")
    captured = {}

    def start(status, resp_headers, exc_info=None):
        captured["status"] = int(status.split()[0])
        captured["headers"] = dict(resp_headers)

    env = {"VERCEL": "0"}
    if env_overrides:
        env.update(env_overrides)
    with patch.dict("os.environ", env, clear=False):
        payload = b"".join(wsgi_app(environ, start))
    captured["body"] = payload
    return captured


class PublicModeAndRateLimitTests(unittest.TestCase):
    def setUp(self):
        with web._RATE_LOCK:
            web._RATE_BUCKETS.clear()
            web._last_global_refresh = 0.0

    def test_default_mode_stays_fail_closed(self):
        res = _call_app(web.app, "/", env_overrides={"VORTEX_PREVIEW_PASSWORD": "", "VORTEX_PUBLIC_MODE": ""})
        self.assertEqual(res["status"], 503)
        res2 = _call_app(web.app, "/", env_overrides={"VORTEX_PREVIEW_PASSWORD": "secret-password-at-least-24-chars", "VORTEX_PUBLIC_MODE": "0"})
        self.assertEqual(res2["status"], 401)

    def test_public_mode_allows_anonymous_browsing_when_explicitly_enabled(self):
        res = _call_app(web.app, "/", env_overrides={"VORTEX_PREVIEW_PASSWORD": "", "VORTEX_PUBLIC_MODE": "1"})
        self.assertEqual(res["status"], 200)
        health = _call_app(web.app, "/api/preview-health", env_overrides={"VORTEX_PREVIEW_PASSWORD": "", "VORTEX_PUBLIC_MODE": "1"})
        self.assertEqual(health["status"], 200)

    def test_public_mode_compute_rate_limit_isolates_per_ip(self):
        env = {"VORTEX_PUBLIC_MODE": "1"}
        # Trigger compute bucket with invalid JSON (returns 400 after rate check) up to limit=15
        for i in range(15):
            r = _call_app(web.app, "/api/optimize", method="POST", body=b"{bad", env_overrides=env, remote_addr="203.0.113.5")
            self.assertEqual(r["status"], 400, f"request {i} should pass rate limit cleanly")
        # 16th request from same IP must return 429 + Retry-After
        throttled = _call_app(web.app, "/api/optimize", method="POST", body=b"{bad", env_overrides=env, remote_addr="203.0.113.5")
        self.assertEqual(throttled["status"], 429)
        self.assertIn("Retry-After", throttled["headers"])
        # Different IP stays unaffected
        other_ip = _call_app(web.app, "/api/optimize", method="POST", body=b"{bad", env_overrides=env, remote_addr="203.0.113.6")
        self.assertEqual(other_ip["status"], 400)

    def test_public_mode_refresh_blocks_cross_origin_and_enforces_cooldown(self):
        env = {"VORTEX_PUBLIC_MODE": "1"}
        cross = _call_app(
            web.app,
            "/api/refresh",
            method="GET",
            headers={"HTTP_ORIGIN": "https://evil.example", "HTTP_SEC_FETCH_SITE": "cross-site"},
            env_overrides=env,
        )
        self.assertEqual(cross["status"], 403)

        with patch("vortex_web.bust_live_caches"), \
             patch("vortex_web.vortex.bootstrap", new=AsyncMock(return_value={"events": [{"id": 19, "is_current": True}]})), \
             patch("vortex_web.vortex.fixtures", new=AsyncMock(return_value=[])):
            first = _call_app(web.app, "/api/refresh", method="GET", env_overrides=env, remote_addr="198.51.100.20")
            self.assertEqual(first["status"], 200)
            # Second refresh from a DIFFERENT IP hits the 20s global cooldown -> 429
            second = _call_app(web.app, "/api/refresh", method="GET", env_overrides=env, remote_addr="198.51.100.21")
            self.assertEqual(second["status"], 429)
            self.assertIn("Retry-After", second["headers"])

    def test_health_never_rate_limited(self):
        env = {"VORTEX_PUBLIC_MODE": "1"}
        for _ in range(130):
            r = _call_app(web.app, "/api/preview-health", method="GET", env_overrides=env, remote_addr="198.51.100.99")
            self.assertEqual(r["status"], 200)

    def test_run_vortex_wrapped_app_honors_public_mode_rate_limit(self):
        env = {"VORTEX_PUBLIC_MODE": "1"}
        with patch.object(run_vortex, "_LOCAL_PREVIEW_AUTH", None):
            cross = _call_app(
                run_vortex.wrapped_app,
                "/api/refresh",
                method="GET",
                headers={"HTTP_SEC_FETCH_SITE": "cross-site"},
                env_overrides=env,
            )
            self.assertEqual(cross["status"], 403)


if __name__ == "__main__":
    unittest.main()
