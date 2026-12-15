"""Single-owner, fail-closed local CAS preservation using canonical Vast rsync adapter.

No source writes, deletion, signals, NAS access, or automatic retry. Recovery
requires explicit verified prefix evidence and a new versioned attempt directory.
The JSON resolver preserves every original file path and logical artifact alias.
"""
import argparse
import base64
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import time
import zlib


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def digest(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def matches(p, e):
    p = Path(p)
    return p.is_file() and not p.is_symlink() and p.stat().st_size == e['bytes'] and digest(p) == e['sha256']


def atomic_json(p, value):
    p = Path(p)
    tmp = p.with_name(p.name + '.new')
    with tmp.open('w') as f:
        json.dump(value, f, indent=2, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, p)
    fd = os.open(p.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def stat_code(entries):
    payload = base64.b64encode(zlib.compress(json.dumps([(e['source'], e['stat']) for e in entries]).encode())).decode()
    return "import json,base64,zlib;from pathlib import Path\nentries=json.loads(zlib.decompress(base64.b64decode(%r)))\nfor name,expected in entries:\n s=Path(name).stat();actual=[s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns]\n if actual!=expected:raise RuntimeError('Source changed: '+name)\nprint('SOURCE_STAT_PASS',len(entries))" % payload


def verify_receipt(destination, scene, manifest_sha):
    """Accepted receipts are immutable; verify their exact resolver before skip."""
    r = json.loads((destination / (scene['label'] + '-receipt.json')).read_text())
    resolver = json.loads((destination / (scene['label'] + '-resolver.json')).read_text())
    assert r['status'] == 'LOCAL_VERIFIED' and r['manifest_sha256'] == manifest_sha
    assert resolver['manifest_sha256'] == manifest_sha
    assert resolver['logical'] == scene['logical'] and resolver['symlinks'] == scene['symlinks']
    expected = {e['source']: e for e in scene['entries']}
    assert len(resolver['files']) == len(expected)
    assert {e['source'] for e in resolver['files']} == set(expected)
    for e in resolver['files']:
        assert all(e[k] == v for k, v in expected[e['source']].items())
        assert matches(e['local'], e), 'Accepted content changed'


def reuse_stage(stage, scene, selected, evidence_path, manifest_sha):
    """Reuse only full hashes; partial evidence never constitutes acceptance."""
    entries = {e['source'].lstrip('/'): e for e in scene['entries']}
    reused = []
    for q in stage.rglob('*'):
        if not q.is_file():
            continue
        assert not q.is_symlink(), 'Staged symlink forbidden'
        rel = q.relative_to(stage).as_posix()
        if '/.rsync-partials/' in rel:
            e = entries.get(rel.replace('/.rsync-partials/', '/'))
            proof = json.loads(Path(evidence_path).read_text()) if evidence_path else {}
            assert e and proof.get('instance') == 65255216
            assert proof.get('manifest_sha256') == manifest_sha
            assert proof.get('prefix_verified') and proof.get('returncode') == 0
            assert proof.get('partial') == str(q) and proof.get('source') == e['source']
            assert proof.get('bytes') == q.stat().st_size < e['bytes']
            assert proof.get('local_sha256') == digest(q), 'Partial changed; preserve and refuse resume'
            continue
        e = entries.get(rel)
        assert e and matches(q, e), 'Staged full file mismatch; preserve and refuse resume'
        selected[(e['sha256'], e['bytes'])] = str(q)
        reused.append({'path': str(q), 'bytes': e['bytes'], 'sha256': e['sha256']})
    return {'files': reused, 'count': len(reused), 'bytes': sum(e['bytes'] for e in reused)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--destination', required=True)
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--config', required=True)
    parser.add_argument('--recovery-attempt')
    parser.add_argument('--prefix-evidence')
    args = parser.parse_args()
    D = Path(args.destination).resolve()
    D.mkdir(parents=True, exist_ok=True)
    lock = (D / 'transfer.lock').open('a+')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BaseException:
        lock.close()
        raise
    os.set_inheritable(lock.fileno(), True)
    C = D
    if args.recovery_attempt:
        if not args.recovery_attempt.isalnum():
            raise ValueError('Attempt must be alphanumeric')
        C = D / 'attempts' / args.recovery_attempt
        C.mkdir(parents=True, exist_ok=False)
    start = time.monotonic()
    status = {'pid': os.getpid(), 'argv': sys.argv, 'start_utc': utc(), 'phase': 'local-dedupe', 'completed': []}
    atomic_json(C / 'owner.json', status)
    try:
        manifest_path = Path(args.manifest)
        manifest = json.loads(manifest_path.read_text())
        manifest_sha = digest(manifest_path)
        assert manifest['instance'] == 65255216
        assert len(manifest['scenes']) == 10
        assert not any(s['gaps'] for s in manifest['scenes']), 'Unresolved source artifact dependencies'
        # Index durable existing local bytes only, never count incomplete downloads.
        sizes = {e['bytes'] for s in manifest['scenes'] for e in s['entries']}
        candidates = {}
        for parent, dirs, files in os.walk('/home/pierce/research/LayerPano3D', followlinks=False):
            dirs[:] = [x for x in dirs if not any(t in x.lower() for t in ('partial', '.git')) and Path(parent) / x != D]
            for name in files:
                p = Path(parent) / name
                if p.is_symlink() or 'incomplete' in name.lower():
                    continue
                n = p.stat().st_size
                if n in sizes:
                    candidates.setdefault(n, []).append(p)
        local_hashes = {}
        object_dir = D / 'objects'
        object_dir.mkdir(exist_ok=True)
        selected = {}
        for s in manifest['scenes']:
            for e in s['entries']:
                key = (e['sha256'], e['bytes'])
                if key in selected:
                    continue
                obj = object_dir / e['sha256']
                if matches(obj, e):
                    selected[key] = str(obj)
                    continue
                for p in candidates.get(e['bytes'], []):
                    if p not in local_hashes:
                        local_hashes[p] = digest(p)
                    if local_hashes[p] == e['sha256']:
                        selected[key] = str(p)
                        break
        atomic_json(C / 'local-dedupe.json', {'utc': utc(), 'manifest_sha256': manifest_sha, 'verified_unique_files': len(selected), 'verified_unique_bytes': sum(k[1] for k in selected), 'locations': [{'sha256': k[0], 'bytes': k[1], 'path': v} for k, v in selected.items()]})
        import vast_ssh as v
        config = v.configuration(args.config)
        v.credentials(config)
        def command_ssh():
            a = v.arguments(['--config', args.config, '--non-interactive', '--id', '65255216', '--', 'true'])
            row = v.choose(v.query(config), a)
            assert row['id'] == 65255216
            host, port = v.endpoint(row)
            a.command = []
            return host, v.ssh_argv(config, row, a, host, port)
        env = dict(os.environ, SSH_ASKPASS_REQUIRE='never')
        for name in ('DISPLAY', 'WAYLAND_DISPLAY', 'SSH_ASKPASS'):
            env.pop(name, None)
        def source_check(scene, phase):
            host, ssh = command_ssh()
            p = subprocess.run(ssh + ['python3 -'], input=stat_code(scene['entries']), capture_output=True, text=True, timeout=180, env=env, pass_fds=(lock.fileno(),))
            atomic_json(C / (scene['label'] + '-' + phase + '.json'), {'utc': utc(), 'returncode': p.returncode, 'stdout': p.stdout, 'stderr': p.stderr})
            if p.returncode:
                raise RuntimeError('Source stability failed: ' + scene['label'])
        for scene in manifest['scenes']:
            label = scene['label']
            receipt = D / (label + '-receipt.json')
            if receipt.exists():
                if not args.recovery_attempt:
                    raise RuntimeError('Receipt exists; inspect before any new invocation: ' + label)
                verify_receipt(D, scene, manifest_sha)
                status['completed'].append(label)
                atomic_json(C / 'progress.json', status)
                continue
            source_check(scene, 'pretransfer')
            stage = D / 'staging' / label
            if args.recovery_attempt and stage.exists():
                reused = reuse_stage(stage, scene, selected, args.prefix_evidence, manifest_sha)
                atomic_json(C / (label + '-reuse.json'), reused)
            missing = {}
            resolver = []
            for e in scene['entries']:
                key = (e['sha256'], e['bytes'])
                if key not in selected:
                    missing.setdefault(key, e)
            budget = sum(e['bytes'] for e in missing.values())
            assert shutil.disk_usage(D).free > budget + 10_000_000_000, 'Local disk admission failed'
            stage = D / 'staging' / label
            if stage.exists() and not args.recovery_attempt:
                raise RuntimeError('Existing staging/partial requires explicit prefix inspection: ' + str(stage))
            stage.mkdir(parents=True, exist_ok=bool(args.recovery_attempt))
            files = C / (label + '-files.txt')
            files.write_text(''.join(e['source'].lstrip('/') + '\n' for e in missing.values()))
            status.update(phase='transfer', scene=label, missing_unique_files=len(missing), missing_unique_bytes=budget, transfer_start_utc=utc())
            atomic_json(C / 'progress.json', status)
            t = time.monotonic()
            if missing:
                host, ssh = command_ssh()
                cmd = ['/usr/bin/rsync', '-r', '--partial-dir=.rsync-partials', '--timeout=600', '--stats', '--info=progress2', '--files-from=' + str(files), '-e', shlex.join(ssh[:-1]), host + ':/', str(stage) + '/']
                with (C / (label + '-rsync.log')).open('x') as log:
                    p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=env, pass_fds=(lock.fileno(),))
                    status.update(receiver_pid=p.pid, receiver_argv=cmd)
                    atomic_json(C / 'progress.json', status)
                    rc = p.wait(timeout=21600)
                if rc:
                    raise RuntimeError('rsync exit %d; partials retained; no automatic replay' % rc)
            transfer_seconds = time.monotonic() - t
            status.update(phase='destination-size-SHA', transfer_seconds=transfer_seconds, receiver_pid=None)
            atomic_json(C / 'progress.json', status)
            t = time.monotonic()
            for key, e in missing.items():
                p = stage / e['source'].lstrip('/')
                if not matches(p, e):
                    raise RuntimeError('Destination mismatch: ' + str(p))
                obj = object_dir / e['sha256']
                if obj.exists():
                    if not matches(obj, e):
                        raise RuntimeError('CAS collision: ' + str(obj))
                else:
                    # Rename only this new, fully verified receiver output.
                    os.rename(p, obj)
                    with obj.open('rb') as durable:
                        os.fsync(durable.fileno())
                selected[key] = str(obj)
            for e in scene['entries']:
                local = selected[(e['sha256'], e['bytes'])]
                if not matches(local, e):
                    raise RuntimeError('Resolver content verification failed: ' + local)
                resolver.append(dict(e, local=local, source_uri='vast://65255216' + e['source']))
            for link in scene['symlinks']:
                assert link['target'] in {e['source'] for e in resolver}, 'Symlink dependency missing'
            source_check(scene, 'posttransfer')
            verification_seconds = time.monotonic() - t
            if receipt.exists() or (D / (label + '-resolver.json')).exists():
                raise RuntimeError('Refusing to overwrite existing acceptance')
            atomic_json(D / (label + '-resolver.json'), {'schema': 'local-preservation/resolver-v1', 'manifest_sha256': manifest_sha, 'files': resolver, 'logical': scene['logical'], 'symlinks': scene['symlinks']})
            atomic_json(receipt, {'status': 'LOCAL_VERIFIED', 'NAS_status': 'UNVERIFIED_UNCHANGED', 'utc': utc(), 'manifest_sha256': manifest_sha, 'scene': label, 'logical_files': len(resolver), 'logical_bytes': sum(e['bytes'] for e in resolver), 'transferred_unique_files': len(missing), 'transferred_unique_bytes': budget, 'transfer_seconds': transfer_seconds, 'verification_seconds': verification_seconds, 'source_stat_before_after': 'PASS', 'all_destination_size_SHA': 'PASS', 'logical_resolver': 'PASS', 'original_native0568': 'method_failed_unchanged'})
            status['completed'].append(label)
            atomic_json(C / 'progress.json', status)
            print(utc(), label, 'LOCAL_VERIFIED', budget, 'bytes', transfer_seconds, 'transfer_seconds', flush=True)
        atomic_json(C / 'exit.json', {'exit_code': 0, 'utc': utc(), 'completed': status['completed'], 'elapsed_seconds': time.monotonic() - start, 'NAS_complete': False})
    except BaseException as ex:
        atomic_json(C / 'exit.json', {'exit_code': 1, 'utc': utc(), 'error': repr(ex), 'status': status, 'no_automatic_retry': True})
        raise
    finally:
        lock.close()


if __name__ == '__main__':
    sys.path.insert(0, '/home/pierce/vast-ssh-workflow')
    main()
