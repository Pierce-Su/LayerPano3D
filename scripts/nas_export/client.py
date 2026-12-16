"""Prepare/freeze and supervise a single-owner minipc -> white export."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import time
from receiver import digest, sig, utc

SSH=['ssh','-o','BatchMode=yes','-o','ConnectTimeout=20','-o','ServerAliveInterval=30','-o','ServerAliveCountMax=10','pierce@140.113.214.34']
ROOT='/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D'

def save(p,d):
    p=Path(p);p.write_text(json.dumps(d,sort_keys=True,indent=2)+'\n')
def remote(args, **kw):
    return subprocess.run(SSH+[shlex.join(args)],check=True,**kw)
def deploy(receiver, prov):
    h=digest(receiver); dest=ROOT+'/'+prov+'/tools/receiver-'+h+'.py'
    # Exclusive creation, never scp over an existing file. This tiny bootstrap
    # accepts only the exact receiver source; no credential values are accessed.
    bootstrap=('from pathlib import Path\nimport hashlib\np=Path('+repr(dest)+')\n'
               'p.parent.mkdir(parents=True,exist_ok=True)\n'
               'data='+repr(Path(receiver).read_bytes())+'\n'
               'assert hashlib.sha256(data).hexdigest()=='+repr(h)+'\n'
               'if p.exists(): assert p.read_bytes()==data\n'
               'else:\n with p.open("xb") as f: f.write(data)\n'
               'print(hashlib.sha256(p.read_bytes()).hexdigest())\n')
    r=remote(['python3','-'],input=bootstrap.encode(),capture_output=True)
    assert r.stdout.decode().strip()==h
    return dest

def inv(script,entries):
    r=remote(['python3',script,'inventory',ROOT],input=json.dumps(entries).encode(),capture_output=True,timeout=1800)
    return json.loads(r.stdout)

def prepare(directory, receiver):
    directory=Path(directory);p=json.loads((directory/'plan.json').read_text());prov=p['provenance']
    script=deploy(receiver,prov)
    files=p['files']
    candidates=[dict(destination=e['destination_relative'],bytes=e['bytes'],sha256=e['sha256']) for e in p.pop('historical_candidates')]
    unique={e['destination']:e for e in files+candidates}
    inspection=inv(script,list(unique.values()));save(directory/'destination-inventory.json',inspection)
    rows={e['destination']:e for e in inspection['entries']}
    # Prefer freshly verified existing historical controls, not a duplicate
    # provenance copy. A missing historical path is never re-populated here.
    reuse={}
    for c in candidates:
        row=rows[c['destination']]
        if row.get('matches'): reuse.setdefault(c['sha256'],c['destination'])
    redirects={};conflicts=[]
    for e in files:
        old=e['destination'];row=rows[old]
        if e['sha256'] in reuse:
            e['destination']=reuse[e['sha256']]
        elif row['exists'] and (row['bytes'] != e['bytes'] or row['sha256'] != e['sha256']):
            # Payload conflicts mean HOLD. Historical control versions are kept
            # in a newly named immutable provenance path, never overwritten.
            assert '/payload/' not in old and not old.endswith('/stage_1_t2p/rgb.png'),'PAYLOAD_HASH_CONFLICT '+old
            e['destination']=prov+'/conflict-versions/'+old
            conflicts.append(dict(original=old,existing=row,replacement=e['destination'],sha256=e['sha256']))
        if old!=e['destination']: redirects[old]=e['destination']
    save(directory/'conflicts.json',conflicts)
    mapping_path=directory/'portable.json';m=json.loads(mapping_path.read_text())
    for r in m['originals']+m['logical']:
        r['nas_relative']=redirects.get(r['nas_relative'],r['nas_relative'])
    m['conflicts']=conflicts
    m['stage_indexes']=[dict(group=e['group'],nas_relative=e['destination']) for e in files if Path(e['local']).name.endswith('-artifacts.json')]
    # Rebase generated stage references after reuse/collision routing.
    for e in files:
        if Path(e['local']).name.endswith('-artifacts.json'):
            local=Path(e['local']);a=json.loads(local.read_text());scene=next(g['scene'] for g in p['groups'] if g['name']==e['group'])
            for r in a['files'].values():
                old=os.path.normpath(scene+'/'+r['canonical']);dest=redirects.get(old,old)
                r['canonical']=r['uri']=os.path.relpath(dest,scene)
            save(local,a);e.update(bytes=local.stat().st_size,sha256=digest(local))
    save(mapping_path,m)
    for e in files:
        if Path(e['local'])==mapping_path:e.update(bytes=mapping_path.stat().st_size,sha256=digest(mapping_path))
    # Dedup exact physical destinations after reusing shared content.
    dests={}
    for e in files:
        if e['destination'] in dests:assert e['sha256']==dests[e['destination']]['sha256']
        else:dests[e['destination']]=e
    p['files']=list(dests.values());p['portable_sha256']=digest(mapping_path);p['receiver']=script
    save(directory/'frozen-plan.json',p)
    final=inv(script,p['files']);save(directory/'frozen-destination-inventory.json',final)
    assert all(not r['exists'] or r['matches'] for r in final['entries'])
    print(json.dumps(dict(event='frozen',files=len(p['files']),bytes=sum(e['bytes'] for e in p['files']),
        skip_files=sum(bool(r.get('matches')) for r in final['entries']),skip_bytes=sum(r.get('bytes',0) for r in final['entries'] if r.get('matches')),
        conflicts=len(conflicts),reused_historical_hashes=len(reuse),mapping_sha256=p['portable_sha256'],receiver=script)),flush=True)

def run(directory):
    directory=Path(directory);plan=json.loads((directory/'frozen-plan.json').read_text())
    lock=(directory/'owner.lock').open('a+');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    # Full pinned source signature check on every original local path before
    # transfer. Full source SHA was verified during build; re-hash each transmitted
    # content while streaming, and verify all signatures again before success.
    for path,c in plan['source_signatures'].items():assert sig(Path(path))==c['signature'],'SOURCE_CHANGED '+path
    for e in plan['files']:
        p=Path(e['local']);assert p.stat().st_size==e['bytes']
    wire=dict(files=[{k:v for k,v in e.items() if k!='local'} for e in plan['files']],portable_sha256=plan['portable_sha256'])
    raw=json.dumps(wire,sort_keys=True,separators=(',',':')).encode();expected=hashlib.sha256(raw).hexdigest()
    save(directory/'wire-plan.json',wire)
    args=SSH+[shlex.join(['python3','-u',plan['receiver'],'receive',ROOT,'--prov',plan['provenance'],'--expected',expected])]
    owner=dict(pid=os.getpid(),argv=sys.argv,utc=utc(),plan_sha256=expected,ssh_argv=args)
    save(directory/'owner.json',owner)
    log=(directory/'progress.jsonl').open('a',buffering=1)
    stderr=(directory/'receiver.stderr').open('ab',buffering=0)
    process=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=stderr,bufsize=-1)
    assert process.stdin is not None and process.stdout is not None
    owner['ssh_pid']=process.pid;save(directory/'owner.json',owner)
    by_dest={e['destination']:e for e in plan['files']};complete=False;written=0;start=time.monotonic()
    def event(d):
        nonlocal written
        d['observed_utc']=utc();log.write(json.dumps(d,sort_keys=True)+'\n')
        if d.get('event') in ('progress','published','skip','group_verified','owner','complete'):
            if 'written_bytes' in d:written=d['written_bytes']
            save(directory/'progress.json',dict(latest=d,written_bytes=written,elapsed_seconds=time.monotonic()-start,
                measured_bytes_per_second=written/max(time.monotonic()-start,0.001)))
    try:
        process.stdin.write(raw+b'\n');process.stdin.flush()
        while True:
            line=process.stdout.readline()
            if not line:break
            d=json.loads(line);event(d)
            if d['event']=='need':
                e=by_dest[d['destination']];p=Path(e['local']);before=sig(p)
                h=hashlib.sha256();offset=d['offset']
                with p.open('rb') as f:
                    remaining=offset
                    while remaining:
                        b=f.read(min(4*1024*1024,remaining));assert b;h.update(b);remaining-=len(b)
                    assert h.hexdigest()==d['prefix_sha256'],'PREFIX_HASH_CONFLICT'
                    ack=dict(event='prefix_confirmed',sha256=h.hexdigest(),offset=offset)
                    process.stdin.write(json.dumps(ack).encode()+b'\n')
                    remaining=e['bytes']-offset
                    while remaining:
                        b=f.read(min(4*1024*1024,remaining));assert b;h.update(b);remaining-=len(b)
                        # Unbuffered pipe writes may be short; never discard bytes.
                        view=memoryview(b)
                        while view:
                            n=process.stdin.write(view);assert n;view=view[n:]
                    assert not f.read(1)
                assert h.hexdigest()==e['sha256'] and sig(p)==before,'SOURCE_CHANGED '+str(p)
                process.stdin.flush()
            if d['event']=='complete':complete=True;break
        process.stdin.close();rc=process.wait(timeout=120)
        assert rc==0 and complete, f'receiver exit {rc}; HOLD, inspect receiver.stderr'
        for path,c in plan['source_signatures'].items():assert sig(Path(path))==c['signature'],'SOURCE_CHANGED '+path
        save(directory/'exit.json',dict(status='TRANSFER_VERIFIED',utc=utc(),exit=rc,plan_sha256=expected,
             source_signatures_stable=True,written_bytes=written,seconds=time.monotonic()-start))
    except BaseException as exc:
        # Closing the stream makes the receiver preserve its partial and exit.
        try:process.stdin.close()
        except OSError:pass
        try:rc=process.wait(timeout=120)
        except subprocess.TimeoutExpired:rc=None
        save(directory/'exit.json',dict(status='HOLD',utc=utc(),error=str(exc),receiver_exit=rc,remote_owner_may_be_alive=rc is None))
        raise

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('mode',choices=['prepare','run']);ap.add_argument('directory');a=ap.parse_args()
    if a.mode=='prepare':prepare(a.directory,Path(__file__).with_name('receiver.py'))
    else:run(a.directory)
