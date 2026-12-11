"""CPU-only malformed-output and disk admission fixtures; never load scene models."""
import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import numpy as np
from PIL import Image
from plyfile import PlyData,PlyElement
import imageio.v2 as imageio
import native_pilot as m

class SafetyTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(prefix='pilot-safety-',dir='/workspace/layerpano3d-a6000');self.root=Path(self.temp.name)
 def tearDown(self):self.temp.cleanup()
 def cloud(self,path,gs=False,count=4,bad=None):
  fields=(['x','y','z','nx','ny','nz']+[f'f_dc_{i}' for i in range(3)]+[f'f_rest_{i}' for i in range(45)]+['opacity']+[f'scale_{i}' for i in range(3)]+[f'rot_{i}' for i in range(4)]) if gs else ['x','y','z','red','green','blue']
  v=np.ones(count,dtype=[(k,'f4') for k in fields])
  if bad:v[bad]=np.nan
  path.parent.mkdir(parents=True,exist_ok=True);PlyData([PlyElement.describe(v,'vertex')]).write(str(path))
 def training(self):
  (self.root/'layering/layer0').mkdir(parents=True)
  for i in range(2):
   layer=self.root/f'traindata/layer{i}';frames=layer/'frames';frames.mkdir(parents=True)
   for j in range(24):
    Image.new('RGB',(16,16)).save(frames/f'rgb_{j}.png');np.save(frames/f'transform_matrix_{j}.npy',np.eye(4))
   for kind in ('rgb','mask'):self.cloud(layer/f'pcd_{kind}_layer{i}.ply')
 def check_training(self):
  # Reduced CPU fixture only. Production constants remain1024px and8388608 points.
  with patch.object(m,'TRAIN_FRAME_SIZE',16),patch.object(m,'TRAIN_CLOUD_VERTICES',4):m.validate('traindata',self.root)
 def test_training_complete_24_views_each_including_input(self):
  self.training();self.check_training();self.assertEqual(m.TRAIN_FRAME_SIZE,1024);self.assertEqual(m.TRAIN_CLOUD_VERTICES,4096*2048)
 def test_reviewer_single_invalid_png(self):
  p=self.root/'traindata/layer0/frames';p.mkdir(parents=True);(p/'rgb_0.png').write_bytes(b'not even a PNG')
  with self.assertRaises(Exception):m.validate('traindata',self.root)
 def test_missing_training_layer(self):
  self.training();(self.root/'layering/layer1').mkdir()
  with self.assertRaises(RuntimeError):self.check_training()
 def test_missing_frame(self):
  self.training();(self.root/'traindata/layer1/frames/rgb_23.png').unlink()
  with self.assertRaises(RuntimeError):self.check_training()
 def test_invalid_png(self):
  self.training();(self.root/'traindata/layer0/frames/rgb_0.png').write_bytes(b'not PNG')
  with self.assertRaises(Exception):self.check_training()
 def test_wrong_frame_dimensions(self):
  self.training();Image.new('RGB',(8,8)).save(self.root/'traindata/layer0/frames/rgb_0.png')
  with self.assertRaises(RuntimeError):self.check_training()
 def test_missing_pose(self):
  self.training();(self.root/'traindata/layer0/frames/transform_matrix_23.npy').unlink()
  with self.assertRaises(RuntimeError):self.check_training()
 def test_bad_pose_shape_nonfinite_rotation(self):
  self.training();p=self.root/'traindata/layer0/frames/transform_matrix_0.npy'
  for pose in [np.eye(3),np.full((4,4),np.nan),np.ones((4,4))]:
   with self.subTest(shape=pose.shape):
    np.save(p,pose)
    with self.assertRaises(RuntimeError):self.check_training()
 def test_missing_cloud(self):
  self.training();(self.root/'traindata/layer1/pcd_mask_layer1.ply').unlink()
  with self.assertRaises(Exception):self.check_training()
 def test_partial_nonfinite_cloud(self):
  self.training();p=self.root/'traindata/layer0/pcd_rgb_layer0.ply'
  for count,bad in [(1,None),(4,'x')]:
   self.cloud(p,count=count,bad=bad)
   with self.assertRaises(RuntimeError):self.check_training()
 def gs(self):
  (self.root/'layering/layer0').mkdir(parents=True)
  for i in range(2):self.cloud(self.root/f'scene/gsplat_layer{i}.ply',gs=True)
 def test_gs_complete_schema(self):self.gs();m.validate('gs',self.root)
 def test_gs_missing_layer(self):
  self.gs();(self.root/'scene/gsplat_layer1.ply').unlink()
  with self.assertRaises(RuntimeError):m.validate('gs',self.root)
 def test_gs_wrong_schema_nonfinite_empty(self):
  self.gs();p=self.root/'scene/gsplat_layer0.ply'
  for gs,count,bad in [(False,4,None),(True,4,'opacity'),(True,0,None)]:
   self.cloud(p,gs=gs,count=count,bad=bad)
   with self.assertRaises(RuntimeError):m.validate('gs',self.root)
 def test_video_real_decode_and_partial_rejected(self):
  p=self.root/'fixture.mp4';imageio.mimwrite(str(p),[np.zeros((16,16,3),dtype=np.uint8)]*3,fps=20)
  m.video_check(p,3,16)
  for count,size in [(4,16),(2,16),(3,32)]:
   with self.assertRaises(RuntimeError):m.video_check(p,count,size)
  p.write_bytes(b'not a movie')
  with self.assertRaises(Exception):m.video_check(p,3,16)
 def test_native_render_contract(self):
  with patch.object(m,'video_check') as check:
   m.validate('render360',self.root);self.assertEqual([c.args[1:] for c in check.call_args_list],[(160,2048)]*2)
   check.reset_mock();m.validate('renderzigzag',self.root);self.assertEqual([c.args[1:] for c in check.call_args_list],[(sum([40,30,30,30,40,30])*3,1024)]*2)
 def test_payload_size_and_symlinks(self):
  p=self.root/'payload';p.mkdir();(p/'x').write_bytes(b'abc');self.assertGreaterEqual(m.payload_bytes(p),3)
  (p/'link').symlink_to(p/'x')
  with self.assertRaises(RuntimeError):m.payload_bytes(p)
 def run_low_space(self,free,copybytes=0,previous=False):
  scene=self.root/'scene';digest='f'*64
  if previous:
   payload=scene/'stage_2_panodepth/payload';payload.mkdir(parents=True);(payload/'x').write_bytes(b'fixture')
   (payload.parent/'receipt.json').write_text(json.dumps({'identity':digest,'files':m.inventory(payload)}))
  argv=['pilot','--input-method-root',str(self.root),'--index','0','--execute','--approved-identity',digest,'--through','autolayering' if previous else 'panodepth']
  with patch.object(m,'plan',return_value=({'sample':{'scene_type':'indoor'}},digest,self.root/'source',scene,[])),patch.object(sys,'argv',argv),patch.dict(m.os.environ,HF_HOME='/workspace/layerpano3d-a6000/hf'),patch.object(m.subprocess,'check_output',return_value=''),patch.object(m.shutil,'disk_usage',return_value=SimpleNamespace(free=free)),patch.object(m,'payload_bytes',return_value=copybytes),patch.object(m.shutil,'copytree') as copy,patch.object(m.subprocess,'Popen') as launch:
   with self.assertRaises(RuntimeError):m.main()
   copy.assert_not_called();launch.assert_not_called()
  self.assertFalse(list(scene.glob('*.partial-*')))
 def test_free_just_above_reserve_payload_exceeds_surplus_no_copy_model(self):self.run_low_space(m.RESERVE+1,copybytes=2,previous=True)
 def test_growth_allowance_no_model(self):self.run_low_space(m.RESERVE+m.GIB)
 def test_exact_boundary_budget(self):
  needed=m.RESERVE+m.STAGE_GROWTH['gs']*m.GIB+123
  with patch.object(m.shutil,'disk_usage',return_value=SimpleNamespace(free=needed)):
   m.check_space(self.root,'gs',123)
   with self.assertRaises(RuntimeError):m.check_space(self.root,'gs',124)
 def test_postcopy_recheck_blocks_model(self):
  scene=self.root/'scene';digest='f'*64
  argv=['pilot','--input-method-root',str(self.root),'--index','0','--execute','--approved-identity',digest]
  with patch.object(m,'plan',return_value=({'sample':{'scene_type':'indoor'}},digest,self.root/'source',scene,[])),patch.object(sys,'argv',argv),patch.dict(m.os.environ,HF_HOME='/workspace/layerpano3d-a6000/hf'),patch.object(m.subprocess,'check_output',return_value=''),patch.object(m.shutil,'disk_usage',side_effect=[SimpleNamespace(free=200*m.GIB),SimpleNamespace(free=m.RESERVE+1)]),patch.object(m.subprocess,'Popen') as launch:
   with self.assertRaises(RuntimeError):m.main()
   launch.assert_not_called()
  self.assertEqual(len(list(scene.glob('*.partial-*'))),1)
if __name__=='__main__':unittest.main(verbosity=2)
