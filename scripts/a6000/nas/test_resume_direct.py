import hashlib,json,tempfile,unittest,fcntl
from pathlib import Path
from resume_direct import resume

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.exit={'exit':1,'error':'incoming truncated','utc':'fixture'}
        (self.root/'manifest.json').write_text('[]')
        (self.root/'exit.json').write_text(json.dumps(self.exit))
        (self.root/'owner.json').write_text(json.dumps({'pid':123}))
        (self.root/'progress.jsonl').write_text('old progress\n')
        self.sha=hashlib.sha256(b'[]').hexdigest()
        self.proc=self.root/'fake-proc'
    def call(self):
        return resume(self.root,self.exit,self.sha,launch=False,proc_root=self.proc)
    def test_archive_preserves_assets_and_evidence(self):
        p=self.root/'payload.partial';p.write_bytes(b'research bytes')
        result=self.call()
        self.assertEqual(p.read_bytes(),b'research bytes')
        self.assertEqual(json.loads((Path(result['archive'])/'exit.json').read_text()),self.exit)
        self.assertFalse((self.root/'exit.json').exists())
        with self.assertRaises(AssertionError): self.call()
    def test_live_pid_refused(self):
        p=self.proc/'123';p.mkdir(parents=True);(p/'cmdline').write_bytes(b'live\0')
        with self.assertRaises(AssertionError):self.call()
        self.assertTrue((self.root/'exit.json').exists())
    def test_lock_refused(self):
        with (self.root/'writer.lock').open('a') as f:
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            with self.assertRaises(BlockingIOError):self.call()
    def test_manifest_changed_refused(self):
        (self.root/'manifest.json').write_text('[1]')
        with self.assertRaises(AssertionError):self.call()
        self.assertTrue((self.root/'exit.json').exists())
    def test_unexpected_exit_refused(self):
        (self.root/'exit.json').write_text('{"exit":0}')
        with self.assertRaises(AssertionError):self.call()

if __name__=='__main__':unittest.main()
