"""White-owned direct pull; manifest-only forced reader, no shell or credentials.

Deployment must bind a fresh task public key to `source` with OpenSSH restrict,
expiry and forced-command. Private key lives only on white. Existing assets and
all interrupted partials are preserved. No generation code or source deletion.
"""
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
import threading
import concurrent.futures
from nas_stream import safe_path, signature, digest, encode, send, receive, CHUNK


def save(p, data):
    tmp=p.with_suffix('.new')
    tmp.write_text(json.dumps(data,indent=2)+'\n')
    tmp.replace(p)


def select(entries, indices):
    if not isinstance(indices,list) or not indices or len(indices)>len(entries):
        raise ValueError('invalid selection')
    if any(type(i) is not int or not 0<=i<len(entries) for i in indices) or len(set(indices))!=len(indices):
        raise ValueError('invalid indices')
    return [entries[i] for i in indices]


def source(root):
    assert os.environ.get('SSH_ORIGINAL_COMMAND')=='layerpano-pull-v1','forced reader only'
    entries=json.loads((root/'manifest.json').read_text())
    req=json.loads(sys.stdin.buffer.readline(65537))
    assert set(req)<= {'mode','indices'}
    selected=select(entries,req['indices'])
    if req['mode']=='pull':
        send(selected,sys.stdout.buffer)
    elif req['mode']=='verify':
        for e in selected:
            p=safe_path(e['source'])
            assert p.is_file() and p.stat().st_size==e['bytes'] and digest(p)==e['sha256']
        print(json.dumps(dict(verified=len(selected),manifest_sha256=hashlib.sha256(encode(selected)).hexdigest())))
    elif req['mode']=='probe':
        assert len(selected)==1
        e=selected[0]; p=safe_path(e['source']);before=signature(p)
        n=min(32*1024*1024,e['bytes'])
        with p.open('rb') as f:
            data=f.read(n)
        assert len(data)==n and signature(p)==before
        sys.stdout.buffer.write(data)
    else:
        raise ValueError('mode not allowed')


def ssh_argv(root):
    e=json.loads((root/'endpoint.json').read_text())
    assert e['instance_id']==65255216 and e['alias']=='vast-instance-65255216'
    opts=['BatchMode=yes','IdentitiesOnly=yes','IdentityAgent=none','ForwardAgent=no','PasswordAuthentication=no','KbdInteractiveAuthentication=no','StrictHostKeyChecking=yes','GlobalKnownHostsFile=/dev/null','UpdateHostKeys=no','CheckHostIP=no','HostKeyAlias='+e['alias'],'UserKnownHostsFile='+str(root/'known_hosts'),'ConnectTimeout=15','ServerAliveInterval=15','ServerAliveCountMax=4','ClearAllForwardings=yes','ControlMaster=no','ControlPath=none','ProxyCommand=none','ProxyJump=none','PermitLocalCommand=no']
    argv=['/usr/bin/ssh','-F','/dev/null','-T']
    for o in opts:argv+=['-o',o]
    return argv+['-i',str(Path.home()/json.loads((root/'settings.json').read_text()).get('key_path','.ssh/layerpano-t_07c283e2-direct0003')),'-p',e['port'],e['user']+'@'+e['host'],'layerpano-pull-v1']


def request(root, mode, indices, err):
    p=subprocess.Popen(ssh_argv(root),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err)
    p.stdin.write(encode(dict(mode=mode,indices=indices,**({'scene':json.loads((root/'settings.json').read_text())['scene']} if 'scene' in json.loads((root/'settings.json').read_text()) else {})))+b'\n');p.stdin.close()
    return p


def probe(root):
    entries=json.loads((root/'manifest.json').read_text())
    i=max(range(len(entries)),key=lambda i:entries[i]['bytes'])
    start=time.monotonic()
    with (root/'probe-stderr.log').open('ab') as err:
        p=request(root,'probe',[i],err)
        data=p.stdout.read(32*1024*1024+1)
        assert p.wait(timeout=120)==0 and len(data)==min(32*1024*1024,entries[i]['bytes'])
    elapsed=time.monotonic()-start
    result=dict(bytes=len(data),seconds=elapsed,bytes_per_second=len(data)/elapsed,sha256=hashlib.sha256(data).hexdigest(),source_index=i,utc=dt.datetime.now(dt.timezone.utc).isoformat())
    save(root/'probe.json',result);print(json.dumps(result),flush=True)


def partition(entries, indices, connections):
    assert connections in (1,2)
    groups=[[] for _ in range(connections)];sizes=[0]*connections
    for i in sorted(indices,key=lambda i:entries[i]['bytes'],reverse=True):
        k=min(range(connections),key=lambda k:sizes[k])
        groups[k].append(i);sizes[k]+=entries[i]['bytes']
    return [sorted(g) for g in groups if g]


def pull(root):
    lock=(root/'writer.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    assert not (root/'exit.json').exists(),'inspect old exit before resume'
    entries=json.loads((root/'manifest.json').read_text())
    dest=safe_path('/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D')
    started=time.monotonic();utc=dt.datetime.now(dt.timezone.utc).isoformat()
    save(root/'owner.json',dict(pid=os.getpid(),started_utc=utc,argv=sys.argv,transport='white directly pulls Vast; minipc control only'))
    proc=None
    procs=[]
    progress_lock=threading.Lock()
    cancel=threading.Event()
    try:
        connections=json.loads((root/'settings.json').read_text()).get('connections',1)
        assert connections in (1,2)
        # Validate ALL paths and existing collisions before any network payload.
        missing=[]
        seen=set()
        for i,e in enumerate(entries):
            rel=Path(e['destination_relative'])
            assert not rel.is_absolute() and '..' not in rel.parts and rel.parts and str(rel) not in seen
            seen.add(str(rel));p=safe_path(dest/rel)
            if p.exists():
                assert p.is_file() and p.stat().st_size==e['bytes'] and digest(p)==e['sha256'],'collision '+str(p)
            else:missing.append(i)
        save(root/'selection.json',dict(missing_indices=missing,missing_bytes=sum(entries[i]['bytes'] for i in missing),existing_verified=len(entries)-len(missing),utc=dt.datetime.now(dt.timezone.utc).isoformat()))
        def emit(stream,record):
            record=dict(record,stream=stream)
            with progress_lock:
                with (root/'progress.jsonl').open('a') as out:
                    out.write(json.dumps(record)+'\n');out.flush()
                if record['event']=='verified':save(root/f'transferred-result-{stream}.json',record)
        transfer_start=time.monotonic()
        def transfer(group):
            stream,ids=group
            subset=[entries[i] for i in ids]
            with (root/f'source-{stream}-stderr.log').open('ab') as err:
                child=request(root,'pull',ids,err)
                with progress_lock:
                    procs.append(child)
                    if cancel.is_set():
                        child.terminate();raise RuntimeError('peer stream failed')
                    save(root/f'ssh-process-{stream}.json',dict(pid=child.pid,argv=ssh_argv(root)))
                try:
                    receive(child.stdout,str(dest),hashlib.sha256(encode(subset)).hexdigest(),lambda r:emit(stream,r))
                    assert child.wait(timeout=60)==0,'source failed'
                finally:
                    child.stdout.close()
        groups=partition(entries,missing,connections)
        with concurrent.futures.ThreadPoolExecutor(max_workers=connections) as pool:
            futures=[pool.submit(transfer,g) for g in enumerate(groups)]
            try:
                for future in concurrent.futures.as_completed(futures):future.result()
            except BaseException:
                with progress_lock:
                    cancel.set()
                    for child in procs:
                        if child.poll() is None:child.terminate()
                raise
        transfer_end=time.monotonic()
        with (root/'source-stderr.log').open('ab') as err:
            # Frozen source inventory: rehash all source files including skipped.
            proc=request(root,'verify',list(range(len(entries))),err)
            report=json.loads(proc.stdout.read(65536));proc.stdout.close()
            assert proc.wait(timeout=60)==0 and report['verified']==len(entries) and report['manifest_sha256']==hashlib.sha256(encode(entries)).hexdigest()
        for e in entries:
            p=safe_path(dest/e['destination_relative'])
            assert p.stat().st_size==e['bytes'] and digest(p)==e['sha256']
        ended=time.monotonic()
        save(root/'result.json',dict(status='verified',files=len(entries),bytes=sum(e['bytes'] for e in entries),missing_transferred_bytes=sum(entries[i]['bytes'] for i in missing),existing_verified_files=len(entries)-len(missing),started_utc=utc,ended_utc=dt.datetime.now(dt.timezone.utc).isoformat(),transfer_seconds=transfer_end-transfer_start,verification_seconds=ended-transfer_end,total_seconds=ended-started,all_destination_size_sha256=True,all_source_stable_sha256=True,manifest_sha256=hashlib.sha256(encode(entries)).hexdigest(),cleanup_performed=False,key_revocation_pending=True))
        save(root/'exit.json',dict(exit=0,utc=dt.datetime.now(dt.timezone.utc).isoformat()))
    except BaseException as e:
        if proc and proc.poll() is None:
            proc.terminate();proc.wait(timeout=30)
        save(root/'exit.json',dict(exit=1,error=repr(e),utc=dt.datetime.now(dt.timezone.utc).isoformat()))
        traceback.print_exc();raise


if __name__=='__main__':
    mode=sys.argv[1];root=Path(__file__).resolve().parent
    {'source':source,'probe':probe,'pull':pull}[mode](root)
