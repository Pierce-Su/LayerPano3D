import json
from pathlib import Path
import unittest
import numpy as np
from mountain import polygon_mask, stats

class MountainTests(unittest.TestCase):
    def test_polygon_bounds_and_seam(self):
        a=json.loads(Path(__file__).with_name('mountain-polygons.json').read_text())
        w,h=a['image_size_wh']
        for p in a['polygons']:
            self.assertGreaterEqual(len(p['vertices']),3)
            for x,y in p['vertices']:
                self.assertTrue(0<=x<w and 0<=y<h)
        m=polygon_mask(a)
        self.assertEqual(m.shape,(1024,2048))
        self.assertTrue(m[:,0].any() and m[:,-1].any())
        self.assertFalse(m[:100].any())
        self.assertFalse(m[600:].any())
    def test_native_statistic_not_flat_depth(self):
        a=np.arange(100,dtype=float)
        s=stats(a)
        self.assertEqual(s['native_statistic'],np.mean(a[25:]))
        self.assertEqual(s['unique_values'],100)
        self.assertGreater(s['std'],0)
    def test_exclusion_is_not_unassigned_fill(self):
        a={'image_size_wh':[5,3],'polygons':[{'vertices':[[0,0],[2,0],[2,2],[0,2]]}]}
        poly=polygon_mask(a);seg=np.zeros((3,5),dtype=int)
        seg[0,:3]=[1,2,3]
        m=poly&~np.isin(seg,[1,2,3])
        self.assertEqual(int(m.sum()),6)
        self.assertFalse(m[:,3:].any())
    def test_nan_rejected(self):
        with self.assertRaises(AssertionError):stats(np.array([float('nan')]))

if __name__=='__main__':unittest.main()
