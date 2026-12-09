import unittest
import player_presentation

class PlayerPresentationTests(unittest.TestCase):
    def test_only_css_is_added(self):
        before = "<html><head><style>body{color:red}</style></head><body>existing</body></html>"
        after = player_presentation.apply(before)
        self.assertEqual(after.replace(player_presentation.CSS + "\n", "", 1), before)
    def test_layout_scope(self):
        for marker in ("#players .vx-table", "#manualplan .mp-person", "#planner .tp90 .tpPitch", "#pitch .vxPlayer", "minmax(0,1fr)", "prefers-reduced-motion"):
            self.assertIn(marker, player_presentation.CSS)
    def test_missing_anchor(self):
        with self.assertRaises(RuntimeError):
            player_presentation.apply("<html></html>")

if __name__ == "__main__":
    unittest.main()
