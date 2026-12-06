import json,unittest
from unittest.mock import patch
from PIL import Image
import quality152 as q
def reads(seq):
    return [{"t":i+.5,"kda":v} for i,v in enumerate(seq)]
class TestQuality2(unittest.TestCase):
    def test_short_whole_context(self):
        a={"duration":42.05,"candidates":[{"start":10,"end":22,"score":95},{"start":25,"end":41,"score":70}]}
        c=q.windows(a);self.assertEqual(len(c),1);self.assertEqual(c[0]["start"],0);self.assertEqual(c[0]["end"],42.05)
    def test_streak_five(self):
        # Synthetic counter sequence matching the observed structure of a five-kill streak;
        # no user footage or pixels are committed.
        seq=[[18,4,6]]*13+[[19,4,6]]*5+[[20,4,6]]*7+[[21,4,6]]*4+[[22,4,6]]*5+[[23,4,6]]*8
        e=q.streak(reads(seq));self.assertEqual(e["kills"],5);self.assertEqual(e["payoff"],34.5)
        c=q.windows({"duration":42.05,"candidates":[]})[0]
        row=q.from_streak(c,e,{});self.assertEqual((row["start"],row["end"]),(0,42.05));self.assertEqual(row["semantic"]["events"],[])
    def test_no_invented_kills(self):
        for seq in ([[18,4,6]]*20,[[18,4,6]]*3+[[19,4,6]]+[[18,4,6]]*4,
                    [[18,4,6]]*3+[[19,5,6]]*3+[[20,6,6]]*3,
                    [[18,4,6]]*3+[[19,4,6]]*3+[None]*9+[[20,4,6]]*3):
            self.assertIsNone(q.streak(reads(seq)))
    def test_hud_parser(self):
        raw=json.dumps({"rows":[{"row":0,"kda":[18,4,6]},{"row":1,"kda":[True,4,6]},{"row":2,"kda":[19,4,6]},{"row":2,"kda":[20,4,6]}]})
        self.assertEqual(q.read_rows(raw,4),[(18,4,6),None,None,None])
    def test_manual_not_recommendation(self):
        c=q.manual({"duration":42});self.assertTrue(c["manual_source"]);self.assertEqual(c["semantic"]["events"],[])
        with self.assertRaises(ValueError):q.manual({"duration":120})
    def test_window_merge(self):
        a={"duration":800,"candidates":[{"start":10,"end":32,"score":95},{"start":40,"end":62,"score":70}]}
        c=q.windows(a);self.assertEqual(len(c),1);self.assertEqual(c[0]["end"],62)
if __name__=="__main__":unittest.main()
