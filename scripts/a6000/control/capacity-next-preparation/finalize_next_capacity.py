"""Validate and package read-only preparation. No deployment."""
import json,hashlib,zipfile,shutil
from pathlib import Path
R=Path(__file__).resolve().parent;O=R/'capacity-next-preparation'
a=json.loads((O/'source-inventory.json').read_text());c=json.loads((O/'exact-cleanup-candidate.json').read_text());b=c['budget'];indices=c['indices']
rows=[json.loads((O/('verified-scene-'+str(i)+'.json')).read_text()) for i in indices]
assert len(rows)==31 and len({r['index'] for r in rows})==31
assert all(r['source']['files']==r['nas']['files'] and r['source']['bytes']==r['nas']['bytes'] and r['manifest']['pin']==r['nas']['pin'] for r in rows)
assert sum(e['bytes'] for e in c['files'])==c['bytes']==140587295926
assert len(c['files'])==len({e['source'] for e in c['files']})==8122
assert b['free_snapshot_bytes']+c['bytes']>=b['required_bytes']
ordered=sorted((v['reclaimable_bytes'] for k,v in a['scenes'].items() if int(k) in indices),reverse=True)
assert b['free_snapshot_bytes']+sum(ordered[:-1])<b['required_bytes']
latest=json.loads((R/'transport616-source-1797237784344810613.json').read_text())
summary=dict(task='t_07c283e2',campaign_complete=False,status='READ-ONLY PREPARATION; cleanup/launch HOLD',candidate_scenes=len(rows),candidate_payload_files=len(c['files']),candidate_payload_bytes=c['bytes'],source_and_NAS_verified_files=sum(r['nas']['files'] for r in rows),source_and_NAS_verified_bytes=sum(r['nas']['bytes'] for r in rows),retained_controls=sum(len(r['manifest']['controls']) for r in rows),retained_payload_files=sum(len(r['manifest']['preserve_payload']) for r in rows),retained_readonly_fds=sum(len(r['source']['fds']) for r in rows),candidate_open_fds=0,external_dependencies=0,KEEP_markers=0,budget=b,latest=dict(utc=latest['utc'],state=latest['state'],driver_exit=latest['driver_exit'],free_bytes=latest['free_bytes'],gpu=latest['gpu']),remote_mutations=0,notes=['Full NAS hashes are preparation-only, not fresh bound deletion proof.','Budget minimum applies to initial14pending snapshot; boundary must recompute actual remaining, free and observed maxima.','All-stage sum guard budget460971566080B infeasible even all eligible; observed1.5x estimate+32GiB transient+10GB reserve is not a hard bound.','Read-only TensorBoard FDs only reference preserved event files.','Initial terminal420s/360s timeout interrupted local read-only collector; checkpointed scene records resumed without any workload replay.','Next natural75 requires serial archive/plan and exact approval; no running runtime edits.'])
(O/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True))
files=[p for p in O.iterdir() if p.is_file()]+[R/'prepare_next_capacity.py',R/'verify_next_capacity.py',R/'finalize_next_capacity.py',R/'capacity-next-live.log']
inventory={p.name:dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in files}
manifest=json.dumps(inventory,indent=2,sort_keys=True)
z=R/'capacity-next-preparation.zip'
with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED) as f:
 for p in files:f.write(p,p.name)
 f.writestr('INVENTORY.json',manifest)
with zipfile.ZipFile(z) as f:
 assert f.testzip() is None
 for name,v in inventory.items():
  data=f.read(name);assert len(data)==v['bytes'] and hashlib.sha256(data).hexdigest()==v['sha256']
repo=R/'offload-repo/scripts/a6000/control/capacity-next-preparation';repo.mkdir(parents=True,exist_ok=True)
for p in [R/'prepare_next_capacity.py',R/'verify_next_capacity.py',R/'finalize_next_capacity.py',O/'summary.json']:shutil.copy2(p,repo/p.name)
(repo/'INVENTORY.json').write_text(manifest)
print(json.dumps(dict(summary=summary,zip=str(z),zip_bytes=z.stat().st_size,zip_sha256=hashlib.sha256(z.read_bytes()).hexdigest(),inventory_files=len(inventory),validation='PASS'),indent=2))
