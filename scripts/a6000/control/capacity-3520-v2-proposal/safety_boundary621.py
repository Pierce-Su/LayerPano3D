"""Read-only fresh candidate metadata safety under original batch lock."""
import json
from pathlib import Path
from capacity_v2_prepare import source
R=Path(__file__).resolve().parent;O=R/'capacity-3520';a=json.loads((O/'source-boundary.json').read_text());rows=json.loads((O/'source-manifests.json').read_text())
code=f'''from pathlib import Path
import json,time,fcntl,os
r=Path({a['plan']['output']!r});rows={ {k:dict(remove=v['remove'],preserve_payload=v['preserve_payload']) for k,v in rows.items()}!r};s={a['state']!r}
with (r/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert json.loads((r/'state.json').read_text())==s and not (Path('/proc')/str(s['pid'])).exists()
 targets={{e['source'] for v in rows.values() for e in v['remove']}};prefixes={{str(r/'LayerPano3D/photorealistic'/('index_%04d'%int(k)))+'/' for k in rows}};fds=[];keeps=[];deps=[]
 for k in rows:
  scene=r/'LayerPano3D/photorealistic'/('index_%04d'%int(k));assert int(k) in s['completed'] and not list(scene.glob('.stage_*.partial-*')) and not (scene/'.storage/offload.json').exists()
  for p in scene.rglob('*'):
   assert not p.is_symlink(),str(p)
   if 'KEEP' in p.name.upper():keeps.append(str(p))
  for parent in [scene,*scene.parents]:
   if parent==Path('/'):break
   keeps.extend(str(p) for p in parent.iterdir() if 'KEEP' in p.name.upper())
 for p in Path('/proc').glob('[0-9]*/fd/*'):
  try:
   target=str(p.readlink())
   if any(target.startswith(pre) for pre in prefixes):
    flags=next(l.split()[1] for l in (p.parent.parent/'fdinfo'/p.name).read_text().splitlines() if l.startswith('flags:'))
    fds.append(dict(source=target,mode=int(flags,8)&3,pid=int(p.parent.parent.name),fd=p.name))
  except (OSError,StopIteration):pass
 assert all(e['mode']==0 and e['source'] not in targets for e in fds),fds
 for scene in r.glob('LayerPano3D/photorealistic/index_*'):
  for p in scene.rglob('*.json'):
   if 'payload' in p.parts:continue
   text=p.read_text()
   for pre in prefixes:
    if str(scene)+'/'!=pre and pre in text:deps.append(dict(path=str(p),reference=pre))
 assert not keeps and not deps,(keeps,deps)
 print('SAFETY='+json.dumps(dict(utc=time.time(),candidate_files=len(targets),scenes=len(rows),fds=fds,KEEP=keeps,dependencies=deps,batch_lock=True,state=s,mutation=False)))
'''
x=source(code,'SAFETY=');(O/'source-path-safety.json').write_text(json.dumps(x,indent=2))
print(json.dumps(dict(scenes=x['scenes'],files=x['candidate_files'],readonly_retained_fds=len(x['fds']),KEEP=x['KEEP'],dependencies=x['dependencies'],lock=x['batch_lock']),indent=2))
