"""Thin stage-owned continuation of an audited native-batch plan.
Same models/solver/validation; render reads original final GS PLY. No full snapshots.
"""
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid
import native_batch as b
import native_pilot as n
import compact_storage as c


def stage_path(scene,i):
    return scene/f'stage_{i+2}_{n.STAGES[i]}'


def resolved(stage, prefix=''):
    scene=stage.parent
    return {rel:(c.safe(scene,info['canonical']),info['sha256'])
            for rel,info in c.logical(stage).items() if rel.startswith(prefix)}


def final_ply(stage):
    files=resolved(stage,'scene/gsplat_layer')
    candidates={int(Path(rel).stem.removeprefix('gsplat_layer')):(path,h)
                for rel,(path,h) in files.items() if rel.endswith('.ply')}
    if not candidates:raise RuntimeError('No final GS PLY')
    return candidates[max(candidates)]


def materialize(files, dest, copy):
    refs={}
    for rel,(src,h) in sorted(files.items()):
        info=c.stable(src,h);out=c.safe(dest,rel);out.parent.mkdir(parents=True,exist_ok=True)
        if copy:shutil.copy2(src,out)
        else:out.symlink_to(src)
        refs[rel]=dict(uri=src.as_uri(),sha256=h,size=info['size'])
    return refs


def prepare(scene,i,attempt,row):
    payload=attempt/'payload';payload.mkdir()
    cmd=n.commands(payload,Path(row['source']),row['identity']['sample']['scene_type'])[i]
    refs={}
    if 0<i<=3:
        refs=materialize(resolved(stage_path(scene,i-1),'layering/'),payload,True)
    elif i in (4,5):
        # Read-only validation/input view, outside owned payload. No byte copies.
        view=attempt/'input-view';view.mkdir()
        refs=materialize(resolved(stage_path(scene,3),'layering/'),view,False)
        if i==4:cmd[cmd.index('--layerpano_dir')+1]=str(view/'layering')
        else:cmd[cmd.index('--input_dir')+1]=str(stage_path(scene,4)/'payload')
    elif i in (6,7):
        ply,h=final_ply(stage_path(scene,5));info=c.stable(ply,h)
        refs['final_gs_ply']=dict(uri=ply.as_uri(),sha256=h,**{'size':info['size']})
        cmd+=['--input_ply',str(ply)]
    return cmd,refs


def validate(scene,i,attempt):
    payload=attempt/'payload'
    if i in (4,5):
        (payload/'layering').symlink_to(attempt/'input-view/layering')
        try:n.validate(n.STAGES[i],payload)
        finally:(payload/'layering').unlink()
    else:n.validate(n.STAGES[i],payload)


def run_stage(scene,i,row,plan,identity):
    dest=stage_path(scene,i)
    if dest.exists():
        receipt=json.loads((dest/'receipt.json').read_text())
        allowed={identity,plan['parent_identity']}
        if 'resume_identity' in plan:allowed.add(plan['resume_identity'])
        if plan.get('capacity_continuation'):
            import capacity_continuation
            allowed = capacity_continuation.allowed_identities(plan,identity)
        if receipt['exit']!=0 or receipt['identity'] not in allowed:
            raise RuntimeError('Completed stage identity mismatch')
        for path,h in resolved(dest).values():c.stable(path,h)
        return False
    partials=list(scene.glob(f'.stage_{i+2}_{n.STAGES[i]}.partial-*'))
    if len(partials)>1:raise RuntimeError('Multiple retained partials')
    if partials:
        attempt=partials[0]
        prep=json.loads((attempt/'prepared.json').read_text())
        if prep['identity']!=identity or (attempt/'job.json').exists() or (attempt/'launch-intent.json').exists():
            raise RuntimeError('Model partial retained; no automatic replay')
        n.verify(attempt/'payload',prep['files'])
        cmd,refs=prep['argv'],prep['inputs']
        for info in refs.values():c.stable(Path(info['uri'].removeprefix('file://')),info['sha256'])
    else:
        copies=sum(p.stat().st_size for p,h in resolved(stage_path(scene,i-1),'layering/').values()) if 0<i<=3 else 0
        budget=b.admission(scene,n.STAGES[i],copies,plan)
        attempt=scene/f'.stage_{i+2}_{n.STAGES[i]}.partial-{uuid.uuid4().hex}'
        attempt.mkdir();b.save(attempt/'space-precopy.json',budget)
        cmd,refs=prepare(scene,i,attempt,row)
        b.save(attempt/'prepared.json',dict(identity=identity,files=n.inventory(attempt/'payload'),argv=cmd,inputs=refs))
    budget=b.admission(scene,n.STAGES[i],0,plan);b.save(attempt/'space-prelaunch.json',budget)
    result=b.run_model(attempt,cmd,plan,budget)
    validate(scene,i,attempt)
    for info in refs.values():c.stable(Path(info['uri'].removeprefix('file://')),info['sha256'])
    b.save(attempt/'receipt.json',dict(identity=identity,stage=n.STAGES[i],files=n.inventory(attempt/'payload'),
                                     storage_schema='stage-owned/v1',inputs=refs,**result))
    if dest.exists():raise RuntimeError('Destination appeared; preserve partial')
    # input-view contains only our read-only symlinks, never source bytes.
    if (attempt/'input-view').exists():shutil.rmtree(attempt/'input-view')
    attempt.rename(dest)
    c.migrate(scene)
    return result['warning']


def execute(plan,identity,check=None):
    root=Path(plan['output']);control=root/'control'
    with (root/'.batch.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        historical_completed, pending = [], None
        if plan.get('capacity_continuation'):
            import capacity_continuation
            if plan.get('fault_continuation'):raise RuntimeError('Ambiguous continuation')
            if check:check(plan)
            historical_completed, pending = capacity_continuation.gate(root,plan,identity)
        if plan.get('fault_continuation'):
            import fault_continuation
            if check:check(plan)
            historical_completed, pending = fault_continuation.gate(root,plan,identity)
        boundary_verified = set()
        if plan.get('offload_remote',{}).get('transport') == 'boundary-snapshot':
            import offload_boundary
            import offload_storage as offload
            if check:check(plan)
            config=offload_boundary.gate(root,plan,identity)
            plan=dict(plan,offload_remote=config)
            # Check ALL declared offloaded scenes before dispatching ANY model.
            # Cached for this launch only; no per-stage NAS reads or TTL checks.
            declared={str(row['index']) for row in plan['scenes']
                      if (Path(row['scene'])/offload.RECORD).exists()
                      or (Path(row['scene'])/offload.RECORD).is_symlink()}
            if declared != set(plan['offload_manifests']):
                raise RuntimeError('Offload scene set mismatch')
            for row in plan['scenes']:
                if str(row['index']) not in declared:continue
                if n.sha(row['source'])!=row['identity']['source_sha256']:
                    raise RuntimeError('Source changed')
                offload.verify_completed(row['scene'],row,plan,identity,n.STAGES,{},config)
                boundary_verified.add(row['index'])
        state: dict = dict(identity=identity,parent_identity=plan['parent_identity'],pid=os.getpid(),status='running',
                   started_utc=b.utc(),completed=historical_completed,storage_schema='stage-owned/v1')
        if pending is not None:
            accounting=plan.get('capacity_continuation') or plan['fault_continuation']
            state.update(failed=accounting['failed'],
                         pending=list(pending),campaign_total=len(plan['scenes']))
        try:
            for row in plan['scenes']:
                if pending is not None and row['index'] not in pending:continue
                scene=Path(row['scene']);scene.mkdir(parents=True,exist_ok=True)
                # Offloaded scenes are verified as a whole, never replayed stage by
                # stage or materialized into the generation tree. Opt-in sidecar;
                # original non-offloaded behavior and immutable receipts unchanged.
                if (scene/'.storage/offload.json').exists() or (scene/'.storage/offload.json').is_symlink():
                    import offload_storage as offload
                    state.update(index=row['index'],stage='offload-verification',updated_utc=b.utc())
                    b.save(root/'state.json',state)
                    if (control/'pause-request.json').exists():
                        state.update(status='paused',reason='user-request',safe_boundary=True)
                        b.save(root/'pause.json',state);return 75
                    if check:check(plan)
                    if n.sha(row['source'])!=row['identity']['source_sha256']:
                        raise RuntimeError('Source changed')
                    if row['index'] not in boundary_verified:
                        offload.verify_completed(scene,row,plan,identity,n.STAGES,
                            plan.get('offload_mounts',{}),plan.get('offload_remote'))
                    state['completed'].append(row['index'])
                    continue
                for i,stage in enumerate(n.STAGES):
                    state.update(index=row['index'],stage=stage,updated_utc=b.utc());b.save(root/'state.json',state)
                    if (control/'pause-request.json').exists():
                        state.update(status='paused',reason='user-request',safe_boundary=True);b.save(root/'pause.json',state);return 75
                    if check:check(plan)
                    if n.sha(row['source'])!=row['identity']['source_sha256']:raise RuntimeError('Source changed')
                    if run_stage(scene,i,row,plan,identity):
                        state.update(status='paused',reason='growth-warning',safe_boundary=True);b.save(root/'pause.json',state);return 75
                state['completed'].append(row['index'])
                if pending is not None:state['pending'].remove(row['index'])
                if not (scene/'complete.json').exists():b.save(scene/'complete.json',dict(index=row['index'],identity=identity,utc=b.utc(),retained_bytes=n.payload_bytes(scene)))
            state.update(status='completed-with-method-failure' if pending is not None else 'completed');return 0
        except b.SpacePause as e:
            state.update(status='paused',reason='space',safe_boundary=True,budget=e.budget);b.save(root/'pause.json',state);return 75
        except Exception as e:
            state.update(status='failed',error=repr(e));raise
        finally:
            state['updated_utc']=b.utc();b.save(root/'state.json',state)


def main():
    root=Path(sys.argv[1]);plan_path=Path(sys.argv[3]) if len(sys.argv)>3 else root/'control/compact-plan.json'
    plan=json.loads(plan_path.read_text());identity=b.digest(plan)

    if Path(plan['output']).absolute()!=root.absolute():raise RuntimeError('Plan output/root mismatch')
    if sys.argv[2]!=identity:raise RuntimeError('Exact approved compact plan required')
    def check(p):
        if subprocess.check_output(['git','rev-parse','HEAD'],cwd=n.REPO,text=True).strip()!=p['repo_head']:raise RuntimeError('HEAD changed')
        if subprocess.check_output(['git','diff','HEAD','--binary'],cwd=n.REPO):raise RuntimeError('Tracked changes')
        runtime=n.REPO
        if p.get('fault_continuation') or p.get('capacity_continuation'):
            runtime=Path(p['runtime_repo'])
            if subprocess.check_output(['git','rev-parse','HEAD'],cwd=runtime,text=True).strip()!=p['runtime_commit']:raise RuntimeError('Control runtime changed')
            if subprocess.check_output(['git','diff','HEAD','--binary'],cwd=runtime):raise RuntimeError('Control runtime dirty')
        for rel,h in p['code_sha256'].items():
            if n.sha(runtime/rel)!=h:raise RuntimeError('Runner changed')
        for rel,h in p.get('native_code_sha256',{}).items():
            if n.sha(n.REPO/rel)!=h:raise RuntimeError('Native implementation changed')
    code=1
    boundary_mode=plan.get('offload_remote',{}).get('transport')=='boundary-snapshot'
    exit_path=(root/'control'/('capacity-driver-exit-'+identity+'.json')) if plan.get('capacity_continuation') else ((root/'control'/('fault-driver-exit-'+identity+'.json')) if plan.get('fault_continuation') else ((root/'control'/('boundary-driver-exit-'+identity+'.json')) if boundary_mode else root/'compact-driver-exit.json'))
    try:return_code=execute(plan,identity,check);code=return_code;return code
    finally:b.save(exit_path,dict(exit=code,utc=b.utc(),pid=os.getpid(),identity=identity))

if __name__=='__main__':sys.exit(main())
