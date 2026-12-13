"""Bounded read-only independent first-scene audit; no deletion or restart."""
import hashlib
import json
from pathlib import Path
from direct_inspect import white
from remote import py
from deploy_direct import pack
from deploy_campaign_backup import S,W,ROOT
from nas_stream import encode
code=f'''from pathlib import Path
import json,time,hashlib
root=Path({W!r});scene=root/'scenes/index_0005';deadline=time.monotonic()+480
while not (scene/'acceptance.json').exists():
 if (root/'queue-exit.json').exists():raise RuntimeError((root/'queue-exit.json').read_text())
 if time.monotonic()>deadline:raise TimeoutError('first-scene audit pending; keep healthy queue')
 time.sleep(15)
entries=json.loads((scene/'manifest.json').read_text());dest=Path('/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D')
for e in entries:
 p=dest/e['destination_relative'];assert p.is_file() and not p.is_symlink() and p.stat().st_size==e['bytes']
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 assert h.hexdigest()==e['sha256']
result=json.loads((scene/'result.json').read_text());acceptance=json.loads((scene/'acceptance.json').read_text())
state=json.loads((root/'queue-state.json').read_text())
owner=json.loads((root/'queue-owner.json').read_text());cmd=Path('/proc')/str(owner['pid'])/'cmdline'
nextscene=root/'scenes'/('index_%04d'%state['current'])
print('AUDIT='+json.dumps(dict(entries=entries,result=result,acceptance=acceptance,queue_state=state,owner_live_argv=cmd.read_bytes().replace(b'\\0',b' ').decode() if cmd.exists() else None,independent_readback=True,next_scene_manifest_exists=(nextscene/'manifest.json').exists(),utc=time.time())))
'''
out=white(pack(code),timeout=600)
data=json.loads(next(l.removeprefix('AUDIT=') for l in out.splitlines() if l.startswith('AUDIT=')))
manifest_sha=hashlib.sha256(encode(data['entries'])).hexdigest()
assert manifest_sha==data['acceptance']['manifest_sha256']==data['result']['manifest_sha256']
source_code=f'''from pathlib import Path
import json,hashlib
root=Path({S!r});entries=json.loads((root/'scenes/index_0005/manifest.json').read_text())
def digest(p):
 a=p.stat();h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 b=p.stat();assert (a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(b.st_size,b.st_mtime_ns,b.st_ctime_ns)
 return h.hexdigest()
for e in entries:
 p=Path(e['source']);assert p.stat().st_size==e['bytes'] and digest(p)==e['sha256']
sha=hashlib.sha256(json.dumps(entries,sort_keys=True,separators=(',',':')).encode()).hexdigest()
print('SOURCE_AUDIT='+json.dumps(dict(files=len(entries),bytes=sum(e['bytes'] for e in entries),manifest_sha256=sha,independently_rehashed=True)))
'''
out=py(pack(source_code));source=json.loads(next(l.removeprefix('SOURCE_AUDIT=') for l in out.splitlines() if l.startswith('SOURCE_AUDIT=')))
assert source['manifest_sha256']==manifest_sha
payload=[e for e in data['entries'] if 'payload' in Path(e['destination_relative']).parts]
controls=[e for e in data['entries'] if e not in payload]
summary=dict(status='verified',index=5,manifest_sha256=manifest_sha,files=len(data['entries']),bytes=sum(e['bytes'] for e in data['entries']),source=source,acceptance=data['acceptance'],result=data['result'],queue_state=data['queue_state'],owner_live_argv=data['owner_live_argv'],independent_nas_rehash=True,cleanup_performed=False,payload_cleanup_candidate_files=len(payload),payload_cleanup_candidate_bytes=sum(e['bytes'] for e in payload),preserved_control_files=len(controls),observed_transfer_bytes_per_second=data['result']['missing_transferred_bytes']/data['result']['transfer_seconds'])
(ROOT/'campaign-first-independent-acceptance.json').write_text(json.dumps(summary,indent=2))
(ROOT/'campaign-first-payload-cleanup-review.json').write_text(json.dumps(dict(approved=False,manifest_sha256=manifest_sha,index=5,files=payload,preserve_controls=controls,requires='PM exact confirmation; no deletion performed'),indent=2))
print(json.dumps(summary,indent=2))
