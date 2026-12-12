"""Explicit one-shot recovery after inspecting a failed direct attempt.

No auto-retry, key changes, bulk relay, source cleanup, or canonical overwrite.
The immutable manifest and existing controller are reused. All old attempt
receipts are archived; canonical files and interrupted payloads remain in place.
"""
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess


def resume(root, expected_exit, manifest_sha, *, launch=True, proc_root=Path('/proc')):
    root=Path(root)
    assert not root.is_symlink()
    with (root/'writer.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        assert not (root/'recovery-launch.json').exists(), 'inspect recovery before another retry'
        raw=(root/'exit.json').read_bytes()
        assert json.loads(raw)==expected_exit and expected_exit['exit']==1
        entries=json.loads((root/'manifest.json').read_text())
        normalized=json.dumps(entries,sort_keys=True,separators=(',',':')).encode()
        assert hashlib.sha256(normalized).hexdigest()==manifest_sha
        assert not (root/'result.json').exists(), 'unexpected success receipt'
        for name in ['owner.json','ssh-process-0.json','ssh-process-1.json']:
            p=root/name
            if p.exists():
                pid=json.loads(p.read_text())['pid']
                cmd=proc_root/str(pid)/'cmdline'
                assert not cmd.exists() or not cmd.read_bytes(), 'recorded process still live; inspect identity'
        archive=root/'attempt-history'/'failed-20261212T142036Z'
        archive.mkdir(parents=True,exist_ok=False)
        names=['owner.json','selection.json','exit.json','driver.log','progress.jsonl',
               'ssh-process-0.json','ssh-process-1.json','source-0-stderr.log','source-1-stderr.log',
               'source-stderr.log','transferred-result-0.json','transferred-result-1.json']
        records={}
        for name in names:
            p=root/name
            if p.exists():
                assert p.is_file() and not p.is_symlink()
                records[name]=dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
                p.rename(archive/name)
        receipt=dict(archive=str(archive),previous_exit=expected_exit,archived_files=records,
                     utc=dt.datetime.now(dt.timezone.utc).isoformat(),manifest_sha256=manifest_sha,
                     canonical_assets_untouched=True,task_credentials_unchanged=True)
        (archive/'archive-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        for name,record in records.items():
            p=archive/name
            assert p.stat().st_size==record['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==record['sha256']
        # Never transfer while the recovery helper still owns the shared lock.
    if launch:
        argv=['/usr/bin/python3','-u',str(root/'direct_pull.py'),'pull']
        with (root/'driver.log').open('xb') as log:
            child=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
                                   cwd=root,start_new_session=True,close_fds=True)
        receipt.update(pid=child.pid,argv=argv)
    with (root/'recovery-launch.json').open('x') as out:
        json.dump(receipt,out,indent=2)
    return receipt
