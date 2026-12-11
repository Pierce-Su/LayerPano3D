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
 if stage=='traindata':assert list((root/'traindata').rglob('rgb_0.png'))
 if stage=='gs':
  from plyfile import PlyData
  plys=list((root/'scene').glob('gsplat_layer*.ply'));assert plys
  for p in plys:assert len(PlyData.read(p)['vertex'])>0
 if stage in ('render360','renderzigzag'):
  names=['renders_0deg.mp4','depths_0deg.mp4'] if stage=='render360' else ['renders_zigzag.mp4','depths_zigzag.mp4']
  for n in names:assert (root/'scene'/n).stat().st_size>0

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
   if shutil.disk_usage(scene).free<100*1024**3:raise RuntimeError('100GiB free-space reserve; export assets, never prune automatically')
   attempt=scene/(f'.stage_{i+2}_{stage}.partial-'+uuid.uuid4().hex);attempt.mkdir();payload=attempt/'payload'
   if previous:shutil.copytree(previous,payload)
   else:payload.mkdir()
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
