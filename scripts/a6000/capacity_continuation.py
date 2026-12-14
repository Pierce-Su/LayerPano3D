"""One explicit capacity handoff after the approved0568 fault continuation.

Does not authorize cleanup, change the scientific recipe, or generalize fault
exemptions. Existing boundary snapshot gate owns the one-shot launch marker.
"""
import json
import subprocess
from pathlib import Path
import native_batch as b
import native_pilot as n
import fault_continuation as fault
import offload_boundary as boundary

PREDECESSOR = '0150f4919acbd20d266228584287b33b0ec7d28ce490d6f4dda8b4431c9690c3'


def load(path):
    return json.loads(Path(path).read_text())


def read_archive(plan):
    binding = plan['capacity_continuation']
    path = Path(binding['archive'])
    if path.is_symlink() or n.sha(path) != binding['archive_sha256']:
        raise RuntimeError('Capacity archive changed')
    archive = load(path)
    partition(plan, archive)
    return archive


def partition(plan, archive):
    if plan['capacity_continuation'].get('schema') == 'serial-capacity/v1':
        import serial_capacity
        return serial_capacity.partition(plan, archive)
    old, state, terminal = archive['plan'], archive['state'], archive['exit']
    if (b.digest(old) != PREDECESSOR or plan['resume_identity'] != PREDECESSOR
            or state['identity'] != PREDECESSOR or terminal['identity'] != PREDECESSOR
            or terminal['pid'] != state['pid'] or terminal['exit'] != 75
            or state['status'] != 'paused' or state.get('safe_boundary') is not True
            or state.get('reason') != 'space' or state.get('index') != 627
            or state.get('stage') != 'gs' or plan['scenes'] != old['scenes']):
        raise RuntimeError('Exact0150 capacity boundary/rows required')
    # Validate the original fault exception rather than accepting a new one.
    original = fault.read_archive(old)
    historical, initial_pending = fault.partition(old, original)
    complete, pending, failed = state['completed'], state['pending'], state['failed']
    universe = [r['index'] for r in old['scenes']]
    if (len(complete) != 44 or complete != historical + initial_pending[:6]
            or pending != initial_pending[6:] or len(pending) != 23
            or failed != [dict(index=568, reason=fault.REASON)]
            or len(set(universe)) != 68
            or set(complete) | {568} | set(pending) != set(universe)
            or set(complete) & set(pending) or 568 in complete + pending):
        raise RuntimeError('Expected44+0568failed+23 partition')
    binding = plan['capacity_continuation']
    if any(binding[k] != state[k] for k in ('completed', 'pending', 'failed')):
        raise RuntimeError('Capacity accounting changed')
    if plan.get('fault_continuation') or plan.get('historical_fault') != old['fault_continuation']:
        raise RuntimeError('Must retain fault evidence without reusing fault launch')
    for key in ('parent_identity', 'output', 'reserve_bytes', 'growth_bytes',
                'monitor_seconds', 'repo_head', 'native_code_sha256'):
        if plan.get(key) != old.get(key):
            raise RuntimeError('Scientific/native/storage policy changed')
    if (plan.get('offload_remote', {}).get('transport') != 'boundary-snapshot'
            or plan.get('offload_manifests') != archive['offload_manifests']
            or set(plan['offload_manifests']) != {'5'}
            or plan.get('predecessor_exit') != archive['predecessor_exit']):
        raise RuntimeError('Exact reviewed0005 boundary offload required')
    return list(complete), list(pending)


def allowed_identities(plan, identity):
    archive = read_archive(plan)
    return lineage(plan,identity,archive)


def lineage(plan,identity,archive):
    if plan['capacity_continuation'].get('schema') == 'serial-capacity/v1':
        import serial_capacity
        return serial_capacity.lineage(plan, identity, archive)
    partition(plan,archive)
    old = archive['plan']
    return {identity, PREDECESSOR, old['resume_identity'], old['parent_identity']}


def verify_retained(plan, archive):
    if plan['capacity_continuation'].get('schema') == 'serial-capacity/v1':
        import serial_capacity
        return serial_capacity.verify_retained(plan, archive)
    old = archive['plan']
    fault.verify_retained(old, fault.read_archive(old))
    root = Path(plan['output'])
    for rel, sha in archive['retained_controls'].items():
        if n.sha(root/rel) != sha:
            raise RuntimeError('Capacity retained control changed')
    for row in plan['scenes']:
        scene = Path(row['scene'])
        if row['index'] == 568:
            continue  # Full failed-tree inventory checked by fault.verify_retained.
        if list(scene.glob('.stage_*.partial-*')):
            raise RuntimeError('Unexpected partial; no capacity replay')
        if row['index'] in archive['state']['pending']:
            expected = archive['pending_stage_prefix'].get(str(row['index']), [])
            actual = [s for i,s in enumerate(n.STAGES)
                      if (scene/f'stage_{i+2}_{s}').exists()]
            if actual != expected or expected != list(n.STAGES[:len(expected)]):
                raise RuntimeError('Pending stage prefix changed')
            if (scene/'complete.json').exists():
                raise RuntimeError('Pending completion appeared')
            if n.sha(row['source']) != row['identity']['source_sha256']:
                raise RuntimeError('Source changed')


def no_model_writer():
    if subprocess.check_output(['nvidia-smi', '--query-compute-apps=pid',
                                '--format=csv,noheader'], text=True).strip():
        raise RuntimeError('GPU occupied')
    names = ('gen_panodepth.py', 'gen_autolayering.py', 'gen_layerdata.py',
             'pasd/run_layers_pasd.py', 'gen_traindata.py', 'run_layerpano.py',
             'rendering.render_video')
    for path in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            args = path.read_bytes().split(b'\0')
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
        if any(arg.decode(errors='replace').endswith(names) for arg in args):
            raise RuntimeError('Native model writer present')


def gate(root, plan, identity):
    """Inside existing batch lock; read-only. Boundary gate consumes launch later."""
    archive = read_archive(plan)
    return preflight(root,plan,archive)


def preflight(root,plan,archive):
    """Read-only candidate audit, also used by the actual launch gate."""
    if plan['capacity_continuation'].get('schema') == 'serial-capacity/v1':
        import serial_capacity
        return serial_capacity.preflight(root, plan, archive)
    partition(plan,archive)
    state = load(root/'state.json')
    if state != archive['state']:
        raise RuntimeError('Capacity state changed; no replay')
    terminal = load(root/plan['predecessor_exit'])
    if terminal != archive['exit']:
        raise RuntimeError('Capacity exit changed')
    boundary.require_writer_stopped(state, terminal, PREDECESSOR)
    no_model_writer()
    verify_retained(plan, archive)
    return partition(plan, archive)


def catalog(batch, plan_path, identity):
    """Source-only successor catalog; white worker/key/protocol stay untouched."""
    plan = load(plan_path)
    if b.digest(plan) != identity:
        raise RuntimeError('Unpinned capacity plan')
    archive = read_archive(plan)
    return catalog_data(batch,plan,identity,archive)


def catalog_data(batch,plan,identity,archive):
    """Same catalog verifier with an explicit in-memory candidate archive."""
    if plan['capacity_continuation'].get('schema') == 'serial-capacity/v1':
        import serial_capacity
        return serial_capacity.catalog_data(batch, plan, identity, archive)
    historical, pending = partition(plan, archive)
    state = load(batch/'state.json')
    if state['identity'] == PREDECESSOR:
        if state != archive['state']:
            raise RuntimeError('Capacity predecessor changed')
    elif state['identity'] != identity:
        raise RuntimeError('Unknown capacity owner')
    completed = state['completed']
    if (state.get('failed') != archive['state']['failed']
            or completed[:len(historical)] != historical
            or len(set(completed)) != len(completed)
            or completed[len(historical):] != pending[:len(completed)-len(historical)]
            or state.get('pending') != [i for i in pending if i not in completed]):
        raise RuntimeError('Capacity aggregate changed')
    rows = {r['index']:r for r in plan['scenes']}
    old = archive['plan']
    original = fault.read_archive(old)['state']['completed']
    for index in completed:
        scene = Path(rows[index]['scene'])
        # Already-completed scenes keep their exact predecessor identities.
        prior = {old['resume_identity'], old['parent_identity']} if index in original else {PREDECESSOR}
        permitted = prior if index in historical else {identity, PREDECESSOR}
        complete = load(scene/'complete.json')
        if complete['index'] != index or complete['identity'] not in permitted:
            raise RuntimeError('Completed identity mismatch')
        if list(scene.glob('.stage_*.partial-*')):
            raise RuntimeError('Completed partial')
        for i, stage in enumerate(n.STAGES):
            receipt = load(scene/f'stage_{i+2}_{stage}'/'receipt.json')
            if receipt['identity'] not in permitted or receipt['exit'] != 0 or receipt['stage'] != stage:
                raise RuntimeError('Capacity receipt lineage mismatch')
    return dict(completed=sorted(completed), total=68, status=state['status'],
                index=state.get('index'), stage=state.get('stage'), identity=state['identity'],
                failed=state['failed'], pending=state['pending'],
                predecessor_identity=PREDECESSOR, utc=b.utc())
