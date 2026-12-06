import json,unittest,subprocess,tempfile
from pathlib import Path
import visual150 as v
class TestVisual(unittest.TestCase):
    def test_validate(self):
        with self.assertRaises(ValueError):v.rows([{"kind":"Shake","start":2,"end":1}],3)
        with self.assertRaises(ValueError):v.rows([{"kind":"hue=oops","start":0,"end":1}],3)
    def test_automatic(self):
        c={"semantic":{"events":[{"kind":"impact","t":11,"confidence":.95},{"kind":"death","t":12,"confidence":.99},{"kind":"fail","t":20,"confidence":.6}]}}
        r=v.automatic(c,10,15,"brainrot")
        self.assertEqual(len(r),1);self.assertEqual(r[0]["kind"],"Shake")
        self.assertEqual(v.automatic(c,10,15,"clean"),[])
    def test_ffmpeg_chain(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);png=d/"overlay.png"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=red:s=64x64",
                "-frames:v","1","-threads","1","-y",str(png)],check=True)
            for kind in v.KINDS:
                row={"kind":kind,"start":.1,"end":.4,"path":str(png)}
                cmd=["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=s=1080x1920:r=12:d=.6".replace("d=.6","d=0.6")]
                filters=["[0:v]null[base]"]
                label,_=v.apply({"visual_effects":[row]},filters,cmd,"[base]",1,.6)
                subprocess.run(cmd+["-filter_complex_threads","1","-filter_complex",";".join(filters),"-map",label,
                    "-an","-t","0.6","-f","null","-"],check=True,timeout=30)
if __name__=="__main__":unittest.main()
