"""Freeze a local-only0150 capacity package; remote work is read-only."""
import contextlib,hashlib,io,json,secrets,shlex,subprocess,sys,time
from pathlib import Path
from remote import py
from direct_inspect import white,WHITE
from deploy_direct import pack
from deploy_campaign_backup import W,S
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'capacity-v2';REPO=ROOT/'offload-repo';CODE=REPO/'scripts/a6000'
PIN='68f483d64a3fa584125e40f47c0fc6857a0e4c92e390bcd01777cfb0345f5b29'
NS='ssh://white.nycu.edu.tw/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D'
NAMES=('native_pilot','native_batch','compact_storage','offload_remote','offload_boundary','fault_continuation','capacity_continuation','offload_storage')
def save(name,data):
 p=OUT/name
 if p.exists():
  assert json.loads(p.read_text())==data,'Immutable package collision: '+name
  return hashlib.sha256(p.read_bytes()).hexdigest()
 with p.open('x') as f:json.dump(data,f,sort_keys=True,indent=2)
 return hashlib.sha256(p.read_bytes()).hexdigest()
def source(code,prefix):
 # Resolve through canonical helper with unchanged identity/pins; stdin carries
 # only bounded control/code JSON, avoiding argv-size limits and remote writes.
 from types import SimpleNamespace
 sys.path.insert(0,'/home/pierce/vast-ssh-workflow');import vast_ssh as v
 cfg=v.configuration('/home/pierce/.config/vast-ssh/config.json');v.credentials(cfg)
 row=next(r for r in v.query(cfg) if r['id']==65255216 and r['actual_status']=='running')
 host,port=v.endpoint(row)
 argv=v.ssh_argv(cfg,row,SimpleNamespace(interactive=False,command=['python3','-']),host,port)
 result=subprocess.run(argv,input=code,text=True,capture_output=True,timeout=600)
 if result.returncode:
  print(result.stderr);print(result.stdout)
 result.check_returncode();raw=result.stdout
 return json.loads(next(l[len(prefix):] for l in raw.splitlines() if l.startswith(prefix)))
def bootstrap(names):
 texts={n:(CODE/(n+'.py')).read_text() for n in names}
 return '''import types,sys,json
for name,text in %r.items():
 m=types.ModuleType(name);m.__file__='<in-memory-capacity-candidate:'+name+'>';sys.modules[name]=m;exec(compile(text,m.__file__,'exec'),m.__dict__)
'''%texts

def main():
 a=json.loads((OUT/'source-boundary.json').read_text());old=a['plan'];root=old['output'];base=root+'/control/capacity0150-v1'
 head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip()
 assert subprocess.check_output(['git','ls-remote','origin','refs/heads/capacity0150-t_07c283e2'],cwd=REPO,text=True).split()[0]==head
 assert not subprocess.check_output(['git','diff','HEAD','--binary'],cwd=REPO)
 controls={str(Path(row['scene']).relative_to(root)/rel):v['sha256'] for row in a['scenes'] for rel,v in row['controls'].items()}
 for p,v in a['files'].items():
  if p not in (root+'/state.json',root+'/pause.json'):controls[str(Path(p).relative_to(root))]=v['sha256']
 exitrel='control/fault-driver-exit-'+a['state']['identity']+'.json'
 archive=dict(plan=old,state=a['state'],exit=a['exit'],retained_controls=controls,predecessor_exit=exitrel,
              offload_manifests={'5':PIN},pending_stage_prefix={str(row['index']):[p.split('/')[0].split('_',2)[2] for p in row['receipts']] for row in a['scenes'] if row['index'] in a['state']['pending'] and row['receipts']},source_capture_utc=a['utc'],original_evidence_files=a['files'])
 ah=save('archive.json',archive)
 plan=json.loads(json.dumps(old));plan['historical_fault']=plan.pop('fault_continuation')
 plan.update(resume_identity=a['state']['identity'],predecessor_exit=exitrel,
             runtime_repo=base+'/runtime',runtime_commit=head,
             capacity_continuation=dict(archive=base+'/archive.json',archive_sha256=ah,completed=a['state']['completed'],pending=a['state']['pending'],failed=a['state']['failed']),
             offload_manifests={'5':PIN},offload_remote=dict(transport='boundary-snapshot',namespace=NS,nonce=secrets.token_hex(32),launch_id=secrets.token_hex(32),snapshot=base+'/snapshot.json'))
 for n in ('offload_remote','offload_boundary','offload_storage','capacity_continuation','backup_capacity_source'):
  plan['code_sha256']['scripts/a6000/'+n+'.py']=hashlib.sha256((CODE/(n+'.py')).read_bytes()).hexdigest()
 for rel in list(plan['code_sha256']):plan['code_sha256'][rel]=hashlib.sha256((REPO/rel).read_bytes()).hexdigest()
 if (OUT/'plan.json').exists():plan=json.loads((OUT/'plan.json').read_text())
 assert plan['runtime_commit']==head
 identity=hashlib.sha256(json.dumps(plan,sort_keys=True).encode()).hexdigest();save('plan.json',plan)
 now=time.time();request=dict(protocol='controller-preverified-boundary/v1',nonce=plan['offload_remote']['nonce'],launch_id=plan['offload_remote']['launch_id'],plan_identity=identity,issued=now-1,expires=now+600,manifests=[PIN])
 sys.path.insert(0,str(CODE));import offload_boundary as boundary
 whitecode=bootstrap(('offload_remote','offload_boundary'))+f'''from pathlib import Path
r=Path({W!r});server=dict(control_root=str(r),data_root='/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D',manifests={{{PIN!r}:dict(manifest='scenes/index_0005/manifest.json',acceptance='scenes/index_0005/acceptance.json')}})
import offload_boundary as boundary
print(json.dumps(boundary.attest(json.load(sys.stdin),server)))
'''
 snapshot=boundary.collect(WHITE+['/usr/bin/python3 -c '+shlex.quote(whitecode)],request,timeout=600)
 save('white-full-snapshot-'+str(int(now))+'.json',snapshot)
 code=bootstrap(NAMES)+f'''from pathlib import Path
import time,fcntl,hashlib,shutil,subprocess
import native_pilot as n,native_batch as b,compact_storage as c,capacity_continuation as cap,offload_storage as offload,offload_boundary as boundary
root=Path({root!r});plan={plan!r};archive={archive!r};identity={identity!r};snapshot={snapshot!r}
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 before={{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [root/'state.json',root/'pause.json',root/{exitrel!r}]}}
 complete,pending=cap.preflight(root,plan,archive)
 catalog=cap.catalog_data(root,plan,identity,archive)
 scene=root/'LayerPano3D/photorealistic/index_0005'
 entries=json.loads(Path({S+'/scenes/index_0005/manifest.json'!r}).read_text())
 response=snapshot['responses'][{PIN!r}];acceptance=response['acceptance']
 assert offload.manifest_digest(entries)=={PIN!r}
 for e in entries:assert c.stable(Path(e['source']),e['sha256'])['size']==e['bytes']
 record=offload.build_record(scene,entries,acceptance,{NS!r})
 config=dict(plan['offload_remote'],plan_identity=identity,manifest_pins=[{PIN!r}])
 row=next(r for r in plan['scenes'] if r['index']==5)
 assert n.sha(row['source'])==row['identity']['source_sha256']
 export=offload.preflight_proposal(scene,row,plan,identity,n.STAGES,record,entries,config,snapshot,archive)
 local_rejected=0
 for info in export.values():
  try:offload.require_local(info)
  except RuntimeError:local_rejected+=1
 assert local_rejected==len(export)
 pending_verified=[]
 for row in plan['scenes']:
  if row['index'] not in pending:continue
  for i,name in enumerate(n.STAGES):
   stage=Path(row['scene'])/('stage_%d_%s'%(i+2,name))
   if not stage.exists():break
   receipt=json.loads((stage/'receipt.json').read_text())
   assert receipt['identity']==archive['state']['identity'] and receipt['exit']==0
   for info in c.logical(stage).values():c.stable(c.safe(stage.parent,info['canonical']),info['sha256'])
   pending_verified.append(dict(index=row['index'],stage=name))
 fds=[]
 for p in Path('/proc').glob('[0-9]*/fd/*'):
  try:
   target=str(p.readlink())
   if target.startswith(str(scene)+'/'):
    flags=next(l.split()[1] for l in (p.parent.parent/'fdinfo'/p.name).read_text().splitlines() if l.startswith('flags:'))
    fds.append(dict(pid=int(p.parent.parent.name),fd=p.name,target=target,access_mode=int(flags,8)&3))
  except (OSError,StopIteration):pass
 assert all(v['access_mode']==0 for v in fds)
 keep=[]
 for parent in [scene,*scene.parents]:
  if parent==Path('/'):break
  for p in parent.iterdir():
   if 'KEEP' in p.name.upper():keep.append(str(p))
 keep+= [str(p) for p in scene.rglob('*') if 'KEEP' in p.name.upper()]
 assert not keep,keep
 fdpaths={{x['target'] for x in fds}}
 payload=[e for e in entries if 'payload' in Path(e['source']).parts]
 preserve=[e for e in payload if e['source'] in fdpaths or 'events.out.tfevents' in Path(e['source']).name or Path(e['source']).suffix in ('.log','.txt')]
 remove=[e for e in payload if e not in preserve]
 after={{p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in before}};assert after==before
 assert not (scene/'.storage/offload.json').exists()
 free=shutil.disk_usage(root).free;reclaim=sum(e['bytes'] for e in remove);required=plan['reserve_bytes']+plan['growth_bytes']['gs']
 print('PREPARED='+json.dumps(dict(utc=time.time(),identity=identity,record=record,entries=entries,export=export,local_consumers_rejected=local_rejected,source_all_size_sha_verified=True,verified_files=len(entries),verified_bytes=sum(e['bytes'] for e in entries),pending_verified=pending_verified,catalog=catalog,open_fds=fds,keep_markers=keep,remove=remove,preserve_payload=preserve,reclaimable_bytes=reclaim,free_bytes=free,required_gs_bytes=required,shortfall_bytes=max(0,required-free),projected_free_after_candidate=free+reclaim,projected_gs_admission=free+reclaim>=required,before_after_controls=before,sidecar_installed=False,launch_intent_written=False,mutation=False)))
'''
 evidence=source(code,'PREPARED=');save('source-preflight.json',evidence)
 save('offload.json',evidence['record']);save('offload-manifest.json',evidence['entries']);save('uri-export.json',evidence['export'])
 candidate=dict(approved=False,index=5,plan_identity=identity,runtime_commit=head,manifest_sha256=PIN,files=evidence['remove'],reclaimable_bytes=evidence['reclaimable_bytes'],preserved_payload=evidence['preserve_payload'],retained_controls=evidence['record']['controls'],open_fds=evidence['open_fds'],keep=evidence['keep_markers'],source_deleted=False,requires='PM exact-version/list GO; immutable deployment+readback; fresh NAS snapshot/installed resolver; refresh writer/lock/KEEP/FDs; exact list only')
 save('exact-cleanup-candidate.json',candidate)
 deployment=dict(status='prepared-not-deployed',approved=False,campaign_complete=False,commit=head,identity=identity,base=base,predecessor=a['state']['identity'],runtime=plan['runtime_repo'],plan_remote=base+'/plan.json',snapshot_remote=plan['offload_remote']['snapshot'],argv=['/workspace/layerpano3d-a6000/venv/bin/python','-u',plan['runtime_repo']+'/scripts/a6000/native_compact.py',root,identity,base+'/plan.json'],exit_path=root+'/control/capacity-driver-exit-'+identity+'.json',source_shim_module='backup_capacity_source.py',source_entrypoint=S+'/campaign_backup.py',backup_owner_unchanged=3244935,namespace=NS,snapshot_expires=request['expires'],snapshot_semantics=snapshot['semantics'],cleanup_candidate_files=len(evidence['remove']),reclaimable_bytes=evidence['reclaimable_bytes'],source_preflight_no_mutation=True,installed_runtime_proof=False,gs_shortfall_bytes=evidence['shortfall_bytes'],projected_gs_admission=evidence['projected_gs_admission'],note='Refresh attestation after expiry. Never use old faultlaunch; no cleanup/deploy/relaunch authorization in package.')
 save('deployment.json',deployment)
 print(json.dumps(deployment,indent=2))
if __name__=='__main__':main()
