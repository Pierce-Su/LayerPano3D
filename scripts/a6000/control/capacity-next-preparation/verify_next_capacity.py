"""Read-only exact candidate preparation while the existing queue runs."""
import json,hashlib,time,contextlib,io
from pathlib import Path
from capacity_v2_prepare import source,W,S
from direct_inspect import white
from deploy_direct import pack
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'capacity-next-preparation'
a=json.loads((OUT/'source-inventory.json').read_text());w=json.loads((OUT/'white-catalog.json').read_text())
def save(name,data):
 p=OUT/name
 if p.exists():return
 with p.open('x') as f:json.dump(data,f,sort_keys=True,indent=2)
# Capacity estimates are not a quota: reserve a 50% margin over the largest
# measured completed scene plus one full conservative stage-growth envelope.
max_scene=max(v['scene_bytes'] for v in a['scenes'].values())
per_scene=(max_scene*3+1)//2
required=len(a['state']['pending'])*per_scene+sum(a['growth_bytes'].values())+a['reserve_bytes']
ordered=sorted((k for k in a['scenes'] if k in w['eligible']),key=lambda k:(-a['scenes'][k]['reclaimable_bytes'],int(k)))
selected=[];total=0
for k in ordered:
 if a['free_bytes']+total>=required:break
 selected.append(k);total+=a['scenes'][k]['reclaimable_bytes']
assert a['free_bytes']+total>=required
budget=dict(kind='observed stage-owned estimate; NOT guaranteed upper bound',max_observed_scene_bytes=max_scene,per_remaining_scene_bytes=per_scene,scene_margin='1.5x maximum observed completed scene',remaining=len(a['state']['pending']),transient_envelope_bytes=sum(a['growth_bytes'].values()),reserve_bytes=a['reserve_bytes'],required_bytes=required,free_snapshot_bytes=a['free_bytes'],indices=[int(k) for k in selected],reclaimable_bytes=total,projected_margin_bytes=a['free_bytes']+total-required,minimum_cardinality=True,full_guard_sum_infeasible=True,uncertainty='Unknown future layer count; original per-stage admission remains mandatory. Further cleanup HOLD; no all-remaining guarantee.')
save('observed-budget.json',budget);print('BUDGET',json.dumps(budget),flush=True)
processed=0
for k in selected:
 info=a['scenes'][k];cache=OUT/('verified-scene-'+k+'.json')
 if cache.exists():continue
 if processed>=3:
  print('BATCH_SAVED; rerun to continue read-only verification',flush=True)
  raise SystemExit(0)
 processed+=1
 code=f'''from pathlib import Path
import json,time,hashlib
r=Path({W!r});nas=Path('/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D');k={k!r};pin={info['pin']!r}
import sys;sys.path.insert(0,str(r));import campaign_backup as backup
c=r/'scenes'/('index_%04d'%int(k));entries=json.loads((c/'manifest.json').read_text());acceptance=json.loads((c/'acceptance.json').read_text())
assert backup.query(r,dict(mode='freeze',scene=int(k)))==entries
assert hashlib.sha256(json.dumps(entries,sort_keys=True,separators=(',',':')).encode()).hexdigest()==pin
assert acceptance['status']=='verified' and acceptance['manifest_sha256']==pin
for e in entries:
 p=nas/e['destination_relative'];assert p.is_file() and not p.is_symlink() and p.is_relative_to(nas)
 for parent in p.parents:
  assert not parent.is_symlink()
  if parent==nas:break
 before=p.stat();h=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(8*1024*1024),b''):h.update(block)
 after=p.stat();assert (before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns)
 assert before.st_size==e['bytes'] and h.hexdigest()==e['sha256'],str(p)
print('NAS='+json.dumps(dict(utc=time.time(),pin=pin,files=len(entries),bytes=sum(e['bytes'] for e in entries),acceptance=acceptance)))
'''
 with contextlib.redirect_stdout(io.StringIO()):raw=white(pack(code),timeout=300)
 nas=json.loads(next(l[4:] for l in raw.splitlines() if l.startswith('NAS=')))
 code=f'''from pathlib import Path
import json,time,hashlib,shutil
root=Path('/workspace/outputs/layerpano3d-vvt-batch70-65255216');scene=root/'LayerPano3D/photorealistic'/('index_%04d'%{int(k)})
entries={info['entries']!r};state=json.loads((root/'state.json').read_text())
assert {int(k)} in state['completed'] and state['identity']=={a['state']['identity']!r}
assert not list(scene.glob('.stage_*.partial-*')) and not (scene/'.storage/offload.json').exists()
keep=[]
for p in scene.rglob('*'):
 assert not p.is_symlink(),str(p)
 if 'KEEP' in p.name.upper():keep.append(str(p))
for parent in [scene,*scene.parents]:
 if parent==Path('/'):break
 keep.extend(str(p) for p in parent.iterdir() if 'KEEP' in p.name.upper())
assert not keep,keep
fds=[]
for p in Path('/proc').glob('[0-9]*/fd/*'):
 try:
  target=str(p.readlink())
  if target.startswith(str(scene)+'/'):
   flags=next(l.split()[1] for l in (p.parent.parent/'fdinfo'/p.name).read_text().splitlines() if l.startswith('flags:'))
   fds.append(dict(source=target,mode=int(flags,8)&3,pid=int(p.parent.parent.name),fd=p.name))
 except (OSError,StopIteration):pass
assert all(e['mode']==0 for e in fds),fds
candidate_paths={{e['source'] for e in {info['remove']!r}}}
assert not any(e['source'] in candidate_paths for e in fds),fds
for e in entries:
 p=Path(e['source']);assert p.is_relative_to(scene) and p.is_file() and not p.is_symlink()
 for parent in p.parents:
  assert not parent.is_symlink()
  if parent==root:break
 before=p.stat();h=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(8*1024*1024),b''):h.update(block)
 after=p.stat();assert (before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns)
 assert before.st_size==e['bytes'] and h.hexdigest()==e['sha256'],str(p)
deps=[]
for row in root.glob('LayerPano3D/photorealistic/index_*'):
 if row==scene:continue
 for p in row.rglob('*.json'):
  if 'payload' not in p.parts and str(scene)+'/' in p.read_text():deps.append(str(p))
assert not deps,deps
print('SOURCE='+json.dumps(dict(utc=time.time(),state=state,free_bytes=shutil.disk_usage(root).free,files=len(entries),bytes=sum(e['bytes'] for e in entries),keep=keep,fds=fds,dependencies=deps,mutation=False)))
'''
 src=source(code,'SOURCE=')
 save(cache.name,dict(index=int(k),nas=nas,source=src,manifest=info,authorization=False))
 print('VERIFIED',k,nas['files'],nas['bytes'],flush=True)
files=[e for k in selected for e in a['scenes'][k]['remove']]
assert len({e['source'] for e in files})==len(files)
save('exact-cleanup-candidate.json',dict(approved=False,indices=[int(k) for k in selected],files=files,bytes=sum(e['bytes'] for e in files),budget=budget,source_identity=a['state']['identity'],manifest_pins={k:a['scenes'][k]['pin'] for k in selected},requirements='Natural safe boundary; frozen exact archive/plan and installed URI sidecar compatibility; separate exact GO; fresh ALL-pin NAS bound attestation <=900s; source rehash/KEEP/FD/dependencies under original lock; per-entry fsync ledger; never use this preparation as deletion authorization'))
print('PREPARATION_COMPLETE',len(selected),len(files),sum(e['bytes'] for e in files),flush=True)
