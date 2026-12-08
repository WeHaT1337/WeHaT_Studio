import unittest,threading,math,json
from unittest.mock import patch
import camera154 as c
class Tests(unittest.TestCase):
    def candidate(self):
        return {"start":0,"end":42.05,"hud_evidence":{"kills":5,"payoff":33.125,"states":[{"last":11.5},{"last":13.5},{"last":24.5},{"last":27.5},{"last":32.5},{"last":41.5}]}}
    def test_pacing(self):
        a=c.trimmed(self.candidate(),42.05);self.assertEqual((a["start"],a["end"]),(6,36.625))
        b=self.candidate();b["keep_full_replay"]=True;self.assertEqual(c.trimmed(b,42.05)["end"],42.05)
    def rows(self,n=150):return [[(.98,(780+round(70*math.sin(i/15)),220,62,7))] for i in range(n)]
    def test_short_hole(self):
        rows=self.rows();rows[50]=[];rows[51]=[]
        boxes,conf=c.choose(rows,1720,720);self.assertEqual(len(boxes),150);self.assertEqual(sum(v==0 for v in conf),2)
    def test_wrong_identity_ambiguous(self):
        rows=self.rows()
        for i in range(50,90):rows[i].append((.97,(1100,250,62,7)))
        with self.assertRaises(ValueError):c.choose(rows,1720,720)
    def test_long_loss(self):
        rows=self.rows();rows[50:57]=[[]]*7
        with self.assertRaises(ValueError):c.choose(rows,1720,720)
    def test_score_margin(self):
        import hud141
        cfg={"source":"fixture","start":"6","end":"36.625"};meta={"width":2580,"height":1080}
        region=hud141.preset(hud141.SCORE,2580,1080);region["left"]=87.8
        with patch("hud147.detect_score",return_value=region):
            out,report=c.hud(cfg,self.candidate(),meta,"ffmpeg")
        r=json.loads(out["hud_overlays"])[0]
        self.assertLessEqual(r["left"],84.1)
    def test_full_vertical_path(self):
        rows=self.rows();r=c.path_from_rows(rows,[[] for _ in rows],1720,720,30)
        self.assertGreaterEqual(r["camera_review"]["estimated_body_fit_percent"],98)
        self.assertGreaterEqual(min(z for _,z in r["zoom_curve"]),1)
        self.assertLessEqual(len(r["points"]),22)
        import tracking140
        cfg=tracking140.apply_config({},r)
        self.assertTrue(cfg["zoom_on"]);self.assertEqual(cfg["zoom_end"],"30")
if __name__=="__main__":unittest.main()
