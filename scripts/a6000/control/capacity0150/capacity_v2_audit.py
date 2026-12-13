"""Read-only capacity boundary capture. Local evidence writes only."""
import contextlib, io, json, hashlib
from pathlib import Path
from remote import py
from direct_inspect import white
from deploy_direct import pack
from deploy_campaign_backup import W
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'capacity-v2'
IDENTITY='0150f4919acbd20d266228584287b33b0ec7d28ce490d6f4dda8b4431c9690c3'
CODE=r'''from pathlib import Path
import json,hashlib,fcntl,subprocess,shutil,time
root=Path('/workspace/outputs/layerpano3d-vvt-batch70-65255216')
identity=%r
state=json.loads((root/'state.json').read_text())
assert state['identity']==identity and state['status']=='paused' and state['reason']=='space' and state['safe_boundary']
ep=root/'control'/('fault-driver-exit-'+identity+'.json')
exit_record=json.loads(ep.read_text());assert exit_record['exit']==75 and exit_record['pid']==state['pid'] and exit_record['identity']==identity
assert not (Path('/proc')/str(state['pid'])).exists()
planp=root/'control/fault0568-v1/plan.json';plan=json.loads(planp.read_text())
assert hashlib.sha256(json.dumps(plan,sort_keys=True).encode()).hexdigest()==identity
paths=[root/'state.json',root/'pause.json',ep,planp,root/'control/fault0568-v1/archive.json',root/'compact-driver-exit.json',root/'control/compact-plan.json']
files={str(p):dict(text=p.read_text(),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size) for p in paths}
rows=[]
for row in plan['scenes']:
 scene=Path(row['scene']);controls={}
 for p in sorted(scene.rglob('*.json')):
  if 'payload' in p.parts:continue
  controls[str(p.relative_to(scene))]=dict(sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size)
 partials=[]
 for p in scene.glob('.stage_*.partial-*'):
  q=p/'prepared.json';d=json.loads(q.read_text()) if q.exists() else {}
  partials.append(dict(path=str(p),identity=d.get('identity'),job=(p/'job.json').exists(),launch_intent=(p/'launch-intent.json').exists()))
 rows.append(dict(index=row['index'],scene=str(scene),complete=(scene/'complete.json').exists(),receipts=[str(p.relative_to(scene)) for p in sorted(scene.glob('stage_*/receipt.json'))],controls=controls,partials=partials))
failed=root/'LayerPano3D/photorealistic/index_0568'
failed_inventory={str(p.relative_to(failed)):dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(failed.rglob('*')) if p.is_file()}
models=[]
for p in Path('/proc').glob('[0-9]*/cmdline'):
 try:
  argv=p.read_bytes().replace(b'\0',b' ').decode()
  if 'python3 -c' not in argv and any(s in argv for s in ['gen_panodepth.py','gen_autolayering.py','gen_layerdata.py','run_layers_pasd.py','gen_traindata.py','run_layerpano.py','rendering.render_video','native_compact.py']):models.append(dict(pid=int(p.parent.name),argv=argv))
 except (OSError,UnicodeError):pass
with (root/'.batch.lock').open('r') as f:
 fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);fcntl.flock(f,fcntl.LOCK_UN)
assert not models,models
free=shutil.disk_usage(root).free
repo=Path('/workspace/LayerPano3D')
print('CAPACITY='+json.dumps(dict(utc=time.time(),state=state,exit=exit_record,plan=plan,files=files,scenes=rows,failed_inventory=failed_inventory,models=models,batch_lock_available=True,free_bytes=free,budget_shortfall=max(0,state['budget']['growth_bytes']+plan['reserve_bytes']-free) if 'growth_bytes' in state['budget'] else None,gpu=subprocess.check_output(['nvidia-smi','--query-gpu=memory.used,utilization.gpu','--format=csv,noheader'],text=True),compute=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,process_name,used_gpu_memory','--format=csv,noheader'],text=True),repo_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),repo_diff=subprocess.check_output(['git','diff','HEAD','--stat'],cwd=repo,text=True),agents={str(p):p.read_text() for p in [repo/'AGENTS.md',Path('/workspace/AGENTS.md')] if p.exists()},mutation=False)))
'''%IDENTITY

def main():
 OUT.mkdir(exist_ok=True)
 with contextlib.redirect_stdout(io.StringIO()): out=py(pack(CODE))
 data=json.loads(next(l.removeprefix('CAPACITY=') for l in out.splitlines() if l.startswith('CAPACITY=')))
 (OUT/'source-boundary.json').write_text(json.dumps(data,indent=2))
 print(json.dumps({k:v for k,v in data.items() if k not in ('files','scenes','failed_inventory','plan')},indent=2))
 wc=f'''from pathlib import Path
import json,time,hashlib
r=Path({W!r});s=json.loads((r/'queue-state.json').read_text());o=json.loads((r/'queue-owner.json').read_text());p=Path('/proc')/str(o['pid'])/'cmdline'
print('CAPACITY='+json.dumps(dict(utc=time.time(),state=s,owner=o,argv=p.read_bytes().replace(b'\\0',b' ').decode() if p.exists() else None,exit=json.loads((r/'queue-exit.json').read_text()) if (r/'queue-exit.json').exists() else None,worker_sha256=hashlib.sha256((r/'campaign_backup.py').read_bytes()).hexdigest(),mutation=False)))
'''
 with contextlib.redirect_stdout(io.StringIO()):out=white(pack(wc))
 data=json.loads(next(l.removeprefix('CAPACITY=') for l in out.splitlines() if l.startswith('CAPACITY=')))
 (OUT/'white-boundary.json').write_text(json.dumps(data,indent=2));print(json.dumps(data,indent=2))
if __name__=='__main__':main()
