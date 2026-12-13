"""Archive small immutable recipe/launch controls, never bulk or secrets."""
import hashlib
import json
from pathlib import Path
from remote import py
from direct_inspect import white
from deploy_direct import pack
from deploy_campaign_backup import W,S,ROOT
batch='/workspace/outputs/layerpano3d-vvt-batch70-65255216'
code=f'''from pathlib import Path
import json,hashlib
b=Path({batch!r});out={{}}
for rel in ['plan.json','control/compact-plan.json','control/compact-launch.json']:
 p=b/rel;raw=p.read_bytes();assert len(raw)<2000000
 out[rel]=dict(source=p.as_uri(),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),text=raw.decode())
s=Path({S!r})
print('PROVENANCE='+json.dumps(dict(files=out,code_hashes={{n:hashlib.sha256((s/n).read_bytes()).hexdigest() for n in ['campaign_backup.py','direct_pull.py','nas_stream.py','compact_storage.py']}})))
'''
out=py(pack(code))
data=json.loads(next(l.removeprefix('PROVENANCE=') for l in out.splitlines() if l.startswith('PROVENANCE=')))
(ROOT/'campaign-source-provenance.json').write_text(json.dumps(data,indent=2))
white(pack(f'''from pathlib import Path
import json,hashlib
root=Path({W!r});data={data!r};r=root/'source-provenance';r.mkdir(exist_ok=True)
for rel,e in data['files'].items():
 p=r/rel;p.parent.mkdir(parents=True,exist_ok=True);raw=e['text'].encode()
 assert hashlib.sha256(raw).hexdigest()==e['sha256'] and len(raw)==e['bytes']
 if p.exists():assert p.read_bytes()==raw
 else:
  with p.open('xb') as f:f.write(raw)
for name,h in data['code_hashes'].items():
 assert hashlib.sha256((root/name).read_bytes()).hexdigest()==h
meta={{rel:{{k:v for k,v in e.items() if k!='text'}} for rel,e in data['files'].items()}}
(r/'source-uri-sha256.json').write_text(json.dumps(dict(files=meta,code_hashes=data['code_hashes']),indent=2))
print('ARCHIVED='+json.dumps(dict(files=meta,code_hashes=data['code_hashes'])))
'''))
# Independent second readback, not just trust write success.
white(pack(f'''from pathlib import Path
import json,hashlib
r=Path({W!r})/'source-provenance';meta=json.loads((r/'source-uri-sha256.json').read_text())
for rel,e in meta['files'].items():
 p=r/rel;assert p.stat().st_size==e['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==e['sha256']
print(json.dumps(dict(independent_provenance_readback=True,files=len(meta['files']))))
'''))
