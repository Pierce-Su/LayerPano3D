"""CPU-only pipeline declaration checks; not a full pipeline execution test."""
import argparse
import ast
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
import test_curated_refpano as fixtures
from scripts import validate_pipeline_contract as contract


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.ResidentTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.base = self.fixture.base
        self.cfg = json.loads((REPO / 'configs/curated-photo70.pipeline-contract.json').read_text())
        self.cfg['t2p_config'] = 'config.json'
        self.path = self.base / 'pipeline.json'

    def validate(self, cfg=None, select=None):
        self.path.write_text(json.dumps(self.cfg if cfg is None else cfg))
        return contract.validate(self.path, select)

    def test_two_scene_paths_dependencies_and_no_output_creation(self):
        result = self.validate()
        self.assertEqual(result['selected_count'], 2)
        self.assertEqual(result['executable_stages'], ['stage_1_t2p'])
        self.assertEqual([s['scene_type'] for s in result['samples']], ['indoor', 'outdoor'])
        for sample in result['samples']:
            for stage in sample['stages']:
                self.assertIn(f"index_{sample['index']:04d}/{stage['id']}", stage['stage_dir'])
                self.assertTrue(all(p.startswith(stage['stage_dir'] + '/') for p in stage['writes']))
            self.assertEqual(sample['stages'][2]['argv_reference_only'][-1], sample['scene_type'])
            self.assertIn('--sr', sample['stages'][5]['argv_reference_only'])
            self.assertIn('stage_5_sr/layering', ' '.join(sample['stages'][5]['argv_reference_only']))
        self.assertFalse((self.base / 'outputs').exists())
        self.assertEqual(self.validate(select=501)['samples'][0]['index'], 501)
        with self.assertRaises(ValueError):
            self.validate(select=42)

    def test_all_reference_commands_parse_with_actual_argparse_declarations(self):
        # Extract original parser.add_argument statements only, avoiding GPU imports.
        for stage in self.validate(select=501)['samples'][0]['stages']:
            entry = dict(contract.STAGES)[stage['id']]
            parser = argparse.ArgumentParser()
            nodes: list[ast.stmt] = [n for n in ast.walk(ast.parse((REPO / entry).read_text()))
                     if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)
                     and isinstance(n.value.func, ast.Attribute) and n.value.func.attr == 'add_argument']
            env = dict(parser=parser, str=str, int=int, float=float)
            exec(compile(ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[])), entry, 'exec'), env)
            argv = stage['argv_reference_only']
            parser.parse_args(argv[3:] if argv[1] == '-m' else argv[2:])

    def test_schema_and_invalid_stage_configs_rejected(self):
        cases = []
        for key, value in [('schema', 2), ('schema', True), ('status', 'working'),
                           ('phase1_stages', ['stage_1_t2p', 'stage_2_panodepth'])]:
            cfg = copy.deepcopy(self.cfg); cfg[key] = value; cases.append(cfg)
        cfg = copy.deepcopy(self.cfg); cfg['unexpected'] = True; cases.append(cfg)
        cfg = copy.deepcopy(self.cfg); cfg['stages'][2]['depends_on'] = ['stage_7_gs']; cases.append(cfg)
        cfg = copy.deepcopy(self.cfg); cfg['stages'][0]['writes'] = ['../escape']; cases.append(cfg)
        cfg = copy.deepcopy(self.cfg); cfg['stages'][2]['prepare'] = []; cases.append(cfg)
        cfg = copy.deepcopy(self.cfg); cfg['stages'][4]['native_args']['--invented'] = 1; cases.append(cfg)
        cfg = copy.deepcopy(self.cfg); cfg['stages'][4]['native_args']['--upscale'] = 'bad'; cases.append(cfg)
        cfg = copy.deepcopy(self.cfg); cfg['stages'][4]['native_args']['--control_type'] = 'bad'; cases.append(cfg)
        cfg = copy.deepcopy(self.cfg); cfg['stages'][5]['native_args']['--sr'] = False; cases.append(cfg)
        cfg = copy.deepcopy(self.cfg); cfg['stages'][2]['native_args']['--scene_type'] = 'indoor'; cases.append(cfg)
        cfg = copy.deepcopy(self.cfg); cfg['stages'][6]['native_args']['--save_dir'] = '{stage_1_t2p}'; cases.append(cfg)
        cfg = copy.deepcopy(self.cfg); cfg['stages'][3]['prepare'][0]['to'] = '/escape'; cases.append(cfg)
        cfg = copy.deepcopy(self.cfg); cfg['defaults']['sr'] = False; cases.append(cfg)
        for i, cfg in enumerate(cases):
            with self.subTest(case=i), self.assertRaises(ValueError):
                self.validate(cfg)
        self.assertFalse((self.base / 'outputs').exists())

    def test_validator_does_not_import_or_run_models(self):
        import builtins
        original = builtins.__import__
        def guarded(name, *args, **kwargs):
            if name.split('.')[0] in ('torch', 'diffusers', 'transformers', 'gen_refpano'):
                raise AssertionError('Heavy import forbidden: ' + name)
            return original(name, *args, **kwargs)
        with patch('builtins.__import__', side_effect=guarded):
            self.validate()

    def test_native_hardcoded_basename_and_artifact_evidence(self):
        # Explicit tripwires for the source assumptions behind local-copy adapters.
        anchors = {
            'gen_panodepth.py': ['{self.save_dir}/layering', 'depth.npy'],
            'gen_autolayering.py': ['{args.input_dir}/layering', 'layer{n_layer_reverse}_mask.png'],
            'gen_layerdata.py': ['layer{n_layer}_inpaint.png', 'layer{n_layer}_effective_prompt.txt'],
            'pasd/run_layers_pasd.py': ['{base_dir}/rgb_sr.png', 'layer{index}_inpaint_sr.png'],
            'gen_traindata.py': ['{self.save_dir}/traindata', 'rgb_sr.png', 'transform_matrix_{i}.npy', 'pcd_mask_layer{i}.ply'],
            'run_layerpano.py': ['{args.save_dir}/scene'],
            'LayerPano.py': ["os.path.join(input_dir,'traindata')", 'gsplat_layer{layer_idx}.ply', 'frames/rgb_{frame_idx}.png'],
            'rendering/render_video_360.py': ['renders_{elevation_deg}deg.mp4', 'gsplat_{}.ply'],
            'rendering/render_video_zigzag.py': ['renders_zigzag.mp4', 'gsplat_{}.ply'],
        }
        for name, expected in anchors.items():
            text = (REPO / name).read_text()
            for token in expected:
                with self.subTest(file=name, token=token):
                    self.assertIn(token, text)


if __name__ == '__main__':
    unittest.main()
