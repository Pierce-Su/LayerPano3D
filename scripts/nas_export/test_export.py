import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from receiver import inventory, safe
from build import rescue_rel, safe_rel

class ReceiverTests(unittest.TestCase):
    def test_paths(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'link').symlink_to(root,target_is_directory=True)
            for path in ['../escape','/absolute','link/file']:
                with self.assertRaises((AssertionError,ValueError)):safe(root,path)
            with self.assertRaises(ValueError):safe_rel('../escape')
    def test_rescue_not_native(self):
        self.assertEqual(rescue_rel('/workspace/outputs/r/io-corrected-run/data/scene/gsplat_layer0.ply'),'stage_7_gs/payload/scene/gsplat_layer0.ply')
        self.assertIsNone(rescue_rel('/workspace/outputs/old/native/layer0/layer0_mask_smooth.png'))
    def exchange(self,root,data,partial=b'',existing=None,expect_success=True):
        h=hashlib.sha256(data).hexdigest();prov='_provenance/fixture';dest='photorealistic/index_0000/stage_7_gs/payload/a.ply'
        p=Path(root)/dest;p.parent.mkdir(parents=True,exist_ok=True)
        if existing is not None:p.write_bytes(existing)
        if partial:
            q=Path(root)/prov/'partials'/(h+'.partial');q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(partial)
        plan=dict(files=[dict(destination=dest,bytes=len(data),sha256=h,group='fixture')])
        raw=json.dumps(plan,sort_keys=True,separators=(',',':')).encode();ident=hashlib.sha256(raw).hexdigest()
        args=[sys.executable,str(Path(__file__).with_name('receiver.py')),'receive',root,'--prov',prov,'--expected',ident]
        with subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as proc:
            proc.stdin.write(raw+b'\n');proc.stdin.flush();events=[]
            while True:
                line=proc.stdout.readline()
                if not line:break
                e=json.loads(line);events.append(e)
                if e['event']=='need':
                    prefix=hashlib.sha256(data[:e['offset']]).hexdigest()
                    proc.stdin.write(json.dumps(dict(event='prefix_confirmed',sha256=prefix,offset=e['offset'])).encode()+b'\n'+data[e['offset']:]);proc.stdin.flush()
                if e['event']=='complete':break
            proc.stdin.close();rc=proc.wait(timeout=10)
            if expect_success:
                self.assertEqual(rc,0,proc.stderr.read().decode());self.assertEqual(p.read_bytes(),data)
                self.assertTrue(any(x['event']=='complete' for x in events))
            else:self.assertNotEqual(rc,0)
        return events,p
    def test_transfer(self):
        with tempfile.TemporaryDirectory() as d:self.exchange(d,b'abc'*1000)
    def test_verified_skip_no_payload_sent(self):
        with tempfile.TemporaryDirectory() as d:
            events,_=self.exchange(d,b'abc',existing=b'abc');self.assertIn('skip',[e['event'] for e in events]);self.assertNotIn('need',[e['event'] for e in events])
    def test_verified_resume(self):
        with tempfile.TemporaryDirectory() as d:
            events,_=self.exchange(d,b'abcdef',partial=b'abc');self.assertEqual(next(e for e in events if e['event']=='need')['offset'],3)
    def test_bad_prefix_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            _,p=self.exchange(d,b'abcdef',partial=b'xyz',expect_success=False);self.assertFalse(p.exists())
    def test_conflict_never_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            _,p=self.exchange(d,b'abcdef',existing=b'original',expect_success=False);self.assertEqual(p.read_bytes(),b'original')
    def test_inventory_size_and_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x';p.write_bytes(b'old')
            rows=inventory(d,[dict(destination='x',bytes=3,sha256=hashlib.sha256(b'new').hexdigest())]);self.assertFalse(rows[0]['matches'])
if __name__=='__main__':unittest.main()
