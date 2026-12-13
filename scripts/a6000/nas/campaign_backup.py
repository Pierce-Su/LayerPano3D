"""Campaign-only completed-scene catalog and durable white direct-pull queue.
No source deletion, generation edits, arbitrary source paths or live-stage reads.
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
from nas_stream import safe_path, digest, encode, send
from direct_pull import save

IDENTITY = 'b80829800c8b22a58ebd5a8ac3a5361ceb5430bec39837aa33d946705d758f34'
BATCH = Path('/workspace/outputs/layerpano3d-vvt-batch70-65255216')
KEY = '.ssh/layerpano-t_07c283e2-campaign-v1'

def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def catalog(batch=BATCH):
    state = json.loads((batch/'state.json').read_text())
    plan = json.loads((batch/'control/compact-plan.json').read_text())
    assert state['identity'] == IDENTITY
    allowed = {r['index']: Path(r['scene']) for r in plan['scenes']}
    done = []
    for index in sorted(state['completed']):
        assert type(index) is int and index in allowed
        scene = allowed[index]
        assert scene == batch/'LayerPano3D/photorealistic'/('index_%04d' % index)
        complete = json.loads((scene/'complete.json').read_text())
        assert complete['index'] == index and complete['identity'] in (IDENTITY, plan['parent_identity'])
        assert not list(scene.glob('.stage_*.partial-*'))
        done.append(index)
    return dict(completed=done, total=len(allowed), status=state['status'], index=state.get('index'), stage=state.get('stage'), identity=IDENTITY, utc=utc())

def freeze(root, index, batch=BATCH):
    assert type(index) is int and index != 3 and index in catalog(batch)['completed']
    frozen = root/'scenes'/('index_%04d'%index)/'manifest.json'
    if frozen.exists():
        return json.loads(frozen.read_text())
    import compact_storage as c
    scene = batch/'LayerPano3D/photorealistic'/('index_%04d'%index)
    # Resolve historical logical inventories to surviving physical canonical paths.
    migration = c.plan(scene)
    assert len(migration['receipts']) == 8
    canonical = {e['canonical']: e['sha256'] for e in migration['entries']}
    entries = {}
    def add(p, expected=None):
        p = safe_path(p)
        h = digest(p)
        assert expected is None or h == expected
        rel = str(p.relative_to(batch/'LayerPano3D'))
        entries[rel] = dict(source=str(p), destination_relative=rel, bytes=p.stat().st_size, sha256=h)
    for rel,h in canonical.items():
        add(scene/rel,h)
    # Logs, poses, immutable receipts, input/provenance refs, all migration maps.
    # Payload is exclusively the resolved canonical set; never include partials.
    for p in scene.rglob('*'):
        rel = p.relative_to(scene)
        if any(part.startswith('.stage_') or part=='payload' for part in rel.parts):
            continue
        if p.is_file():
            add(p)
    assert json.loads((scene/'complete.json').read_text())['index'] == index
    result = sorted(entries.values(), key=lambda e:e['destination_relative'])
    frozen.parent.mkdir(parents=True,exist_ok=True)
    save(frozen,result)
    return result

def serve(root):
    assert os.environ.get('SSH_ORIGINAL_COMMAND') == 'layerpano-pull-v1'
    req=json.loads(sys.stdin.buffer.readline(65537))
    mode=req.get('mode')
    if mode=='catalog':
        assert set(req)=={'mode'}
        print(json.dumps(catalog()))
        return
    assert set(req) <= {'mode','scene','indices'}
    index=req['scene']
    assert type(index) is int and index != 3
    if mode=='freeze':
        # A shared control lock serializes manifest publication, not generation.
        with (root/'inventory.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            entries=freeze(root,index)
        print(json.dumps(entries))
        return
    manifest=root/'scenes'/('index_%04d'%index)/'manifest.json'
    entries=json.loads(manifest.read_text())
    from direct_pull import select
    selected=select(entries,req['indices'])
    if mode=='pull':
        send(selected,sys.stdout.buffer)
    elif mode=='verify':
        for e in selected:
            p=safe_path(e['source'])
            assert p.stat().st_size==e['bytes'] and digest(p)==e['sha256']
        print(json.dumps(dict(verified=len(selected),manifest_sha256=hashlib.sha256(encode(selected)).hexdigest())))
    else:
        raise ValueError('unsupported request')

def query(root, request):
    from direct_pull import ssh_argv
    result=subprocess.run(ssh_argv(root),input=encode(request),capture_output=True,timeout=1200)
    with (root/'catalog-stderr.log').open('ab') as f:
        f.write(result.stderr)
    assert result.returncode==0, 'source request failed exit'+str(result.returncode)
    return json.loads(result.stdout)

def worker(root):
    # One persistent writer for the entire campaign, including between scenes.
    with (root/'writer.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        assert not (root/'queue-exit.json').exists()
        save(root/'queue-owner.json',dict(pid=os.getpid(),argv=sys.argv,started_utc=utc()))
        state=dict(status='running',verified=[],skipped_prior_verified=[3],started_utc=utc())
        try:
            while True:
                data=query(root,dict(mode='catalog'))
                save(root/'catalog.json',data)
                state.update(updated_utc=utc(),source=data)
                pending=[i for i in data['completed'] if i!=3 and i not in state['verified']]
                if not pending:
                    state['status']='waiting-completed-scene'
                    save(root/'queue-state.json',state)
                    if data['status']=='completed' and len(state['verified'])+1==data['total']:
                        save(root/'queue-exit.json',dict(exit=0,utc=utc(),verified=state['verified']))
                        return
                    if data['status'] in ('failed','paused'):
                        state['status']='source-boundary';save(root/'queue-state.json',state)
                    time.sleep(60)
                    continue
                index=pending[0]
                scene=root/'scenes'/('index_%04d'%index)
                scene.mkdir(parents=True,exist_ok=True)
                state.update(status='transferring',current=index,updated_utc=utc())
                save(root/'queue-state.json',state)
                entries=query(root,dict(mode='freeze',scene=index))
                manifest=scene/'manifest.json'
                if manifest.exists():
                    assert json.loads(manifest.read_text())==entries,'frozen manifest conflict'
                else:
                    save(manifest,entries)
                for name in ('direct_pull.py','nas_stream.py','endpoint.json','known_hosts'):
                    target=scene/name
                    if not target.exists():
                        target.write_bytes((root/name).read_bytes())
                    else:
                        assert target.read_bytes()==(root/name).read_bytes()
                save(scene/'settings.json',dict(connections=2,scene=index,key_path=KEY))
                if (scene/'exit.json').exists():
                    assert json.loads((scene/'exit.json').read_text())['exit']==0,'failed scene requires inspected resume'
                else:
                    with (scene/'driver.log').open('ab') as log:
                        result=subprocess.run([sys.executable,str(scene/'direct_pull.py'),'pull'],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
                    assert result.returncode==0,'scene transfer failed '+str(index)
                receipt=json.loads((scene/'result.json').read_text())
                assert receipt['status']=='verified' and receipt['all_destination_size_sha256'] and receipt['all_source_stable_sha256']
                assert receipt['manifest_sha256']==hashlib.sha256(encode(entries)).hexdigest()
                # Separate reopen/hash after the transfer subprocess has exited.
                dest=Path('/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D')
                for e in entries:
                    p=safe_path(dest/e['destination_relative'])
                    assert p.stat().st_size==e['bytes'] and digest(p)==e['sha256']
                save(scene/'acceptance.json',dict(status='verified',utc=utc(),index=index,files=len(entries),bytes=sum(e['bytes'] for e in entries),manifest_sha256=receipt['manifest_sha256'],independent_destination_readback=True,source_verified=True,cleanup_performed=False))
                # This is only a PM review candidate, not automatic deletion permission.
                save(scene/'cleanup-candidates.json',dict(approved_for_deletion=False,source_entries=entries,requires='PM exact list confirmation; preserve controls and all other scenes'))
                state['verified'].append(index)
                save(root/'queue-state.json',state)
        except BaseException as error:
            state.update(status='failed',error=repr(error),updated_utc=utc())
            save(root/'queue-state.json',state)
            save(root/'queue-exit.json',dict(exit=1,error=repr(error),utc=utc()))
            traceback.print_exc()
            raise

if __name__=='__main__':
    root=Path(__file__).resolve().parent
    {'source':serve,'worker':worker}[sys.argv[1]](root)
