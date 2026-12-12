"""CPU synthetic models only; never imports CUDA or changes native recipe."""
import copy
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import native_batch as b


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / 'source.png'
        self.source.write_bytes(b'cpu fixture, not production image')
        self.scene = self.root / 'batch/LayerPano3D/photorealistic/index_0001'
        self.plan = dict(output=str(self.root / 'batch'), reserve_bytes=10_000_000_000,
                         growth_bytes={s: 100 for s in b.native.STAGES}, monitor_seconds=.01,
                         scenes=[dict(index=1, source=str(self.source), scene=str(self.scene),
                                      identity=dict(source_sha256=b.native.sha(self.source), sample=dict(scene_type='indoor')))])
        self.identity = b.digest(self.plan)
        self.calls = []
        self.free = 100_000_000_000

    def tearDown(self):
        self.temp.cleanup()

    def fake_model(self, attempt, cmd, plan, budget):
        self.calls.append(cmd)
        p = attempt / 'payload'
        (p / str(len(self.calls))).write_text('CPU fixture')
        b.save(attempt / 'job.json', {'pid': 0, 'synthetic': True})
        return dict(exit=0, warning=False)

    def execute(self, **kwargs):
        with patch.object(b, 'run_model', side_effect=self.fake_model), patch.object(b.native, 'validate'), patch.object(b.shutil, 'disk_usage', side_effect=lambda p: SimpleNamespace(free=self.free)):
            return b.execute(self.plan, self.identity, check=lambda p: None, **kwargs)

    def state(self):
        return json.loads((Path(self.plan['output']) / 'state.json').read_text())

    def test_partition_original_nonconsecutive_70(self):
        ids = [0, 501] + list(range(1000, 1068))
        manifest = dict(identity=dict(layout='GEN-OUTPUT-001/v1', samples=[dict(index=i, variant='photorealistic', seed=16806) for i in reversed(ids)]))
        selected = b.select(manifest)
        self.assertEqual(selected, list(range(1000, 1068)))
        self.assertEqual(len(set(selected) | b.EXCLUDED), 70)
        self.assertFalse(set(selected) & b.EXCLUDED)
        manifest['identity']['samples'][0]['index'] = 0
        with self.assertRaises(RuntimeError):
            b.select(manifest)

    def test_bad_seed_rejected(self):
        manifest = dict(identity=dict(layout='GEN-OUTPUT-001/v1', samples=[dict(index=i, variant='photorealistic', seed=1) for i in [0,501]+list(range(1,69))]))
        with self.assertRaises(RuntimeError):
            b.select(manifest)

    def test_precopy_space_no_copy_no_model_pause_not_failed_completed(self):
        self.free = self.plan['reserve_bytes'] + 99
        with patch.object(b.shutil, 'copytree') as copytree:
            self.assertEqual(self.execute(), 75)
            copytree.assert_not_called()
        self.assertFalse(self.calls)
        self.assertEqual(self.state()['status'], 'paused')
        self.assertEqual(self.state()['reason'], 'space')
        self.assertFalse(list(self.scene.glob('*.partial-*')))

    def test_copy_budget_included(self):
        self.scene.mkdir(parents=True)
        previous = self.root / 'payload'; previous.mkdir()
        (previous / 'file').write_bytes(b'previous')
        with patch.object(b.shutil, 'disk_usage', return_value=SimpleNamespace(free=self.plan['reserve_bytes'] + 100)):
            with self.assertRaises(b.SpacePause):
                b.run_stage(self.scene, self.plan['scenes'][0], 1, previous, self.plan, self.identity)
        self.assertFalse(list(self.scene.glob('*.partial-*')))

    def test_postcopy_no_launch_and_resume_prepared_without_recopy(self):
        self.scene.mkdir(parents=True)
        row = self.plan['scenes'][0]
        with patch.object(b.shutil, 'disk_usage', side_effect=[SimpleNamespace(free=self.free), SimpleNamespace(free=1)]), patch.object(b, 'run_model') as model:
            with self.assertRaises(b.SpacePause):
                b.run_stage(self.scene, row, 0, None, self.plan, self.identity)
            model.assert_not_called()
        self.assertEqual(len(list(self.scene.glob('*.partial-*'))), 1)
        with patch.object(b.shutil, 'copytree', wraps=b.shutil.copytree) as copytree:
            self.assertEqual(self.execute(), 0)
            self.assertEqual(copytree.call_count, 7)  # prepared first stage not recopied
        self.assertEqual(len(self.calls), 8)
        self.assertEqual(self.state()['status'], 'completed')

    def test_exact_decimal_boundary(self):
        with patch.object(b.shutil, 'disk_usage', return_value=SimpleNamespace(free=10_000_000_100)):
            b.admission(self.root, 'panodepth', 0, self.plan)
            with self.assertRaises(b.SpacePause):
                b.admission(self.root, 'panodepth', 1, self.plan)
        self.assertEqual(b.RESERVE_BYTES, 10_000_000_000)

    def test_resume_completed_stages_never_rerun(self):
        self.assertEqual(self.execute(), 0)
        self.assertEqual(len(self.calls), 8)
        self.assertEqual(self.execute(), 0)
        self.assertEqual(len(self.calls), 8)

    def test_resume_only_unfinished_stage(self):
        original = self.fake_model
        def pause_after_one(*args):
            result = original(*args)
            self.free = 1
            return result
        with patch.object(b, 'run_model', side_effect=pause_after_one), patch.object(b.native, 'validate'), patch.object(b.shutil, 'disk_usage', side_effect=lambda p: SimpleNamespace(free=self.free)):
            self.assertEqual(b.execute(self.plan, self.identity, check=lambda p: None), 75)
        self.assertEqual(len(self.calls), 1)
        self.free = 100_000_000_000
        self.assertEqual(self.execute(), 0)
        self.assertEqual(len(self.calls), 8)

    def test_active_partial_never_overwritten(self):
        attempt = self.scene / '.stage_2_panodepth.partial-fixture'
        (attempt / 'payload').mkdir(parents=True)
        b.save(attempt / 'job.json', {'pid': 123})
        before = b.native.inventory(attempt)
        with self.assertRaises(RuntimeError):
            self.execute()
        self.assertEqual(b.native.inventory(attempt), before)
        self.assertFalse(self.calls)
        self.assertEqual(self.state()['status'], 'failed')

    def test_bad_prepared_partial_rejected(self):
        attempt = self.scene / '.stage_2_panodepth.partial-fixture'
        (attempt / 'payload').mkdir(parents=True)
        b.save(attempt / 'prepared.json', {'identity': 'wrong', 'files': {}})
        with self.assertRaises(RuntimeError):
            self.execute()
        self.assertFalse(self.calls)

    def test_completed_tampering_no_models(self):
        self.execute()
        next((self.scene / 'stage_2_panodepth/payload').iterdir()).write_text('tampered')
        with self.assertRaises(RuntimeError):
            self.execute()
        self.assertEqual(len(self.calls), 8)

    def test_plan_and_source_identity_changes_rejected(self):
        self.execute()
        changed = copy.deepcopy(self.plan); changed['reserve_bytes'] += 1
        with self.assertRaises(RuntimeError):
            b.execute(changed, b.digest(changed), check=lambda p: None)
        self.source.write_text('tampered')
        with self.assertRaises(RuntimeError):
            self.execute()
        self.assertEqual(len(self.calls), 8)

    def test_growth_warning_stops_next_stage_without_kill(self):
        def warning(*args):
            result = self.fake_model(*args); result['warning'] = True; return result
        with patch.object(b, 'run_model', side_effect=warning), patch.object(b.native, 'validate'):
            self.assertEqual(b.execute(self.plan, self.identity, check=lambda p: None), 75)
        self.assertEqual(len(self.calls), 1)
        self.assertTrue((self.scene / 'stage_2_panodepth/receipt.json').exists())
        self.assertEqual(self.state()['reason'], 'growth-warning')

    def test_real_cpu_child_timing_disk_warning_and_failure(self):
        import subprocess
        attempt = self.root / 'attempt'; (attempt / 'payload').mkdir(parents=True)
        real_popen = subprocess.Popen
        monitor = SimpleNamespace(terminate=lambda: None, wait=lambda: 0)
        def launch(cmd, **kw):
            return monitor if cmd[0] == 'nvidia-smi' else real_popen(cmd, **kw)
        cmd = [sys.executable, '-c', 'from pathlib import Path; import time; Path(' + repr(str(attempt / 'payload/x')) + ').write_bytes(b"x"*8192); time.sleep(.04)']
        budget = dict(growth_bytes=1)
        with patch.object(b.subprocess, 'Popen', side_effect=launch), patch.object(b.native, 'REPO', self.root), patch.dict(b.os.environ, LAYERPANO_NATIVE_PREFIX=b.os.environ.get('LAYERPANO_NATIVE_PREFIX', '/usr')):
            result = b.run_model(attempt, cmd, self.plan, budget)
        self.assertEqual(result['exit'], 0)
        self.assertTrue(result['warning'])
        self.assertGreater(result['wall_seconds'], 0)
        self.assertTrue((attempt / 'time.txt').read_text())
        self.assertTrue((attempt / 'disk.jsonl').read_text())
        self.assertEqual(json.loads((attempt / 'job.json').read_text())['argv'], cmd)
        self.assertTrue((attempt / 'launch-intent.json').exists())

    def test_multi_scene_scene_major_order(self):
        row = copy.deepcopy(self.plan['scenes'][0]); row['index'] = 2; row['scene'] = str(self.scene.parent / 'index_0002')
        self.plan['scenes'].append(row); self.identity = b.digest(self.plan)
        self.execute()
        self.assertEqual(len(self.calls), 16)
        self.assertTrue(all('index_0001' in ' '.join(c) for c in self.calls[:8]))
        self.assertTrue(all('index_0002' in ' '.join(c) for c in self.calls[8:]))
        self.assertEqual(self.state()['completed'], [1, 2])


if __name__ == '__main__':
    unittest.main(verbosity=2)
