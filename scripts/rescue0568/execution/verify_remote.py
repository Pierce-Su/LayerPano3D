from pathlib import Path
import json,hashlib,subprocess,time,os
root=Path('/workspace/outputs/rescue-sand-0568-t_90e5c7bb')
repo=Path('/workspace/rescue-sand-0568-checkout-t_90e5c7bb')
cmd='source /workspace/layerpano3d-a6000/env.sh; /workspace/layerpano3d-a6000/venv/bin/python '+str(root/'verify_numeric.py')
code='''from pathlib import Path
import json,numpy as np,hashlib,inspect,sys,time
from PIL import Image
from transformers import OneFormerImageProcessor
root=Path('/workspace/outputs/rescue-sand-0568-t_90e5c7bb')
pre=json.loads((root/'prepare-start.json').read_text());cache=json.loads((root/'cache.json').read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def inv(r):return {str(p):dict(bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(r.rglob('*')) if p.is_file()}
scene=Path('/workspace/outputs/layerpano3d-vvt-batch70-65255216/LayerPano3D/photorealistic/index_0568')
assert inv(scene)==pre['historical_before']
old=json.loads(Path('/workspace/outputs/layerpano3d-diagnostics-t_07c283e2/observe0568-908e964-v1/started.json').read_text())
assert {Path(k).name:v for k,v in pre['checkpoint'].items()}==old['checkpoint']
seg=np.load(root/'segmentation.npy');raw=np.array(Image.open(root/'rescue/layer0/layer0_mask.png'))>0
smooth=np.array(Image.open(root/'rescue/layer0/layer0_mask_smooth.png'))>0
assert np.array_equal(raw,seg==2)
assert cache['segments']==[dict(id=1,label_id=119,was_fused=False,score=.999167),dict(id=2,label_id=102,was_fused=False,score=.962772),dict(id=3,label_id=113,was_fused=False,score=.94101)]
ids={s['id'] for s in cache['segments']};unassigned=~np.isin(seg,list(ids))
assert not (raw & unassigned).any()
image_records=[]
for p in root.rglob('*'):
 if p.suffix.lower() in ('.png','.jpg') and p.is_file():
  with Image.open(p) as im:im.load();image_records.append(dict(path=str(p.relative_to(root)),size=list(im.size),mode=im.mode,sha256=sha(p),source_symlink=p.is_symlink()))
depth=[]
for p in [root/'rescue/depth.npy',root/'rescue/depth_pred.png',root/'baseline/depth.npy',root/'baseline/depth_pred.png']:
 a=np.load(p) if p.suffix=='.npy' else np.array(Image.open(p))
 assert np.isfinite(a).all();depth.append(dict(path=str(p.relative_to(root)),finite=True,min=float(a.min()),max=float(a.max()),sha256=sha(p),source=str(p.resolve())))
sig=inspect.signature(OneFormerImageProcessor.post_process_panoptic_segmentation)
report=dict(utc=time.time(),historical_0568_unchanged=True,model_all_files_match_prior_diagnostic=True,
 raw_pixels=int(raw.sum()),raw_coverage_percent=float(raw.mean()*100),
 unassigned_pixels=int(unassigned.sum()),unassigned_percent=float(unassigned.mean()*100),
 smooth_pixels=int(smooth.sum()),smooth_coverage_percent=float(smooth.mean()*100),
 smooth_added_pixels=int((smooth&~raw).sum()),smooth_removed_raw_pixels=int((raw&~smooth).sum()),
 smooth_unassigned_pixels=int((smooth&unassigned).sum()),smooth_sky_pixels=int((smooth&(seg==1)).sum()),smooth_water_pixels=int((smooth&(seg==3)).sum()),
 postprocess_signature=str(sig),decoded_images=image_records,depth=depth,
 caveat='Native smoothing can include neighboring unassigned/background pixels; raw layer is EXACT sand mask. No new unassigned class assignment or smoothing change.')
(root/'independent-verification.json').open('x').write(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
'''
(root/'verify_numeric.py').open('x').write(code)
p=subprocess.run(['/bin/bash','-lc',cmd],cwd=repo,capture_output=True,text=True,timeout=60)
(root/'verification.log').open('x').write(p.stdout+'\nSTDERR\n'+p.stderr)
print('NUMERIC_VERIFY_EXIT',p.returncode);print(p.stdout);print(p.stderr);p.check_returncode()
print('PRODUCTION_HEAD',subprocess.check_output(['git','-C','/workspace/LayerPano3D','rev-parse','HEAD'],text=True).strip())
print('CHECKOUT_HEAD',subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip())
print('LAYER_EXIT_READBACK',(root/'layer-exit.json').read_text())
print('GPU',subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,used_memory','--format=csv,noheader'],text=True))
