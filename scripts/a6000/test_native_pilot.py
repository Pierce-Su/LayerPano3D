import unittest,tempfile,json,subprocess
from pathlib import Path
from unittest.mock import patch
import sys
from PIL import Image
import native_pilot as m
class PilotTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(prefix='pilot-unit-',dir='/workspace/layerpano3d-a6000');self.root=Path(self.temp.name)
  self.repo=self.root/'repo';self.repo.mkdir();subprocess.run(['git','init','-q',str(self.repo)],check=True)
  subprocess.run(['git','-c','user.name=fixture','-c','user.email=fixture@example.invalid','commit','--allow-empty','-qm','fixture'],cwd=self.repo,check=True)
  self.method=self.root/'generation-output-fixture'/'LayerPano3D';self.method.mkdir(parents=True)
  metadata={'samples':[{'index':i,'scene_type':'indoor','photorealistic':{'prompt':'fixture prompt','original_path':f'fixture/{i}.png'}} for i in range(70)]}
  md=self.root/'curated_set/metadata.json';md.parent.mkdir();md.write_text(json.dumps(metadata))
  samples=[{'index':i,'variant':'photorealistic','seed':16806,'scene_type':'indoor','prompt':'fixture prompt','original_path':f'fixture/{i}.png','output':f'photorealistic/index_{i:04d}/stage_1_t2p/rgb.png'} for i in range(70)]
  self.source=self.method/samples[0]['output'];self.source.parent.mkdir(parents=True);Image.new('RGB',(2048,1024)).save(self.source)
  self.manifest={'identity':{'layout':'GEN-OUTPUT-001/v1','samples':samples,'source_sha256':m.sha(md)},'completed':{samples[0]['output']:m.sha(self.source)}}
  self.write_manifest()
 def tearDown(self):self.temp.cleanup()
 def write_manifest(self):(self.method/'manifest.json').write_text(json.dumps(self.manifest))
 def plan(self):return m.plan(self.method,0,repo=self.repo,output=self.root/'output')
 def test_plan_is_readonly(self):
  identity,digest,_,scene,rows=self.plan();self.assertFalse(scene.exists());self.assertEqual(len(rows),8);self.assertEqual(len(digest),64)
 def test_no_frontend_and_sr_retained(self):
  _,_,_,_,rows=self.plan();self.assertFalse(any('gen_refpano' in ' '.join(x['argv']) for x in rows));self.assertIn('--sr',rows[4]['argv']);self.assertIn('2',rows[3]['argv'])
 def test_tampered_image_rejected(self):
  Image.new('RGB',(2048,1024),'red').save(self.source)
  with self.assertRaises(AssertionError):self.plan()
 def test_tampered_caption_rejected(self):
  self.manifest['identity']['samples'][0]['prompt']='changed';self.write_manifest()
  with self.assertRaises(AssertionError):self.plan()
 def test_metadata_changed_rejected(self):
  (self.root/'curated_set/metadata.json').write_text('{}')
  with self.assertRaises(AssertionError):self.plan()
 def test_duplicate_index_rejected(self):
  self.manifest['identity']['samples'][1]['index']=0;self.write_manifest()
  with self.assertRaises(AssertionError):self.plan()
 def test_completed_tampering_rejected(self):
  payload=self.root/'payload';payload.mkdir();(payload/'x').write_text('original');receipt=m.inventory(payload);m.verify(payload,receipt);(payload/'x').write_text('tampered')
  with self.assertRaises(RuntimeError):m.verify(payload,receipt)
 def test_extra_files_rejected(self):
  payload=self.root/'payload';payload.mkdir();receipt=m.inventory(payload);(payload/'x').write_text('unexpected')
  with self.assertRaises(RuntimeError):m.verify(payload,receipt)
 def test_lifecycle_resume_and_immutable_receipt(self):
  scene=self.root/'scene';calls=self.root/'calls.txt';identity={'sample':{'scene_type':'indoor'}};digest='f'*64
  def fake_commands(payload,*unused):
   code='from pathlib import Path; Path('+repr(str(payload/'result.txt'))+').write_text("cpu fake-model fixture"); p=Path('+repr(str(calls))+'); p.open("a").write("called\\n")'
   return [[sys.executable,'-c',code] for _ in m.STAGES]
  argv=['native_pilot','--input-method-root',str(self.method),'--index','0','--execute','--approved-identity',digest,'--through','autolayering']
  with patch.object(m,'plan',return_value=(identity,digest,self.source,scene,[])),patch.object(m,'commands',side_effect=fake_commands),patch.object(m,'validate'),patch.object(m,'REPO',self.repo),patch.object(m.subprocess,'check_output',return_value=''),patch.object(sys,'argv',argv):
   m.main();self.assertEqual(calls.read_text().splitlines(),['called','called'])
   m.main();self.assertEqual(calls.read_text().splitlines(),['called','called'])
   (scene/'stage_2_panodepth/payload/result.txt').write_text('corrupted')
   with self.assertRaises(RuntimeError):m.main()
   self.assertEqual(calls.read_text().splitlines(),['called','called'])
 def test_unapproved_execution_has_no_side_effect(self):
  scene=self.root/'scene';identity={'sample':{'scene_type':'indoor'}}
  with patch.object(m,'plan',return_value=(identity,'correct',self.source,scene,[])),patch.object(sys,'argv',['native_pilot','--input-method-root',str(self.method),'--index','0','--execute']):
   with self.assertRaises(RuntimeError):m.main()
  self.assertFalse(scene.exists())
if __name__=='__main__':unittest.main(verbosity=2)
