"""Hosted access gate: allowlisted Vercel preview and production stay reachable."""
import io
import json
import unittest
from base64 import b64encode
from unittest.mock import patch
from wsgiref.util import setup_testing_defaults

import vortex_web as web


class HostedAccessTests(unittest.TestCase):
    def request(self, platform=None, password=None, authorized=False):
        environ = {}
        setup_testing_defaults(environ)
        environ.update(PATH_INFO="/", REQUEST_METHOD="GET", HTTP_HOST="preview.test")
        environ["wsgi.input"] = io.BytesIO(b"")
        if authorized and password:
            environ["HTTP_AUTHORIZATION"] = "Basic " + b64encode(("vortex:" + password).encode()).decode()
        captured = {}

        def start(status, headers):
            captured["status"] = int(status.split()[0])
            captured["headers"] = dict(headers)

        env = {"VORTEX_PREVIEW_PASSWORD": password or "", "VERCEL": "0"}
        if platform:
            env.update(platform)
        with patch.dict("os.environ", env, clear=False):
            body = b"".join(web.app(environ, start))
        captured["body"] = body
        return captured

    def test_allowlisted_preview_and_production_skip_app_password(self):
        for project_id in ("prj_TnVh4fWpTcoLHSsa3JdVspTMscbU", "prj_4a5EcSLCLs7rttuB4hZ3zZMCLOmw"):
            for vercel_env in ("preview", "production"):
                with self.subTest(project_id=project_id, vercel_env=vercel_env):
                    result = self.request(platform={
                        "VERCEL": "1",
                        "VERCEL_ENV": vercel_env,
                        "VERCEL_PROJECT_ID": project_id,
                    })
                    self.assertEqual(result["status"], 200)
                    self.assertNotIn("WWW-Authenticate", result["headers"])

    def test_unknown_project_or_non_hosted_env_fails_closed_without_password(self):
        cases = (
            {"VERCEL": "1", "VERCEL_ENV": "preview", "VERCEL_PROJECT_ID": "unrecognized"},
            {"VERCEL": "1", "VERCEL_ENV": "production", "VERCEL_PROJECT_ID": "unrecognized"},
            {"VERCEL": "", "VERCEL_ENV": "preview", "VERCEL_PROJECT_ID": "prj_4a5EcSLCLs7rttuB4hZ3zZMCLOmw"},
            {"VERCEL": "1", "VERCEL_ENV": "development", "VERCEL_PROJECT_ID": "prj_4a5EcSLCLs7rttuB4hZ3zZMCLOmw"},
        )
        for platform in cases:
            with self.subTest(platform=platform):
                result = self.request(platform=platform)
                self.assertEqual(result["status"], 503)
                self.assertIn(b"Preview access is not configured.", result["body"])

    def test_password_still_protects_non_allowlisted_hosts(self):
        password = "test-only-not-a-real-secret-123456789"
        denied = self.request(platform={"VERCEL": "1", "VERCEL_ENV": "production",
                                        "VERCEL_PROJECT_ID": "unrecognized"}, password=password)
        self.assertEqual(denied["status"], 401)
        allowed = self.request(platform={"VERCEL": "1", "VERCEL_ENV": "production",
                                         "VERCEL_PROJECT_ID": "unrecognized"},
                               password=password, authorized=True)
        self.assertEqual(allowed["status"], 200)
        self.assertTrue(allowed["body"])
        json.loads  # keep json imported for potential payload checks


if __name__ == "__main__":
    unittest.main()
