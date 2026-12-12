"""Scoped control-plane deployment. Transfers only code/public pins/manifest."""
import base64,hashlib,json,shlex,subprocess
from pathlib import Path
from direct_inspect import white,WHITE
from remote import py
ROOT=Path(__file__).resolve().parent
W='/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D/_provenance/batch70-65255216-t_07c283e2/direct0003-v1'
S='/workspace/outputs/layerpano3d-direct0003-t_07c283e2'
def pack(code):
 import zlib
 return 'import base64,zlib;exec(zlib.decompress(base64.b64decode('+repr(base64.b64encode(zlib.compress(code.encode())).decode())+')))'
def put_code(dest,files):
 return f'''from pathlib import Path
import json,hashlib,os
root=Path({dest!r});root.mkdir(parents=True,exist_ok=True)
for name,text in {files!r}.items():
 p=root/name
 assert not p.is_symlink()
 if p.exists():
  if p.read_text()!=text:
   assert name=='direct_pull.py' and hashlib.sha256(p.read_bytes()).hexdigest()=='25d546ddfefc290079a10897f0eafa5357030477a9bde63ad92d87d45cdb375b','existing code collision '+str(p)
   p.write_text(text)
 else:
  with p.open('x') as f:f.write(text)
print(json.dumps(dict(root=str(root),hashes={{n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in {list(files)!r}}})))
'''
def main():
 entries=json.loads((ROOT/'nas-layout-and-sample-manifest.json').read_text())['sample_files']
 from nas_stream import encode
 assert len(entries)==1189 and sum(e['bytes'] for e in entries)==14252966985
 files={n:(ROOT/n).read_text() for n in ['direct_pull.py','nas_stream.py']}
 files['manifest.json']=json.dumps(entries)
 endpoint=json.loads((ROOT/'direct-endpoint.json').read_text())
 pins=subprocess.run(['ssh-keygen','-F',endpoint['alias'],'-f','/home/pierce/.ssh/vast-minipc/known_hosts'],capture_output=True,text=True,check=True).stdout
 pins='\n'.join(l for l in pins.splitlines() if not l.startswith('#'))+'\n'
 assert pins.startswith(endpoint['alias']+' ssh-ed25519 ')
 py(pack(put_code(S,files)))
 wf=dict(files,**{'endpoint.json':json.dumps(endpoint),'known_hosts':pins})
 white(pack(put_code(W,wf)))
 # Create private credential only on white; never fetch it.
 out=white(pack(f'''from pathlib import Path
import subprocess,json,os
p=Path.home()/'.ssh/layerpano-t_07c283e2-direct0003'
# The first never-registered key landed on NAS with server-mapped mode0777.
# Remove ONLY that newly-created, unused credential; no research files.
unused=Path({W!r})/'taskkey'
assert unused.exists() and unused.with_suffix('.pub').exists()
assert not p.exists() and not p.with_suffix('.pub').exists(),'inspect prior key first'
unused.unlink();unused.with_suffix('.pub').unlink()
subprocess.run(['ssh-keygen','-t','ed25519','-N','','-C','layerpano-t_07c283e2-direct0003','-f',str(p)],check=True,stdout=subprocess.DEVNULL)
assert p.stat().st_mode&0o777==0o600
print('PUBLIC_KEY='+p.with_suffix('.pub').read_text().strip())
'''))
 pub=next(l.removeprefix('PUBLIC_KEY=') for l in out.splitlines() if l.startswith('PUBLIC_KEY='))
 assert pub.startswith('ssh-ed25519 ') and pub.endswith('layerpano-t_07c283e2-direct0003')
 # restrict disallows pty/user-rc/agent/X11/port forwarding; expiry is a backup,
 # exact line revocation still required after verification.
 line=f'restrict,expiry-time="20261215000000Z",command="/usr/bin/python3 {S}/direct_pull.py source" '+pub
 receipt=dict(source_root=S,white_root=W,key_public=pub,authorized_line=line,expiry='20261215000000Z',allowed_files=1189,manifest_sha256=hashlib.sha256(encode(entries)).hexdigest(),allowed_roots=sorted(set(str(Path(e['source']).parent) for e in entries)),revocation_pending=True,transport='white directly pulls source')
 (ROOT/'direct-scope.json').write_text(json.dumps(receipt,indent=2))
 py(pack(f'''from pathlib import Path
import hashlib,json,fcntl,os
p=Path('/root/.ssh/authorized_keys');assert p.is_file() and not p.is_symlink()
with p.open('r+') as f:
 fcntl.flock(f,fcntl.LOCK_EX);old=f.read();line={line!r}
 assert {pub.split()[1]!r} not in old,'key already registered'
 f.seek(0,2)
 if old and not old.endswith('\\n'):f.write('\\n')
 f.write(line+'\\n');f.flush();os.fsync(f.fileno())
assert line in p.read_text().splitlines()
print(json.dumps(dict(task_key_registered=True,exact_line_sha256=hashlib.sha256(line.encode()).hexdigest(),other_lines_preserved=p.read_text().startswith(old))))
'''))
 white(pack(put_code(W,{'scope.json':json.dumps(receipt,indent=2)})))
 print('DIRECT_READY; existing relay NOT STOPPED')
if __name__=='__main__':main()
