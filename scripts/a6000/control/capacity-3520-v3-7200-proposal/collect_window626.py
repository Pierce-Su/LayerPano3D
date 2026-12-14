"""Task-local explicit reviewed v3 collector; NEVER deletes or launches.

Use only AFTER exact-version review: python collect_window626.py collect|stability.
Each output is exclusive. No retry, no renewal, no timestamp rewriting. White
imports immutable frozen code over the existing pinned authenticated channel.
"""
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import time
from capacity_v2_prepare import bootstrap, CODE, WHITE, W
R=Path(__file__).resolve().parent
D=R/'capacity-3520-v3-7200'
E=R/'capacity-3520-v3-7200-execution'


def save(path,obj):
    with path.open('x') as f:
        json.dump(obj,f,indent=2,sort_keys=True);f.flush();os.fsync(f.fileno())


def main(action):
    deployment=json.loads((D/'deployment.json').read_text())
    plan=json.loads((D/'plan.json').read_text())
    for name,want in json.loads((D/'freeze.json').read_text()).items():
        assert hashlib.sha256((D/name).read_bytes()).hexdigest()==want
    for rel,want in plan['code_sha256'].items():
        assert hashlib.sha256((R/'offload-repo'/rel).read_bytes()).hexdigest()==want
    sys.path.insert(0,str(CODE));import offload_boundary as boundary
    E.mkdir(exist_ok=True)
    pins=plan['offload_manifests']
    config=dict(plan['offload_remote'],plan_identity=deployment['identity'],manifest_pins=list(pins.values()))
    server=dict(control_root=W,data_root='/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D',manifests={pin:dict(manifest='scenes/index_%04d/manifest.json'%int(k),acceptance='scenes/index_%04d/acceptance.json'%int(k)) for k,pin in pins.items()})
    if action=='collect':
        # Creation happens BEFORE SSH. An ambiguous/failed invocation cannot replay.
        now=time.time()
        request=dict(protocol=boundary.PROTOCOL,nonce=config['nonce'],launch_id=config['launch_id'],plan_identity=deployment['identity'],issued=now,expires=now+7200,manifests=list(pins.values()),freshness_policy=config['freshness_policy'])
        save(E/'request.json',request)
        payload=request
    elif action=='stability':
        payload=json.loads((E/'snapshot.json').read_text())
        request=payload['request']
        assert request==json.loads((E/'request.json').read_text())
        boundary.validate(payload,config,deployment['identity'],list(pins.values()))
    else:
        raise RuntimeError('Explicit collect or stability required')
    boundary.context(request)
    code=bootstrap(('offload_remote','offload_boundary','capacity_3520_window'))+f'''import os,time
import capacity_3520_window as campaign,offload_boundary as boundary
start=time.monotonic();stats=dict(files=0,bytes=0,last=0.0)
def emit(event,**extra):print(json.dumps(dict(event=event,pid=os.getpid(),utc=time.time(),elapsed=time.monotonic()-start,**extra)),file=sys.stderr,flush=True)
original_stable=campaign.stable;original_serve=campaign.remote.serve
def measured_stable(path,request,deadline=None):
 actual,identity=original_stable(path,request,deadline);stats['files']+=1;stats['bytes']+=actual['bytes']
 if time.monotonic()-start-stats['last']>=10:
  stats['last']=time.monotonic()-start;elapsed=time.monotonic()-start;rate=stats['bytes']/max(elapsed,.001)
  emit('hash-progress',files=stats['files'],bytes=stats['bytes'],bytes_per_second=rate,ETA_seconds=max(0,(172522510083-stats['bytes'])/rate),estimate=True)
 return actual,identity
def measured_serve(req,config,**kw):
 before=time.monotonic();result=original_serve(req,config,**kw)
 emit('manifest-complete',pin=req['manifest_sha256'],paths=len(result['entries']),bytes=sum(e['bytes'] for e in result['entries']),seconds=time.monotonic()-before,fullhash_files=stats['files'],fullhash_bytes=stats['bytes'])
 return result
campaign.stable=measured_stable;campaign.remote.serve=measured_serve
import threading
stop=threading.Event()
def heartbeat():
 while not stop.wait(60):emit('heartbeat',files=stats['files'],bytes=stats['bytes'],note='completed file counts; current NAS read may still be blocked')
threading.Thread(target=heartbeat,daemon=True).start()
emit('start',action={action!r})
try:
 payload=json.load(sys.stdin)
 result=boundary.attest(payload,{server!r}) if {action!r}=='collect' else campaign.stability(payload,{server!r})
 emit('complete',files=stats['files'],bytes=stats['bytes']);print(json.dumps(result),flush=True)
except BaseException as e:
 emit('failed',error_type=type(e).__name__,error=str(e));raise
'''
    remaining=request['expires']-time.time()
    assert remaining>0
    with (E/(action+'-stdout.json')).open('xb') as out,(E/(action+'-timing.jsonl')).open('xb') as err:
        child=subprocess.Popen(WHITE+['/usr/bin/python3 -c '+shlex.quote(code)],stdin=subprocess.PIPE,stdout=out,stderr=err)
        save(E/(action+'-owner.json'),dict(controller_pid=os.getpid(),ssh_pid=child.pid,request=request,started=time.time(),deadline=request['expires']))
        print(json.dumps(dict(action=action,controller_pid=os.getpid(),ssh_pid=child.pid,expires=request['expires'])),flush=True)
        try:
            child.communicate(json.dumps(payload).encode(),timeout=remaining)
        except subprocess.TimeoutExpired:
            child.kill();child.communicate()
            save(E/(action+'-result.json'),dict(status='timeout',proof_valid=False,remote_stop_confirmed=False,deleted=0,launched=False))
            raise RuntimeError('Expired: inspect remote hash process; NO retry/signal/proof')
    assert child.returncode==0 and (E/(action+'-stdout.json')).stat().st_size<=boundary.SNAPSHOT_LIMIT
    snapshot=json.loads((E/(action+'-stdout.json')).read_text())
    assert snapshot['request']==request
    boundary.validate(snapshot,config,deployment['identity'],list(pins.values()))
    if action=='stability':
        assert snapshot['finished']==payload['finished']
        assert snapshot['stat_identities']==payload['stat_identities']
    save(E/('snapshot.json' if action=='collect' else 'snapshot-final-stability.json'),snapshot)
    save(E/(action+'-result.json'),dict(status='verified',proof_valid=True,utc=time.time(),expires=request['expires'],files=sum(len(r['entries']) for r in snapshot['responses'].values()),bytes=sum(e['bytes'] for r in snapshot['responses'].values() for e in r['entries']),deleted=0,launched=False))
    print('VERIFIED_NO_DELETE_NO_LAUNCH',flush=True)


if __name__=='__main__':main(sys.argv[1])
