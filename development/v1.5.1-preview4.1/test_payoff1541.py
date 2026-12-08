import json,unittest,tempfile
from pathlib import Path
import payoff1541 as p,visual150
class Tests(unittest.TestCase):
    def config(self):
        return {"visual_effects":"[]","captions":"23.125 | 24.625 | ONE MORE...\n27.125 | 29.125 | PENTAKILL"}
    def test_title_and_duplicate(self):
        c=p.prepare(self.config(),{"hud_evidence":{"kills":5,"banner_count":5,"payoff":33.125}},6,36.625,"brainrot")
        r=visual150.rows(c["visual_effects"],30.625)[0]
        self.assertEqual((r["title"],r["start"]),( "PENTAKILL",27.125));self.assertNotIn("PENTAKILL",c["captions"])
        self.assertIn("ONE MORE",c["captions"]);self.assertEqual(p.title_for({"kills":5}),"5 IN A ROW")
        self.assertEqual(p.prepare(self.config(),{"hud_evidence":{"kills":5,"banner_count":5,"payoff":33.125}},6,36.625,"clean"),self.config())
    def test_safe_ass(self):
        row={"kind":p.KIND,"start":1,"end":3,"x":.5,"y":.68,"size":.68,"title":"PENTAKILL"}
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(p.ass(d,[row],.5));self.assertTrue(p.ass(d,[row],1.5))
            self.assertIn("PENTAKILL",(Path(d)/"payoff.ass").read_text())
            self.assertTrue(p.ass(d,[row]));self.assertIn("0:00:01.00,0:00:03.00",(Path(d)/"payoff.ass").read_text())
        with self.assertRaises(ValueError):visual150.rows([dict(row,title=r"{\p1}injected")],5)
    def test_camera(self):
        r={"points":[[0,50,50],[5,50,50]],"zoom_curve":[[0,1],[5,1]],"duration":5,"analysis_resolution":[1720,720],
           "sample_rate":5,"boxes":[[820,240,80,80]]*25,"confidence":[1]*25,"enemy_cues":[],"camera_review":{}}
        new,yes=p.pulse(r,2);self.assertTrue(yes);self.assertLessEqual(len(new["points"]),22)
        self.assertGreater(max(z for _,z in new["zoom_curve"]),1.)
        r["confidence"][10]=0;self.assertFalse(p.pulse(r,2)[1])
        row={"kind":p.KIND,"start":2,"end":4,"title":"PENTAKILL","x":.5,"y":.68,"size":.68}
        self.assertIsNotNone(p.place(new,row))
if __name__=="__main__":unittest.main()
