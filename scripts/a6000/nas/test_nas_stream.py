import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from nas_stream import send, receive, encode


class RelayTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.src = self.root/'src'; self.src.write_bytes(b'abc' * 1_000_000)
        self.dest = self.root/'dest'; self.dest.mkdir()
        self.entries = [dict(source=str(self.src),destination_relative='photorealistic/index_0003/stage_1_t2p/rgb.png',bytes=self.src.stat().st_size,sha256=hashlib.sha256(self.src.read_bytes()).hexdigest())]

    def stream(self):
        out=io.BytesIO(); send(self.entries,out); out.seek(0); return out

    def recv(self, stream=None):
        reports=[]
        receive(stream or self.stream(),self.dest,hashlib.sha256(encode(self.entries)).hexdigest(),reports.append)
        return reports[-1]

    def test_full_roundtrip(self):
        r=self.recv(); self.assertEqual(r['files'],1); self.assertEqual(r['written_bytes'],3_000_000)
        self.assertEqual((self.dest/self.entries[0]['destination_relative']).read_bytes(),self.src.read_bytes())

    def test_identical_skip(self):
        self.recv(); r=self.recv(); self.assertEqual(r['skipped_files'],1); self.assertEqual(r['written_bytes'],0)

    def test_collision_preserved(self):
        self.recv(); p=self.dest/self.entries[0]['destination_relative']; p.write_bytes(b'other')
        with self.assertRaises(AssertionError): self.recv()
        self.assertEqual(p.read_bytes(),b'other')

    def test_truncated_preserves_partial_no_canonical(self):
        b=self.stream().getvalue()[:-1]
        with self.assertRaises(AssertionError): self.recv(io.BytesIO(b))
        self.assertFalse((self.dest/self.entries[0]['destination_relative']).exists())
        self.assertEqual(len(list(self.dest.rglob('*.relay-partial-*'))),1)

    def test_corrupt_stream(self):
        b=self.stream().getvalue(); b=b[:-1]+b'x'
        with self.assertRaises(AssertionError): self.recv(io.BytesIO(b))
        self.assertFalse((self.dest/self.entries[0]['destination_relative']).exists())

    def test_symlink_rejected(self):
        (self.dest/'photorealistic').symlink_to(self.root,target_is_directory=True)
        with self.assertRaises(AssertionError): self.recv()

    def test_path_escape_rejected(self):
        self.entries[0]['destination_relative']='../escape'
        with self.assertRaises(AssertionError): self.recv()

    def test_source_mutation_rejected(self):
        self.src.write_bytes(b'wrong')
        with self.assertRaises(AssertionError): self.stream()

    def test_compressed_metadata_sender_with_devnull(self):
        import base64, json, subprocess, sys, zlib
        from nas_stream import __file__ as script
        packed=base64.b64encode(zlib.compress(encode(self.entries))).decode()
        code=Path(script).read_text().split("if __name__ == '__main__':")[0]
        code+='\nimport base64,zlib\nsend(json.loads(zlib.decompress(base64.b64decode('+repr(packed)+'))),sys.stdout.buffer)\n'
        r=subprocess.run([sys.executable,'-c',code],stdin=subprocess.DEVNULL,capture_output=True,check=True)
        report=self.recv(io.BytesIO(r.stdout))
        self.assertEqual(report['files'],1)

    def test_source_wrong_sha_rejected(self):
        self.entries[0]['sha256']='0'*64
        with self.assertRaises(AssertionError): self.stream()

    def test_manifest_not_owner_digest_rejected(self):
        with self.assertRaises(AssertionError): receive(self.stream(),self.dest,'0'*64,lambda e:None)


if __name__=='__main__': unittest.main()
