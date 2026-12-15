"""Focused I/O/recipe tests; not a substitute for real downstream execution."""
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
import full_rescue as f


class FullRescueTests(unittest.TestCase):
    def test_cache_exact_allowlist_no_fake_stage_receipts(self):
        self.assertEqual(set(f.cached_inputs()),{'rgb.png','depth.npy','depth_pred.png',
            'layer0/layer0_mask.png','layer0/layer0_mask_smooth.png',
            'layer1/layer1_mask.png','layer1/layer1_mask_smooth.png'})

    def test_original_downstream_recipe(self):
        for stage in ('layerdata','sr','traindata','gs'):
            self.assertEqual(f.commands(stage),f.n.commands(f.ROOT/'data',f.e.RGB,'outdoor')[f.n.STAGES.index(stage)])

    def test_no_upstream_generation_or_smoothing(self):
        self.assertEqual(f.STAGES,('layerdata','sr','traindata','gs','render360','renderzigzag'))
        self.assertNotIn('autolayering',f.STAGES)
        self.assertNotIn('panodepth',f.STAGES)

    def test_final_is_numeric_largest_not_lexicographic(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            for i in (2,9,10): (p/f'gsplat_layer{i}.ply').touch()
            self.assertEqual(f.final_ply(p).name,'gsplat_layer10.ply')

    def test_missing_final_fails_without_fabrication(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(RuntimeError,'No actual final'):
                f.final_ply(Path(d))

    def test_renders_read_exact_final_ply_no_copy(self):
        with tempfile.TemporaryDirectory() as d,patch.object(f,'ROOT',Path(d)):
            scene=Path(d)/'data/scene';scene.mkdir(parents=True)
            (scene/'gsplat_layer2.ply').touch()
            for s in ('render360','renderzigzag'):
                cmd=f.commands(s)
                self.assertEqual(cmd[-2:],['--input_ply',str(scene/'gsplat_layer2.ply')])
                self.assertEqual(cmd[:-2],f.n.commands(f.ROOT/'data',f.e.RGB,'outdoor')[f.n.STAGES.index(s)])


if __name__=='__main__': unittest.main()
