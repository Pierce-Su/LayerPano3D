"""One-shot preparation ONLY: immutable control checkout, no generation/key changes."""
import base64,hashlib,json
from pathlib import Path
from remote import py
from deploy_direct import pack
ROOT=Path(__file__).resolve().parent;D=ROOT/'recovery0568-deployment-v1';d=json.loads((D/'deployment.json').read_text())
BUNDLE=base64.b64encode((ROOT/'recovery0568-runtime.bundle').read_bytes()).decode()
code=f'''from pathlib import Path
import json,fcntl,hashlib,subprocess,base64
base=Path({d['base']!r});batch=base.parent.parent
with (batch/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 state=json.loads((batch/'state.json').read_text());assert state['identity']=='b80829800c8b22a58ebd5a8ac3a5361ceb5430bec39837aa33d946705d758f34' and state['status']=='failed'
 assert not Path('/proc/32349').exists()
 assert not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
 assert not base.exists(),'already prepared; inspect, do not replay'
 base.mkdir();bundle=base/'runtime.bundle';bundle.write_bytes(base64.b64decode({BUNDLE!r}));assert hashlib.sha256(bundle.read_bytes()).hexdigest()=={d['bundle_sha']!r}
 repo=Path('/workspace/LayerPano3D')
 subprocess.run(['git','bundle','verify',str(bundle)],cwd=repo,check=True)
 subprocess.run(['git','fetch',str(bundle),'HEAD'],cwd=repo,check=True)
 subprocess.run(['git','worktree','add','--detach',str(base/'runtime'),{d['commit']!r}],cwd=repo,check=True)
 print('INSTALLED='+json.dumps(dict(base=str(base),commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=base/'runtime',text=True).strip())))
'''
py(pack(code))
files={name:(D/name).read_text() for name in ['archive.json','plan.json','backup-config.json','source-shim.py','deployment.json']}
code=f'''from pathlib import Path
import json,hashlib,os,sys
base=Path({d['base']!r})
for name,text in {files!r}.items():
 p=base/name
 with p.open('x') as stream:stream.write(text);stream.flush();os.fsync(stream.fileno())
 p.chmod(0o444)
plan=json.loads((base/'plan.json').read_text())
sys.path.insert(0,str(base/'runtime/scripts/a6000'));import native_batch as b;import fault_continuation as f;import native_pilot as n
assert b.digest(plan)=={d['identity']!r}
a=f.read_archive(plan);f.verify_retained(plan,a)
for rel,h in plan['code_sha256'].items():assert n.sha(base/'runtime'/rel)==h
for rel,h in plan['native_code_sha256'].items():assert n.sha(n.REPO/rel)==h
assert not (base/'launch.json').exists()
print('PREPARED='+json.dumps(dict(identity=b.digest(plan),hashes={{p.name:n.sha(p) for p in base.iterdir() if p.is_file()}},generation_launched=False)))
'''
py(pack(code))
