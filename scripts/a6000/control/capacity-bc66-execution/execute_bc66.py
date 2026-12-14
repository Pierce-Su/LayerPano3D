"""Execute only PM-reviewed bc66 exact version/list. No retries or implicit actions.
Each explicit command persists independent evidence. Interrupted unlink/launch must
be reconciled from remote ledger/intent, never rerun.
"""
import base64, hashlib, json, shlex, subprocess, sys, time
from pathlib import Path
from capacity_v2_prepare import source, bootstrap, WHITE, W, S, PIN
from direct_inspect import white
from deploy_direct import pack
ROOT = Path(__file__).resolve().parent
D = ROOT/'capacity-bc66'
E = ROOT/'capacity-bc66-execution'
E.mkdir(exist_ok=True)
REPO = ROOT/'offload-repo'
d = json.loads((D/'deployment.json').read_text())
plan = json.loads((D/'plan.json').read_text())
candidate = json.loads((D/'exact-cleanup-candidate.json').read_text())
identity = d['identity']; base = d['base']; runtime = d['runtime']; batch = plan['output']
INDICES = [14,30,37,88,100,106,114,160,168,177]
sha = lambda data: hashlib.sha256(data).hexdigest()
assert identity == '352032b855f2011308f237de668036cfad8da481dd5454807d4bbb7f7049f69c'
assert d['commit'] == '70654f9994c06d0cece3c25222ecf1784aae58d5'
assert sha((D/'exact-cleanup-candidate.json').read_bytes()) == '96bf267ec2ba57cd976223c0d715706cefc0482f690a28af92ea97b610655238'
assert len(candidate['files']) == 2612 and sum(e['bytes'] for e in candidate['files']) == 43772800835
assert sorted(candidate['indices']) == INDICES
assert len({e['source'] for e in candidate['files']}) == 2612

def save(name, data):
    with (E/name).open('x') as f: json.dump(data, f, indent=2, sort_keys=True)

def run(code, label):
    data = source(code, label+'=')
    save(label+'-'+str(time.time_ns())+'.json', data)
    print(label, json.dumps(data, indent=2), flush=True)
    return data

COMMON = f'''from pathlib import Path
import sys,json,hashlib,subprocess,fcntl,os,time,shutil
base=Path({base!r});root=Path({batch!r});runtime=Path({runtime!r})
sys.path.insert(0,str(runtime/'scripts/a6000'))
import native_pilot as n,native_batch as b,capacity_continuation as cap,offload_storage as off,offload_boundary as boundary,compact_storage as c
plan=json.loads((base/'plan.json').read_text());identity={identity!r};assert b.digest(plan)==identity
candidate=json.loads((base/'exact-cleanup-candidate.json').read_text())
h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert h(base/'exact-cleanup-candidate.json')=={d['candidate_sha256']!r}
pins=list(plan['offload_manifests'].values())
config=dict(plan['offload_remote'],plan_identity=identity,manifest_pins=pins)
rows={{str(r['index']):r for r in plan['scenes']}}
scenes={{k:Path(rows[k]['scene']) for k in candidate['scenes']}}
def installed():
 assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=runtime,text=True).strip()=={d['commit']!r}
 assert not subprocess.check_output(['git','diff','HEAD','--binary'],cwd=runtime)
 for rel,hash_ in plan['code_sha256'].items():assert h(runtime/rel)==hash_,rel
 for rel,hash_ in plan['native_code_sha256'].items():assert h(n.REPO/rel)==hash_,rel
 assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=n.REPO,text=True).strip()=='9abcf26e98933a38b18367d164e764ea798474db'
 assert not subprocess.check_output(['git','diff','HEAD','--binary'],cwd=n.REPO)
 for key,scene in scenes.items():
  assert h(scene/'.storage/offload.json')==h(base/('scene-'+key+'-offload.json'))
  assert h(scene/'.storage/offload-manifest.json')==h(base/('scene-'+key+'-manifest.json'))
def export_all():
 result={{}}
 for key,pin in plan['offload_manifests'].items():
  row=rows[key];ex=off.verify_completed(Path(row['scene']),row,plan,identity,n.STAGES,{{}},config)
  for info in ex.values():
   try:off.require_local(info)
   except RuntimeError:pass
   else:raise RuntimeError('Unexpected local bytes')
  result[key]=len(ex)
 assert sum(result.values())==7355,result
 return result
def protections():
 keep=[];fds=[];dependencies=[]
 for scene in scenes.values():
  for p in scene.rglob('*'):
   assert not p.is_symlink(),str(p)
   if 'KEEP' in p.name.upper():keep.append(str(p))
  for parent in [scene,*scene.parents]:
   assert not parent.is_symlink(),str(parent)
   if parent==Path('/'):break
   keep.extend(str(p) for p in parent.iterdir() if 'KEEP' in p.name.upper())
 assert not keep,keep
 for p in Path('/proc').glob('[0-9]*/fd/*'):
  try:
   target=str(p.readlink())
   if any(target.startswith(str(scene)+'/') for scene in scenes.values()):
    flags=next(l.split()[1] for l in (p.parent.parent/'fdinfo'/p.name).read_text().splitlines() if l.startswith('flags:'))
    fds.append(dict(target=target,mode=int(flags,8)&3,pid=int(p.parent.parent.name),fd=p.name))
  except (OSError,StopIteration):pass
 assert all(x['mode']==0 for x in fds),fds
 removal={{e['source'] for e in candidate['files']}}
 assert not removal.intersection(x['target'] for x in fds),fds
 for other in root.glob('LayerPano3D/photorealistic/index_*'):
  for p in other.rglob('*.json'):
   if 'payload' in p.parts:continue
   text=p.read_text()
   for scene in scenes.values():
    if other!=scene and str(scene)+'/' in text:dependencies.append(str(p))
 assert not dependencies,dependencies
 return dict(keep=keep,fds=fds,dependencies=dependencies)
def retained(deleted):
 result={{}}
 for key,row in candidate['scenes'].items():
  scene=scenes[key];record,entries=off.load_record(scene)
  for e in row['controls']+row['preserve_payload']:
   off.checked(off.regular(scene,str(Path(e['source']).relative_to(scene))),e['bytes'],e['sha256'])
  expected={{e['source'] for e in entries}}
  if deleted:expected-={{e['source'] for e in row['remove']}}
  expected.update(str(scene/p) for p in ['.storage/offload.json','.storage/offload-manifest.json'])
  actual={{str(p) for p in scene.rglob('*') if p.is_file()}}
  assert expected==actual,dict(scene=key,extra=list(actual-expected),missing=list(expected-actual))
  result[key]=dict(controls=len(row['controls']),events=len(row['preserve_payload']),files=len(actual))
 return result
'''

WHITE_CODE = f'''from pathlib import Path
import sys,json,hashlib,time
r=Path({W!r});sys.path.insert(0,str(r));import campaign_backup as c
owner=json.loads((r/'queue-owner.json').read_text());assert owner['pid']==3244935
argv=(Path('/proc')/str(owner['pid'])/'cmdline').read_bytes().replace(b'\\0',b' ').decode();assert 'campaign_backup.py worker' in argv
assert not (r/'queue-exit.json').exists()
catalog=c.query(r,dict(mode='catalog'));entries=c.query(r,dict(mode='freeze',scene=5))
from nas_stream import encode
assert hashlib.sha256(encode(entries)).hexdigest()=={PIN!r}
assert len(catalog['completed'])>=45 and 627 in catalog['completed'] and 568 not in catalog['completed']
assert catalog['failed']==[dict(index=568,reason='method_failed/no_retained_foreground')]
print('WHITE='+json.dumps(dict(utc=time.time(),owner=owner,argv=argv,catalog=catalog,manifest5_digest=hashlib.sha256(encode(entries)).hexdigest(),worker_sha=hashlib.sha256((r/'campaign_backup.py').read_bytes()).hexdigest(),queue_state=json.loads((r/'queue-state.json').read_text()),exit=None)))
'''
def whiteproof(label):
    raw=white(pack(WHITE_CODE))
    obj=json.loads(next(line[6:] for line in raw.splitlines() if line.startswith('WHITE=')))
    save(label+'-'+str(time.time_ns())+'.json',obj)
    print(label, json.dumps({k:v for k,v in obj.items() if k!='queue_state'}),flush=True)
    return obj

def stage():
    whiteproof('white-before-staging')
    bundle=E/'runtime.bundle'
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip()=='0c17245ec84ddb5a066fc4e98d2b463938fbb37a'
    # git bundle advertises named refs, not a raw commit expression. The two
    # archive-only descendants travel too; runtime remains the exact reviewed SHA.
    subprocess.run(['git','bundle','create',str(bundle),'HEAD','^f78639314f9c2c9b4aabb981dda35dadf01278cb'],cwd=REPO,check=True)
    names=['archive.json','plan.json','exact-cleanup-candidate.json','deployment.json','backup-config.json','source-shim.py']
    for key in candidate['scenes']:names += ['scene-'+key+'-offload.json','scene-'+key+'-manifest.json']
    files={name:(D/name).read_text() for name in names}
    freeze=dict(files={k:sha(v.encode()) for k,v in files.items()},bundle_sha=sha(bundle.read_bytes()),runtime=d['commit'],identity=identity,candidate_sha=d['candidate_sha256'])
    save('freeze.json',freeze)
    code=f'''from pathlib import Path
import fcntl,subprocess,json,hashlib,base64,os
root=Path({batch!r});base=Path({base!r});repo=Path('/workspace/LayerPano3D');archive={json.loads((D/'archive.json').read_text())!r}
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert json.loads((root/'state.json').read_text())==archive['state']
 assert json.loads((root/archive['predecessor_exit']).read_text())==archive['exit']
 assert not Path('/proc/102947').exists()
 assert not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
 assert not base.exists(),'Stage already exists: inspect NEVER replay'
 assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()=='9abcf26e98933a38b18367d164e764ea798474db'
 assert not subprocess.check_output(['git','diff','HEAD','--binary'],cwd=repo)
 base.mkdir(mode=0o700)
 bundle=base/'runtime.bundle';bundle.write_bytes(base64.b64decode({base64.b64encode(bundle.read_bytes()).decode()!r}))
 assert hashlib.sha256(bundle.read_bytes()).hexdigest()=={freeze['bundle_sha']!r}
 subprocess.run(['git','bundle','verify',str(bundle)],cwd=repo,check=True)
 subprocess.run(['git','fetch',str(bundle),'HEAD'],cwd=repo,check=True)
 subprocess.run(['git','worktree','add','--detach',str(base/'runtime'),{d['commit']!r}],cwd=repo,check=True)
 for name,text in {files!r}.items():
  p=base/name
  with p.open('x') as f:f.write(text);f.flush();os.fsync(f.fileno())
  p.chmod(0o444)
 prior=Path({S+'/campaign_backup.py'!r});oldconfig=Path({batch+'/control/capacity0150-v1/backup-config.json'!r})
 for name,p in [('source-before.py',prior),('source-before-config.json',oldconfig)]:
  out=base/name
  with out.open('xb') as f:f.write(p.read_bytes());f.flush();os.fsync(f.fileno())
  out.chmod(0o444)
 for key in {list(candidate['scenes'])!r}:
  scene=root/'LayerPano3D/photorealistic'/('index_%04d'%int(key))
  storage=scene/'.storage';storage.mkdir(exist_ok=True)
  for dest,src in [('offload.json','scene-'+key+'-offload.json'),('offload-manifest.json','scene-'+key+'-manifest.json')]:
   with (storage/dest).open('xb') as f:f.write((base/src).read_bytes());f.flush();os.fsync(f.fileno())
   (storage/dest).chmod(0o444)
 print('STAGED='+json.dumps(dict(hashes={{name:hashlib.sha256((base/name).read_bytes()).hexdigest() for name in {names!r}}},source_old_sha=hashlib.sha256(prior.read_bytes()).hexdigest(),keys_sha=hashlib.sha256(Path('/root/.ssh/authorized_keys').read_bytes()).hexdigest(),generation_launched=False)))
'''
    result=run(code,'STAGED');assert result['hashes']==freeze['files'];save('staged.json',result)
    run(COMMON+'''installed()
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 complete,pending=cap.preflight(root,plan,cap.read_archive(plan))
 assert len(complete)==45 and len(pending)==22 and pending[0]==647
 print('INSTALLED='+json.dumps(dict(identity=identity,commit=plan['runtime_commit'],retained=retained(False),protections=protections(),batch_lock=True,no_model=True)))
''','INSTALLED')

def attest():
    sys.path.insert(0,str(REPO/'scripts/a6000'));import offload_boundary as boundary
    now=time.time();pins=plan['offload_manifests']
    request=dict(protocol=boundary.PROTOCOL,nonce=plan['offload_remote']['nonce'],launch_id=plan['offload_remote']['launch_id'],plan_identity=identity,issued=now-1,expires=now+850,manifests=list(pins.values()))
    server=dict(control_root=W,data_root='/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D',manifests={pin:dict(manifest='scenes/index_%04d/manifest.json'%int(k),acceptance='scenes/index_%04d/acceptance.json'%int(k)) for k,pin in pins.items()})
    code=bootstrap(('offload_remote','offload_boundary'))+f'''import offload_boundary as boundary
print(json.dumps(boundary.attest(json.load(sys.stdin),{server!r})))
'''
    snapshot=boundary.collect(WHITE+['/usr/bin/python3 -c '+shlex.quote(code)],request,timeout=850)
    save('attestation-'+str(time.time_ns())+'.json',snapshot)
    run(COMMON+f'''snapshot={snapshot!r}
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);installed();cap.preflight(root,plan,cap.read_archive(plan))
 boundary.validate(snapshot,config,identity,pins)
 target=base/'snapshot.json'
 if target.exists():os.rename(target,base/('snapshot-prior-'+str(time.time_ns())+'.json'))
 with target.open('x') as f:json.dump(snapshot,f,sort_keys=True);f.flush();os.fsync(f.fileno())
 target.chmod(0o444)
 assert json.loads(target.read_text())==snapshot
 ex=export_all();protection=protections()
 deleted=(base/'cleanup-result.json').exists()
 if not deleted:
  for scene in scenes.values():
   for e in off.load_record(scene)[1]:off.checked(off.regular(scene,str(Path(e['source']).relative_to(scene))),e['bytes'],e['sha256'])
 retained_result=retained(deleted)
 print('ATTESTED='+json.dumps(dict(utc=time.time(),expires=snapshot['request']['expires'],manifest_count=len(snapshot['responses']),files=sum(len(r['entries']) for r in snapshot['responses'].values()),bytes=sum(e['bytes'] for r in snapshot['responses'].values() for e in r['entries']),exports=ex,local_byte_consumers_refused=sum(ex.values()),source_all_sha=not deleted,snapshot_sha=h(target),protections=protection,retained=retained_result)))
''','ATTESTED')

def activate():
    before=whiteproof('white-before-activation');staged=json.loads((E/'staged.json').read_text())
    run(COMMON+f'''installed()
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);cap.preflight(root,plan,cap.read_archive(plan));ex=export_all()
 target=Path({S+'/campaign_backup.py'!r});assert h(target)=={staged['source_old_sha']!r}
 assert h('/root/.ssh/authorized_keys')=={staged['keys_sha']!r}
 temp=target.with_name('capacity-bc66-publish.py')
 with temp.open('xb') as f:f.write((base/'source-shim.py').read_bytes());f.flush();os.fsync(f.fileno())
 temp.chmod(0o444);os.replace(temp,target)
 print('ACTIVATED='+json.dumps(dict(active_sha=h(target),expected_sha=h(base/'source-shim.py'),keys_sha=h('/root/.ssh/authorized_keys'),exports=ex)))
''','ACTIVATED')
    after=whiteproof('white-after-activation')
    for key in ('owner','argv','manifest5_digest','worker_sha'):assert before[key]==after[key]
    assert after['catalog']['completed']==before['catalog']['completed']
    save('compatibility.json',dict(verified=True,before=before,after=after))

def cleanup():
    assert json.loads((E/'compatibility.json').read_text())['verified']
    staged=json.loads((E/'staged.json').read_text())
    run(COMMON+f'''installed()
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);archive=cap.read_archive(plan);cap.preflight(root,plan,archive);export_all()
 assert h(Path({S+'/campaign_backup.py'!r}))==h(base/'source-shim.py')
 assert h('/root/.ssh/authorized_keys')=={staged['keys_sha']!r}
 assert not (base/'deletion-ledger.jsonl').exists(),'NEVER replay deletion; reconcile ledger'
 assert len(candidate['files'])==2612 and sum(e['bytes'] for e in candidate['files'])==43772800835
 protection=protections();retained(False)
 for key,scene in scenes.items():
  for e in off.load_record(scene)[1]:off.checked(off.regular(scene,str(Path(e['source']).relative_to(scene))),e['bytes'],e['sha256'])
 for e in candidate['files']:
  p=Path(e['source']);assert 'payload' in p.parts and any(p.is_relative_to(scene) for scene in scenes.values())
  assert p.is_file() and not p.is_symlink()
 boundary.validate(json.loads((base/'snapshot.json').read_text()),config,identity,pins)
 before=shutil.disk_usage(root).free
 with (base/'deletion-ledger.jsonl').open('x') as ledger:
  # Refresh all reader/KEEP/dependency protections per scene and fsync each exact
  # intent before unlink. No external writer can acquire the held batch lock.
  prior=None
  for e in candidate['files']:
   scene=next(scene for scene in scenes.values() if Path(e['source']).is_relative_to(scene))
   if scene!=prior:protections();cap.no_model_writer();prior=scene
   boundary.validate(json.loads((base/'snapshot.json').read_text()),config,identity,pins)
   p=off.regular(scene,str(Path(e['source']).relative_to(scene)));off.checked(p,e['bytes'],e['sha256'])
   ledger.write(json.dumps(dict(action='intent',entry=e,utc=time.time()))+'\\n');ledger.flush();os.fsync(ledger.fileno())
   p.unlink()
   directory=os.open(str(p.parent),os.O_DIRECTORY);os.fsync(directory);os.close(directory)
   ledger.write(json.dumps(dict(action='deleted',entry=e,utc=time.time()))+'\\n');ledger.flush();os.fsync(ledger.fileno())
 assert all(not Path(e['source']).exists() for e in candidate['files'])
 kept=retained(True);ex=export_all();cap.verify_retained(plan,archive)
 free=shutil.disk_usage(root).free;budget=b.admission(root,'gs',0,plan)
 result=dict(files_deleted=2612,deleted_bytes=43772800835,free_before=before,free_after=free,actual_free_delta=free-before,gs_budget=budget,uri_exports=ex,retained=kept,controls_retained=sum(v['controls'] for v in kept.values()),events_retained=sum(v['events'] for v in kept.values()),ledger_sha=h(base/'deletion-ledger.jsonl'),utc=time.time())
 with (base/'cleanup-result.json').open('x') as f:json.dump(result,f,indent=2);f.flush();os.fsync(f.fileno())
 print('CLEANED='+json.dumps(result))
''','CLEANED')

def launch():
    assert json.loads((E/'compatibility.json').read_text())['verified']
    argv=d['argv'];prefix=' '.join(argv)+' '
    result=run(COMMON+f'''installed()
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert not (base/'launch.json').exists() and not (base/'launch-intent.json').exists() and not Path({d['exit_path']!r}).exists()
 assert not (root/'control'/('boundary-launch-'+config['launch_id']+'.json')).exists()
 archive=cap.read_archive(plan);complete,pending=cap.preflight(root,plan,archive);export_all();protections();retained(True)
 assert len(complete)==45 and pending[0]==647 and len(pending)==22
 assert json.loads((base/'cleanup-result.json').read_text())['files_deleted']==2612
 assert all(not Path(e['source']).exists() for e in candidate['files'])
 for row in plan['scenes']:assert n.sha(row['source'])==row['identity']['source_sha256']
 budget=b.admission(root,'gs',0,plan);assert not (root/'control/pause-request.json').exists()
 argv={argv!r};shell='source /workspace/layerpano3d-a6000/env.sh; exec '+__import__('shlex').join(argv)
 with (base/'launch-intent.json').open('x') as f:json.dump(dict(identity=identity,utc=b.utc(),budget=budget,argv=argv),f);f.flush();os.fsync(f.fileno())
 fcntl.flock(lock,fcntl.LOCK_UN)
 with (base/'driver.log').open('xb') as log:
  child=subprocess.Popen(['bash','-lc',shell],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True,close_fds=True)
 result=dict(pid=child.pid,argv=argv,identity=identity,plan=str(base/'plan.json'),process_prefix={prefix!r},exit_path={d['exit_path']!r},utc=b.utc(),predecessor_pid=102947,predecessor_exit=75)
 with (base/'launch.json').open('x') as f:json.dump(result,f,indent=2);f.flush();os.fsync(f.fileno())
 print('LAUNCHED='+json.dumps(result))
''','LAUNCHED')
    save('launch.json',result)
    binding=dict(result,observer=runtime+'/scripts/a6000/observe_fault.py',launch_path=base+'/launch.json',runtime_commit=d['commit'])
    p=ROOT/'recovery0568-monitor.json';save('watchdog-binding-before.json',json.loads(p.read_text()));save('watchdog-binding.json',binding)
    temp=E/'watchdog-binding.new.json'
    with temp.open('x') as f:json.dump(binding,f,indent=2);f.flush();__import__('os').fsync(f.fileno())
    temp.replace(p)
    assert json.loads(p.read_text())==binding
    print('BOUND_EXISTING_WATCHDOG',result['pid'])

def observe():
    launch=json.loads((E/'launch.json').read_text())
    obj=run(COMMON+f'''import observe_fault
installed();snapshot=observe_fault.snapshot({base+'/launch.json'!r})
assert snapshot['state']['identity']==identity
assert snapshot['driver_process']['pid']=={launch['pid']}
archive=cap.read_archive(plan)
# Full failed-tree/control integrity remains separate from catalog lineage.
import serial_capacity as serial,fault_continuation as fault
original=serial.original_fault(plan);fault.verify_retained(original,fault.read_archive(original))
serial.verify_controls(root,archive)
ledger=[json.loads(line) for line in (base/'deletion-ledger.jsonl').read_text().splitlines()]
deleted=[x['entry'] for x in ledger if x['action']=='deleted']
assert deleted==candidate['files'] and len(deleted)==2612
assert all(not Path(e['source']).exists() for e in deleted)
kept=retained(True);active=[]
for item in snapshot['scenes']:
 for partial in item['partials']:
  if item['scene']=='index_0568':continue
  log=Path(partial['path'])/'stdout.log'
  active.append(dict(scene=item['scene'],**partial,log_bytes=log.stat().st_size if log.exists() else 0))
models=[]
for p in Path('/proc').glob('[0-9]*/cmdline'):
 try:
  args=p.read_bytes().split(b'\\0')
  if any(a.decode(errors='replace').endswith(('run_layerpano.py','render_video_360.py','render_video_zigzag.py','gen_panodepth.py')) for a in args):models.append(dict(pid=int(p.parent.name),argv=b' '.join(args).decode(errors='replace')))
 except OSError:pass
print('OBSERVED='+json.dumps(dict(utc=snapshot['utc'],state=snapshot['state'],driver=snapshot['driver_process'],exit=snapshot['driver_exit'],accounting=snapshot['campaign_accounting'],free_bytes=snapshot['free_bytes'],gpu=snapshot['gpu'],active=active,models=models,retained=kept,deletion_readback=dict(files=len(deleted),bytes=sum(e['bytes'] for e in deleted),ledger_sha=h(base/'deletion-ledger.jsonl'),absent=True),cleanup=json.loads((base/'cleanup-result.json').read_text()),driver_log=(base/'driver.log').read_text()[-4000:])))
''','OBSERVED')
    proof=whiteproof('white-after-launch')
    assert proof['catalog']['identity']==identity
    before=json.loads((E/'compatibility.json').read_text())['after']
    for key in ('owner','argv','manifest5_digest','worker_sha'):assert proof[key]==before[key]
    return obj

if __name__=='__main__':
    {'stage':stage,'attest':attest,'activate':activate,'cleanup':cleanup,'launch':launch,'observe':observe}[sys.argv[1]]()
