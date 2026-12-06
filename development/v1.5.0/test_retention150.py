import unittest
from retention150 import refine,duplicate,deduplicate
class TestRetention(unittest.TestCase):
    def test_refine(self):
        a={"profile":"brainrot","candidates":[{"start":0,"end":30,"semantic":{"events":[{"kind":"fail","t":17,"confidence":.95}]}}]}
        r=refine(a)["candidates"][0]
        self.assertEqual((r["start"],r["end"]),(12,21))
        self.assertEqual(a["candidates"][0]["start"],0)
    def test_abstain(self):
        a={"profile":"brainrot","candidates":[{"start":0,"end":30,"semantic":{"events":[{"t":17,"confidence":.5}]}}]}
        self.assertEqual(refine(a),a)
    def test_duplicate(self):
        a=[(1<<n)-1 for n in (5,10,15,20,25,30,35,40)]
        self.assertTrue(duplicate(a,a))
        self.assertFalse(duplicate([0]*8,[0]*8))
        self.assertEqual(len(deduplicate([{"frame_hashes":a},{"frame_hashes":a}])),1)
if __name__=="__main__":unittest.main()
