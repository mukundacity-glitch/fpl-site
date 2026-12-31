"""Canonical fallback export must preserve source precision and refuse bad inputs."""
from datetime import timedelta
import gzip
import hashlib
import json
import unittest

from scripts.refresh_site_fdr import build_export
from site_fdr import validated_rows
from test_published_edition import edition_bytes, NOW, SHA
from vortex_math_bridge import EditionUnavailable


class CanonicalFDRExportTests(unittest.TestCase):
    def setUp(self):
        _, receipt, self.boot, self.fixtures, raw = edition_bytes()
        doc = json.loads(raw)
        math = {**receipt["selected_math"], "team_fdr":"VORTEX-V1-PHASE4-POISSON-CS-FDR"}
        doc["metadata"]["selected_math"] = math
        raw = json.dumps(doc, separators=(",", ":")).encode()
        self.forecast = gzip.compress(raw)
        self.receipt = dict(receipt, selected_math=math, forecast_sha256=hashlib.sha256(raw).hexdigest())

    def test_real_bridge_preserves_fractional_fdr_and_provenance(self):
        payload = build_export(self.forecast, self.receipt, SHA, self.boot, self.fixtures, now=NOW)
        self.assertEqual(len(payload["rows"]),2)
        self.assertEqual(payload["forecast_sha256"],self.receipt["forecast_sha256"])
        self.assertEqual(payload["source_ref"], SHA)
        rows = validated_rows(payload,self.fixtures,{t["id"]:t for t in self.boot["teams"]},now=NOW)
        self.assertEqual(rows[163,1]["attack_fdr"],2.5)
        self.assertEqual(rows[163,1]["defence_fdr"],3.1)
        self.assertEqual(rows[163,1]["overall_fdr"],2.8)
        self.assertEqual(rows[163,2]["xg"],1.1)

    def test_invalid_receipt_or_changed_schedule_blocks_publication(self):
        with self.assertRaises(EditionUnavailable):
            build_export(self.forecast, dict(self.receipt,forecast_sha256="0"*64),
                         SHA,self.boot,self.fixtures,now=NOW)
        changed=[dict(self.fixtures[0],team_a=1)]
        with self.assertRaises(EditionUnavailable):
            build_export(self.forecast,self.receipt,SHA,self.boot,changed,now=NOW)

    def test_deferred_training_warning_is_preserved_and_must_match_receipt(self):
        doc=json.loads(gzip.decompress(self.forecast))
        pending={"gameweek":16,"match_id":"fixture","missing":["shots"],"policy":"defer_single_latest_gameweek"}
        doc["metadata"]["provider_history_pending"]=pending
        doc["metadata"]["settled_history_gameweeks"]=list(range(1,16))
        doc["metadata"]["excluded_history_gameweeks"]=[16]
        raw=json.dumps(doc,separators=(",",":")).encode()
        forecast=gzip.compress(raw)
        receipt=dict(self.receipt,forecast_sha256=hashlib.sha256(raw).hexdigest(),provider_history_pending=pending)
        payload=build_export(forecast,receipt,SHA,self.boot,self.fixtures,now=NOW)
        self.assertEqual(payload["provider_history_pending"],pending)
        with self.assertRaises(EditionUnavailable):
            build_export(forecast,dict(receipt,provider_history_pending=dict(pending,gameweek=15)),
                         SHA,self.boot,self.fixtures,now=NOW)

    def test_expired_edition_cannot_be_republished_as_fresh(self):
        with self.assertRaises(ValueError):
            build_export(self.forecast,self.receipt,SHA,self.boot,self.fixtures,now=NOW+timedelta(hours=9))

    def test_fractional_export_requires_provenance_and_expiry(self):
        payload=build_export(self.forecast,self.receipt,SHA,self.boot,self.fixtures,now=NOW)
        teams={t["id"]:t for t in self.boot["teams"]}
        bad=dict(payload,source_ref="bad")
        with self.assertRaises(ValueError):
            validated_rows(bad,self.fixtures,teams,now=NOW)
        with self.assertRaises(ValueError):
            validated_rows(payload,self.fixtures,teams,now=NOW+timedelta(hours=9))
        self.assertEqual(len(validated_rows(payload,self.fixtures,teams,now=NOW+timedelta(hours=9),allow_stale=True)),2)
