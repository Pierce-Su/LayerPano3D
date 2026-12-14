"""Explicit versioned successors of the accepted0150 capacity lineage.

Metadata/read-only gates only. No deletion, deployment, launch or fault exemption.
Each successor pins a fresh immutable archive, exact offload set, and one-shot
boundary nonce. The first predecessor remains the already accepted0150 plan.
"""
from pathlib import Path
import json
import native_batch as b
import native_pilot as n
import fault_continuation as fault
import offload_boundary as boundary

SCHEMA = 'serial-capacity/v1'


def partition(plan, archive):
    import capacity_continuation as cap
    old, state, terminal = archive['plan'], archive['state'], archive['exit']
    previous = cap.read_archive(old)
    prior_complete, prior_pending = cap.partition(old, previous)
    predecessor = b.digest(old)
    complete, pending, failed = state['completed'], state['pending'], state['failed']
    progressed = len(complete) - len(prior_complete)
    if (plan['capacity_continuation'].get('schema') != SCHEMA
            or plan.get('resume_identity') != predecessor
            or state.get('identity') != predecessor or terminal.get('identity') != predecessor
            or terminal.get('pid') != state.get('pid') or terminal.get('exit') != 75
            or state.get('status') != 'paused' or state.get('reason') != 'space'
            or state.get('safe_boundary') is not True or state.get('stage') != 'gs'
            or not pending or state.get('index') != pending[0]
            or progressed < 0 or progressed > len(prior_pending)
            or complete != prior_complete + prior_pending[:progressed]
            or pending != prior_pending[progressed:] or failed != previous['state']['failed']
            or plan['scenes'] != old['scenes']):
        raise RuntimeError('Serial capacity boundary/partition changed')
    binding = plan['capacity_continuation']
    if any(binding.get(k) != state[k] for k in ('completed', 'pending', 'failed')):
        raise RuntimeError('Serial capacity accounting changed')
    for key in ('parent_identity', 'output', 'reserve_bytes', 'growth_bytes',
                'monitor_seconds', 'repo_head', 'native_code_sha256', 'historical_fault'):
        if plan.get(key) != old.get(key):
            raise RuntimeError('Serial capacity scientific/native/fault policy changed')
    if plan.get('fault_continuation'):
        raise RuntimeError('Serial capacity cannot reuse fault launch')
    pins = plan.get('offload_manifests', {})
    old_pins = old['offload_manifests']
    additions = set(pins) - set(old_pins)
    if (not additions or any(pins.get(k) != v for k,v in old_pins.items())
            or not additions <= {str(i) for i in complete}
            or pins != archive['offload_manifests']
            or plan.get('predecessor_exit') != archive['predecessor_exit']
            or plan.get('offload_remote', {}).get('transport') != 'boundary-snapshot'):
        raise RuntimeError('Serial capacity exact completed offload set required')
    config, prior_config = plan['offload_remote'], old['offload_remote']
    if (config.get('namespace') != prior_config.get('namespace')
            or not config.get('nonce') or not config.get('launch_id')
            or config['nonce'] == prior_config.get('nonce')
            or config['launch_id'] == prior_config.get('launch_id')
            or config.get('snapshot') == prior_config.get('snapshot')):
        raise RuntimeError('Serial capacity requires fresh one-shot boundary')
    return list(complete), list(pending)


def lineage(plan, identity, archive):
    import capacity_continuation as cap
    partition(plan, archive)
    old = archive['plan']
    return {identity} | cap.allowed_identities(old, b.digest(old))


def original_fault(plan):
    import capacity_continuation as cap
    while plan['capacity_continuation'].get('schema') == SCHEMA:
        plan = cap.read_archive(plan)['plan']
    # Original capacity archive's plan is the approved fault continuation.
    return cap.read_archive(plan)['plan']


def verify_superseded_migration(scene, data, plan=None):
    """Verify historical equivalence against local bytes or approved NAS exports.

    Only the serial historical-pointer gate uses this interpretation. Migration
    writers and local-byte consumers retain their original local-only checks.
    """
    import compact_storage as c
    import offload_storage as off
    if data.get('scene') != str(scene):
        raise RuntimeError('Superseded migration scene changed')
    if plan is None or not (scene / off.RECORD).exists():
        return c.verify(scene, data)
    rows = [row for row in plan['scenes'] if Path(row['scene']) == scene]
    if len(rows) != 1:
        raise RuntimeError('Superseded migration scene not in current plan')
    config = plan.get('offload_remote')
    if config is None:
        raise RuntimeError('Superseded migration requires explicit NAS proof')
    identity = b.digest(plan)
    config = dict(config, plan_identity=identity,
                  manifest_pins=list(plan.get('offload_manifests', {}).values()))
    exports = off.verify_completed(scene, rows[0], plan, identity, n.STAGES, {}, config)
    record, entries = off.load_record(scene)
    backed = {str(Path(e['source']).relative_to(scene)): e for e in entries}
    for e in data.get('preserved_extras', []):
        off.checked(c.safe(scene, e['path']), e['size'], e['sha256'])
    for stage, sha in data['receipts'].items():
        if n.sha(c.safe(scene, stage + '/receipt.json')) != sha:
            raise RuntimeError('Superseded migration receipt changed')
    for e in data['entries']:
        local = c.safe(scene, e['canonical'])
        entry = backed.get(e['canonical'])
        exported = exports.get(e['stage'] + '/' + e['logical'])
        expected_uri = (record['namespace'] + '/' + entry['destination_relative']) if entry else None
        if (not entry or entry['bytes'] != e['size'] or entry['sha256'] != e['sha256']
                or not exported or exported['original_canonical'] != e['canonical']
                or exported['size'] != e['size'] or exported['sha256'] != e['sha256']
                or exported['manifest_sha256'] != record['manifest_sha256']
                or exported['uri'] != expected_uri or e['uri'] != local.as_uri()):
            raise RuntimeError('Superseded migration NAS equivalence changed')
        if local.exists():
            off.checked(local, e['size'], e['sha256'])
    return True


def verify_controls(root, archive, current_archive=None, plan=None):
    import compact_storage as c
    for rel, sha in archive['retained_controls'].items():
        path = c.safe(root, rel)
        if n.sha(path) == sha:
            continue
        # c.migrate legitimately advances this derived pointer after each new
        # stage. Only a once-pending scene may supersede it, and ONLY with the
        # exact new pointer pinned by the current boundary archive. All original
        # migration records/receipts/artifacts remain independently SHA-pinned.
        allowed = {str(Path(row['scene']).relative_to(root)/'storage-index.json')
                   for row in archive['plan']['scenes']
                   if row['index'] in archive['state']['pending']}
        new_sha = (current_archive or {}).get('retained_controls', {}).get(rel)
        if rel not in allowed or not new_sha or n.sha(path) != new_sha:
            raise RuntimeError('Serial capacity retained control changed: ' + rel)
        pointer = json.loads(path.read_text())
        scene = path.parent
        migration = c.safe(scene, pointer['migration'])
        if n.sha(migration) != pointer['equivalence_sha256']:
            raise RuntimeError('Superseded storage pointer migration changed')
        verify_superseded_migration(scene, json.loads(migration.read_text()), plan)


def verify_retained(plan, archive):
    import capacity_continuation as cap
    partition(plan, archive)
    root = Path(plan['output'])
    old = original_fault(archive['plan'])
    fault.verify_retained(old, fault.read_archive(old))
    # Historical archives are append-only evidence; do not demand that their
    # once-pending scenes are still pending after legitimate forward progress.
    verify_controls(root, archive)
    cursor = archive['plan']
    while True:
        item = cap.read_archive(cursor)
        verify_controls(root, item, archive, plan)
        if cursor['capacity_continuation'].get('schema') != SCHEMA:
            break
        cursor = item['plan']
    for row in plan['scenes']:
        scene = Path(row['scene'])
        if row['index'] == 568:
            continue
        if list(scene.glob('.stage_*.partial-*')):
            raise RuntimeError('Unexpected partial; no serial capacity replay')
        if row['index'] in archive['state']['pending']:
            expected = archive['pending_stage_prefix'].get(str(row['index']), [])
            actual = [s for i,s in enumerate(n.STAGES) if (scene/f'stage_{i+2}_{s}').exists()]
            if actual != expected or expected != list(n.STAGES[:len(expected)]):
                raise RuntimeError('Serial pending stage prefix changed')
            if (scene/'complete.json').exists() or n.sha(row['source']) != row['identity']['source_sha256']:
                raise RuntimeError('Serial pending completion/source changed')


def preflight(root, plan, archive):
    import capacity_continuation as cap
    complete, pending = partition(plan, archive)
    if (json.loads((root/'state.json').read_text()) != archive['state']
            or json.loads((root/plan['predecessor_exit']).read_text()) != archive['exit']):
        raise RuntimeError('Serial predecessor changed; no replay')
    boundary.require_writer_stopped(archive['state'], archive['exit'], b.digest(archive['plan']))
    cap.no_model_writer()
    verify_retained(plan, archive)
    return complete, pending


def catalog_data(batch, plan, identity, archive):
    historical, pending = partition(plan, archive)
    state = json.loads((batch/'state.json').read_text())
    predecessor = b.digest(archive['plan'])
    if state['identity'] == predecessor:
        if state != archive['state']:
            raise RuntimeError('Serial predecessor changed')
    elif state['identity'] != identity:
        raise RuntimeError('Unknown serial capacity owner')
    completed = state['completed']
    if (state.get('failed') != archive['state']['failed']
            or completed[:len(historical)] != historical
            or len(set(completed)) != len(completed)
            or completed[len(historical):] != pending[:len(completed)-len(historical)]
            or state.get('pending') != [i for i in pending if i not in completed]):
        raise RuntimeError('Serial aggregate changed')
    rows = {r['index']:r for r in plan['scenes']}
    for index in completed:
        scene = Path(rows[index]['scene'])
        if list(scene.glob('.stage_*.partial-*')):
            raise RuntimeError('Serial completed partial')
        paths = [scene/'complete.json'] + [scene/f'stage_{i+2}_{s}'/'receipt.json' for i,s in enumerate(n.STAGES)]
        for path in paths:
            rel = str(path.relative_to(batch))
            pinned = archive['retained_controls'].get(rel)
            receipt = json.loads(path.read_text())
            if pinned is not None:
                if n.sha(path) != pinned:
                    raise RuntimeError('Serial catalog historical receipt changed')
            elif index in historical or receipt.get('identity') != identity:
                raise RuntimeError('Serial catalog unpinned receipt lineage')
            if path.name == 'complete.json':
                if receipt.get('index') != index:
                    raise RuntimeError('Serial catalog completed index changed')
            elif receipt.get('exit') != 0 or receipt.get('stage') != path.parent.name.split('_',2)[2]:
                raise RuntimeError('Serial catalog invalid stage receipt')
    return dict(completed=sorted(completed), total=68, status=state['status'],
                index=state.get('index'), stage=state.get('stage'), identity=state['identity'],
                failed=state['failed'], pending=state['pending'],
                predecessor_identity=predecessor, utc=b.utc())
