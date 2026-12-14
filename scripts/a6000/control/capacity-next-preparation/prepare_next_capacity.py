"""Read-only running-queue inventory and minimum-cardinality capacity proposal.
No remote writes, locks, process lifecycle actions, or cleanup authorization.
"""
import contextlib,io,json,time,hashlib
from pathlib import Path
from capacity_v2_prepare import source,W,S
from direct_inspect import white
from deploy_direct import pack
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'capacity-next-preparation'
OUT.mkdir(exist_ok=True)
def save(name,data):
 p=OUT/name
 with p.open('x') as f:json.dump(data,f,sort_keys=True,indent=2)
 return hashlib.sha256(p.read_bytes()).hexdigest()
code=f'''from pathlib import Path
import json,time,os,hashlib,shutil
root=Path('/workspace/outputs/layerpano3d-vvt-batch70-65255216')
s=json.loads((root/'state.json').read_text());plan=json.loads((root/'control/capacity-bc66-v1/plan.json').read_text())
assert s['identity']=='352032b855f2011308f237de668036cfad8da481dd5454807d4bbb7f7049f69c'
rows={{}}
for i in s['completed']:
 scene=root/'LayerPano3D/photorealistic'/('index_%04d'%i)
 if (scene/'.storage/offload.json').exists():continue
 assert not list(scene.glob('.stage_*.partial-*'))
 p=Path({S!r})/'scenes'/scene.name/'manifest.json'
 if not p.exists():continue
 entries=json.loads(p.read_text());pin=hashlib.sha256(json.dumps(entries,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 payload=[e for e in entries if 'payload' in Path(e['source']).parts]
 preserve=[e for e in payload if 'events.out.tfevents' in Path(e['source']).name or Path(e['source']).suffix in ('.log','.txt')]
 remove=[e for e in payload if e not in preserve]
 rows[str(i)]=dict(entries=entries,pin=pin,remove=remove,preserve_payload=preserve,controls=[e for e in entries if e not in payload],reclaimable_bytes=sum(e['bytes'] for e in remove),scene_bytes=sum(e['bytes'] for e in entries))
print('INVENTORY='+json.dumps(dict(utc=time.time(),state=s,free_bytes=shutil.disk_usage(root).free,growth_bytes=plan['growth_bytes'],reserve_bytes=plan['reserve_bytes'],scenes=rows,remote_mutation=False)))
'''
a=source(code,'INVENTORY=');save('source-inventory.json',a)
whitecode=f'''from pathlib import Path
import json,time,hashlib
r=Path({W!r});s=json.loads((r/'queue-state.json').read_text());owner=json.loads((r/'queue-owner.json').read_text())
p=Path('/proc')/str(owner['pid'])/'cmdline';assert owner['pid']==3244935 and p.exists()
assert not (r/'queue-exit.json').exists()
import sys;sys.path.insert(0,str(r));import campaign_backup as backup
catalog=backup.query(r,dict(mode='catalog'))
result={{}}
for k,pin in { {k:v['pin'] for k,v in a['scenes'].items()}!r}.items():
 c=r/'scenes'/('index_%04d'%int(k));ap=c/'acceptance.json'
 if not ap.exists():continue
 acceptance=json.loads(ap.read_text());entries=json.loads((c/'manifest.json').read_text())
 assert backup.query(r,dict(mode='freeze',scene=int(k)))==entries
 assert hashlib.sha256(json.dumps(entries,sort_keys=True,separators=(',',':')).encode()).hexdigest()==pin
 assert acceptance['status']=='verified' and acceptance['manifest_sha256']==pin
 result[k]=dict(pin=pin,acceptance=acceptance)
print('WHITE='+json.dumps(dict(utc=time.time(),state=s,owner=owner,argv=p.read_bytes().replace(b'\\0',b' ').decode(),catalog=catalog,eligible=result,remote_mutation=False)))
'''
with contextlib.redirect_stdout(io.StringIO()):raw=white(pack(whitecode),timeout=240)
w=json.loads(next(l[6:] for l in raw.splitlines() if l.startswith('WHITE=')));save('white-catalog.json',w)
# Full remaining pipeline stage-growth budget is explicit and deliberately
# conservative. If impossible, expose shortfall rather than claim sufficiency.
eligible={k:v for k,v in a['scenes'].items() if k in w['eligible']}
per_scene=sum(a['growth_bytes'].values())
required=len(a['state']['pending'])*per_scene+a['reserve_bytes']
shortfall=max(0,required-a['free_bytes'])
ordered=sorted(eligible,key=lambda k:(-eligible[k]['reclaimable_bytes'],int(k)))
selected=[];reclaim=0
for k in ordered:
 if reclaim>=shortfall:break
 selected.append(k);reclaim+=eligible[k]['reclaimable_bytes']
proposal=dict(status='PREPARATION ONLY; NOT CLEANUP OR LAUNCH AUTHORIZATION',source_identity=a['state']['identity'],pending=a['state']['pending'],growth_bytes=a['growth_bytes'],per_scene_growth_budget_bytes=per_scene,reserve_bytes=a['reserve_bytes'],required_bytes=required,free_snapshot_bytes=a['free_bytes'],shortfall_bytes=shortfall,selection_rule='minimum cardinality via descending reclaimable bytes; deterministic index tie-break',indices=[int(k) for k in selected],reclaimable_bytes=reclaim,projected_margin_bytes=a['free_bytes']+reclaim-required,sufficient=a['free_bytes']+reclaim>=required,eligible_indices=[int(k) for k in ordered],catalog_identity=w['catalog'].get('identity'),requirements='Full selected NAS/source sizeSHA, path safety/KEEP/FD/dependencies, exactlist and sidecars; boundary archive/plan only after natural exit75; fresh all-pin attestation and original lock before exact authorized action; no current remote mutation')
save('budget-selection.json',proposal)
print(json.dumps(proposal,indent=2))
