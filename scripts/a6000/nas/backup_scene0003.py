"""Single-owner durable scene0003 throughput measurement; no GPU job writes."""
import base64
import zlib
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import time
import traceback

from remote import BASE
from nas_stream import encode

ROOT = Path(__file__).resolve().parent
WHITE = ['ssh', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=15', '-o', 'ServerAliveInterval=30', '-o', 'ServerAliveCountMax=6', 'pierce@140.113.214.34']
DEST = '/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D'


def save(name, data):
    p = ROOT/name
    tmp = p.with_suffix('.new')
    tmp.write_text(json.dumps(data, indent=2)+'\n')
    tmp.replace(p)


def main():
    lock = (ROOT/'backup-scene0003.lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    assert not (ROOT/'backup-scene0003-exit.json').exists(), 'inspect previous exit before any replay'
    start = time.monotonic()
    started = dt.datetime.now(dt.timezone.utc).isoformat()
    entries = json.loads((ROOT/'nas-layout-and-sample-manifest.json').read_text())['sample_files']
    assert len(entries) == 1189 and sum(e['bytes'] for e in entries) == 14252966985
    sha = hashlib.sha256(encode(entries)).hexdigest()
    code = (ROOT/'nas_stream.py').read_text()
    # Canonical wrapper intentionally supplies DEVNULL, not caller stdin.
    # Only the small compressed metadata goes in argv; bulk stays a pipe.
    packed = base64.b64encode(zlib.compress(encode(entries))).decode()
    sender = code.split("if __name__ == '__main__':")[0] + '\nimport base64,zlib\nsend(json.loads(zlib.decompress(base64.b64decode(' + repr(packed) + '))), sys.stdout.buffer)\n'
    assert len(sender.encode()) < 120000, 'metadata exceeds safe argv size'
    transfer_config = ROOT/'vast-transfer-config.json'
    canonical = json.loads(Path(BASE[2]).read_text())
    scoped = json.loads(transfer_config.read_text())
    assert scoped == dict(canonical, command_timeout=21600), 'only task timeout may differ'
    transfer_base = list(BASE)
    transfer_base[2] = str(transfer_config)
    src_cmd = transfer_base + ['python3 -c '+shlex.quote(sender)]
    dst_cmd = WHITE + ['python3 -c '+shlex.quote(code)+' receive '+shlex.quote(DEST)+' '+sha]
    save('backup-scene0003-launch.json', dict(pid=os.getpid(), started_utc=started, started_monotonic=start, source_argv=src_cmd[:-1]+['python3 -c <nas_stream.py + compressed manifest>'], destination_host=WHITE[-1], destination_root=DEST, expected_manifest_sha256=sha, files=len(entries), logical_bytes=sum(e['bytes'] for e in entries)))
    try:
        with (ROOT/'backup-scene0003-source.log').open('ab') as se, (ROOT/'backup-scene0003-destination.log').open('ab') as de, (ROOT/'backup-scene0003-progress.jsonl').open('ab') as out:
            src = subprocess.Popen(src_cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=se)
            dst = subprocess.Popen(dst_cmd, stdin=src.stdout, stdout=out, stderr=de)
            src.stdout.close()
            save('backup-scene0003-processes.json', dict(driver_pid=os.getpid(), source_pid=src.pid, destination_pid=dst.pid))
            sr = src.wait()
            dr = dst.wait()
        assert sr == 0 and dr == 0, (sr, dr)
        reports = [json.loads(x) for x in (ROOT/'backup-scene0003-progress.jsonl').read_text().splitlines()]
        report = reports[-1]
        assert report['event'] == 'verified'
        expected = [{k:e[k] for k in ('destination_relative','bytes','sha256')} for e in entries]
        assert report['verified_entries'] == expected and report['manifest_sha256'] == sha
        save('backup-scene0003-result.json', report)
        save('backup-scene0003-exit.json', dict(exit=0, started_utc=started, ended_utc=dt.datetime.now(dt.timezone.utc).isoformat(), elapsed_seconds=time.monotonic()-start, source_exit=sr, destination_exit=dr, destination_all_size_sha_verified=True, source_stream_sha_stat_verified=True, cleanup_performed=False))
    except BaseException as e:
        save('backup-scene0003-exit.json', dict(exit=1, error=repr(e), ended_utc=dt.datetime.now(dt.timezone.utc).isoformat(), elapsed_seconds=time.monotonic()-start, cleanup_performed=False))
        traceback.print_exc()
        raise


if __name__ == '__main__':
    main()
