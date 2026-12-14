"""One-shot successor for this campaign; never resets or edits failed parent.

PREPARATION ONLY until exact plan/code hashes are approved out of band. Reuses
unchanged direct_pull protocol and writer lock; no automatic retry or deletion.
"""
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import time
import traceback
from typing import Any

from nas_stream import digest, encode, safe_path, signature, utc
import direct_pull as direct


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def load(p):
    return json.loads(safe_path(p).read_text())


def write_once(p, value):
    with safe_path(p).open('x') as out:
        json.dump(value, out, indent=2, sort_keys=True)
        out.flush()
        os.fsync(out.fileno())


def relative(root, name):
    rel = PurePosixPath(name)
    require(bool(rel.parts) and not rel.is_absolute() and '..' not in rel.parts,
            'unsafe relative path')
    return safe_path(root / name)


def mh(entries):
    return hashlib.sha256(encode(entries)).hexdigest()


def original_checks(plan):
    """Pin every parent control, receipt, frozen manifest and failed-attempt log."""
    parent = safe_path(Path(plan['original_root']))
    for rel, expected in plan['original_files'].items():
        p = relative(parent, rel)
        require(p.stat().st_size == expected['bytes'] and digest(p) == expected['sha256'],
                'original pin changed: ' + rel)
    for entry in plan['protected_partials']:
        p = safe_path(Path(entry['path']))
        require(p.stat().st_size == entry['bytes'] and digest(p) == entry['sha256'],
                'protected partial changed')
    for name in ('acceptance.json', 'result.json'):
        require(not (parent / 'scenes/index_0920' / name).exists(),
                'failed parent unexpectedly accepted')
    for owner_file in ['queue-owner.json', 'scenes/index_0920/owner.json',
                       'scenes/index_0920/ssh-process-0.json', 'scenes/index_0920/ssh-process-1.json']:
        owner = parent / owner_file
        if owner.exists():
            require(not (Path('/proc') / str(load(owner)['pid'])).exists(),
                    'original worker/transfer PID still present')
    state = load(parent/'queue-state.json')
    require(state['status'] == 'failed' and load(parent/'queue-exit.json')['exit'] == 1,
            'parent not confirmed failed')
    require(state['verified'] == plan['verified'] and len(set(plan['verified'])) == len(plan['verified']),
            'inherited verified list changed')
    inherited = []
    for index in plan['verified']:
        scene = parent / 'scenes' / ('index_%04d' % index)
        entries, acceptance = load(scene/'manifest.json'), load(scene/'acceptance.json')
        result = load(scene/'result.json')
        require(load(scene/'exit.json')['exit'] == 0, 'non-success ancestor')
        require(acceptance['status'] == result['status'] == 'verified' and acceptance['index'] == index,
                'ancestor receipt status/index')
        require(acceptance['manifest_sha256'] == result['manifest_sha256'] == mh(entries),
                'ancestor manifest binding')
        require(acceptance['files'] == result['files'] == len(entries) and
                acceptance['bytes'] == result['bytes'] == sum(e['bytes'] for e in entries),
                'ancestor receipt counts')
        require(acceptance['independent_destination_readback'] is True and acceptance['source_verified'] is True and
                result['all_destination_size_sha256'] is True and result['all_source_stable_sha256'] is True,
                'ancestor missing verification')
        inherited.append(dict(index=index, manifest_sha256=mh(entries),
                              acceptance_sha256=digest(scene/'acceptance.json')))
    return inherited


@contextlib.contextmanager
def sole_writer(plan):
    # Existing SAME inode, not a new lock in the successor directory.
    with safe_path(Path(plan['original_root'])/'writer.lock').open('r') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield lock


def catalog_check(plan, catalog, verified):
    require(catalog['identity'] == plan['source_identity'] and catalog['total'] == plan['total'],
            'source identity/total changed')
    done, failures, pending = catalog['completed'], catalog.get('failed', []), catalog.get('pending', [])
    failed = [e['index'] for e in failures]
    require(failures == plan['failed'], 'method-failure accounting changed')
    for values in (done, failed, pending):
        require(all(type(i) is int for i in values) and len(set(values)) == len(values), 'duplicate scene accounting')
    require(not (set(done) & set(failed) or set(done) & set(pending) or set(failed) & set(pending)),
            'overlapping scene accounting')
    require(len(done) + len(failed) + len(pending) == plan['total'], 'incomplete scene accounting')
    require(set(done + failed + pending) == set(plan['scene_indices']), 'campaign scene set changed')
    require(set(verified + plan['prior_verified']) <= set(done), 'accepted scene vanished')
    terminal = catalog['status'] in ('completed', 'completed-with-method-failure')
    if terminal:
        require(not pending and len(done) == plan['total'] - len(failed), 'premature terminal source')
    return terminal


def destinations(plan, index, entries, complete=False) -> dict[str, Any]:
    require(bool(entries), 'empty manifest')
    seen, missing, existing = set(), [], []
    for n, entry in enumerate(entries):
        name = entry['destination_relative']
        require(name.startswith('photorealistic/index_%04d/' % index) and name not in seen,
                'manifest scene/path collision')
        seen.add(name)
        require(type(entry['bytes']) is int and entry['bytes'] >= 0 and
                len(entry['sha256']) == 64 and all(c in '0123456789abcdef' for c in entry['sha256']),
                'malformed manifest entry')
        p = relative(Path(plan['destination_root']), name)
        if p.exists():
            before = signature(p)
            require(p.is_file() and before[2] == entry['bytes'] and digest(p) == entry['sha256'] and
                    signature(p) == before, 'destination collision/change: ' + name)
            existing.append(n)
        else:
            missing.append(n)
    require(not complete or not missing, 'destination incomplete')
    return dict(existing=existing, missing=missing, missing_bytes=sum(entries[i]['bytes'] for i in missing))


def query(root, request):
    # Existing pinned original key/forced command; no shell/trust changes.
    result = subprocess.run(direct.ssh_argv(root), input=encode(request), capture_output=True, timeout=1200)
    with (root/'source-stderr.log').open('ab') as out:
        out.write(result.stderr)
    require(result.returncode == 0, 'source request failed exit' + str(result.returncode))
    return json.loads(result.stdout)


def transfer(attempt, lock_fd: int):
    require(type(lock_fd) is int, 'original writer lock descriptor required')
    with (attempt/'driver.log').open('xb') as out:
        subprocess.run([sys.executable, '-u', str(attempt/'direct_pull.py'), 'pull'],
                       stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, check=True,
                       pass_fds=(lock_fd,))


def source_verify(root, index, entries, query_fn):
    # Original nas_stream.digest already checks all FIVE stat fields before/after.
    result = query_fn(root, dict(mode='verify', scene=index, indices=list(range(len(entries)))))
    require(result['verified'] == len(entries) and result['manifest_sha256'] == mh(entries),
            'source verify binding')


def copy_pinned(plan, root, names):
    parent = Path(plan['original_root'])
    for name in names:
        data = (parent/name).read_bytes()
        require(hashlib.sha256(data).hexdigest() == plan['original_files'][name]['sha256'], 'copy pin changed')
        with (root/name).open('xb') as out:
            out.write(data)


def one_scene(plan, root, index, entries, query_fn=query, transfer_fn=None):
    if not callable(transfer_fn):
        raise RuntimeError('lock-bound transfer callback required')
    selection = destinations(plan, index, entries)
    if index == plan['first_scene']:
        parent_entries = load(Path(plan['original_root'])/'scenes/index_0920/manifest.json')
        require(entries == parent_entries and len(entries) == plan['expected_first_files'] and
                sum(e['bytes'] for e in entries) == plan['expected_first_bytes'], 'frozen first manifest changed')
        require(len(selection['existing']) == plan['expected_published_files'] and
                len(selection['missing']) == plan['expected_missing_files'] and
                selection['missing_bytes'] == plan['expected_missing_bytes'], 'first pathset changed')
    source_verify(root, index, entries, query_fn)
    original_checks(plan)
    scene = relative(root, 'scenes/index_%04d' % index)
    scene.mkdir(parents=True, exist_ok=False)
    attempt = scene / plan['attempt_name']
    attempt.mkdir(exist_ok=False)
    copy_pinned(plan, attempt, ['direct_pull.py', 'nas_stream.py', 'endpoint.json', 'known_hosts'])
    write_once(attempt/'manifest.json', entries)
    write_once(attempt/'settings.json', dict(connections=2, scene=index,
               key_path=load(Path(plan['original_root'])/'settings.json')['key_path']))
    write_once(scene/'selection-before.json', selection)
    transfer_fn(attempt)
    result, outcome = load(attempt/'result.json'), load(attempt/'exit.json')
    require(outcome['exit'] == 0 and result['status'] == 'verified' and
            result['all_destination_size_sha256'] is True and result['all_source_stable_sha256'] is True and
            result['manifest_sha256'] == mh(entries) and result['files'] == len(entries) and
            result['bytes'] == sum(e['bytes'] for e in entries), 'transfer receipt binding')
    require(result['existing_verified_files'] == len(selection['existing']) and
            result['missing_transferred_bytes'] == selection['missing_bytes'], 'unexpected transfer selection')
    source_verify(root, index, entries, query_fn)
    destinations(plan, index, entries, complete=True)
    original_checks(plan)
    write_once(scene/'acceptance.json', dict(status='verified', utc=utc(), index=index,
               files=len(entries), bytes=sum(e['bytes'] for e in entries), manifest_sha256=mh(entries),
               independent_destination_readback=True, source_verified=True, source_stable_sha256=True,
               parent_root=plan['original_root'], attempt=plan['attempt_name'], cleanup_performed=False))


def authorize(root, plan_path, approval_path):
    plan, approval = load(plan_path), load(approval_path)
    require(approval['approved_for_deployment'] is True and approval['plan_sha256'] == digest(plan_path),
            'missing exact plan approval')
    require(set(approval['runtime_hashes']) == {'successor.py', 'direct_pull.py', 'nas_stream.py', 'observe.py'},
            'incomplete runtime approval')
    for name, expected in approval['runtime_hashes'].items():
        require(digest(root/name) == expected, 'runtime code changed')
    require(root == safe_path(Path(plan['successor_root'])), 'successor root changed')
    require(plan['destination_root'] == '/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D', 'destination changed')
    return plan


def worker(root, plan_path, approval_path):
    plan = authorize(root, plan_path, approval_path)
    with sole_writer(plan) as lock:
        lineage = original_checks(plan)
        require(not (root/'queue-owner.json').exists() and not (root/'queue-exit.json').exists(), 'one-shot already used')
        write_once(root/'launch-intent.json', dict(utc=utc(), pid=os.getpid(), plan_sha256=digest(plan_path)))
        write_once(root/'inheritance.json', lineage)
        write_once(root/'queue-owner.json', dict(pid=os.getpid(), argv=sys.argv, started_utc=utc()))
        state: dict[str, Any] = dict(status='running', verified=list(plan['verified']), skipped_prior_verified=plan['prior_verified'],
                     failed=plan['failed'], inherited_root=plan['original_root'], started_utc=utc())
        try:
            while True:
                original_checks(plan)
                catalog = query(root, dict(mode='catalog'))
                terminal = catalog_check(plan, catalog, state['verified'])
                pending = sorted(set(catalog['completed']) - set(state['verified']) - set(plan['prior_verified']))
                state.update(updated_utc=utc(), source=catalog)
                if not pending:
                    state['status'] = 'completed-with-method-failure' if terminal else 'waiting-completed-scene'
                    direct.save(root/'queue-state.json', state)
                    if terminal:
                        write_once(root/'queue-exit.json', dict(exit=0, utc=utc(), status=state['status'],
                                   all_success=False, verified=state['verified'], failed=plan['failed'],
                                   skipped_prior_verified=plan['prior_verified']))
                        return
                    time.sleep(60)
                    continue
                index = pending[0]
                require(state['verified'] != plan['verified'] or index == plan['first_scene'], 'first scene order changed')
                state.update(status='transferring', current=index)
                direct.save(root/'queue-state.json', state)
                entries = query(root, dict(mode='freeze', scene=index))
                one_scene(plan, root, index, entries,
                          transfer_fn=lambda attempt: transfer(attempt, lock.fileno()))
                state['verified'].append(index)
                direct.save(root/'queue-state.json', state)
        except BaseException as exc:
            state.update(status='failed', error=repr(exc), updated_utc=utc())
            direct.save(root/'queue-state.json', state)
            write_once(root/'queue-exit.json', dict(exit=1, error=repr(exc), utc=utc()))
            traceback.print_exc()
            raise


if __name__ == '__main__':
    require(len(sys.argv) == 4 and sys.argv[1] == 'worker', 'worker PLAN APPROVAL required')
    worker(Path(__file__).resolve().parent, Path(sys.argv[2]), Path(sys.argv[3]))
