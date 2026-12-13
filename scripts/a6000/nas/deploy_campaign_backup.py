"""Deploy separate campaign backup control; never touch generation HEAD."""
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import sys
from remote import py
from direct_inspect import white
from deploy_direct import pack
ROOT=Path(__file__).resolve().parent
S='/workspace/outputs/layerpano3d-backup-campaign-t_07c283e2-v1'
W='/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D/_provenance/batch70-65255216-t_07c283e2/campaign-direct-v1'
KEY='.ssh/layerpano-t_07c283e2-campaign-v1'

def files():
    text=(ROOT/'direct_pull.py').read_text()
    text=text.replace("str(Path.home()/'.ssh/layerpano-t_07c283e2-direct0003')", "str(Path.home()/json.loads((root/'settings.json').read_text()).get('key_path','.ssh/layerpano-t_07c283e2-direct0003'))")
    text=text.replace("encode(dict(mode=mode,indices=indices))", "encode(dict(mode=mode,indices=indices,**({'scene':json.loads((root/'settings.json').read_text())['scene']} if 'scene' in json.loads((root/'settings.json').read_text()) else {})))")
    compact=ROOT/'compact_storage.py'
    if not compact.exists():
        compact=ROOT/'compact-repo/scripts/a6000/compact_storage.py'
    return dict({'direct_pull.py':text},**{n:(ROOT/n).read_text() for n in ('campaign_backup.py','nas_stream.py')},**{'compact_storage.py':compact.read_text()})

def put(dest, data):
    return f'''from pathlib import Path
import hashlib,json
root=Path({dest!r});assert not root.exists(),'inspect existing deployment';root.mkdir(parents=True)
for name,text in {data!r}.items():
 p=root/name
 with p.open('x') as f:f.write(text)
print(json.dumps(dict(root=str(root),hashes={{n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in {list(data)!r}}})))
'''

def main():
    sys.path.insert(0,'/home/pierce/vast-ssh-workflow')
    import vast_ssh
    cfg=vast_ssh.configuration('/home/pierce/.config/vast-ssh/config.json')
    row=next(r for r in vast_ssh.query(cfg) if r['id']==65255216 and r['actual_status']=='running')
    host,port=vast_ssh.endpoint(row)
    endpoint=dict(instance_id=65255216,host=host,port=port,user=cfg['user'],alias='vast-instance-65255216')
    pins=subprocess.check_output(['ssh-keygen','-F',endpoint['alias'],'-f','/home/pierce/.ssh/vast-minipc/known_hosts'],text=True)
    pins='\n'.join(l for l in pins.splitlines() if l and not l.startswith('#'))+'\n'
    assert pins.startswith(endpoint['alias']+' ssh-ed25519 ')
    data=files()
    py(pack(put(S,data)))
    data.update({'endpoint.json':json.dumps(endpoint),'known_hosts':pins,'settings.json':json.dumps(dict(key_path=KEY))})
    white(pack(put(W,data)))
    out=white(pack(f'''from pathlib import Path
import subprocess
p=Path.home()/{KEY!r};assert not p.exists() and not p.with_suffix('.pub').exists()
subprocess.run(['ssh-keygen','-t','ed25519','-N','','-C','layerpano-t_07c283e2-campaign-v1','-f',str(p)],check=True,stdout=subprocess.DEVNULL)
assert p.stat().st_mode&0o777==0o600
print('PUBLIC_KEY='+p.with_suffix('.pub').read_text().strip())
'''))
    pub=next(l.removeprefix('PUBLIC_KEY=') for l in out.splitlines() if l.startswith('PUBLIC_KEY='))
    assert pub.startswith('ssh-ed25519 ') and pub.endswith('layerpano-t_07c283e2-campaign-v1')
    line=f'restrict,expiry-time="20261220000000Z",command="/usr/bin/python3 {S}/campaign_backup.py source" '+pub
    scope=dict(source_root=S,white_root=W,endpoint=endpoint,public_key=pub,authorized_line=line,expiry='20261220000000Z',scope='exact campaign compact plan; completed immutable scenes only; skip previously verified0003; catalog/freeze/index pull+verify only',revocation_pending=True)
    (ROOT/'campaign-backup-scope.json').write_text(json.dumps(scope,indent=2))
    py(pack(f'''from pathlib import Path
import fcntl,os,json
p=Path('/root/.ssh/authorized_keys');assert p.is_file() and not p.is_symlink()
with p.open('r+') as f:
 fcntl.flock(f,fcntl.LOCK_EX);old=f.read();line={line!r}
 assert {pub.split()[1]!r} not in old
 f.seek(0,2)
 if old and not old.endswith('\\n'):f.write('\\n')
 f.write(line+'\\n');f.flush();os.fsync(f.fileno())
assert line in p.read_text().splitlines();assert p.read_text().startswith(old)
print(json.dumps(dict(registered=True,other_keys_preserved=True)))
'''))
    # Test pinned source catalog before launch. Does not read any bulk file.
    white(pack(f'''from pathlib import Path
import sys,json,subprocess
root=Path({W!r});sys.path.insert(0,str(root));import campaign_backup as c
catalog=c.query(root,dict(mode='catalog'));assert 5 in catalog['completed']
(root/'scope.json').write_text({json.dumps(scope)!r})
with (root/'queue.log').open('xb') as log:
 p=subprocess.Popen(['/usr/bin/python3',str(root/'campaign_backup.py'),'worker'],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
(root/'launch.json').write_text(json.dumps(dict(pid=p.pid,argv=['/usr/bin/python3',str(root/'campaign_backup.py'),'worker'])))
print(json.dumps(dict(launch_pid=p.pid,catalog=catalog)))
'''))
if __name__=='__main__':main()
