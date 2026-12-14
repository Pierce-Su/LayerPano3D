"""Exact approved3520/v2 staging and measured read-only NAS proof; no cleanup/launch."""
import base64,hashlib,json,os,shlex,subprocess,sys,time
from pathlib import Path
from capacity_v2_prepare import source,bootstrap,WHITE,W,S,CODE
R=Path(__file__).resolve().parent;D=R/'capacity-3520-v2';E=R/'capacity-3520-execution';E.mkdir(exist_ok=True)
d=json.loads((D/'deployment.json').read_text());p=json.loads((D/'plan.json').read_text());a=json.loads((D/'archive.json').read_text());candidate=json.loads((D/'exact-cleanup-candidate.json').read_text())
h=lambda b:hashlib.sha256(b).hexdigest()
assert d['identity']=='42cb6b8b08f9954ae9db24814420ace99f170790e939dcc7f0529f6821e867b0'
assert d['commit']=='ab57ae5b0560109a594749b3a4d248b553723e5b'
assert h((D/'exact-cleanup-candidate.json').read_bytes())=='adf9979e6696b730aca9aba95ea9230027180d673017ee7d2ea92e9b525de1ab'
assert len(candidate['files'])==7074 and sum(e['bytes'] for e in candidate['files'])==124106941107

def save(n,obj):
 with (E/n).open('x') as f:json.dump(obj,f,indent=2,sort_keys=True)

def stage():
 bundle=E/'runtime.bundle'
 subprocess.run(['git','bundle','create',str(bundle),'HEAD','^70654f9994c06d0cece3c25222ecf1784aae58d5'],cwd=R/'offload-repo',check=True)
 names=['archive.json','plan.json','exact-cleanup-candidate.json','deployment.json','backup-config.json','source-shim.py']
 files={n:(D/n).read_text() for n in names};freeze={n:h(v.encode()) for n,v in files.items()};save('stage-freeze.json',freeze)
 code=f'''from pathlib import Path
import fcntl,subprocess,json,hashlib,base64,os,time
root=Path({p['output']!r});base=Path({d['base']!r});repo=Path('/workspace/LayerPano3D');archive={a!r}
h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert json.loads((root/'state.json').read_text())==archive['state']
 assert json.loads((root/archive['predecessor_exit']).read_text())==archive['exit']
 assert archive['state']['pid']==106935 and archive['exit']['exit']==75 and not Path('/proc/106935').exists()
 assert not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
 assert not base.exists(),'Already staged; inspect, NEVER replay'
 assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()=='9abcf26e98933a38b18367d164e764ea798474db'
 assert not subprocess.check_output(['git','diff','HEAD','--binary'],cwd=repo)
 base.mkdir(mode=0o700)
 bundle=base/'runtime.bundle';bundle.write_bytes(base64.b64decode({base64.b64encode(bundle.read_bytes()).decode()!r}))
 assert h(bundle)=={h(bundle.read_bytes())!r}
 subprocess.run(['git','bundle','verify',str(bundle)],cwd=repo,check=True)
 subprocess.run(['git','fetch',str(bundle),'HEAD'],cwd=repo,check=True)
 subprocess.run(['git','worktree','add','--detach',str(base/'runtime'),{d['commit']!r}],cwd=repo,check=True)
 for name,text in {files!r}.items():
  with (base/name).open('x') as f:f.write(text);f.flush();os.fsync(f.fileno())
  (base/name).chmod(0o444)
 prior=Path({S+'/campaign_backup.py'!r})
 for name,path in [('source-before.py',prior),('source-before-config.json',root/'control/capacity-bc66-v1/backup-config.json')]:
  with (base/name).open('xb') as f:f.write(path.read_bytes());f.flush();os.fsync(f.fileno())
  (base/name).chmod(0o444)
 for rel,expected in {p['code_sha256']!r}.items():assert h(base/'runtime'/rel)==expected
 print('STAGED='+json.dumps(dict(utc=time.time(),hashes={{n:h(base/n) for n in {names!r}}},commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=base/'runtime',text=True).strip(),source_old_sha=h(prior),keys_sha=h('/root/.ssh/authorized_keys'),sidecars_installed=False,source_shim_changed=False,deleted=0,launched=False)))
'''
 result=source(code,'STAGED=');assert result['hashes']==freeze and result['commit']==d['commit'];save('staged.json',result);print(json.dumps(result),flush=True)

def attest():
 # Instrument the actual reviewed verifier, retaining its exact validations. No
 # timestamp refresh, per-manifest substitution, parallel reads or gate relaxation.
 sys.path.insert(0,str(CODE));import offload_boundary as boundary
 assert (E/'staged.json').exists()
 now=time.time();pins=p['offload_manifests'];request=dict(protocol=boundary.PROTOCOL,nonce=p['offload_remote']['nonce'],launch_id=p['offload_remote']['launch_id'],plan_identity=d['identity'],issued=now-1,expires=now+850,manifests=list(pins.values()))
 server=dict(control_root=W,data_root='/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D',manifests={pin:dict(manifest='scenes/index_%04d/manifest.json'%int(k),acceptance='scenes/index_%04d/acceptance.json'%int(k)) for k,pin in pins.items()})
 code=bootstrap(('offload_remote','offload_boundary'))+f'''import os,time
import offload_remote as remote,offload_boundary as boundary
started=time.monotonic();stats=dict(files=0,bytes=0,hash_seconds=0.0,last=0.0)
def emit(event,**kw):print(json.dumps(dict(event=event,pid=os.getpid(),utc=time.time(),elapsed=time.monotonic()-started,**kw)),file=sys.stderr,flush=True)
original_stable=remote.stable;original_serve=remote.serve

def measured_stable(path):
 before=time.monotonic();actual=original_stable(path);stats['hash_seconds']+=time.monotonic()-before;stats['files']+=1;stats['bytes']+=actual['bytes']
 if time.monotonic()-started-stats['last']>=10:
  stats['last']=time.monotonic()-started;emit('files',files=stats['files'],bytes=stats['bytes'],hash_seconds=stats['hash_seconds'],path=str(path))
 return actual

def measured_serve(req,server):
 emit('manifest-start',pin=req['manifest_sha256'],paths=len(req['paths']))
 before=time.monotonic();result=original_serve(req,server)
 emit('manifest-complete',pin=req['manifest_sha256'],files=len(result['entries']),bytes=sum(e['bytes'] for e in result['entries']),seconds=time.monotonic()-before,total_files=stats['files'],total_bytes=stats['bytes'])
 return result
remote.stable=measured_stable;remote.serve=measured_serve
emit('collector-start',pins={len(pins)})
try:
 result=boundary.attest(json.load(sys.stdin),{server!r});emit('collector-complete',files=stats['files'],bytes=stats['bytes']);print(json.dumps(result),flush=True)
except BaseException as exc:
 emit('collector-failed',error_type=type(exc).__name__,error=str(exc),files=stats['files'],bytes=stats['bytes']);raise
'''
 save('request.json',request)
 argv=WHITE+['/usr/bin/python3 -c '+shlex.quote(code)]
 with (E/'collector.stdout.json').open('xb') as out,(E/'collector-timing.jsonl').open('xb') as err:
  child=subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=out,stderr=err)
  save('collector-owner.json',dict(local_pid=os.getpid(),ssh_pid=child.pid,started=now,timeout=850,request=request))
  print('COLLECTOR_STARTED '+json.dumps(dict(local_pid=os.getpid(),ssh_pid=child.pid,pins=len(pins),started=now)),flush=True)
  try:child.communicate(json.dumps(request).encode(),timeout=850)
  except subprocess.TimeoutExpired:
   child.kill();child.communicate();save('collector-result.json',dict(status='timeout',seconds=time.time()-now,returncode=child.returncode,snapshot_valid=False,deleted=0,launched=False));print('COLLECTOR_TIMEOUT',flush=True);return
 if child.returncode or (E/'collector.stdout.json').stat().st_size>boundary.SNAPSHOT_LIMIT:
  save('collector-result.json',dict(status='failed',seconds=time.time()-now,returncode=child.returncode,snapshot_valid=False,deleted=0,launched=False));raise RuntimeError('Collector failed; inspect exact timing')
 snapshot=json.loads((E/'collector.stdout.json').read_text());boundary.validate(snapshot,request,d['identity'],list(pins.values()));assert snapshot['request']==request
 save('snapshot.json',snapshot);save('collector-result.json',dict(status='verified',seconds=time.time()-now,files=sum(len(v['entries']) for v in snapshot['responses'].values()),bytes=sum(e['bytes'] for v in snapshot['responses'].values() for e in v['entries']),expires=request['expires'],snapshot_valid=True,deleted=0,launched=False));print('COLLECTOR_VERIFIED',flush=True)

if __name__=='__main__':{'stage':stage,'attest':attest}[sys.argv[1]]()
