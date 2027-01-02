"""Tests for optional read-only GitHub token header handling on data fetchers."""
import unittest
from unittest.mock import patch

import site_fdr
import vortex_math_bridge as bridge


class _FakeResponse:
    def __init__(self, url, body):
        self._url = url
        self._body = body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def geturl(self):
        return self._url

    def read(self, _limit=None):
        return self._body


class GitHubTokenHeaderTests(unittest.TestCase):
    def test_site_fdr_attaches_token_only_to_github_https_hosts(self):
        seen_headers = []

        def fake_urlopen(req, timeout=8):
            seen_headers.append(dict(req.header_items()))
            return _FakeResponse(req.full_url, b'{"ok": true}')

        with patch.dict("os.environ", {"GITHUB_DATA_TOKEN": "ghp_test_token_123"}, clear=False):
            with patch("site_fdr.urlopen", side_effect=fake_urlopen):
                site_fdr._download_feed("https://api.github.com/repos/mukundacity-glitch/fpl-site/contents/data/fdr/forecasts.json?ref=main")
                site_fdr._download_feed("https://raw.githubusercontent.com/mukundacity-glitch/fpl-site/main/data/fdr/forecasts.json")
                site_fdr._download_feed("https://example.com/forecasts.json")
                site_fdr._download_feed("http://api.github.com/repos/mukundacity-glitch/fpl-site/contents/data/fdr/forecasts.json")

        self.assertEqual(seen_headers[0].get("Authorization"), "Bearer ghp_test_token_123")
        self.assertEqual(seen_headers[1].get("Authorization"), "Bearer ghp_test_token_123")
        self.assertNotIn("Authorization", seen_headers[2])
        self.assertNotIn("Authorization", seen_headers[3])

    def test_site_fdr_omits_auth_when_no_token_configured(self):
        seen_headers = []

        def fake_urlopen(req, timeout=8):
            seen_headers.append(dict(req.header_items()))
            return _FakeResponse(req.full_url, b'{"ok": true}')

        with patch.dict(
            "os.environ",
            {"GITHUB_DATA_TOKEN": "", "FPL_DATA_READ_TOKEN": "", "GITHUB_TOKEN": ""},
            clear=False,
        ):
            with patch("site_fdr.urlopen", side_effect=fake_urlopen):
                site_fdr._download_feed("https://api.github.com/repos/mukundacity-glitch/fpl-site/contents/data/fdr/forecasts.json?ref=main")

        self.assertNotIn("Authorization", seen_headers[0])

    def test_site_fdr_blocks_redirect_away_from_github_hosts(self):
        def fake_urlopen(req, timeout=8):
            return _FakeResponse("https://evil.example/redirected", b'{"ok": true}')

        with patch.dict("os.environ", {"GITHUB_DATA_TOKEN": "ghp_test_token_123"}, clear=False):
            with patch("site_fdr.urlopen", side_effect=fake_urlopen):
                with self.assertRaises(ValueError):
                    site_fdr._download_feed("https://api.github.com/repos/mukundacity-glitch/fpl-site/contents/data/fdr/forecasts.json?ref=main")

    def test_bridge_attaches_token_only_to_github_https_hosts_and_supports_fallbacks(self):
        seen_headers = []

        def fake_urlopen(req, timeout=20):
            seen_headers.append(dict(req.header_items()))
            return _FakeResponse(req.full_url, b"{}")

        with patch.dict(
            "os.environ",
            {"GITHUB_DATA_TOKEN": "", "FPL_DATA_READ_TOKEN": "  pat_fallback_456  ", "GITHUB_TOKEN": ""},
            clear=False,
        ):
            with patch("vortex_math_bridge.urlopen", side_effect=fake_urlopen):
                bridge._get("https://api.github.com/repos/mukundacity-glitch/MY-FPL-DATA/commits?per_page=1", 4096)
                bridge._get("https://raw.githubusercontent.com/mukundacity-glitch/MY-FPL-DATA/main/exports/metrics_current/receipt.json", 4096)
                bridge._get("https://evil.example/data.json", 4096)
                bridge._get("http://raw.githubusercontent.com/mukundacity-glitch/MY-FPL-DATA/main/exports/metrics_current/receipt.json", 4096)

        self.assertEqual(seen_headers[0].get("Authorization"), "Bearer pat_fallback_456")
        self.assertEqual(seen_headers[1].get("Authorization"), "Bearer pat_fallback_456")
        self.assertNotIn("Authorization", seen_headers[2])
        self.assertNotIn("Authorization", seen_headers[3])

    def test_bridge_omits_auth_when_no_token_configured(self):
        seen_headers = []

        def fake_urlopen(req, timeout=20):
            seen_headers.append(dict(req.header_items()))
            return _FakeResponse(req.full_url, b"{}")

        with patch.dict(
            "os.environ",
            {"GITHUB_DATA_TOKEN": "", "FPL_DATA_READ_TOKEN": "", "GITHUB_TOKEN": ""},
            clear=False,
        ):
            with patch("vortex_math_bridge.urlopen", side_effect=fake_urlopen):
                bridge._get("https://api.github.com/repos/mukundacity-glitch/MY-FPL-DATA/commits?per_page=1", 4096)

        self.assertNotIn("Authorization", seen_headers[0])


if __name__ == "__main__":
    unittest.main()
