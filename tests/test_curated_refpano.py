"""CPU-only: execute native load_models/run_sample with injected fake dependencies."""
import copy
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

from PIL import Image

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from scripts import curated_refpano as batch


class ResidentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        (self.base / 'source').mkdir()
        self.metadata = self.base / 'source/metadata.json'
        self.metadata.write_text(json.dumps({'samples': [
            dict(index=i, scene_type=scene, content='NEVER USE TOP LEVEL',
                 photorealistic=dict(prompt=prompt, original_path=f'static/photorealistic/{scene}/room/{i}.jpg'),
                 stylized=dict(prompt='NEVER USE STYLIZED'))
            for i, scene, prompt in [(0, 'indoor', 'Café "warm" chairs.'),
                                     (501, 'outdoor', 'Lake, mountains and a cabin.')]]}), encoding='utf-8')
        self.lora = self.base / 'fake weights.safetensors'
        self.lora.write_bytes(b'CPU TEST ONLY; not a checkpoint')
        self.cfg = dict(schema=batch.SCHEMA, layout=batch.LAYOUT, generation_method=batch.METHOD,
                        metadata=str(self.metadata), source_sha256=batch.digest(self.metadata),
                        output_root=str(self.base / 'outputs'), expected_count=2, seed=16806,
                        lora_path=str(self.lora), settings=batch.NATIVE)
        self.config = self.base / 'config.json'
        self.config.write_text(json.dumps(self.cfg))
        self.plan = batch.plan(self.config)
        self.loads, self.loras, self.calls, self.generators = [], [], [], []
        test = self

        class Generator:
            def __init__(self, device):
                test.assertEqual(device, 'cpu')
                self.state = None
                test.generators.append(self)

            def manual_seed(self, seed):
                self.state = seed
                return self

        class FakePipe:
            @classmethod
            def from_pretrained(cls, *args, **kwargs):
                test.loads.append((args, kwargs))
                return cls()

            def to(self, device):
                test.assertEqual(device, 'cuda')  # call checked; no CUDA executed

            def load_lora_weights(self, *args, **kwargs):
                test.loras.append((args, kwargs))

            def enable_model_cpu_offload(self):
                pass

            def enable_vae_tiling(self):
                pass

            def __call__(self, prompt, **kwargs):
                test.assertEqual(kwargs['generator'].state, 16806)
                kwargs['generator'].state += 99  # expose accidental RNG reuse
                test.calls.append((prompt, kwargs))
                return SimpleNamespace(images=[Image.new('RGB', (16, 8), (len(test.calls), 20, 30))])

        torch = ModuleType('torch')
        torch.__dict__.update(Generator=Generator, bfloat16='FAKE_BF16',
                              cuda=SimpleNamespace(is_initialized=lambda: False))
        flux = ModuleType('src.pipeline_flux')
        flux.__dict__['FluxPipeline'] = FakePipe

        def loader(name):
            self.assertEqual(name, 'gen_refpano')
            spec = importlib.util.spec_from_file_location('fixture_native_refpano', REPO / 'gen_refpano.py')
            assert spec is not None and spec.loader is not None
            native = importlib.util.module_from_spec(spec)
            with patch.dict(sys.modules, {'torch': torch, 'src.pipeline_flux': flux}):
                spec.loader.exec_module(native)
            return native
        self.loader = loader

    def execute(self, select=None):
        batch.run(self.plan, select, self.loader)

    def test_resident_native_calls_isolated_generators_and_resume(self):
        self.execute()
        self.assertEqual(len(self.loads), 1)
        self.assertEqual(len(self.loras), 1)
        self.assertEqual([c[0] for c in self.calls], [s['prompt'] for s in self.plan['identity']['samples']])
        self.assertIsNot(self.generators[0], self.generators[1])
        for _, kwargs in self.calls:
            self.assertEqual({k: v for k, v in kwargs.items() if k != 'generator'},
                             dict(height=720, width=1440, num_inference_steps=50, blend_extend=2, guidance_scale=7))
        hashes = [batch.digest(p) for p in (self.base / 'outputs').rglob('rgb.png')]
        self.execute()
        self.assertEqual(len(self.loads), 1)
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(hashes, [batch.digest(p) for p in (self.base / 'outputs').rglob('rgb.png')])
        manifest = json.loads((Path(self.plan['method_root']) / 'manifest.json').read_text())
        self.assertEqual(len(manifest['completed']), 2)
        self.assertEqual(manifest['identity']['source_sha256'], batch.digest(self.metadata))

    def test_select_then_full_resume(self):
        self.execute(501)
        self.assertEqual([c[0] for c in self.calls], ['Lake, mountains and a cabin.'])
        self.execute()
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(len(self.loads), 2)  # one load per process invocation with pending work

    def test_missing_entire_sample_directory_refused(self):
        self.execute()
        shutil.rmtree(Path(self.plan['method_root']) / 'photorealistic/index_0000')
        with self.assertRaises(FileNotFoundError):
            self.execute(501)  # still validates non-selected completion
        self.assertEqual(len(self.loads), 1)

    def test_corrupt_refused_before_load(self):
        self.execute()
        (Path(self.plan['method_root']) / self.plan['identity']['samples'][0]['output']).write_bytes(b'broken')
        with self.assertRaisesRegex(ValueError, 'SHA256'):
            self.execute()
        self.assertEqual(len(self.loads), 1)

    def test_identity_prompt_settings_seed_source_code_and_lora_refused(self):
        self.execute()
        for field in ['prompt', 'settings', 'seed', 'source', 'code']:
            changed = copy.deepcopy(self.plan)
            identity = changed['identity']
            if field == 'prompt':
                identity['samples'][0]['prompt'] += ' altered'
            elif field == 'settings':
                identity['settings']['steps'] = 10
            elif field == 'seed':
                identity['samples'][0]['seed'] = 1
            elif field == 'source':
                identity['source_sha256'] = 'wrong'
            else:
                identity['code_sha256']['gen_refpano.py'] = 'wrong'
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'identity'):
                batch.run(changed, module_loader=self.loader)
        self.lora.write_bytes(b'different')
        with self.assertRaisesRegex(ValueError, 'identity'):
            self.execute()
        self.assertEqual(len(self.loads), 1)

    def test_orphan_and_partial_outputs_refused(self):
        root = Path(self.plan['method_root'])
        root.mkdir(parents=True)
        (root / 'rgb.png').write_bytes(b'orphan')
        with self.assertRaisesRegex(ValueError, 'Unmanifested'):
            self.execute()
        (root / 'rgb.png').unlink()
        self.execute(501)
        (root / 'photorealistic/index_0000').mkdir()
        with self.assertRaisesRegex(ValueError, 'partial'):
            self.execute()
        self.assertEqual(len(self.loads), 1)

    def test_invalid_image_even_matching_hash_refused(self):
        self.execute()
        path = Path(self.plan['method_root']) / self.plan['identity']['samples'][0]['output']
        Image.new('RGB', (10, 10)).save(path)
        mp = Path(self.plan['method_root']) / 'manifest.json'
        manifest = json.loads(mp.read_text())
        manifest['completed'][self.plan['identity']['samples'][0]['output']] = batch.digest(path)
        mp.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, 'format/size'):
            self.execute()

    def test_plan_and_cli_have_no_model_imports(self):
        # A subprocess import trap makes accidental heavyweight imports fatal.
        trap = self.base / 'sitecustomize.py'
        trap.write_text('import sys\nclass Guard:\n def find_spec(self, fullname, *args):\n  if fullname.split(".")[0] in ("torch", "diffusers", "transformers", "gen_refpano"):\n   raise RuntimeError("Model import forbidden: " + fullname)\nsys.meta_path.insert(0, Guard())\n')
        import os
        env = dict(os.environ, PYTHONPATH=str(self.base))
        result = subprocess.run([sys.executable, str(REPO / 'scripts/curated_refpano.py'),
                                 '--config', str(self.config), '--plan', '--select', '501'],
                                env=env, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout)['selected_count'], 1)
        self.assertFalse((self.base / 'outputs').exists())

    def test_bad_source_hash_and_quality_rejected(self):
        for key, value in [('source_sha256', 'bad'), ('settings', {})]:
            cfg = dict(self.cfg, **{key: value})
            self.config.write_text(json.dumps(cfg))
            with self.assertRaises(ValueError):
                batch.plan(self.config)

    def snapshot(self):
        root = self.base / 'outputs'
        return {str(p.relative_to(root)): (batch.digest(p), p.stat().st_mtime_ns)
                for p in root.rglob('*') if p.is_file()}

    def test_stage_directory_missing_rejects_without_any_write_or_load(self):
        self.execute()
        shutil.rmtree(Path(self.plan['method_root']) / 'photorealistic/index_0000/stage_1_t2p')
        before = self.snapshot()
        with self.assertRaises(FileNotFoundError):
            self.execute(501)
        self.assertEqual(before, self.snapshot())
        self.assertEqual(len(self.loads), 1)

    def test_sample_missing_corrupt_identity_rejection_is_read_only(self):
        self.execute()
        output = Path(self.plan['method_root']) / self.plan['identity']['samples'][0]['output']
        output.write_bytes(b'broken')
        before = self.snapshot()
        with self.assertRaises(ValueError):
            self.execute()
        self.assertEqual(before, self.snapshot())
        changed = copy.deepcopy(self.plan)
        changed['identity']['samples'][0]['prompt'] = 'different'
        with self.assertRaises(ValueError):
            batch.run(changed, module_loader=self.loader)
        self.assertEqual(before, self.snapshot())
        shutil.rmtree(output.parent.parent)
        before = self.snapshot()
        with self.assertRaises(FileNotFoundError):
            self.execute()
        self.assertEqual(before, self.snapshot())
        self.assertEqual(len(self.loads), 1)

    def test_legacy_root_rejected_before_method_creation(self):
        root = self.base / 'outputs'
        root.mkdir()
        (root / 'manifest.json').write_text(json.dumps({'identity': {'schema': 1}}))
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, 'legacy layout'):
            self.execute()
        self.assertEqual(before, self.snapshot())
        self.assertFalse(Path(self.plan['method_root']).exists())
        self.assertEqual(self.loads, [])

    def test_legacy_manifest_at_method_root_rejected(self):
        self.execute()
        mp = Path(self.plan['method_root']) / 'manifest.json'
        manifest = json.loads(mp.read_text())
        manifest['identity']['schema'] = 1
        mp.write_text(json.dumps(manifest))
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, 'schema/layout'):
            self.execute()
        self.assertEqual(before, self.snapshot())
        self.assertEqual(len(self.loads), 1)

    def test_invalid_config_schema_types_and_paths(self):
        for key, value in [('schema', 1), ('schema', True), ('layout', 'old'),
                           ('generation_method', 'Other'), ('expected_count', True),
                           ('expected_count', 0), ('seed', True), ('metadata', ''),
                           ('output_root', []), ('lora_path', None)]:
            with self.subTest(key=key, value=value):
                self.config.write_text(json.dumps(dict(self.cfg, **{key: value})))
                with self.assertRaises(ValueError):
                    batch.plan(self.config)

    def test_relative_paths_resolve_against_config_not_cwd(self):
        cfg = dict(self.cfg, metadata='source/metadata.json',
                   lora_path='fake weights.safetensors', output_root='outputs')
        self.config.write_text(json.dumps(cfg))
        self.assertEqual(batch.plan(self.config), self.plan)
        self.assertEqual(self.plan['identity']['samples'][1]['output'],
                         'photorealistic/index_0501/stage_1_t2p/rgb.png')

    def test_other_method_not_adopted_or_modified(self):
        other = self.base / 'outputs/OtherMethod'
        other.mkdir(parents=True)
        (other / 'manifest.json').write_text('another method')
        self.execute()
        self.assertEqual((other / 'manifest.json').read_text(), 'another method')


class RealMetadataTests(unittest.TestCase):
    def test_real_70_keyset_and_verbatim_prompts(self):
        config = REPO / 'configs/curated-photo70.json'
        cfg = json.loads(config.read_text())
        metadata = (config.parent / cfg['metadata']).resolve()
        if not metadata.exists():
            self.skipTest('Real curated metadata is not installed on this host')
        plan = batch.plan(config)
        records = json.loads(metadata.read_text())['samples']
        expected = {(r['index'], 'photorealistic', r['photorealistic']['original_path']):
                    r['photorealistic']['prompt'] for r in records if 'photorealistic' in r}
        actual = {(s['index'], s['variant'], s['original_path']): s['prompt']
                  for s in plan['identity']['samples']}
        self.assertEqual(actual, expected)
        self.assertEqual(len(actual), 70)
        from collections import Counter
        self.assertEqual(Counter(s['scene_type'] for s in plan['identity']['samples']),
                         {'indoor': 35, 'outdoor': 35})


if __name__ == '__main__':
    unittest.main()
