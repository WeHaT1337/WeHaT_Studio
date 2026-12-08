import json,unittest,copy,tempfile,wave
from pathlib import Path
import brainrot156 as b,visual150,sound1494
def cand():
    states=[]
    for i,(f,l) in enumerate(((.5,11.5),(12.5,13.5),(18.5,24.5),(25.5,27.5),(28.5,32.5),(33.5,41.5))):
        states.append({"first":f,"last":l,"kda":[18+i,4,6]})
    return {"start":0,"end":42.05,"hud_evidence":{"kills":5,"payoff":33.125,"banner_count":5,"states":states,"timing":{"interval":[32.875,33.125]}}}
class Tests(unittest.TestCase):
    def test_event_timing(self):
        e=b.hud_events(cand());self.assertEqual(len(e),5);self.assertFalse(e[1]["precise"]);self.assertEqual(e[-1]["t"],33.125)
        p=b.make_plan(cand(),6,36.625,"brainrot")
        self.assertGreaterEqual(len(p["visuals"]),4);self.assertGreaterEqual(len(p["sounds"]),4)
        self.assertTrue(Path(p["music"]).is_file());self.assertNotIn("PENTAKILL",str(p["captions"]))
        visual150.rows(p["visuals"],30.625);sound1494.rows(json.dumps(p["sounds"]),30.625)
    def test_failure_not_taunt(self):
        c={"start":0,"end":18,"verified_outcome":{"outcome":"failure","confidence":.95,"payoff":12}}
        e=b.verified_events(c);self.assertEqual(e[0]["kind"],"fail")
        p=b.make_plan(c,0,18,"brainrot");self.assertIn("cat_sad",p["visuals"][0]["path"])
        self.assertIn("mischief",p["music"])
        with self.assertRaises(ValueError):b.parse_director('{"hook":null,"reactions":[{"id":0,"recipe":"taunt"}]}',e)
    def test_no_invented_activity(self):
        self.assertIsNone(b.make_plan({"start":0,"end":20,"semantic":{"events":[{"kind":"chaos","t":2,"confidence":1}]}},0,20,"brainrot"))
    def test_model_choices_and_dedupe(self):
        e=b.hud_events(cand())
        p=b.parse_director('{"hook":"THEY KEPT COMING","reactions":[{"id":0,"recipe":"taunt"},{"id":1,"recipe":"laugh"}]}',e)
        self.assertEqual(p["reactions"],{0:"taunt"})
        for raw in ('{"hook":"PENTAKILL","reactions":[]}','{"hook":null,"reactions":[{"id":0,"recipe":"taunt"},{"id":0,"recipe":"laugh"}]}'):
            with self.assertRaises(ValueError):b.parse_director(raw,e)
    def test_safe_placement(self):
        p=b.make_plan(cand(),6,36.625,"brainrot")
        c={"visual_effects":json.dumps(p["visuals"])}
        r={"points":[[0,50,50],[30.625,50,50]],"zoom_curve":[[0,1],[30.625,1]],"duration":30.625,
           "analysis_resolution":[1720,720],"sample_rate":5,"boxes":[[820,240,80,80]]*153,
           "confidence":[1]*153,"enemy_cues":[],"camera_review":{}}
        new,review=b.place(c,r);self.assertGreater(review["camera_review"]["reaction_stickers"],2)
        r["boxes"]=[[0,0,1720,720]]*153
        new,review=b.place(c,r);self.assertEqual(json.loads(new["visual_effects"]),[])
    def test_duplicate_title(self):
        c={"visual_effects":json.dumps([{"kind":"Payoff title"}]),"captions":"0 | 1 | PENTAKILL\n2 | 3 | ONE MORE..."}
        self.assertEqual(b.remove_unreviewed_title(c)["visual_effects"],"[]");self.assertNotIn("PENTAKILL",c["captions"])
    def test_assets(self):
        for name in ("br_laugh","br_giggle","br_bounce","br_mischief"):
            with wave.open(str(b.ROOT/"sounds"/(name+".wav"))) as w:
                self.assertGreater(w.getnframes(),w.getframerate()*.5)
        from PIL import Image
        for p in (b.ROOT/"assets").glob("br_*.png"):
            with Image.open(p) as im:self.assertEqual(im.mode,"RGBA");self.assertLess(im.getchannel("A").getextrema()[0],255)
class ContextTests(unittest.TestCase):
    def test_counter_death_vs_kill(self):
        import context156 as c
        r=[{"t":i+.5,"kda":k} for i,k in enumerate([[2,1,1]]*4+[[3,1,1]]*4+[[3,2,1]]*4)]
        self.assertEqual([e["kind"] for e in c.counter_events(r)],["kill","death"])
        r=[{"t":i+.5,"kda":k} for i,k in enumerate([[2,1,1]]*4+[[3,2,1]]*4)]
        self.assertEqual(c.counter_events(r),[])
    def test_generic_grouping_and_conflict(self):
        import context156 as c
        def row(t,k,conf=.95):
            return {"start":max(0,t-4),"end":t+2,"editorial_score":80,"verified_outcome":
                    {"outcome":k,"setup":max(0,t-3),"payoff":t,"confidence":conf,"first_pass":{"confidence":conf}}}
        e,bad=c.merge_events([row(4,"failure"),row(4.5,"failure"),row(10,"elimination"),row(20,"death")])
        self.assertEqual([r["kind"] for r in e],["fail","kill","death"]);self.assertEqual(len(c.group(e)),2)
        e,bad=c.merge_events([row(4,"failure"),row(4.4,"elimination")]);self.assertEqual(e,[]);self.assertTrue(bad)
    def test_seed_gate(self):
        import context156 as c
        self.assertGreater(c.overlap([.2,.2,.4,.5],[.21,.21,.4,.5]),.8)
        self.assertEqual(c.overlap([.2,.2,.4,.5],[.6,.6,.8,.8]),0)
        self.assertEqual(c.perspective('{"perspective":"third-person","confidence":0.92}'),"third-person")
        self.assertEqual(c.perspective('{"perspective":"third-person","confidence":0.4}'),"unknown")
    def test_no_legacy_effects_when_model_abstains(self):
        cfg={"visual_effects":"[]","extra_sounds":'[[1,"Creator payoff impact",38]]',"captions":"0 | 1 | PENTAKILL"}
        out=b.apply(cfg,{"start":0,"end":20},0,20,"brainrot")
        self.assertEqual(out["extra_sounds"],"[]");self.assertEqual(out["captions"],"")
if __name__=="__main__":unittest.main()
