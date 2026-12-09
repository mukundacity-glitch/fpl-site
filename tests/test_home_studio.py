import unittest
import home_studio

class HomeStudioTests(unittest.TestCase):
    def test_hosted_markup_preserves_existing_actions(self):
        from vortex_web import web_html
        page = web_html()
        for marker in ("vxHomeStudioSet", 'data-vx-home-view=', "Plan future weeks",
                       "Substitutes", "grp('GK').map(p=>pcard(p))",
                       "grp('FWD').map(p=>pcard(p))", "syncManagerFromPitch()",
                       "undoLastTransfer()", "resetToOfficialSquad()",
                       "openManualLineup()", 'id="teamMatrix"', "vxHomeViewSwitch"):
            self.assertIn(marker, page)
        self.assertEqual(page.count("function vxHomeStudioSet("), 1)
        self.assertIn("if(view!=='pitch'&&view!=='list')return;", page)
        self.assertIn('aria-pressed', page)

    def test_missing_anchor_fails_closed(self):
        with self.assertRaises(RuntimeError):
            home_studio.apply("<html></html>")

if __name__ == "__main__":
    unittest.main()
