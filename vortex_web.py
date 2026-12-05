"""Password-protected WSGI preview of the original VORTEX HTTP routes.

No process-local background jobs are started on the serverless preview.
The local application and its maths are deliberately untouched.
"""
import hmac
import io
import json
import os
import threading
from base64 import b64encode
from http import HTTPStatus
from urllib.parse import quote

import FPL_VORTEX_9_1_0 as vortex

_slots = threading.BoundedSemaphore(2)
_MAX_BODY = 128 * 1024


def _response(start_response, code, body, content_type="application/json; charset=utf-8", extra=()):
    headers = [("Content-Type", content_type), ("Content-Length", str(len(body))),
               ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
               ("X-Frame-Options", "DENY"), ("Referrer-Policy", "no-referrer")]
    start_response(f"{code} {HTTPStatus(code).phrase}", headers + list(extra))
    return [body]


def _error(start_response, code, message, extra=()):
    return _response(start_response, code, json.dumps({"error": message}).encode(), extra=extra)


class _Request(vortex.VortexHandler):
    def _headers(self, code=200, ctype="application/json; charset=utf-8", length=None):
        self.code, self.content_type = code, ctype


def app(environ, start_response):
    password = os.environ.get("VORTEX_PREVIEW_PASSWORD", "")
    if len(password) < 24:
        return _error(start_response, 503, "Preview access is not configured.")
    expected = "Basic " + b64encode(("vortex:" + password).encode()).decode()
    supplied = environ.get("HTTP_AUTHORIZATION", "")
    if not hmac.compare_digest(supplied.encode(), expected.encode()):
        return _error(start_response, 401, "Preview login required.",
                      [("WWW-Authenticate", 'Basic realm="VORTEX preview", charset="UTF-8"')])

    method = environ.get("REQUEST_METHOD", "GET")
    path = environ.get("PATH_INFO", "/")
    query = environ.get("QUERY_STRING", "")
    if len(path) + len(query) > 4096:
        return _error(start_response, 414, "Request URL too long.")
    if method not in ("GET", "HEAD"):
        return _error(start_response, 405, "Read-only serverless preview.", [("Allow", "GET, HEAD")])
    if path in ("/api/player-stats-job", "/api/planner-jobs", "/api/refresh") or path.startswith(("/api/planner-jobs/", "/api/live-rank/")):
        return _error(start_response, 503, "Persistent job storage and workers are required; unavailable in this preview.")
    if not _slots.acquire(blocking=False):
        return _error(start_response, 429, "Preview is busy. Retry shortly.", [("Retry-After", "5")])
    try:
        request = object.__new__(_Request)
        request.path = quote(path, safe="/:@-._~") + ("?" + query if query else "")
        request.headers = {"Content-Length": "0"}
        request.rfile = io.BytesIO()
        request.wfile = io.BytesIO()
        request.code = 500
        request.content_type = "application/json; charset=utf-8"
        request.do_GET()
        if request.code >= 500:
            return _error(start_response, 502, "VORTEX could not complete the upstream request.")
        body = request.wfile.getvalue()
        if method == "HEAD":
            start_response(f"{request.code} {HTTPStatus(request.code).phrase}",
                           [("Content-Type", request.content_type), ("Content-Length", str(len(body))),
                            ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                            ("X-Frame-Options", "DENY"), ("Referrer-Policy", "no-referrer")])
            return [b""]
        return _response(start_response, request.code, body, request.content_type)
    except Exception:
        return _error(start_response, 500, "Preview request failed.")
    finally:
        _slots.release()
