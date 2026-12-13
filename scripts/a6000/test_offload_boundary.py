import copy
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
import unittest
from unittest.mock import patch
import offload_boundary as boundary
import offload_remote as remote
import offload_storage as storage
import native_compact as runner
from test_offload_storage import OffloadFixture


class BoundaryTests(OffloadFixture):
    def setUp(self):
        super().setUp()
        self.server = dict(control_root=str(self.root/'server'), data_root=str(self.nas),
                           manifests={self.record['manifest_sha256']: dict(manifest='manifest.json', acceptance='acceptance.json')})
        Path(self.server['control_root']).mkdir()
        runner.b.save(Path(self.server['control_root'])/'manifest.json', self.entries)
        runner.b.save(Path(self.server['control_root'])/'acceptance.json', self.acceptance)
        self.server_path = self.root/'server.json'
        runner.b.save(self.server_path, self.server)
        self.plan.pop('offload_mounts')
        self.config = dict(transport='boundary-snapshot', snapshot=str(self.root/'snapshot.json'),
                           namespace=self.ns, nonce=secrets.token_hex(32), launch_id=secrets.token_hex(32))
        self.plan.update(offload_remote=self.config, resume_identity='parent')
        self.refresh()
        child = subprocess.Popen([sys.executable, '-V'], stdout=subprocess.DEVNULL)
        child.wait()
        self.dead_pid = child.pid
        self.paused = dict(identity='parent', pid=self.dead_pid, status='paused', safe_boundary=True)
        runner.b.save(self.scene.parent/'state.json', self.paused)
        runner.b.save(self.scene.parent/'compact-driver-exit.json', dict(identity='parent', pid=self.dead_pid, exit=75))

    def refresh(self):
        self.identity = runner.b.digest(self.plan)
        now = time.time()
        self.request = dict(protocol=boundary.PROTOCOL, nonce=self.config['nonce'], launch_id=self.config['launch_id'],
                            plan_identity=self.identity, issued=now-1, expires=now+600,
                            manifests=list(self.plan['offload_manifests'].values()))
        self.snapshot = boundary.attest(self.request, self.server)
        runner.b.save(Path(self.config['snapshot']), self.snapshot)

    def client(self):
        return dict(self.config, plan_identity=self.identity, manifest_pins=self.request['manifests'])

    def test_actual_subprocess_all_entries(self):
        argv = [sys.executable, boundary.__file__, str(self.server_path)]
        result = boundary.collect(argv, self.request)
        self.assertEqual(len(result['responses'][self.record['manifest_sha256']]['entries']), len(self.entries))
        self.assertEqual(result['request'], self.request)

    def test_resume_no_replay_and_uri_export_not_local_path(self):
        with patch.object(runner, 'run_stage', side_effect=AssertionError('no model replay')):
            self.assertEqual(runner.execute(self.plan, self.identity), 0)
        self.assertEqual(json.loads((self.scene.parent/'state.json').read_text())['completed'], [5])
        export = storage.verify_completed(self.scene, self.row, self.plan, self.identity, runner.n.STAGES, {}, self.client())
        for info in export.values():
            with self.assertRaises(RuntimeError): storage.require_local(info)
        self.assertEqual(self.controls, {p: runner.c.sha(p) for p in self.controls})

    def test_one_shot_even_if_original_state_restored(self):
        with patch.object(runner, 'run_stage'):
            self.assertEqual(runner.execute(self.plan, self.identity), 0)
        runner.b.save(self.scene.parent/'state.json', self.paused)
        with patch.object(runner, 'run_stage') as model:
            with self.assertRaises(FileExistsError): runner.execute(self.plan, self.identity)
            model.assert_not_called()

    def test_live_writer_rejected_without_state_change(self):
        live = dict(self.paused, pid=os.getpid())
        runner.b.save(self.scene.parent/'state.json', live)
        runner.b.save(self.scene.parent/'compact-driver-exit.json', dict(identity='parent', pid=os.getpid(), exit=75))
        with patch.object(runner, 'run_stage') as model:
            with self.assertRaises(RuntimeError): runner.execute(self.plan, self.identity)
            model.assert_not_called()
        self.assertEqual(json.loads((self.scene.parent/'state.json').read_text()), live)

    def test_no_safe_boundary_rejected(self):
        for changes in [dict(status='running'), dict(safe_boundary=False), dict(identity='wrong')]:
            runner.b.save(self.scene.parent/'state.json', dict(self.paused, **changes))
            with self.assertRaises(RuntimeError): runner.execute(self.plan, self.identity)

    def test_expired_future_and_mismatched_launch(self):
        for updates in [dict(nonce='f'*64), dict(launch_id='e'*64), dict(plan_identity='d'*64),
                        dict(expires=time.time()-1), dict(issued=time.time()+10), dict(manifests=['c'*64])]:
            snapshot = copy.deepcopy(self.snapshot)
            snapshot['request'].update(updates)
            runner.b.save(Path(self.config['snapshot']), snapshot)
            with patch.object(runner, 'run_stage') as model:
                with self.assertRaises((RuntimeError, KeyError)): runner.execute(self.plan, self.identity)
                model.assert_not_called()

    def test_badpin_badacceptance_badbytes_missing_failclosed_real_process(self):
        argv = [sys.executable, boundary.__file__, str(self.server_path)]
        bad = dict(self.request, manifests=['0'*64])
        with self.assertRaises(RuntimeError): boundary.collect(argv, bad)
        acceptance = Path(self.server['control_root'])/'acceptance.json'
        runner.b.save(acceptance, dict(self.acceptance, source_verified=False))
        with self.assertRaises(RuntimeError): boundary.collect(argv, self.request)
        runner.b.save(acceptance, self.acceptance)
        self.remote_payload().write_bytes(b'corrupt')
        with self.assertRaises(RuntimeError): boundary.collect(argv, self.request)
        self.remote_payload().unlink()
        with self.assertRaises(RuntimeError): boundary.collect(argv, self.request)

    def test_unreachable_timeout_nonzero_actual_subprocess(self):
        with self.assertRaises(RuntimeError): boundary.collect(['/nonexistent/reader'], self.request)
        program = self.root/'slow.py'
        program.write_text('import time\ntime.sleep(5)\n')
        with self.assertRaises(RuntimeError): boundary.collect([sys.executable, str(program)], self.request, timeout=.05)
        program.write_text('raise SystemExit(3)\n')
        with self.assertRaises(RuntimeError): boundary.collect([sys.executable, str(program)], self.request)

    def test_snapshot_entry_and_acceptance_tamper_no_model(self):
        for mutation in ('entry', 'acceptance'):
            snapshot = copy.deepcopy(self.snapshot)
            response = snapshot['responses'][self.record['manifest_sha256']]
            if mutation == 'entry': response['entries'][0]['sha256'] = '0'*64
            else: response['acceptance']['source_verified'] = False
            runner.b.save(Path(self.config['snapshot']), snapshot)
            # A consumed launch cannot retry: use a new isolated control directory token.
            for token in (self.scene.parent/'control').glob('boundary-launch-*.json'): token.unlink()
            with patch.object(runner, 'run_stage') as model:
                with self.assertRaises(RuntimeError): runner.execute(self.plan, self.identity)
                model.assert_not_called()

    def test_preflight_all_offloaded_before_any_next_scene_model(self):
        row = dict(self.row, index=14, scene=str(self.scene.parent/'index_0014'))
        self.plan['scenes'] = [row, self.row]
        self.refresh()
        # Tamper a retained control AFTER the successful NAS snapshot.
        (runner.stage_path(self.scene, 0)/'receipt.json').write_text('{}')
        with patch.object(runner, 'run_stage') as model:
            with self.assertRaises(RuntimeError): runner.execute(self.plan, self.identity)
            model.assert_not_called()

    def test_only_next_scene_runs_without_rehash_each_stage(self):
        row = dict(self.row, index=14, scene=str(self.scene.parent/'index_0014'))
        self.plan['scenes'].append(row)
        self.refresh()
        with patch.object(runner, 'run_stage', return_value=False) as model, patch.object(remote, 'verify', wraps=remote.verify) as verify:
            self.assertEqual(runner.execute(self.plan, self.identity), 0)
            self.assertEqual(model.call_count, len(runner.n.STAGES))
            self.assertEqual(verify.call_count, 1)
            self.assertTrue(all(call.args[0] == Path(row['scene']) for call in model.call_args_list))

    def test_duplicate_or_unbound_scene_set_rejected(self):
        self.plan['offload_manifests']['14'] = 'a'*64
        # Do not regenerate a snapshot: immutable-plan mismatch alone must reject.
        with patch.object(runner, 'run_stage') as model:
            with self.assertRaises(RuntimeError): runner.execute(self.plan, runner.b.digest(self.plan))
            model.assert_not_called()

    def test_export_cli_real_process_boundary_semantics(self):
        plan_path = self.root/'plan.json'
        config_path = self.root/'client.json'
        runner.b.save(plan_path, self.plan)
        runner.b.save(config_path, self.config)
        p = subprocess.run([sys.executable, storage.__file__, str(plan_path), '5', '--remote', str(config_path)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        result = json.loads(p.stdout)
        self.assertTrue(result)
        self.assertTrue(all('path' not in e and e['verification_semantics'].startswith('controller-preverified') for e in result.values()))

    def test_main_preserves_predecessor_exit_and_immutable_plan(self):
        self.plan.update(repo_head='fixture-head', code_sha256={})
        self.refresh()
        plan_path = self.scene.parent/'control/versioned-candidate.json'
        runner.b.save(plan_path, self.plan)
        exit_path = self.scene.parent/'compact-driver-exit.json'
        original = exit_path.read_bytes()
        plan_bytes = plan_path.read_bytes()
        with patch.object(sys, 'argv', ['native_compact', str(self.scene.parent), self.identity, str(plan_path)]), patch.object(runner.subprocess, 'check_output', side_effect=lambda argv, **kwargs: 'fixture-head' if argv[1]=='rev-parse' else b''), patch.object(runner, 'run_stage') as model:
            self.assertEqual(runner.main(), 0)
            model.assert_not_called()
        self.assertEqual(exit_path.read_bytes(), original)
        self.assertEqual(plan_path.read_bytes(), plan_bytes)
        new_exit = self.scene.parent/'control'/('boundary-driver-exit-'+self.identity+'.json')
        self.assertEqual(json.loads(new_exit.read_text())['exit'], 0)

    def test_nonzero_exit_or_missing_exit_rejected(self):
        path = self.scene.parent/'compact-driver-exit.json'
        runner.b.save(path, dict(identity='parent', pid=self.dead_pid, exit=1))
        with self.assertRaises(RuntimeError): runner.execute(self.plan, self.identity)
        path.unlink()
        with self.assertRaises(RuntimeError): runner.execute(self.plan, self.identity)

    def test_lock_prevents_concurrent_launch(self):
        import fcntl
        with (self.scene.parent/'.batch.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
            with self.assertRaises(BlockingIOError): runner.execute(self.plan, self.identity)


if __name__ == '__main__': unittest.main()
