import json,sys
from pathlib import Path
R=Path(__file__).resolve().parent;O=R/'capacity-3520';p=json.loads((O/'plan.json').read_text());inv=json.loads((O/'source-inventory.json').read_text())['scenes']
responses={}
for k,pin in p['offload_manifests'].items():
 entries=inv[k]['entries']
 responses[pin]=dict(protocol='nas-hash/v1',manifest_sha256=pin,acceptance={},entries=[dict(destination_relative=e['destination_relative'],bytes=e['bytes'],sha256=e['sha256']) for e in entries])
minimum=len(json.dumps(dict(responses=responses)).encode())
print(json.dumps(dict(manifests=len(responses),entries=sum(len(r['entries']) for r in responses.values()),response_bytes_lower_bound_without_acceptances=minimum,production_response_limit=2000000,over_limit=minimum>2000000),indent=2))
(O/'transport-size-audit.json').write_text(json.dumps(dict(manifests=len(responses),entries=sum(len(r['entries']) for r in responses.values()),response_bytes_lower_bound_without_acceptances=minimum,production_response_limit=2000000,over_limit=minimum>2000000),indent=2))
