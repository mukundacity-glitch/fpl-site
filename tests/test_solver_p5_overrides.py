"""Phase 5: real bounded search, independent legal ledger replay and UI contract."""
import asyncio
import copy
import subprocess
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import FPL_VORTEX_9_1_0 as app
import solver_overrides as so
import vortex_agent
from test_solver_p3_modes import fixture, FakeOfficial
from test_ev_multiplan import _build_fixture_pool


class OverrideTests(unittest.TestCase):
    def setUp(self):
        self.squad,self.pool=fixture()
        self.ids=[p["id"] for p in self.squad]
        self.sales={i:50 for i in self.ids}

    def record(self, out=8, into=18, sell=50, buy=50):
        return dict(gw=17,out_id=out,in_id=into,sell_tenths=sell,buy_tenths=buy)

    def official(self, out=8, into=18, sell=50, buy=50):
        return dict(event=17,element_out=out,element_in=into,element_out_cost=sell,element_in_cost=buy,time="2026-12-25T12:00:00Z")

    def test_exact_completed_reconciliation_and_price_history(self):
        ledger=so.merge_completed([self.official(sell=55,buy=48)]*2,[self.record(sell=55,buy=48)],17)
        self.assertEqual(len(ledger),1)
        before=copy.deepcopy((self.ids,self.sales,self.pool))
        for _ in range(2):
            ids,bank,ft,sales,unknown,status=so.apply_completed(self.pool,self.ids,0,1,self.sales,{8},ledger,17)
            self.assertEqual((bank,ft,status["official_count"],status["reported_count"],status["completed_hits"]),(7,0,1,0,0))
            self.assertEqual(sales[18],49)
            self.assertNotIn(8,ids);self.assertIn(18,ids);self.assertNotIn(8,unknown)
            self.assertEqual((self.ids,self.sales,self.pool),before)
        with self.assertRaisesRegex(ValueError,"conflicts"):
            so.merge_completed([self.official()],[self.record(buy=51)],17)
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            so.merge_completed([], [self.record(),self.record()],17)
        with self.assertRaisesRegex(ValueError,"current planning"):
            so.merge_completed([], [dict(self.record(),gw=18)],17)
        with self.assertRaisesRegex(ValueError,"Invalid scheduled"):
            so.reconcile_constraints({"forced_moves":1},ledger,ids,17)

    def test_atomic_official_funding_and_hits(self):
        s,p=_build_fixture_pool();ids=[x["id"] for x in s];sales={x["id"]:x["price_tenths"] for x in s}
        rows=so.merge_completed([self.official(8,17,60,120),self.official(13,16,145,65)],[],17)
        new,bank,ft,_,_,status=so.apply_completed(p,ids,0,1,sales,set(),rows,17)
        self.assertEqual((bank,ft,status["completed_hits"]),(20,0,1))
        self.assertIn(16,new);self.assertIn(17,new)
        reported=so.merge_completed([], [self.record(8,17,60,120),self.record(13,16,145,65)],17)
        self.assertEqual(so.apply_completed(p,ids,0,1,sales,set(),reported,17)[:3],(new,bank,ft))
        # Scheduled same-GW pairs and fulfilled sale cannot be recommended again.
        spec,ns,ss=so.reconcile_constraints({"force_sell_ids":[8,13],"forced_moves":[
            {"gw":17,"out_id":8,"in_id":17},{"gw":18,"out_id":16,"in_id":13}]},rows,new,17)
        self.assertEqual((ns,ss),(1,2));self.assertEqual(len(spec["forced_moves"]),1)
        self.assertEqual(spec["force_sell_ids"],[])

    def test_conflicting_constraints_fail_closed(self):
        for spec,locks,bans,pattern in [
            ({"force_sell_ids":[8]},{8},set(),"Conflicting"),
            ({"target_buy_ids":[18]},set(),{18},"Conflicting"),
            ({"target_buy_ids":[18],"avoid_team_ids":[16]},set(),set(),"excluded club"),
            ({"forced_moves":[{"gw":18,"out_id":8,"in_id":18}]},set(),set(),"outside"),
            ({"forced_moves":[{"gw":17,"out_id":8,"in_id":18}]*2},set(),set(),"Duplicate")]:
            with self.subTest(spec=spec),self.assertRaisesRegex(ValueError,pattern):
                so.normalize_constraints(self.pool,self.ids,locks,bans,spec,{17})

    def test_hard_goals_all_modes_even_for_low_projection_target(self):
        for p in self.pool:
            p["weeks"]=[dict(p["weeks"][0],gw=g) for g in (17,18)]
            if p["id"]==18:
                p["weeks"]=[dict(w,xpts=.1,xmins=5) for w in p["weeks"]]
                p["xmins"]=5
        for mode in ("template_p3","normal_chase_p3","aggressive_p3","fallback_p3"):
            result=vortex_agent.plan_multi_gw_transfers(self.pool,self.ids,0,horizon=2,ft_start=1,max_hits=0,
                sale_prices=self.sales,rank_mode=mode,ev_mode=True,force_sell_ids={8},target_buy_ids={18},
                locked_ids={9},banned_ids={16},avoid_team_ids={15},top_k=3)
            self.assertNotIn("error",result,result)
            for route in result.get("top_plans") or [result]:
                terminal=set(route["final_ids"])
                self.assertIn(18,terminal);self.assertNotIn(8,terminal);self.assertIn(9,terminal)
                self.assertNotIn(16,terminal);self.assertNotIn(17,terminal)
        impossible=vortex_agent.plan_multi_gw_transfers(self.pool,self.ids,0,horizon=1,ft_start=1,rank_mode="template_p3",
            ev_mode=True,force_sell_ids={8},banned_ids={16,17,18})
        self.assertIn("error",impossible)

    def test_scheduled_same_week_funding_and_future_reservation(self):
        s,p=_build_fixture_pool();ids=[x["id"] for x in s];sales={x["id"]:x["price_tenths"] for x in s}
        moves=[dict(gw=18,out_id=8,in_id=17),dict(gw=18,out_id=13,in_id=16)]
        result=vortex_agent.plan_multi_gw_transfers(p,ids,0,horizon=2,ft_start=2,max_hits=0,sale_prices=sales,
            rank_mode="normal_chase_p3",ev_mode=True,forced_moves=moves)
        self.assertNotIn("error",result,result)
        self.assertEqual({(m["out_id"],m["in_id"]) for m in result["moves"][1]["moves"]},{(8,17),(13,16)})
        self.assertEqual(result["bank"],20)

    def test_opening_chip_after_completed_is_blocked(self):
        r=vortex_agent.plan_multi_gw_transfers(self.pool,self.ids,0,horizon=1,ft_start=1,rank_mode="template_p3",
            ev_mode=True,chip_plan={"FH":17},block_opening_free_chip=True)
        self.assertIn("error",r)

    def test_planner_api_completed_no_double_debit(self):
        vx=FakeOfficial(self.pool,self.squad)
        request=dict(ids=self.ids,bank=10,horizon=1,free_transfers=1,planning_mode="Aggressive",
            solver_team_state={"kind":"manual","gw":17,"completed_moves":[self.record(sell=50,buy=55)]},
            custom_solver={"solver_mode":"ev","auto_chips":False,"force_sell_ids":[8],"target_buy_ids":[18],
                           "forced_moves":[dict(gw=17,out_id=8,in_id=18)]})
        with patch.object(app,"planner_source_pool",new_callable=AsyncMock,return_value=(self.pool,17,1,{})), \
             patch.object(app,"bootstrap",vx.bootstrap),patch.object(app,"maps",vx.maps),patch.object(app,"CACHE_META",vx.CACHE_META):
            result=asyncio.run(app.planner_paths(request))
        t=result["team_state"];self.assertEqual((t["completed_count"],t["bank"],t["remaining_ft"],t["fulfilled_schedules"],t["fulfilled_sells"]),(1,5,0,1,1))
        base=result["paths"][0]["weeks"][0]
        self.assertEqual(base["ft_before"],0);self.assertEqual(base["bank"],5);self.assertEqual(base["hits"],0)
        self.assertIn(18,[p["id"] for p in base["all_players"]])

    def test_official_snapshot_freshness_and_public_deadline(self):
        class Adapter:
            CACHE_META={}
            def stamp(self,k):self.CACHE_META[k]=time.time()
            def next_planning_gw(self,b):return 17
            def current_or_next_gw(self,b):return 16
            async def bootstrap(self):self.stamp("bootstrap-static/");return {}
            async def manager_entry(self,m):self.stamp(f"entry/{m}/");return {"started_event":16}
            async def manager_history(self,m):self.stamp(f"entry/{m}/history/");return {"current":[],"chips":[]}
            async def manager_transfers(self,m):self.stamp(f"entry/{m}/transfers/");return []
            async def _latest_public_picks(self,m,g):
                if not self.stale:self.stamp(f"entry/{m}/event/16/picks/")
                return {"picks":[{"element":i,"purchase_price":50} for i in range(1,16)],
                        "entry_history":{"event":16,"bank":10,"event_transfers":0,"event_transfers_cost":0}},16
        a=Adapter();a.stale=False;mid=12000000
        snap=asyncio.run(so.official_snapshot(a,mid,17));self.assertEqual(snap["ids"],self.ids);self.assertEqual(snap["bank"],10)
        a.stale=True;a.CACHE_META[f"entry/{mid}/event/16/picks/"]=time.time()-1000
        with self.assertRaisesRegex(ValueError,"stale"):
            asyncio.run(so.official_snapshot(a,mid,17))

    def test_ui_contract(self):
        p=subprocess.run(["node",str(Path(__file__).with_name("test_solver_p5_ui.js"))],capture_output=True,text=True,timeout=60)
        self.assertEqual(p.returncode,0,p.stdout+p.stderr)


    def test_expanded_responsive_browser(self):
        from test_solver_p2_release import browser_executable
        import os
        import re
        import vortex_web
        executable=browser_executable()
        if not executable:
            if os.getenv("GITHUB_ACTIONS")=="true":self.fail("Required CI browser unavailable")
            self.skipTest("Local Chromium unavailable; mandatory CI gate.")
        from playwright.sync_api import sync_playwright
        root=Path(__file__).resolve().parents[1]
        css=[]
        for m in re.finditer(r'<style(?:\s[^>]*)?>([\s\S]*?)</style>|<link\b[^>]*rel="stylesheet"[^>]*href="([^"]+)"[^>]*>',vortex_web.web_html()):
            if m.group(1) is not None:css.append(m.group(1))
            elif m.group(2).startswith("/"):
                p=root/"ui_upgrade"/m.group(2).split("?")[0].lstrip("/")
                if p.is_file():css.append(p.read_text())
        markup=subprocess.check_output(["node",str(Path(__file__).with_name("test_solver_p5_ui.js")),"--fixture"],text=True,timeout=30)
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=executable,headless=True,args=["--no-sandbox"])
            try:
                page=browser.new_page()
                page.route("**/*",lambda r:r.abort())
                for theme in ("dark","light"):
                    page.set_content('<html data-theme="'+theme+'"><head><meta name="viewport" content="width=device-width, initial-scale=1"><style>'+ "\n".join(css)+'</style></head><body><main class="shell"><section id="planner" class="page active"><div class="tp-workspace-host">'+markup+'</div></section></main></body></html>')
                    for width in (375,1440):
                        page.set_viewport_size({"width":width,"height":900})
                        panel=page.locator(".tp-solver-constraints")
                        self.assertTrue(panel.is_visible())
                        for item in panel.locator(".tp-force-grid .input").all():
                            rect=item.bounding_box()
                            self.assertGreaterEqual(rect["height"],44)
                            self.assertGreaterEqual(rect["x"],-2)
                            self.assertLessEqual(rect["x"]+rect["width"],width+2)
                        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"),width+2)
                        print(f"P5_CONSTRAINTS_BROWSER {theme} {width}px")
            finally:browser.close()
