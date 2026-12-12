"""Manifest-bound binary SSH relay. No source deletion or canonical overwrite.

Run sender/receiver via python -c with this module's text. The sender accepts a
JSON list on stdin and emits a length-prefixed manifest followed by exact bytes.
Receiver checks the manifest SHA supplied by the local owner, incoming hashes,
and an independent post-transfer reread. Interrupted temporary files are kept.
"""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import sys
import time
import uuid

CHUNK = 1024 * 1024


def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def safe_path(path):
    p = Path(path)
    assert p.is_absolute(), str(p)
    for a in [p, *p.parents]:
        assert not a.is_symlink(), str(a)
    return p


def signature(p):
    s = p.stat()
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def digest(p):
    before = signature(p)
    h = hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda: f.read(CHUNK), b''):
            h.update(b)
    assert signature(p) == before, 'changed while hashing: ' + str(p)
    return h.hexdigest()


def encode(entries):
    return json.dumps(entries, sort_keys=True, separators=(',', ':')).encode()


def send(entries, out):
    data = encode(entries)
    out.write(str(len(data)).encode() + b'\n' + data)
    out.flush()
    for e in entries:
        p = safe_path(e['source'])
        before = signature(p)
        assert p.is_file() and before[2] == e['bytes'], str(p)
        h = hashlib.sha256()
        with p.open('rb') as f:
            remaining = e['bytes']
            while remaining:
                b = f.read(min(CHUNK, remaining))
                assert b, 'source truncated'
                h.update(b)
                out.write(b)
                remaining -= len(b)
            assert not f.read(1), 'source grew'
        assert h.hexdigest() == e['sha256'], 'source SHA mismatch: ' + str(p)
        assert signature(p) == before, 'source changed: ' + str(p)
    out.flush()


def receive(inp, root, expected_manifest_sha, emit):
    started, mono = utc(), time.monotonic()
    n = int(inp.readline(32))
    assert 0 < n < 16_000_000
    data = inp.read(n)
    assert len(data) == n and hashlib.sha256(data).hexdigest() == expected_manifest_sha
    entries = json.loads(data)
    root = safe_path(root)
    seen = set()
    # Validate every path and every existing collision before writing anything.
    for e in entries:
        rel = PurePosixPath(e['destination_relative'])
        assert not rel.is_absolute() and '..' not in rel.parts and rel.parts
        assert str(rel) not in seen
        seen.add(str(rel))
        p = safe_path(root / str(rel))
        if p.exists():
            assert p.is_file() and p.stat().st_size == e['bytes'] and digest(p) == e['sha256'], 'existing mismatch: ' + str(p)
    total = written = skipped = 0
    last = time.monotonic()
    for i, e in enumerate(entries):
        p = safe_path(root / e['destination_relative'])
        p.parent.mkdir(parents=True, exist_ok=True)
        exists = p.exists()
        temporary = p.with_name('.' + p.name + '.relay-partial-' + uuid.uuid4().hex)
        f = None if exists else temporary.open('xb')
        h = hashlib.sha256()
        try:
            remaining = e['bytes']
            while remaining:
                b = inp.read(min(CHUNK, remaining))
                assert b, 'incoming truncated; preserve partial'
                remaining -= len(b)
                total += len(b)
                h.update(b)
                if f:
                    f.write(b)
                    written += len(b)
                if time.monotonic() - last >= 10:
                    emit(dict(event='progress', utc=utc(), monotonic=time.monotonic(), received_bytes=total, written_bytes=written, completed_files=i, current=e['destination_relative']))
                    last = time.monotonic()
            assert h.hexdigest() == e['sha256'], 'incoming SHA mismatch'
            if f:
                f.flush()
                os.fsync(f.fileno())
                f.close()
                # Atomic no-replace publication, including on NFS. Only our own
                # verified temporary link is removed; existing assets untouched.
                os.link(str(temporary), str(p))
                temporary.unlink()
            else:
                skipped += 1
        finally:
            if f and not f.closed:
                f.close()
    assert not inp.read(1), 'unexpected trailing bytes'
    transfer_end, transfer_mono = utc(), time.monotonic()
    emit(dict(event='transfer_complete', utc=transfer_end, received_bytes=total, written_bytes=written, transfer_seconds=transfer_mono-mono))
    verified = []
    for e in entries:
        p = safe_path(root / e['destination_relative'])
        assert p.stat().st_size == e['bytes'] and digest(p) == e['sha256'], 'destination reread mismatch'
        verified.append({k: e[k] for k in ('destination_relative', 'bytes', 'sha256')})
    ended = time.monotonic()
    emit(dict(event='verified', started_utc=started, ended_utc=utc(), started_monotonic=mono, ended_monotonic=ended, transfer_ended_utc=transfer_end, transfer_seconds=transfer_mono-mono, verification_seconds=ended-transfer_mono, total_seconds=ended-mono, logical_bytes=total, written_bytes=written, skipped_files=skipped, files=len(entries), transfer_bytes_per_second=total/(transfer_mono-mono), manifest_sha256=expected_manifest_sha, verified_entries=verified))


if __name__ == '__main__':
    if sys.argv[1] == 'send':
        send(json.load(sys.stdin), sys.stdout.buffer)
    elif sys.argv[1] == 'receive':
        receive(sys.stdin.buffer, sys.argv[2], sys.argv[3], lambda e: print(json.dumps(e), flush=True))
    else:
        raise SystemExit('unknown mode')
