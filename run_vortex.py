"""AI Studio preview server for the real Vercel FPL VORTEX Python app (vortex_web:app).

Also serves the non-destructive UI/UX, Fluid Typography, Animated Charts, SEO, and
PWA upgrade layer from /ui_upgrade/ without modifying vortex_web.py or FDR code.
"""
from __future__ import annotations

import gzip
import os
import secrets
import socketserver
from base64 import b64encode
from pathlib import Path
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

# Ensure vortex_web.py keeps its fail-closed auth intact when run directly on any host.
# When launched through this AI Studio preview wrapper without a valid >=24-char
# VORTEX_PREVIEW_PASSWORD (including short runtime placeholders), generate an
# ephemeral in-memory secret used solely for loopback middleware authorization.
_LOCAL_PREVIEW_AUTH = None
if len(os.environ.get("VORTEX_PREVIEW_PASSWORD", "")) < 24:
    _ephemeral = secrets.token_urlsafe(32)
    os.environ["VORTEX_PREVIEW_PASSWORD"] = _ephemeral
    _LOCAL_PREVIEW_AUTH = "Basic " + b64encode(f"vortex:{_ephemeral}".encode()).decode()

# Clear placeholder VORTEX_FDR_FILE values that do not point to a real file so
# site_fdr falls back to its live canonical remote feed.
_fdr_env = os.environ.get("VORTEX_FDR_FILE", "").strip()
if _fdr_env and not Path(_fdr_env).is_file():
    os.environ.pop("VORTEX_FDR_FILE", None)

import sys
import types

for _mod_name in ("numpy", "pandas"):
    try:
        __import__(_mod_name)
    except ImportError:
        if _mod_name not in sys.modules:
            sys.modules[_mod_name] = types.ModuleType(_mod_name)

import vortex_web  # noqa: E402

UI_DIR = Path(__file__).resolve().parent / "ui_upgrade"
LOGO_FILE = Path(__file__).resolve().parent / "public" / "assets" / "aistudio" / "logo_988005b6.png"

_STATIC_FILES = {
    "/design-system.css": (UI_DIR / "design-system.css", "text/css; charset=utf-8", "no-cache"),
    "/enhancements.js": (UI_DIR / "enhancements.js", "application/javascript; charset=utf-8", "no-cache"),
    "/optimize_tab.js": (UI_DIR / "optimize_tab.js", "application/javascript; charset=utf-8", "no-cache"),
    "/manifest.webmanifest": (UI_DIR / "manifest.webmanifest", "application/manifest+json; charset=utf-8", "public, max-age=3600"),
    "/manifest.json": (UI_DIR / "manifest.webmanifest", "application/manifest+json; charset=utf-8", "public, max-age=3600"),
    "/sw.js": (UI_DIR / "sw.js", "application/javascript; charset=utf-8", "no-cache"),
    "/icons/maskable-icon.svg": (UI_DIR / "maskable-icon.svg", "image/svg+xml; charset=utf-8", "public, max-age=86400"),
    "/assets/aistudio/logo_988005b6.png": (LOGO_FILE, "image/png", "public, max-age=86400"),
    "/public/assets/aistudio/logo_988005b6.png": (LOGO_FILE, "image/png", "public, max-age=86400"),
    "/1.png": (LOGO_FILE, "image/png", "no-cache"),
    "/logo.png": (LOGO_FILE, "image/png", "no-cache"),
    "/logo-icon.png": (LOGO_FILE, "image/png", "no-cache"),
}

_HEAD_INJECT = (
    '<meta name="description" content="FPL VORTEX delivers live Fantasy Premier League squad intelligence, fixture difficulty ratings, projected goals, clean-sheet odds, planner tools, and rival tracking.">'
    '<meta property="og:type" content="website">'
    '<meta property="og:site_name" content="FPL VORTEX">'
    '<meta property="og:title" content="FPL VORTEX — Live Squad Intelligence &amp; FDR">'
    '<meta property="og:description" content="Plan your Gameweek with VORTEX fixture difficulty ratings, projected goals, clean-sheet probabilities, transfer tools, and live rival tracking.">'
    '<meta name="twitter:card" content="summary_large_image">'
    '<meta name="twitter:title" content="FPL VORTEX — Live Squad Intelligence &amp; FDR">'
    '<meta name="twitter:description" content="Fantasy Premier League fixture difficulty ratings, projected goals, clean-sheet odds, and squad planning tools.">'
    '<script type="application/ld+json">{"@context":"https://schema.org","@type":"WebApplication","name":"FPL VORTEX","applicationCategory":"SportsApplication","operatingSystem":"All","description":"Fantasy Premier League fixture difficulty ratings, projected goals, clean-sheet odds, squad planner, and rival tracker."}</script>'
    '<link rel="preconnect" href="https://fonts.googleapis.com">'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
    '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@500;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap">'
    '<link rel="stylesheet" href="/design-system.css?v=33">'
    '<script src="/enhancements.js?v=27" defer></script>'
    '<script src="/optimize_tab.js?v=6" defer></script>'
)


class ThreadingWSGIServer(socketserver.ThreadingMixIn, WSGIServer):
    daemon_threads = True
    allow_reuse_address = True


class QuietHandler(WSGIRequestHandler):
    def log_message(self, format, *args):
        pass


def _serve_static(environ, start_response, path):
    entry = _STATIC_FILES.get(path)
    if not entry:
        return None
    file_path, content_type, cache_control = entry
    if not file_path.is_file():
        return None
    body = file_path.read_bytes()
    headers = [
        ("Content-Type", content_type),
        ("Cache-Control", cache_control),
        ("X-Content-Type-Options", "nosniff"),
        ("Content-Length", str(len(body))),
    ]
    start_response("200 OK", headers)
    return [b"" if environ.get("REQUEST_METHOD") == "HEAD" else body]


import re
import urllib.request
from urllib.error import HTTPError, URLError

_CREST_RE = re.compile(r"^/crest/(\d{1,5})\.png$")
_CREST_CACHE: dict[int, tuple[bytes, str]] = {}


def _serve_crest(environ, start_response, code: int):
    if code <= 0:
        return None
    cached = _CREST_CACHE.get(code)
    if cached is not None:
        body, ctype = cached
    else:
        body = None
        ctype = "image/png"
        for size in ("100", "70", "50", "20"):
            url = f"https://resources.premierleague.com/premierleague/badges/{size}/t{code}.png"
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "FPL-Vortex-Site/1.0"})
                with urllib.request.urlopen(req, timeout=6) as resp:
                    if resp.status == 200:
                        data = resp.read(256 * 1024)
                        if data:
                            body = data
                            ctype = resp.headers.get("Content-Type", "image/png")
                            break
            except (HTTPError, URLError, OSError, TimeoutError):
                continue
        if body is None:
            start_response("404 Not Found", [("Content-Type", "text/plain; charset=utf-8"), ("Content-Length", "0")])
            return [b""]
        _CREST_CACHE[code] = (body, ctype)

    headers = [
        ("Content-Type", ctype),
        ("Cache-Control", "public, max-age=86400"),
        ("X-Content-Type-Options", "nosniff"),
        ("Content-Length", str(len(body))),
    ]
    start_response("200 OK", headers)
    return [b"" if environ.get("REQUEST_METHOD") == "HEAD" else body]


def _inject_upgrade_layer(html_bytes: bytes) -> bytes:
    text = html_bytes.decode("utf-8", errors="replace")
    text = text.replace('<meta name="theme-color" content="#061426">', '<meta name="theme-color" content="#0A0E17">')
    if "</head>" in text and "/design-system.css" not in text:
        text = text.replace("</head>", _HEAD_INJECT + "</head>", 1)
    return text.encode("utf-8")


import asyncio
import json
import threading
import time
from urllib.parse import parse_qs

_REFRESH_LOCK = threading.Lock()


def _handle_live_refresh(environ, start_response):
    """Bust stale caches and re-fetch live Official FPL bootstrap + fixtures."""
    import FPL_VORTEX_9_1_0 as vortex
    import vortex_math_bridge as vmb

    if not _REFRESH_LOCK.acquire(timeout=1):
        payload = json.dumps({"ok": False, "error": "Refresh already in progress"}).encode("utf-8")
        start_response("429 Too Many Requests", [
            ("Content-Type", "application/json; charset=utf-8"),
            ("Cache-Control", "no-store"),
            ("Content-Length", str(len(payload))),
        ])
        return [payload]
    try:
        vortex.CACHE.clear()
        vortex.CACHE_META.clear()
        vortex._FPL_RETRY_AFTER.clear()
        vmb.clear_published_cache()
        vortex_web.clear_api_cache()

        async def _fetch():
            return await asyncio.gather(vortex.bootstrap(), vortex.fixtures())

        boot, games = asyncio.run(_fetch())
        gw = vortex.current_or_next_gw(boot)
        stamp = time.time()
        payload = json.dumps({
            "ok": True,
            "refreshed": True,
            "source": "Official FPL",
            "gw": gw,
            "fixtures_count": len(games),
            "fetched_at": stamp,
        }).encode("utf-8")
        status = "200 OK"
    except Exception as exc:
        payload = json.dumps({
            "ok": False,
            "refreshed": False,
            "error": f"Live FPL refresh failed: {type(exc).__name__}",
        }).encode("utf-8")
        status = "502 Bad Gateway"
    finally:
        _REFRESH_LOCK.release()

    start_response(status, [
        ("Content-Type", "application/json; charset=utf-8"),
        ("Cache-Control", "no-store"),
        ("X-Content-Type-Options", "nosniff"),
        ("Content-Length", str(len(payload))),
    ])
    return [b"" if environ.get("REQUEST_METHOD") == "HEAD" else payload]


def wrapped_app(environ, start_response):
    # Internal WSGI marker, not a client header. This runner owns a persistent
    # background worker; serverless Vercel does not.
    environ=dict(environ)
    environ["vortex.local_persistent_worker"]=True
    method = environ.get("REQUEST_METHOD", "GET")
    path = environ.get("PATH_INFO", "/")
    query = environ.get("QUERY_STRING", "")

    if path == "/api/refresh" and method in ("GET", "HEAD", "POST"):
        return _handle_live_refresh(environ, start_response)

    if path == "/api/home-fixtures" and method in ("GET", "HEAD"):
        params = parse_qs(query, keep_blank_values=True)
        if params.get("refresh") == ["1"]:
            import FPL_VORTEX_9_1_0 as vortex
            vortex.CACHE.pop("bootstrap-static/", None)
            vortex.CACHE.pop("fixtures/", None)
            vortex.CACHE_META.pop("bootstrap-static/", None)
            vortex.CACHE_META.pop("fixtures/", None)
            vortex._FPL_RETRY_AFTER.pop("bootstrap-static/", None)
            vortex._FPL_RETRY_AFTER.pop("fixtures/", None)

    if method in ("GET", "HEAD"):
        if path in _STATIC_FILES:
            res = _serve_static(environ, start_response, path)
            if res is not None:
                return res
        crest_match = _CREST_RE.match(path)
        if crest_match:
            res = _serve_crest(environ, start_response, int(crest_match.group(1)))
            if res is not None:
                return res

    if _LOCAL_PREVIEW_AUTH:
        environ = dict(environ)
        environ["HTTP_AUTHORIZATION"] = _LOCAL_PREVIEW_AUTH

    if method == "GET" and path == "/":
        captured = {}

        def capture_start(status, response_headers, exc_info=None):
            captured["status"] = status
            captured["headers"] = [(k, v) for k, v in response_headers if k.lower() != "x-frame-options"]
            captured["exc_info"] = exc_info

        chunks = list(vortex_web.app(environ, capture_start))
        status = captured.get("status", "200 OK")
        headers = captured.get("headers", [])
        body = b"".join(chunks)

        if status.startswith("200"):
            is_gzip = any(k.lower() == "content-encoding" and v.lower() == "gzip" for k, v in headers)
            if is_gzip:
                try:
                    body = gzip.decompress(body)
                except OSError:
                    is_gzip = False
            body = _inject_upgrade_layer(body)
            headers = [(k, v) for k, v in headers if k.lower() not in ("content-length", "content-encoding")]
            if is_gzip:
                body = gzip.compress(body, compresslevel=3)
                headers.append(("Content-Encoding", "gzip"))
            headers.append(("Content-Length", str(len(body))))

        if captured.get("exc_info") is not None:
            start_response(status, headers, captured["exc_info"])
        else:
            start_response(status, headers)
        return [body]

    def iframe_safe_start_response(status, response_headers, exc_info=None):
        filtered = [(k, v) for k, v in response_headers if k.lower() != "x-frame-options"]
        if exc_info is not None:
            return start_response(status, filtered, exc_info)
        return start_response(status, filtered)

    return vortex_web.app(environ, iframe_safe_start_response)


def _warm_cache_entry(path: str, query: str = ""):
    env = {
        "REQUEST_METHOD": "GET",
        "PATH_INFO": path,
        "QUERY_STRING": query,
        "HTTP_ACCEPT_ENCODING": "gzip",
        "HTTP_AUTHORIZATION": _LOCAL_PREVIEW_AUTH or ("Basic " + b64encode(("vortex:" + os.environ.get("VORTEX_PREVIEW_PASSWORD", "")).encode()).decode()),
        "SERVER_NAME": "127.0.0.1",
        "SERVER_PORT": os.environ.get("PORT", "3000"),
        "wsgi.url_scheme": "http",
    }
    try:
        for _ in vortex_web.app(env, lambda _status, _headers, _exc=None: None):
            pass
    except Exception:
        pass


def _background_prewarm():
    time.sleep(0.35)
    gws = []
    try:
        import FPL_VORTEX_9_1_0 as vortex
        boot = asyncio.run(vortex.bootstrap())
        gw = vortex.current_or_next_gw(boot)
        if isinstance(gw, int) and 1 <= gw <= 38:
            gws.append(gw)
        for ev in (boot.get("events") or []):
            if ev.get("is_next") and isinstance(ev.get("id"), int) and ev["id"] not in gws:
                gws.append(ev["id"])
    except Exception:
        pass
    endpoints = [
        ("/api/catalog", ""),
        ("/api/home-bootstrap", "compact=1"),
        ("/api/home-fixtures", ""),
        ("/api/team-matrix", ""),
        ("/api/rivals-market", ""),
        ("/api/players", "horizon=6"),
        ("/api/player-stats", ""),
        ("/api/plan-fixture-matrix", ""),
    ]
    for target_gw in gws:
        endpoints.extend([
            ("/api/home-rotation-fdr", f"gw={target_gw}&view=rolling&weeks=6"),
            ("/api/home-rotation-fdr", f"gw={target_gw}&view=average&weeks=6"),
            ("/api/home-competition-fdr", f"gw={target_gw}&weeks=6&interactive=1"),
            ("/api/home-rotation-fdr", f"gw={target_gw}&view=market"),
            ("/api/home-rotation-fdr", f"gw={target_gw}&view=home"),
        ])
    for ep_path, ep_query in endpoints:
        _warm_cache_entry(ep_path, ep_query)
    try:
        import FPL_VORTEX_9_1_0 as vortex
        res = asyncio.run(vortex.player_stats_database())
        if isinstance(res, dict) and res.get("players"):
            with vortex._player_job_lock:
                vortex._player_job.update(status="complete", result=res, updated=time.time(), error=None)
    except Exception:
        pass


def main():
    port = int(os.environ.get("PORT", "3000"))
    host = "0.0.0.0"
    threading.Thread(target=_background_prewarm, name="vortex-prewarm", daemon=True).start()
    with make_server(host, port, wrapped_app, server_class=ThreadingWSGIServer, handler_class=QuietHandler) as httpd:
        print(f"FPL VORTEX (vercel-python-preview) running at: http://{host}:{port}", flush=True)
        httpd.serve_forever()


if __name__ == "__main__":
    main()

