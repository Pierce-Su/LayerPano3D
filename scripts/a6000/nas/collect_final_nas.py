"""Final independent NAS path/size/SHA evidence; only after controller exit0."""
import json
from pathlib import Path
from direct_inspect import white
from deploy_direct import W,pack
ROOT=Path(__file__).resolve().parent
code=f'''import datetime as dt,hashlib,json,sys,time,fcntl
from pathlib import Path
r=Path({W!r});sys.path.insert(0,str(r))
from nas_stream import safe_path,digest,encode
with (r/'writer.lock').open('a') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert json.loads((r/'exit.json').read_text())['exit']==0
 result=json.loads((r/'result.json').read_text())
 assert result['status']=='verified' and result['all_destination_size_sha256'] and result['all_source_stable_sha256']
 entries=json.loads((r/'manifest.json').read_text())
 assert len(entries)==1189 and hashlib.sha256(encode(entries)).hexdigest()==result['manifest_sha256']
 started=time.monotonic();utc=dt.datetime.now(dt.timezone.utc).isoformat();verified=[]
 dest=r.parents[2];seen=set()
 for e in entries:
  rel=e['destination_relative'];assert rel not in seen;seen.add(rel)
  p=safe_path(dest/rel);size=p.stat().st_size;sha=digest(p)
  assert size==e['bytes'] and sha==e['sha256'],rel
  verified.append(dict(destination_relative=rel,bytes=size,sha256=sha))
 assert {{e['destination_relative'] for e in verified}}=={{e['destination_relative'] for e in entries}}
 receipt=dict(status='verified',files=len(verified),bytes=sum(e['bytes'] for e in verified),entries=verified,
  started_utc=utc,ended_utc=dt.datetime.now(dt.timezone.utc).isoformat(),seconds=time.monotonic()-started,
  original_manifest_sha256=result['manifest_sha256'],controller_result=result,all_relativepath_size_sha256_equal=True,
  cleanup_performed=False,key_revocation_pending=True)
 p=r/'destination-verified-manifest.json'
 assert not p.exists(),'already collected; read receipt before retry'
 with p.open('x') as f:json.dump(receipt,f,indent=2)
 print('FINAL_MANIFEST='+json.dumps(receipt))
'''
out=white(pack(code),timeout=600)
data=json.loads(next(s.removeprefix('FINAL_MANIFEST=') for s in out.splitlines() if s.startswith('FINAL_MANIFEST=')))
expected=json.loads((ROOT/'nas-layout-and-sample-manifest.json').read_text())['sample_files']
assert data['entries']==[{k:e[k] for k in ('destination_relative','bytes','sha256')} for e in expected]
(ROOT/'nas0003-final-verified-manifest.json').write_text(json.dumps(data,indent=2)+'\n')
print('LOCAL_EXPECTED1189_EXACT_MATCH',data['files'],data['bytes'],data['seconds'])
