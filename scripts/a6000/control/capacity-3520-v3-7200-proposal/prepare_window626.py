"""Freeze new exact7200 proposal; read-only reconciliation of existingv2."""
import copy
import hashlib
import json
from pathlib import Path
import secrets
import subprocess
from capacity_v2_prepare import source, CODE, S
R=Path(__file__).resolve().parent
O=R/'capacity-3520-v3-7200'
OLD=R/'capacity-3520-v2'
E=R/'capacity-3520-execution'
REPO=R/'offload-repo'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()

def save(name,obj):
    with (O/name).open('x') as f:json.dump(obj,f,indent=2,sort_keys=True)
    return sha(O/name)


def main():
    assert not O.exists(), 'Freeze exists: reconcile; never regenerate nonce'
    O.mkdir()
    old=json.loads((OLD/'deployment.json').read_text())
    p=json.loads((OLD/'plan.json').read_text())
    archive=json.loads((OLD/'archive.json').read_text())
    candidate=json.loads((OLD/'exact-cleanup-candidate.json').read_text())
    staged=json.loads((E/'staged.json').read_text())
    sidecars=json.loads((E/'sidecars.json').read_text())['result']
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip()
    assert not subprocess.check_output(['git','diff','HEAD','--binary'],cwd=REPO)
    assert subprocess.check_output(['git','ls-remote','origin','refs/heads/capacity3520-7200-t_07c283e2'],cwd=REPO,text=True).split()[0]==head
    base=p['output']+'/control/capacity-3520-v3-7200'
    p.update(runtime_repo=base+'/runtime',runtime_commit=head)
    p['capacity_continuation'].update(archive=base+'/archive.json',archive_sha256=save('archive.json',archive))
    import sys
    sys.path.insert(0,str(CODE));import capacity_3520_window as policy
    p['offload_remote'].update(snapshot=base+'/snapshot.json',nonce=secrets.token_hex(32),launch_id=secrets.token_hex(32),freshness_policy=policy.POLICY)
    p['code_sha256']['scripts/a6000/capacity_3520_window.py']=sha(CODE/'capacity_3520_window.py')
    for rel in p['code_sha256']:p['code_sha256'][rel]=sha(REPO/rel)
    policy.check_plan(p)
    identity=hashlib.sha256(json.dumps(p,sort_keys=True).encode()).hexdigest()
    save('plan.json',p)
    candidate.update(plan_identity=identity,runtime_commit=head,status='EXACT v3 proposal; conditional review REQUIRED; no execution authorization',requirements='PM comment1000 campaign-only fixed7200s issuance->ALL38 fullhash->source/protection->final ALL-file stat stability->exact fsync cleanup->ONE0833GS launch; original protections and scope unchanged',original_candidate_sha256=old['candidate_sha256'])
    assert candidate['files']==json.loads((OLD/'exact-cleanup-candidate.json').read_text())['files']
    assert len(candidate['files'])==7074 and sum(e['bytes'] for e in candidate['files'])==124106941107
    candidate_sha=save('exact-cleanup-candidate.json',candidate)
    config=json.loads((OLD/'backup-config.json').read_text())
    config.update(identity=identity,plan=base+'/plan.json')
    save('backup-config.json',config)
    shim=(OLD/'source-shim.py').read_text().replace(old['base'],base)
    assert sha(REPO/'scripts/a6000/backup_capacity_source.py') in shim
    (O/'source-shim.py').write_text(shim)
    for name in ('source-manifests.json','budget-selection.json','source-path-safety.json'):
        save(name,json.loads((OLD/name).read_text()))
    code=f'''from pathlib import Path
import sys,json,time,fcntl,hashlib,subprocess,shutil
base=Path({old['base']!r});root=Path({p['output']!r});sys.path.insert(0,str(base/'runtime/scripts/a6000'))
import native_batch as b,capacity_continuation as cap,offload_storage as off
h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
plan=json.loads((base/'plan.json').read_text());assert b.digest(plan)=={old['identity']!r}
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 complete,pending=cap.preflight(root,plan,cap.read_archive(plan));assert len(complete)==56 and len(pending)==11 and pending[0]==833
 for rel,want in plan['code_sha256'].items():assert h(base/'runtime'/rel)==want
 for name,want in {staged['hashes']!r}.items():assert h(base/name)==want
 assert h(Path({S+'/campaign_backup.py'!r}))=={staged['source_old_sha']!r}
 assert h('/root/.ssh/authorized_keys')=={staged['keys_sha']!r}
 assert not Path({base!r}).exists(),'NEW named path already exists; reconcile, do not overwrite'
 assert not any((base/n).exists() for n in ['snapshot.json','deletion-ledger.jsonl','cleanup-result.json','launch-intent.json','launch.json'])
 assert not (root/'control'/('boundary-launch-'+plan['offload_remote']['launch_id']+'.json')).exists()
 count=0
 for key,row in {sidecars!r}.items():
  scene=root/'LayerPano3D/photorealistic'/('index_%04d'%int(key))
  for name,want in row['hashes'].items():assert h(scene/'.storage'/name)==want
  record,entries=off.load_record(scene);assert record['manifest_sha256']==row['pin'];count+=1
 candidate=json.loads((base/'exact-cleanup-candidate.json').read_text());assert all(Path(e['source']).is_file() for e in candidate['files'])
 assert not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
 print('RECONCILED='+json.dumps(dict(utc=time.time(),old_plan_identity=b.digest(plan),old_runtime=plan['runtime_commit'],complete=complete,pending=pending,failed=cap.read_archive(plan)['state']['failed'],free_bytes=shutil.disk_usage(root).free,sidecars=count,all7074_present=True,old_files_hash_verified=True,active_source_unchanged=True,keys_unchanged=True,newpath_absent=True,snapshot=False,deletion_ledger=False,launch_intent=False,one_shot=False,remote_mutations=0)))
'''
    save('staged-v2-reconciliation.json',source(code,'RECONCILED='))
    deployment=dict(approved=False,status='REVIEW REQUIRED before stage/collect/delete/launch',commit=head,identity=identity,base=base,runtime=p['runtime_repo'],plan_remote=base+'/plan.json',candidate_sha256=candidate_sha,original_candidate_sha256=old['candidate_sha256'],candidate_files=7074,candidate_bytes=124106941107,all_manifest_pins=38,freshness_policy=policy.POLICY,window_seconds=7200,argv=['/workspace/layerpano3d-a6000/venv/bin/python','-u',p['runtime_repo']+'/scripts/a6000/native_compact.py',p['output'],identity,base+'/plan.json'],exit_path=p['output']+'/control/capacity-driver-exit-'+identity+'.json',old_staged_base=old['base'],old_sidecars_reuse_only=True,white_owner_unchanged=3244935,remote_mutations=0)
    save('deployment.json',deployment)
    save('freeze.json',{q.name:sha(q) for q in O.iterdir() if q.is_file()})
    print(json.dumps(deployment,indent=2))

if __name__=='__main__':main()
