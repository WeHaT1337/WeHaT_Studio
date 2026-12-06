import json, tempfile, subprocess, unittest, threading
from pathlib import Path
import creator150 as c
import shorts_engine as e
import studio
import updater

class TestIntegration(unittest.TestCase):
    def config(self,src,duration=8):
        template=dict(studio.DEFAULTS,gpu=False,cpu_threads=2,filter_threads=1)
        a={"source":str(src),"duration":duration,"profile":"brainrot"}
        row={"start":1,"end":5,"score":84,"semantic":{"perspective":"third-person",
             "events":[{"kind":"fail","t":2,"confidence":.95}],"caption":"THAT WENT WELL"}}
        return c.prepare_config(template,a,row)
    def test_asset_names(self):
        self.assertEqual(len(c.available_memes()),4)
        import sound1494
        with tempfile.TemporaryDirectory() as d:
            for k,(name,_) in c.BUILTIN_MEMES.items():
                p=sound1494.resolve(name,d);self.assertTrue(p.is_file())
                self.assertEqual(sound1494.rows(json.dumps([[1,name,80]]),3)[0][1],name)
    def test_config(self):
        cfg=self.config("source.mp4")
        self.assertEqual(cfg["ai_sound_mode"],"Manual")
        self.assertEqual(json.loads(cfg["extra_sounds"]),[[1,"FAHHH (recreated)",82]])
        self.assertEqual(cfg["mode"],"Full game + blurred background")
    def test_real_render_and_manifest(self):
        self.assertEqual(updater.VERSION,"1.5.0")
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);src=d/"source.mp4";out=d/"out.mp4"
            subprocess.run([e.executable("ffmpeg"),"-v","error","-f","lavfi","-i",
                "testsrc2=s=320x180:r=30:d=8","-f","lavfi","-i",
                "sine=frequency=300:sample_rate=48000:duration=8","-c:v","libx264",
                "-c:a","aac","-y",str(src)],check=True)
            cfg=self.config(src)
            e.render(cfg,out)
            m=e.probe(out);self.assertEqual((m["width"],m["height"]),(1080,1920))
            self.assertTrue(m["audio"]);self.assertAlmostEqual(m["duration"],4,delta=.1)
    def test_word_caption_ass(self):
        import caption150
        cfg=self.config("source.mp4")
        caption150.apply_speech(cfg,[{"start":.1,"end":.5,"text":"LOOK OUT","active":0}],4)
        with tempfile.TemporaryDirectory() as d:
            e.subtitle_file(d,e.captions(cfg,4),"",cfg)
            self.assertIn("0000FFFF", (Path(d)/"hook.ass").read_text(encoding="utf-8"))
    def test_queue(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"source.mp4";p.write_bytes(b"fixture")
            template=dict(studio.DEFAULTS,folder=d,channel="",gpu=False)
            a={"source":str(p),"duration":8,"profile":"clean","signature":c.signature(p)}
            row={"start":1,"end":6,"score":80}
            path=Path(d)/"jobs.json";jobs=c.create_batch(path,template,a,[row])
            self.assertEqual(jobs[0]["state"],"approved")
            stop=threading.Event();stop.set()
            result=c.process_batch(path,stop)
            self.assertEqual(result["jobs"][0]["state"],"approved")
if __name__=="__main__":unittest.main()
