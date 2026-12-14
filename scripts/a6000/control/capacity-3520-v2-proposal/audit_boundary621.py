"""Read-only new3520 boundary audit; no remote mutations."""
import contextlib,io,json
from pathlib import Path
import capacity_v2_audit as prior
from capacity_v2_prepare import source,W
from direct_inspect import white
from deploy_direct import pack
R=Path(__file__).resolve().parent;O=R/'capacity-3520';O.mkdir(exist_ok=True)
identity='352032b855f2011308f237de668036cfad8da481dd5454807d4bbb7f7049f69c'
code=prior.CODE.replace(prior.IDENTITY,identity).replace("'fault-driver-exit-'","'capacity-driver-exit-'").replace('control/fault0568-v1/','control/capacity-bc66-v1/')
a=source(code,'CAPACITY=')
assert a['state']['pid']==106935 and a['state']['index']==833 and a['state']['stage']=='gs'
assert len(a['state']['completed'])==56 and len(a['state']['pending'])==11
assert not any(p['job'] or p['launch_intent'] for r in a['scenes'] if r['index']!=568 for p in r['partials'])
assert not any(r['partials'] for r in a['scenes'] if r['index']==833)
old=json.loads((R/'capacity-bc66/source-boundary.json').read_text());assert a['failed_inventory']==old['failed_inventory']
(O/'source-boundary.json').write_text(json.dumps(a,indent=2))
code=f'''from pathlib import Path
import json,sys,time,hashlib
r=Path({W!r});sys.path.insert(0,str(r));import campaign_backup as b
s=json.loads((r/'queue-state.json').read_text());o=json.loads((r/'queue-owner.json').read_text());p=Path('/proc')/str(o['pid'])/'cmdline'
assert o['pid']==3244935 and p.exists() and not (r/'queue-exit.json').exists()
c=b.query(r,dict(mode='catalog'));assert c['identity']=={identity!r} and 568 not in c['completed'] and len(c['completed'])==56
print('WHITE='+json.dumps(dict(utc=time.time(),state=s,owner=o,argv=p.read_bytes().replace(b'\\0',b' ').decode(),catalog=c,worker_sha256=hashlib.sha256((r/'campaign_backup.py').read_bytes()).hexdigest(),mutation=False)))
'''
with contextlib.redirect_stdout(io.StringIO()):raw=white(pack(code),timeout=240)
w=json.loads(next(l[6:] for l in raw.splitlines() if l.startswith('WHITE=')))
(O/'white-boundary.json').write_text(json.dumps(w,indent=2))
print(json.dumps(dict(state=a['state'],exit=a['exit'],free_bytes=a['free_bytes'],models=a['models'],gpu=a['gpu'],compute=a['compute'],lock=a['batch_lock_available'],failed_unchanged=True,preserved0833=next(r for r in a['scenes'] if r['index']==833),white=w,agents=a['agents']),indent=2))
