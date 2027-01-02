"""AI Studio preview server for the real Vercel FPL VORTEX Python app (vortex_web:app).

Also serves the non-destructive UI/UX, Fluid Typography, Animated Charts, SEO, and
PWA upgrade layer from /ui_upgrade/ without modifying vortex_web.py or FDR code.
"""
from __future__ import annotations

import gzip
import hmac
import os
import secrets
import socketserver
import threading
from base64 import b64encode
from pathlib import Path
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

# Ensure vortex_web.py keeps its fail-closed auth intact when run directly on any host.
# When launched through this AI Studio preview wrapper without a valid >=24-char
# VORTEX_PREVIEW_PASSWORD (including short runtime placeholders), generate an
# ephemeral in-memory secret used solely for loopback middleware authorization.
_LOCAL_PREVIEW_AUTH = None
_ON_RENDER = os.environ.get("RENDER","").lower() == "true" or os.environ.get("VORTEX_HOST") == "render"
_PUBLIC_MODE_BOOT = os.environ.get("VORTEX_PUBLIC_MODE", "").strip().lower() in ("1", "true", "yes")
if _ON_RENDER and not _PUBLIC_MODE_BOOT and len(os.environ.get("VORTEX_PREVIEW_PASSWORD", "")) < 24:
    raise RuntimeError("Configure the existing VORTEX_PREVIEW_PASSWORD in Render before serving the site.")
if not _PUBLIC_MODE_BOOT and len(os.environ.get("VORTEX_PREVIEW_PASSWORD", "")) < 24:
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
        if _ON_RENDER:
            raise RuntimeError(f"Render runtime missing required numerical dependency: {_mod_name}")
        if _mod_name not in sys.modules:
            sys.modules[_mod_name] = types.ModuleType(_mod_name)

import vortex_web  # noqa: E402
from vortex_continuity import (
    _PREVIEW_WORKSPACE_JS, _preview_receipt_hint, _preview_forecast_status,
    _handle_preview_forecast_status, _preview_lazy_asset, apply_shell,
)

UI_DIR = Path(__file__).resolve().parent / "ui_upgrade"
ASSETS_CHIPS_DIR = Path(__file__).resolve().parent / "assets" / "chips"
LOGO_FILE = Path(__file__).resolve().parent / "public" / "assets" / "aistudio" / "logo_988005b6.png"

_STATIC_FILES = {
    "/premium-readability.css": (UI_DIR / "premium-readability.css", "text/css; charset=utf-8", "no-cache"),
    "/design-system.css": (UI_DIR / "design-system.css", "text/css; charset=utf-8", "no-cache"),
    "/home-redesign.css": (UI_DIR / "home-redesign.css", "text/css; charset=utf-8", "no-cache"),
    "/home-fix-1.css": (UI_DIR / "home-fix-1.css", "text/css; charset=utf-8", "no-cache"),
    "/home-fix-2.css": (UI_DIR / "home-fix-2.css", "text/css; charset=utf-8", "no-cache"),
    "/home-fix-3.css": (UI_DIR / "home-fix-3.css", "text/css; charset=utf-8", "no-cache"),
    "/fixtures-fix-4.css": (UI_DIR / "fixtures-fix-4.css", "text/css; charset=utf-8", "no-cache"),
    "/plan-fix-5.css": (UI_DIR / "plan-fix-5.css", "text/css; charset=utf-8", "no-cache"),
    "/plan-fix-6.css": (UI_DIR / "plan-fix-6.css", "text/css; charset=utf-8", "no-cache"),
    "/rivals-fix-7.css": (UI_DIR / "rivals-fix-7.css", "text/css; charset=utf-8", "no-cache"),
    "/rivals-fix-8.css": (UI_DIR / "rivals-fix-8.css", "text/css; charset=utf-8", "no-cache"),
    "/rivals-fix-a.css": (UI_DIR / "rivals-fix-a.css", "text/css; charset=utf-8", "no-cache"),
    "/rivals-fix-b.css": (UI_DIR / "rivals-fix-b.css", "text/css; charset=utf-8", "no-cache"),
    "/rivals-fix-c.css": (UI_DIR / "rivals-fix-c.css", "text/css; charset=utf-8", "no-cache"),
    "/minileague-fix-a.css": (UI_DIR / "minileague-fix-a.css", "text/css; charset=utf-8", "no-cache"),
    "/minileague-fix-b.css": (UI_DIR / "minileague-fix-b.css", "text/css; charset=utf-8", "no-cache"),
    "/minileague-fix-ac.css": (UI_DIR / "minileague-fix-ac.css", "text/css; charset=utf-8", "no-cache"),
    "/minileague-fix-at.css": (UI_DIR / "minileague-fix-at.css", "text/css; charset=utf-8", "no-cache"),
    "/minileague-fix-xy.css": (UI_DIR / "minileague-fix-xy.css", "text/css; charset=utf-8", "no-cache"),
    "/minileague-fix-bb.css": (UI_DIR / "minileague-fix-bb.css", "text/css; charset=utf-8", "no-cache"),
    "/ui-zz.css": (UI_DIR / "ui-zz.css", "text/css; charset=utf-8", "no-cache"),
    "/a1-light.css": (UI_DIR / "a1-light.css", "text/css; charset=utf-8", "no-cache"),
    "/a2-light-fixes.css": (UI_DIR / "a2-light-fixes.css", "text/css; charset=utf-8", "no-cache"),
    "/test-100-light.css": (UI_DIR / "test-100-light.css", "text/css; charset=utf-8", "no-cache"),
    "/test-bb-rank.css": (UI_DIR / "test-bb-rank.css", "text/css; charset=utf-8", "no-cache"),
    "/fix-c-prices.css": (UI_DIR / "fix-c-prices.css", "text/css; charset=utf-8", "no-cache"),
    "/fix-bb-optimize.css": (UI_DIR / "fix-bb-optimize.css", "text/css; charset=utf-8", "no-cache"),
    "/fix-100-share.css": (UI_DIR / "fix-100-share.css", "text/css; charset=utf-8", "no-cache"),
    "/home-pl-light.css": (UI_DIR / "home-pl-light.css", "text/css; charset=utf-8", "no-cache"),
    "/fixtures-pl-light.css": (UI_DIR / "fixtures-pl-light.css", "text/css; charset=utf-8", "no-cache"),
    "/pages-pl-light.css": (UI_DIR / "pages-pl-light.css", "text/css; charset=utf-8", "no-cache"),
    "/minileague-redesign.css": (UI_DIR / "minileague-redesign.css", "text/css; charset=utf-8", "no-cache"),
    "/enhancements.js": (UI_DIR / "enhancements.js", "application/javascript; charset=utf-8", "no-cache"),
    "/optimize_tab.js": (UI_DIR / "optimize_tab.js", "application/javascript; charset=utf-8", "no-cache"),
    "/test-bb-rank.js": (UI_DIR / "test-bb-rank.js", "application/javascript; charset=utf-8", "no-cache"),
    "/fix-c-prices.js": (UI_DIR / "fix-c-prices.js", "application/javascript; charset=utf-8", "no-cache"),
    "/fix-bb-optimize.js": (UI_DIR / "fix-bb-optimize.js", "application/javascript; charset=utf-8", "no-cache"),
    "/manifest.webmanifest": (UI_DIR / "manifest.webmanifest", "application/manifest+json; charset=utf-8", "public, max-age=3600"),
    "/manifest.json": (UI_DIR / "manifest.webmanifest", "application/manifest+json; charset=utf-8", "public, max-age=3600"),
    "/sw.js": (UI_DIR / "sw.js", "application/javascript; charset=utf-8", "no-cache"),
    "/icons/maskable-icon.svg": (UI_DIR / "maskable-icon.svg", "image/svg+xml; charset=utf-8", "public, max-age=86400"),
    "/assets/aistudio/logo_988005b6.png": (LOGO_FILE, "image/png", "public, max-age=86400"),
    "/public/assets/aistudio/logo_988005b6.png": (LOGO_FILE, "image/png", "public, max-age=86400"),
    "/assets/chips/WC-144.png": (ASSETS_CHIPS_DIR / ("WC-144.png" if (ASSETS_CHIPS_DIR / "WC-144.png").is_file() else "WC.png"), "image/png", "public, max-age=86400"),
    "/assets/chips/BB-144.png": (ASSETS_CHIPS_DIR / ("BB-144.png" if (ASSETS_CHIPS_DIR / "BB-144.png").is_file() else "BB.png"), "image/png", "public, max-age=86400"),
    "/assets/chips/TC-144.png": (ASSETS_CHIPS_DIR / ("TC-144.png" if (ASSETS_CHIPS_DIR / "TC-144.png").is_file() else "TC.png"), "image/png", "public, max-age=86400"),
    "/assets/chips/FH-144.png": (ASSETS_CHIPS_DIR / ("FH-144.png" if (ASSETS_CHIPS_DIR / "FH-144.png").is_file() else "FH.png"), "image/png", "public, max-age=86400"),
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
    '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=Inter:wght@400;500;600;700;800;900&display=swap">'
    '<link rel="stylesheet" href="/design-system.css?v=63">'
    + ('<link rel="stylesheet" href="/home-redesign.css?v=7">' if getattr(vortex_web, "HOME_REDESIGN_ENABLED", False) else '')
    + f'<script>window.VX_HOME_REDESIGN={"true" if getattr(vortex_web, "HOME_REDESIGN_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/home-fix-1.css?v=5">' if getattr(vortex_web, "HOME_FIX_1_ENABLED", False) else '')
    + f'<script>window.VX_HOME_FIX_1={"true" if getattr(vortex_web, "HOME_FIX_1_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/home-fix-2.css?v=2">' if getattr(vortex_web, "HOME_FIX_2_ENABLED", False) else '')
    + ('<link rel="stylesheet" href="/home-fix-3.css?v=1">' if getattr(vortex_web, "HOME_FIX_3_ENABLED", False) else '')
    + f'<script>window.VX_HOME_FIX_3={"true" if getattr(vortex_web, "HOME_FIX_3_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/fixtures-fix-4.css?v=3">' if getattr(vortex_web, "FIXTURES_FIX_4_ENABLED", False) else '')
    + ('<link rel="stylesheet" href="/plan-fix-5.css?v=3">' if getattr(vortex_web, "PLAN_FIX_5_ENABLED", False) else '')
    + ('<link rel="stylesheet" href="/plan-fix-6.css?v=1">' if getattr(vortex_web, "PLAN_FIX_6_ENABLED", False) else '')
    + ('<link rel="stylesheet" href="/rivals-fix-7.css?v=3">' if getattr(vortex_web, "RIVALS_FIX_7_ENABLED", False) else '')
    + ('<link rel="stylesheet" href="/rivals-fix-8.css?v=1">' if getattr(vortex_web, "RIVALS_FIX_8_ENABLED", False) else '')
    + f'<script>window.VX_RIVALS_FIX_8={"true" if getattr(vortex_web, "RIVALS_FIX_8_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/rivals-fix-a.css?v=1">' if getattr(vortex_web, "RIVALS_FIX_A_ENABLED", False) else '')
    + f'<script>window.VX_RIVALS_FIX_A={"true" if getattr(vortex_web, "RIVALS_FIX_A_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/rivals-fix-b.css?v=2">' if getattr(vortex_web, "RIVALS_FIX_B_ENABLED", False) else '')
    + ('<link rel="stylesheet" href="/rivals-fix-c.css?v=5">' if getattr(vortex_web, "RIVALS_FIX_C_ENABLED", False) else '')
    + f'<script>window.VX_RIVALS_FIX_C={"true" if getattr(vortex_web, "RIVALS_FIX_C_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/minileague-fix-a.css?v=2">' if getattr(vortex_web, "MINILEAGUE_FIX_A_ENABLED", False) else '')
    + f'<script>window.VX_MINILEAGUE_FIX_A={"true" if getattr(vortex_web, "MINILEAGUE_FIX_A_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/minileague-fix-b.css?v=1">' if getattr(vortex_web, "MINILEAGUE_FIX_B_ENABLED", False) else '')
    + f'<script>window.VX_MINILEAGUE_FIX_B={"true" if getattr(vortex_web, "MINILEAGUE_FIX_B_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/minileague-fix-ac.css?v=1">' if getattr(vortex_web, "MINILEAGUE_FIX_AC_ENABLED", False) else '')
    + f'<script>window.VX_MINILEAGUE_FIX_AC={"true" if getattr(vortex_web, "MINILEAGUE_FIX_AC_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/minileague-fix-at.css?v=2">' if getattr(vortex_web, "MINILEAGUE_FIX_AT_ENABLED", False) else '')
    + f'<script>window.VX_MINILEAGUE_FIX_AT={"true" if getattr(vortex_web, "MINILEAGUE_FIX_AT_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/minileague-fix-xy.css?v=3">' if getattr(vortex_web, "MINILEAGUE_FIX_XY_ENABLED", False) else '')
    + f'<script>window.VX_MINILEAGUE_FIX_XY={"true" if getattr(vortex_web, "MINILEAGUE_FIX_XY_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/ui-zz.css?v=3">' if getattr(vortex_web, "UI_ZZ_ENABLED", False) else '')
    + f'<script>window.VX_UI_ZZ={"true" if getattr(vortex_web, "UI_ZZ_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/a1-light.css?v=1">' if getattr(vortex_web, "UI_A1_ENABLED", False) else '')
    + f'<script>window.VX_UI_A1={"true" if getattr(vortex_web, "UI_A1_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/a2-light-fixes.css?v=1">' if getattr(vortex_web, "UI_A2_ENABLED", False) else '')
    + f'<script>window.VX_UI_A2={"true" if getattr(vortex_web, "UI_A2_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/test-100-light.css?v=3">' if getattr(vortex_web, "UI_TEST_100_ENABLED", False) else '')
    + f'<script>window.VX_UI_TEST_100={"true" if getattr(vortex_web, "UI_TEST_100_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/test-bb-rank.css?v=3">' if getattr(vortex_web, "UI_TEST_BB_ENABLED", False) else '')
    + f'<script>window.VX_UI_TEST_BB={"true" if getattr(vortex_web, "UI_TEST_BB_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/fix-c-prices.css?v=1">' if getattr(vortex_web, "UI_FIX_C_ENABLED", False) else '')
    + f'<script>window.VX_UI_FIX_C={"true" if getattr(vortex_web, "UI_FIX_C_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/fix-bb-optimize.css?v=3">' if getattr(vortex_web, "UI_FIX_BB_ENABLED", False) else '')
    + f'<script>window.VX_UI_FIX_BB={"true" if getattr(vortex_web, "UI_FIX_BB_ENABLED", False) else "false"};</script>'
    + f'<script>window.VX_UI_GG2={"true" if getattr(vortex_web, "UI_GG2_ENABLED", True) else "false"};</script>'
    + ('<link rel="stylesheet" href="/fix-100-share.css?v=4">' if getattr(vortex_web, "UI_FIX_100_ENABLED", False) else '')
    + f'<script>window.VX_UI_FIX_100={"true" if getattr(vortex_web, "UI_FIX_100_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/minileague-fix-bb.css?v=1">' if getattr(vortex_web, "MINILEAGUE_FIX_BB_ENABLED", False) else '')
    + f'<script>window.VX_MINILEAGUE_FIX_BB={"true" if getattr(vortex_web, "MINILEAGUE_FIX_BB_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/home-pl-light.css?v=1">' if getattr(vortex_web, "HOME_PL_LIGHT_ENABLED", False) else '')
    + f'<script>window.VX_HOME_PL_LIGHT={"true" if getattr(vortex_web, "HOME_PL_LIGHT_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/fixtures-pl-light.css?v=1">' if getattr(vortex_web, "FIXTURES_PL_LIGHT_ENABLED", False) else '')
    + f'<script>window.VX_FIXTURES_PL_LIGHT={"true" if getattr(vortex_web, "FIXTURES_PL_LIGHT_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/pages-pl-light.css?v=1">' if getattr(vortex_web, "PAGES_PL_LIGHT_ENABLED", False) else '')
    + f'<script>window.VX_PAGES_PL_LIGHT={"true" if getattr(vortex_web, "PAGES_PL_LIGHT_ENABLED", False) else "false"};</script>'
    + ('<link rel="stylesheet" href="/minileague-redesign.css?v=1">' if getattr(vortex_web, "MINILEAGUE_REDESIGN_ENABLED", False) else '')
    + f'<script>window.VX_MINILEAGUE_REDESIGN={"true" if getattr(vortex_web, "MINILEAGUE_REDESIGN_ENABLED", False) else "false"};</script>'
    + '<script src="/enhancements.js?v=42" defer></script>'
    '<script src="/optimize_tab.js?v=13" defer></script>'
    + ('<script src="/test-bb-rank.js?v=3" defer></script>' if getattr(vortex_web, "UI_TEST_BB_ENABLED", False) else '')
    + ('<script src="/fix-c-prices.js?v=1" defer></script>' if getattr(vortex_web, "UI_FIX_C_ENABLED", False) else '')
    + ('<script src="/fix-bb-optimize.js?v=3" defer></script>' if getattr(vortex_web, "UI_FIX_BB_ENABLED", False) else '')
)


class ThreadingWSGIServer(socketserver.ThreadingMixIn, WSGIServer):
    daemon_threads = True
    allow_reuse_address = True


class QuietHandler(WSGIRequestHandler):
    def log_message(self, format, *args):
        pass


_STATIC_CACHE: dict[str, tuple[bytes, bytes | None, str, str]] = {}
_STATIC_LOCK = threading.Lock()


def _serve_static(environ, start_response, path):
    entry = _STATIC_FILES.get(path)
    if not entry:
        return None
    file_path, content_type, cache_control = entry
    cached = _STATIC_CACHE.get(path)
    if cached is None:
        with _STATIC_LOCK:
            cached = _STATIC_CACHE.get(path)
            if cached is None:
                if not file_path.is_file():
                    return None
                raw = file_path.read_bytes()
                raw = _preview_lazy_asset(path, raw)
                compressible = any(t in content_type for t in ("text/", "javascript", "json", "svg"))
                gz = gzip.compress(raw, compresslevel=4) if compressible and len(raw) > 1024 else None
                cached = (raw, gz, content_type, cache_control)
                _STATIC_CACHE[path] = cached
    raw, gz, content_type, cache_control = cached
    accept_gz = gz is not None and "gzip" in environ.get("HTTP_ACCEPT_ENCODING", "").lower()
    body = gz if accept_gz else raw
    headers = [
        ("Content-Type", content_type),
        ("Cache-Control", cache_control),
        ("X-Content-Type-Options", "nosniff"),
    ]
    if accept_gz:
        headers.extend([("Content-Encoding", "gzip"), ("Vary", "Accept-Encoding")])
    headers.append(("Content-Length", str(len(body))))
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
    text = text.replace('<meta name="theme-color" content="#061426">', '<meta name="theme-color" content="#0B101D">')
    text = text.replace('<meta name="theme-color" content="#0B0F17">', '<meta name="theme-color" content="#0B101D">')
    if "</head>" in text and "/design-system.css" not in text:
        text = text.replace("</head>", _HEAD_INJECT + "</head>", 1)
    text = apply_shell(text)
    return text.encode("utf-8")


import asyncio
import json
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
        vortex_web.bust_live_caches(clear_history=True)
        with _ROOT_HTML_LOCK:
            _ROOT_HTML_CACHE.clear()
        with _STATIC_LOCK:
            _STATIC_CACHE.clear()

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


_ROOT_HTML_CACHE = {}
_ROOT_HTML_LOCK = threading.Lock()


def wrapped_app(environ, start_response):
    # Internal WSGI marker, not a client header. This runner owns a persistent
    # background worker; serverless Vercel does not.
    environ=dict(environ)
    environ["vortex.local_persistent_worker"]=True
    method = environ.get("REQUEST_METHOD", "GET")
    path = environ.get("PATH_INFO", "/")
    query = environ.get("QUERY_STRING", "")
    # Explicitly protect wrapper-owned routes and the cached HTML before
    # running a network fetch or reading the shared root cache.
    public_mode = vortex_web.is_public_mode()
    if _LOCAL_PREVIEW_AUTH is None and not public_mode:
        password = os.environ.get("VORTEX_PREVIEW_PASSWORD", "")
        expected = "Basic " + b64encode(("vortex:" + password).encode()).decode()
        supplied = environ.get("HTTP_AUTHORIZATION", "")
        if len(password) < 24 or not hmac.compare_digest(supplied.encode(), expected.encode()):
            return vortex_web.app(environ, start_response)

    allowed_rate, retry_after = vortex_web.check_rate_limit(environ, path, method)
    if not allowed_rate:
        return vortex_web._error(
            environ,
            start_response,
            429,
            "Too many requests. Please slow down and retry shortly.",
            [("Retry-After", str(retry_after))],
        )

    if path == "/api/refresh" and method in ("GET", "HEAD", "POST"):
        if public_mode:
            if not vortex_web._is_same_origin_post(environ):
                return vortex_web._error(environ, start_response, 403, "Cross-origin request rejected.")
            ok_refresh, cooldown_left = vortex_web.claim_refresh_slot()
            if not ok_refresh:
                return vortex_web._error(
                    environ,
                    start_response,
                    429,
                    "Refresh cooldown active. Please retry shortly.",
                    [("Retry-After", str(cooldown_left))],
                )
        return _handle_live_refresh(environ, start_response)

    if path == "/api/home-fixtures" and method in ("GET", "HEAD"):
        params = parse_qs(query, keep_blank_values=True)
        if params.get("refresh") == ["1"]:
            allow_bust = True
            if public_mode:
                allow_bust, _ = vortex_web.claim_refresh_slot()
            if allow_bust:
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

    if method in ("GET", "HEAD") and path == "/api/preview-forecast-status":
        return _handle_preview_forecast_status(environ, start_response)

    if method in ("GET", "HEAD") and path == "/":
        accept_gz = "gzip" in environ.get("HTTP_ACCEPT_ENCODING", "").lower()
        cached = _ROOT_HTML_CACHE.get("page")
        if cached is None:
            with _ROOT_HTML_LOCK:
                cached = _ROOT_HTML_CACHE.get("page")
                if cached is None:
                    captured = {}

                    def capture_start(status, response_headers, exc_info=None):
                        captured["status"] = status
                        captured["headers"] = [(k, v) for k, v in response_headers if k.lower() != "x-frame-options"]
                        captured["exc_info"] = exc_info

                    get_env = dict(environ, REQUEST_METHOD="GET", HTTP_ACCEPT_ENCODING="")
                    chunks = list(vortex_web.app(get_env, capture_start))
                    status = captured.get("status", "200 OK")
                    headers = captured.get("headers", [])
                    body = b"".join(chunks)
                    if status.startswith("200"):
                        is_gzip = any(k.lower() == "content-encoding" and v.lower() == "gzip" for k, v in headers)
                        if is_gzip:
                            try:
                                body = gzip.decompress(body)
                            except OSError:
                                pass
                        raw_body = _inject_upgrade_layer(body)
                        gz_body = gzip.compress(raw_body, compresslevel=3)
                        base_headers = [(k, v) for k, v in headers if k.lower() not in ("content-length", "content-encoding", "vary")]
                        cached = (status, base_headers, raw_body, gz_body)
                        _ROOT_HTML_CACHE["page"] = cached
                    else:
                        if captured.get("exc_info") is not None:
                            start_response(status, headers, captured["exc_info"])
                        else:
                            start_response(status, headers)
                        return [b"" if method == "HEAD" else body]
        status, base_headers, raw_body, gz_body = cached
        if accept_gz:
            out_body = gz_body
            out_headers = base_headers + [("Content-Encoding", "gzip"), ("Vary", "Accept-Encoding"), ("Content-Length", str(len(out_body)))]
        else:
            out_body = raw_body
            out_headers = base_headers + [("Content-Length", str(len(out_body)))]
        start_response(status, out_headers)
        return [b"" if method == "HEAD" else out_body]

    def iframe_safe_start_response(status, response_headers, exc_info=None):
        filtered = [(k, v) for k, v in response_headers if k.lower() != "x-frame-options"]
        if exc_info is not None:
            return start_response(status, filtered, exc_info)
        return start_response(status, filtered)

    return vortex_web.app(environ, iframe_safe_start_response)


def _preview_resources():
    """Best-effort runtime metrics: no request data, environment values or credentials."""
    result = {}
    try:
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith(("VmRSS:", "VmHWM:")):
                key, value = line.split(":", 1)
                result[key.lower() + "_mb"] = round(int(value.split()[0]) / 1024, 1)
    except (OSError, ValueError, IndexError):
        pass
    for name, key in (("memory.current", "cgroup_mb"), ("memory.max", "limit_mb")):
        try:
            value = (Path("/sys/fs/cgroup") / name).read_text().strip()
            if value != "max":
                result[key] = round(int(value) / (1024 * 1024), 1)
        except (OSError, ValueError):
            pass
    try:
        events = dict(line.split() for line in Path("/sys/fs/cgroup/memory.events").read_text().splitlines())
        result["oom_kills"] = int(events.get("oom_kill", "0"))
    except (OSError, ValueError):
        pass
    return result


_PREVIEW_EXPENSIVE = frozenset({
    "/api/players", "/api/player-stats",
    "/api/team-matrix", "/api/plan-fixture-matrix", "/api/home-history",
    "/api/home-competition-fdr", "/api/home-rotation-fdr", "/api/rivals-market",
    "/api/rivals/rank-ladder", "/api/planner-paths",
    "/api/hub/vortex-math-candidate", "/api/hub/metrics",
    "/api/squad", "/api/optimize", "/api/transfers", "/api/chips",
    "/api/chip-strategy", "/api/chip-strategy-recalc", "/api/chip-candidates",
    "/api/backtest",
})
# Team and player editions independently decompress the large canonical
# publication. Never run multiple heavyweight uncached preview requests at once,
# but let already-cached responses and background job launches bypass the queue.
_PREVIEW_FORECAST_SLOT = threading.BoundedSemaphore(1)


def _preview_log(event, **fields):
    print("[VORTEX PREVIEW] " + json.dumps({"event": event, **fields, **_preview_resources()}, separators=(",", ":")), flush=True)


def observed_app(environ, start_response):
    """Keep liveness independent from the official FPL and forecast providers."""
    path = environ.get("PATH_INFO", "/")
    method = environ.get("REQUEST_METHOD", "GET")
    if path == "/api/preview-health" and method in ("GET", "HEAD"):
        payload = b'{"ok":true,"service":"vortex-preview","kind":"liveness"}'
        start_response("200 OK", [("Content-Type", "application/json; charset=utf-8"),
                                 ("Cache-Control", "no-store"), ("Content-Length", str(len(payload)))])
        if method != "HEAD":
            yield payload
        return

    # Record only route families and completion status, never manager IDs,
    # query strings, headers, request bodies or authentication data.
    is_api = path.startswith("/api/")
    route = re.sub(r"/[0-9]+(?=/|$)", "/:id", path)
    route = re.sub(r"/[0-9a-f]{24,}(?=/|$)", "/:job", route)
    # Unknown/dynamic values are not emitted; fixed path families are safe.
    if path not in _PREVIEW_EXPENSIVE and path not in {"/api/catalog", "/api/health", "/api/home-fixtures", "/api/home-bootstrap", "/api/refresh", "/api/preview-forecast-status", "/api/planner-jobs", "/api/player-advanced-stats"}:
        route = "/api/" + path.split("/")[2] if is_api and len(path.split("/")) > 2 else "/"
        if route not in {"/api/manager-sync", "/api/manager", "/api/entry", "/api/live", "/api/rivals", "/api/mini-leagues", "/api/catalog"}:
            route = "/api/other" if is_api else "/"
    started = time.monotonic()
    status = "500"
    query = environ.get("QUERY_STRING", "")
    qs = parse_qs(query, keep_blank_values=True) if query else {}
    heavy = path in _PREVIEW_EXPENSIVE or (
        bool(re.fullmatch(r"/api/manager/\d+", path))
        and qs.get("roster_only") != ["1"]
    )
    if heavy and method in ("GET", "HEAD") and qs.get("refresh") != ["1"]:
        try:
            if vortex_web._api_cache_get((path, query)) is not None:
                heavy = False
        except Exception:
            pass
    acquired = False
    if heavy:
        acquired = _PREVIEW_FORECAST_SLOT.acquire(timeout=40)
        if not acquired:
            _preview_log("forecast_queue_busy", route=route)
            payload = b'{"error":"Forecast calculation is busy. Please retry shortly."}'
            start_response("503 Service Unavailable", [("Content-Type", "application/json; charset=utf-8"),
                 ("Cache-Control", "no-store"), ("Retry-After", "5"), ("Content-Length", str(len(payload)))])
            if method != "HEAD":
                yield payload
            return
        _preview_log("request_start", route=route)

    def capture_status(value, headers, exc_info=None):
        nonlocal status
        status = value.split(" ", 1)[0]
        if exc_info is not None:
            return start_response(value, headers, exc_info)
        return start_response(value, headers)

    result = None
    try:
        result = wrapped_app(environ, capture_status)
        yield from result
    finally:
        if result is not None and hasattr(result, "close"):
            result.close()
        elapsed = round(time.monotonic() - started, 2)
        if acquired:
            _PREVIEW_FORECAST_SLOT.release()
        if is_api and (heavy or elapsed >= 3 or status.startswith("5")):
            _preview_log("request_end", route=route, status=status, seconds=elapsed)


def _background_prewarm():
    # Pre-render only the local HTML shell. Forecast editions, histories and
    # analytics are loaded by their own routes on demand, not all at boot.
    # The old eager batch populated many large caches concurrently with the
    # initial browser requests in this resource-constrained preview.
    try:
        for _ in wrapped_app({
            "REQUEST_METHOD": "GET",
            "PATH_INFO": "/",
            "QUERY_STRING": "",
            "HTTP_ACCEPT_ENCODING": "gzip",
            "HTTP_AUTHORIZATION": _LOCAL_PREVIEW_AUTH or ("Basic " + b64encode(("vortex:" + os.environ.get("VORTEX_PREVIEW_PASSWORD", "")).encode()).decode()),
            "SERVER_NAME": "127.0.0.1",
            "SERVER_PORT": os.environ.get("PORT", "3000"),
            "wsgi.url_scheme": "http",
        }, lambda _s, _h, _e=None: None):
            pass
        _preview_log("shell_ready")
    except Exception as exc:
        _preview_log("shell_error", error=type(exc).__name__)
    if os.environ.get("VORTEX_DISABLE_PREWARM") == "1":
        return
    try:
        import FPL_VORTEX_9_1_0 as vortex
        boot = asyncio.run(vortex.bootstrap())
        fx = asyncio.run(vortex.fixtures())
        try:
            _preview_forecast_status()
        except Exception:
            pass
        if boot and fx and _PREVIEW_FORECAST_SLOT.acquire(timeout=15):
            try:
                vortex.current_candidate(boot, fx)
                vortex.current_team_edition(boot, fx)
                asyncio.run(vortex.team_matrix(10))
            finally:
                _PREVIEW_FORECAST_SLOT.release()
            _preview_log("forecasts_prewarmed")
    except Exception as exc:
        _preview_log("forecast_prewarm_error", error=type(exc).__name__)


def main():
    port = int(os.environ.get("PORT", "3000"))
    host = "0.0.0.0"
    with make_server(host, port, observed_app, server_class=ThreadingWSGIServer, handler_class=QuietHandler) as httpd:
        print(f"FPL VORTEX (vercel-python-preview) running at: http://{host}:{port}", flush=True)
        _preview_log("server_ready", startup_mode="shell_only")
        threading.Thread(target=_background_prewarm, name="vortex-prewarm", daemon=True).start()
        httpd.serve_forever()


if __name__ == "__main__":
    main()


