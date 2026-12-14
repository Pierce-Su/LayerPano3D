"""PM-authorized ONE 3520->0833 capacity handoff, not a global timeout.

Authenticated controller channel still supplies trust. Full hashes are never
replaced by stat checks. Stat identity is checked again at the final boundary;
rechecking it cannot refresh the original issuance or extend its expiry.
"""
import hashlib
import json
import os
import time
import offload_remote as remote

POLICY = 'layerpano-t_07c283e2-3520-to-0833-7200/v1'
PINS_SHA256 = '07c77b08acbce728d69598cf19b00cbc66ffb3f253470b5ac6becfb76a28665b'
PREDECESSOR = '352032b855f2011308f237de668036cfad8da481dd5454807d4bbb7f7049f69c'
OUTPUT = '/workspace/outputs/layerpano3d-vvt-batch70-65255216'
DATA_ROOT = '/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D'
STAT_FIELDS = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
SECONDS = 7200


def limit(request):
    pins = request['manifests']
    if (request.get('freshness_policy') != POLICY or not isinstance(pins, list)
            or len(pins) != 38 or any(not isinstance(p, str) for p in pins)
            or remote.digest(sorted(pins)) != PINS_SHA256):
        raise RuntimeError('Unapproved campaign freshness scope')
    return SECONDS


def check_plan(plan):
    if (plan.get('resume_identity') != PREDECESSOR or plan.get('output') != OUTPUT
            or plan['offload_remote'].get('freshness_policy') != POLICY):
        raise RuntimeError('Campaign freshness plan scope changed')
    limit(dict(freshness_policy=POLICY, manifests=list(plan['offload_manifests'].values())))


def stat_identity(path):
    st = path.stat()
    return [getattr(st, field) for field in STAT_FIELDS]


def guard(request):
    import offload_boundary as boundary
    boundary.context(request)


class Deadline:
    """Original wall expiry plus non-renewable server-local monotonic budget."""
    def __init__(self, request):
        guard(request)
        self.request = request
        self.until = time.monotonic() + request['expires'] - time.time()

    def __call__(self):
        guard(self.request)
        if time.monotonic() > self.until:
            raise RuntimeError('Campaign monotonic deadline expired')


def stable(path, request, deadline=None):
    check = Deadline(request) if deadline is None else deadline
    check()
    before = stat_identity(path)
    h = hashlib.sha256()
    with path.open('rb') as f:
        fst = os.fstat(f.fileno())
        if [getattr(fst, k) for k in STAT_FIELDS] != before:
            raise RuntimeError('NAS file changed before open')
        while True:
            check()
            block = f.read(4 * 1024 * 1024)
            check()  # a blocked NAS read cannot yield an expired proof
            if not block:
                break
            h.update(block)
    after = stat_identity(path)
    if before != after:
        raise RuntimeError('NAS identity changed during full hash')
    return dict(bytes=after[2], sha256=h.hexdigest()), after


def collector_lock(server):
    import fcntl
    from pathlib import Path
    lock = (Path(server['control_root'])/'capacity-3520-7200-collector.lock').open('a')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BaseException:
        lock.close()
        raise
    return lock


def attest(request, server):
    guard(request)
    with collector_lock(server):
        return _attest(request, server)


def _attest(request, server):
    import offload_boundary as boundary
    guard(request)
    if server['data_root'] != DATA_ROOT:
        raise RuntimeError('Campaign NAS root changed')
    started = time.time()
    deadline = Deadline(request)
    identities, responses = {}, {}
    for pin in request['manifests']:
        guard(request)
        approved = server['manifests'][pin]
        entries = json.loads(remote.safe(server['control_root'], approved['manifest']).read_text())
        if remote.digest(entries) != pin:
            raise RuntimeError('Unpinned campaign manifest')
        seen = {}
        def hash_file(path):
            actual, identity = stable(path, request, deadline)
            seen[str(path.relative_to(server['data_root']))] = identity
            return actual
        responses[pin] = remote.serve(dict(protocol=remote.PROTOCOL,
            manifest_sha256=pin, paths=[e['destination_relative'] for e in entries]), server, hash_file=hash_file)
        identities[pin] = seen
    snapshot = dict(protocol=boundary.PROTOCOL, request=request, started=started,
        finished=boundary.context(request), responses=responses, stat_identities=identities,
        semantics='controller-preverified boundary snapshot; not live NAS access')
    return _stability(snapshot, server, deadline)


def payload_digest(snapshot):
    return remote.digest({k: v for k, v in snapshot.items() if k != 'stability'})


def stability(snapshot, server):
    guard(snapshot['request'])
    with collector_lock(server):
        return _stability(snapshot, server)


def _stability(snapshot, server, deadline=None):
    """White-local readback of EVERY pinned path and manifest/acceptance.

    Returns a new receipt, never a renewed request. No hash-skipping substitute
    for attest. Run again after source hashing, immediately before exact cleanup.
    """
    request = snapshot['request']
    guard(request)
    if server['data_root'] != DATA_ROOT:
        raise RuntimeError('Campaign NAS root changed')
    if set(snapshot['responses']) != set(request['manifests']) or set(snapshot['stat_identities']) != set(request['manifests']):
        raise RuntimeError('Incomplete campaign snapshot')
    deadline = Deadline(request) if deadline is None else deadline
    started, files = time.time(), 0
    for pin in request['manifests']:
        guard(request)
        response = snapshot['responses'][pin]
        identities = snapshot['stat_identities'][pin]
        by_path = {e['destination_relative']: e for e in response['entries']}
        if set(identities) != {e['destination_relative'] for e in response['entries']}:
            raise RuntimeError('Incomplete NAS stat identities')
        def check_file(path):
            nonlocal files
            deadline()
            rel = str(path.relative_to(server['data_root']))
            identity = identities[rel]
            if len(identity) != len(STAT_FIELDS) or any(type(v) is not int for v in identity):
                raise RuntimeError('NAS stat fields unavailable')
            if stat_identity(path) != identity:
                raise RuntimeError('NAS identity changed after full hash')
            files += 1
            entry = by_path[rel]
            if entry['bytes'] != identity[2]:
                raise RuntimeError('NAS size identity mismatch')
            return dict(bytes=entry['bytes'], sha256=entry['sha256'])
        actual = remote.serve(dict(protocol=remote.PROTOCOL, manifest_sha256=pin,
            paths=[e['destination_relative'] for e in response['entries']]), server, hash_file=check_file)
        if actual != response:
            raise RuntimeError('NAS pinned metadata changed after full hash')
    deadline()
    receipt = dict(payload_sha256=payload_digest(snapshot), started=started,
        finished=__import__('offload_boundary').context(request), files=files,
        fields=list(STAT_FIELDS))
    return dict(snapshot, stability=receipt)


def validate(snapshot, now):
    receipt = snapshot.get('stability', {})
    if (receipt.get('payload_sha256') != payload_digest(snapshot)
            or receipt.get('fields') != list(STAT_FIELDS)
            or receipt.get('files') != sum(len(r['entries']) for r in snapshot['responses'].values())
            or not snapshot['finished'] <= receipt.get('started', -1) <= receipt.get('finished', -1) <= now):
        raise RuntimeError('Missing or invalid final NAS stability receipt')
