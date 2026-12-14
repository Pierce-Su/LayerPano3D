"""Trusted-controller preverified boundary snapshots, NOT live NAS access.

The existing authenticated control channel must deliver the JSON into a protected
local control directory. No signature/authentication is implied by a JSON hash.
No credentials, payload transport, deletion, signals or implicit launch/retry.
"""
import json
import math
from pathlib import Path
import re
import time
import offload_remote as remote

PROTOCOL = 'controller-preverified-boundary/v1'
# Cumulative serial-capacity snapshots contain many manifest responses; the
# per-manifest request/response ceiling remains remote.LIMIT (2 MB). Keep the
# aggregate bounded separately: the reviewed 38-pin campaign needs >2.9 MB.
SNAPSHOT_LIMIT = 8_000_000


def context(request, now=None):
    now = time.time() if now is None else now
    keys = {'protocol', 'nonce', 'launch_id', 'plan_identity', 'issued', 'expires', 'manifests'}
    if 'freshness_policy' in request:
        keys.add('freshness_policy')
    if set(request) != keys:
        raise RuntimeError('Invalid boundary request')
    if request['protocol'] != PROTOCOL:
        raise RuntimeError('Invalid boundary protocol')
    for key in ('nonce', 'launch_id', 'plan_identity'):
        if not isinstance(request[key], str) or not re.fullmatch('[0-9a-f]{64}', request[key]):
            raise RuntimeError('Invalid boundary identity')
    for key in ('issued', 'expires'):
        if type(request[key]) not in (int, float) or not math.isfinite(request[key]):
            raise RuntimeError('Invalid boundary time')
    maximum = window_seconds(request)
    if not request['issued'] <= now <= request['expires'] or not 0 < request['expires']-request['issued'] <= maximum:
        raise RuntimeError('Expired or future boundary request')
    pins = request['manifests']
    if not isinstance(pins, list) or not pins or len(set(pins)) != len(pins):
        raise RuntimeError('Invalid boundary manifests')
    if any(not isinstance(p, str) or not re.fullmatch('[0-9a-f]{64}', p) for p in pins):
        raise RuntimeError('Invalid manifest pin')
    return now


def window_seconds(request):
    if 'freshness_policy' not in request:
        return 900
    import capacity_3520_window as campaign
    return campaign.limit(request)


def attest(request, server):
    """Run on white: reopen exact manifests/acceptance AND hash every NAS entry."""
    context(request)
    if 'freshness_policy' in request:
        import capacity_3520_window as campaign
        return campaign.attest(request, server)
    responses = {}
    started = time.time()
    for pin in request['manifests']:
        approved = server['manifests'][pin]
        manifest = remote.safe(server['control_root'], approved['manifest'])
        entries = json.loads(manifest.read_text())
        if remote.digest(entries) != pin:
            raise RuntimeError('Unpinned boundary manifest')
        responses[pin] = remote.serve(dict(protocol=remote.PROTOCOL,
            manifest_sha256=pin, paths=[e['destination_relative'] for e in entries]), server)
    finished = context(request)
    return dict(protocol=PROTOCOL, request=request, started=started, finished=finished,
                responses=responses, semantics='controller-preverified boundary snapshot; not live NAS access')


def validate(snapshot, expected, plan_identity, pins, now=None):
    """Expected launch context is supplied by the new immutable plan, not JSON."""
    request = snapshot['request']
    now = context(request, now)
    if 'parent_proof' in expected:
        import capacity_3520_derived as derived
        derived.validate(snapshot, expected, now)
    elif 'proof_lineage' in snapshot:
        raise RuntimeError('Unpinned derived proof lineage')
    if (snapshot.get('protocol') != PROTOCOL or request['plan_identity'] != plan_identity
            or request.get('freshness_policy') != expected.get('freshness_policy')
            or request['nonce'] != expected['nonce'] or request['launch_id'] != expected['launch_id']
            or set(request['manifests']) != set(pins)
            or set(snapshot['responses']) != set(pins)):
        raise RuntimeError('Boundary launch/plan/manifest mismatch')
    if not request['issued'] <= snapshot['started'] <= snapshot['finished'] <= now <= request['expires']:
        raise RuntimeError('Boundary verification time mismatch')
    if 'freshness_policy' in request:
        import capacity_3520_window as campaign
        campaign.validate(snapshot, now)
    return snapshot


def snapshot_response(config, pin, entries, acceptance):
    path = remote.safe(str(Path(config['snapshot']).parent), Path(config['snapshot']).name)
    snapshot = json.loads(path.read_text())
    validate(snapshot, config, config['plan_identity'], config['manifest_pins'])
    response = snapshot['responses'][pin]
    expected = dict(protocol=remote.PROTOCOL, manifest_sha256=pin, acceptance=acceptance,
        entries=[dict(destination_relative=e['destination_relative'], bytes=e['bytes'], sha256=e['sha256']) for e in entries])
    if response != expected or remote.digest(entries) != pin:
        raise RuntimeError('Boundary response mismatch')
    return response


def collect(argv, request, timeout=900):
    """Controller-only explicit trusted-channel argv; no shell or asset bytes.

    A nonzero, timeout, malformed/oversized output never yields a usable snapshot.
    The caller chooses the previously approved admin control channel explicitly.
    """
    import subprocess
    import tempfile
    context(request)
    if (not isinstance(argv, list) or not argv or any(not isinstance(s, str) for s in argv)
            or type(timeout) not in (int, float) or not 0 < timeout <= window_seconds(request)):
        raise RuntimeError('Invalid controller transport')
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            result = subprocess.run(argv, input=json.dumps(request).encode(), stdout=out,
                                    stderr=err, timeout=timeout, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RuntimeError('Controller transport unavailable') from exc
        if result.returncode or out.tell() > SNAPSHOT_LIMIT:
            raise RuntimeError('Controller verification failed')
        out.seek(0)
        snapshot = json.load(out)
    if snapshot['request'] != request:
        raise RuntimeError('Controller request mismatch')
    return validate(snapshot, request, request['plan_identity'], request['manifests'])


def require_writer_stopped(state, exit_record, predecessor):
    if (not isinstance(exit_record, dict) or state.get('identity') != predecessor
            or exit_record.get('identity') != predecessor
            or state.get('pid') != exit_record.get('pid') or exit_record.get('exit') != 75
            or state.get('status') != 'paused' or state.get('safe_boundary') is not True):
        raise RuntimeError('Original writer not at verified safe pause')
    if type(state.get('pid')) is not int or state['pid'] <= 0 or (Path('/proc')/str(state['pid'])).exists():
        raise RuntimeError('Original writer still present or invalid')


def gate(root, plan, identity):
    """Called while holding the existing batch lock, before changing state.

    Consumes a launch ID even if later checks/models fail. Manual fresh nonce and
    NAS revalidation are required after any ambiguous/crashed launch, never retry.
    """
    config = dict(plan['offload_remote'], plan_identity=identity,
                  manifest_pins=list(plan['offload_manifests'].values()))
    if 'freshness_policy' in config:
        import capacity_3520_window as campaign
        campaign.check_plan(plan)
    snapshot = json.loads(remote.safe(str(Path(config['snapshot']).parent), Path(config['snapshot']).name).read_text())
    validate(snapshot, config, identity, config['manifest_pins'])
    state = json.loads((root/'state.json').read_text())
    exit_record = json.loads(remote.safe(str(root), plan.get('predecessor_exit', 'compact-driver-exit.json')).read_text())
    predecessor = plan['resume_identity']
    require_writer_stopped(state, exit_record, predecessor)
    target = root/'control'/('boundary-launch-'+config['launch_id']+'.json')
    with target.open('x') as f:
        json.dump(dict(identity=identity, nonce=config['nonce'], launch_id=config['launch_id'],
                       consumed=time.time(), predecessor=predecessor), f, sort_keys=True)
        f.flush()
        import os
        os.fsync(f.fileno())
    directory = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    return config


def main():
    import argparse
    import sys
    parser = argparse.ArgumentParser(description='White-local full hash verification; JSON metadata only')
    parser.add_argument('server', type=Path)
    args = parser.parse_args()
    raw = sys.stdin.buffer.read(remote.LIMIT+1)
    if len(raw) > remote.LIMIT:
        raise RuntimeError('Oversized request')
    print(json.dumps(attest(json.loads(raw), json.loads(args.server.read_text()))))


if __name__ == '__main__':
    main()
