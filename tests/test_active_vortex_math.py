"""Exercise real website entry points against the immutable canonical edition."""
import asyncio
import io
import json
import os
import unittest
from base64 import b64encode
from wsgiref.util import setup_testing_defaults
from unittest.mock import patch,AsyncMock
import math

import FPL_VORTEX_9_1_0 as app
import site_fdr
import vortex_math_bridge
from vortex_web import app as web_app
from vortex_math_bridge import EditionUnavailable, SOURCE_NAME, overlay_live_availability
from vortex_math_site import project_window, decision_pool
import test_vortex_math_candidate as fixture


@unittest.skipUnless(os.environ.get("VORTEX_CANDIDATE_FIXTURES"),"requires immutable live-edition fixture")
class ActiveVortexMathTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture.CandidateTests.setUpClass()
        cls.edition=fixture.CandidateTests.edition
        cls.boot=fixture.CandidateTests.inputs['bootstrap']
        cls.fx=fixture.CandidateTests.inputs['fixtures']

    def patches(self, edition):
        self.addCleanup(patch.stopall)
        patch.object(app,'bootstrap',new_callable=AsyncMock,return_value=self.boot).start()
        patch.object(app,'fixtures',new_callable=AsyncMock,return_value=self.fx).start()
        patch.object(app,'deadline_gameweek',
                     side_effect=lambda events: vortex_math_bridge.deadline_gameweek(
                         events, now=fixture.CandidateTests.inputs['now'])).start()
        if isinstance(edition,Exception):
            patch.object(app,'current_candidate',side_effect=edition).start()
            patch.object(app,'current_team_edition',side_effect=edition).start()
        else:
            patch.object(app,'current_candidate',return_value=edition).start()
            patch.object(app,'current_team_edition',return_value=edition).start()

    def request(self, path, payload=None):
        env = {}
        setup_testing_defaults(env)
        password = "unit-test-only-vortex-forecast-access"
        env.update(PATH_INFO=path,
                   HTTP_AUTHORIZATION="Basic " + b64encode(f"vortex:{password}".encode()).decode())
        if payload is not None:
            body = json.dumps(payload).encode()
            env.update(REQUEST_METHOD="POST", CONTENT_TYPE="application/json",
                       CONTENT_LENGTH=str(len(body)), **{"wsgi.input": io.BytesIO(body)})
        response = []
        with patch.dict(os.environ, {"VERCEL": "", "VERCEL_ENV": "", "VERCEL_PROJECT_ID": "",
                                     "VORTEX_PREVIEW_PASSWORD": password}):
            data = json.loads(b"".join(web_app(env, lambda status, headers: response.append(status))))
        return response[0], data

    def test_active_pool_has_exact_full_horizon_values_and_source(self):
        self.patches(self.edition)
        pool,_,_,gw=asyncio.run(app.build_pool(10))
        self.assertEqual((gw,len(pool)),(16,683))
        for p in pool:
            self.assertEqual(p["forecast_source"],SOURCE_NAME)
            self.assertEqual(p["source_ref"],self.edition.source_ref)
            live=next(e for e in self.boot["elements"] if e["id"]==p["id"])
            for week in p["weeks"]:
                canonical=self.edition.project(p["id"],week["gw"])
                expected=overlay_live_availability(canonical, live) if week["gw"]==p["weeks"][0]["gw"] else canonical
                self.assertEqual((week["xpts"],week["xmins"],week["coverage"]),
                                 (expected["xpts"],expected["xmins"],expected["coverage"]))
        matrix=asyncio.run(app.team_matrix(10))
        self.assertEqual(matrix["source_ref"],self.edition.source_ref)
        for team in matrix["teams"]:
            for week in team["weeks"]:
                canonical=self.edition.team_rows(team["id"],week["gw"])
                self.assertEqual([f["projected_goals_raw"] for f in week["fixtures"]],
                                 [f["projected_goals"] for f in canonical])
        status=asyncio.run(app.model_feed_status())
        self.assertEqual(status["verified_player_count"],683)
        self.assertEqual(status["source"],SOURCE_NAME)

    def test_active_missing_input_preserves_players_but_never_invents_values(self):
        self.patches(EditionUnavailable("missing",code="PROVIDER_MISMATCH"))
        pool,_,_,_=asyncio.run(app.build_pool(3))
        self.assertEqual(len(pool),683)
        self.assertTrue(all(p["xmins"] is None and p["next_xpts"] is None and
                            p["horizon_xpts"] is None for p in pool))
        with self.assertRaises(EditionUnavailable):
            decision_pool(pool,range(3))
        status=asyncio.run(app.model_feed_status())
        self.assertEqual(status["status"],"unavailable")
        self.assertEqual(status["diagnostics"][0]["code"],"PROVIDER_MISMATCH")

    def test_team_matrix_stays_live_while_player_history_is_pending(self):
        self.patches(self.edition)
        with patch.object(app,'current_candidate',side_effect=EditionUnavailable('lagged history',code='HISTORY_PENDING')):
            status = asyncio.run(app.model_feed_status())
            pool,_,_,_ = asyncio.run(app.build_pool(1))
        self.assertEqual(status['status'],'partial')
        self.assertEqual(status['verified_player_forecast_gameweeks'],[])
        self.assertEqual(status['fdr_record_gameweeks'],list(range(16,26)))
        self.assertTrue(all(p['next_xpts'] is None for p in pool))

    def test_hosted_decisions_preserve_the_shared_settlement_blocker(self):
        self.patches(self.edition)
        pending = EditionUnavailable("Unsettled official gameweek", code="HISTORY_PENDING",
                                     source_ref=self.edition.source_ref)
        routes = {
            "/api/optimize": {"horizon": 1},
            "/api/transfers": {"horizon": 1},
            "/api/planner-paths": {"horizon": 1},
            "/api/chips": {"horizon": 1},
            "/api/chip-strategy": {"mode": "FH"},
            "/api/chip-strategy-recalc": {"mode": "FH"},
            "/api/chip-candidates": {"mode": "FH"},
        }
        with patch.object(app, "current_candidate", side_effect=pending):
            for path, payload in routes.items():
                with self.subTest(path=path):
                    status, data = self.request(path, payload)
                    self.assertEqual(status, "503 Service Unavailable")
                    self.assertEqual(data["diagnostics"], [pending.diagnostic])
                    self.assertNotIn("players", data)
                    self.assertNotIn("paths", data)

    def test_pitch_rotation_endpoint_renders_canonical_odds_for_both_sides(self):
        self.patches(self.edition)
        env = {}
        setup_testing_defaults(env)
        password = "unit-test-only-rotation-access"
        env.update(PATH_INFO="/api/home-rotation-fdr", QUERY_STRING="gw=17",
                   HTTP_AUTHORIZATION="Basic " + b64encode(f"vortex:{password}".encode()).decode(),
                   **{"wsgi.input": io.BytesIO()})
        status = []
        with patch.dict(os.environ, {"VERCEL": "", "VERCEL_ENV": "", "VERCEL_PROJECT_ID": "",
                                     "VORTEX_PREVIEW_PASSWORD": password}), \
             patch.object(vortex_math_bridge, "current_team_edition", return_value=self.edition), \
             patch.object(site_fdr, "_remote_payload", return_value={}):
            result = json.loads(b"".join(web_app(env, lambda code, headers: status.append(code))))
        self.assertEqual(status, ["200 OK"])
        self.assertEqual(result["source"], SOURCE_NAME)
        self.assertEqual(result["source_ref"], self.edition.source_ref)
        self.assertEqual(result["weeks"], list(range(17, 23)))
        html = result["html"]
        self.assertEqual(html.count('<tr data-team='), 20)
        self.assertIn('data-rotation-group="17"', html)
        self.assertIn('data-rotation-group="summary"', html)
        teams = {team["id"]: team for team in self.boot["teams"]}
        match = next(f for f in self.fx if f["event"] == 17)
        sides = [next(row for row in self.edition.team_rows(match[key], 17)
                      if row["fixture_id"] == match["id"]) for key in ("team_h", "team_a")]
        for row, opponent, side, other in ((sides[0], sides[1], "home", "away"),
                                           (sides[1], sides[0], "away", "home")):
            odds = row["odds"]
            team_name = teams[row["team_id"]]["short_name"]
            opp_name = teams[opponent["team_id"]]["short_name"]
            prediction = f"xG {row['projected_goals']:.2f} for / {opponent['projected_goals']:.2f} against"
            probabilities = (f"W/D/L {odds[side+'_win_probability']:.0%}/"
                             f"{odds['draw_probability']:.0%}/{odds[other+'_win_probability']:.0%}")
            tooltip = next(t for t in html.split('data-tip="') if t.startswith(f"{team_name} vs {opp_name}"))
            self.assertIn(f"{prediction} · {probabilities}", tooltip.split('"', 1)[0])

    def test_fixture_insights_ten_week_board_matches_canonical_average(self):
        from site_competitions import home_match_forecast, home_rotation
        from fpl_fdr.render import metric_band, metric_text
        from statistics import mean
        self.patches(self.edition)
        with patch.object(vortex_math_bridge, "current_team_edition", return_value=self.edition), \
             patch.object(site_fdr, "_remote_payload", side_effect=AssertionError("Rotation does not need the supplemental feed")):
            result = asyncio.run(home_rotation(16, insights=True))
            shorter = asyncio.run(home_rotation(18, insights=True, count=4))
            season_end = asyncio.run(home_rotation(37, insights=True, count=10))
            home = asyncio.run(home_match_forecast(17))
        self.assertEqual(home["gameweek"], 17)
        self.assertEqual(home["source"], result["source"])
        for team in self.boot["teams"]:
            tid = team["id"]
            for row in self.edition.team_rows(tid, 17):
                side = home["matches"][row["fixture_id"]][tid]
                for metric, field in (("fdr", "overall_fdr"), ("goals", "projected_goals"),
                                      ("cs", "clean_sheet_probability")):
                    self.assertEqual(side[metric], {"text": metric_text(metric, row[field]),
                                                   "band": metric_band(metric, row[field])})
        self.assertEqual(result["weeks"], list(range(16, 26)))
        self.assertEqual(shorter["weeks"], [18, 19, 20, 21])
        self.assertEqual(shorter["source_ref"], self.edition.source_ref)
        self.assertNotIn('data-rotation-group="17"', shorter["html"])
        self.assertEqual(season_end["weeks"], [37, 38])
        self.assertEqual(result["source_ref"], self.edition.source_ref)
        self.assertEqual(result["html"].count('<tr data-team='), 20)
        for team in self.boot["teams"]:
            tid = team["id"]
            rows = [row for gw in result["weeks"] for row in self.edition.team_rows(tid, gw)]
            line = result["html"].split(f'<tr data-team="{tid}"', 1)[1].split(">", 1)[0]
            expected = {"fdr": mean(r["overall_fdr"] for r in rows),
                        "goals": sum(r["projected_goals"] for r in rows) / len(result["weeks"]),
                        "cs": mean(r["clean_sheet_probability"] for r in rows)}
            for key, value in expected.items():
                self.assertIn(f' data-{key}="{value}"', line)

    def test_manual_override_uses_canonical_calculation_and_never_mutates_normal_player(self):
        self.patches(self.edition)
        pool,_,_,_=asyncio.run(app.build_pool(2,{1:0}))
        p=next(p for p in pool if p["id"]==1)
        self.assertEqual((p["next_xpts"],p["xmins"],p["scenario"]),(0,0,"manual_minutes"))
        self.assertGreater(self.edition.project(1,16)["xpts"],0)

    def test_decision_eligibility_and_unsupported_probability(self):
        self.patches(self.edition)
        pool,_,_,_=asyncio.run(app.build_pool(1))
        eligible=decision_pool(pool,[0])
        p=eligible[0]
        m=app._strategy_week_metrics(p)
        self.assertEqual(m["xpts"],p["next_xpts"])
        self.assertIsNone(m["start_prob"])
        self.assertIsNone(m["p10plus"])
        self.assertEqual(app._strategy_simulate({},0,"balanced")["status"],"unavailable")
        bad=dict(p,weeks=[dict(xpts=None,xmins=None)])
        self.assertNotIn(bad,decision_pool([bad,eligible[1]],[0]))
        with self.assertRaises(EditionUnavailable):
            decision_pool([bad,eligible[1]],[0],required=[bad["id"]])
        missing_minutes = dict(p, weeks=[dict(xpts=3)])
        with self.assertRaises(EditionUnavailable):
            decision_pool([missing_minutes],[0])

    def test_deterministic_free_hit_is_legal_and_has_no_fabricated_distribution(self):
        self.patches(self.edition)
        status, out = self.request("/api/chip-strategy", {"mode":"FH","budget":1000,"horizon":1})
        self.assertEqual(status, "200 OK")
        self.assertEqual(len(out["players"]),15)
        self.assertTrue(app.valid_squad(out["players"]))
        self.assertLessEqual(out["used"],1000)
        self.assertEqual(len(out["starters"]),11)
        self.assertEqual(out["model"],SOURCE_NAME)
        self.assertIsNone(out["simulation"]["p90"])
        self.assertEqual(out["simulation"]["status"],"unavailable")
