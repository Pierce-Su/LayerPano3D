from pathlib import Path
import subprocess,json,time,hashlib
root=Path('/workspace/outputs/rescue-sand-0568-t_90e5c7bb');repo=Path('/workspace/rescue-sand-0568-checkout-t_90e5c7bb')
review=dict(reviewer='developer agent visual inspection',review_utc=time.time(),preview_sha256=hashlib.sha256((root/'preflight-rgb-depth-sand.jpg').read_bytes()).hexdigest(),verdict='proceed with bounded mask-only experiment',observations='Red sand mask covers dark foreground beach/shore, plausibly sand terrain; sky and lake interior visually excluded. Grass/cliffs/most rocks omitted; shore rim has gaps. This is not whole-scene segmentation or spherical/3D acceptance.')
with (root/'preflight-visual-review.json').open('x') as f:json.dump(review,f,indent=2)
argv=['/bin/bash','-lc','source /workspace/layerpano3d-a6000/env.sh; export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1; exec /workspace/layerpano3d-a6000/venv/bin/python scripts/rescue0568/experiment.py layer']
with (root/'layer.log').open('x') as log:
 p=subprocess.Popen(argv,cwd=repo,stdout=log,stderr=subprocess.STDOUT)
 job=dict(pid=p.pid,argv=argv,utc=time.time(),commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip())
 with (root/'layer-job.json').open('x') as f:json.dump(job,f,indent=2)
 print('LAYER_START',json.dumps(job),flush=True)
 rc=p.wait(timeout=75)
 with (root/'layer-exit.json').open('x') as f:json.dump(dict(exit=rc,pid=p.pid,utc=time.time()),f)
 print('LAYER_EXIT',rc)
 print((root/'layer.log').read_text()[-6000:])
 if rc==0:print((root/'result.json').read_text())
