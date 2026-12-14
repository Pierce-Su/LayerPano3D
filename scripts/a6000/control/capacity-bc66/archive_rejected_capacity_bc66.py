"""Preserve rejected local metadata version; no remote operations."""
from pathlib import Path
import hashlib,json
r=Path(__file__).resolve().parent/'capacity-bc66';a=r/'rejected-6d41ed5';a.mkdir(exist_ok=False)
records={}
for name in ('archive.json','plan.json','plan-bound-nas-snapshot.json'):
 p=r/name;records[name]=hashlib.sha256(p.read_bytes()).hexdigest();p.rename(a/name)
(a/'rejection.json').write_text(json.dumps(dict(reason='Read-only source preflight rejected ancestral derived storage-index hash after legitimate0627 migration. No remote changes. Fixed by exact fresh pointer/migration binding and actual-migration CPU fixture in70654f9.',hashes=records),indent=2))
print(json.dumps(records,indent=2))
