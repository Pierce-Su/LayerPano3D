import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('preserve', HERE / 'preserve.py')
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


class PreservationTests(unittest.TestCase):
    def test_size_sha_not_size_alone(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'data'; f.write_bytes(b'correct')
            e = {'bytes': 7, 'sha256': p.digest(f)}
            self.assertTrue(p.matches(f, e))
            f.write_bytes(b'wrong!!')
            self.assertFalse(p.matches(f, e))

    def test_incomplete_prefix_not_full_copy(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'data'; f.write_bytes(b'full-content')
            e = {'bytes': f.stat().st_size, 'sha256': p.digest(f)}
            f.write_bytes(b'full-')
            self.assertFalse(p.matches(f, e))

    def test_symlink_not_counted(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'data'; f.write_bytes(b'data')
            s = Path(d) / 'link'; s.symlink_to(f)
            self.assertFalse(p.matches(s, {'bytes': 4, 'sha256': p.digest(f)}))

    def test_real_remote_stat_program(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'file with space'; f.write_bytes(b'content')
            st = f.stat()
            e = {'source': str(f), 'stat': [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns]}
            code = p.stat_code([e])
            good = subprocess.run([sys.executable, '-c', code], capture_output=True)
            self.assertEqual(good.returncode, 0, good.stderr)
            f.write_bytes(b'changed')
            bad = subprocess.run([sys.executable, '-c', code], capture_output=True)
            self.assertNotEqual(bad.returncode, 0)

    def test_atomic_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'receipt.json'
            p.atomic_json(f, {'status': 'LOCAL_VERIFIED'})
            self.assertEqual(json.loads(f.read_text())['status'], 'LOCAL_VERIFIED')
            self.assertFalse(f.with_name('receipt.json.new').exists())


if __name__ == '__main__':
    unittest.main()
