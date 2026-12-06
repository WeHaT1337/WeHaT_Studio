import json, tempfile, unittest, subprocess
from pathlib import Path
from highlights import Sample, rank, analyze

class TestDiscovery(unittest.TestCase):
    def test_silence(self):
        self.assertEqual(rank([Sample(i,0,0) for i in range(120)],120),[])
    def test_separated_events(self):
        samples=[Sample(i,.01,.01) for i in range(200)]
        for t in (40,41,100,101,160,161):
            samples[t]=Sample(t,.22,.20)
        result=rank(samples,200,count=10)
        self.assertEqual(len(result),3)
        self.assertTrue(all(0<=c.start<c.event<c.end<=200 for c in result))
        for i,c in enumerate(result):
            for d in result[i+1:]:
                self.assertTrue(c.end+2<=d.start or d.end+2<=c.start)
    def test_cut(self):
        samples=[Sample(i,.01,0) for i in range(100)]
        samples[50]=Sample(50,.8,0)
        self.assertEqual(rank(samples,100),[])
    def test_real_decode_cache(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",
                "color=c=black:s=320x180:r=15:d=8","-f","lavfi","-i",
                "anullsrc=r=8000:cl=mono","-t","8","-c:v","libx264",
                "-c:a","aac","-y",str(p)],check=True)
            a=analyze(p,Path(d)/"cache")
            b=analyze(p,Path(d)/"cache")
            self.assertFalse(a["cached"])
            self.assertTrue(b["cached"])
            self.assertEqual(a["candidates"],[])
            self.assertEqual(a["candidates"],b["candidates"])
    def test_profiles(self):
        with self.assertRaises(ValueError):
            rank([Sample(i,0) for i in range(10)],10,profile="wrong")

if __name__=="__main__":
    unittest.main()
