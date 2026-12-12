"""One-shot inspected recovery for 2026-12-12T14:20:36Z failure only."""
import hashlib,json,sys
from pathlib import Path
from direct_inspect import white
from deploy_direct import W,S,pack
from remote import py
ROOT=Path(__file__).resolve().parent
scope=json.loads((ROOT/'direct-scope.json').read_text())
# Fresh exact-instance discovery; metadata only, never output raw account rows.
sys.path.insert(0,'/home/pierce/vast-ssh-workflow')
import vast_ssh
cfg=vast_ssh.configuration('/home/pierce/.config/vast-ssh/config.json')
rows=vast_ssh.query(cfg)
row=next(r for r in rows if r['id']==65255216 and r['actual_status']=='running')
host,port=vast_ssh.endpoint(row)
endpoint=dict(instance_id=65255216,host=host,port=port,user=cfg['user'],alias='vast-instance-65255216')
assert endpoint==json.loads((ROOT/'direct-endpoint.json').read_text()), 'endpoint changed: inspect before resuming'
hashes={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in ['direct_pull.py','nas_stream.py']}
code=f'''import hashlib,json,sys
from pathlib import Path
r=Path({S!r});sys.path.insert(0,str(r))
from nas_stream import digest,safe_path,encode
for n,h in {hashes!r}.items():assert hashlib.sha256((r/n).read_bytes()).hexdigest()==h
entries=json.loads((r/'manifest.json').read_text())
assert hashlib.sha256(encode(entries)).hexdigest()=={scope['manifest_sha256']!r}
assert Path('/root/.ssh/authorized_keys').read_text().splitlines().count({scope['authorized_line']!r})==1
for e in entries:
 p=safe_path(e['source']);assert p.stat().st_size==e['bytes'] and digest(p)==e['sha256']
print(json.dumps(dict(source_all_stable_sha256=True,files=len(entries),bytes=sum(e['bytes'] for e in entries),endpoint={endpoint!r},authorized_exact_task_line_present=True)))
'''
out=py(pack(code));(ROOT/'recovery-source-preflight.log').write_text(out)
helper=(ROOT/'resume_direct.py').read_text()
code=f'''import hashlib,json,sys,subprocess
from pathlib import Path
r=Path({W!r});sys.path.insert(0,str(r))
for n,h in {hashes!r}.items():assert hashlib.sha256((r/n).read_bytes()).hexdigest()==h
assert json.loads((r/'endpoint.json').read_text())=={endpoint!r}
from direct_pull import request
entries=json.loads((r/'manifest.json').read_text());i=min(range(len(entries)),key=lambda i:entries[i]['bytes'])
with (r/'recovery-preflight-stderr.log').open('xb') as err:
 p=request(r,'verify',[i],err);out=p.stdout.read(65536);p.stdout.close();assert p.wait(timeout=60)==0
 assert json.loads(out)['verified']==1
helper=r/'resume_direct.py'
assert not helper.exists(),'one-shot recovery helper already deployed; inspect'
with helper.open('x') as f:f.write({helper!r})
from resume_direct import resume
result=resume(r,{{'exit':1,'error':"AssertionError('incoming truncated; preserve partial')",'utc':'2026-12-12T14:20:36.582457+00:00'}},{scope['manifest_sha256']!r})
print('RECOVERY_LAUNCH='+json.dumps(result))
'''
out=white(pack(code),timeout=120);(ROOT/'recovery-launch-readback.log').write_text(out)
