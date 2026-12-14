"""Read-only exact multi-scene source/NAS hash collection; no cleanup."""
import contextlib,io,json,time,hashlib
from pathlib import Path
from capacity_v2_prepare import source,WHITE,W,S,NS,bootstrap,CODE
from direct_inspect import white
from deploy_direct import pack
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'capacity-bc66';OUT.mkdir(exist_ok=True)
INDICES=[14,30,37,88,100,106,114,160,168,177]
code=f'''from pathlib import Path
import json,hashlib
r=Path({S!r});rows={{}}
for i in {INDICES!r}:
 p=r/'scenes'/('index_%04d'%i)/'manifest.json';entries=json.loads(p.read_text());pin=hashlib.sha256(json.dumps(entries,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 rows[str(i)]=dict(entries=entries,pin=pin)
print('MANIFESTS='+json.dumps(rows))
'''
rows=source(code,'MANIFESTS=')
(OUT/'source-manifests.json').write_text(json.dumps(rows,indent=2))
# White-local rehash uses existing SSH trust. Reads entire NAS files, not receipts alone.
whitecode=f'''from pathlib import Path
import json,time,hashlib,sys
r=Path({W!r});nas=Path('/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D');expected={ {k:v['pin'] for k,v in rows.items()}!r};result={{}}
sys.path.insert(0,str(r));import campaign_backup as backup
for k,pin in expected.items():
 control=r/'scenes'/('index_%04d'%int(k));entries=json.loads((control/'manifest.json').read_text());acceptance=json.loads((control/'acceptance.json').read_text())
 assert backup.query(r,dict(mode='freeze',scene=int(k)))==entries
 assert hashlib.sha256(json.dumps(entries,sort_keys=True,separators=(',',':')).encode()).hexdigest()==pin
 assert acceptance['manifest_sha256']==pin and acceptance['status']=='verified'
 for e in entries:
  p=nas/e['destination_relative'];assert p.is_file() and not p.is_symlink()
  for parent in p.parents:
   assert not parent.is_symlink()
   if parent==nas:break
  before=p.stat();h=hashlib.sha256()
  with p.open('rb') as f:
   for block in iter(lambda:f.read(8*1024*1024),b''):h.update(block)
  after=p.stat();assert (before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns)
  assert before.st_size==e['bytes'] and h.hexdigest()==e['sha256'],str(p)
 result[k]=dict(pin=pin,files=len(entries),bytes=sum(e['bytes'] for e in entries),acceptance=acceptance)
 print('HASHED scene'+k,flush=True)
print('NAS='+json.dumps(dict(utc=time.time(),scenes=result,mutation=False,verification='fresh full sizeSHA; review snapshot only, not launch/deletion attestation')))
'''
nas_scenes={}
for index in INDICES:
 cache=OUT/('nas-full-index_%04d.json'%index)
 if cache.exists():
  item=json.loads(cache.read_text())
 else:
  code=whitecode.replace(repr({k:v['pin'] for k,v in rows.items()}),repr({str(index):rows[str(index)]['pin']}))
  with contextlib.redirect_stdout(io.StringIO()):raw=white(pack(code),timeout=240)
  item=json.loads(next(l[4:] for l in raw.splitlines() if l.startswith('NAS=')))
  cache.write_text(json.dumps(item,indent=2))
 nas_scenes.update(item['scenes'])
 print('Saved NAS fullhash',index,flush=True)
w=dict(utc=time.time(),scenes=nas_scenes,mutation=False,verification='fresh full sizeSHA in per-scene snapshots; not launch/deletion attestation')
(OUT/'nas-full-hashes.json').write_text(json.dumps(w,indent=2))
sourcecode=f'''from pathlib import Path
import json,time,hashlib,fcntl,shutil,os
root=Path('/workspace/outputs/layerpano3d-vvt-batch70-65255216');expected={rows!r};result={{}}
def h(p):
 before=p.stat();digest=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(8*1024*1024),b''):digest.update(block)
 after=p.stat();assert (before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns)
 return digest.hexdigest()
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 state=json.loads((root/'state.json').read_text());assert state['identity']=='bc66d1e12552927a922105d531577aff404abdd08ae4d718cd2f61fc5a1bad77' and state['status']=='paused' and state['safe_boundary'] and state['index']==647
 for k,info in expected.items():
  scene=root/'LayerPano3D/photorealistic'/('index_%04d'%int(k));assert int(k) in state['completed']
  assert not list(scene.glob('.stage_*.partial-*')) and not (scene/'.storage/offload.json').exists()
  entries=info['entries'];keep=[];fds=[]
  for p in scene.rglob('*'):
   assert not p.is_symlink(),str(p)
   if 'KEEP' in p.name.upper():keep.append(str(p))
  for parent in [scene,*scene.parents]:
   if parent==Path('/'):break
   keep.extend(str(p) for p in parent.iterdir() if 'KEEP' in p.name.upper())
  assert not keep,keep
  for p in Path('/proc').glob('[0-9]*/fd/*'):
   try:
    target=str(p.readlink())
    if target.startswith(str(scene)+'/'):
     flags=next(l.split()[1] for l in (p.parent.parent/'fdinfo'/p.name).read_text().splitlines() if l.startswith('flags:'))
     fds.append(dict(source=target,mode=int(flags,8)&3,pid=int(p.parent.parent.name),fd=p.name))
   except (OSError,StopIteration):pass
  assert all(e['mode']==0 for e in fds)
  for e in entries:
   p=Path(e['source']);assert p.is_relative_to(scene) and p.is_file() and not p.is_symlink()
   for parent in p.parents:
    assert not parent.is_symlink()
    if parent==root:break
   assert p.stat().st_size==e['bytes'] and h(p)==e['sha256'],str(p)
  # Dependency scan: no other live scene input/control may reference these paths.
  dependencies=[]
  for row in root.glob('LayerPano3D/photorealistic/index_*'):
   if row==scene:continue
   for p in row.rglob('*.json'):
    if 'payload' in p.parts:continue
    if str(scene)+'/' in p.read_text():dependencies.append(str(p))
  assert not dependencies,dependencies
  payload=[e for e in entries if 'payload' in Path(e['source']).parts];openpaths={{e['source'] for e in fds}}
  preserve=[e for e in payload if e['source'] in openpaths or 'events.out.tfevents' in Path(e['source']).name or Path(e['source']).suffix in ('.log','.txt')]
  remove=[e for e in payload if e not in preserve]
  result[k]=dict(pin=info['pin'],source_files=len(entries),source_bytes=sum(e['bytes'] for e in entries),remove=remove,preserve_payload=preserve,controls=[e for e in entries if e not in payload],open_fds=fds,keep=keep,external_dependencies=dependencies,reclaimable_bytes=sum(e['bytes'] for e in remove))
 print('SOURCE='+json.dumps(dict(utc=time.time(),scenes=result,free_bytes=shutil.disk_usage(root).free,state=state,mutation=False)))
'''
evidence=source(sourcecode,'SOURCE=')
(OUT/'exact-candidates-source.json').write_text(json.dumps(evidence,indent=2))
print(json.dumps(dict(indices=INDICES,nas_files=sum(v['files'] for v in w['scenes'].values()),nas_bytes=sum(v['bytes'] for v in w['scenes'].values()),source_files=sum(v['source_files'] for v in evidence['scenes'].values()),candidate_files=sum(len(v['remove']) for v in evidence['scenes'].values()),reclaimable_bytes=sum(v['reclaimable_bytes'] for v in evidence['scenes'].values()),free_bytes=evidence['free_bytes'],scenes=[dict(index=int(k),files=len(v['remove']),bytes=v['reclaimable_bytes'],preserve=len(v['preserve_payload']),controls=len(v['controls'])) for k,v in evidence['scenes'].items()]),indent=2))
