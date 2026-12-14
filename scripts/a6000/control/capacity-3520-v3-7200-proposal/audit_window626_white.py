"""Read-only white owner/metadata/process/stat-API audit. NOT NAS hash proof."""
import contextlib
import io
import json
from pathlib import Path
from capacity_v2_prepare import W
from direct_inspect import white
from deploy_direct import pack
R=Path(__file__).resolve().parent
D=R/'capacity-3520-v3-7200'
p=json.loads((D/'plan.json').read_text())
code=f'''from pathlib import Path
import json,hashlib,time,os,sys
root=Path({W!r});sys.path.insert(0,str(root));import campaign_backup as worker
owner=json.loads((root/'queue-owner.json').read_text());assert owner['pid']==3244935
argv=(Path('/proc')/str(owner['pid'])/'cmdline').read_bytes().replace(b'\\0',b' ').decode();assert 'campaign_backup.py worker' in argv
assert not (root/'queue-exit.json').exists()
rows=[];processes=[]
for key,pin in {p['offload_manifests']!r}.items():
 scene=root/'scenes'/('index_%04d'%int(key));entries=json.loads((scene/'manifest.json').read_text());acceptance=json.loads((scene/'acceptance.json').read_text())
 assert hashlib.sha256(json.dumps(entries,sort_keys=True,separators=(',',':')).encode()).hexdigest()==pin
 assert acceptance['manifest_sha256']==pin and acceptance['status']=='verified' and acceptance['source_verified'] and acceptance['independent_destination_readback']
 assert acceptance['files']==len(entries) and acceptance['bytes']==sum(e['bytes'] for e in entries)
 q=Path('/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D')/entries[0]['destination_relative'];st=q.stat()
 fields={{name:getattr(st,name) for name in ['st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns']}}
 assert all(type(v) is int for v in fields.values())
 rows.append(dict(index=int(key),pin=pin,files=len(entries),bytes=sum(e['bytes'] for e in entries),sampled_stat_fields=fields))
for proc in Path('/proc').glob('[0-9]*'):
 try:
  args=(proc/'cmdline').read_bytes().split(b'\\0')
  if not args or b'python' not in args[0] or b'-c' not in args:continue
  body=args[args.index(b'-c')+1]
  if b'boundary.attest(json.load(sys.stdin)' in body or b'campaign.stability(payload' in body:
   processes.append(int(proc.name))
 except (OSError,IndexError):pass
assert not processes,'Existing collector: do not add another'
catalog=worker.query(root,dict(mode='catalog'));assert len(catalog['completed'])==56 and 568 not in catalog['completed']
print('AUDIT='+json.dumps(dict(utc=time.time(),owner=owner,catalog=catalog,rows=rows,files=sum(r['files'] for r in rows),bytes=sum(r['bytes'] for r in rows),hash_processes=processes,all_stat_fields_supported_in38samples=True,full_NAS_sizeSHA=False,remote_mutations=0,signals=0)))
'''
with contextlib.redirect_stdout(io.StringIO()):raw=white(pack(code),timeout=180)
x=json.loads(next(line[len('AUDIT='):] for line in raw.splitlines() if line.startswith('AUDIT=')))
with (R/'window626-white-audit.json').open('x') as f:json.dump(x,f,indent=2,sort_keys=True)
print(json.dumps(dict(utc=x['utc'],owner=x['owner'],files=x['files'],bytes=x['bytes'],hash_processes=x['hash_processes'],stat_samples=38,full_NAS_sizeSHA=False,remote_mutations=0),indent=2))
