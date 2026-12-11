"""Two-scene native pilot. Plan-only by default; never generates T2P."""
import argparse,fcntl,hashlib,json,os,shlex,shutil,subprocess,sys,time,uuid
from pathlib import Path
REPO=Path('/workspace/LayerPano3D')
OUTPUT=Path('/workspace/outputs/layerpano3d-vvt-resume-65255216')
STAGES=('panodepth','autolayering','layerdata','sr','traindata','gs','render360','renderzigzag')
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def inventory(root):
 return {str(p.relative_to(root)):sha(p) for p in sorted(root.rglob('*')) if p.is_file()}
def verify(root,expected):
 if inventory(root)!=expected:raise RuntimeError('Completed output changed: '+str(root))
def commands(root,source,scene):
 py=sys.executable;root=str(root)
 return [
 [py,'gen_panodepth.py','--save_dir',root,'--depth_model','DepthAnythingv2','--input_path',str(source)],
 [py,'gen_autolayering.py','--input_dir',root,'--scene_type',scene],
 [py,'gen_layerdata.py','--base_dir',root+'/layering','--lora_path','checkpoints/pano_lora_720*1440_v1.safetensors','--seed','16806','--strength','0.6','--maxsize','2048'],
 [py,'pasd/run_layers_pasd.py','--inputs_dir',root+'/layering','--upscale','2','--mixed_precision','fp16','--num_inference_steps','20','--seed','16806'],
 [py,'gen_traindata.py','--save_dir',root,'--depth_model','DepthAnythingv2','--layerpano_dir',root+'/layering','--sr'],
 [py,'run_layerpano.py','--input_dir',root,'--save_dir',root],
 [py,'-m','rendering.render_video_360','--save_dir',root+'/scene','--elevation','0'],
 [py,'-m','rendering.render_video_zigzag','--save_dir',root+'/scene']]
# Conservative preflight allowances, not measured bounds on full-size output.
GIB=1024**3
RESERVE=100*GIB
STAGE_GROWTH=dict(zip(STAGES,[8,8,16,16,32,32,8,8]))
def payload_bytes(root):
 if root is None:return 0
 total=0
 for p in root.rglob('*'):
  if p.is_symlink():raise RuntimeError('Payload symlinks are not supported')
  if p.is_file():total+=max(p.stat().st_size,p.stat().st_blocks*512)
 return total

def check_space(scene,stage,copy_bytes=0):
 growth=STAGE_GROWTH[stage]*GIB
 free=shutil.disk_usage(scene).free
 if free-copy_bytes-growth<RESERVE:
  raise RuntimeError(f'Insufficient headroom: free={free}, copy={copy_bytes}, growth={growth}, reserve={RESERVE}; preserve/export, never prune')
 return {'free':free,'copy_bytes':copy_bytes,'growth_bytes':growth,'reserve_bytes':RESERVE}

def numbered_layers(base):
 layers=sorted(p.name for p in base.glob('layer*') if p.is_dir())
 expected=[f'layer{i}' for i in range(len(layers))]
 if not layers or set(layers)!=set(expected):raise RuntimeError('Missing/noncontiguous layers: '+str(base))
 return expected

def image_check(path,size):
 from PIL import Image
 with Image.open(path) as im:
  if im.size!=size or im.mode!='RGB':raise RuntimeError('Unexpected image dimensions/mode: '+str(path))
  im.load()

def ply_check(path,fields):
 import numpy as np
 from plyfile import PlyData
 vertex=PlyData.read(path)['vertex'].data
 if not len(vertex) or set(vertex.dtype.names)!=set(fields):raise RuntimeError('Invalid PLY schema/count: '+str(path))
 for field in fields:
  if not np.issubdtype(vertex[field].dtype,np.number) or not np.isfinite(vertex[field]).all():raise RuntimeError('Nonfinite/nonnumeric PLY: '+str(path))
 return vertex

TRAIN_FRAME_SIZE=1024
TRAIN_CLOUD_VERTICES=4096*2048
def validate_traindata(root):
 import numpy as np
 names=numbered_layers(root/'layering')
 expected=[f'layer{i}' for i in range(len(names)+1)] # includes outermost input panorama
 if set(numbered_layers(root/'traindata'))!=set(expected):raise RuntimeError('Training layer coverage mismatch')
 for i,name in enumerate(expected):
  layer=root/'traindata'/name;frames=layer/'frames'
  if {p.name for p in frames.glob('rgb_*.png')}!={f'rgb_{j}.png' for j in range(24)}:raise RuntimeError('Expected 24 training RGB views per layer')
  if {p.name for p in frames.glob('transform_matrix_*.npy')}!={f'transform_matrix_{j}.npy' for j in range(24)}:raise RuntimeError('Expected 24 poses per layer')
  for j in range(24):
   image_check(frames/f'rgb_{j}.png',(TRAIN_FRAME_SIZE,TRAIN_FRAME_SIZE)) # SR2048 high -> perspective1024
   pose=np.load(frames/f'transform_matrix_{j}.npy',allow_pickle=False)
   if pose.shape!=(4,4) or not np.isfinite(pose).all() or not np.allclose(pose[3],[0,0,0,1]):raise RuntimeError('Malformed camera pose')
   r=pose[:3,:3]
   if not np.allclose(r.T@r,np.eye(3),atol=1e-5) or not np.isclose(np.linalg.det(r),1,atol=1e-5):raise RuntimeError('Invalid camera rotation')
  fields=['x','y','z','red','green','blue']
  rgb=ply_check(layer/f'pcd_rgb_layer{i}.ply',fields)
  mask=ply_check(layer/f'pcd_mask_layer{i}.ply',fields)
  if len(rgb)!=TRAIN_CLOUD_VERTICES or len(mask)!=TRAIN_CLOUD_VERTICES:raise RuntimeError('Incomplete RGB/mask panorama clouds')
  for axis in ('x','y','z'):
   if not np.array_equal(rgb[axis],mask[axis]):raise RuntimeError('RGB/mask point coordinates mismatch')
  for vertices in (rgb,mask):
   for c in ('red','green','blue'):
    if (vertices[c]<0).any() or (vertices[c]>255).any():raise RuntimeError('Invalid cloud colors')

def video_check(path,count,size):
 import imageio.v2 as imageio
 # Decode every frame: metadata or nonempty bytes alone do not prove a complete video.
 with imageio.get_reader(str(path),format='ffmpeg') as reader:
  seen=0
  for frame in reader:
   if frame.shape!=(size,size,3):raise RuntimeError('Unexpected video frame dimensions: '+str(path))
   seen+=1
   if seen>count:raise RuntimeError('Too many video frames: '+str(path))
  if seen!=count:raise RuntimeError(f'Incomplete video: {path}: {seen}/{count}')

def validate(stage,root):
 import numpy as np
 from PIL import Image
 if stage=='panodepth':
  d=np.load(root/'layering/depth.npy');assert np.isfinite(d).all() and np.ptp(d)>0
  with Image.open(root/'layering/rgb.png') as im:assert im.size==(2048,1024);im.load()
 layers=sorted(p for p in (root/'layering').glob('layer[0-9]*') if p.is_dir())
 if stage in ('autolayering','layerdata','sr'):assert layers,'Zero layers: review scene instead of silently proceeding'
 if stage=='layerdata':
  for p in layers:
   with Image.open(p/(p.name+'_inpaint.png')) as im:assert im.size==(2048,1024);im.load()
 if stage=='sr':
  for p in [root/'layering/rgb_sr.png']+[p/(p.name+'_inpaint_sr.png') for p in layers]:
   with Image.open(p) as im:assert im.size==(4096,2048);im.load()
 if stage=='traindata':validate_traindata(root)
 if stage=='gs':
  expected=[f'gsplat_layer{i}.ply' for i in range(len(numbered_layers(root/'layering'))+1)]
  if {p.name for p in (root/'scene').glob('gsplat_layer*.ply')}!=set(expected):raise RuntimeError('GS layer coverage mismatch')
  fields=['x','y','z','nx','ny','nz']+[f'f_dc_{i}' for i in range(3)]+[f'f_rest_{i}' for i in range(45)]+['opacity']+[f'scale_{i}' for i in range(3)]+[f'rot_{i}' for i in range(4)]
  for name in expected:
   v=ply_check(root/'scene'/name,fields)
   if not (np.stack([v[f'rot_{i}'] for i in range(4)],axis=1)**2).sum(axis=1).all():raise RuntimeError('Zero Gaussian quaternion')
 if stage in ('render360','renderzigzag'):
  names=['renders_0deg.mp4','depths_0deg.mp4'] if stage=='render360' else ['renders_zigzag.mp4','depths_zigzag.mp4']
  count,size=(160,2048) if stage=='render360' else (600,1024)
  for n in names:video_check(root/'scene'/n,count,size)

def plan(method,index,repo=REPO,output=OUTPUT):
 manifest=json.loads((method/'manifest.json').read_text());samples=manifest['identity']['samples']
 assert manifest['identity']['layout']=='GEN-OUTPUT-001/v1'
 assert len(samples)==70 and len({s['index'] for s in samples})==70
 sample=next(s for s in samples if s['index']==index)
 assert sample['variant']=='photorealistic' and sample['seed']==16806
 metadata=method.parent.parent/'curated_set/metadata.json'
 assert sha(metadata)==manifest['identity']['source_sha256'],'Original metadata changed'
 raw=next(s for s in json.loads(metadata.read_text())['samples'] if s['index']==index)
 assert raw['photorealistic']['prompt']==sample['prompt'] and raw['scene_type']==sample['scene_type']
 assert raw['photorealistic']['original_path']==sample['original_path']
 source=(method/sample['output']).resolve();assert source.is_relative_to(method.resolve())
 assert sha(source)==manifest['completed'][sample['output']],'Stage1 PNG checksum mismatch'
 from PIL import Image
 with Image.open(source) as im:assert im.size==(2048,1024);im.load()
 scene=output/'LayerPano3D'/'photorealistic'/f'index_{index:04d}'
 diff=subprocess.check_output(['git','diff','HEAD','--binary'],cwd=repo)
 identity={'schema':'native-pilot/v1','sample':sample,'source_sha256':sha(source),'manifest_sha256':sha(method/'manifest.json'),'repo_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),'diff_sha256':hashlib.sha256(diff).hexdigest(),'weights_manifest_sha256':sha('/workspace/layerpano3d-a6000/weights-manifest.json'),'runner_sha256':sha(__file__),'sr_seed':16806,'native_stages':list(STAGES)}
 digest=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()
 rows=[{'stage':s,'argv':c} for s,c in zip(STAGES,commands(scene/'STAGE_PAYLOAD',source,sample['scene_type']))]
 return identity,digest,source,scene,rows

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input-method-root',type=Path,required=True);p.add_argument('--index',type=int,choices=[0,501],required=True);p.add_argument('--execute',action='store_true');p.add_argument('--approved-identity');p.add_argument('--through',choices=STAGES,default='panodepth');a=p.parse_args()
 identity,digest,source,scene,rows=plan(a.input_method_root,a.index)
 print(json.dumps({'identity':identity,'approval_identity':digest,'output_scene_root':str(scene),'commands':rows,'execute':a.execute},indent=2),flush=True)
 if not a.execute:return
 if a.approved_identity!=digest:raise RuntimeError('PM-approved identity required; changed source/repo/settings rejected')
 assert os.environ.get('HF_HOME')=='/workspace/layerpano3d-a6000/hf','source env.sh first'
 assert not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip(),'GPU already busy'
 scene.mkdir(parents=True,exist_ok=True)
 with (scene/'.pilot.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  previous=None
  for i,stage in enumerate(STAGES[:STAGES.index(a.through)+1]):
   dest=scene/f'stage_{i+2}_{stage}';receipt=dest/'receipt.json'
   if dest.exists():
    data=json.loads(receipt.read_text());assert data['identity']==digest
    verify(dest/'payload',data['files']);previous=dest/'payload';continue
   budget=check_space(scene,stage,payload_bytes(previous))
   attempt=scene/(f'.stage_{i+2}_{stage}.partial-'+uuid.uuid4().hex);attempt.mkdir();payload=attempt/'payload'
   (attempt/'space-precopy.json').write_text(json.dumps(budget,indent=2))
   if previous:shutil.copytree(previous,payload)
   else:payload.mkdir()
   (attempt/'space-prelaunch.json').write_text(json.dumps(check_space(scene,stage),indent=2))
   cmd=commands(payload,source,identity['sample']['scene_type'])[i];start=time.time()
   with (attempt/'gpu.csv').open('w') as metrics,(attempt/'stdout.log').open('w') as log:
    monitor=subprocess.Popen(['nvidia-smi','--query-gpu=timestamp,memory.used,utilization.gpu','--format=csv','--loop-ms=1000'],stdout=metrics,stderr=subprocess.STDOUT)
    try:
     child_env=dict(os.environ,HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
     timer=str(Path(os.environ['LAYERPANO_NATIVE_PREFIX'])/'bin/time')
     child=subprocess.Popen([timer,'-v','-o',str(attempt/'time.txt')]+cmd,cwd=REPO,env=child_env,stdout=log,stderr=subprocess.STDOUT)
     (attempt/'job.json').write_text(json.dumps({'pid':child.pid,'argv':cmd,'cwd':str(REPO),'started':start},indent=2));code=child.wait()
    finally:monitor.terminate();monitor.wait()
   result={'exit':code,'wall_seconds':time.time()-start};(attempt/'exit.json').write_text(json.dumps(result))
   if code:raise RuntimeError(f'{stage} failed; preserved {attempt}')
   validate(stage,payload)
   (attempt/'receipt.json').write_text(json.dumps({'identity':digest,'stage':stage,'files':inventory(payload),**result},indent=2))
   attempt.rename(dest);previous=dest/'payload'
   # First expensive model operation has an explicit review gate before masking/inpainting.
   if stage=='panodepth' and a.through=='panodepth':print('PANODEPTH_READY_FOR_HUMAN_QA',dest,flush=True)
if __name__=='__main__':main()
