"""Read-only recovery source discovery; small JSON only."""
import json
from pathlib import Path
from remote import py
from deploy_direct import pack
ROOT=Path(__file__).resolve().parent
CODE='''from pathlib import Path
import json,hashlib,subprocess,shutil,fcntl
b=Path('/workspace/outputs/layerpano3d-vvt-batch70-65255216')
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
plan=json.loads((b/'control/compact-plan.json').read_text());state=json.loads((b/'state.json').read_text())
from sys import path
path.insert(0,'/workspace/LayerPano3D/scripts/a6000');import native_batch as batch
assert batch.digest(plan)==state['identity']
controls={str(p.relative_to(b)):dict(sha256=h(p),text=p.read_text()) for p in [b/'state.json',b/'compact-driver-exit.json',b/'control/compact-plan.json',b/'plan.json']}
failed=b/'LayerPano3D/photorealistic/index_0568'
failed_files={str(p.relative_to(failed)):h(p) for p in failed.rglob('*') if p.is_file()}
pending=[r for r in plan['scenes'] if r['index'] not in state['completed']+[568]]
rows=[]
for row in pending:
 p=Path(row['scene']);rows.append(dict(index=row['index'],source_sha=h(Path(row['source'])),scene_exists=p.exists(),paths=[str(q.relative_to(p)) for q in p.rglob('*')] if p.exists() else []))
with (b/'.batch.lock').open('r') as f:
 fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);lock=True;fcntl.flock(f,fcntl.LOCK_UN)
repo=Path('/workspace/LayerPano3D')
print('RECOVERY='+json.dumps(dict(controls=controls,failed_files=failed_files,pending=rows,lock_available=lock,old_pid_exists=Path('/proc/32349').exists(),gpu=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True),free_bytes=shutil.disk_usage(b).free,repo_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),repo_status=subprocess.check_output(['git','status','--short'],cwd=repo,text=True),source_module_sha=h(Path('/workspace/outputs/layerpano3d-backup-campaign-t_07c283e2-v1/campaign_backup.py')))))
'''
if __name__=='__main__':
 out=py(pack(CODE));data=json.loads(next(l[9:] for l in out.splitlines() if l.startswith('RECOVERY=')))
 (ROOT/'recovery0568-preflight.json').write_text(json.dumps(data,indent=2))
 print(json.dumps({k:v for k,v in data.items() if k not in ('controls','failed_files')},indent=2))
