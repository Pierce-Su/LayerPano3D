"""Explicit scene0568-only fault handoff. Never edits historical evidence.

Archive and successor are pinned independently; no automatic failure exemption.
All generation continues through native_compact's existing no-replay/space gates.
"""
import copy
import json
import os
import subprocess
from pathlib import Path
import native_batch as b
import native_pilot as n

FAILED_INDEX = 568
REASON = 'method_failed/no_retained_foreground'
ORIGINAL_IDENTITY = 'b80829800c8b22a58ebd5a8ac3a5361ceb5430bec39837aa33d946705d758f34'
ORIGINAL_ERROR = "AssertionError('Zero layers: review scene instead of silently proceeding')"


def load(path):
    return json.loads(Path(path).read_text())


def scientific_row(row):
    result = copy.deepcopy(row)
    result.pop('native_identity', None)
    for key in ('repo_head', 'diff_sha256', 'runner_sha256'):
        result['identity'].pop(key, None)
    return result


def partition(plan, archive):
    old = archive['plan']; state = archive['state']; terminal = archive['exit']
    if (b.digest(old) != ORIGINAL_IDENTITY or state['identity'] != ORIGINAL_IDENTITY
            or terminal['identity'] != ORIGINAL_IDENTITY or terminal['exit'] != 1
            or terminal['pid'] != state['pid'] or state['status'] != 'failed'
            or state['index'] != FAILED_INDEX or state['stage'] != 'autolayering'
            or state['error'] != ORIGINAL_ERROR or plan['resume_identity'] != ORIGINAL_IDENTITY
            or plan['parent_identity'] != old['parent_identity']):
        raise RuntimeError('Exact predecessor fault required, not capacity pause')
    universe = [r['index'] for r in old['scenes']]
    complete = state['completed']
    pending = [i for i in universe if i not in complete and i != FAILED_INDEX]
    if (len(universe) != 68 or len(set(universe)) != 68 or len(complete) != 38
            or len(set(complete)) != 38 or len(pending) != 29
            or set(complete) & {FAILED_INDEX}
            or set(complete) | {FAILED_INDEX} | set(pending) != set(universe)):
        raise RuntimeError('Expected original38+0568failed+29 partition')
    fault = plan['fault_continuation']
    if (fault['failed'] != [dict(index=FAILED_INDEX, reason=REASON)]
            or fault['completed'] != complete or fault['pending'] != pending
            or plan['scenes'] != archive['successor_rows']
            or [r['index'] for r in plan['scenes']] != universe):
        raise RuntimeError('Unapproved failure/partition/rows changed')
    if [scientific_row(r) for r in plan['scenes']] != [scientific_row(r) for r in old['scenes']]:
        raise RuntimeError('Source/scientific recipe changed')
    for key in ('output', 'reserve_bytes', 'growth_bytes', 'monitor_seconds'):
        if plan[key] != old[key]:raise RuntimeError('Original storage policy changed')
    if plan.get('offload_remote') or plan.get('offload_manifests'):
        raise RuntimeError('Fault continuation does not authorize offload deployment')
    for row in plan['scenes']:
        if row['index'] in pending:
            identity = row['identity']
            if (row['native_identity'] != b.digest(identity)
                    or identity['repo_head'] != plan['repo_head']
                    or identity['runner_sha256'] != plan['code_sha256']['scripts/a6000/native_pilot.py']
                    or identity['diff_sha256'] != 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'):
                raise RuntimeError('Stale pending native runtime identity')
    return list(complete), pending


def read_archive(plan):
    binding = plan['fault_continuation']
    path = Path(binding['archive'])
    if path.is_symlink() or n.sha(path) != binding['archive_sha256']:
        raise RuntimeError('Predecessor archive changed')
    archive = load(path)
    partition(plan, archive)
    return archive


def verify_retained(plan, archive):
    root = Path(plan['output'])
    for rel, info in archive['controls'].items():
        # state.json is archived and hashed, then replaced ONLY by successor state.
        if rel == 'state.json':continue
        if n.sha(root/rel) != info['sha256']:raise RuntimeError('Historical control changed')
    failed = root/'LayerPano3D/photorealistic/index_0568'
    if n.inventory(failed) != archive['failed_files']:
        raise RuntimeError('Failed scene evidence changed')
    for index, files in archive['completed_controls'].items():
        scene = root/'LayerPano3D/photorealistic'/('index_%04d' % int(index))
        if list(scene.glob('.stage_*.partial-*')):raise RuntimeError('Completed scene has partial')
        for rel, sha in files.items():
            if n.sha(scene/rel) != sha:raise RuntimeError('Completed receipt changed')
    diagnostic = archive['diagnostic']
    for path, sha in diagnostic['hashes'].items():
        if n.sha(path) != sha:raise RuntimeError('Diagnostic evidence changed')
    result = load(diagnostic['result_path'])
    if result['retained_ids'] or not result['historical_unchanged']:
        raise RuntimeError('Diagnostic does not support explicit exception')


def gate(root, plan, identity):
    """Called inside shared batch lock, before any state write/model dispatch."""
    archive = read_archive(plan)
    complete, pending = partition(plan, archive)
    verify_retained(plan, archive)
    state = load(root/'state.json')
    if state != archive['state']:
        raise RuntimeError('Original fault state changed; no replay')
    if Path('/proc', str(state['pid'])).exists():raise RuntimeError('Predecessor PID present')
    if subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip():
        raise RuntimeError('GPU occupied')
    models=('gen_panodepth.py','gen_autolayering.py','gen_layerdata.py',
            'pasd/run_layers_pasd.py','gen_traindata.py','run_layerpano.py','rendering.render_video')
    for path in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            args=path.read_bytes().split(b'\0')
        except (FileNotFoundError,ProcessLookupError,PermissionError):continue
        if any(any(arg.decode(errors='replace').endswith(name) for name in models)
               or arg.startswith(b'rendering.render_video') for arg in args):
            raise RuntimeError('Existing native model writer')
    for row in plan['scenes']:
        if row['index'] not in pending:continue
        scene = Path(row['scene'])
        if scene.exists() and any(scene.iterdir()):
            raise RuntimeError('Pending scene not absent/empty; inspect without overwrite')
        if n.sha(row['source']) != row['identity']['source_sha256']:
            raise RuntimeError('Source changed')
    # Persist one launch intent before changing aggregate state. Crash is fail-closed.
    marker = root/'control'/('fault-launch-intent-'+identity+'.json')
    with marker.open('x') as stream:
        json.dump(dict(identity=identity,pid=os.getpid(),utc=b.utc()),stream)
        stream.flush();os.fsync(stream.fileno())
    return complete, pending


def catalog(batch, successor_plan, successor_identity):
    """Source-only adapter. Existing white worker/protocol/key remain unchanged.

    Legacy total remains68 so worker cannot falsely close67 successes as68.
    It waits at completed-with-method-failure for explicit final reconciliation.
    """
    plan = load(successor_plan)
    if b.digest(plan) != successor_identity:raise RuntimeError('Unpinned successor')
    archive = read_archive(plan)
    historical, pending = partition(plan, archive)
    state = load(batch/'state.json')
    if state['identity'] == ORIGINAL_IDENTITY:
        if state != archive['state']:raise RuntimeError('Predecessor changed')
        completed = historical
    elif state['identity'] == successor_identity:
        completed = state['completed']
        if (state.get('failed') != plan['fault_continuation']['failed']
                or completed[:len(historical)] != historical
                or len(set(completed)) != len(completed)
                or completed[len(historical):] != pending[:len(completed)-len(historical)]):
            raise RuntimeError('Successor completion/failure accounting changed')
    else:raise RuntimeError('Unknown owner identity')
    rows = {r['index']:r for r in plan['scenes']}
    for index in completed:
        scene = Path(rows[index]['scene'])
        complete = load(scene/'complete.json')
        allowed = {ORIGINAL_IDENTITY, plan['parent_identity']} if index in historical else {successor_identity}
        if complete['index'] != index or complete['identity'] not in allowed:
            raise RuntimeError('Completed identity mismatch')
        if list(scene.glob('.stage_*.partial-*')):raise RuntimeError('Completed partial')
        for i,stage in enumerate(n.STAGES):
            path=scene/('stage_%d_%s'%(i+2,stage))/'receipt.json'
            receipt=load(path)
            if receipt['identity'] not in allowed or receipt['stage']!=stage or receipt['exit']!=0:
                raise RuntimeError('Stage receipt lineage mismatch')
    failed = plan['fault_continuation']['failed']
    return dict(completed=sorted(completed),total=68,status=state['status'],index=state.get('index'),
                stage=state.get('stage'),identity=state['identity'],failed=failed,
                pending=[i for i in pending if i not in completed],predecessor_identity=ORIGINAL_IDENTITY,utc=b.utc())
