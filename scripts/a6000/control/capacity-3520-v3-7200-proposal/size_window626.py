"""Size bound from actual accepted metadata. No simulated proof is persisted."""
import contextlib,io,json
from pathlib import Path
from capacity_v2_prepare import W
from direct_inspect import white
from deploy_direct import pack
R=Path(__file__).resolve().parent
p=json.loads((R/'capacity-3520-v3-7200/plan.json').read_text())
code=f'''from pathlib import Path
import json,time
root=Path({W!r});responses={{}};identities={{}}
for key,pin in {p['offload_manifests']!r}.items():
 scene=root/'scenes'/('index_%04d'%int(key));entries=json.loads((scene/'manifest.json').read_text());acceptance=json.loads((scene/'acceptance.json').read_text())
 responses[pin]=dict(protocol='nas-hash/v1',manifest_sha256=pin,acceptance=acceptance,entries=[{{k:e[k] for k in ['destination_relative','bytes','sha256']}} for e in entries])
 identities[pin]={{e['destination_relative']:[18446744073709551615]*5 for e in entries}}
# Reserve 16KiB for request/timestamps/receipt/scalars; only scalar sizing is
# returned. These placeholder stats are NOT saved or presented as NAS proof.
upper=len(json.dumps(dict(responses=responses,stat_identities=identities)).encode())+16384
assert upper<=8000000,'Aggregate bound insufficient: fail BEFORE collector'
print('SIZE='+json.dumps(dict(utc=time.time(),files=sum(len(r['entries']) for r in responses.values()),metadata_stat_upper_bytes=upper,aggregate_limit=8000000,scalar_reserve_bytes=16384,stat_integer_width=20,NAS_hash_proof=False)))
'''
with contextlib.redirect_stdout(io.StringIO()):raw=white(pack(code),timeout=180)
x=json.loads(next(line[5:] for line in raw.splitlines() if line.startswith('SIZE=')))
with (R/'window626-size-bound.json').open('x') as f:json.dump(x,f,indent=2)
print(json.dumps(x,indent=2))
