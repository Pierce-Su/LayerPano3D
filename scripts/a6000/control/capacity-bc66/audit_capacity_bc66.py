"""Read-only audit of the new bc66 natural capacity boundary."""
import contextlib,io,json,sys
from pathlib import Path
import capacity_v2_audit as prior
from capacity_v2_prepare import source
from execute_capacity import WHITE_CODE
from direct_inspect import white
from deploy_direct import pack
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'capacity-bc66'
if len(sys.argv)>1:
 assert sys.argv[1]=='final'
 OUT=OUT/'final'
OUT.mkdir(exist_ok=True,parents=True)
identity='bc66d1e12552927a922105d531577aff404abdd08ae4d718cd2f61fc5a1bad77'
code=prior.CODE.replace(prior.IDENTITY,identity).replace("'fault-driver-exit-'","'capacity-driver-exit-'").replace("control/fault0568-v1/plan.json","control/capacity0150-v1/plan.json")
code=code.replace("root/'control/fault0568-v1/archive.json'","root/'control/capacity0150-v1/archive.json'")
data=source(code,'CAPACITY=')
assert data['state']['index']==647 and data['state']['stage']=='gs'
assert len(data['state']['completed'])==45 and len(data['state']['pending'])==22
assert not any(p['job'] or p['launch_intent'] for r in data['scenes'] if r['index']!=568 for p in r['partials'])
assert not any(r['partials'] for r in data['scenes'] if r['index']==647)
old=json.loads((ROOT/'capacity-v2/source-boundary.json').read_text())
assert data['failed_inventory']==old['failed_inventory']
(OUT/'source-boundary.json').write_text(json.dumps(data,indent=2))
with contextlib.redirect_stdout(io.StringIO()): raw=white(pack(prior.main.__globals__['W'] and f'''from pathlib import Path
import json,time,hashlib
r=Path({prior.W!r});s=json.loads((r/'queue-state.json').read_text());o=json.loads((r/'queue-owner.json').read_text());p=Path('/proc')/str(o['pid'])/'cmdline'
print('WHITE='+json.dumps(dict(utc=time.time(),state=s,owner=o,argv=p.read_bytes().replace(b'\\0',b' ').decode() if p.exists() else None,exit=json.loads((r/'queue-exit.json').read_text()) if (r/'queue-exit.json').exists() else None,worker_sha256=hashlib.sha256((r/'campaign_backup.py').read_bytes()).hexdigest(),mutation=False)))
'''))
w=json.loads(next(x[6:] for x in raw.splitlines() if x.startswith('WHITE=')))
assert w['owner']['pid']==3244935 and w['argv'] and w['exit'] is None
(OUT/'white-boundary.json').write_text(json.dumps(w,indent=2))
with contextlib.redirect_stdout(io.StringIO()): raw=white(pack(WHITE_CODE))
proof=json.loads(next(x[6:] for x in raw.splitlines() if x.startswith('WHITE=')))
assert proof['catalog']['identity']==identity and 627 in proof['catalog']['completed'] and len(proof['catalog']['completed'])==45
(OUT/'white-credential-catalog.json').write_text(json.dumps(proof,indent=2))
print(json.dumps(dict(state=data['state'],exit=data['exit'],free_bytes=data['free_bytes'],shortfall=data['budget_shortfall'],models=data['models'],compute=data['compute'],gpu=data['gpu'],batch_lock=data['batch_lock_available'],failed_unchanged=True,white_pid=w['owner']['pid'],white_status=w['state']['status'],white_accepted=len(w['state']['verified'])+len(w['state']['skipped_prior_verified']),mixed0627_real_catalog_verified=True,repo_head=data['repo_head'],repo_diff=data['repo_diff']),indent=2))
