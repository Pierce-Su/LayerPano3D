"""Read-only exact0005 offload readiness check and isolated negative fixture."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
from remote import py
from direct_inspect import white
from deploy_direct import pack
from deploy_campaign_backup import ROOT,W
review=json.loads((ROOT/'campaign-first-payload-cleanup-review.json').read_text())
assert review['index']==5 and len(review['files'])==264
spec=importlib.util.spec_from_file_location('offload_fixture_storage',ROOT/'compact-repo/scripts/a6000/compact_storage.py')
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
with tempfile.TemporaryDirectory() as d:
    scene=Path(d)/'scene';stage=scene/'stage_2_panodepth';(stage/'payload/layering').mkdir(parents=True)
    payload=stage/'payload/layering/fixture.ply';payload.write_bytes(b'unique immutable fixture')
    h=c.sha(payload);c.save(stage/'receipt.json',dict(exit=0,files={'layering/fixture.ply':h}))
    c.migrate(scene)
    logical=c.logical(stage)
    c.save(scene/'.storage/offload-approved.json',dict(destination_uri='nas://white/LayerPano3D/fixture.ply',sha256=h,verified=True))
    payload.rename(Path(d)/'retained-last-fixture-copy.ply')
    try:c.stable(c.safe(scene,logical['layering/fixture.ply']['canonical']),h)
    except RuntimeError as error:fixture=dict(reproduced=True,error=str(error).replace(d,'FIXTURE'),offload_receipt_does_not_change_logical_resolution=True,only_fixture_path_moved=True)
    else:raise AssertionError('expected missing-local-payload failure')
code=f'''from pathlib import Path
import json,hashlib,subprocess,time
b=Path('/workspace/outputs/layerpano3d-vvt-batch70-65255216');scene=b/'LayerPano3D/photorealistic/index_0005'
entries={review['files']!r}
for e in entries:
 p=Path(e['source']);assert p.is_file() and not p.is_symlink()
 for parent in p.parents:assert not parent.is_symlink()
 a=p.stat();h=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(8*1024*1024),b''):h.update(block)
 z=p.stat();assert (a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_size,z.st_mtime_ns,z.st_ctime_ns)
 assert z.st_size==e['bytes'] and h.hexdigest()==e['sha256']
refs=[]
for p in scene.glob('stage_*/artifacts.json'):
 data=json.loads(p.read_text())
 refs.extend(dict(stage=p.parent.name,logical=k,canonical=v['canonical'],uri=v.get('uri')) for k,v in data['files'].items())
open_fds=[]
for process in Path('/proc').glob('[0-9]*'):
 try:
  for fd in (process/'fd').iterdir():
   try:
    target=str(fd.readlink())
    if target.startswith(str(scene)+'/'):open_fds.append(dict(pid=int(process.name),fd=fd.name,target=target))
   except OSError:pass
 except OSError:pass
keeps=[]
for base in [scene,b,b.parent,Path('/workspace')]:
 for p in base.iterdir():
  if 'KEEP' in p.name.upper():keeps.append(str(p))
repo=Path('/workspace/LayerPano3D');native=(repo/'scripts/a6000/native_compact.py').read_text();storage=(repo/'scripts/a6000/compact_storage.py').read_text()
assert "c.safe(scene,info['canonical'])" in native
assert 'for path,h in resolved(dest).values():c.stable(path,h)' in native
assert "for row in plan['scenes']:" in native
print('CHECK='+json.dumps(dict(utc=time.time(),repo_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),source_payload_rehashed_files=len(entries),source_payload_rehashed_bytes=sum(e['bytes'] for e in entries),reference_count=len(refs),reference_examples=refs[:3],local_only_resolver_confirmed=True,resume_rechecks_existing_stage_payload=True,offload_code_in_storage='offload' in storage,open_scene_fds=open_fds,keep_names_at_checked_levels=keeps,all_payload_still_present=True)))
'''
out=py(pack(code));source=json.loads(next(l.removeprefix('CHECK=') for l in out.splitlines() if l.startswith('CHECK=')))
code=f'''from pathlib import Path
import hashlib,json,time
root=Path('/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D');entries={review['files']!r}
for e in entries:
 p=root/e['destination_relative'];assert p.is_file() and not p.is_symlink() and p.stat().st_size==e['bytes']
 h=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(8*1024*1024),b''):h.update(block)
 assert h.hexdigest()==e['sha256']
q=Path({W!r});state=json.loads((q/'queue-state.json').read_text())
print('CHECK='+json.dumps(dict(utc=time.time(),nas_payload_rehashed_files=len(entries),nas_payload_rehashed_bytes=sum(e['bytes'] for e in entries),queue_state=state,queue_exit=json.loads((q/'queue-exit.json').read_text()) if (q/'queue-exit.json').exists() else None)))
'''
out=white(pack(code));nas=json.loads(next(l.removeprefix('CHECK=') for l in out.splitlines() if l.startswith('CHECK=')))
result=dict(status='HOLD_SOURCE_DELETION',index=5,manifest_sha256=review['manifest_sha256'],approved_payload_files=264,approved_payload_bytes=sum(e['bytes'] for e in review['files']),deletion_performed=False,source=source,nas=nas,fixture=fixture,blocker='Current immutable generation HEAD native_compact.resolved and compact_storage.logical resolve local canonical payload only. Existing-stage resume unconditionally rehashes local files. A NAS offload receipt alone is ignored and does not provide runtime resolution. Deleting approved payload now would break artifacts export and safe resume. No generation HEAD edit or signal authorized; keep healthy queue and hold deletion pending tested NAS-aware offline resolver/resume contract at a safe versioned handoff.')
(ROOT/'campaign-0005-offload-hold.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))
