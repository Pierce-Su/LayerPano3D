import ast
import importlib.util
from pathlib import Path
import unittest
p=Path(__file__).with_name('experiment.py')
spec=importlib.util.spec_from_file_location('rescue',p)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
NATIVE=p.parents[2]/'gen_autolayering.py'

class Contract(unittest.TestCase):
    def test_native_pin(self):self.assertEqual(m.sha(NATIVE),m.NATIVE_SHA)
    def test_only_sand_removed(self):
        bg,_=m.native_parts(NATIVE.read_text())
        self.assertEqual(m.background(False,bg),bg)
        changed=m.background(True,bg)
        self.assertEqual(set(bg)-set(changed),{102})
        self.assertTrue({113,119}<=set(changed))
        self.assertEqual(changed,[i for i in bg if i!=102])
    def test_invalid_labels_rejected(self):
        for bg in ([102,113],[102,119],[102,113,119,102]):
            with self.assertRaises(AssertionError):m.background(True,bg)
    def test_tail_preserved(self):
        original=ast.parse(NATIVE.read_text())
        _,tail=m.native_parts(NATIVE.read_text())
        self.assertEqual(ast.dump(tail.body[-1]),ast.dump(original.body[-1]))
        start=next(i for i,n in enumerate(original.body) if ast.dump(n)==ast.dump(tail.body[2]))
        self.assertEqual([ast.dump(n) for n in tail.body[2:]],[ast.dump(n) for n in original.body[start:]])
        compile(tail,str(NATIVE),'exec')
    def test_no_downstream(self):
        _,tail=m.native_parts(NATIVE.read_text())
        self.assertNotIn('subprocess',ast.unparse(tail))
        self.assertNotIn('from_pretrained',ast.unparse(tail))
    def test_execute_real_native_tail_fixture(self):
        try:
            import numpy as np
            import torch,cv2
            from PIL import Image
            from sklearn.cluster import KMeans
        except ImportError:self.skipTest('remote existing model environment required')
        import tempfile,random,os
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as td:
            _,tail=m.native_parts(NATIVE.read_text())
            for rescue in (False,True):
                out=Path(td)/str(rescue);out.mkdir()
                seg=torch.ones((40,80),dtype=torch.int64)
                seg[:10]=2; seg[10:20]=3;seg[20:25]=-1
                env=dict(np=np,torch=torch,cv2=cv2,Image=Image,KMeans=KMeans,random=random,os=os,h=40,w=80,
                    segmentation=seg,segments_info=[dict(id=i,label_id=l,score=.99) for i,l in [(1,102),(2,119),(3,113)]],
                    model=SimpleNamespace(config=SimpleNamespace(id2label={102:'sand',119:'sky-other-merged',113:'water-other'})),
                    depth_array=np.arange(3200).reshape(40,80),image_array=np.zeros((40,80,3),dtype='uint8'),
                    args=SimpleNamespace(debug=False),bg_labels=m.background(rescue,[102,119,113]),panoptic_dir=str(out))
                exec(compile(tail,str(NATIVE),'exec'),env)
                paths=list(out.glob('layer*/layer*_mask.png'))
                self.assertEqual(len(paths),int(rescue))
                if rescue:self.assertTrue(np.array_equal(np.array(Image.open(paths[0]))>0,seg.numpy()==1))

if __name__=='__main__':unittest.main()
