import gzip
import io
import json
import os
import time
import unittest
from base64 import b64encode
from pathlib import Path
from unittest.mock import AsyncMock, patch
from wsgiref.util import setup_testing_defaults

from vortex_web import app


class PreviewTests(unittest.TestCase):
    password = "unit-test-only-password-123456"

    def request(self, path="/", method="GET", authenticated=True, configured=True, payload=None, origin=None, platform=None, query="", accept_encoding=""):
        env = {}
        setup_testing_defaults(env)
        env.update(PATH_INFO=path, QUERY_STRING=query, REQUEST_METHOD=method, HTTP_ACCEPT_ENCODING=accept_encoding, **{'wsgi.input': io.BytesIO()})
        if authenticated:
            env["HTTP_AUTHORIZATION"] = "Basic " + b64encode(("vortex:" + self.password).encode()).decode()
        if payload is not None:
            raw = json.dumps(payload).encode()
            env.update(CONTENT_LENGTH=str(len(raw)), CONTENT_TYPE='application/json', **{'wsgi.input': io.BytesIO(raw)})
        if origin:
            env['HTTP_ORIGIN'] = origin
        response = {}
        def start(status, headers):
            response.update(status=int(status.split()[0]), headers=dict(headers))
        with patch.dict(os.environ, {"VORTEX_PREVIEW_PASSWORD": self.password if configured else "", "VERCEL": "", "VERCEL_ENV": "", "VERCEL_PROJECT_ID": "", **(platform or {})}):
            response["body"] = b"".join(app(env, start))
        return response

    def test_unconfigured_fails_closed(self):
        self.assertEqual(self.request(configured=False)["status"], 503)

    def test_authentication_required(self):
        result = self.request(authenticated=False)
        self.assertEqual(result["status"], 401)
        self.assertIn("WWW-Authenticate", result["headers"])

    def test_insights_assets_and_snapshot_do_not_use_analysis_slots(self):
        import vortex_web

        with patch.object(vortex_web, "_slots") as slots, \
             patch.dict(vortex_web.vortex.CACHE, {"bootstrap-static/": (0, {})}):
            result = self.request("/player-insights.js", accept_encoding="gzip")
            self.assertEqual(result["status"], 200)
            self.assertEqual(result["headers"]["Content-Encoding"], "gzip")
            self.assertIn(b"vxSyncPlayerInsights", gzip.decompress(result["body"]))
            self.assertLess(len(result["body"]), 20_000)
            snapshot = self.request("/api/player-advanced-stats")
            self.assertEqual(snapshot["status"], 200)
            self.assertGreaterEqual(len(json.loads(snapshot["body"])["players"]), 500)
            self.assertEqual(self.request("/api/player-advanced-stats", authenticated=False)["status"], 401)
            slots.acquire.assert_not_called()

    def test_pitch_fixtures_route_is_small_fresh_and_independent_of_analysis_queue(self):
        import vortex_web
        teams = [{"id": i, "name": f"Club {i}", "code": i} for i in (1, 2, 3)]
        boot = {"events": [{"id": 16, "is_current": True}], "teams": teams}
        matches = [dict(id=i, event=g, team_h=1, team_a=2, team_h_score=0, finished=False, finished_provisional=g==16,
                        unrelated_history=[123] * 1000) for i, g in ((1, 16), (2, 17))]
        stamp = time.time()
        with patch.object(vortex_web.vortex, "bootstrap", AsyncMock(return_value=boot)), \
             patch.object(vortex_web.vortex, "fixtures", AsyncMock(return_value=matches)), \
             patch.dict(vortex_web.vortex.CACHE_META, {"fixtures/": stamp}), \
             patch.object(vortex_web, "_slots") as analysis_slots:
            response = self.request("/api/home-fixtures")
            data = json.loads(response["body"])
            self.assertEqual(response["status"], 200)
            self.assertEqual(response["headers"]["Cache-Control"], "private, max-age=15")
            self.assertEqual(data["gameweek"], 16)
            self.assertEqual(data["current_gameweek"], 16)
            self.assertEqual([f["id"] for f in data["fixtures"]], [1])
            self.assertEqual([t["id"] for t in data["teams"]], [1, 2])
            self.assertEqual(data["fixtures"][0]["team_h_score"], 0)
            self.assertTrue(data["fixtures"][0]["finished_provisional"])
            self.assertNotIn("unrelated_history", data["fixtures"][0])
            self.assertLess(len(response["body"]), 600)
            self.assertEqual(json.loads(self.request("/api/home-fixtures", query="gw=17")["body"])["gameweek"], 17)
            self.assertEqual(self.request("/api/home-fixtures", query="gw=39")["status"], 400)
            self.assertEqual(self.request("/api/home-fixtures", authenticated=False)["status"], 401)
            analysis_slots.acquire.assert_not_called()
        with patch.object(vortex_web.vortex, "bootstrap", AsyncMock(return_value=boot)), \
             patch.object(vortex_web.vortex, "fixtures", AsyncMock(return_value=matches)), \
             patch.dict(vortex_web.vortex.CACHE_META, {"fixtures/": stamp - 300}):
            stale = self.request("/api/home-fixtures")
            self.assertEqual(stale["headers"]["Cache-Control"], "no-store")
            self.assertTrue(json.loads(stale["body"])["stale"])

    def test_vercel_preview_uses_platform_authentication(self):
        for project_id in ("prj_TnVh4fWpTcoLHSsa3JdVspTMscbU", "prj_4a5EcSLCLs7rttuB4hZ3zZMCLOmw"):
            with self.subTest(project_id=project_id):
                platform = {"VERCEL": "1", "VERCEL_ENV": "preview",
                            "VERCEL_PROJECT_ID": project_id}
                result = self.request(authenticated=False, configured=False, platform=platform)
                self.assertEqual(result["status"], 200)
                self.assertNotIn("WWW-Authenticate", result["headers"])

    def test_production_and_other_projects_require_password(self):
        platform = {"VERCEL": "1", "VERCEL_ENV": "production",
                    "VERCEL_PROJECT_ID": "prj_TnVh4fWpTcoLHSsa3JdVspTMscbU"}
        self.assertEqual(self.request(authenticated=False, platform=platform)["status"], 401)
        platform.update(VERCEL_PROJECT_ID="prj_4a5EcSLCLs7rttuB4hZ3zZMCLOmw")
        self.assertEqual(self.request(authenticated=False, platform=platform)["status"], 401)
        platform.update(VERCEL_ENV="preview", VERCEL_PROJECT_ID="unrecognized")
        self.assertEqual(self.request(authenticated=False, platform=platform)["status"], 401)

    def test_unknown_project_or_non_preview_fails_closed_without_password(self):
        cases = (
            {"VERCEL": "1", "VERCEL_ENV": "preview", "VERCEL_PROJECT_ID": "unrecognized"},
            {"VERCEL": "1", "VERCEL_ENV": "production",
             "VERCEL_PROJECT_ID": "prj_4a5EcSLCLs7rttuB4hZ3zZMCLOmw"},
            {"VERCEL": "1", "VERCEL_ENV": "production",
             "VERCEL_PROJECT_ID": "prj_TnVh4fWpTcoLHSsa3JdVspTMscbU"},
            {"VERCEL": "", "VERCEL_ENV": "preview",
             "VERCEL_PROJECT_ID": "prj_4a5EcSLCLs7rttuB4hZ3zZMCLOmw"},
            {"VERCEL": "1", "VERCEL_ENV": "development",
             "VERCEL_PROJECT_ID": "prj_4a5EcSLCLs7rttuB4hZ3zZMCLOmw"},
        )
        for platform in cases:
            with self.subTest(platform=platform):
                result = self.request(authenticated=False, configured=False, platform=platform)
                self.assertEqual(result["status"], 503)
                self.assertIn(b"Preview access is not configured.", result["body"])

    def test_premium_theme_only_adds_css(self):
        import re
        from vortex_web import web_html
        with patch("vortex_web.apply_premium_theme", side_effect=lambda page: page):
            baseline = web_html()
        styled = web_html()
        self.assertEqual(styled.count("/* VORTEX_PREMIUM_BEGIN */"), 1)
        stripped = re.sub(r"\n/\* VORTEX_PREMIUM_BEGIN \*/.*?/\* VORTEX_PREMIUM_END \*/\n", "", styled, count=1, flags=re.S)
        self.assertEqual(stripped, baseline, "Presentation upgrade must preserve every existing HTML element, script and style")
        self.assertIn("--vx-accent:#5ddce7", styled)
        self.assertIn("--vx-control:#142b3e", styled)
        self.assertIn("--vx-action:#087d60", styled)

    def test_no_floating_page_scroll_tools(self):
        from vortex_web import web_html
        page = web_html()
        for token in ("vxPageNav", "vxRail", 'aria-label="Scroll up"', 'aria-label="Scroll down"'):
            self.assertNotIn(token, page)
        self.assertIn("data-vx-gw-step", page)
        self.assertIn("window.scrollTo", page)

    def test_single_shared_theme_toggle(self):
        import re
        import shutil
        import subprocess
        from html.parser import HTMLParser
        from vortex_web import web_html
        page = web_html()

        class ThemeParser(HTMLParser):
            def __init__(self):
                super().__init__()
                self.groups = 0
                self.buttons = []

            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if attrs.get("id") == "themeSw":
                    self.groups += 1
                if tag == "button" and (attrs.get("id") == "themeToggle" or "data-th" in attrs):
                    self.buttons.append(attrs)

        parser = ThemeParser()
        parser.feed(page)
        self.assertEqual(parser.groups, 1)
        self.assertEqual(len(parser.buttons), 1)
        button = parser.buttons[0]
        self.assertEqual(button["aria-label"], "Switch to light mode")
        self.assertIn(".top #themeToggle .vx-theme-moon{display:none}", page)
        self.assertIn("html[data-theme=light] .top #themeToggle .vx-theme-sun{display:none}", page)
        self.assertIn("html[data-theme=light] .top #themeToggle .vx-theme-moon{display:block}", page)
        if not shutil.which("node"):
            self.skipTest("Node.js is required for theme interaction regression")
        function = re.search(r"^function setTheme\(t\).*?$", page, re.M).group()
        harness = """
const assert = require('node:assert/strict');
let theme='dark', label='', stored='', meta='';
const document={
  documentElement:{getAttribute:()=>theme,setAttribute:(k,v)=>{theme=v}},
  getElementById:()=>({setAttribute:(k,v)=>{label=v}}),
  querySelector:()=>({setAttribute:(k,v)=>{meta=v}})
};
const localStorage={setItem:(k,v)=>{assert.equal(k,'vortex_theme');stored=v}};
""" + function + "\nconst click=()=>{" + button["onclick"] + "};\n" + """
setTheme('dark');assert.equal(label,'Switch to light mode');
click();assert.equal(theme,'light');assert.equal(stored,'light');assert.equal(label,'Switch to dark mode');assert.equal(meta,'#ffffff');
click();assert.equal(theme,'dark');assert.equal(stored,'dark');assert.equal(label,'Switch to light mode');assert.equal(meta,'#061426');
"""
        run = subprocess.run(["node", "-e", harness], capture_output=True, text=True, timeout=10)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_home_free_transfers_from_public_history(self):
        from vortex_web import home_next_ft, web_html
        data = {"public_picks_available": True, "gw": 3,
                "entry": {"started_event": 1},
                "history": {"current": [
                    {"event": 1, "event_transfers": 0, "event_transfers_cost": 0},
                    {"event": 2, "event_transfers": 0, "event_transfers_cost": 0}],
                    "chips": []},
                "entry_history": {"event": 3, "event_transfers": 1, "event_transfers_cost": 0}}
        self.assertEqual(home_next_ft(data), 2)
        data["active_chip"] = "wildcard"
        self.assertEqual(home_next_ft(data), 2)
        data["entry_history"]["event_transfers_cost"] = 4
        self.assertIsNone(home_next_ft(data))
        data["public_picks_available"] = False
        self.assertIsNone(home_next_ft(data))
        self.assertIn("${vxHomeFtCard()}", web_html())

    def test_authenticated_shell_serves_when_analytical_slots_busy(self):
        from vortex_web import _slots, _safety_slots
        self.assertTrue(_slots.acquire(blocking=False))
        self.assertTrue(_slots.acquire(blocking=False))
        self.assertTrue(_safety_slots.acquire(blocking=False))
        try:
            self.assertEqual(self.request()["status"], 200)
            self.assertEqual(self.request("/logo-icon.png")["status"], 200)
            self.assertEqual(self.request(authenticated=False)["status"], 401)
        finally:
            _safety_slots.release()
            _slots.release()
            _slots.release()

    def test_matrix_requests_coalesce(self):
        import shutil
        import subprocess
        from vortex_web import web_html
        if not shutil.which("node"):
            self.skipTest("Node.js is needed for matrix request regression")
        page = web_html()
        start = page.index("let vxMatrixRequest=null;")
        end = page.index("\n", page.index("async function vxLoadTeamMatrix(force=false){", start))
        functions = page[start:end]
        harness = """
const assert=require('node:assert/strict');
let state={teamMatrix:null},HOME={},calls=0,release;
const localStorage={removeItem(){}};
const api=async()=>{calls++;return new Promise(r=>{release=r})};
""" + functions + """
(async()=>{
 const a=ensureTeamMatrix(),b=ensureTeamMatrix(true);
 assert.equal(calls,1);
 release({matrix:1});assert.deepEqual(await a,await b);
 assert.equal(calls,1);await ensureTeamMatrix();assert.equal(calls,1);
 const c=ensureTeamMatrix(true);assert.equal(calls,2);
 release({matrix:2});assert.deepEqual(await c,{matrix:2});
})().catch(e=>{console.error(e);process.exitCode=1});
"""
        run = subprocess.run(["node", "-e", harness], capture_output=True, text=True, timeout=10)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_actual_homepage(self):
        result = self.request()
        self.assertEqual(result["status"], 200)
        self.assertIn(b"FPL VORTEX", result["body"])
        self.assertEqual(result["headers"]["Cache-Control"], "no-store")
        self.assertNotIn("Access-Control-Allow-Origin", result["headers"])

    def test_page_title_contract_and_versioned_asset_cache(self):
        from vortex_web import web_html
        css = Path("ui_upgrade/design-system.css").read_text(encoding="utf-8")
        crush = css.split("Final readable scale", 1)[1].split("min-height: 40px", 1)[0]
        self.assertNotIn(".sectionHead h2", crush)
        self.assertIn("--vx-page-title-size: clamp(29px, 3.5vw, 43px)", css)
        self.assertIn("--vx-page-title-weight: 950", css)
        self.assertIn("--vx-page-title-lh: 1.15", css)
        self.assertIn("--vx-page-title-color: #67f4c0", css)
        self.assertIn("--vx-page-title-color: #067647", css)
        self.assertLess(
            css.index("h2 { font-size: clamp(18px, 2vw, 26px)"),
            css.rindex("#minileague .ml-heading > h2"),
        )
        self.assertIn("vx-rail-heading", Path("ui_upgrade/enhancements.js").read_text(encoding="utf-8"))
        self.assertIn("Player Insights", Path("ui_upgrade/player-insights.js").read_text(encoding="utf-8"))
        page = web_html()
        self.assertIn("/design-system.css?v=14", page)
        self.assertIn("function tp90SetPosture", page)
        self.assertIn("function tp90Three", page)
        self.assertIn("function planRoutePrevious", page)
        self.assertIn("function tpSendRouteToPlan", page)
        self.assertIn("Optimize the next ten.", page)
        self.assertIn("Use this route in Plan", page)
        self.assertIn("published places outside 5,000", page)
        self.assertIn("SAFE, BALANCED and AGGRESSIVE use the same forecasts", page)
        self.assertIn("Not a price forecast and not a reason to buy by itself", page)
        self.assertIn("Not a rank forecast", page)
        self.assertIn("Official season totals, not next-week forecasts", page)
        self.assertIn("Top 5K, Top 10K and winning a mini-league are not separate optimizers", page)
        self.assertNotIn("They do not guarantee rank gains.</p><p class=\"tiny\">They guarantee", page)
        self.assertIn("/enhancements.js?v=9", page)
        self.assertIn("/player-insights.js?v=2", page)
        self.assertIn("Inter:wght@400;500;600;700;800;900", page)
        plain = self.request("/design-system.css")
        versioned = self.request("/design-system.css", query="v=11")
        self.assertEqual(plain["status"], 200)
        self.assertEqual(plain["headers"]["Cache-Control"], "private, max-age=300")
        self.assertEqual(versioned["headers"]["Cache-Control"], "private, max-age=86400")
        self.assertIn(b"--vx-page-title-size", versioned["body"])
        self.assertEqual(self.request("/enhancements.js", query="v=9")["headers"]["Cache-Control"], "private, max-age=86400")
        self.assertEqual(self.request("/")["headers"]["Cache-Control"], "no-store")



    def test_saved_manager_auto_restores_before_catalog_and_draft(self):
        import shutil
        import subprocess
        from vortex_web import web_html
        if not shutil.which("node"):
            self.skipTest("Node.js is needed for browser startup regression")
        page = web_html()
        start = next(line for line in page.splitlines() if line.startswith("async function init(){"))
        catalog_loader = page.split("let vxCatalogRequest=null;", 1)[1].split("let vxInsightsAssets=null;", 1)[0]
        harness = """
const assert = require('node:assert/strict');
let calls=[];
let state={managerId:'12345',squad:[],draftIds:[1],gw:1};
let localStorage={getItem:()=>null,setItem:()=>{}};
let document={visibilityState:'visible'}, navigator={};
const tabs=()=>{}, plannerWallet=()=>({ft:2}), storageJson=(k,d)=>d;
const PLANNER_LAST_APPLIED_KEY='test';
const loadSnapshot=()=>false, renderPitch=()=>{};
const vxDashLoadMatches=()=>calls.push('fixtures');
const retrySavedManager=async()=>{calls.push('manager');state.squad=[{id:1}];return true};
const api=async()=>{calls.push('catalog');throw Error('offline')};
const loadDraft=async()=>{calls.push('draft');throw Error('draft')};
const applyDuePlannerPlan=async()=>{};
const refreshLive=async()=>{},ensureTeamMatrix=async()=>{},ensurePlayerDb=async()=>{};
const $=()=>({textContent:'',classList:{add:()=>{}}});
""" + "let vxCatalogRequest=null;" + catalog_loader + start + """
init().then(()=>{assert.deepEqual(calls,['fixtures','manager','catalog']);assert.equal(state.managerId,'12345');assert.equal(state.squad.length,1)}).catch(e=>{console.error(e);process.exitCode=1});
"""
        run = subprocess.run(["node", "-e", harness], capture_output=True, text=True, timeout=10)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("managerRestoreNeeded=true", page)
        self.assertIn("vxStoreManager(mid);", page)
        self.assertIn("managerId:vxReadManager()", page)
        self.assertIn("setInterval(()=>retrySavedManager()", page)

    def test_plan_season_matrix_uses_canonical_builder_and_preserves_auth(self):
        from unittest.mock import AsyncMock
        payload = {"gw": 15, "horizon": 24, "teams": [], "source": "VORTEX canonical FDR"}
        with patch("vortex_web.vortex.team_matrix", new_callable=AsyncMock, return_value=payload) as build:
            self.assertEqual(self.request("/api/plan-fixture-matrix", authenticated=False)["status"], 401)
            build.assert_not_awaited()
            result = self.request("/api/plan-fixture-matrix")
            self.assertEqual(result["status"], 200)
            self.assertEqual(json.loads(result["body"]), payload)
            build.assert_awaited_once_with(38, plan_season=True)
        with patch("vortex_web.vortex.team_matrix", new_callable=AsyncMock, side_effect=RuntimeError("stale")):
            self.assertEqual(self.request("/api/plan-fixture-matrix")["status"], 502)

    def test_plan_season_matrix_window_and_fixture_weighting(self):
        import asyncio
        from unittest.mock import AsyncMock
        import FPL_VORTEX_9_1_0 as model
        def index(fx, teams, gw, horizon, *, edition):
            rows = [[] for _ in range(horizon)]
            if horizon:
                rows[0] = [{"opp": 2, "overall_fdr": 1, "home": True, "xg": 1.5, "cs_probability": .25, "source": "VORTEX canonical FDR"},
                           {"opp": 2, "overall_fdr": 3, "home": False, "xg": 1.5, "cs_probability": .25, "source": "VORTEX canonical FDR"}]
            if horizon > 2:
                rows[2] = [{"opp": 2, "overall_fdr": 5, "home": True, "xg": 1.5, "cs_probability": .25, "source": "VORTEX canonical FDR"}]
            return {1: rows, 2: [[] for _ in range(horizon)]}
        teams = {1: {"id": 1, "code": 1, "short_name": "A"}, 2: {"id": 2, "code": 2, "short_name": "B"}}
        with patch.object(model, "bootstrap", new_callable=AsyncMock, return_value={}), patch.object(model, "fixtures", new_callable=AsyncMock, return_value=[]), patch.object(model, "maps", return_value=({}, teams)), patch.object(model, "next_planning_gw", return_value=15), patch.object(model, "fixture_index", side_effect=index), patch.object(model,"current_team_edition",return_value=__import__("types").SimpleNamespace(source_ref="a"*40,calculated_at="fixture")):
            home = asyncio.run(model.team_matrix(38))
            plan = asyncio.run(model.team_matrix(38, plan_season=True))
            self.assertEqual(home["horizon"], 10)
            self.assertEqual(plan["horizon"], 24)
            self.assertEqual(plan["teams"][0]["weeks"][-1]["gw"], 38)
            self.assertEqual(plan["teams"][0]["avg_fdr"], 3.0)
            self.assertEqual(plan["teams"][0]["weeks"][1]["fixtures"], [])
            self.assertEqual(len(plan["teams"][0]["weeks"][0]["fixtures"]), 2)
            self.assertEqual(plan["teams"][0]["weeks"][:10], home["teams"][0]["weeks"])
        with patch.object(model, "bootstrap", new_callable=AsyncMock, return_value={}), patch.object(model, "fixtures", new_callable=AsyncMock, return_value=[]), patch.object(model, "maps", return_value=({}, teams)), patch.object(model, "next_planning_gw", return_value=38), patch.object(model, "fixture_index", side_effect=index), patch.object(model,"current_team_edition",return_value=__import__("types").SimpleNamespace(source_ref="a"*40,calculated_at="fixture")):
            plan = asyncio.run(model.team_matrix(38, plan_season=True))
            self.assertEqual(plan["horizon"], 1)
            self.assertEqual(plan["teams"][0]["weeks"][0]["gw"], 38)

    def test_hosted_client_uses_synchronous_endpoints(self):
        page = self.request()["body"]
        self.assertIn(b"Computing VORTEX paths", page)
        self.assertNotIn(b"await api('/api/planner-jobs", page)
        self.assertNotIn(b"await api('/api/player-stats-job", page)
        self.assertIn(b"navigator.serviceWorker.getRegistrations", page)

    def test_header_branding(self):
        from vortex_web import web_html
        page = web_html()
        self.assertIn('class="vxBrandTagline">LIVE SQUAD INTELLIGENCE</h1>', page)
        self.assertNotIn('class="vxBrandPurpose"', page)
        self.assertIn('function rvVs(a,b)', page)
        self.assertNotIn('<h1 class="wordmark">FPL VORTEX</h1>', page)
        self.assertIn('class="brandLogo" src="/1.png" alt="FPL VORTEX" width="675" height="225"', page)

    def test_compact_home_toolbar_and_chips(self):
        from vortex_web import web_html
        page = web_html()
        self.assertIn('class="vxHomeActions"', page)
        self.assertIn('class="vxHomeMetrics"', page)
        self.assertIn('function vxHomeChipStatus(code,g)', page)
        self.assertIn('class="vxModeDivider"', page)
        self.assertIn('const VX_CHIP_IMAGES=', page)

    def test_home_pitch_matrix_layout(self):
        from vortex_web import web_html
        page = web_html()
        self.assertIn('class="homeHero"', page)
        self.assertIn('class="homeSquad"', page)
        self.assertIn('class="card matrixCard homeMatrix"', page)
        self.assertIn('grid-template-columns:minmax(0,.90fr) minmax(0,1.10fr)', page)
        self.assertIn("grp('GK').map(p=>pcard(p))", page)
        self.assertIn("grp('FWD').map(p=>pcard(p))", page)
        self.assertIn('Fixture Difficulty Rating Table', page)

    def test_home_pitch_palette(self):
        from vortex_web import web_html
        page = web_html()
        self.assertIn("--vx-grass-light:#29c95b", page)
        self.assertIn("--vx-score:#36013a", page)
        self.assertIn("#pitch .homeSquad .pCard .stat", page)
        self.assertIn("#pitch .homeSquad .benchBox", page)
        self.assertIn("Fixture Difficulty Rating Table", page)

    def test_home_dashboard_stage2(self):
        from vortex_web import web_html
        page = web_html()
        for marker in ('id="homePrice"', 'vxHomeSortState', 'matrix-avg',
                       'vxRefreshPitchValues', 'LATEST VORTEX VIDEOS',
                       'Price Changes', 'Top Performers'):
            self.assertIn(marker, page)
        self.assertNotIn("setInterval(()=>refreshLive(false),15000)", page)

    def test_five_youtube_uploads(self):
        from vortex_web import _yt_feed_five
        cid = "UC" + "a" * 22
        entries = "".join(
            f'<entry><yt:videoId>{i:011d}</yt:videoId><yt:channelId>{cid}</yt:channelId>'
            f'<title>Video {i}</title><published>2026-12-0{i}T00:00:00Z</published></entry>'
            for i in range(1, 7)
        )
        xml = '<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015">' + entries + '</feed>'
        result = _yt_feed_five(xml, cid)
        self.assertEqual(len(result["videos"]), 5)
        self.assertEqual(result["video_id"], "00000000006")
        self.assertEqual(result["videos"][-1]["video_id"], "00000000002")

    def test_home_dashboard_stage3(self):
        from vortex_web import web_html
        page = web_html()
        for marker in ('id="homeHistory"', 'id="homeInjuries"', 'vxNextPriceMidnight',
                       'price_change_projections', 'price_change_percent', 'vxPriceCountdown',
                       'repeat(3,minmax(0,1fr))', '1800000', '500x500/', 'matrix-avg'):
            self.assertIn(marker, page)

    def test_official_history_prior_average_and_latest_four(self):
        from home_history import history_payload
        events = [{"id": i, "finished": i < 6} for i in range(1, 7)]
        results = [
            {"elements": [{"id": 1, "stats": {"minutes": 90, "total_points": i}},
                          {"id": 2, "stats": {"minutes": 0, "total_points": 0}}]}
            for i in range(1, 7)
        ]
        data = history_payload(events, results)
        self.assertEqual(data["weeks"], [3, 4, 5, 6])
        self.assertEqual(data["earlier"], [1, 2])
        self.assertEqual(data["players"]["1"]["avg"]["total_points"], 1.5)
        self.assertEqual(data["players"]["1"]["weeks"]["6"]["total_points"], 6.0)
        self.assertEqual(data["live"], [6])
        self.assertNotIn("2", data["players"])
        results[0] = None
        missing = history_payload(events, results)
        self.assertNotIn(1, missing["available"])
        self.assertEqual(missing["players"]["1"]["avg"]["total_points"], 2.0)

    def test_premium_navigation_and_team_chart(self):
        from vortex_web import web_html
        page = web_html()
        for marker in ("VX_NAV_ICONS", "vxNavIcon", "vxTeamDetail", "vxSelectTeam",
                       "Still to play", "news_added", "vxNewsDate",
                       "/api/home-bootstrap", "aria-pressed", "FPL FETCHED"):
            self.assertIn(marker, page)
        self.assertIn("['i','d','s'].includes(p.status)", page)


    def test_optimization_tab_has_chip_plan(self):
        from vortex_web import web_html
        page = web_html()
        for marker in ("function chipPlanCard()", "async function chipPlanRun()",
                       "${chipPlanCard()}", "tpOptimizationPanel()+chipPlanCard()",
                       "'/api/chips'", "tpChipPlan"):
            self.assertIn(marker, page)

    def test_compact_home_defcon_uses_official_actions(self):
        from vortex_web import web_html
        import shutil
        import subprocess
        page = web_html()
        for marker in ("min-width:54px!important;padding-inline:1px!important",
                       "vxDefconValue(p,stats,isGW)",
                       "aria-pressed", "vxInsightMetricTabs"):
            self.assertIn(marker, page)
        self.assertIn("['defcon','DefCon','','defensive_contribution']", page)
        self.assertIn("font-size:16px!important", page)
        self.assertIn(".vortex-fdr.vfdrGreen{background:#47df81!important", page)
        self.assertIn(".vortex-fdr.vfdrRed{background:#da265c!important", page)
        if not shutil.which("node"):
            self.skipTest("Node.js is needed for DEFCON data regression")
        helpers = "\n".join(line for line in page.splitlines() if line.startswith(("function vxDefconValue(", "function vxTopFitRows(")))
        script = "const assert=require('node:assert/strict');\n" + helpers + """
assert.equal(vxDefconValue({id:7,element_type:2,defensive_contribution:40},{7:{defensive_contribution:12}},true),12);
assert.equal(vxDefconValue({id:7,element_type:2,defensive_contribution:40},{},false),40);
assert.equal(vxDefconValue({id:7,element_type:2},{7:{defensive_contribution:0}},true),0);
assert.equal(vxDefconValue({id:7,element_type:2},{},true),null);
assert.equal(vxDefconValue({id:7,element_type:1,defensive_contribution:0},{},false),null);
assert.equal(vxTopFitRows(700,53,181),9);
assert.equal(vxTopFitRows(1200,53,181),19);
"""
        run = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=10)
        self.assertEqual(run.returncode, 0, run.stderr)


    def test_unified_player_profiles_and_canonical_projection(self):
        from vortex_web import web_html
        page = web_html()
        for marker in ("vxRememberPlayer", "vxProfileSummary", "RECENT FORM",
                       "vxKitPortrait", "vxOneName", "vxFitNames",
                       "vxProfileReturnFocus", "vxEnhancePlayers",
                       "mpPlayer(id,true)", "mpProfile(${p.id},'legacyplanner')",
                       "/api/home-rotation-fdr?view=market&gw=",
                       "function matrixWeekValue("):
            self.assertIn(marker, page)
        self.assertNotIn("Market feed not connected. Click a team for its forecast.", page)

    def test_hosted_forecast_views_never_rank_estimates_from_missing_data(self):
        import shutil
        import subprocess
        from vortex_web import web_html

        if not shutil.which("node"):
            self.skipTest("Node.js is needed for forecast availability regression")
        page = web_html()
        self.assertNotIn("function fallbackPlayerDb(", page)
        self.assertNotIn("vortex_v6_player_db", page)
        self.assertIn("vxForecastPercent(c.strategy.start_prob)", page)
        self.assertIn("vxForecastPercent(c.strategy.p10plus)", page)
        blocks = (
            ("let vxPlayersRequest=", "function teamCountAfterOut("),
            ("function vxForecastSum(", "function vortexMetricRound("),
            ("function projectedScore(){", "function liveScore(){"),
            ("function insSum(", "/* INSIGHTS:END */"),
        )
        script = "\n".join(page[page.index(a):page.index(b, page.index(a))] for a, b in blocks)
        script += """
const assert=require('node:assert/strict');
const make=(id,xpts)=>({id,element_type:3,team_id:id,name:'Player '+id,position:'MID',xmins:xpts===null?null:75,
  price_tenths:50,status:'a',weeks:[{gw:17,xpts,fixtures:[],coverage:xpts===0?'blank':'pending'}]});
const missing=make(1,null),zero=make(2,0),priced=make(3,5);
const state={playerDb:[priced],activeChip:''},capId=()=>1;
const squad=Array.from({length:11},(_,i)=>({...zero,id:i+1,next_xpts:0}));
const currentLineup=()=>({starters:squad,bench:Array.from({length:4},()=>({next_xpts:0}))});
const api=async()=>{throw Error('feed unavailable')};
(async()=>{
 await assert.rejects(ensurePlayerDb(),/feed unavailable/);
 assert.equal(state.playerDb,null);
 assert.equal(horizonXP(missing,1),null);
 assert.equal(horizonXP(zero,1),0);
 assert.equal(horizonXP(priced,3),null);
 assert.equal(vxForecastPercent(null),'—');
 assert.equal(vxForecastPercent(0),'0%');
 const brief=insBrief([missing],[missing,priced],5,[1],1);
 assert.deepEqual(brief.captains,[]);
 assert.deepEqual(brief.swaps,[]);
 assert.equal(brief.pending,true);
 assert.deepEqual(insPredRows([missing,priced,zero],{horizon:1}).map(r=>r.xpts),[5,0,null]);
 const csv=insCsv([missing,zero]).split('\\n');
 assert(csv[1].endsWith(',,,'));
 assert(csv[2].endsWith(',75,0.00,0.00'));
 assert.equal(projectedScore(),0);
 squad[0].next_xpts=null;
 assert.equal(projectedScore(),null);
})().catch(e=>{console.error(e);process.exit(1)});
"""
        run = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=10)
        self.assertEqual(run.returncode, 0, run.stderr)


    def test_compact_matrix_header_and_profile_history(self):
        from vortex_web import web_html
        page = web_html()
        home = next(line for line in page.splitlines() if line.startswith("function renderPitchInner()"))
        matrix = next(line for line in page.splitlines() if line.startswith("function renderTeamMatrix()"))
        insights = page.split('<section id="fixtureinsights"', 1)[1].split('<section id="manualplan"', 1)[0]
        self.assertNotIn('id="teamMatrix"', home)
        self.assertIn("Fixture Difficulty Rating Table", insights)
        self.assertEqual(page.count('id="teamMatrix"'), 1)
        panels = ("vxInsightsFdr", "homePrice", "homeTop", "homeTr", "homeHistory")
        self.assertNotIn('id="homeProj"', insights)
        self.assertNotIn('id="vxDashLeagues"', insights)
        positions = [insights.index(f'id="{panel}"') for panel in panels]
        self.assertEqual(positions, sorted(positions))
        self.assertNotIn("NEXT 10", home)
        self.assertNotIn("SWIPE LEFT", matrix)
        self.assertNotIn("GW${first}–GW${last}", matrix)
        for key in ("vxMatrixTab-fdr", "vxMatrixTab-xg", "vxMatrixTab-cs", "aria-pressed"):
            self.assertIn(key, matrix)
        self.assertIn(".mp-profile .mp-table{font-size:15px!important", page)


    def test_profile_fixture_table_and_readable_stats(self):
        from vortex_web import web_html
        page = web_html()
        self.assertIn("vxProfileFixtureTable(p)", page)
        self.assertIn("let html=matrixCell(week,'FDR')", page)
        self.assertIn("let week=mpHomeWeek(p,gw)", page)
        self.assertIn("vxProfileClub(r.opponent,r.opponent)", page)
        self.assertIn(".mp-profile .mp-chart span,.mp-profile .mp-chart small{font-size:14px!important", page)
        self.assertIn(".mp-profile .mp-profsect h4,.mp-profile #mpProfileDetail h3{color:#55efab", page)

    def test_individual_graphic_share_and_community(self):
        from vortex_web import web_html
        from graphic_share import allowed_image
        page = web_html()
        for marker in ("https://x.com/FPLVORTEXM", "@FPLVORTEXM",
                       "repeat(4,minmax(0,1fr))", "vxShareButton",
                       "navigator.canShare", "canvas.toBlob", "image/png",
                       "Discord discord.gg/b2npa8EgH", "safeClone(node)",
                       "#pitch .homeSquad,#pitch .homeMatrix"):
            self.assertIn(marker, page)
        self.assertTrue(allowed_image("https://resources.premierleague.com/premierleague26/photos/players/500x500/123.png"))
        self.assertTrue(allowed_image("https://resources.premierleague.com/premierleague/badges/100/t3.png"))
        for bad in ("https://localhost/image.png", "http://resources.premierleague.com/premierleague/badges/100/t3.png",
                    "https://resources.premierleague.com.evil.test/premierleague/badges/100/t3.png",
                    "https://resources.premierleague.com/premierleague/badges/100/t3.png?x=1"):
            self.assertFalse(allowed_image(bad))

    def test_top_performer_metric_columns(self):
        from vortex_web import web_html
        page = web_html()
        for marker in ("vxInsightPlayer", "vxInsightTopMode", "topRows", "Performance metric",
                       "['goals','Goals'", "['points','Points'", "['own','Ownership'",
                       "cost_change_event", "Price Changes", "['change','Change']",
                       "Number of weeks", "Start gameweek"):
            self.assertIn(marker, page)
        self.assertNotIn("let chips='<div class=\"hpChips\">'+HOME_STATS.map", page)

    def test_shared_team_dialog(self):
        from vortex_web import web_html
        page = web_html()
        for marker in ("vxTeamDialog", "vxBarColor", "vxCloseTeam",
                       "vxTeamData", "data-vx-team", "vxTeamTrigger",
                       "vxTeamSetMode", "d.showModal()", "addEventListener('cancel'"):
            self.assertIn(marker, page)
        self.assertIn("vxTeamText(t.id,t.short_name)", page)

    def test_logo(self):
        result = self.request("/logo.png")
        self.assertEqual(result["status"], 200)
        self.assertTrue(result["body"].startswith(b"\x89PNG"))
        self.assertEqual(result["body"], self.request("/1.png")["body"])
        self.assertLess(len(result["body"]), 250_000)

    def test_original_chip_artwork(self):
        from hashlib import sha1
        from vortex_web import web_html
        expected = {"WC": "d83b34a599e37bbbc75cb06973816170e5822d56",
                    "BB": "60d33b7ae4dbe4a918576e80121d94e4f7442729",
                    "TC": "0c3d561499a2a82cb917bc57bdc4a241acd84e00",
                    "FH": "b55401983d26ea2697ae84769e822270dc47f258"}
        page = web_html()
        for code, digest in expected.items():
            with self.subTest(chip=code):
                path = "/assets/chips/" + code + ".png"
                result = self.request(path)
                body = result["body"]
                self.assertEqual(result["status"], 200)
                self.assertEqual(result["headers"]["Content-Type"], "image/png")
                self.assertTrue(body.startswith(b"\x89PNG\r\n\x1a\n"))
                self.assertEqual(sha1(("blob " + str(len(body)) + "\0").encode() + body).hexdigest(), digest)
                display_path = f"/assets/chips/{code}-display.png"
                self.assertIn(display_path, page)
                display = self.request(display_path)
                self.assertEqual(display["status"], 200)
                self.assertEqual(display["headers"]["Cache-Control"], "private, max-age=86400")
                self.assertLess(len(display["body"]), 60_000)
                self.assertEqual(self.request(path, method="HEAD")["body"], b"")
                self.assertEqual(self.request(path, authenticated=False)["status"], 401)
        self.assertNotIn('class="vxHomeChipCode"', page)

    def test_head(self):
        result = self.request(method="HEAD")
        self.assertEqual(result["status"], 200)
        self.assertEqual(result["body"], b"")

    def test_unsupported_background_jobs(self):
        for path in ("/api/player-stats-job", "/api/planner-jobs/123", "/api/live-rank/1", "/api/refresh"):
            with self.subTest(path=path):
                self.assertEqual(self.request(path)["status"], 503)
        self.assertEqual(self.request("/api/planner-jobs", method="POST")["status"], 503)

    def test_refresh_only_updates_official_feeds_and_preserves_unrelated_cache(self):
        import vortex_web
        original = (time.time(), {"keep": True})
        cache = {"entry/123/": original, "bootstrap-static/": (0, {}), "fixtures/": (0, [])}
        meta = {"entry/123/": original[0]}
        async def bootstrap():
            meta["bootstrap-static/"] = time.time()
            return {"events": [{"id": 17, "is_current": True}]}
        async def fixtures():
            meta["fixtures/"] = time.time()
            return []
        with patch.object(vortex_web.vortex, "CACHE", cache), patch.object(vortex_web.vortex, "CACHE_META", meta), patch.object(vortex_web.vortex, "_FPL_RETRY_AFTER", {}), patch.object(vortex_web.vortex, "bootstrap", bootstrap), patch.object(vortex_web.vortex, "fixtures", fixtures):
            result = self.request("/api/refresh", method="POST")
            self.assertEqual(result["status"], 200)
            self.assertEqual(cache["entry/123/"], original)
            self.assertEqual(self.request("/api/refresh", method="POST", authenticated=False)["status"], 401)
            self.assertEqual(self.request("/api/refresh", method="POST", origin="https://other.example")["status"], 403)
            with patch.object(vortex_web.vortex, "bootstrap", AsyncMock(return_value={"events": []})):
                self.assertEqual(self.request("/api/refresh", method="POST")["status"], 502)

    def test_planner_post_calls_original_engine(self):
        from unittest.mock import AsyncMock
        with patch("vortex_web.vortex.planner_paths", new_callable=AsyncMock) as planner:
            planner.return_value = {"ok": True, "paths": []}
            r = self.request("/api/planner-paths", "POST", payload={"horizon": 10})
            self.assertEqual(r["status"], 200)
            self.assertTrue(json.loads(r["body"])["ok"])
            planner.assert_awaited_once_with({"horizon": 10})

    def test_reject_cross_origin_and_unbounded_input(self):
        self.assertEqual(self.request("/api/planner-paths", "POST", payload={}, origin="https://example.org")["status"], 403)
        self.assertEqual(self.request("/api/planner-paths", "POST", payload={"horizon": 9999})["status"], 400)

    def test_missing_route(self):
        self.assertEqual(self.request("/missing")["status"], 404)

    def test_routing(self):
        config = json.loads((Path(__file__).resolve().parents[1] / "vercel.json").read_text())
        self.assertEqual(config["framework"], "python")
        self.assertEqual(config["functions"]["vortex_web.py"]["maxDuration"], 300)


if __name__ == "__main__":
    unittest.main()
