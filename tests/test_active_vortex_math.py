"""Exercise real website entry points against the immutable canonical edition."""
import asyncio
import os
import unittest
from unittest.mock import patch,AsyncMock
import math

import FPL_VORTEX_9_1_0 as app
from vortex_math_bridge import EditionUnavailable, SOURCE_NAME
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
        if isinstance(edition,Exception):
            patch.object(app,'current_candidate',side_effect=edition).start()
        else:
            patch.object(app,'current_candidate',return_value=edition).start()

    def test_active_pool_has_exact_full_horizon_values_and_source(self):
        self.patches(self.edition)
        pool,_,_,gw=asyncio.run(app.build_pool(10))
        self.assertEqual((gw,len(pool)),(16,683))
        for p in pool:
            self.assertEqual(p["forecast_source"],SOURCE_NAME)
            self.assertEqual(p["source_ref"],self.edition.source_ref)
            for week in p["weeks"]:
                canonical=self.edition.project(p["id"],week["gw"])
                self.assertEqual((week["xpts"],week["xmins"],week["coverage"]),
                                 (canonical["xpts"],canonical["xmins"],canonical["coverage"]))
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

    def test_deterministic_free_hit_is_legal_and_has_no_fabricated_distribution(self):
        from types import SimpleNamespace
        self.patches(self.edition)
        req=SimpleNamespace(mode="FH",budget=1000,horizon=1,risk="balanced",
            bench_policy="balanced",lock_ids=[],avoid_ids=[],xmins_overrides={})
        out=asyncio.run(app.chip_strategy(req))
        self.assertEqual(len(out["players"]),15)
        self.assertTrue(app.valid_squad(out["players"]))
        self.assertLessEqual(out["used"],1000)
        self.assertEqual(len(out["starters"]),11)
        self.assertEqual(out["model"],SOURCE_NAME)
        self.assertIsNone(out["simulation"]["p90"])
        self.assertEqual(out["simulation"]["status"],"unavailable")
