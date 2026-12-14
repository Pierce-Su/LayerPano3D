"""Measure fresh original-lock source sizeSHA gate; never delete/launch."""
import json,time
from execute3520 import E,d,p,a,source,save
code=f'''from pathlib import Path
import sys,json,time,fcntl,hashlib
base=Path({d['base']!r});root=Path({p['output']!r});sys.path.insert(0,str(base/'runtime/scripts/a6000'))
import offload_storage as off,capacity_continuation as cap
plan=json.loads((base/'plan.json').read_text());started=time.monotonic();result=[]
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 complete,pending=cap.preflight(root,plan,cap.read_archive(plan));assert len(complete)==56 and pending[0]==833 and len(pending)==11
 preflight_seconds=time.monotonic()-started
 for index in {list(json.loads((E.parent/'capacity-3520-v2/source-manifests.json').read_text()))!r}:
  before=time.monotonic();scene=root/'LayerPano3D/photorealistic'/('index_%04d'%int(index));record,entries=off.load_record(scene)
  for e in entries:off.checked(off.regular(scene,str(Path(e['source']).relative_to(scene))),e['bytes'],e['sha256'])
  result.append(dict(index=int(index),files=len(entries),bytes=sum(e['bytes'] for e in entries),pin=record['manifest_sha256'],seconds=time.monotonic()-before))
 assert json.loads((root/'state.json').read_text())=={a['state']!r}
 print('SOURCE_HASH='+json.dumps(dict(utc=time.time(),elapsed=time.monotonic()-started,preflight_seconds=preflight_seconds,scenes=result,files=sum(v['files'] for v in result),bytes=sum(v['bytes'] for v in result),sizeSHA=True,batch_lock=True,failed_partial_retained=True,NAS_fresh=False,deleted=0,launched=False)))
'''
result=source(code,'SOURCE_HASH=');save('fresh-source-hash.json',result);print(json.dumps(result,indent=2))
