"""Authenticated VORTEX web adapter. All computation completes in the request.

The original local app remains unchanged. Browser-side calls replace process-local
job polling, so a second invocation never needs the first invocation's memory.
"""
import gzip
import hmac
import io
import json
import math
import os
import re
import threading
import time
from base64 import b64encode
from http import HTTPStatus
from urllib.parse import quote, parse_qs

import FPL_VORTEX_9_1_0 as vortex
import home_pitch_matrix
import home_history
import graphic_share
import rival_tracker
import mini_league
import plan_pitch_controls
import asyncio

def _yt_feed_four(xml, cid):
    """Same channel and feed validation; retain four newest unique uploads."""
    import xml.etree.ElementTree as ET
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
    rows = []
    for entry in ET.fromstring(xml).findall("a:entry", ns):
        vid = entry.findtext("yt:videoId", default="", namespaces=ns)
        owner = entry.findtext("yt:channelId", default="", namespaces=ns)
        if owner != cid or not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
            continue
        rows.append({"video_id": vid, "title": entry.findtext("a:title", default="FPL VORTEX", namespaces=ns),
                     "published": entry.findtext("a:published", default="", namespaces=ns),
                     "channel_id": cid, "stale": False})
    rows.sort(key=lambda row: row["published"], reverse=True)
    unique = list({row["video_id"]: row for row in reversed(rows)}.values())
    unique.sort(key=lambda row: row["published"], reverse=True)
    if not unique:
        raise ValueError("No public uploads returned")
    return {**unique[0], "videos": unique[:4]}


vortex._yt_feed_latest = _yt_feed_four


_slots = threading.BoundedSemaphore(2)
_history_lock = threading.Lock()
_history_cache = None
_history_cached_at = 0.0
_MAX_BODY = 128 * 1024
_POST = {"/api/squad", "/api/optimize", "/api/transfers", "/api/planner-paths",
         "/api/chips", "/api/chip-strategy", "/api/chip-strategy-recalc", "/api/chip-candidates"}
vortex.CACHE_DIR = "/tmp/vortex-cache"
os.makedirs(vortex.CACHE_DIR, exist_ok=True)


def _replace_once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError("VORTEX web integration anchor changed")
    return text.replace(old, new, 1)


def _replace_between(text, start, end, replacement):
    if text.count(start) != 1:
        raise RuntimeError("VORTEX web integration start changed")
    i = text.index(start)
    j = text.index(end, i)
    return text[:i] + replacement + text[j:]


def web_html():
    page = home_pitch_matrix.apply(vortex.HTML)
    page = _replace_between(page, "    let job, savedJob=null; const signature=JSON.stringify(body);",
        "    const data = status.result;",
        """    run.message='Computing VORTEX paths · keep this tab open';tpUpdateProgress(run);
    const result=await api('/api/planner-paths',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body),timeout:295000,retries:0});
    const status={result};run.percent=100;run.message='Analysis complete';tpUpdateProgress(run);
""")
    page = _replace_between(page, "let job=await api('/api/planner-jobs',", "if(!final.result?.paths?.length)",
        "let final={result:await api('/api/planner-paths',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body),timeout:295000,retries:0})};")
    page = _replace_between(page, "  try{let failures=0,first=true;", "  }catch(e){v.refreshMessage='Refresh failed",
        """  try{
    let data=await api('/api/player-stats',{timeout:295000,retries:0});
    v.rows=data.players||[];v.meta=data;v.updated=Date.now()/1000;state.playerDb=v.rows;
    if(data.matrix){state.teamMatrix=data.matrix;HOME.tm=data.matrix;try{renderTeamMatrix();homeRender()}catch(e){console.warn('Home matrix repaint',e)}}
    v.refreshMessage='';drawPlayerDb();
""")
    page = _replace_once(page, "let {timeout=22000,retries=0,...fetchOpt}=opt;",
        "let {timeout=295000,retries=0,...fetchOpt}=opt;")
    page = _replace_once(page, "if(e.httpStatus&&e.httpStatus<500)throw e;", "if(e.httpStatus&&e.httpStatus<500&&e.httpStatus!==429)throw e;")
    page = _replace_once(page, "Math.min(5000,700*2**attempt)", "Math.min(12000,2500*2**attempt)")
    page = _replace_once(page, "let {timeout=295000,retries=0,...fetchOpt}=opt;", "let {timeout=295000,retries=3,...fetchOpt}=opt;if(fetchOpt.method==='POST')retries=0;")
    page = page.replace("Check the VORTEX server in Terminal.", "Retry after the server finishes or check the deployment logs.")
    page = page.replace("Check that VORTEX is still running in Terminal.", "Check the network or deployment status.")
    page = _replace_between(page, "navigator.serviceWorker.register('/sw.js?v=", ".catch(()=>{})",
        "navigator.serviceWorker.getRegistrations().then(rs=>Promise.all(rs.map(r=>r.unregister())))")
    # Live rank sampling has separate state and remains explicitly unavailable in this hosted beta.
    page = _replace_once(page, "async function liveRankStart(){",
        "async function liveRankStart(){toast('Live-rank sampling requires a durable worker and is not available in the hosted beta.');return;")
    return plan_pitch_controls.apply(mini_league.apply(rival_tracker.apply(graphic_share.apply(page))))


def _response(environ, start_response, code, body, content_type="application/json; charset=utf-8", extra=()):
    headers = [("Content-Type", content_type), ("Cache-Control", "no-store"),
               ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"),
               ("Referrer-Policy", "no-referrer")]
    if len(body) > 16384 and "gzip" in environ.get("HTTP_ACCEPT_ENCODING", "").lower() and ("json" in content_type or "text/" in content_type):
        body = gzip.compress(body, compresslevel=3)
        headers.extend([("Content-Encoding", "gzip"), ("Vary", "Accept-Encoding")])
    headers.append(("Content-Length", str(len(body))))
    start_response(f"{code} {HTTPStatus(code).phrase}", headers + list(extra))
    return [b"" if environ.get("REQUEST_METHOD") == "HEAD" else body]


def _error(environ, start_response, code, message, extra=()):
    return _response(environ, start_response, code, json.dumps({"error": message}).encode(), extra=extra)


class _Request(vortex.VortexHandler):
    def _headers(self, code=200, ctype="application/json; charset=utf-8", length=None):
        self.code, self.content_type = code, ctype


def _validate_payload(data):
    if not isinstance(data, dict) or len(data) > 32:
        raise ValueError("Expected a bounded JSON object")
    for key, value in data.items():
        if isinstance(value, list) and len(value) > 100:
            raise ValueError("Too many list entries")
        if isinstance(value, dict) and len(value) > 100:
            raise ValueError("Too many mapping entries")
    bounds = {"horizon": (1,10), "start_gw": (0,38), "runs": (0,20),
              "budget": (0,2000), "bank": (0,2000), "free_transfers": (0,5),
              "max_hits": (0,2), "min_xmins": (0,90)}
    for key, (lo,hi) in bounds.items():
        if key in data and (type(data[key]) is not int or not lo <= data[key] <= hi):
            raise ValueError("Invalid " + key)
    return data


def app(environ, start_response):
    global _history_cache, _history_cached_at
    err = lambda code, msg, extra=(): _error(environ, start_response, code, msg, extra)
    # Vercel Standard Protection authenticates preview traffic at the edge.
    # Do not enable this path on a public deployment or another hosting platform.
    vercel_preview = (os.environ.get("VERCEL") == "1"
                      and os.environ.get("VERCEL_ENV") == "preview"
                      and os.environ.get("VERCEL_PROJECT_ID") == "prj_TnVh4fWpTcoLHSsa3JdVspTMscbU")
    if not vercel_preview:
        password = os.environ.get("VORTEX_PREVIEW_PASSWORD", "")
        if len(password) < 24:
            return err(503, "Preview access is not configured.")
        expected = "Basic " + b64encode(("vortex:" + password).encode()).decode()
        supplied = environ.get("HTTP_AUTHORIZATION", "")
        if not hmac.compare_digest(supplied.encode(), expected.encode()):
            return err(401, "Preview login required.", [("WWW-Authenticate", 'Basic realm="VORTEX preview", charset="UTF-8"')])

    method = environ.get("REQUEST_METHOD", "GET")
    path = environ.get("PATH_INFO", "/")
    query = environ.get("QUERY_STRING", "")
    if len(path) + len(query) > 4096:
        return err(414, "Request URL too long.")
    if method not in ("GET", "HEAD", "POST"):
        return err(405, "Method not allowed.", [("Allow", "GET, HEAD, POST")])
    if path in ("/api/player-stats-job", "/api/planner-jobs", "/api/refresh", "/sw.js") or path.startswith(("/api/planner-jobs/", "/api/live-rank/")):
        return err(503, "This endpoint requires a persistent worker or is disabled in hosted mode.")
    body = b""
    if method == "POST":
        if path not in _POST:
            return err(404, "Unknown route.")
        if environ.get("HTTP_SEC_FETCH_SITE") in ("cross-site", "same-site"):
            return err(403, "Cross-origin request rejected.")
        origin = environ.get("HTTP_ORIGIN")
        host = environ.get("HTTP_HOST")
        if origin and origin != "https://" + str(host) and not (environ.get("VERCEL") != "1" and origin == "http://" + str(host)):
            return err(403, "Cross-origin request rejected.")
        if environ.get("CONTENT_TYPE", "").split(";")[0].strip().lower() != "application/json":
            return err(415, "JSON required.")
        try:
            length = int(environ.get("CONTENT_LENGTH") or "0")
            if not 0 < length <= _MAX_BODY:
                return err(413, "Invalid request size.")
            body = environ["wsgi.input"].read(length)
            _validate_payload(json.loads(body, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x))))
        except (ValueError, TypeError, KeyError, UnicodeError, RecursionError):
            return err(400, "Invalid JSON request.")
    if not _slots.acquire(timeout=5):
        return err(429, "Hosted preview is busy. Retry shortly.", [("Retry-After", "5")])
    try:
        # Plan-only season fixture range; reuse the canonical Home matrix builder.
        # The default ten-GW route and every projection/replay path stay unchanged.
        if path == "/api/plan-fixture-matrix" and method in ("GET", "HEAD"):
            try:
                result = asyncio.run(vortex.team_matrix(38, plan_season=True))
            except Exception:
                return err(502, "Fresh canonical VORTEX fixture difficulty unavailable.")
            return _response(environ, start_response, 200, json.dumps(result, ensure_ascii=False).encode())
        if path.startswith("/api/mini-leagues/") and method == "GET":
            parts = path.removeprefix("/api/mini-leagues/").split("/")
            if not parts or not rival_tracker.valid_id(parts[0]):
                return err(400, "Invalid manager.")
            try:
                if len(parts) == 1:
                    result = asyncio.run(mini_league.directory(int(parts[0])))
                elif len(parts) == 5 and parts[1] in ("classic","h2h") and rival_tracker.valid_id(parts[2]) and all(p.isdigit() and len(p)<=7 for p in parts[3:]):
                    result = asyncio.run(mini_league.standings(int(parts[0]),parts[1],int(parts[2]),int(parts[3]),int(parts[4])))
                else:
                    return err(400, "Invalid league request.")
            except ValueError:
                return err(404, "Published league data unavailable.")
            except Exception:
                return err(502, "Official FPL league temporarily unavailable.")
            return _response(environ,start_response,200,json.dumps(result,ensure_ascii=False).encode())
        if path == "/api/rivals-market" and method != "POST":
            try:
                result = asyncio.run(rival_tracker.market_snapshot())
            except Exception:
                return err(502, "Official FPL transfer market temporarily unavailable.")
            return _response(environ, start_response, 200, json.dumps(result, ensure_ascii=False).encode())
        if path.startswith("/api/rivals/") and method != "POST":
            parts = path.removeprefix("/api/rivals/").split("/")
            if len(parts) == 3 and parts[1] == "rank-insights":
                if not rival_tracker.valid_id(parts[0]) or parts[2] not in ("10000","100000"):
                    return err(400, "Invalid manager or rank group.")
                try:
                    result = asyncio.run(rival_tracker.rank_snapshot(int(parts[0]), int(parts[2])))
                except ValueError:
                    return err(404, "Published rank insights unavailable.")
                except Exception:
                    return err(502, "Official FPL rank data temporarily unavailable.")
                return _response(environ, start_response, 200, json.dumps(result, ensure_ascii=False).encode())
            if len(parts) == 3 and parts[1] == "transfers":
                if not rival_tracker.valid_id(parts[0]) or not parts[2].isdigit() or len(parts[2]) > 2 or not 1 <= int(parts[2]) <= 38:
                    return err(400, "Invalid FPL manager ID or gameweek.")
                try:
                    result = asyncio.run(rival_tracker.transfer_snapshot(int(parts[0]), int(parts[2])))
                except ValueError:
                    return err(404, "Published transfers unavailable.")
                except Exception:
                    return err(502, "Public FPL transfer data temporarily unavailable.")
                return _response(environ, start_response, 200, json.dumps(result, ensure_ascii=False).encode())
            if len(parts) == 3 and parts[1] == "gw":
                if not rival_tracker.valid_id(parts[0]) or not parts[2].isdigit() or len(parts[2]) > 2 or not 1 <= int(parts[2]) <= 38:
                    return err(400, "Invalid FPL manager ID or gameweek.")
                try:
                    result = asyncio.run(rival_tracker.historical_snapshot(int(parts[0]), int(parts[2])))
                except ValueError:
                    return err(404, "Historical squad unavailable.")
                except Exception:
                    return err(502, "Public FPL historical data temporarily unavailable.")
                return _response(environ, start_response, 200, json.dumps(result, ensure_ascii=False).encode())
            mid = path.removeprefix("/api/rivals/")
            if not rival_tracker.valid_id(mid):
                return err(400, "Invalid FPL manager ID.")
            try:
                result = asyncio.run(rival_tracker.manager_snapshot(int(mid)))
            except ValueError:
                return err(404, "Manager unavailable.")
            except Exception:
                return err(502, "Public FPL manager data temporarily unavailable.")
            return _response(environ, start_response, 200, json.dumps(result, ensure_ascii=False).encode())
        if path == "/api/share-image" and method != "POST":
            image_url = parse_qs(query).get("url", [""])[0]
            if not graphic_share.allowed_image(image_url):
                return err(400, "Unsupported image URL.")
            try:
                data, mime = graphic_share.fetch_image(image_url)
                return _response(environ, start_response, 200, data, mime)
            except Exception:
                return err(502, "Image unavailable.")
        if path == "/api/home-bootstrap" and method != "POST":
            boot = asyncio.run(vortex.bootstrap())
            from datetime import datetime, timezone
            stamp = vortex.CACHE_META.get("bootstrap-static/", 0)
            meta = {"fetched_at": datetime.fromtimestamp(stamp, timezone.utc).isoformat() if stamp else None,
                    "stale": not stamp or time.time() - stamp > 1800}
            return _response(environ, start_response, 200, json.dumps({**boot, "_vortex_source": meta}, ensure_ascii=False).encode())
        if path == "/api/home-history" and method != "POST":
            with _history_lock:
                now = time.monotonic()
                if _history_cache is None or now - _history_cached_at >= 1800:
                    data = asyncio.run(home_history.home_history())
                    if not data.get("available"):
                        if _history_cache is None:
                            return err(502, "Official gameweek history temporarily unavailable.")
                    elif _history_cache is None or len(data["available"]) >= len(_history_cache["available"]):
                        _history_cache = data
                        _history_cached_at = now
                data = _history_cache
            return _response(environ, start_response, 200, json.dumps(data, ensure_ascii=False).encode())
        if path == "/" and method != "POST":
            return _response(environ, start_response, 200, web_html().encode(), "text/html; charset=utf-8")
        request = object.__new__(_Request)
        request.path = quote(path, safe="/:@-._~") + ("?" + query if query else "")
        request.headers = {"Content-Length": str(len(body))}
        request.rfile = io.BytesIO(body)
        request.wfile = io.BytesIO()
        request.code = 500
        request.content_type = "application/json; charset=utf-8"
        if method == "POST":
            request.do_POST()
        else:
            request.do_GET()
        if request.code >= 500:
            return err(502, "VORTEX could not complete the request.")
        return _response(environ, start_response, request.code, request.wfile.getvalue(), request.content_type)
    except Exception:
        return err(500, "Hosted request failed.")
    finally:
        _slots.release()
