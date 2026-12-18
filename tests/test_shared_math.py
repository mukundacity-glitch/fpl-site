"""Lock the locally distributed math to the approved MY-FPL-DATA source bytes."""
from hashlib import sha1
import json
from pathlib import Path
import unittest

import FPL_VORTEX_9_1_0 as app
from shared_math import v5

ROOT = Path(__file__).resolve().parents[1]
PIN = "b7b1f2eb62a46018d6900cd7157759f0654bbdfa"


class SharedMathReleaseTests(unittest.TestCase):
    def test_release_identity(self):
        receipt = json.loads((ROOT/"shared_math/release.json").read_bytes())
        raw = (ROOT/"shared_math/v5.py").read_bytes()
        self.assertEqual(sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest(), PIN)
        self.assertEqual(receipt["source_git_blob"], PIN)
        self.assertEqual(receipt["source_commit"], "629a61dc08de298b0b3f9f18c6d15402413faa45")
        self.assertEqual(receipt["model_id"], app.XPTS_MODEL)
        self.assertFalse(receipt["runtime_download"])
        self.assertFalse(receipt["model_promotion"])

    def test_site_uses_exact_imported_functions(self):
        for name in ("_f","xmins_estimate","_clamp","_rate90","_appearance_components",
                     "_strength_ratio","_clean_sheet_probability","fixture_projection",
                     "fixture_xpts","FDR_MULT","XPTS_MODEL"):
            with self.subTest(name=name):
                self.assertIs(getattr(app,name),getattr(v5,name))

    def test_manual_and_availability_contract(self):
        self.assertEqual(app.xmins_estimate({},override=100),(90,"manual",[]))
        self.assertEqual(app.xmins_estimate({},override=-1),(0,"manual",[]))
        self.assertEqual(app.xmins_estimate({"status":"s","starts":10,"minutes":900})[0],0)
        self.assertEqual(app.fixture_xpts({"element_type":3},3,0,True),0.0)
