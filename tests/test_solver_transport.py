"""Persistent-preview Solver transport and network-free source regression tests."""
import asyncio,io,json,time,unittest
from base64 import b64encode
from unittest.mock import patch,AsyncMock
from wsgiref.util import setup_testing_defaults
import FPL_VORTEX_9_1_0 as app
import vortex_web as web

class SolverTransport(unittest.TestCase):
    def request(self,path,method="GET",data=None,local=False,authorized=True,origin="https://preview.test"):
        e={};setup_testing_defaults(e);path,_,query=path.partition("?")
        body=json.dumps(data).encode() if data is not None else b""
        e.update(PATH_INFO=path,QUERY_STRING=query,REQUEST_METHOD=method,
                 HTTP_HOST="preview.test",HTTP_ORIGIN=origin,CONTENT_TYPE="application/json",CONTENT_LENGTH=str(len(body)))
        e["wsgi.input"]=io.BytesIO(body)
        if local:e["vortex.local_persistent_worker"]=True
        pw="test-only-not-a-real-secret-123456789"
        if authorized:e["HTTP_AUTHORIZATION"]="Basic "+b64encode(("vortex:"+pw).encode()).decode()
        out={}
        def start(status,headers):out["status"]=int(status.split()[0])
        with patch.dict("os.environ",{"VORTEX_PREVIEW_PASSWORD":pw,"VERCEL":"0"}):
            result=b"".join(web.app(e,start))
        return out["status"],json.loads(result)
    def test_persistent_only_background_start_and_poll(self):
        jid="a"*32
        with patch.object(app,"_start_planner_job",return_value=jid) as start:
            self.assertEqual(self.request("/api/planner-jobs","POST",{"horizon":5},local=True),(202,{"job_id":jid}))
            self.assertEqual(self.request("/api/planner-jobs","POST",{"horizon":5})[0],503)
            self.assertEqual(self.request("/api/planner-jobs","POST",{"horizon":5},local=True,authorized=False)[0],401)
            self.assertEqual(self.request("/api/planner-jobs","POST",{"horizon":5},local=True,origin="https://unknown.test")[0],403)
            start.assert_called_once()
        with patch.dict(app._planner_jobs,{jid:{"status":"complete","percent":100,"message":"done","request":{"private":1},"result":{"a":1}}},clear=True):
            s,data=self.request("/api/planner-jobs/"+jid,local=True)
            self.assertEqual(s,200);self.assertNotIn("request",data);self.assertNotIn("result",data)
            s,data=self.request("/api/planner-jobs/"+jid+"?result=1",local=True)
            self.assertEqual(data["result"],{"a":1})
            self.assertEqual(self.request("/api/planner-jobs/"+jid)[0],503)
        self.assertEqual(self.request("/api/planner-jobs/"+jid,local=True)[0],404)
    def test_existing_layout_uses_polling_locally_and_sync_when_hosted(self):
        local=web.web_html(local_jobs=True);hosted=web.web_html()
        self.assertIn("let job, savedJob=null;",local)
        self.assertNotIn("let job, savedJob=null;",hosted)
        self.assertIn("Computing VORTEX paths",hosted)
        self.assertIn("solver_revision!=='vortex-counted-v2'",local)
        self.assertIn("solver_revision!=='vortex-counted-v2'",hosted)
    def test_lean_pool_does_not_request_unused_historical_details(self):
        boot={"events":[{"id":17,"deadline_time":"2099-01-01T00:00:00Z"}]}
        p={"id":1,"source_ref":"a","forecast_at":"2026-12-24T23:00:00Z","weeks":[{"gw":17,"coverage":"complete","xpts":4,"xmins":90}]}
        with patch.object(app,"bootstrap",new_callable=AsyncMock,return_value=boot),patch.object(app,"fixtures",new_callable=AsyncMock,return_value=[]),patch.object(app,"next_planning_gw",return_value=17),patch.dict(app.CACHE_META,{"bootstrap-static/":time.time(),"fixtures/":time.time()}),patch.object(app,"build_pool",new_callable=AsyncMock,return_value=([p],{},{},17)) as bp,patch.object(app,"current_candidate",return_value=object()),patch.object(app,"team_matrix",new_callable=AsyncMock,return_value={"source_ref":"a"}),patch.object(app,"season_player_actuals",new_callable=AsyncMock) as history:
            out=asyncio.run(app.planner_source_pool(1,{},[1]))
            history.assert_not_awaited();self.assertEqual(bp.call_args.kwargs["detailed_ids"],())
            self.assertEqual(out[0],[p])
if __name__=="__main__":unittest.main()
