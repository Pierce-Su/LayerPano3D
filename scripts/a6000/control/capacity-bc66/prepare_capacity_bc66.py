"""Local-only bc66 successor package and in-memory source preflight."""
import contextlib,copy,hashlib,io,json,secrets,shlex,subprocess,sys,time
from pathlib import Path
from capacity_v2_prepare import source,bootstrap,WHITE,W,S,NS,CODE
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'capacity-bc66';REPO=ROOT/'offload-repo'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(name,data):
 p=OUT/name
 with p.open('x') as f:json.dump(data,f,indent=2,sort_keys=True)
 return sha(p)
a=json.loads((OUT/'source-boundary.json').read_text());old=a['plan'];root=old['output'];base=root+'/control/capacity-bc66-v1'
raw=json.loads((OUT/'exact-candidates-source.json').read_text());nas=json.loads((OUT/'nas-full-hashes.json').read_text());manifests=json.loads((OUT/'source-manifests.json').read_text())
assert raw['state']==a['state'] and len(raw['scenes'])==10
head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip()
assert subprocess.check_output(['git','ls-remote','origin','refs/heads/capacity-bc66-t_07c283e2'],cwd=REPO,text=True).split()[0]==head
assert not subprocess.check_output(['git','diff','HEAD','--binary'],cwd=REPO)
controls={str(Path(row['scene']).relative_to(root)/rel):v['sha256'] for row in a['scenes'] for rel,v in row['controls'].items()}
for p,v in a['files'].items():
 if p not in (root+'/state.json',root+'/pause.json'):controls[str(Path(p).relative_to(root))]=v['sha256']
pins=dict(old['offload_manifests']);pins.update({k:v['pin'] for k,v in manifests.items()})
exitrel='control/capacity-driver-exit-'+a['state']['identity']+'.json'
archive=dict(plan=old,state=a['state'],exit=a['exit'],retained_controls=controls,predecessor_exit=exitrel,offload_manifests=pins,
             pending_stage_prefix={str(row['index']):[p.split('/')[0].split('_',2)[2] for p in row['receipts']] for row in a['scenes'] if row['index'] in a['state']['pending'] and row['receipts']},source_capture_utc=a['utc'],original_evidence_files=a['files'])
ah=save('archive.json',archive)
plan=copy.deepcopy(old);plan.update(resume_identity=a['state']['identity'],predecessor_exit=exitrel,runtime_repo=base+'/runtime',runtime_commit=head,
 capacity_continuation=dict(schema='serial-capacity/v1',archive=base+'/archive.json',archive_sha256=ah,completed=a['state']['completed'],pending=a['state']['pending'],failed=a['state']['failed']),
 offload_manifests=pins,offload_remote=dict(transport='boundary-snapshot',namespace=NS,nonce=secrets.token_hex(32),launch_id=secrets.token_hex(32),snapshot=base+'/snapshot.json'))
plan['code_sha256']['scripts/a6000/serial_capacity.py']=sha(CODE/'serial_capacity.py')
for rel in plan['code_sha256']:plan['code_sha256'][rel]=sha(REPO/rel)
identity=hashlib.sha256(json.dumps(plan,sort_keys=True).encode()).hexdigest();save('plan.json',plan)
# Review proof only. Fresh final attestation must be collected again AFTER staging
# and immediately before exact cleanup/one-shot launch if separately authorized.
sys.path.insert(0,str(CODE));import offload_boundary as boundary
now=time.time();request=dict(protocol=boundary.PROTOCOL,nonce=plan['offload_remote']['nonce'],launch_id=plan['offload_remote']['launch_id'],plan_identity=identity,issued=now-1,expires=now+850,manifests=list(pins.values()))
server=dict(control_root=W,data_root='/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D',manifests={pin:dict(manifest='scenes/index_%04d/manifest.json'%int(k),acceptance='scenes/index_%04d/acceptance.json'%int(k)) for k,pin in pins.items()})
whitecode=bootstrap(('offload_remote','offload_boundary'))+f'''import offload_boundary as boundary
print(json.dumps(boundary.attest(json.load(sys.stdin),{server!r})))
'''
snapshot=boundary.collect(WHITE+['/usr/bin/python3 -c '+shlex.quote(whitecode)],request,timeout=850)
save('plan-bound-nas-snapshot.json',snapshot)
names=('native_pilot','native_batch','compact_storage','offload_remote','offload_boundary','fault_continuation','capacity_continuation','serial_capacity','offload_storage')
code=bootstrap(names)+f'''from pathlib import Path
import json,hashlib,fcntl,time,shutil
import native_pilot as n,native_batch as b,capacity_continuation as cap,compact_storage as c,offload_storage as off,offload_boundary as boundary
root=Path({root!r});plan={plan!r};archive={archive!r};identity={identity!r};snapshot={snapshot!r};manifests={manifests!r};previous_candidates={raw['scenes']!r}
h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 before={{str(p):h(p) for p in [root/'state.json',root/'pause.json',root/{exitrel!r}]}}
 complete,pending=cap.preflight(root,plan,archive)
 assert len(complete)==45 and len(pending)==22 and pending[0]==647
 catalog=cap.catalog_data(root,plan,identity,archive)
 config=dict(plan['offload_remote'],plan_identity=identity,manifest_pins=list(plan['offload_manifests'].values()))
 records={{}};exports={{}};proofs={{}};pending_proofs=[]
 for row in plan['scenes']:
  index=row['index'];key=str(index)
  if index in pending:
   for i,name in enumerate(n.STAGES):
    stage=Path(row['scene'])/('stage_%d_%s'%(i+2,name))
    if not stage.exists():break
    receipt=json.loads((stage/'receipt.json').read_text());assert receipt['identity']==archive['state']['identity'] and receipt['exit']==0
    for info in c.logical(stage).values():c.stable(c.safe(stage.parent,info['canonical']),info['sha256'])
    pending_proofs.append(dict(index=index,stage=name))
  if key not in plan['offload_manifests']:continue
  assert n.sha(row['source'])==row['identity']['source_sha256']
  scene=Path(row['scene']);pin=plan['offload_manifests'][key]
  if key=='5':record,entries=off.load_record(scene)
  else:
   entries=manifests[key]['entries'];acceptance=snapshot['responses'][pin]['acceptance']
   for e in entries:off.checked(off.regular(scene,str(Path(e['source']).relative_to(scene))),e['bytes'],e['sha256'])
   record=off.build_record(scene,entries,acceptance,{NS!r})
   assert not (scene/'.storage/offload.json').exists()
  export=off.preflight_proposal(scene,row,plan,identity,n.STAGES,record,entries,config,snapshot,archive)
  for info in export.values():
   try:off.require_local(info)
   except RuntimeError:pass
   else:raise RuntimeError('Unexpected local consumer')
  records[key]=record;exports[key]=export
  proofs[key]=dict(files=len(entries),bytes=sum(e['bytes'] for e in entries),logical_uri_count=len(export),installed_sidecar=key=='5',manifest_pin=pin)
 after={{p:h(p) for p in before}};assert before==after
 free=shutil.disk_usage(root).free
 print('PROPOSAL='+json.dumps(dict(utc=time.time(),identity=identity,completed=complete,pending=pending,failed=archive['state']['failed'],catalog=catalog,records=records,exports=exports,proofs=proofs,pending_verified=pending_proofs,free_bytes=free,required_gs_bytes=plan['reserve_bytes']+plan['growth_bytes']['gs'],before_after_controls=before,remote_writes=False,installed_new_runtime=False,installed_new_sidecars=False,launched=False)))
'''
e=source(code,'PROPOSAL=');save('source-preflight.json',e)
files=[entry for v in raw['scenes'].values() for entry in v['remove']]
assert len({entry['source'] for entry in files})==len(files)
candidate=dict(approved=False,status='REVIEW ONLY, no deployment/cleanup/restart GO',plan_identity=identity,runtime_commit=head,predecessor=plan['resume_identity'],indices=[int(k) for k in raw['scenes']],manifest_pins={k:v['pin'] for k,v in raw['scenes'].items()},files=files,reclaimable_bytes=sum(x['bytes'] for x in files),scenes=raw['scenes'],required='Separate exactlist/version GO, immutable staging+readback, original-white-credential compatibility, fresh full all11manifest NAS attestation <=900s, source exact sizeSHA/FD/KEEP/dependency recheck, fsync perentry ledger, retained pathset+SHA/URI proof, actual admission, one new owner only')
save('exact-cleanup-candidate.json',candidate)
for key,record in e['records'].items():
 if key=='5':continue
 save('scene-'+key+'-offload.json',record);save('scene-'+key+'-manifest.json',manifests[key]['entries'])
backup=json.loads((ROOT/'capacity-v2/backup-config.json').read_text());backup.update(identity=identity,plan=base+'/plan.json');save('backup-config.json',backup)
# Pinned candidate source-only shim; not deployed here.
shim='import hashlib,sys\nfrom pathlib import Path\nif sys.argv[1:]!=["source"]:raise SystemExit("source-only endpoint")\nruntime=Path('+repr(plan['runtime_repo'])+')\nif hashlib.sha256((runtime/"scripts/a6000/backup_capacity_source.py").read_bytes()).hexdigest()!='+repr(sha(CODE/'backup_capacity_source.py'))+':raise RuntimeError("Source adapter changed")\nsys.path.insert(0,str(runtime/"scripts/a6000"))\nfrom backup_capacity_source import serve\nserve('+repr(base+'/backup-config.json')+')\n'
(OUT/'source-shim.py').write_text(shim)
deployment=dict(approved=False,status='PREPARED ONLY',commit=head,identity=identity,base=base,runtime=plan['runtime_repo'],plan_remote=base+'/plan.json',snapshot_remote=plan['offload_remote']['snapshot'],argv=['/workspace/layerpano3d-a6000/venv/bin/python','-u',plan['runtime_repo']+'/scripts/a6000/native_compact.py',root,identity,base+'/plan.json'],exit_path=root+'/control/capacity-driver-exit-'+identity+'.json',backup_owner_unchanged=3244935,source_entrypoint=S+'/campaign_backup.py',candidate_sha256=sha(OUT/'exact-cleanup-candidate.json'),candidate_files=len(files),candidate_bytes=candidate['reclaimable_bytes'],free_snapshot=e['free_bytes'],required_gs=e['required_gs_bytes'],shortfall=max(0,e['required_gs_bytes']-e['free_bytes']),projected_after=e['free_bytes']+candidate['reclaimable_bytes'],projected_margin=e['free_bytes']+candidate['reclaimable_bytes']-e['required_gs_bytes'],no_all22_guarantee=True,snapshot_expires=request['expires'],installed_proof=False)
save('deployment.json',deployment)
print(json.dumps(deployment,indent=2))
