import unittest
from datetime import datetime, timezone, timedelta
from site_competitions import render_window
from fpl_fdr.render import calendar_table

class TestCompetitionCalendar(unittest.TestCase):
    def test_canonical_calendar_and_competition(self):
        now = datetime(2026,12,16,12,tzinfo=timezone.utc)
        kick = (now+timedelta(days=2)).isoformat()
        second = (now+timedelta(days=9)).isoformat()
        ts=now.isoformat()
        teams={1:{"id":1,"code":3,"name":"Arsenal","short_name":"ARS"},2:{"id":2,"code":6,"name":"Spurs","short_name":"TOT"}}
        fixtures=[{"id":i,"event":g,"kickoff_time":k,"team_h":1,"team_a":2,"finished":False,"started":False} for i,g,k in [(1,16,kick),(2,17,second)]]
        rows=[]
        for f in fixtures:
            for tid,oid,venue in [(1,2,"H"),(2,1,"A")]:
                rows.append({"fixture_id":f["id"],"gameweek":f["event"],"team_id":tid,"opponent_id":oid,"venue":venue,"kickoff":f["kickoff_time"],"attack_fdr":2,"defence_fdr":3,"overall_fdr":2.5,"projected_goals":1.75,"cs_probability":.41,"status":"current research forecast","finished":False,"started":False})
        payload={"execution_mode":"live","stale":False,"as_of_utc":ts,"prediction_as_of_utc":ts,"generated_at_utc":ts,"teams":list(teams.values()),"rows":rows,"supplemental_schedule":{"as_of_utc":ts,"events":[{"id":"cup1","type":"EUROPE","competition_code":"UCL","team_codes":["ARS"],"start_utc":(now+timedelta(days=4)).isoformat(),"opponent":"PSG","venue":"A","source":"verified schedule"}],"complete_club_coverage":[]}}
        result=render_window(payload,fixtures,teams,16,now)
        self.assertEqual(result["weeks"],[16,17,18,19,20])
        self.assertIn('data-competition="UCL"',result["html"])
        self.assertIn('class="cup-label">UCL',result["html"])
        self.assertIn('TOT[H]',result["html"])
        self.assertIn('2.5',result["html"])
        self.assertIn('1.75',result["html"])
        self.assertIn('41%',result["html"])
        self.assertTrue(result["schedule_available"])
        payload.pop("supplemental_schedule")
        result=render_window(payload,fixtures,teams,16,now)
        self.assertFalse(result["schedule_available"])
        self.assertNotIn('data-competition="UCL"',result["html"])
        self.assertIn("coverage unknown",result["schedule_status"])
