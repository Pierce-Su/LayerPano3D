"""Freeze exact v2 proposal without claiming absent final NAS attestation."""
import copy,hashlib,json,secrets,subprocess,sys
from pathlib import Path
from capacity_v2_prepare import source,bootstrap,CODE,NS
R=Path(__file__).resolve().parent;I=R/'capacity-3520';O=R/'capacity-3520-v2';O.mkdir(exist_ok=True);repo=R/'offload-repo'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(n,v):
 p=O/n
 with p.open('x') as f:json.dump(v,f,indent=2,sort_keys=True)
 return sha(p)
a=json.loads((I/'source-boundary.json').read_text());archive=json.loads((I/'archive.json').read_text());p=json.loads((I/'plan.json').read_text());rows=json.loads((I/'source-manifests.json').read_text());safety=json.loads((I/'source-path-safety.json').read_text());budget=json.loads((I/'budget-selection.json').read_text())
head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip();assert head=='ab57ae5b0560109a594749b3a4d248b553723e5b'
assert subprocess.check_output(['git','ls-remote','origin','refs/heads/capacity-bc66-t_07c283e2'],cwd=repo,text=True).split()[0]==head
base=p['output']+'/control/capacity-3520-v2';p.update(runtime_repo=base+'/runtime',runtime_commit=head)
p['capacity_continuation'].update(archive=base+'/archive.json',archive_sha256=save('archive.json',archive))
p['offload_remote'].update(nonce=secrets.token_hex(32),launch_id=secrets.token_hex(32),snapshot=base+'/snapshot.json')
for rel in p['code_sha256']:p['code_sha256'][rel]=sha(repo/rel)
identity=hashlib.sha256(json.dumps(p,sort_keys=True).encode()).hexdigest();save('plan.json',p)
files=[e for v in rows.values() for e in v['remove']];assert len(files)==len({e['source'] for e in files})==7074
assert sum(e['bytes'] for e in files)==budget['reclaimable_bytes']==124106941107
candidate=dict(approved=False,status='EXACT PROPOSAL ONLY; no cleanup/deploy/launch GO',plan_identity=identity,runtime_commit=head,predecessor=p['resume_identity'],indices=budget['indices'],manifest_pins={k:v['pin'] for k,v in rows.items()},files=files,reclaimable_bytes=sum(e['bytes'] for e in files),preserved_controls=sum(len(v['controls']) for v in rows.values()),preserved_payload=sum(len(v['preserve_payload']) for v in rows.values()),source_safety=safety,budget=budget,requirements='ONE fresh PM exactversion/list staged GO; immutable installed resolver/originalwhite compatibility; fresh full ALL38pin NAS attestation <=900s plus source/KEEP/FD/dependencies under original lock; exact fsync-ledger only; retained pathset/SHA/URI; actual10GBadmission; ONE0833GS successor. This proposal and old prep never authorize deletion.')
ch=save('exact-cleanup-candidate.json',candidate)
save('budget-selection.json',budget);save('source-path-safety.json',safety);save('source-boundary.json',a);save('white-boundary.json',json.loads((I/'white-boundary.json').read_text()));save('source-manifests.json',rows)
code=bootstrap(('native_pilot','native_batch','compact_storage','offload_remote','offload_boundary','fault_continuation','capacity_continuation','serial_capacity','offload_storage'))+f'''from pathlib import Path
import json,time,fcntl,shutil,hashlib
import native_pilot as n,capacity_continuation as cap,compact_storage as c
root=Path({p['output']!r});plan={p!r};archive={archive!r};identity={identity!r}
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 before={{str(q):n.sha(q) for q in [root/'state.json',root/'pause.json',root/plan['predecessor_exit']]}}
 complete,pending=cap.preflight(root,plan,archive);assert len(complete)==56 and len(pending)==11 and pending[0]==833
 catalog=cap.catalog_data(root,plan,identity,archive);proofs=[]
 for row in plan['scenes']:
  if row['index'] not in pending:continue
  assert n.sha(row['source'])==row['identity']['source_sha256']
  for i,name in enumerate(n.STAGES):
   stage=Path(row['scene'])/('stage_%d_%s'%(i+2,name))
   if not stage.exists():break
   receipt=json.loads((stage/'receipt.json').read_text());assert receipt['identity']==archive['state']['identity'] and receipt['exit']==0
   for info in c.logical(stage).values():c.stable(c.safe(stage.parent,info['canonical']),info['sha256'])
   proofs.append(dict(index=row['index'],stage=name))
 assert before=={{q:n.sha(Path(q)) for q in before}}
 print('PREFLIGHT='+json.dumps(dict(utc=time.time(),identity=identity,completed=complete,pending=pending,catalog=catalog,pending_verified=proofs,before_after_controls=before,free_bytes=shutil.disk_usage(root).free,lock=True,metadata_preflight_pass=True,final_NAS_gate_pass=False,installed_runtime=False,mutations=False)))
'''
e=source(code,'PREFLIGHT=');save('source-metadata-preflight.json',e)
d=dict(status='PREPARED ONLY; final NAS fullhash/installed proof REQUIRED after exact GO',approved=False,identity=identity,commit=head,base=base,runtime=p['runtime_repo'],plan_remote=base+'/plan.json',argv=['/workspace/layerpano3d-a6000/venv/bin/python','-u',p['runtime_repo']+'/scripts/a6000/native_compact.py',p['output'],identity,base+'/plan.json'],exit_path=p['output']+'/control/capacity-driver-exit-'+identity+'.json',candidate_sha256=ch,candidate_files=len(files),candidate_bytes=candidate['reclaimable_bytes'],candidate_scenes=len(rows),all_manifest_pins=len(p['offload_manifests']),prior_pins_preserved=True,white_owner_unchanged=3244935,final_NAS_snapshot=None,installed_proof=False,source_metadata_preflight=True,remote_mutations=0)
save('deployment.json',d);print(json.dumps(d,indent=2))
