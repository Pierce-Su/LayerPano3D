"""Revoke ONLY the exact task public-key line after verified scene0003 backup."""
import hashlib,json
from pathlib import Path
from direct_inspect import white
from deploy_direct import W,S,pack
from remote import py
ROOT=Path(__file__).resolve().parent
final=json.loads((ROOT/'nas0003-final-verified-manifest.json').read_text())
scope=json.loads((ROOT/'direct-scope.json').read_text())
assert final['status']=='verified' and final['all_relativepath_size_sha256_equal']
assert final['files']==1189 and final['bytes']==14252966985 and final['original_manifest_sha256']==scope['manifest_sha256']
white(pack(f'''import json
from pathlib import Path
r=Path({W!r});assert json.loads((r/'exit.json').read_text())['exit']==0
assert json.loads((r/'destination-verified-manifest.json').read_text())['all_relativepath_size_sha256_equal']
pid=json.loads((r/'owner.json').read_text())['pid'];p=Path('/proc')/str(pid)/'cmdline'
assert not p.exists() or not p.read_bytes(),'owner still live'
print('WHITE_FINAL_SUCCESS_OWNER_EXITED')
'''))
line=scope['authorized_line'];key=scope['key_public'].split()[1]
code=f'''import datetime as dt,fcntl,hashlib,json,os
from pathlib import Path
root=Path({S!r});receipt=root/'revocation.json';assert not receipt.exists(),'inspect previous revocation'
for proc in Path('/proc').iterdir():
 if proc.name.isdigit():
  try: argv=(proc/'cmdline').read_bytes().split(b'\\0')
  except (FileNotFoundError,PermissionError):continue
  assert not ({(S+'/direct_pull.py').encode()!r} in argv and b'source' in argv),'reader still live'
p=Path('/root/.ssh/authorized_keys');assert p.is_file() and not p.is_symlink()
with p.open('r+b') as f:
 fcntl.flock(f,fcntl.LOCK_EX);old=f.read();lines=old.splitlines(keepends=True)
 target={line.encode()!r};key={key.encode()!r}
 assert sum(x.rstrip(b'\\r\\n')==target for x in lines)==1
 assert sum(key in x for x in lines)==1
 new=b''.join(x for x in lines if x.rstrip(b'\\r\\n')!=target)
 f.seek(0);f.write(new);f.truncate();f.flush();os.fsync(f.fileno())
assert p.read_bytes()==new and key not in new
report=dict(utc=dt.datetime.now(dt.timezone.utc).isoformat(),task_publickey_revoked=True,
 exact_removed_line_sha256=hashlib.sha256(target).hexdigest(),remaining_file_sha256=hashlib.sha256(new).hexdigest(),
 other_lines_preserved=True,removed_lines=1,manifest_sha256={scope['manifest_sha256']!r},source_assets_untouched=True)
with receipt.open('x') as f:json.dump(report,f,indent=2)
print('REVOCATION='+json.dumps(report))
'''
out=py(pack(code));report=json.loads(next(s.removeprefix('REVOCATION=') for s in out.splitlines() if s.startswith('REVOCATION=')))
# Separate readback through the canonical admin route after the write.
py(pack(f'''import hashlib,json
from pathlib import Path
p=Path('/root/.ssh/authorized_keys');data=p.read_bytes()
assert {key.encode()!r} not in data
assert hashlib.sha256(data).hexdigest()=={report['remaining_file_sha256']!r}
assert json.loads(Path({(S+'/revocation.json')!r}).read_text())=={report!r}
print('EXACT_TASK_KEY_REVOCATION_READBACK_VERIFIED')
'''))
(ROOT/'direct-taskkey-revocation.json').write_text(json.dumps(dict(report,independent_readback_verified=True),indent=2)+'\n')
