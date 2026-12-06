import json,unittest
from PIL import Image
import quality151 as q
def response(**kw):
    d=dict(accepted=True,perspective="top-down",outcome="failure",setup_frame=2,payoff_frame=6,
           before="Player stands beside the ledge",after="Player falls into the visible gap",
           player_involved=True,appeal="notable",confidence=.94,observation="Player missed the ledge and fell",caption="gravity said no")
    d.update(kw);return json.dumps(d)
class Fake:
    def __init__(self,*r):self.r=iter(r)
    def infer(self,*a):return next(self.r)
def sample(path,a,b,ffmpeg,count,cancel):
    return [a+(b-a)*(i+.5)/count for i in range(count)],[Image.new("RGB",(32,32),(i*10,0,0)) for i in range(count)]
def analysis(n=1):
    return dict(source="fixture",profile="brainrot",duration=100,candidates=[dict(start=i*30,end=i*30+22,score=100-i*20) for i in range(n)])
class TestQuality(unittest.TestCase):
    def test_activity_is_not_outcome(self):
        for response_ in [response(accepted=False),response(outcome="chaos"),response(appeal="ordinary"),
                          response(player_involved=False),response(confidence=.7),response(setup_frame=6),response(after="Player stands beside the ledge")]:
            self.assertIsNone(q.parse(response_,list(range(12))))
    def test_missing_fields_never_zero_fills(self):
        self.assertIsNone(q.parse('{"accepted":true,"outcome":"failure"}',list(range(12))))
    def test_reject_conflicting_second_pass(self):
        r=q.rank(analysis(),Fake(response(),response(outcome="escape")),sample)
        self.assertEqual(r["candidates"],[])
        self.assertEqual(len(r["rejected"]),1)
    def test_no_quota_and_timed_audio(self):
        r=q.rank(analysis(3),Fake(response(accepted=False),response(),response(),response(accepted=False)),sample,limit=5)
        self.assertEqual(len(r["candidates"]),1)
        self.assertEqual(len(r["rejected"]),2)
        c=r["candidates"][0]
        self.assertEqual(q.sound_events(c)[0]["t"],c["verified_outcome"]["payoff"])
        self.assertLess(c["end"]-c["start"],22)
    def test_legacy_and_generic_sound_blocked(self):
        self.assertEqual(q.sound_events({"semantic":{"events":[{"kind":"chaos","t":1,"confidence":1}]}}),[])
        self.assertEqual(q.sound_events({"verified_outcome":{"outcome":"elimination","payoff":5},"semantic":{"events":[]}}),[])
    def test_caption_narration_removed(self):
        self.assertEqual(q.parse(response(caption="A dramatic combat sequence unfolds"),list(range(12)))["caption"],"")
    def test_scoring_varies(self):
        a=q.parse(response(),list(range(12)));b=q.parse(response(appeal="exceptional",confidence=.99),list(range(12)))
        self.assertGreater(q.score(b,b,80,"brainrot"),q.score(a,a,100,"brainrot"))
if __name__=="__main__":unittest.main()
