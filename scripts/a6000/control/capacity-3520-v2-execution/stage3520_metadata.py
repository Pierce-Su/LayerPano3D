"""Approved inert sidecars; bind actual accepted white metadata, never claim NAS proof."""
import contextlib,io,json,time
from pathlib import Path
from execute3520 import R,D,E,d,p,a,source,save,W,S,h
from direct_inspect import white
from deploy_direct import pack
rows=json.loads((D/'source-manifests.json').read_text());pins=p['offload_manifests']
code=f'''from pathlib import Path
import sys,json,time,hashlib
root=Path({W!r});sys.path.insert(0,str(root));import campaign_backup as worker
owner=json.loads((root/'queue-owner.json').read_text());assert owner['pid']==3244935
argv=(Path('/proc')/str(owner['pid'])/'cmdline').read_bytes().replace(b'\\0',b' ').decode();assert 'campaign_backup.py worker' in argv
assert not (root/'queue-exit.json').exists()
result={{}}
for key,pin in {pins!r}.items():
 scene=root/'scenes'/('index_%04d'%int(key));manifest=json.loads((scene/'manifest.json').read_text());acceptance=json.loads((scene/'acceptance.json').read_text())
 digest=hashlib.sha256(json.dumps(manifest,sort_keys=True,separators=(',',':')).encode()).hexdigest();assert digest==pin
 assert acceptance['manifest_sha256']==pin and acceptance['status']=='verified' and acceptance['source_verified'] and acceptance['independent_destination_readback'] and acceptance['files']==len(manifest) and acceptance['bytes']==sum(e['bytes'] for e in manifest)
 result[key]=dict(acceptance=acceptance,files=len(manifest),bytes=sum(e['bytes'] for e in manifest))
catalog=worker.query(root,dict(mode='catalog'));assert len(catalog['completed'])==56 and 568 not in catalog['completed']
print('METADATA='+json.dumps(dict(utc=time.time(),owner=owner,argv=argv,catalog=catalog,manifests=result,total_files=sum(v['files'] for v in result.values()),total_bytes=sum(v['bytes'] for v in result.values()),NAS_rehash=False)))
'''
with contextlib.redirect_stdout(io.StringIO()):raw=white(pack(code),timeout=180)
metadata=json.loads(next(line[len('METADATA='):] for line in raw.splitlines() if line.startswith('METADATA=')));save('white-accepted-metadata.json',metadata)
code=f'''from pathlib import Path
import sys,json,time,fcntl,os,hashlib
base=Path({d['base']!r});root=Path({p['output']!r});runtime=base/'runtime';sys.path.insert(0,str(runtime/'scripts/a6000'))
import native_batch as b,native_pilot as n,capacity_continuation as cap,offload_storage as off
plan=json.loads((base/'plan.json').read_text());assert b.digest(plan)=={d['identity']!r}
rows={rows!r};accepted={metadata['manifests']!r};result={{}}
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 complete,pending=cap.preflight(root,plan,cap.read_archive(plan));assert len(complete)==56 and pending[0]==833 and len(pending)==11
 for key,row in rows.items():
  scene=root/'LayerPano3D/photorealistic'/('index_%04d'%int(key));entries=row['entries']
  assert off.manifest_digest(entries)==plan['offload_manifests'][key]
  record=off.build_record(scene,entries,accepted[key]['acceptance'],plan['offload_remote']['namespace'])
  storage=scene/'.storage';assert not (storage/'offload.json').exists() and not (storage/'offload-manifest.json').exists()
  storage.mkdir(exist_ok=True)
  hashes={{}}
  for name,obj in [('offload.json',record),('offload-manifest.json',entries)]:
   data=json.dumps(obj,indent=2,sort_keys=True).encode()
   proposal=base/('scene-'+key+'-'+('offload.json' if name=='offload.json' else 'manifest.json'))
   for target in [proposal,storage/name]:
    with target.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    target.chmod(0o444)
    assert target.read_bytes()==data
   hashes[name]=hashlib.sha256(data).hexdigest()
  assert off.load_record(scene)==(record,entries)
  result[key]=dict(hashes=hashes,pin=record['manifest_sha256'],controls=len(record['controls']),files=len(entries))
 assert json.loads((root/'state.json').read_text())=={a['state']!r}
 print('SIDECARS='+json.dumps(dict(utc=time.time(),result=result,completed=complete,pending=pending,source_shim_sha=hashlib.sha256(Path({S+'/campaign_backup.py'!r}).read_bytes()).hexdigest(),sidecars_staged=True,installed_binding=True,installed_NAS_URI_verification=False,source_shim_changed=False,deleted=0,launched=False)))
'''
result=source(code,'SIDECARS=');save('sidecars.json',result)
print(json.dumps(dict(white_files=metadata['total_files'],white_bytes=metadata['total_bytes'],scenes=len(result['result']),installed_binding=True,NAS_fullhash=False,source_shim_changed=False,deleted=0,launched=False)),flush=True)
