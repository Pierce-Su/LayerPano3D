"""Offline integration tests: real local rsync, hashes, locks and source-stat programs."""
import contextlib
import fcntl
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('preserve', HERE / 'preserve.py')
assert spec is not None and spec.loader is not None
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.dest = self.root / 'dest'; self.dest.mkdir()
        self.scenes = []
        for i in range(10):
            f = self.root / ('source' + str(i)); f.write_bytes((str(i) * 10000).encode())
            st = f.stat()
            e = {'source': str(f), 'bytes': st.st_size, 'sha256': p.digest(f),
                 'stat': [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns]}
            self.scenes.append({'label': 'scene' + str(i), 'entries': [e], 'gaps': [], 'logical': [], 'symlinks': []})
        self.manifest = self.root / 'manifest.json'
        self.manifest.write_text(json.dumps({'instance': 65255216, 'scenes': self.scenes}))
        self.sha = p.digest(self.manifest)
        self.fake = types.SimpleNamespace(configuration=lambda _: {}, credentials=lambda _: None,
            arguments=lambda _: types.SimpleNamespace(command=[]), choose=lambda *a: {'id': 65255216},
            query=lambda _: [], endpoint=lambda _: ('local', 22), ssh_argv=lambda *a: ['ssh', 'local'])

    def accept(self, i):
        scene = self.scenes[i]; label = scene['label']
        r = {'status': 'LOCAL_VERIFIED', 'manifest_sha256': self.sha}
        q = {'manifest_sha256': self.sha, 'logical': [], 'symlinks': [],
             'files': [dict(scene['entries'][0], local=scene['entries'][0]['source'])]}
        (self.dest / (label + '-receipt.json')).write_text(json.dumps(r))
        (self.dest / (label + '-resolver.json')).write_text(json.dumps(q))

    def stage(self, i, partial=False):
        e = self.scenes[i]['entries'][0]
        stage = self.dest / 'staging' / self.scenes[i]['label']
        q = stage / e['source'].lstrip('/')
        if partial: q = q.parent / '.rsync-partials' / q.name
        q.parent.mkdir(parents=True, exist_ok=True)
        q.write_bytes(Path(e['source']).read_bytes()[:1000] if partial else Path(e['source']).read_bytes())
        return stage, q

    def evidence(self, q, i):
        proof = self.root / 'proof.json'
        proof.write_text(json.dumps({'instance': 65255216, 'manifest_sha256': self.sha,
            'prefix_verified': True, 'returncode': 0, 'partial': str(q),
            'source': self.scenes[i]['entries'][0]['source'], 'bytes': q.stat().st_size,
            'local_sha256': p.digest(q)}))
        return proof

    def invoke(self, proof=None, fault=None):
        real_run, real_popen = subprocess.run, subprocess.Popen
        def run(cmd, **kwargs):
            if cmd[0] == 'ssh':
                if fault == 'poststat' and (self.dest / 'attempts/test/scene0-pretransfer.json').exists():
                    return subprocess.CompletedProcess(cmd, 1, '', 'source changed')
                return real_run([sys.executable, '-'], **kwargs)
            return real_run(cmd, **kwargs)
        def popen(cmd, **kwargs):
            if cmd[0] == '/usr/bin/rsync':
                if fault == 'transfer':
                    return types.SimpleNamespace(pid=99999, wait=lambda **_: 255)
                cmd = list(cmd); k = cmd.index('-e'); del cmd[k:k+2]
                cmd[-2] = '/'
                cmd.insert(1, '--no-whole-file')  # Remote rsync default; exercise delta basis locally.
                proc = real_popen(cmd, **kwargs)
                if fault == 'destination':
                    wait = proc.wait
                    def bad_wait(**kw):
                        result = wait(**kw)
                        e = self.scenes[0]['entries'][0]
                        (self.dest / 'staging/scene0' / e['source'].lstrip('/')).write_bytes(b'bad')
                        return result
                    proc.wait = bad_wait
                return proc
            return real_popen(cmd, **kwargs)
        argv = ['preserve', '--destination', str(self.dest), '--manifest', str(self.manifest),
                '--config', 'offline', '--recovery-attempt', 'test']
        if proof: argv += ['--prefix-evidence', str(proof)]
        with patch.object(sys, 'argv', argv), patch.dict(sys.modules, vast_ssh=self.fake), \
             patch.object(p.os, 'walk', return_value=[]), patch.object(p.subprocess, 'run', side_effect=run), \
             patch.object(p.subprocess, 'Popen', side_effect=popen), contextlib.redirect_stdout(io.StringIO()):
            p.main()

    def test_accepted_skip_staging_reuse_and_real_partial_resume(self):
        self.accept(0)
        old = (self.dest / 'scene0-receipt.json').read_bytes()
        self.stage(1)
        _, partial = self.stage(2, partial=True)
        proof = self.evidence(partial, 2)
        self.invoke(proof)
        self.assertEqual((self.dest / 'scene0-receipt.json').read_bytes(), old)
        self.assertFalse((self.dest / 'attempts/test/scene0-rsync.log').exists())
        self.assertFalse((self.dest / 'attempts/test/scene1-rsync.log').exists())
        self.assertEqual(json.loads((self.dest / 'attempts/test/scene1-reuse.json').read_text())['count'], 1)
        self.assertEqual(json.loads((self.dest / 'attempts/test/exit.json').read_text())['exit_code'], 0)
        log = (self.dest / 'attempts/test/scene2-rsync.log').read_text()
        self.assertNotIn('Matched data: 0 bytes', log)
        self.assertIn('Matched data:', log)
        for scene in self.scenes: p.verify_receipt(self.dest, scene, self.sha)

    def test_bad_prefix_refused_bytes_preserved_no_receipt(self):
        stage, q = self.stage(0, partial=True); proof = self.evidence(q, 0)
        q.write_bytes(b'x' * 1000); before = q.read_bytes()
        with self.assertRaises(AssertionError): self.invoke(proof)
        self.assertEqual(q.read_bytes(), before)
        self.assertFalse((self.dest / 'scene0-receipt.json').exists())

    def test_concurrent_owner_refused_before_attempt_writes(self):
        with (self.dest / 'transfer.lock').open('a+') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(BlockingIOError): self.invoke()
        self.assertFalse((self.dest / 'attempts').exists())

    def test_transfer_fault_no_receipt_historical_evidence_unchanged(self):
        (self.dest / 'exit.json').write_text('old failure')
        with self.assertRaisesRegex(RuntimeError, 'rsync exit 255'): self.invoke(fault='transfer')
        self.assertFalse((self.dest / 'scene0-receipt.json').exists())
        self.assertEqual((self.dest / 'exit.json').read_text(), 'old failure')
        self.assertEqual(json.loads((self.dest / 'attempts/test/exit.json').read_text())['exit_code'], 1)

    def test_source_poststat_failure_no_receipt(self):
        with self.assertRaisesRegex(RuntimeError, 'Source stability'): self.invoke(fault='poststat')
        self.assertFalse((self.dest / 'scene0-receipt.json').exists())

    def test_destination_hash_failure_no_receipt(self):
        with self.assertRaisesRegex(RuntimeError, 'Destination mismatch'): self.invoke(fault='destination')
        self.assertFalse((self.dest / 'scene0-receipt.json').exists())

    def test_accepted_corruption_refuses_skip(self):
        self.accept(0)
        Path(self.scenes[0]['entries'][0]['source']).write_bytes(b'wrong')
        with self.assertRaises(AssertionError): self.invoke()
        self.assertFalse((self.dest / 'attempts/test/scene1-rsync.log').exists())


if __name__ == '__main__': unittest.main()
