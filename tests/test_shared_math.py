"""Active math contract: canonical package only; archived source bytes immutable."""
from hashlib import sha1
import ast
import json
from pathlib import Path
import unittest

import FPL_VORTEX_9_1_0 as app
from vortex_math._core import player
from vortex_math_bridge import SOURCE_NAME, ENGINE_COMMIT

ROOT=Path(__file__).resolve().parents[1]
class SharedMathReleaseTests(unittest.TestCase):
    def test_release_identity(self):
        raw=(ROOT/"shared_math/v5.py").read_bytes()
        self.assertEqual(sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest(),"b7b1f2eb62a46018d6900cd7157759f0654bbdfa")
        self.assertEqual(app.XPTS_MODEL,SOURCE_NAME)
        self.assertIn(ENGINE_COMMIT,(ROOT/"pyproject.toml").read_text())
    def test_site_uses_exact_imported_functions(self):
        self.assertIs(app._f,player._f)
        self.assertIs(app._clamp,player._clamp)
        tree=ast.parse((ROOT/"FPL_VORTEX_9_1_0.py").read_text())
        for n in ast.walk(tree):
            if isinstance(n,ast.ImportFrom):
                self.assertFalse((n.module or "").startswith("shared_math"))
            if isinstance(n,ast.Import):
                self.assertNotIn("site_projections",[x.name for x in n.names])
    def test_manual_and_availability_contract(self):
        self.assertEqual(app.player_verdict({"status":"a"},None)["code"],"DATA NOTE")
        self.assertEqual(app.player_verdict({"status":"s"},0)["code"],"AVOID")
