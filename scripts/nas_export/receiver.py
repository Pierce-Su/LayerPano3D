"""Single-owner, no-replace, manifest-bound SSH receiver.

Protocol uses JSON lines and exact-length payloads. Existing files are fully
hashed before skip; partial prefix SHA must be confirmed by the sender. All
partials and prior receipts are retained. Authentication/network retry decisions
belong to the supervising client, not an unbounded retry loop here.
"""
import argparse
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import sys
import time

CHUNK = 4*1024*1024

def utc(): return dt.datetime.now(dt.timezone.utc).isoformat()
def digest(p):
    with Path(p).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def sig(p):
    s=p.stat(); return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def safe(root, rel):
    q=PurePosixPath(rel)
    assert not q.is_absolute() and '..' not in q.parts and q.parts, rel
    p=Path(root)/str(q)
    for a in [p,*p.parents]: assert not a.is_symlink(), str(a)
    return p

def emit(d):
    print(json.dumps(d,separators=(',',':')),flush=True)

def immutable(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    raw=(json.dumps(data,sort_keys=True,indent=2)+'\n').encode()
    if path.exists(): assert path.read_bytes()==raw, str(path)
    else:
        with path.open('xb') as f: f.write(raw);f.flush();os.fsync(f.fileno())

def inventory(root, entries):
    out=[]
    for e in entries:
        p=safe(root,e['destination'])
        row: dict = dict(destination=e['destination'],exists=p.exists())
        if p.exists():
            assert p.is_file(),str(p)
            a=sig(p); row.update(bytes=a[2],sha256=digest(p));assert sig(p)==a
            row['matches']=row['bytes']==e['bytes'] and row['sha256']==e['sha256']
        out.append(row)
    return out

def receive(root, prov, expected):
    root=Path(root)
    locks=[]
    for rel in ['.batch.lock',prov+'/owner.lock']:
        p=safe(root,rel);p.parent.mkdir(parents=True,exist_ok=True)
        f=p.open('a+');fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);locks.append(f)
    owner=dict(pid=os.getpid(),argv=sys.argv,utc=utc(),plan_sha256=expected)
    immutable(safe(root,prov+'/owner-'+str(os.getpid())+'.json'),owner)
    emit(dict(event='owner',**owner))
    inp=sys.stdin.buffer
    header=inp.readline();plan=json.loads(header)
    assert hashlib.sha256(json.dumps(plan,sort_keys=True,separators=(',',':')).encode()).hexdigest()==expected
    immutable(safe(root,prov+'/receiver-plan-'+expected+'.json'),plan)
    by_group={};written=0; start=time.monotonic();last=start
    for e in plan['files']:
        p=safe(root,e['destination']); p.parent.mkdir(parents=True,exist_ok=True)
        if p.exists():
            assert p.is_file() and p.stat().st_size==e['bytes'] and digest(p)==e['sha256'],'HASH_CONFLICT '+str(p)
            emit(dict(event='skip',destination=e['destination'],bytes=e['bytes']))
        else:
            # deterministic, task-owned partial only; no adoption/modification of
            # old campaign partials. Verify both endpoints before prefix resume.
            part=safe(root,prov+'/partials/'+e['sha256']+'.partial')
            part.parent.mkdir(parents=True,exist_ok=True)
            offset=part.stat().st_size if part.exists() else 0
            assert offset<=e['bytes']
            prefix=digest(part) if part.exists() else hashlib.sha256(b'').hexdigest()
            emit(dict(event='need',destination=e['destination'],offset=offset,prefix_sha256=prefix))
            ack=json.loads(inp.readline());assert ack==dict(event='prefix_confirmed',sha256=prefix,offset=offset)
            with part.open('ab') as f:
                remaining=e['bytes']-offset
                while remaining:
                    data=inp.read(min(CHUNK,remaining));assert data,'TRUNCATED; partial preserved'
                    f.write(data);remaining-=len(data);written+=len(data)
                    if time.monotonic()-last>=10:
                        f.flush()
                        emit(dict(event='progress',utc=utc(),destination=e['destination'],partial_bytes=f.tell(),written_bytes=written,seconds=time.monotonic()-start))
                        last=time.monotonic()
                f.flush();os.fsync(f.fileno())
            assert part.stat().st_size==e['bytes'] and digest(part)==e['sha256'],'INCOMING_HASH_CONFLICT'
            os.link(part,p) # atomic publication without replacement, including NFS
            # Keep task partial: same inode, no duplicate bytes; never delete files.
            emit(dict(event='published',destination=e['destination'],bytes=e['bytes'],written_bytes=written))
        by_group.setdefault(e['group'],[]).append(e)
    for group, entries in by_group.items():
        verified=inventory(root,entries)
        assert all(x.get('matches') for x in verified)
        receipt=dict(status='verified',group=group,utc=utc(),plan_sha256=expected,
                     files=len(entries),bytes=sum(e['bytes'] for e in entries),entries=verified,
                     independent_destination_full_SHA256=True)
        immutable(safe(root,prov+'/receipts/'+group+'-'+expected+'.json'),receipt)
        emit(dict(event='group_verified',group=group,files=len(entries),bytes=receipt['bytes']))
    receipt=dict(status='verified',utc=utc(),pid=os.getpid(),plan_sha256=expected,
                 files=len(plan['files']),written_bytes=written,seconds=time.monotonic()-start,groups=list(by_group))
    immutable(safe(root,prov+'/exit-'+expected+'.json'),receipt);emit(dict(event='complete',**receipt))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('mode',choices=['inventory','receive']);ap.add_argument('root');ap.add_argument('--prov');ap.add_argument('--expected');a=ap.parse_args()
    if a.mode=='inventory': emit(dict(utc=utc(),pid=os.getpid(),entries=inventory(a.root,json.load(sys.stdin))))
    else: receive(a.root,a.prov,a.expected)
