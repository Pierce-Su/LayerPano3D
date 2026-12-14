"""Boundary-bound subset ONLY from accepted31, remote read-only metadata."""
import json,hashlib,contextlib,io
from pathlib import Path
from capacity_v2_prepare import source,W,S
from direct_inspect import white
from deploy_direct import pack
R=Path(__file__).resolve().parent;O=R/'capacity-3520'
a=json.loads((O/'source-boundary.json').read_text());reviewed=json.loads((R/'capacity-next-preparation/exact-cleanup-candidate.json').read_text())
code=f'''from pathlib import Path
import json,hashlib,shutil,time
r=Path({a['plan']['output']!r});s=json.loads((r/'state.json').read_text());assert s=={a['state']!r}
rows={{}}
for i in s['completed']:
 p=Path({S!r})/'scenes'/('index_%04d'%i)/'manifest.json'
 if i==3:
  assert not p.exists(), 'prior0003 uses separate accepted backup namespace'
  continue
 assert p.exists(),str(p)
 entries=json.loads(p.read_text());payload=[e for e in entries if 'payload' in Path(e['source']).parts];preserve=[e for e in payload if 'events.out.tfevents' in Path(e['source']).name or Path(e['source']).suffix in ('.log','.txt')];remove=[e for e in payload if e not in preserve]
 rows[str(i)]=dict(entries=entries,pin=hashlib.sha256(json.dumps(entries,sort_keys=True,separators=(',',':')).encode()).hexdigest(),remove=remove,preserve_payload=preserve,controls=[e for e in entries if e not in payload],reclaimable_bytes=sum(e['bytes'] for e in remove),scene_bytes=sum(e['bytes'] for e in entries),offloaded=(r/'LayerPano3D/photorealistic'/('index_%04d'%i)/'.storage/offload.json').exists())
print('INVENTORY='+json.dumps(dict(utc=time.time(),state=s,free_bytes=shutil.disk_usage(r).free,scenes=rows,mutation=False)))
'''
x=source(code,'INVENTORY=');(O/'source-inventory.json').write_text(json.dumps(x,indent=2))
w=json.loads((O/'white-boundary.json').read_text());accepted=set(w['state']['verified']+w['state']['skipped_prior_verified'])
assert set(reviewed['indices'])<=accepted
rows=x['scenes']
for i in reviewed['indices']:
 k=str(i);assert rows[k]['pin']==reviewed['manifest_pins'][k] and not rows[k]['offloaded']
 assert rows[k]['remove']==json.loads((R/'capacity-next-preparation'/('verified-scene-'+k+'.json')).read_text())['manifest']['remove']
max_scene=max(v['scene_bytes'] for v in rows.values());per=(max_scene*3+1)//2
required=len(a['state']['pending'])*per+sum(a['plan']['growth_bytes'].values())+a['plan']['reserve_bytes']
ordered=sorted(reviewed['indices'],key=lambda i:(-rows[str(i)]['reclaimable_bytes'],i));chosen=[];total=0
for i in ordered:
 if x['free_bytes']+total>=required:break
 chosen.append(i);total+=rows[str(i)]['reclaimable_bytes']
assert x['free_bytes']+total>=required and x['free_bytes']+total-rows[str(chosen[-1])]['reclaimable_bytes']<required
budget=dict(max_observed_scene_bytes=max_scene,per_remaining_scene_bytes=per,remaining=len(a['state']['pending']),transient_envelope_bytes=sum(a['plan']['growth_bytes'].values()),reserve_bytes=a['plan']['reserve_bytes'],required_bytes=required,free_snapshot_bytes=x['free_bytes'],indices=chosen,reclaimable_bytes=total,projected_margin_bytes=x['free_bytes']+total-required,minimum_cardinality_within_reviewed31=True,estimate_not_guarantee=True)
(O/'budget-selection.json').write_text(json.dumps(budget,indent=2));(O/'source-manifests.json').write_text(json.dumps({str(i):rows[str(i)] for i in chosen},indent=2))
print(json.dumps(budget,indent=2))
