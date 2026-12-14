"""Explicit run628 operational steps for reviewed d14fb52 exact7074 ONLY.
No implicit staging/attestation/retries; fixed original request expiry throughout.
"""
import hashlib,json,os,sys,time
from pathlib import Path
from capacity_v2_prepare import source,S,W
from direct_inspect import white
from deploy_direct import pack
R=Path(__file__).resolve().parent;D=R/'capacity-3520-v3-7200';E=R/'capacity-3520-v3-7200-execution'
d=json.loads((D/'deployment.json').read_text());plan=json.loads((D/'plan.json').read_text())
candidate=json.loads((D/'exact-cleanup-candidate.json').read_text());source_rows=json.loads((D/'source-manifests.json').read_text())
assert d['identity']=='5a03657e0a5d4b547144881098f0e949d67443c971185b5ac8d73deb6b103433'
assert d['commit']=='d14fb5283f8533d357d7d1976913d8200733a10c'
assert hashlib.sha256((D/'exact-cleanup-candidate.json').read_bytes()).hexdigest()=='c0a88563ed1cfc8ed2e0f3ad78cb1d022c1ad3a3a36012e69851b2809c226b1e'
assert len(candidate['files'])==7074 and sum(e['bytes'] for e in candidate['files'])==124106941107
assert candidate['files']==[e for row in source_rows.values() for e in row['remove']] or sorted(candidate['files'],key=lambda e:e['source'])==sorted([e for row in source_rows.values() for e in row['remove']],key=lambda e:e['source'])
for name,want in json.loads((D/'freeze.json').read_text()).items():assert hashlib.sha256((D/name).read_bytes()).hexdigest()==want
stage=json.loads((E/'staged.json').read_text())
sidecars=json.loads((R/'capacity-3520-execution/sidecars.json').read_text())['result']
def save(name,obj):
 with (E/name).open('x') as f:json.dump(obj,f,indent=2,sort_keys=True);f.flush();os.fsync(f.fileno())
def run(code,label):
 x=source(code,label+'=');save(label+'.json',x);print(label,json.dumps(x),flush=True);return x
COMMON=f'''from pathlib import Path
import sys,json,hashlib,subprocess,fcntl,os,time,shutil
base=Path({d['base']!r});root=Path({plan['output']!r});runtime=base/'runtime';sys.path.insert(0,str(runtime/'scripts/a6000'))
import native_pilot as n,native_batch as b,capacity_continuation as cap,offload_storage as off,offload_boundary as boundary,compact_storage as c
plan=json.loads((base/'plan.json').read_text());identity={d['identity']!r};assert b.digest(plan)==identity
h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert h(base/'exact-cleanup-candidate.json')=={d['candidate_sha256']!r}
candidate=json.loads((base/'exact-cleanup-candidate.json').read_text());source_rows={source_rows!r}
rows={{str(r['index']):r for r in plan['scenes']}};scenes={{key:Path(rows[key]['scene']) for key in source_rows}}
pins=list(plan['offload_manifests'].values());config=dict(plan['offload_remote'],plan_identity=identity,manifest_pins=pins)
request={json.loads((E/'request.json').read_text())!r}
def deadline():boundary.context(request)
def snapshot_check():
 snapshot=json.loads((base/'snapshot.json').read_text());assert snapshot['request']==request
 boundary.validate(snapshot,config,identity,pins);return snapshot
def installed():
 assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=runtime,text=True).strip()=={d['commit']!r}
 assert not subprocess.check_output(['git','diff','HEAD','--binary'],cwd=runtime)
 for rel,want in plan['code_sha256'].items():assert h(runtime/rel)==want,rel
 for rel,want in plan['native_code_sha256'].items():assert h(n.REPO/rel)==want,rel
 assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=n.REPO,text=True).strip()=='9abcf26e98933a38b18367d164e764ea798474db'
 assert not subprocess.check_output(['git','diff','HEAD','--binary'],cwd=n.REPO)
 for key,row in {sidecars!r}.items():
  for name,want in row['hashes'].items():assert h(scenes[key]/'.storage'/name)==want
  record,entries=off.load_record(scenes[key]);assert record['manifest_sha256']==row['pin']
 assert h('/root/.ssh/authorized_keys')=={stage['keys_sha']!r}
def preflight():
 complete,pending=cap.preflight(root,plan,cap.read_archive(plan));assert len(complete)==56 and len(pending)==11 and pending[0]==833
 assert not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
 deadline();return complete,pending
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
 removal={{e['source'] for e in candidate['files']}};assert not removal.intersection(x['target'] for x in fds),fds
 for other in root.glob('LayerPano3D/photorealistic/index_*'):
  for p in other.rglob('*.json'):
   if 'payload' in p.parts:continue
   text=p.read_text()
   for scene in scenes.values():
    if other!=scene and str(scene)+'/' in text:dependencies.append(str(p))
 assert not dependencies,dependencies
 deadline();return dict(keep=keep,fds=fds,dependencies=dependencies)
def retained(deleted):
 result={{}}
 for key,row in source_rows.items():
  scene=scenes[key];record,entries=off.load_record(scene);assert entries==row['entries']
  for e in row['controls']+row['preserve_payload']:
   off.checked(off.regular(scene,str(Path(e['source']).relative_to(scene))),e['bytes'],e['sha256'])
  expected={{e['source'] for e in entries}}
  if deleted:expected-={{e['source'] for e in row['remove']}}
  expected.update(str(scene/p) for p in ['.storage/offload.json','.storage/offload-manifest.json'])
  actual={{str(p) for p in scene.rglob('*') if p.is_file()}}
  assert expected==actual,dict(scene=key,extra=list(actual-expected),missing=list(expected-actual))
  result[key]=dict(controls=len(row['controls']),events=len(row['preserve_payload']),files=len(actual))
 assert sum(v['controls'] for v in result.values())==2862
 assert sum(v['events'] for v in result.values())==108
 deadline();return result
def exports():
 result={{}}
 for key,pin in plan['offload_manifests'].items():
  row=rows[key];ex=off.verify_completed(Path(row['scene']),row,plan,identity,n.STAGES,{{}},config)
  assert ex
  for info in ex.values():
   try:off.require_local(info)
   except RuntimeError:pass
   else:raise RuntimeError('Unexpected local bytes')
  result[key]=len(ex)
 assert len(result)==38;deadline();return result
def verify_original():
 import serial_capacity as serial,fault_continuation as fault
 original=serial.original_fault(plan);fault.verify_retained(original,fault.read_archive(original))
 serial.verify_controls(root,cap.read_archive(plan));deadline()
'''
def freshsource():
 assert json.loads((E/'collect-result.json').read_text())['proof_valid']
 return run(COMMON+'''started=time.monotonic()
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);installed();preflight();before=protections();result=[]
 for key,row in source_rows.items():
  scene=scenes[key];record,entries=off.load_record(scene);assert entries==row['entries']
  for e in entries:
   deadline();off.checked(off.regular(scene,str(Path(e['source']).relative_to(scene))),e['bytes'],e['sha256'])
  result.append(dict(index=int(key),files=len(entries),bytes=sum(e['bytes'] for e in entries)))
 kept=retained(False);verify_original();preflight()
 for row in plan['scenes']:assert n.sha(row['source'])==row['identity']['source_sha256']
 prefix=[];row=rows['833']
 for i,name in enumerate(n.STAGES):
  path=Path(row['scene'])/('stage_%d_%s'%(i+2,name))
  if not path.exists():break
  receipt=json.loads((path/'receipt.json').read_text());assert receipt['exit']==0 and receipt['identity']==plan['resume_identity']
  for info in c.logical(path).values():c.stable(c.safe(path.parent,info['canonical']),info['sha256'])
  prefix.append(name)
 assert len(prefix)==5;deadline()
 print('SOURCE='+json.dumps(dict(utc=time.time(),elapsed=time.monotonic()-started,files=sum(x['files'] for x in result),bytes=sum(x['bytes'] for x in result),scenes=result,protections=before,retained=kept,prefix0833=prefix,failed0568_verified=True,free_bytes=shutil.disk_usage(root).free,deleted=0,launched=False)))
''','SOURCE')
def install():
 final=json.loads((E/'snapshot-final-stability.json').read_text());source_end=json.loads((E/'SOURCE.json').read_text())['utc']
 assert final['stability']['started']>=source_end
 # The authenticated metadata channel transports bounded proof, never asset bytes.
 return run(COMMON+f'''snapshot={final!r}
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);installed();preflight();protections();verify_original()
 assert snapshot['request']==request;boundary.validate(snapshot,config,identity,pins)
 assert snapshot['stability']['started']>={source_end!r}
 target=base/'snapshot.json';assert not target.exists()
 with target.open('x') as f:json.dump(snapshot,f,sort_keys=True);f.flush();os.fsync(f.fileno())
 target.chmod(0o444);assert json.loads(target.read_text())==snapshot
 ex=exports();kept=retained(False)
 print('INSTALLED='+json.dumps(dict(utc=time.time(),snapshot_sha=h(target),stability=snapshot['stability'],source_finished={source_end!r},exports=ex,retained=kept,deleted=0,launched=False)))
''','INSTALLED')
def whiteproof(label):
 code=f'''from pathlib import Path
import sys,json,time,hashlib
root=Path({W!r});sys.path.insert(0,str(root));import campaign_backup as c
owner=json.loads((root/'queue-owner.json').read_text());assert owner['pid']==3244935
argv=(Path('/proc')/str(owner['pid'])/'cmdline').read_bytes().replace(b'\\0',b' ').decode();assert 'campaign_backup.py worker' in argv
assert not (root/'queue-exit.json').exists()
catalog=c.query(root,dict(mode='catalog'));assert len(catalog['completed'])==56 and 568 not in catalog['completed']
assert catalog['failed']==[dict(index=568,reason='method_failed/no_retained_foreground')]
entries=c.query(root,dict(mode='freeze',scene=5));from nas_stream import encode
pin=hashlib.sha256(encode(entries)).hexdigest();assert pin=={plan['offload_manifests']['5']!r}
print('WHITE='+json.dumps(dict(utc=time.time(),owner=owner,argv=argv,catalog=catalog,manifest5_digest=pin,worker_sha=hashlib.sha256((root/'campaign_backup.py').read_bytes()).hexdigest())))
'''
 raw=white(pack(code));obj=json.loads(next(line[6:] for line in raw.splitlines() if line.startswith('WHITE=')));save(label+'.json',obj);print(label,json.dumps(obj),flush=True);return obj
def activate():
 before=whiteproof('white-before-activation')
 run(COMMON+f'''with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);installed();preflight();snapshot_check();exports();protections();verify_original()
 target=Path({S+'/campaign_backup.py'!r});assert h(target)=={stage['source_old_sha']!r}
 temp=target.with_name('capacity-3520-v3-7200-publish.py');deadline()
 with temp.open('xb') as f:f.write((base/'source-shim.py').read_bytes());f.flush();os.fsync(f.fileno())
 temp.chmod(0o444);deadline();os.replace(temp,target)
 assert h(target)==h(base/'source-shim.py')
 print('ACTIVATED='+json.dumps(dict(utc=time.time(),active_sha=h(target),expected_sha=h(base/'source-shim.py'),keys_sha=h('/root/.ssh/authorized_keys'))))
''','ACTIVATED')
 after=whiteproof('white-after-activation')
 for key in ('owner','argv','manifest5_digest','worker_sha'):assert before[key]==after[key]
 assert after['catalog']['completed']==before['catalog']['completed']
 save('compatibility.json',dict(verified=True,before=before,after=after))
def cleanup():
 assert json.loads((E/'compatibility.json').read_text())['verified']
 return run(COMMON+f'''with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);installed();preflight();snapshot_check();exports();verify_original()
 assert h({S+'/campaign_backup.py'!r})==h(base/'source-shim.py')
 assert not (base/'deletion-ledger.jsonl').exists(),'NEVER replay; reconcile partial ledger'
 assert len(candidate['files'])==7074 and sum(e['bytes'] for e in candidate['files'])==124106941107
 protection=protections();retained(False);localstats={{}}
 for key,row in source_rows.items():
  for e in row['entries']:
   deadline();path=off.regular(scenes[key],str(Path(e['source']).relative_to(scenes[key])));off.checked(path,e['bytes'],e['sha256'])
   if e in row['remove']:
    st=path.stat();localstats[str(path)]=[getattr(st,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')]
 for e in candidate['files']:
  path=Path(e['source']);assert 'payload' in path.parts and any(path.is_relative_to(scene) for scene in scenes.values())
  assert path.is_file() and not path.is_symlink() and str(path) in localstats
 snapshot_check();before=shutil.disk_usage(root).free;prior=None;started=time.monotonic()
 with (base/'deletion-ledger.jsonl').open('x') as ledger:
  for e in candidate['files']:
   scene=next(scene for scene in scenes.values() if Path(e['source']).is_relative_to(scene))
   if scene!=prior:protections();cap.no_model_writer();prior=scene
   deadline();path=off.regular(scene,str(Path(e['source']).relative_to(scene)));off.checked(path,e['bytes'],e['sha256'])
   st=path.stat();assert [getattr(st,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')]==localstats[str(path)]
   ledger.write(json.dumps(dict(action='intent',entry=e,utc=time.time()))+'\\n');ledger.flush();os.fsync(ledger.fileno())
   deadline();path.unlink();directory=os.open(str(path.parent),os.O_DIRECTORY);os.fsync(directory);os.close(directory)
   ledger.write(json.dumps(dict(action='deleted',entry=e,utc=time.time()))+'\\n');ledger.flush();os.fsync(ledger.fileno())
 assert all(not Path(e['source']).exists() for e in candidate['files'])
 kept=retained(True);ex=exports();verify_original();preflight();budget=b.admission(root,'gs',0,plan);deadline()
 result=dict(utc=time.time(),elapsed=time.monotonic()-started,files_deleted=7074,deleted_bytes=124106941107,free_before=before,free_after=shutil.disk_usage(root).free,gs_budget=budget,uri_exports=ex,retained=kept,controls_retained=2862,events_retained=108,ledger_sha=h(base/'deletion-ledger.jsonl'))
 with (base/'cleanup-result.json').open('x') as f:json.dump(result,f,indent=2);f.flush();os.fsync(f.fileno())
 assert json.loads((base/'cleanup-result.json').read_text())==result
 print('CLEANED='+json.dumps(result))
''','CLEANED')
def launch():
 assert json.loads((E/'compatibility.json').read_text())['verified']
 argv=d['argv'];prefix=' '.join(argv)+' '
 result=run(COMMON+f'''with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);installed();preflight();snapshot_check();exports();protections();retained(True);verify_original()
 assert h({S+'/campaign_backup.py'!r})==h(base/'source-shim.py')
 assert not (base/'launch.json').exists() and not (base/'launch-intent.json').exists() and not Path({d['exit_path']!r}).exists()
 assert not (root/'control'/('boundary-launch-'+config['launch_id']+'.json')).exists()
 assert json.loads((base/'cleanup-result.json').read_text())['files_deleted']==7074
 assert all(not Path(e['source']).exists() for e in candidate['files'])
 for row in plan['scenes']:assert n.sha(row['source'])==row['identity']['source_sha256']
 budget=b.admission(root,'gs',0,plan);assert budget['reserve_bytes']==10000000000
 assert not (root/'control/pause-request.json').exists();argv={argv!r};shell='source /workspace/layerpano3d-a6000/env.sh; exec '+__import__('shlex').join(argv);deadline()
 with (base/'launch-intent.json').open('x') as f:json.dump(dict(identity=identity,utc=b.utc(),budget=budget,argv=argv),f);f.flush();os.fsync(f.fileno())
 deadline();fcntl.flock(lock,fcntl.LOCK_UN)
 with (base/'driver.log').open('xb') as log:
  deadline();child=subprocess.Popen(['bash','-lc',shell],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True,close_fds=True)
 result=dict(pid=child.pid,argv=argv,identity=identity,plan=str(base/'plan.json'),process_prefix={prefix!r},exit_path={d['exit_path']!r},utc=b.utc(),predecessor_pid=106935,predecessor_exit=75)
 with (base/'launch.json').open('x') as f:json.dump(result,f,indent=2);f.flush();os.fsync(f.fileno())
 assert json.loads((base/'launch.json').read_text())==result
 print('LAUNCHED='+json.dumps(result))
''','LAUNCHED')
 binding=dict(result,observer=d['runtime']+'/scripts/a6000/observe_fault.py',launch_path=d['base']+'/launch.json',runtime_commit=d['commit'])
 path=R/'recovery0568-monitor.json';save('watchdog-binding-before.json',json.loads(path.read_text()));save('watchdog-binding.json',binding)
 temp=E/'watchdog-binding.new.json'
 with temp.open('x') as f:json.dump(binding,f,indent=2);f.flush();os.fsync(f.fileno())
 os.replace(temp,path);assert json.loads(path.read_text())==binding;print('BOUND_EXISTING_WATCHDOG',result['pid'],flush=True)
def inspect():
 return run(COMMON+'''with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);installed();complete,pending=preflight();protection=protections();kept=retained(False);verify_original()
 print('READONLY='+json.dumps(dict(utc=time.time(),complete=complete,pending=pending,protections=protection,retained=kept,free_bytes=shutil.disk_usage(root).free,deleted=0,launched=False)))
''','READONLY')
if __name__=='__main__':
 {'inspect':inspect,'source':freshsource,'install':install,'activate':activate,'cleanup':cleanup,'launch':launch,'white':lambda:whiteproof('white-readback')}[sys.argv[1]]()
