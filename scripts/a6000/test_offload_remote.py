import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch
import compact_storage as c
import native_compact as r
import offload_storage as o
import offload_remote as remote
import test_offload_storage as fixtures


class RemoteTests(fixtures.OffloadFixture):
    def setUp(self):
        super().setUp()
        self.config_path = self.root/'server.json'
        self.server = dict(control_root=str(self.root), data_root=str(self.nas), manifests={
            self.record['manifest_sha256']: dict(manifest='remote-manifest.json', acceptance='remote-acceptance.json')})
        c.save(self.root/'remote-manifest.json', self.entries)
        c.save(self.root/'remote-acceptance.json', self.acceptance)
        c.save(self.config_path, self.server)
        self.config = dict(transport='local-test', server_config=str(self.config_path),
                           namespace=self.ns, timeout_seconds=10)
        self.plan.pop('offload_mounts')
        self.plan['offload_remote'] = self.config

    def verify(self, mounts=None):
        return o.verify_completed(self.scene, self.row, self.plan, 'current', r.n.STAGES,
                                  {} if mounts is None else mounts, self.config)

    def test_real_process_export_uri_only_and_no_local_bytes(self):
        result = self.verify()
        self.assertEqual(len(result), len(r.n.STAGES))
        for info in result.values():
            self.assertNotIn('path', info)
            with self.assertRaisesRegex(RuntimeError, 'unsupported'): o.require_local(info)
        self.assertEqual(self.controls, {p: c.sha(p) for p in self.controls})

    def test_real_cli_remote_export(self):
        plan = self.root/'plan.json'; config = self.root/'client.json'
        c.save(plan, self.plan); c.save(config, self.config)
        result = subprocess.run([sys.executable, o.__file__, str(plan), '5', '--remote', str(config)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(all('path' not in v for v in json.loads(result.stdout).values()))

    def test_remote_resume_no_stage_or_model_replay(self):
        with patch.object(r, 'run_stage', side_effect=AssertionError('replay')):
            self.assertEqual(r.execute(self.plan, 'current'), 0)
        self.assertEqual(json.loads((self.scene.parent/'state.json').read_text())['completed'], [5])

    def test_remote_next_scene_only(self):
        self.plan['scenes'].append(dict(self.row, index=14, scene=str(self.scene.parent/'index_0014')))
        with patch.object(r, 'run_stage', return_value=False) as stage:
            self.assertEqual(r.execute(self.plan, 'current'), 0)
        self.assertEqual(stage.call_count, len(r.n.STAGES))
        self.assertTrue(all(call.args[0].name == 'index_0014' for call in stage.call_args_list))

    def fail_no_replay(self):
        with patch.object(r, 'run_stage') as stage:
            with self.assertRaises(RuntimeError): r.execute(self.plan, 'current')
            stage.assert_not_called()
        state = json.loads((self.scene.parent/'state.json').read_text())
        self.assertEqual(state['status'], 'failed')
        self.assertEqual(state['completed'], [])

    def test_corrupt_real_remote_file(self):
        self.remote_payload().write_bytes(b'corrupt')
        self.fail_no_replay()

    def test_missing_real_remote_file(self):
        self.remote_payload().unlink()
        self.fail_no_replay()

    def test_symlink_real_remote_file(self):
        p = self.remote_payload(); p.rename(p.with_suffix('.original')); p.symlink_to(p.with_suffix('.original'))
        self.fail_no_replay()

    def test_bad_remote_acceptance(self):
        for change in [dict(status='partial'), dict(index=14), dict(source_verified=False), dict(manifest_sha256='0'*64)]:
            with self.subTest(change=change):
                c.save(self.root/'remote-acceptance.json', dict(self.acceptance, **change))
                self.fail_no_replay()

    def test_changed_remote_manifest(self):
        c.save(self.root/'remote-manifest.json', self.entries[:-1])
        self.fail_no_replay()

    def test_unreachable_remote_config(self):
        self.config['server_config'] = str(self.root/'absent')
        self.fail_no_replay()

    def test_unpinned_or_partial_no_remote_call(self):
        for change in ('pin', 'partial'):
            with self.subTest(change=change), patch.object(remote, 'verify') as verify:
                if change == 'pin': self.plan['offload_manifests'] = {}
                else:
                    self.plan['offload_manifests'] = {'5': self.record['manifest_sha256']}
                    (self.scene/'.stage_2_panodepth.partial-hold').mkdir()
                self.fail_no_replay(); verify.assert_not_called()

    def test_actual_subprocess_timeout_nonzero_bad_json_and_forgery(self):
        script = self.root/'fault.py'
        for text in ['import time; time.sleep(10)', 'raise SystemExit(7)',
                     'print("not json")', 'print("{}")']:
            with self.subTest(text=text):
                script.write_text(text)
                self.config['timeout_seconds'] = 0.1 if 'sleep' in text else 10
                with patch.object(remote, 'command', return_value=[sys.executable, str(script)]):
                    self.fail_no_replay()

    def test_remote_read_protocol_rejects_outside_allowlist(self):
        req = dict(protocol=remote.PROTOCOL, manifest_sha256=self.record['manifest_sha256'], paths=['../secret'])
        with self.assertRaises(KeyError): remote.serve(req, self.server)

    def test_strict_ssh_no_remote_command_or_implicit_auth(self):
        key = self.root/'key'; trust = self.root/'known_hosts'
        key.touch(); trust.touch()
        conf = dict(transport='ssh', host='140.113.214.34', user='layerpano-reader', port=22,
                    identity_file=str(key), known_hosts=str(trust))
        argv = remote.command(conf)
        self.assertEqual(argv[-1], 'layerpano-reader@140.113.214.34')
        self.assertIn('StrictHostKeyChecking=yes', argv)
        self.assertIn('IdentityAgent=none', argv)
        self.assertIn('GlobalKnownHostsFile=/dev/null', argv)
        self.assertIn('UpdateHostKeys=no', argv)
        self.assertIn('ForwardAgent=no', argv)
        self.assertEqual(argv[1:3], ['-F', '/dev/null'])
        for change in [dict(host='host; rm'), dict(user='-oProxyCommand=x'), dict(identity_file='relative'), dict(port=0)]:
            with self.subTest(change=change):
                with self.assertRaises(RuntimeError): remote.command(dict(conf, **change))

    def test_ambiguous_transport_rejected(self):
        with self.assertRaises(RuntimeError):
            o.verify_completed(self.scene, self.row, self.plan, 'current', r.n.STAGES, self.mounts, self.config)
        self.config['namespace'] = 'ssh://other/root'
        with self.assertRaises(RuntimeError): self.verify()


if __name__ == '__main__': unittest.main()
