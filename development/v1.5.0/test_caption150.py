import json,unittest
import caption150 as c
class TestWordCaption(unittest.TestCase):
    def test_active(self):
        cfg={}
        c.apply_speech(cfg,[{"start":.1,"end":.5,"text":"Look out","active":0},{"start":.5,"end":.9,"text":"Look out","active":1}],1)
        self.assertEqual(c.active_index(cfg,.5,.9,"Look out"),1)
        self.assertIn(r"\c&H0000FFFF&",c.ass_line(cfg,.5,.9,"Look out"))
        self.assertIsNone(c.ass_line(cfg,.5,.9,"Manual edit"))
        self.assertEqual(c.active_index(dict(cfg,_word_preview=.2),0,1,"Look out"),0)
if __name__=="__main__":unittest.main()
