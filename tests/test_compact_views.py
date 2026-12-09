import unittest
from vortex_web import web_html

class CompactViewsTests(unittest.TestCase):
    def test_players_continuous_table_and_header(self):
        page = web_html()
        line = next(x for x in page.splitlines() if x.startswith("function drawPlayerDb(){"))
        for marker in ("let shown=arr,", "vx-refresh-icon", "Refresh player statistics", "renderPlayers(false,true)", "loading=\"lazy\"", "vxExport()", "vxReset()"):
            self.assertIn(marker, line)
        for marker in ("VORTEX player intelligence", "Data coverage", "vxForecastHeader(v)", "Next ›", "Actuals: FPL. Forecasts are estimates.", "vx-bottom"):
            self.assertNotIn(marker, line)
    def test_candidate_explicit_grid_children(self):
        page = web_html()
        line = next(x for x in page.splitlines() if x.startswith("function tpCandidateRows(){"))
        for marker in ("vxCandIdentity", "vxCandFixtures", "tpTransferIn", "badgeTag(p)", "tpFdr(p)"):
            self.assertIn(marker, line)
        self.assertIn('grid-template-areas:"portrait stats action" "fixtures fixtures fixtures"', page)
