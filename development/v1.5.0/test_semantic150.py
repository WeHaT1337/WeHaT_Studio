import json,unittest
from semantic150 import parse_result,word_captions,parse_seed
class TestSemantic(unittest.TestCase):
    def test_strict_events(self):
        x={"perspective":"third-person","confidence":.9,"summary":"visible event",
           "scores":{"comedy":90},"events":[{"kind":"fail","frame":1,"confidence":.92},
            {"kind":"death","frame":100,"confidence":1},{"kind":"chaos","frame":0,"confidence":.1}],
           "caption":"THAT WAS CLOSE"}
        y=parse_result(json.dumps(x),[3,5,7])
        self.assertEqual(y["perspective"],"third-person")
        self.assertEqual(y["events"],[{"kind":"fail","t":5,"confidence":.92}])
    def test_abstain(self):
        x={"perspective":"first-person","confidence":.5,"caption":"NOT EVIDENCE","events":[]}
        y=parse_result(json.dumps(x),[2,3])
        self.assertEqual(y["perspective"],"unknown")
        self.assertEqual(y["caption"],"")
    def test_reject_nan(self):
        with self.assertRaises(ValueError):parse_result('{"confidence":NaN}',[1])
    def test_seed(self):
        self.assertEqual(parse_seed('{"confidence":0.96,"box":[450,300,550,600]}'),[.45,.3,.55,.6])
        self.assertIsNone(parse_seed('{"confidence":0.7,"box":[450,300,550,600]}'))
        self.assertIsNone(parse_seed('{"confidence":0.99,"box":[0,0,1000,1000]}'))
    def test_word_captions(self):
        w=[{"start":0,"end":.4,"word":"Look"},{"start":.4,"end":.8,"word":"out"},
           {"start":1.8,"end":2,"word":"oops"}]
        y=word_captions(w,3)
        self.assertEqual([x["active"] for x in y],[0,1,0])
        self.assertEqual(y[0]["text"],"Look out")
if __name__=="__main__":unittest.main()
