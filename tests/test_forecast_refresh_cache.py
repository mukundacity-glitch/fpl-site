"""Refresh revalidates source identity without reparsing unchanged forecast bytes."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import vortex_math_bridge as bridge


class ForecastRefreshCacheTests(unittest.TestCase):
    def setUp(self):
        bridge.clear_published_cache()
        self.addCleanup(bridge.clear_published_cache)
        self.now = datetime.now(timezone.utc)
        self.boot = {"teams":[{"id":1,"code":1}],
                     "elements":[{"id":1,"code":100,"team":1,"element_type":3,
                                  "status":"a","chance_of_playing_next_round":100}],
                     "events":[{"id":19,"deadline_time":(self.now + timedelta(hours=2)).isoformat()}]}
        self.fixtures = [{"id":1,"event":19,"kickoff_time":(self.now + timedelta(hours=3)).isoformat(),
                          "team_h":1,"team_a":2,"started":False,"finished":False}]
        self.edition = SimpleNamespace(stale=False, gameweek=19,
                                       calculated_at=self.now.isoformat(), source_ref="a"*40)
        self.inputs = {"source_ref":"a"*40}

    def test_refresh_checks_head_but_reuses_only_same_verified_edition(self):
        with patch.object(bridge,"fetch_inputs",return_value=self.inputs) as fetch, \
             patch.object(bridge,"open_candidate",return_value=self.edition) as opening, \
             patch.object(bridge,"_attach_published"), patch.object(bridge,"persist_last_good"):
            self.assertIs(bridge.current_candidate(self.boot,self.fixtures),self.edition)
            self.assertIs(bridge.current_candidate(self.boot,self.fixtures),self.edition)
            self.assertEqual((fetch.call_count,opening.call_count),(1,1))
            bridge.refresh_published_head()
            self.assertIs(bridge.current_candidate(self.boot,self.fixtures),self.edition)
            self.assertEqual((fetch.call_count,opening.call_count),(2,1))
            bridge.refresh_published_head()
            fetch.return_value={"source_ref":"b"*40}
            bridge.current_candidate(self.boot,self.fixtures)
            self.assertEqual((fetch.call_count,opening.call_count),(3,2))

    def test_availability_and_fixture_identity_invalidate_verified_cache(self):
        with patch.object(bridge,"fetch_inputs",return_value=self.inputs), \
             patch.object(bridge,"open_candidate",return_value=self.edition) as opening, \
             patch.object(bridge,"_attach_published"), patch.object(bridge,"persist_last_good"):
            bridge.current_candidate(self.boot,self.fixtures)
            self.boot["elements"][0]["status"]="i"
            bridge.current_candidate(self.boot,self.fixtures)
            self.assertEqual(opening.call_count,2)
            self.fixtures[0]["team_a"]=3
            bridge.current_candidate(self.boot,self.fixtures)
            self.assertEqual(opening.call_count,3)

    def test_aged_forecast_cannot_reuse_fresh_label(self):
        with patch.object(bridge,"fetch_inputs",return_value=self.inputs), \
             patch.object(bridge,"open_candidate",return_value=self.edition) as opening, \
             patch.object(bridge,"_attach_published"), patch.object(bridge,"persist_last_good"):
            bridge.current_candidate(self.boot,self.fixtures)
            self.edition.calculated_at=(self.now-timedelta(hours=9)).isoformat()
            bridge.current_candidate(self.boot,self.fixtures)
            self.assertEqual(opening.call_count,2)

    def test_team_cache_revalidates_on_refresh(self):
        with patch.object(bridge,"fetch_inputs",return_value=self.inputs) as fetch, \
             patch.object(bridge,"open_team_edition",return_value=self.edition) as opening, \
             patch.object(bridge,"persist_last_good"):
            bridge.current_team_edition(self.boot,self.fixtures)
            bridge.refresh_published_head()
            bridge.current_team_edition(self.boot,self.fixtures)
            self.assertEqual((fetch.call_count,opening.call_count),(2,1))
            self.fixtures[0]["team_a"]=3
            bridge.current_team_edition(self.boot,self.fixtures)
            self.assertEqual(opening.call_count,2)
