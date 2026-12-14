"""Freeze postdelete exact version; no remote mutations, cleanup, or launch."""
import hashlib,json,secrets,subprocess,shutil
from pathlib import Path
R=Path(__file__).resolve().parent;REPO=R/'offload-repo';OLD=R/'capacity-3520-v3-7200';E=R/'capacity-3520-v3-7200-execution';O=R/'capacity-3520-v4-postdelete'
h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(name,obj):
    with (O/name).open('x') as f:json.dump(obj,f,sort_keys=True,indent=2)
    return h(O/name)
def main():
    assert not O.exists();O.mkdir()
    old=json.loads((OLD/'deployment.json').read_text());p=json.loads((OLD/'plan.json').read_text())
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip()
    assert head=='88ac4e2ce9f9fa87d97c525cc0ad659ff46af944'
    assert subprocess.check_output(['git','ls-remote','origin','refs/heads/capacity3520-7200-t_07c283e2'],cwd=REPO,text=True).split()[0]==head
    assert not subprocess.check_output(['git','diff','HEAD','--binary'],cwd=REPO)
    base=p['output']+'/control/capacity-3520-v4-postdelete'
    binding=dict(schema='layerpano-3520-postdelete-derived/v1',status='ALREADY_EXECUTED',
        parent_identity=old['identity'],snapshot=old['base']+'/snapshot.json',
        snapshot_sha256='d955f98612ddf010e0d565f3e9196f4a80abe61d7a0e86a81e4d75e82296ffd5',
        ledger=old['base']+'/deletion-ledger.jsonl',ledger_sha256='33c8d11bff487df4a0da0791f2a4eb4c7576d5efc36953c8d0c3b78f0d1851ea',
        candidate=old['base']+'/exact-cleanup-candidate.json',candidate_sha256=old['candidate_sha256'])
    p.update(runtime_repo=base+'/runtime',runtime_commit=head)
    archive=json.loads((OLD/'archive.json').read_text())
    p['capacity_continuation'].update(archive=base+'/archive.json',archive_sha256=save('archive.json',archive))
    p['offload_remote'].update(snapshot=base+'/snapshot.json',nonce=secrets.token_hex(32),
                              launch_id=secrets.token_hex(32),parent_proof=binding)
    p['code_sha256']['scripts/a6000/capacity_3520_derived.py']=h(REPO/'scripts/a6000/capacity_3520_derived.py')
    for rel in p['code_sha256']:p['code_sha256'][rel]=h(REPO/rel)
    # No native/scientific/data/pin/partition changes; only runtime/proof context.
    before=json.loads((OLD/'plan.json').read_text())
    allowed={'runtime_repo','runtime_commit','capacity_continuation','offload_remote','code_sha256'}
    assert {k:v for k,v in p.items() if k not in allowed}=={k:v for k,v in before.items() if k not in allowed}
    assert {k:v for k,v in p['capacity_continuation'].items() if k!='archive'}=={k:v for k,v in before['capacity_continuation'].items() if k!='archive'}
    assert p['offload_manifests']==before['offload_manifests']
    identity=hashlib.sha256(json.dumps(p,sort_keys=True).encode()).hexdigest();save('plan.json',p)
    original_request=json.loads((E/'request.json').read_text())
    request=dict(original_request,plan_identity=identity,nonce=p['offload_remote']['nonce'],launch_id=p['offload_remote']['launch_id'])
    assert request['issued']==1797247268.2901142 and request['expires']==1797254468.2901142
    save('request.json',request)
    parent=json.loads((E/'snapshot-final-stability.json').read_text())
    assert parent['request']==original_request
    derived=dict(parent,request=request,proof_lineage=binding)
    # NOT USABLE: stability binds old envelope until new actual ALL-file stat.
    save('derived-envelope-NEEDS-FRESH-STAT.json',derived)
    for name in ('source-manifests.json','budget-selection.json','source-path-safety.json'):
        shutil.copy2(OLD/name,O/name)
    # Keep original candidate bytes/identity: historical executed fact, not new work.
    shutil.copy2(OLD/'exact-cleanup-candidate.json',O/'original-executed-candidate.json')
    shim=(OLD/'source-shim.py').read_text().replace(old['base'],base)
    (O/'source-shim.py').write_text(shim)
    backup=json.loads((OLD/'backup-config.json').read_text())
    backup.update(identity=identity,plan=base+'/plan.json')
    save('backup-config.json',backup)
    save('continuation.json',dict(status='ALREADY_EXECUTED',cleanup_allowed=False,delete_phase='FORBIDDEN',
        parent_proof=binding,original_predecessor=p['resume_identity'],new_plan_identity=identity,
        original_cleanup_command='python execute628.py cleanup',original_command_exit=1,
        actual_deleted_files=7074,actual_deleted_bytes=124106941107,
        original_cleanup_result_exists=False,new_cleanup_result_must_not_be_forged=True))
    save('deployment.json',dict(approved=False,status='FOCUSED REVIEW REQUIRED',commit=head,identity=identity,
        base=base,runtime=p['runtime_repo'],plan_remote=base+'/plan.json',parent_proof=binding,
        original_issued=request['issued'],expires=request['expires'],candidate_files=7074,candidate_bytes=124106941107,
        cleanup='ALREADY_EXECUTED; NEVER REPLAY',data_changed=False,pins_changed=False,
        argv=['/workspace/layerpano3d-a6000/venv/bin/python','-u',p['runtime_repo']+'/scripts/a6000/native_compact.py',p['output'],identity,base+'/plan.json'],
        exit_path=p['output']+'/control/capacity-driver-exit-'+identity+'.json',old_staged_base=old['base']))
    save('freeze.json',{q.name:h(q) for q in O.iterdir() if q.is_file()})
    print(json.dumps(dict(runtime=head,identity=identity,base=base,expires=request['expires'],plan_sha=h(O/'plan.json')),indent=2))
if __name__=='__main__':main()
