"""Finish control metadata transfer over approved same-pin SCP, not argv chunks."""
import json,os,subprocess,sys
from pathlib import Path
from types import SimpleNamespace
from remote import py
from deploy_direct import pack
ROOT=Path(__file__).resolve().parent;D=ROOT/'recovery0568-deployment-v1';d=json.loads((D/'deployment.json').read_text())
sys.path.insert(0,'/home/pierce/vast-ssh-workflow');import vast_ssh as v
cfg=v.configuration('/home/pierce/.config/vast-ssh/config.json');v.credentials(cfg)
row=next(r for r in v.query(cfg) if r['id']==65255216 and r['actual_status']=='running');host,port=v.endpoint(row)
argv=v.ssh_argv(cfg,row,SimpleNamespace(interactive=False,command=[]),host,port)
opts=argv[1:argv.index('-p')];opts.remove('-T')
names=['archive.json','plan.json','backup-config.json','source-shim.py','deployment.json']
py(pack(f'''from pathlib import Path
import subprocess,json
base=Path({d['base']!r});assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=base/'runtime',text=True).strip()=={d['commit']!r}
assert not any((base/n).exists() for n in {names!r})
(base/'incoming-control-v1').mkdir()
print('SCP_READY')
'''))
env=dict(os.environ,SSH_ASKPASS_REQUIRE='never')
for k in ('DISPLAY','WAYLAND_DISPLAY','SSH_ASKPASS'):env.pop(k,None)
subprocess.run(['/usr/bin/scp',*opts,'-P',port,*[str(D/n) for n in names],cfg['user']+'@'+host+':'+d['base']+'/incoming-control-v1/'],env=env,stdin=subprocess.DEVNULL,timeout=180,check=True)
code=f'''from pathlib import Path
import json,hashlib,os,sys
base=Path({d['base']!r});expected={d['file_hashes']!r}
for name in {names!r}:
 p=base/name;incoming=base/'incoming-control-v1'/name
 if name in expected:assert hashlib.sha256(incoming.read_bytes()).hexdigest()==expected[name]
 with p.open('xb') as stream:stream.write(incoming.read_bytes());stream.flush();os.fsync(stream.fileno())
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
