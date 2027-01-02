import datetime as dt
import os
import unittest
from unittest.mock import patch
from pathlib import Path
import run_vortex as runner
import vortex_web as web
import vortex_continuity as continuity
from base64 import b64encode

class ForecastContinuity(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime(2026,12,30,22,tzinfo=dt.timezone.utc)
        self.boot={"elements":[{"id":i} for i in range(1,696)],"events":[{"id":19,"deadline_time":"2027-01-01T18:30:00Z"}]}
        self.receipt={"rows":{"player_horizon":692},"forecast_sha256":"a"*64,"schema_version":1,"through_gameweek":38,"start_gameweek":19,"calculated_at":"2026-12-30T19:38:00Z","target_deadline":"2027-01-01T18:30:00Z","season":"2026-27"}
    def hint(self):
        return runner._preview_receipt_hint(self.receipt,self.boot,now=self.now)
    def test_mismatched_publication_never_eligible(self):
        self.assertEqual(self.hint()["code"],"ROSTER_CHANGED")
        self.assertEqual(self.hint()["official_players"],695)
    def test_matching_hint_is_not_a_forecast(self):
        self.receipt["rows"]["player_horizon"]=695
        self.assertEqual(self.hint()["status"],"eligible")
        self.assertNotIn("players",self.hint())
    def test_verified_deferred_history_notice_does_not_block_forecasts(self):
        self.receipt["rows"]["player_horizon"]=695
        self.receipt["provider_history_pending"]={"gameweek":18,"match_id":"fixture",
            "missing":["shots"],"policy":"defer_single_latest_gameweek"}
        self.assertEqual(self.hint()["status"],"eligible")
        self.assertEqual(self.hint()["history_pending_gameweek"],18)
        self.receipt["provider_history_pending"]["gameweek"]=17
        with self.assertRaises(ValueError):self.hint()

    def test_wrong_gameweek(self):
        self.receipt["start_gameweek"]=18
        self.assertEqual(self.hint()["code"],"GAMEWEEK_CHANGED")
    def test_expired_or_future(self):
        self.receipt["rows"]["player_horizon"]=695
        self.receipt["calculated_at"]="2026-12-30T01:00:00Z"
        expired=self.hint()
        self.assertEqual(expired["code"],"STALE_EDITION")
        self.assertIs(expired["stale_usable"],True)
        self.receipt["calculated_at"]="2026-12-30T23:00:00Z"
        future=self.hint()
        self.assertEqual(future["code"],"STALE_EDITION")
        self.assertIs(future["stale_usable"],False)
    def test_duplicate_id(self):
        self.boot["elements"].append({"id":1})
        with self.assertRaises(ValueError):self.hint()
    def test_invalid_digest(self):
        self.receipt["forecast_sha256"]="fake"
        with self.assertRaises(ValueError):self.hint()
    def test_auth_before_root_cache_and_status(self):
        env={"REQUEST_METHOD":"GET","PATH_INFO":"/api/preview-forecast-status","QUERY_STRING":""}
        statuses=[]
        with patch.object(runner,"_LOCAL_PREVIEW_AUTH",None),patch.dict(os.environ,{"VORTEX_PREVIEW_PASSWORD":"x"*32}),patch.object(runner,"_preview_forecast_status") as fetch:
            list(runner.observed_app(env,lambda status,headers:statuses.append(status)))
            self.assertTrue(statuses[0].startswith("401"))
            fetch.assert_not_called()
    def test_health_has_no_forecast_dependency(self):
        statuses=[]
        with patch.object(runner,"_preview_forecast_status",side_effect=AssertionError("expensive")):
            body=b"".join(runner.observed_app({"REQUEST_METHOD":"GET","PATH_INFO":"/api/preview-health"},lambda status,headers:statuses.append(status)))
        self.assertTrue(statuses[0].startswith("200"))
        self.assertIn(b"liveness",body)
    def test_vercel_readiness_is_authenticated_and_no_store(self):
        payload={"status":"eligible","code":"RECEIPT_MATCH","gameweek":19}
        env={"REQUEST_METHOD":"GET","PATH_INFO":"/api/preview-forecast-status","QUERY_STRING":"","wsgi.url_scheme":"https"}
        headers=[]
        def capture(status, hs):headers.append((status,dict(hs)))
        with patch.dict(os.environ,{"VORTEX_PREVIEW_PASSWORD":"y"*32,"VERCEL":"0"}),patch.object(continuity,"_preview_forecast_status",return_value=payload) as status:
            list(web.app(env,capture))
            self.assertEqual(headers.pop()[0],"401 Unauthorized")
            status.assert_not_called()
            env["HTTP_AUTHORIZATION"]="Basic "+b64encode(("vortex:"+"y"*32).encode()).decode()
            response=b"".join(web.app(env,capture))
            self.assertIn(b"RECEIPT_MATCH",response)
            result,hs=headers.pop()
            self.assertEqual(result,"200 OK")
            self.assertEqual(hs.get("Cache-Control"),"no-store")
            status.assert_called_once()
    def test_same_shell_on_both_hosts(self):
        for local in (False,True):
            markup=web.web_html(local_jobs=local)
            self.assertEqual(markup.count("VORTEX preview: official workspace"),1)
            self.assertEqual(markup.count("/premium-readability.css?v=4"),1)
            self.assertIn("let rosterOnly=true;",markup)
            self.assertIn("recoveryTick",markup)
            result=continuity.apply_shell(markup)
            self.assertEqual(result,markup)
    def test_hosted_asset_disables_instant_heuristic(self):
        asset=(Path(web.__file__).parent/"ui_upgrade"/"fix-bb-optimize.js").read_bytes()
        patched=continuity._preview_lazy_asset("/fix-bb-optimize.js",asset)
        self.assertIn(b"if (typeof window.vxPreviewForecastsReady === 'function') return false;",patched)
    def test_styles_loaded_after_previous_layer(self):
        html=runner._inject_upgrade_layer(b"<html><head></head><body></body></html>").decode()
        self.assertIn("/premium-readability.css?v=4",html)
        self.assertGreater(html.index("/premium-readability.css?v=4"),html.index("/design-system.css"))
        self.assertIn("VORTEX preview: official workspace",html)
    def test_baseline_planner_cache_key_isolates_distinct_squads(self):
        import io, json
        web.clear_api_cache()
        def make_req(ids):
            raw=json.dumps({"ids":ids,"bank":10,"free_transfers":1,"horizon":10,"baseline_only":True}).encode()
            return {"REQUEST_METHOD":"POST","PATH_INFO":"/api/planner-paths","QUERY_STRING":"",
                    "CONTENT_TYPE":"application/json","CONTENT_LENGTH":str(len(raw)),
                    "HTTP_HOST":"127.0.0.1:3000","HTTP_ORIGIN":"http://127.0.0.1:3000",
                    "wsgi.url_scheme":"http","wsgi.input":io.BytesIO(raw)}
        class FakeHandler:
            def __init__(self,body):
                self._body=body
                self.code=200
                self.content_type="application/json; charset=utf-8"
                self.wfile=io.BytesIO()
            def do_POST(self):
                req=json.loads(self._body.decode())
                self.wfile.write(json.dumps({"echo_ids":req["ids"]}).encode())
        captured=[]
        def fake_new(cls):
            return FakeHandler(b"")
        with patch.dict(os.environ,{"VERCEL":"1"}),patch.object(web,"_Request") as req_cls:
            def spawn(_cls):
                inst=FakeHandler(b"")
                captured.append(inst)
                return inst
            # Wire wfile/rfile attributes set by web.app
            class Proxy:
                def __new__(cls):
                    obj=object.__new__(Proxy)
                    return obj
                def do_POST(self):
                    data=json.loads(self.rfile.read().decode())
                    self.code=200
                    self.content_type="application/json; charset=utf-8"
                    self.wfile.write(json.dumps({"echo_ids":data["ids"]}).encode())
            with patch.object(web,"_Request",Proxy):
                hs=[]
                r1=b"".join(web.app(make_req([1,2,3]),lambda s,h:hs.append(s)))
                r2=b"".join(web.app(make_req([4,5,6]),lambda s,h:hs.append(s)))
                r3=b"".join(web.app(make_req([1,2,3]),lambda s,h:hs.append(s)))
                self.assertEqual(json.loads(r1)["echo_ids"],[1,2,3])
                self.assertEqual(json.loads(r2)["echo_ids"],[4,5,6])
                self.assertEqual(json.loads(r3)["echo_ids"],[1,2,3])
                self.assertNotIn(("/api/planner-paths",""),web._api_cache)
        web.clear_api_cache()

if __name__=="__main__":unittest.main()
