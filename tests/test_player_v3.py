import copy
import unittest
from unittest.mock import patch
from site_projections import apply_projection, projections, MODEL


class PlayerEdition(unittest.TestCase):
    def setUp(self):
        self.player = dict(id=1, team_id=2, weeks=[
            dict(gw=37, fixtures=[dict(fixture_id=i) for i in (8, 9)]),
            dict(gw=38, fixtures=[])])
        r = dict(gameweek=37, team_id=2, appearance_points=2., goal_points=1.,
                 assist_points=0., clean_sheet_points=0., save_points=0., penalty_save_points=0.,
                 bonus_points=0., defcon_points=0., negative_event_deductions=0.,
                 goals_conceded_deduction=0., player_clean_sheet_probability=.2,
                 appearance_probability=.95, sixty_minute_probability=.9, analytical_xpts=3.,
                 expected_minutes=80.)
        self.edition = dict(as_of="snapshot", matches={(1, 8): r, (1, 9): r}, weeks={
            (1, 37): dict(coverage="complete", fixture_count=2, analytical_xpts=6., expected_minutes=160.),
            (1, 38): dict(coverage="blank", fixture_count=0, analytical_xpts=0., expected_minutes=0.)})

    def test_double_and_blank(self):
        self.assertTrue(apply_projection(self.player, self.edition))
        self.assertEqual(self.player["xpts_model"], MODEL)
        self.assertEqual(self.player["xmins"], 160.)
        self.assertEqual([w["xpts"] for w in self.player["weeks"]], [6., 0.])
        self.assertEqual(self.player["horizon_xpts"], 6.)

    def test_pending_does_not_overwrite_part_of_window(self):
        original = copy.deepcopy(self.player)
        self.edition["weeks"][1, 38].update(coverage="pending", analytical_xpts=None)
        self.assertFalse(apply_projection(self.player, self.edition))
        self.assertEqual(self.player, original)

    def test_reject_moved_fixture(self):
        self.player["weeks"][0]["fixtures"][1]["fixture_id"] = 10
        self.assertFalse(apply_projection(self.player, self.edition))

    def test_stale_edition_does_not_replace_site_estimates(self):
        with patch("site_projections.load_edition", side_effect=ValueError("stale")):
            self.assertIsNone(projections({}, [], 37))
