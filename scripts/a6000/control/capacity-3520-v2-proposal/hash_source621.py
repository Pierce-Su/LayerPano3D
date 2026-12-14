"""Checkpointed read-only fresh source hashes and proposed URI sidecars.
NAS acceptances are from reviewed preparation, not fresh deletion authority.
"""
import hashlib,json,time
from pathlib import Path
from capacity_v2_prepare import source,bootstrap,NS
R=Path(__file__).resolve().parent;O=R/'capacity-3520-v2';rows=json.loads((O/'source-manifests.json').read_text());a=json.loads((O/'source-boundary.json').read_text())
for k,info in rows.items():
 out=O/('source-verified-'+k+'.json')
 if out.exists():continue
 prior=json.loads((R/'capacity-next-preparation'/('verified-scene-'+k+'.json')).read_text());acceptance=prior['nas']['acceptance']
 code=bootstrap(('native_pilot','native_batch','compact_storage','offload_remote','offload_boundary','fault_continuation','capacity_continuation','serial_capacity','offload_storage'))+f'''from pathlib import Path
import json,time,fcntl
import offload_storage as off,compact_storage as c
r=Path({a['plan']['output']!r});scene=r/'LayerPano3D/photorealistic'/('index_%04d'%{int(k)});entries={info['entries']!r}
with (r/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert json.loads((r/'state.json').read_text())=={a['state']!r}
 for e in entries:off.checked(off.regular(scene,str(Path(e['source']).relative_to(scene))),e['bytes'],e['sha256'])
 record=off.build_record(scene,entries,{acceptance!r},{NS!r})
 print('HASH='+json.dumps(dict(utc=time.time(),index={int(k)},pin=off.manifest_digest(entries),files=len(entries),bytes=sum(e['bytes'] for e in entries),record=record,source_full_sizeSHA=True,NAS_fresh=False,sidecar_installed=False,mutation=False)))
'''
 x=source(code,'HASH=');assert x['pin']==info['pin']
 with out.open('x') as f:json.dump(x,f,indent=2,sort_keys=True)
 for name,v in [('scene-'+k+'-offload.json',x['record']),('scene-'+k+'-manifest.json',info['entries'])]:
  with (O/name).open('x') as f:json.dump(v,f,indent=2,sort_keys=True)
 print('SOURCE_VERIFIED',k,x['files'],x['bytes'],flush=True)
print('ALL_SOURCE_HASHES_PASS',len(rows),flush=True)
