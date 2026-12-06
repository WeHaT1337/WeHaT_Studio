import tempfile,unittest,subprocess
from pathlib import Path
from production import Timeline, candidate_plan, output_duration, BatchQueue, render_draft, probe

def plan(path="fake.mp4",duration=8):
    a={"source":str(path),"duration":duration,"profile":"brainrot"}
    return candidate_plan(a,{"start":1,"end":5,"score":80})

class TestProduction(unittest.TestCase):
    def test_timeline(self):
        t=Timeline(plan())
        t.split(0,3);self.assertEqual(len(t.plan["segments"]),2)
        t.merge(0);self.assertEqual(len(t.plan["segments"]),1)
        t.undo();self.assertEqual(len(t.plan["segments"]),2)
        t.redo();self.assertEqual(len(t.plan["segments"]),1)
        t.replay(0);self.assertEqual(output_duration(t.plan),8)
        t.adjust(0,speed=2);self.assertEqual(output_duration(t.plan),6)
        t.delete(0);self.assertEqual(output_duration(t.plan),4)
    def test_ramp(self):
        t=Timeline(plan());t.ramp(0,.5,2,4)
        self.assertEqual(len(t.plan["segments"]),4)
        self.assertEqual([x["speed"] for x in t.plan["segments"]],[.5,1,1.5,2])
        t.undo();self.assertEqual(len(t.plan["segments"]),1)
    def test_queue(self):
        with tempfile.TemporaryDirectory() as d:
            q=BatchQueue(Path(d)/"q.json")
            k=q.add(plan())
            with self.assertRaises(ValueError):q.render(k,d)
            q.approve(k)
            self.assertEqual(BatchQueue(q.path).get(k)["state"],"approved")
    def test_real_render(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);src=d/"source.mp4";out=d/"out.mp4";fx=d/"fx.wav"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",
                "testsrc2=s=320x180:r=30:d=8","-f","lavfi","-i",
                "sine=frequency=300:sample_rate=48000:duration=8","-c:v","libx264",
                "-c:a","aac","-y",str(src)],check=True)
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",
                "sine=frequency=800:sample_rate=48000:duration=0.5","-y",str(fx)],check=True)
            p=plan(src);t=Timeline(p);t.split(0,3);t.adjust(1,speed=2,freeze=.5,grayscale=True,visual="shake")
            p=t.plan;p["captions"]=[{"start":.1,"end":1.5,"text":"WAIT FOR IT"}]
            p["effects"]=[{"sound":"test","start":1.0,"gain":.8}]
            p["music"]=str(fx);p["music_gain"]=.1
            render_draft(p,out,{"test":{"path":fx,"duration":.5}},resolution=(360,640))
            duration,audio=probe(out)
            self.assertTrue(audio);self.assertAlmostEqual(duration,3.5,delta=.25)
            import json
            data=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(out)]))
            v=next(s for s in data["streams"] if s["codec_type"]=="video")
            self.assertEqual((v["width"],v["height"]),(360,640))
            with self.assertRaises(FileExistsError):render_draft(p,out)
if __name__=="__main__":unittest.main()
