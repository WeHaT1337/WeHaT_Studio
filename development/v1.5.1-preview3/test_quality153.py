import json,unittest,tempfile,wave
from pathlib import Path
from PIL import Image
from unittest.mock import patch
import quality152,quality153 as q,sounds153
def reads(seq):
    return [{"t":i+.5,"kda":v} for i,v in enumerate(seq)]
def seq():
    return [[18,4,6]]*6+[None]*6+[[19,4,6]]*2+[None]*4+[[20,4,6]]*7+[[21,4,6]]*3+[[22,4,6]]*5+[[23,4,6]]*9
class Fake:
    def __init__(self):self.calls=0
    def infer(self,t,frames,prompt):
        self.calls+=1
        n=frames[0].height//(10+8)
        if self.calls==1:return '{"rows":broken'
        return json.dumps({"rows":[{"row":i,"kda":[18,4,6]} for i in range(n)]})
class Tests(unittest.TestCase):
    def test_bad_json_retries(self):
        frames=[(i+.5,Image.new("RGB",(80,10))) for i in range(6)]
        r,log=q.read_hud("",0,6,Fake(),frames=frames)
        self.assertEqual(len([v for v in r if v["kda"]]),6)
        self.assertIn("error",log[0]);self.assertEqual(sum(l["stage"]=="malformed retry" for l in log),3)
    def test_exact_failure_shape(self):
        r=reads(seq());base=quality152.streak(r);self.assertEqual(base["kills"],4)
        self.assertEqual(q.recover(r,base,{"count":5})["kills"],5)
        self.assertEqual(q.recover(r,base,{"count":4})["kills"],4)
        self.assertEqual(q.recover(r,base,None)["kills"],4)
        r[8]["kda"]=[18,5,6];self.assertEqual(q.recover(r,base,{"count":5})["kills"],4)
    def test_retry_restored_chain(self):
        s=seq();s[6:12]=[[18,4,6]]*6
        s[14:18]=[[19,4,6]]*4
        self.assertEqual(quality152.streak(reads(s))["kills"],5)
    def test_banner_gate(self):
        r=[{"row":0,"count":5,"text":"PENTAKILL!","personal":True},{"row":1,"count":5,"text":"PENTAKILL","personal":False},{"row":2,"count":5,"text":"PENTAKILL","personal":True}]
        self.assertEqual(q.banner_rows(json.dumps({"rows":r}),3),{0:5,2:5})
    def test_payoff_and_audio(self):
        r=reads(seq());e=q.recover(r,quality152.streak(r),{"count":5});e["banner_count"]=5
        p=q.edit_plan({"hud_evidence":e},0,42.05,"brainrot")
        self.assertEqual(p["captions"][-1][2],"PENTAKILL")
        self.assertEqual(p["sounds"][-1][:2],(33.5,"Creator payoff impact"))
        self.assertEqual(q.edit_plan({},0,42,"brainrot")["sounds"],[])
        self.assertEqual(q.edit_plan({"hud_evidence":e},0,42.05,"clean")["sounds"],[])
    def test_dense_transition(self):
        r=[{"t":32+i*.25,"kda":[22 if i<4 else 23,4,6]} for i in range(8)]
        self.assertEqual(q.exact_payoff(r,[23,4,6],[22,4,6])["time"],33)
    def test_sounds(self):
        import array
        with tempfile.TemporaryDirectory() as d:
            sounds153.install(d)
            for name,file in sounds153.ASSETS.items():
                with wave.open(str(Path(d)/file),"rb") as w:
                    a=array.array("h",w.readframes(w.getnframes()))
                    self.assertEqual(w.getframerate(),48000)
                    self.assertGreater(max(abs(x) for x in a),20000)
                    self.assertLessEqual(max(abs(x) for x in a),26000)
                    self.assertEqual(a[0],0);self.assertEqual(a[-1],0)
if __name__=="__main__":unittest.main()
