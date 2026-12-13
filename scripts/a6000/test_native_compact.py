import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import native_compact as r
import compact_storage as c

class CompactTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.scene=Path(self.tmp.name)/'index_0100';self.scene.mkdir()
        self.row=dict(source=str(self.scene/'source.png'),identity=dict(sample=dict(scene_type='indoor')))
        self.plan=dict(parent_identity='parent',growth_bytes={s:100 for s in r.n.STAGES},reserve_bytes=10,monitor_seconds=1)
    def stage(self,i,files):
        p=r.stage_path(self.scene,i);(p/'payload').mkdir(parents=True)
        for rel,data in files.items():
            q=p/'payload'/rel;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(data)
        c.save(p/'receipt.json',dict(exit=0,identity='parent',files=r.n.inventory(p/'payload')))
        return p
    def attempt(self):
        p=self.scene/'attempt';p.mkdir();return p
    def test_gs_no_training_copy(self):
        self.stage(3,{'layering/layer0/mask.png':b'mask'})
        train=self.stage(4,{'traindata/layer0/point.ply':b'training'})
        a=self.attempt();cmd,refs=r.prepare(self.scene,5,a,self.row)
        self.assertEqual(cmd[cmd.index('--input_dir')+1],str(train/'payload'))
        self.assertEqual(list((a/'payload').rglob('*')),[])
        self.assertTrue((a/'input-view/layering/layer0/mask.png').is_symlink())
        self.assertNotIn('traindata',str(refs))
    def test_traindata_readonly_layering(self):
        self.stage(3,{'layering/rgb_sr.png':b'rgb'})
        a=self.attempt();cmd,refs=r.prepare(self.scene,4,a,self.row)
        self.assertEqual(cmd[cmd.index('--layerpano_dir')+1],str(a/'input-view/layering'))
        self.assertFalse((a/'payload/layering').exists())
    def test_render_reads_numeric_max_original(self):
        gs=self.stage(5,{'scene/gsplat_layer2.ply':b'two','scene/gsplat_layer10.ply':b'ten','scene/other':b'x'})
        a=self.attempt();cmd,refs=r.prepare(self.scene,6,a,self.row)
        self.assertEqual(cmd[-2:],[ '--input_ply',str(gs/'payload/scene/gsplat_layer10.ply')])
        self.assertEqual(list((a/'payload').rglob('*')),[])
        self.assertEqual(len(refs),1)
    def test_early_mutable_copy_only_layering(self):
        prior=self.stage(0,{'layering/rgb.png':b'rgb','debug/large':b'not_needed'})
        a=self.attempt();r.prepare(self.scene,1,a,self.row)
        self.assertEqual((a/'payload/layering/rgb.png').read_bytes(),b'rgb')
        self.assertFalse((a/'payload/debug').exists())
        self.assertNotEqual((a/'payload/layering/rgb.png').stat().st_ino,(prior/'payload/layering/rgb.png').stat().st_ino)
    def test_partial_never_replayed(self):
        p=self.scene/'.stage_2_panodepth.partial-x';p.mkdir()
        c.save(p/'prepared.json',dict(identity='current'))
        c.save(p/'job.json',dict(pid=1))
        with patch.object(r.b,'run_model') as model:
            with self.assertRaises(RuntimeError):r.run_stage(self.scene,0,self.row,self.plan,'current')
            model.assert_not_called()
    def test_precopy_pause_no_prepare(self):
        with patch.object(r.b,'admission',side_effect=r.b.SpacePause({})),patch.object(r,'prepare') as prep:
            with self.assertRaises(r.b.SpacePause):r.run_stage(self.scene,0,self.row,self.plan,'current')
            prep.assert_not_called()
        self.assertFalse(list(self.scene.glob('.*partial-*')))
    def test_postcopy_pause_no_model(self):
        with patch.object(r.b,'admission',side_effect=[{},r.b.SpacePause({})]),patch.object(r.b,'run_model') as model:
            with self.assertRaises(r.b.SpacePause):r.run_stage(self.scene,0,self.row,self.plan,'current')
            model.assert_not_called()
        p=next(self.scene.glob('.*partial-*'));self.assertTrue((p/'prepared.json').exists())
    def test_resume_completed_no_model(self):
        self.stage(0,{'layering/rgb':b'x'})
        with patch.object(r.b,'run_model') as model:
            self.assertFalse(r.run_stage(self.scene,0,self.row,self.plan,'current'));model.assert_not_called()
    def test_predecessor_receipt_requires_explicit_versioned_plan_binding(self):
        stage = self.stage(0, {'layering/rgb': b'x'})
        plan = dict(self.plan, parent_identity='older', resume_identity='parent')
        with patch.object(r.b, 'run_model') as model:
            self.assertFalse(r.run_stage(self.scene, 0, self.row, plan, 'new'))
            model.assert_not_called()
        del plan['resume_identity']
        with self.assertRaises(RuntimeError): r.run_stage(self.scene, 0, self.row, plan, 'new')

    def test_validation_link_removed_on_failure(self):
        a=self.attempt();(a/'payload').mkdir();(a/'input-view/layering').mkdir(parents=True)
        with patch.object(r.n,'validate',side_effect=RuntimeError('bad')):
            with self.assertRaises(RuntimeError):r.validate(self.scene,4,a)
        self.assertFalse((a/'payload/layering').is_symlink())

if __name__=='__main__':unittest.main()
