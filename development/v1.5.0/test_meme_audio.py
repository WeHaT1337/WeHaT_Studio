import unittest
from meme_audio import select_effects, CATALOG
class TestMemeAudio(unittest.TestCase):
    def test_select_context(self):
        e=[{"t":5,"kind":"death","confidence":.95},{"t":6,"kind":"surprise","confidence":.99},
           {"t":15,"kind":"surprise","confidence":.9},{"t":22,"kind":"death","confidence":.9}]
        x=select_effects(e,CATALOG)
        self.assertEqual([v["sound"] for v in x],["fahhh","vine-boom"])
        self.assertAlmostEqual(x[1]["start"],15.12)
    def test_uncertainty(self):
        self.assertEqual(select_effects([{"t":5,"kind":"motion","confidence":1},
            {"t":9,"kind":"fail","confidence":.5}],CATALOG),[])
    def test_clean(self):
        self.assertEqual(select_effects([{"t":5,"kind":"fail","confidence":1}],
            CATALOG,style="clean"),[])
    def test_missing_asset(self):
        self.assertEqual(select_effects([{"t":5,"kind":"death","confidence":1}],[]),[])
if __name__=="__main__":unittest.main()
