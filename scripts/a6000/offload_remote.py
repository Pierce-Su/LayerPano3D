"""Manifest-pinned read-only hash protocol. No payload transfer or local Path API."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

LIMIT = 2_000_000
PROTOCOL = 'nas-hash/v1'


def digest(entries):
    return hashlib.sha256(json.dumps(entries, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def safe(root, relative):
    rel = Path(relative)
    if rel.is_absolute() or not rel.parts or '..' in rel.parts or str(rel) != relative:
        raise RuntimeError('Unsafe remote path')
    root = Path(root)
    if not root.is_absolute():
        raise RuntimeError('Absolute root required')
    path = root / rel
    if any(p.is_symlink() for p in [path, *path.parents]):
        raise RuntimeError('Symlink remote path')
    if not path.is_file():
        raise RuntimeError('Remote file unavailable')
    return path


def stable(path):
    before = path.stat()
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(block)
    after = path.stat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
        raise RuntimeError('Remote file changed')
    return dict(bytes=after.st_size, sha256=h.hexdigest())


def serve(request, config, hash_file=None):
    """config is server-owned; client cannot nominate roots or manifest files."""
    if set(request) != {'protocol', 'manifest_sha256', 'paths'} or request['protocol'] != PROTOCOL:
        raise RuntimeError('Unsupported request')
    pin = request['manifest_sha256']
    approved = config['manifests'][pin]
    entries = json.loads(safe(config['control_root'], approved['manifest']).read_text())
    acceptance = json.loads(safe(config['control_root'], approved['acceptance']).read_text())
    if digest(entries) != pin or acceptance.get('manifest_sha256') != pin or acceptance.get('status') != 'verified' or acceptance.get('source_verified') is not True or acceptance.get('independent_destination_readback') is not True or acceptance.get('files') != len(entries) or acceptance.get('bytes') != sum(e['bytes'] for e in entries):
        raise RuntimeError('Unverified remote manifest/acceptance')
    by_path = {e['destination_relative']: e for e in entries}
    paths = request['paths']
    if not isinstance(paths, list) or not paths or len(set(paths)) != len(paths) or len(by_path) != len(entries):
        raise RuntimeError('Invalid request paths')
    result = []
    for rel in paths:
        expected = by_path[rel]  # not in manifest => reject, never arbitrary read
        actual = (stable if hash_file is None else hash_file)(safe(config['data_root'], rel))
        if actual != dict(bytes=expected['bytes'], sha256=expected['sha256']):
            raise RuntimeError('Remote bytes mismatch')
        result.append(dict(destination_relative=rel, **actual))
    return dict(protocol=PROTOCOL, manifest_sha256=pin, acceptance=acceptance, entries=result)


def command(config):
    if config['transport'] == 'local-test':
        # Explicit fixture mode, never selected implicitly by production.
        return [sys.executable, str(Path(__file__).absolute()), 'serve', config['server_config']]
    if config['transport'] != 'ssh':
        raise RuntimeError('Unsupported transport')
    # Dedicated forced-command key. Empty SSH command: server selects only reader.
    for key in ('host', 'user'):
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', config[key]):
            raise RuntimeError('Invalid SSH endpoint')
    if type(config['port']) is not int or not 1 <= config['port'] <= 65535:
        raise RuntimeError('Invalid port')
    for key in ('identity_file', 'known_hosts'):
        if not Path(config[key]).is_absolute() or not Path(config[key]).is_file():
            raise RuntimeError('Explicit credential/trust file required')
    return ['/usr/bin/ssh', '-F', '/dev/null', '-T', '-o', 'BatchMode=yes',
            '-o', 'StrictHostKeyChecking=yes', '-o', 'IdentitiesOnly=yes',
            '-o', 'IdentityAgent=none', '-o', 'PasswordAuthentication=no',
            '-o', 'KbdInteractiveAuthentication=no', '-o', 'ClearAllForwardings=yes',
            '-o', 'ForwardAgent=no', '-o', 'GlobalKnownHostsFile=/dev/null',
            '-o', 'UpdateHostKeys=no', '-o', 'VerifyHostKeyDNS=no',
            '-o', 'ConnectTimeout=15', '-o', 'UserKnownHostsFile='+config['known_hosts'],
            '-i', config['identity_file'], '-p', str(config['port']), config['user']+'@'+config['host']]


def verify(config, pin, entries, acceptance):
    if digest(entries) != pin:
        raise RuntimeError('Unpinned request')
    if config.get('transport') == 'boundary-snapshot':
        import offload_boundary
        return offload_boundary.snapshot_response(config, pin, entries, acceptance)
    timeout = config.get('timeout_seconds', 120)
    if type(timeout) not in (int, float) or not 0 < timeout <= 3600:
        raise RuntimeError('Invalid timeout')
    request = dict(protocol=PROTOCOL, manifest_sha256=pin,
                   paths=[e['destination_relative'] for e in entries])
    raw = json.dumps(request).encode()
    if len(raw) > LIMIT:
        raise RuntimeError('Request too large')
    # Bound memory use; never expose remote stderr (which may contain secrets).
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            result = subprocess.run(command(config), input=raw, stdout=out, stderr=err,
                                    timeout=timeout, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RuntimeError('Remote verification unavailable') from exc
        if result.returncode or out.tell() > LIMIT:
            raise RuntimeError('Remote verification failed')
        out.seek(0)
        try:
            response = json.load(out)
        except (ValueError, UnicodeError) as exc:
            raise RuntimeError('Invalid remote response') from exc
    expected = dict(protocol=PROTOCOL, manifest_sha256=pin, acceptance=acceptance,
                    entries=[dict(destination_relative=e['destination_relative'], bytes=e['bytes'], sha256=e['sha256']) for e in entries])
    if response != expected:
        raise RuntimeError('Remote attestation mismatch')
    return response


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['serve'])
    parser.add_argument('config', type=Path)
    args = parser.parse_args()
    request = sys.stdin.buffer.read(LIMIT + 1)
    if len(request) > LIMIT:
        raise RuntimeError('Request too large')
    print(json.dumps(serve(json.loads(request), json.loads(args.config.read_text()))))


if __name__ == '__main__':
    main()
