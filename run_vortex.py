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
if _ON_RENDER and len(os.environ.get("VORTEX_PREVIEW_PASSWORD", "")) < 24:
    raise RuntimeError("Configure the existing VORTEX_PREVIEW_PASSWORD in Render before serving the site.")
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
        if _ON_RENDER:
            raise RuntimeError(f"Render runtime missing required numerical dependency: {_mod_name}")
        if _mod_name not in sys.modules:
            sys.modules[_mod_name] = types.ModuleType(_mod_name)

import vortex_web  # noqa: E402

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


_PREVIEW_WORKSPACE_JS = r'''
/* VORTEX preview: official workspace and forecast computation have separate lifecycles. */
(function(){
'use strict';
const pendingText='Official squad ready · player forecasts awaiting a verified MY-FPL-DATA edition.';
const isNumber=v=>typeof v==='number'&&Number.isFinite(v);
let planFlight=null, optFlight=null, syncFlight=null;
function currentPlanningGW(){
  const n=Number(state.catalog?.events?.find(e=>e.is_next)?.id||state.teamMatrix?.gw||state.teamStateGW);
  if(Number.isInteger(n)&&n>=1&&n<=38)return n;
  const g=Number(state.gw);
  return Number.isInteger(g)&&g>=1&&g<38?g+1:null;
}
function rosterReady(){
  return Array.isArray(state.squad)&&state.squad.length===15&&new Set(state.squad.map(p=>+p.id)).size===15;
}
function forecastsReady(){
  const gw=currentPlanningGW(),h=gw?Math.min(10,39-gw):10;
  return rosterReady()&&state.squad.every(p=>p.forecast_coverage==='complete'&&isNumber(p.next_xpts)&&Array.isArray(p.weeks)&&p.weeks.length>=h&&p.weeks.slice(0,h).every((w,i)=>+w.gw===gw+i&&isNumber(w.xpts)&&isNumber(w.xmins)));
}
function officialWorkspace(horizon=11){
  if(!rosterReady())throw Error('Load your official 15-player squad on Home.');
  const gw=currentPlanningGW();
  if(!gw)throw Error('Next gameweek is not yet available.');
  horizon=Math.min(horizon,39-gw);
  const teamList=state.catalog?.teams||[], teams=new Map(teamList.map(t=>[+t.id,t]));
  const matrix=new Map((state.teamMatrix?.teams||[]).map(t=>[+t.id,t.weeks||[]]));
  const owned=new Map(state.squad.map(p=>[+p.id,p]));
  const catalog=Array.isArray(state.catalog?.players)?state.catalog.players:[];
  const srcBy=new Map(catalog.map(p=>[+p.id,p]));
  const all=new Set([...srcBy.keys(),...owned.keys()]);
  function row(id){
    const raw=srcBy.get(id)||{}, saved=owned.get(id)||{}, p={...raw,...saved};
    const tid=+p.team_id,t=teams.get(tid), short=p.team_short||t?.short_name||raw.team||p.team;
    const weeks=Array.from({length:horizon},(_,i)=>{
      const g=gw+i, f=matrix.get(tid)?.find(w=>+w.gw===g);
      return {gw:g,wi:i,xpts:null,xmins:null,coverage:'pending',fixtures:Array.isArray(f?.fixtures)?f.fixtures:[]};
    });
    return {...p,id,team_id:tid,team:t?.name||p.team,team_short:short,
      selected_by_percent:p.selected_by_percent??p.ownership??null,
      price_tenths: Number.isInteger(+raw.price_tenths)&&+raw.price_tenths>0?+raw.price_tenths:+p.price_tenths,
      next_xpts:null,horizon_xpts:null,xmins:null,xmins_confidence:'pending',
      forecast_coverage:'pending',forecast_at:null,source_ref:null,weeks};
  }
  const candidates=[...all].map(row);
  const by=new Map(candidates.map(p=>[+p.id,p]));
  const squad=state.squad.map(p=>by.get(+p.id));
  const L=currentLineup(), ids=a=>(a||[]).map(p=>+((typeof p==='object')?p.id:p));
  const star=ids(L.starters),bench=ids(L.bench);
  if(star.length!==11||bench.length!==4||new Set([...star,...bench]).size!==15||
     ![...star,...bench].every(id=>owned.has(id))||!tpLegalXi(star,squad)||!mpLegal(squad))
    throw Error('The Home lineup is incomplete. Set a legal XI and bench before opening the workspace.');
  const cap=+capId(),vice=+viceId();
  const captain=star.includes(cap)?cap:null, viceCaptain=star.includes(vice)&&vice!==captain?vice:null;
  if(captain==null||viceCaptain==null)throw Error('Choose your captain and vice-captain on Home.');
  let ft=Number(plannerWallet().ft);
  if(!Number.isInteger(ft)||ft<0||ft>5)ft=0;
  const bank=Number(state.bank);
  if(!Number.isInteger(bank)||bank<0)throw Error('The squad bank is missing or invalid. Sync Home.');
  const weeks=Array.from({length:horizon},(_,i)=>({gw:gw+i,wi:i,all_players:squad,
      starters:star.map(id=>by.get(id)),bench:bench.map(id=>by.get(id)),
      captain_id:captain,vice_id:viceCaptain,bank,ft_before:Math.min(5,ft+i),
      ft_after:Math.min(5,ft+i+1),score:null,score_net:null,base_xi:null,
      bench_points:null,autosub_ev:null,hits:0,transfers:[],active_chip:''}));
  return {_workspaceOnly:true,gw,horizon,candidates,paths:[{id:'baseline',label:'Official squad · unscored',style:'baseline',
      objective:'Manual workspace only; no forecast or transfer recommendation.',horizon_score:null,gross_score:null,
      total_transfers:0,hits:0,bank_final:bank,weeks}],
      model:{source:{status:state.catalog?.api_status==='live'?'Official roster · forecasts pending':'Saved official roster · forecasts pending',
        fdr_source:state.teamMatrix?.source||'Official fixtures',advanced_count:0,
        shared_matrix:state.teamMatrix||null}},forecast_pending:true};
}
function shortError(e){
  const m=String(e?.message||e||'');
  if(/roster|ROSTER_CHANGED|captured edition/i.test(m))return 'The current roster is not yet present in the verified forecast edition.';
  if(/502|503|504|timeout|timed out|busy|connection/i.test(m))return 'Forecast service is busy or unavailable. Retry when ready.';
  return 'Verified forecasts are unavailable. Your squad and drafts are unchanged.';
}
function banner(){
  if(!MP.data?._workspaceOnly)return;
  const r=document.getElementById('manualplan'), shell=r?.querySelector('.mp-shell')||r;
  if(!shell)return;
  let n=shell.querySelector('.vx-plan-workspace-status');
  if(!n){n=document.createElement('p');n.className='vx-plan-workspace-status mp-source';n.setAttribute('role','status');shell.prepend(n);}
  n.textContent=(MP.workspaceChecking?'Checking verified forecasts… ':pendingText+' ')+(MP.workspaceMessage||'');
}
function installPlan(data){
  const key=mpKey(),same=MP.key===key&&MP.data?.gw===data.gw&&MP.draft;
  const prev={data:MP.data,draft:MP.draft,weeks:MP.weeks,key:MP.key,loadedGw:MP.loadedGw};
  MP.key=key;MP.loadedGw=state.gw;MP.data=data;
  try{
    const d=same?MP.draft:mpRestoreDraft(storageJson(key,null));
    MP.weeks=mpRecalc(d);
    MP.draft=d;
    if(!same){MP.undo=[];MP.redo=[];MP.out=0;MP.subId=0;}
    MP.wi=Math.max(0,Math.min(MP.wi||0,MP.weeks.length-1));
    MP.error='';
  }catch(e){
    if(prev.data&&prev.weeks?.length){Object.assign(MP,prev);throw e;}
    // Never overwrite the saved draft on a failed replay; open a clean view.
    MP.draft=mpEmpty();MP.weeks=mpRecalc(MP.draft);
    MP.error='Saved draft needs review. It has not been overwritten.';
  }
  renderManualPlan();banner();
}
async function verifyPlan(){
  if(planFlight)return planFlight;
  if(!MP.data||MP.key!==mpKey())return false;
  const key=MP.key, gw=MP.data.gw, horizon=MP.data.horizon;
  MP.workspaceChecking=true;MP.workspaceMessage='';banner();
  const token=(async()=>{
    try{
      const sales=Object.fromEntries(state.squad.map(p=>[p.id,Math.max(1,Math.round(Number(p.selling_price_tenths??p.price_tenths)||0))]));
      const purchases=Object.fromEntries(state.squad.filter(p=>Number.isInteger(+p.purchase_price_tenths)&&+p.purchase_price_tenths>0).map(p=>[p.id,+p.purchase_price_tenths]));
      const d=await api('/api/planner-paths',{method:'POST',headers:{'content-type':'application/json'},
        body:JSON.stringify({ids:state.squad.map(p=>+p.id),bank:Math.max(0,Math.round(Number(state.bank)||0)),
          free_transfers:Math.max(0,Math.min(5,Math.round(Number(plannerWallet().ft??1)))),horizon,
          baseline_only:true,sale_prices:sales,purchase_prices:purchases,
          unverified_sell_ids:state.squad.filter(p=>p.sale_price_status==='unknown').map(p=>p.id),xmins_overrides:state.overrides}),
        timeout:60000,retries:0});
      if(mpKey()!==key||MP.key!==key||MP.data?.gw!==gw)return false;
      const first=d?.paths?.[0]?.weeks?.[0];
      if(!first||+d.gw!==gw||!Array.isArray(d.candidates)||!Array.isArray(first.all_players)||
         first.all_players.length!==15||first.all_players.map(p=>+p.id).sort((a,b)=>a-b).join(',')!==state.squad.map(p=>+p.id).sort((a,b)=>a-b).join(',')||
         !isNumber(first.score))throw Error('Verified baseline not available');
      installPlan(d);
      return true;
    }catch(e){
      if(MP.key===key){MP.workspaceMessage=shortError(e);if(!MP.data?._workspaceOnly)MP.error=MP.workspaceMessage;}
      return false;
    }finally{
      if(MP.key===key){MP.workspaceChecking=false;renderManualPlan();banner();}
    }
  })();
  planFlight=token;
  try{return await token}finally{if(planFlight===token)planFlight=null;}
}
const origRenderPlan=renderManualPlan;
renderManualPlan=function(){const ret=origRenderPlan.apply(this,arguments);banner();return ret;};
const origLoadPlan=mpLoad;
mpLoad=async function(force=false){
  if(!rosterReady())return origLoadPlan.apply(this,arguments);
  const key=mpKey();
  try{
    if(!MP.data||MP.key!==key||MP.loadedGw!==state.gw){
      if(!state.catalog?.players?.length){
        try{state.catalog=await api('/api/catalog',{timeout:12000,retries:0});}catch(e){}
      }
      if(mpKey()!==key)return;
      installPlan(officialWorkspace());
    }else renderManualPlan();
  }catch(e){MP.error=String(e.message||e);MP.loading=false;renderManualPlan();return;}
  // Do not make an expensive solve a prerequisite to opening a manual draft.
  if(force||forecastsReady())void verifyPlan();
};
mpPlanRefresh=async function(){
  if(MP.workspaceChecking)return;
  if(typeof mpCloseActionMenu==='function')mpCloseActionMenu();
  await mpLoad(false);
  if(MP.data)await verifyPlan();
};
function verifiedPlanner(){
  const t=state.teamPlanner, base=t?.data?.paths?.[0]?.weeks?.[0];
  return !!(t&&!t._bbInstantPreview&&!t.data?._workspaceOnly&&!state.tpError&&base&&+t.data.gw===currentPlanningGW()&&
    t.draftKey===tpDraftKey()&&
    isNumber(base.score)&&Array.isArray(base.all_players)&&base.all_players.length===15&&
    base.all_players.map(p=>+p.id).sort((a,b)=>a-b).join(',')===state.squad.map(p=>+p.id).sort((a,b)=>a-b).join(','));
}
window.vxPreviewCheckOptimize=async function(){
  if(optFlight)return optFlight;
  const task=(async()=>{
    state.tpError='';state._optEmptyResolved=false;
    try{await tpLoad(true);}catch(e){state.tpError=shortError(e);}
  })();
  optFlight=task;renderPlanner();
  try{await task;}finally{if(optFlight===task)optFlight=null;renderPlanner();}
};
window.vxPreviewSyncOfficial=async function(){
  if(syncFlight)return syncFlight;
  const mid=String(state.managerId||'');
  if(!mid){showTab('pitch');return;}
  const task=syncManager(true,mid);
  syncFlight=task;renderPlanner();
  try{await task;}finally{if(syncFlight===task)syncFlight=null;renderPlanner();}
};
window.vxPreviewRenderOptimize=function(root,host){
  if(!root?.classList.contains('active')||!rosterReady()||verifiedPlanner())return false;
  // The existing planner becomes available only after its verified baseline.
  // Never expose a heuristic replacement for canonical forecasts.
  const gw=currentPlanningGW(),L=currentLineup(), star=(L.starters||[]), bench=(L.bench||[]);
  const ft=Number(plannerWallet().ft),bank=Number(state.bank);
  const table=(label,players)=>'<section class="card"><h3>'+label+'</h3><table style="width:100%;border-spacing:0"><thead><tr><th style="text-align:left">Player</th><th>Price</th><th>xPts</th></tr></thead><tbody>'+players.map(p=>{
    const price=Number(p.price_tenths);return '<tr><td style="padding:5px 0"><b>'+esc(p.name)+'</b><small style="display:block">'+esc(p.team_short||p.team||'')+' · '+esc(p.position||'')+(+p.id===+capId()?' · C':+p.id===+viceId()?' · VC':'')+'</small></td><td style="text-align:center">'+(Number.isFinite(price)?money(price):'—')+'</td><td style="text-align:center">—</td></tr>';
  }).join('')+'</tbody></table></section>';
  const tab=state.tpTab||'planner',busy=!!(optFlight||state.tpWorkspaceLoading||state.tpRun);
  const tabs=[['planner','PLANNER'],['projections','PROJECTIONS'],['solver','SOLVER'],['edit','EDIT']];
  const right=tab==='edit'?'Your official squad, bank and saved free transfers are shared with Home. Sync again or edit the lineup on Home.':
    tab==='solver'?'The solver requires a fully verified canonical forecast. No new route, transfer, captain or chip recommendation can be calculated from the incomplete edition.':
    tab==='projections'?'Player xPts and expected minutes are unavailable until the verified forecast matches the official roster.':
    'Your current squad and manual Plan are ready. The forecast engine has not produced a new recommendation.';
  host.innerHTML='<div class="tpShell tp90 tp-pro-shell"><div class="tp-state-banner" role="status"><span>'+esc(pendingText)+'</span></div><div class="tp-pro-grid"><section class="tp-left-pane"><div class="tp-left-topbox"><div class="tp-metrics-bar"><div class="tp-kpis"><div class="tp-kpi"><span>GW</span><b>'+esc(gw||'—')+'</b></div><div class="tp-kpi"><span>GW PTS</span><b>—</b></div><div class="tp-kpi"><span>ITB</span><b>'+(Number.isFinite(bank)?money(bank):'—')+'</b></div><div class="tp-kpi"><span>FT</span><b>'+(Number.isInteger(ft)?ft:'—')+'</b></div></div></div></div>'+table('Starting XI',star)+table('Bench',bench)+'</section><section class="tp-right-pane"><div class="tp-right-topbar"><nav class="tp-main-tabs" role="tablist" aria-label="Optimize panels">'+tabs.map(([k,l])=>'<button type="button" role="tab" aria-selected="'+(tab===k)+'" class="'+(tab===k?'active':'')+'" onclick="state.tpTab=\''+k+'\';renderPlanner()">'+l+'</button>').join('')+'</nav></div><div class="tp-right-body"><div class="tp-card"><h3>Forecast data status</h3><p>'+esc(right)+'</p><p role="status">'+esc(busy?'Checking verified forecast…':state.tpError?shortError(state.tpError):'Forecast validation pending.')+'</p><div class="row"><button class="btn primary" onclick="vxPreviewCheckOptimize()" '+(busy?'disabled':'')+'>Check forecasts</button><button class="btn" onclick="vxPreviewSyncOfficial()" '+(syncFlight?'disabled':'')+'>Sync official squad</button><button class="btn" onclick="showTab(\'manualplan\')">Open Plan</button><button class="btn" onclick="showTab(\'pitch\')">Edit on Home</button></div></div></div></section></div></div>';
  return true;
};
/* Official fixtures are independent from forecast publication. Never label an
   unverified fixture feed as a blank or derive forecast numbers from it. */
const officialWeeks=new Map(),fixtureBackoff=new Map();
let fixtureFlight=null, statusFlight=null, statusMemo=null,statusAt=0,enrichFlight=null,recoveryFlight=null;
const oldFxTeam=mpFxTeam,oldMarketWeek=mpMarketWeek,oldFxEnsure=mpFxEnsure,oldCardForecasts=mpCardForecasts;
function officialWeekFor(id,g){
  const rec=officialWeeks.get(+g);
  if(!rec||Date.now()-rec.loadedAt>900000||!rec.teamIds.has(+id))return null;
  return {gw:+g,fixtures:rec.byTeam.get(+id)||[],source:'Official FPL'};
}
mpFxTeam=function(id,gws){
  const base=oldFxTeam.apply(this,arguments);
  if(!MP.data?._workspaceOnly)return base;
  return {weeks:gws.map(g=>officialWeekFor(id,g))};
};
mpMarketWeek=function(p,g){
  if(!MP.data?._workspaceOnly)return oldMarketWeek.apply(this,arguments);
  return officialWeekFor(p.team_id,g);
};
mpCardForecasts=function(p,w){
  const result=oldCardForecasts.apply(this,arguments);
  if(!MP.data?._workspaceOnly)return result;
  return result.replace(/title="GW(\d+) · Blank"/g,(match,g)=>officialWeekFor(p.team_id,+g)?match:'title="GW'+g+' · Fixtures pending"');
};
function redrawOfficialFixtures(){
  if(!document.querySelector('#manualplan.active')||!MP.data?._workspaceOnly)return;
  mpRefreshPitchForecasts();mpDrawMarket();
}
function parseOfficialWeek(d,g){
  if(d?.source!=='Official FPL'||d.gameweek!==g||d.stale!==false||
     !Array.isArray(d.fixtures)||!Array.isArray(d.teams))throw Error('Invalid official fixture feed');
  const catalog=state.catalog?.teams;
  if(!Array.isArray(catalog)||catalog.length!==20)throw Error('Official team catalogue pending');
  const positive=n=>Number.isInteger(n)&&n>0;
  const teamIds=new Set(catalog.map(t=>t.id)),teams=new Map(),byTeam=new Map(),seen=new Set();
  if(teamIds.size!==20||!catalog.every(t=>positive(t.id)))throw Error('Invalid official team catalogue');
  for(const t of d.teams){
    if(!positive(t.id)||!teamIds.has(t.id)||teams.has(t.id)||typeof t.short_name!=='string'||!t.short_name.trim())throw Error('Invalid fixture team');
    teams.set(t.id,t.short_name);
  }
  function add(id,opp,home,f){
    const opp_short=teams.get(opp);
    if(!opp_short)throw Error('Missing opponent identity');
    if(!byTeam.has(id))byTeam.set(id,[]);
    byTeam.get(id).push({id:f.id,opp_id:opp,opp_short,home,kickoff_time:f.kickoff_time,fdr:null,xg:null,cs_pct:null});
  }
  for(const f of d.fixtures){
    if(f.event!==g||!positive(f.id)||seen.has(f.id)||!teams.has(f.team_h)||!teams.has(f.team_a)||f.team_h===f.team_a)throw Error('Invalid fixture identity');
    seen.add(f.id);add(f.team_h,f.team_a,true,f);add(f.team_a,f.team_h,false,f);
  }
  return {teamIds,byTeam,loadedAt:Date.now()};
}
async function loadOfficialWeeks(){
  if(fixtureFlight)return fixtureFlight;
  if(!document.querySelector('#manualplan.active')||!MP.data?._workspaceOnly)return;
  const start=Number(MP.weeks[MP.wi]?.gw||MP.data.gw),now=Date.now();
  if(!Number.isInteger(start)||start<1||start>38)return;
  const wanted=Array.from({length:Math.min(5,39-start)},(_,i)=>start+i).filter(g=>now-(officialWeeks.get(g)?.loadedAt||0)>300000&&now>=(fixtureBackoff.get(g)||0));
  if(!wanted.length)return;
  const task=(async()=>{
    for(const g of wanted){
      if(!document.querySelector('#manualplan.active')||!MP.data?._workspaceOnly)break;
      try{
        const d=await api('/api/home-fixtures?gw='+g,{timeout:12000,retries:0});
        officialWeeks.set(g,parseOfficialWeek(d,g));fixtureBackoff.delete(g);
        if(g===wanted[0])redrawOfficialFixtures();
      }catch(e){fixtureBackoff.set(g,Date.now()+60000);}
    }
  })();
  fixtureFlight=task;
  try{await task}finally{
    if(fixtureFlight===task)fixtureFlight=null;
    redrawOfficialFixtures();
    if(MP.data?._workspaceOnly&&document.querySelector('#manualplan.active')&&Number(MP.weeks[MP.wi]?.gw||MP.data.gw)!==start)void loadOfficialWeeks();
  }
}
mpFxEnsure=async function(){if(MP.data?._workspaceOnly)return loadOfficialWeeks();return oldFxEnsure.apply(this,arguments);};
async function publicationStatus(){
  if(statusFlight)return statusFlight;
  if(statusMemo&&Date.now()-statusAt<120000)return statusMemo;
  const task=(async()=>{
    try{
      const d=await api('/api/preview-forecast-status',{timeout:15000,retries:0});
      if(d&&['pending','eligible'].includes(d.status)&&typeof d.code==='string')return d;
    }catch(e){}
    return {status:'pending',code:'SOURCE_UNAVAILABLE'};
  })();
  statusFlight=task;
  try{statusMemo=await task;statusAt=Date.now();return statusMemo;}
  finally{if(statusFlight===task)statusFlight=null;}
}
function eligible(s){
  return s?.status==='eligible'&&s.gameweek===currentPlanningGW()&&
    s.official_players===s.published_players&&Number.isInteger(s.official_players)&&s.official_players>0&&
    typeof s.edition==='string'&&/^[0-9a-f]{64}$/.test(s.edition);
}
function publicationMessage(s){
  if(s?.code==='ROSTER_CHANGED')return 'Forecast publication is updating its official player roster ('+s.published_players+'/'+s.official_players+'). Automatic retry is enabled.';
  if(s?.code==='GAMEWEEK_CHANGED'||s?.code==='STALE_EDITION')return 'Awaiting the current gameweek forecast publication. Automatic retry is enabled.';
  return 'Forecast source not ready. Your squad and manual plan remain available; automatic retry is enabled.';
}
const actualEnrich=enrichOfficialRoster,actualVerifyPlan=verifyPlan,actualOptimize=window.vxPreviewCheckOptimize;
enrichOfficialRoster=async function(mid,ticket){
  const status=await publicationStatus();
  if(!eligible(status)||ticket!==managerSyncSeq||String(state.managerId)!==String(mid)||state.source!=='manager'||!rosterReady())return;
  if(enrichFlight)return enrichFlight;
  const task=actualEnrich(mid,ticket);enrichFlight=task;
  try{return await task;}finally{if(enrichFlight===task)enrichFlight=null;}
};
verifyPlan=async function(){
  if(!MP.data||MP.key!==mpKey())return false;
  const key=MP.key,gw=MP.data.gw,status=await publicationStatus();
  if(MP.key!==key||MP.data?.gw!==gw||mpKey()!==key)return false;
  if(!eligible(status)){MP.workspaceMessage=publicationMessage(status);banner();return false;}
  return actualVerifyPlan.apply(this,arguments);
};
window.vxPreviewCheckOptimize=async function(){
  const mid=String(state.managerId||''),gw=currentPlanningGW(),status=await publicationStatus();
  if(mid!==String(state.managerId||'')||gw!==currentPlanningGW())return;
  if(!eligible(status)){
    state.tpError=publicationMessage(status);renderPlanner();return;
  }
  return actualOptimize.apply(this,arguments);
};
// Only a visible workspace retries a compatible edition, and all retries are
// bounded. The existing backend remains responsible for strict verification.
const attempts=new Map();
async function recoveryTick(){
  if(recoveryFlight||document.visibilityState==='hidden'||!rosterReady()||managerSyncPending||
     syncFlight||planFlight||optFlight||enrichFlight||state.tpRun||state.tpWorkspaceLoading||MP.workspaceChecking)return;
  const scope=document.querySelector('#manualplan.active')&&MP.data?._workspaceOnly?'plan':
    document.querySelector('#planner.active')&&!verifiedPlanner()?'optimize':
    document.querySelector('#pitch.active')&&state.source==='manager'&&!forecastsReady()?'home':null;
  if(!scope)return;
  if(scope==='plan')void loadOfficialWeeks();
  const mid=String(state.managerId||''),gw=currentPlanningGW(),ids=state.squad.map(p=>+p.id).sort((a,b)=>a-b).join(',');
  const task=(async()=>{
    const status=await publicationStatus();
    if(!eligible(status)||mid!==String(state.managerId||'')||gw!==currentPlanningGW()||
      ids!==state.squad.map(p=>+p.id).sort((a,b)=>a-b).join(','))return;
    const active=scope==='plan'?'#manualplan.active':scope==='optimize'?'#planner.active':'#pitch.active';
    if(!document.querySelector(active))return;
    const key=[scope,mid,gw,ids,status.edition].join('|'),prev=attempts.get(key);
    if(prev&&Date.now()<prev.next)return;
    const failures=(prev?.failures||0)+1;
    attempts.set(key,{failures,next:Date.now()+Math.min(900000,120000*Math.pow(2,failures-1))});
    if(attempts.size>48)attempts.delete(attempts.keys().next().value);
    if(scope==='plan')await verifyPlan();
    else if(scope==='optimize')await window.vxPreviewCheckOptimize();
    else await enrichOfficialRoster(mid,managerSyncSeq);
  })();
  recoveryFlight=task;
  try{await task;}catch(e){}finally{if(recoveryFlight===task)recoveryFlight=null;}
}
setTimeout(()=>void recoveryTick(),1500);
setInterval(()=>void recoveryTick(),120000);
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible')void recoveryTick();});
document.addEventListener('click',e=>{if(e.target instanceof Element&&e.target.closest('[data-tab]'))setTimeout(()=>void recoveryTick(),250);},true);

window.vxPreviewOfficialWorkspace=officialWorkspace;
window.vxPreviewForecastsReady=forecastsReady;
})();
'''


def _inject_upgrade_layer(html_bytes: bytes) -> bytes:
    text = html_bytes.decode("utf-8", errors="replace")
    text = text.replace('<meta name="theme-color" content="#061426">', '<meta name="theme-color" content="#0B101D">')
    text = text.replace('<meta name="theme-color" content="#0B0F17">', '<meta name="theme-color" content="#0B101D">')
    if "</head>" in text and "/design-system.css" not in text:
        text = text.replace("</head>", _HEAD_INJECT + "</head>", 1)
    if "</head>" in text and "/premium-readability.css" not in text:
        text = text.replace("</head>", '<link rel="stylesheet" href="/premium-readability.css?v=1"></head>', 1)
    # The official roster sync is lightweight even when a saved squad exists;
    # existing enrichment still verifies the model asynchronously.
    sync_anchor = "let rosterOnly=state.squad.length!==15;"
    if text.count(sync_anchor) == 1:
        text = text.replace(sync_anchor, "let rosterOnly=true;", 1)
    if "</body>" in text and "VORTEX preview: official workspace" not in text:
        text = text.replace("</body>", "<script>" + _PREVIEW_WORKSPACE_JS + "</script></body>", 1)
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


# Lightweight discovery is not forecast validation. The receipt never authorizes
# recommendations; it merely tells the UI when to try the existing strict reader.
_PREVIEW_RECEIPT_LOCK = threading.Lock()
_PREVIEW_RECEIPT_CACHE = {"until": 0.0, "result": None}


def _preview_receipt_hint(receipt, boot, *, now):
    """Return a bounded readiness hint, never player predictions."""
    from datetime import datetime, timezone, timedelta
    import re
    if not isinstance(receipt, dict) or not isinstance(boot, dict):
        raise ValueError("Invalid receipt or bootstrap")
    rows = boot.get("elements")
    events = boot.get("events")
    if not isinstance(rows, list) or not rows or not isinstance(events, list):
        raise ValueError("Invalid official bootstrap")
    ids = [p.get("id") for p in rows]
    if any(type(n) is not int or n <= 0 for n in ids) or len(set(ids)) != len(ids):
        raise ValueError("Invalid official player identities")
    def instant(value):
        if not isinstance(value, str):
            raise ValueError("Invalid publication timestamp")
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError("Missing time zone")
        return parsed.astimezone(timezone.utc)
    upcoming = [(instant(e["deadline_time"]), e["id"]) for e in events
                if e.get("deadline_time") and instant(e["deadline_time"]) > now]
    if not upcoming:
        return {"status": "pending", "code": "NO_NEXT_GAMEWEEK"}
    deadline, gw = min(upcoming)
    if type(gw) is not int or not 1 <= gw <= 38:
        raise ValueError("Invalid official gameweek")
    # The FPL season starts in the second half of the calendar year.
    season_start = deadline.year if deadline.month >= 7 else deadline.year - 1
    season = f"{season_start}-{(season_start + 1) % 100:02d}"
    count = (receipt.get("rows") or {}).get("player_horizon")
    digest = receipt.get("forecast_sha256")
    captured = instant(receipt.get("calculated_at"))
    if (receipt.get("schema_version") != 1 or receipt.get("through_gameweek") != 38
            or type(count) is not int or count <= 0
            or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
            or type(receipt.get("start_gameweek")) is not int):
        raise ValueError("Invalid publication receipt")
    result = {"status": "pending", "code": "ROSTER_CHANGED", "gameweek": gw,
              "published_players": count, "official_players": len(ids),
              "edition": digest, "calculated_at": captured.isoformat()}
    if receipt.get("season") != season or receipt.get("start_gameweek") != gw or instant(receipt.get("target_deadline")) != deadline:
        result["code"] = "GAMEWEEK_CHANGED"
    elif count != len(ids):
        pass  # Known mismatch: never download/parse the large edition just to rediscover it.
    elif not timedelta(minutes=-5) <= now - captured <= timedelta(hours=8) or captured >= deadline:
        result["code"] = "STALE_EDITION"
    else:
        result.update(status="eligible", code="RECEIPT_MATCH")
    return result


def _preview_fetch_receipt():
    from urllib.request import Request, urlopen
    from urllib.parse import urlsplit
    import vortex_math_bridge as vmb
    url = "https://raw.githubusercontent.com/" + vmb.REPOSITORY + "/main/" + vmb.FORECAST_RECEIPT
    request = Request(url, headers={"User-Agent": "Vortex-preview-readiness", "Cache-Control": "no-cache"})
    with urlopen(request, timeout=6) as response:
        final = urlsplit(response.geturl())
        if final.scheme != "https" or final.netloc != "raw.githubusercontent.com":
            raise ValueError("Unexpected forecast receipt redirect")
        raw = response.read(vmb.MAX_RECEIPT_BYTES + 1)
    return vmb._json(raw, vmb.MAX_RECEIPT_BYTES)


def _preview_forecast_status():
    from datetime import datetime, timezone
    now_m = time.monotonic()
    cached = _PREVIEW_RECEIPT_CACHE["result"]
    if cached is not None and now_m < _PREVIEW_RECEIPT_CACHE["until"]:
        return cached
    if not _PREVIEW_RECEIPT_LOCK.acquire(blocking=False):
        return {"status": "pending", "code": "CHECK_IN_PROGRESS"}
    try:
        cached = _PREVIEW_RECEIPT_CACHE["result"]
        if cached is not None and time.monotonic() < _PREVIEW_RECEIPT_CACHE["until"]:
            return cached
        try:
            import FPL_VORTEX_9_1_0 as vortex
            boot = asyncio.run(vortex.bootstrap())
            stamp = vortex.CACHE_META.get("bootstrap-static/", 0)
            if not stamp or time.time() - stamp > 1800:
                result = {"status": "pending", "code": "OFFICIAL_STALE"}
            else:
                result = _preview_receipt_hint(_preview_fetch_receipt(), boot, now=datetime.now(timezone.utc))
        except Exception as exc:
            # Do not expose network exception strings, headers, or credentials.
            _preview_log("receipt_check_unavailable", error=type(exc).__name__)
            result = {"status": "pending", "code": "SOURCE_UNAVAILABLE"}
        ttl = 30 if result["code"] in {"SOURCE_UNAVAILABLE", "OFFICIAL_STALE"} else 120
        _PREVIEW_RECEIPT_CACHE.update(until=time.monotonic() + ttl, result=result)
        _preview_log("receipt_check", **{k: result[k] for k in ("status", "code", "gameweek", "published_players", "official_players") if k in result})
        return result
    finally:
        _PREVIEW_RECEIPT_LOCK.release()


def _handle_preview_forecast_status(environ, start_response):
    payload = json.dumps(_preview_forecast_status(), separators=(",", ":")).encode("utf-8")
    start_response("200 OK", [("Content-Type", "application/json; charset=utf-8"),
                              ("Cache-Control", "no-store"),
                              ("X-Content-Type-Options", "nosniff"),
                              ("Content-Length", str(len(payload)))])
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
    if _LOCAL_PREVIEW_AUTH is None:
        password = os.environ.get("VORTEX_PREVIEW_PASSWORD", "")
        expected = "Basic " + b64encode(("vortex:" + password).encode()).decode()
        supplied = environ.get("HTTP_AUTHORIZATION", "")
        if len(password) < 24 or not hmac.compare_digest(supplied.encode(), expected.encode()):
            return vortex_web.app(environ, start_response)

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


def _preview_lazy_asset(path, raw):
    """Keep the official workspace available without hidden forecast jobs."""
    edits = {
        "/enhancements.js": [
            (b"    scheduleBackgroundPrefetch();",
             b"    /* Preview: load analytics only when their views are opened. */"),
        ],
        "/optimize_tab.js": [
            (b"  async function optEnsureSquadAndStart() {",
             b"  async function optEnsureSquadAndStart() {\n    if (!document.querySelector('#planner.active')) return;"),
            (b"    const host = ensureWorkspaceHost(root);",
             b"    const host = ensureWorkspaceHost(root);\n    if (typeof window.vxPreviewRenderOptimize === 'function' && window.vxPreviewRenderOptimize(root, host)) return;"),
        ],
        "/fix-bb-optimize.js": [
            (b"  window.vxBbEnsureInstantPlanner = function () {",
             b"  window.vxBbEnsureInstantPlanner = function () {\n    if (typeof window.vxPreviewForecastsReady === 'function') return false;"),
        ],
    }
    for before, after in edits.get(path, ()):
        if raw.count(before) != 1:
            _preview_log("asset_guard_unmatched", route=path)
            continue
        raw = raw.replace(before, after, 1)
        _preview_log("asset_guard_applied", route=path)
    return raw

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
    "/api/players", "/api/player-stats", "/api/player-advanced-stats",
    "/api/team-matrix", "/api/plan-fixture-matrix", "/api/home-history",
    "/api/home-competition-fdr", "/api/home-rotation-fdr", "/api/rivals-market",
    "/api/rivals/rank-ladder", "/api/planner-paths", "/api/planner-jobs",
    "/api/hub/vortex-math-candidate", "/api/hub/metrics",
    "/api/squad", "/api/optimize", "/api/transfers", "/api/chips",
    "/api/chip-strategy", "/api/chip-strategy-recalc", "/api/chip-candidates",
    "/api/backtest",
})
# Team and player editions independently decompress the large canonical
# publication. Never run multiple heavyweight preview requests at once.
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
    if path not in _PREVIEW_EXPENSIVE and path not in {"/api/catalog", "/api/health", "/api/home-fixtures", "/api/home-bootstrap", "/api/refresh", "/api/preview-forecast-status"}:
        route = "/api/" + path.split("/")[2] if is_api and len(path.split("/")) > 2 else "/"
        if route not in {"/api/manager-sync", "/api/manager", "/api/entry", "/api/live", "/api/rivals", "/api/mini-leagues", "/api/catalog"}:
            route = "/api/other" if is_api else "/"
    started = time.monotonic()
    status = "500"
    heavy = path in _PREVIEW_EXPENSIVE or (
        bool(re.fullmatch(r"/api/manager/\d+", path))
        and parse_qs(environ.get("QUERY_STRING", "")).get("roster_only") != ["1"]
    )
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


