import io,json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import direct_pull as d
from nas_stream import encode,digest
class DirectTests(unittest.TestCase):
 def test_partition_disjoint_exact(self):
  entries=[dict(bytes=n) for n in [9,7,5,3,1]]
  groups=d.partition(entries,list(range(5)),2)
  self.assertEqual(sorted(i for g in groups for i in g),list(range(5)))
  self.assertFalse(set(groups[0])&set(groups[1]))
 def test_real_two_process_pull_and_resume(self):
  import subprocess,sys,hashlib
  from nas_stream import safe_path
  with tempfile.TemporaryDirectory() as td:
   root=Path(td);src=root/'source';src.mkdir();dst=root/'dest';dst.mkdir();control=root/'control';control.mkdir()
   entries=[]
   for i in range(6):
    p=src/f'f{i}';p.write_bytes(bytes([i])*1000)
    entries.append(dict(source=str(p),bytes=1000,sha256=digest(p),destination_relative=f'scene/f{i}'))
   for r in [src,control]:(r/'manifest.json').write_text(json.dumps(entries))
   (control/'settings.json').write_text('{"connections":2}')
   helper=root/'reader.py'
   helper.write_text('import sys,os\nfrom pathlib import Path\nsys.path.insert(0,'+repr(str(Path(d.__file__).parent))+')\nimport direct_pull\nos.environ["SSH_ORIGINAL_COMMAND"]="layerpano-pull-v1"\ndirect_pull.source(Path(sys.argv[1]))\n')
   calls=[]
   def req(r,mode,ids,err):
    calls.append((mode,ids))
    p=subprocess.Popen([sys.executable,str(helper),str(src)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err)
    p.stdin.write(encode(dict(mode=mode,indices=ids))+b'\n');p.stdin.close();return p
   def safe(p):return safe_path(dst if str(p)=='/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D' else p)
   with patch.object(d,'request',req),patch.object(d,'safe_path',safe),patch.object(d,'ssh_argv',return_value=['fixture-reader']):
    d.pull(control)
    self.assertEqual(json.loads((control/'result.json').read_text())['files'],6)
    self.assertEqual(sum(mode=='pull' for mode,ids in calls),2)
    for e in entries:self.assertEqual(digest(dst/e['destination_relative']),e['sha256'])
    (control/'exit.json').unlink();calls.clear()
    d.pull(control)
    self.assertEqual([mode for mode,ids in calls],['verify'])
    self.assertEqual(json.loads((control/'result.json').read_text())['missing_transferred_bytes'],0)
 def test_select(self):
  self.assertEqual(d.select(['a','b'],[1]),['b'])
  for ids in [[-1],[2],[0,0],[True],['0'],[],None]:
   with self.assertRaises(ValueError):d.select(['a','b'],ids)
 def test_ssh_no_forward_or_tofu(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td);(p/'endpoint.json').write_text(json.dumps(dict(instance_id=65255216,alias='vast-instance-65255216',host='1.1.1.1',port='1234',user='root')))
   a=d.ssh_argv(p)
   for opt in ['IdentityAgent=none','ForwardAgent=no','StrictHostKeyChecking=yes','ClearAllForwardings=yes','ProxyCommand=none']:self.assertIn(opt,a)
   self.assertEqual(a[-1],'layerpano-pull-v1')
 def test_source_rejects_shell(self):
  with patch.dict(os.environ,{'SSH_ORIGINAL_COMMAND':'cat /etc/passwd'}):
   with self.assertRaises(AssertionError):d.source(Path('/no-such'))
 def test_source_allowlist_and_stat(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td);f=p/'data';f.write_bytes(b'abc')
   e=dict(source=str(f),bytes=3,sha256=digest(f),destination_relative='scene/file')
   (p/'manifest.json').write_text(json.dumps([e]))
   fake_in=type('I',(),{'buffer':io.BytesIO(encode(dict(mode='pull',indices=[0]))+b'\n')})()
   out=io.BytesIO();fake_out=type('O',(),{'buffer':out})()
   with patch.dict(os.environ,{'SSH_ORIGINAL_COMMAND':'layerpano-pull-v1'}),patch.object(d.sys,'stdin',fake_in),patch.object(d.sys,'stdout',fake_out):d.source(p)
   self.assertTrue(out.getvalue().endswith(b'abc'))
 def test_source_rejects_extra_fields(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td);(p/'manifest.json').write_text('[{}]')
   fake=type('I',(),{'buffer':io.BytesIO(b'{"mode":"pull","indices":[0],"path":"/etc/passwd"}\n')})()
   with patch.dict(os.environ,{'SSH_ORIGINAL_COMMAND':'layerpano-pull-v1'}),patch.object(d.sys,'stdin',fake):
    with self.assertRaises(AssertionError):d.source(p)
if __name__=='__main__':unittest.main()
