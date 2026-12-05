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
import asyncio
import home_layout
from pathlib import Path

_slots = threading.BoundedSemaphore(2)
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
    page = home_layout.apply(vortex.HTML)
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
    page = page.replace("Check the VORTEX server in Terminal.", "Retry after the server finishes or check the deployment logs.")
    page = page.replace("Check that VORTEX is still running in Terminal.", "Check the network or deployment status.")
    page = _replace_between(page, "navigator.serviceWorker.register('/sw.js?v=", ".catch(()=>{})",
        "navigator.serviceWorker.getRegistrations().then(rs=>Promise.all(rs.map(r=>r.unregister())))")
    # Live rank sampling has separate state and remains explicitly unavailable in this hosted beta.
    page = _replace_once(page, "async function liveRankStart(){",
        "async function liveRankStart(){toast('Live-rank sampling requires a durable worker and is not available in the hosted beta.');return;")
    return page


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



_recommend_lock = threading.Lock()
_recommend_cache = None
_recommend_at = 0.0

async def _compute_recommended():
    boot = await vortex.bootstrap()
    gw = vortex.next_planning_gw(boot)
    pool, _, _, gw = await vortex.build_pool(5, start_gw=gw)
    result = vortex.solve_multigw(pool, [0], budget=1000, min_xmins=55)
    if not vortex.valid_squad(result.get("players", [])) or result.get("cost", 1001) > 1000:
        raise ValueError("No legal recommended squad")
    line = vortex.lineup_for_week(result["players"], 0)
    if len(line["starters"]) != 11 or len(line["bench"]) != 4:
        raise ValueError("Incomplete recommended lineup")
    def compact(p):
        return {k:p.get(k) for k in ("id","name","position","team_id","team_short","code","photo","photo_urls","badge_urls","next_xpts")}
    snapshots = 0
    try:
        history = json.loads((Path(__file__).parent / "data/history/price_snapshots.json").read_text())
        if isinstance(history, list):
            snapshots = len(history)
    except (OSError, ValueError):
        pass
    return {"gw":gw,"count":len(pool),"horizon":5,"price_snapshots":snapshots,
            "data_status":"LIVE" if vortex.CACHE_META.get("bootstrap-static/",0) > time.time()-300 else "CACHED",
            "starters":[compact(p) for p in line["starters"]],
            "bench":[compact(p) for p in line["bench"]],
            "captain_id":line["captain"]["id"],"vice_id":line["vice"]["id"],
            "model":vortex.XPTS_MODEL,"cost":result["cost"]}

def recommended():
    global _recommend_cache, _recommend_at
    with _recommend_lock:
        if _recommend_cache is None or time.time()-_recommend_at > 120:
            _recommend_cache = asyncio.run(_compute_recommended())
            _recommend_at = time.time()
        return _recommend_cache

def app(environ, start_response):
    err = lambda code, msg, extra=(): _error(environ, start_response, code, msg, extra)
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
    if not _slots.acquire(blocking=False):
        return err(429, "Hosted preview is busy. Retry shortly.", [("Retry-After", "5")])
    try:
        if path == "/api/recommended-xi" and method != "POST":
            return _response(environ, start_response, 200, json.dumps(recommended(), ensure_ascii=False).encode())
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
