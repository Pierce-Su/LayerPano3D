import copy
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import compact_storage as c
import native_compact as r
import offload_storage as o


class OffloadFixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.scene = self.root/'batch/index_0005'
        self.scene.mkdir(parents=True)
        (self.scene.parent/'control').mkdir()
        self.nas = self.root/'nas'
        self.nas.mkdir()
        self.ns = 'ssh://white/mnt/NAS/LayerPano3D'
        self.mounts = {self.ns: str(self.nas)}
        self.payloads = []
        for i, name in enumerate(r.n.STAGES):
            stage = r.stage_path(self.scene, i)
            payload = stage/'payload/layering/fixture.bin'
            payload.parent.mkdir(parents=True)
            payload.write_bytes(b'same immutable payload')
            self.payloads.append(payload)
            c.save(stage/'receipt.json', dict(exit=0, identity='parent', files={'layering/fixture.bin': c.sha(payload)}))
        c.migrate(self.scene)
        c.save(self.scene/'complete.json', dict(index=5, identity='parent'))
        self.source = self.root/'source.png'
        self.source.write_bytes(b'original-input')
        self.row = dict(index=5, scene=str(self.scene), source=str(self.source),
                        identity=dict(source_sha256=c.sha(self.source)))
        self.plan = dict(output=str(self.scene.parent), parent_identity='parent',
                         scenes=[self.row], offload_mounts=self.mounts)
        self.entries = []
        for p in sorted(self.scene.rglob('*')):
            if p.is_file():
                rel = 'photorealistic/index_0005/' + str(p.relative_to(self.scene))
                dest = self.nas/rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dest)
                self.entries.append(dict(source=str(p), destination_relative=rel,
                                         bytes=p.stat().st_size, sha256=c.sha(p)))
        self.acceptance = dict(status='verified', index=5, files=len(self.entries),
            bytes=sum(e['bytes'] for e in self.entries), manifest_sha256=o.manifest_digest(self.entries),
            source_verified=True, independent_destination_readback=True)
        self.record = o.build_record(self.scene, self.entries, self.acceptance, self.ns)
        self.plan['offload_manifests'] = {'5': self.record['manifest_sha256']}
        self.publish()
        self.controls = {p: c.sha(p) for p in self.scene.rglob('*')
                         if p.is_file() and 'payload' not in p.parts}
        # Only fixture payload is removed. Production code has no deletion API.
        for p in self.payloads:
            if p.exists(): p.unlink()

    def publish(self):
        c.save(self.scene/'.storage/offload-manifest.json', self.entries)
        c.save(self.scene/o.RECORD, self.record)

    def verify(self, mounts=None):
        return o.verify_completed(self.scene, self.row, self.plan, 'current', r.n.STAGES,
                                  self.mounts if mounts is None else mounts)

    def remote_payload(self):
        e = next(e for e in self.entries if '/payload/' in e['source'])
        return self.nas/e['destination_relative']


class OffloadTests(OffloadFixture):
    def test_export_after_local_payload_removed_preserves_lineage(self):
        result = self.verify()
        self.assertEqual(len(result), len(r.n.STAGES))
        for info in result.values():
            self.assertTrue(info['uri'].startswith(self.ns+'/'))
            self.assertEqual(c.sha(Path(info['path'])), info['sha256'])
            self.assertEqual(info['manifest_sha256'], self.record['manifest_sha256'])
        self.assertEqual(self.controls, {p: c.sha(p) for p in self.controls})

    def test_resume_skips_completed_without_stage_launch_or_regeneration(self):
        with patch.object(r, 'run_stage', side_effect=AssertionError('must not replay')):
            self.assertEqual(r.execute(self.plan, 'current'), 0)
        self.assertEqual(json.loads((self.scene.parent/'state.json').read_text())['completed'], [5])
        self.assertEqual(self.controls, {p: c.sha(p) for p in self.controls})

    def test_unreachable_mount_fails_closed_no_launch(self):
        plan = dict(self.plan, offload_mounts={self.ns: str(self.root/'unreachable')})
        with patch.object(r, 'run_stage') as launch:
            with self.assertRaises(RuntimeError): r.execute(plan, 'current')
            launch.assert_not_called()
        self.assertEqual(json.loads((self.scene.parent/'state.json').read_text())['status'], 'failed')

    def test_missing_mount_no_fallback(self):
        with self.assertRaises(RuntimeError): self.verify({})

    def test_corrupt_nas(self):
        self.remote_payload().write_bytes(b'bad')
        with self.assertRaises(RuntimeError): self.verify()

    def test_missing_nas(self):
        self.remote_payload().unlink()
        with self.assertRaises(RuntimeError): self.verify()

    def test_remote_controls_also_checked(self):
        e = next(e for e in self.entries if e['source'].endswith('complete.json'))
        (self.nas/e['destination_relative']).write_bytes(b'bad')
        with self.assertRaises(RuntimeError): self.verify()

    def test_local_receipt_tamper(self):
        (r.stage_path(self.scene, 0)/'receipt.json').write_text('{}')
        with self.assertRaises(RuntimeError): self.verify()

    def test_manifest_tamper(self):
        self.entries[0]['bytes'] += 1
        c.save(self.scene/'.storage/offload-manifest.json', self.entries)
        with self.assertRaises(RuntimeError): self.verify()

    def test_record_controls_tamper(self):
        self.record['controls'].pop('complete.json')
        self.publish()
        with self.assertRaises(RuntimeError): self.verify()

    def test_unpinned_backup_manifest_rejected(self):
        self.plan['offload_manifests'] = {}
        with self.assertRaises(RuntimeError): self.verify()

    def test_wrong_identity(self):
        self.plan['parent_identity'] = 'wrong'
        with self.assertRaises(RuntimeError): self.verify()

    def test_wrong_scene_index(self):
        self.row['index'] = 14
        with self.assertRaises(RuntimeError): self.verify()

    def test_incomplete_scene(self):
        (self.scene/'complete.json').unlink()
        with self.assertRaises(OSError): self.verify()

    def test_retained_partial_never_skipped(self):
        (self.scene/'.stage_2_panodepth.partial-preserve').mkdir()
        with self.assertRaises(RuntimeError): self.verify()

    def test_symlink_nas_file(self):
        p = self.remote_payload()
        p.rename(p.with_suffix('.original'))
        p.symlink_to(p.with_suffix('.original'))
        with self.assertRaises(RuntimeError): self.verify()

    def test_symlink_mount_ancestor(self):
        alias = self.root/'alias'
        alias.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(RuntimeError): self.verify({self.ns: str(alias/'nas')})

    def test_bad_uri_or_ambiguous_namespace(self):
        for uri in ['ssh://white/root/../escape', 'ssh://white/root/%2e%2e/x',
                    'ssh://user@white/root/x', 'ssh://white/root/x?q=1', 'file:///root/x']:
            with self.subTest(uri=uri):
                with self.assertRaises(RuntimeError): o.mounted(uri, {'ssh://white/root': str(self.nas)})
        with self.assertRaises(RuntimeError):
            o.mounted(self.ns+'/x', {self.ns: str(self.nas), 'ssh://white/mnt': str(self.nas)})

    def test_duplicate_or_escaping_manifest(self):
        for entries in [self.entries+[self.entries[0]],
                        [dict(self.entries[0], destination_relative='../escape')]+self.entries[1:],
                        [dict(self.entries[0], source='/other/scene/file')]+self.entries[1:]]:
            acceptance = dict(self.acceptance, manifest_sha256=o.manifest_digest(entries),
                              files=len(entries), bytes=sum(e['bytes'] for e in entries))
            with self.assertRaises(RuntimeError):
                o.build_record(self.scene, entries, acceptance, self.ns)

    def test_acceptance_not_verified(self):
        for update in [dict(status='partial'), dict(source_verified=False),
                       dict(independent_destination_readback=False), dict(index=14)]:
            with self.assertRaises(RuntimeError):
                o.build_record(self.scene, self.entries, dict(self.acceptance, **update), self.ns)

    def test_after_offloaded_scene_only_next_scene_dispatched(self):
        row = dict(self.row, index=14, scene=str(self.scene.parent/'index_0014'))
        self.plan['scenes'] = [self.row, row]
        with patch.object(r, 'run_stage', return_value=False) as stage:
            self.assertEqual(r.execute(self.plan, 'current'), 0)
        self.assertEqual(stage.call_count, len(r.n.STAGES))
        self.assertTrue(all(call.args[0] == self.scene.parent/'index_0014' for call in stage.call_args_list))
        state = json.loads((self.scene.parent/'state.json').read_text())
        self.assertEqual(state['completed'], [5, 14])

    def test_cli_real_process_exports_verified_mapping(self):
        import subprocess
        import sys
        plan = self.root/'plan.json'; mounts = self.root/'mounts.json'
        c.save(plan, self.plan); c.save(mounts, self.mounts)
        result = subprocess.run([sys.executable, str(Path(o.__file__)), str(plan), '5',
                                 '--mounts', str(mounts)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(json.loads(result.stdout)), len(r.n.STAGES))

    def test_versioned_plan_explicit_predecessor(self):
        self.plan['parent_identity'] = 'older-legacy'
        self.plan['resume_identity'] = 'parent'
        self.assertTrue(self.verify())
        self.plan['resume_identity'] = 'unrelated'
        with self.assertRaises(RuntimeError): self.verify()

    def test_broken_sidecar_symlink_no_stage_replay(self):
        p = self.scene/o.RECORD
        p.unlink(); p.symlink_to(self.root/'missing')
        with patch.object(r, 'run_stage') as launch:
            with self.assertRaises(RuntimeError): r.execute(self.plan, 'current')
            launch.assert_not_called()

    def test_pause_request_no_nas_read_or_launch(self):
        c.save(self.scene.parent/'control/pause-request.json', {})
        with patch.object(o, 'verify_completed') as verify, patch.object(r, 'run_stage') as launch:
            self.assertEqual(r.execute(self.plan, 'current'), 75)
            verify.assert_not_called(); launch.assert_not_called()

    def test_source_changed_no_skip(self):
        self.source.write_bytes(b'changed')
        with patch.object(r, 'run_stage') as launch:
            with self.assertRaises(RuntimeError): r.execute(self.plan, 'current')
            launch.assert_not_called()


if __name__ == '__main__': unittest.main()
