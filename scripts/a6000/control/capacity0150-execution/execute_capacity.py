"""PM955 staged, exact-list capacity execution. Each action is explicit, no retries."""
import sys,json,hashlib,subprocess,base64,time,shlex
from pathlib import Path
from capacity_v2_prepare import source,bootstrap,WHITE,W,S,PIN,NS
from direct_inspect import white
from deploy_direct import pack
ROOT=Path(__file__).resolve().parent;D=ROOT/'capacity-v2';E=ROOT/'capacity-execution';E.mkdir(exist_ok=True)
d=json.loads((D/'deployment.json').read_text());plan=json.loads((D/'plan.json').read_text());candidate=json.loads((D/'exact-cleanup-candidate.json').read_text());identity=d['identity'];base=d['base'];runtime=d['runtime'];batch=plan['output'];scene=batch+'/LayerPano3D/photorealistic/index_0005'
def sha(b):return hashlib.sha256(b).hexdigest()
def save(name,obj):
 p=E/name
 with p.open('x') as f:json.dump(obj,f,indent=2)
def run(code,label):
 result=source(code,label+'=');save(label+'.json',result);print(json.dumps(result,indent=2));return result
COMMON=f'''from pathlib import Path
import sys,json,hashlib,subprocess,fcntl,os,time,shutil
base=Path({base!r});root=Path({batch!r});scene=Path({scene!r});runtime=Path({runtime!r})
sys.path.insert(0,str(runtime/'scripts/a6000'))
import native_pilot as n,native_batch as b,capacity_continuation as cap,offload_storage as off,offload_boundary as boundary,compact_storage as c
plan=json.loads((base/'plan.json').read_text());identity={identity!r};assert b.digest(plan)==identity
h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
config=dict(plan['offload_remote'],plan_identity=identity,manifest_pins=[{PIN!r}])
row=next(r for r in plan['scenes'] if r['index']==5)
def installed():
 assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=runtime,text=True).strip()=={d['commit']!r}
 assert not subprocess.check_output(['git','diff','HEAD','--binary'],cwd=runtime)
 for rel,hash_ in plan['code_sha256'].items():assert h(runtime/rel)==hash_
 for rel,hash_ in plan['native_code_sha256'].items():assert h(n.REPO/rel)==hash_
def export():
 ex=off.verify_completed(scene,row,plan,identity,n.STAGES,{{}},config)
 assert len(ex)==1098
 for info in ex.values():
  try:off.require_local(info)
  except RuntimeError:pass
  else:raise RuntimeError('Unexpected local bytes')
 return ex
def protect():
 keep=[]
 for parent in [scene,*scene.parents]:
  if parent==Path('/'):break
  keep.extend(str(p) for p in parent.iterdir() if 'KEEP' in p.name.upper())
 keep.extend(str(p) for p in scene.rglob('*') if 'KEEP' in p.name.upper())
 assert not keep,keep
 fds=[]
 for p in Path('/proc').glob('[0-9]*/fd/*'):
  try:
   target=str(p.readlink())
   if target.startswith(str(scene)+'/'):
    flags=next(l.split()[1] for l in (p.parent.parent/'fdinfo'/p.name).read_text().splitlines() if l.startswith('flags:'))
    fds.append(dict(target=target,mode=int(flags,8)&3,pid=int(p.parent.parent.name),fd=p.name))
  except (OSError,StopIteration):pass
 assert all(x['mode']==0 for x in fds),fds
 return fds
'''
WHITE_CODE=f'''from pathlib import Path
import sys,json,hashlib
r=Path({W!r});sys.path.insert(0,str(r));import campaign_backup as c
owner=json.loads((r/'queue-owner.json').read_text());assert owner['pid']==3244935
argv=(Path('/proc')/str(owner['pid'])/'cmdline').read_bytes().replace(b'\\0',b' ').decode();assert 'campaign_backup.py worker' in argv
assert not (r/'queue-exit.json').exists()
catalog=c.query(r,dict(mode='catalog'));entries=c.query(r,dict(mode='freeze',scene=5))
from nas_stream import encode
assert hashlib.sha256(encode(entries)).hexdigest()=={PIN!r}
assert len(catalog['completed'])>=44 and 568 not in catalog['completed'] and catalog['failed']==[dict(index=568,reason='method_failed/no_retained_foreground')]
print('WHITE='+json.dumps(dict(owner=owner,argv=argv,catalog=catalog,manifest5_digest=hashlib.sha256(encode(entries)).hexdigest(),white_module_sha=hashlib.sha256((r/'campaign_backup.py').read_bytes()).hexdigest(),white_exit=None)))
'''
def whiteproof(name):
 out=white(pack(WHITE_CODE));data=json.loads(next(l[6:] for l in out.splitlines() if l.startswith('WHITE=')));save(name,data);return data

def stage():
 assert d['commit']=='f78639314f9c2c9b4aabb981dda35dadf01278cb' and identity=='bc66d1e12552927a922105d531577aff404abdd08ae4d718cd2f61fc5a1bad77'
 assert len(candidate['files'])==260 and sum(e['bytes'] for e in candidate['files'])==4563344334
 repo=ROOT/'offload-repo';bundle=E/'runtime.bundle'
 subprocess.run(['git','bundle','create',str(bundle),'HEAD','^287a7cbc5f6667e8a07f1aa2e0fb22c9e81abf1a'],cwd=repo,check=True)
 files={name:(D/name).read_text() for name in ['archive.json','plan.json','offload.json','offload-manifest.json','exact-cleanup-candidate.json','deployment.json']}
 oldconfig=json.loads((ROOT/'recovery0568-deployment-v1/backup-config.json').read_text());oldconfig.update(identity=identity,plan=d['plan_remote'])
 files['backup-config.json']=json.dumps(oldconfig,sort_keys=True,indent=2)
 adapter=repo/'scripts/a6000/backup_capacity_source.py'
 files['source-shim.py']=f'''import hashlib,sys\nfrom pathlib import Path\nif sys.argv[1:]!=['source']:raise SystemExit('source-only endpoint')\nruntime=Path({runtime!r})\nif hashlib.sha256((runtime/'scripts/a6000/backup_capacity_source.py').read_bytes()).hexdigest()!={sha(adapter.read_bytes())!r}:raise RuntimeError('Source adapter changed')\nsys.path.insert(0,str(runtime/'scripts/a6000'))\nfrom backup_capacity_source import serve\nserve({base+'/backup-config.json'!r})\n'''
 save('freeze.json',dict(plan_identity=identity,runtime=d['commit'],candidate_sha256=sha((D/'exact-cleanup-candidate.json').read_bytes()),package_sha256=sha((ROOT/'capacity-v2-handoff.zip').read_bytes()),files={k:sha(v.encode()) for k,v in files.items()},bundle_sha256=sha(bundle.read_bytes())))
 code=f'''from pathlib import Path
import fcntl,subprocess,json,hashlib,base64,os
root=Path({batch!r});base=Path({base!r});repo=Path('/workspace/LayerPano3D');archive={json.loads((D/'archive.json').read_text())!r}
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert json.loads((root/'state.json').read_text())==archive['state']
 assert not Path('/proc/88778').exists()
 assert not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
 assert not base.exists(),'Stage already exists; inspect, NEVER replay'
 base.mkdir(mode=0o700)
 bundle=base/'runtime.bundle';bundle.write_bytes(base64.b64decode({base64.b64encode(bundle.read_bytes()).decode()!r}))
 assert hashlib.sha256(bundle.read_bytes()).hexdigest()=={sha(bundle.read_bytes())!r}
 subprocess.run(['git','bundle','verify',str(bundle)],cwd=repo,check=True)
 subprocess.run(['git','fetch',str(bundle),'HEAD'],cwd=repo,check=True)
 subprocess.run(['git','worktree','add','--detach',str(base/'runtime'),{d['commit']!r}],cwd=repo,check=True)
 for name,text in {files!r}.items():
  p=base/name
  with p.open('x') as f:f.write(text);f.flush();os.fsync(f.fileno())
  p.chmod(0o444)
 source=Path({S!r});prior=source/'campaign_backup.py'
 for name,p in [('source-before.py',prior),('source-before-config.json',Path({batch+'/control/fault0568-v1/backup-config.json'!r}))]:
  out=base/name
  with out.open('xb') as f:f.write(p.read_bytes());f.flush();os.fsync(f.fileno())
  out.chmod(0o444)
 scene=Path({scene!r});assert not (scene/'.storage/offload.json').exists()
 storage=scene/'.storage';storage.mkdir(exist_ok=True)
 for name in ['offload-manifest.json','offload.json']:
  p=storage/name
  with p.open('xb') as f:f.write((base/name).read_bytes());f.flush();os.fsync(f.fileno())
  p.chmod(0o444)
 print('STAGED='+json.dumps(dict(hashes={{name:hashlib.sha256((base/name).read_bytes()).hexdigest() for name in {list(files)!r}}},sidecar_sha=hashlib.sha256((storage/'offload.json').read_bytes()).hexdigest(),source_old_sha=hashlib.sha256(prior.read_bytes()).hexdigest(),keys_sha=hashlib.sha256(Path('/root/.ssh/authorized_keys').read_bytes()).hexdigest(),generation_launched=False)))
'''
 result=run(code,'STAGED');assert result['hashes']==json.loads((E/'freeze.json').read_text())['files']
 # Independent installed code/sidecar readback, not just successful writes.
 run(COMMON+'''installed();archive=cap.read_archive(plan)
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);complete,pending=cap.preflight(root,plan,archive)
 record,entries=off.load_record(scene);fds=protect()
 assert len(complete)==44 and len(pending)==23
 print('INSTALLED='+json.dumps(dict(commit=plan['runtime_commit'],identity=identity,manifest_sha256=record['manifest_sha256'],files=len(entries),fds=fds,no_model=True,batch_lock=True)))
''','INSTALLED')

def attest():
 sys.path.insert(0,str(ROOT/'offload-repo/scripts/a6000'));import offload_boundary as boundary
 now=time.time();request=dict(protocol=boundary.PROTOCOL,nonce=plan['offload_remote']['nonce'],launch_id=plan['offload_remote']['launch_id'],plan_identity=identity,issued=now-1,expires=now+850,manifests=[PIN])
 code=bootstrap(('offload_remote','offload_boundary'))+f'''from pathlib import Path
server=dict(control_root={W!r},data_root='/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D',manifests={{{PIN!r}:dict(manifest='scenes/index_0005/manifest.json',acceptance='scenes/index_0005/acceptance.json')}})
import offload_boundary as boundary
print(json.dumps(boundary.attest(json.load(sys.stdin),server)))
'''
 snapshot=boundary.collect(WHITE+['/usr/bin/python3 -c '+shlex.quote(code)],request,timeout=600)
 name='attestation-'+str(int(now))+'.json';save(name,snapshot)
 code=COMMON+f'''snapshot={snapshot!r}
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);installed();cap.preflight(root,plan,cap.read_archive(plan))
 target=base/'snapshot.json'
 if target.exists():
  old=base/('snapshot-prior-'+str(time.time_ns())+'.json');os.rename(target,old)
 with target.open('x') as f:json.dump(snapshot,f,sort_keys=True);f.flush();os.fsync(f.fileno())
 target.chmod(0o444)
 assert json.loads(target.read_text())==snapshot
 ex=export();fds=protect()
 entries=off.load_record(scene)[1]
 for e in entries:off.checked(Path(e['source']),e['bytes'],e['sha256'])
 print('ATTESTED='+json.dumps(dict(utc=time.time(),expires=snapshot['request']['expires'],files=len(entries),bytes=sum(e['bytes'] for e in entries),export_count=len(ex),local_consumers_refused=len(ex),snapshot_sha=h(target),source_all_size_sha=True,fds=fds)))
'''
 run(code,'ATTESTED')

def activate():
 before=whiteproof('white-before.json');staged=json.loads((E/'STAGED.json').read_text())
 run(COMMON+f'''installed()
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);cap.preflight(root,plan,cap.read_archive(plan));export()
 target=Path({S+'/campaign_backup.py'!r});assert h(target)=={staged['source_old_sha']!r}
 assert h('/root/.ssh/authorized_keys')=={staged['keys_sha']!r}
 temp=target.with_name('capacity0150-publish.py')
 with temp.open('xb') as f:f.write((base/'source-shim.py').read_bytes());f.flush();os.fsync(f.fileno())
 temp.chmod(0o444);os.replace(temp,target)
 print('ACTIVATED='+json.dumps(dict(active_sha=h(target),expected_sha=h(base/'source-shim.py'),keys_sha=h('/root/.ssh/authorized_keys'))))
''','ACTIVATED')
 after=whiteproof('white-after-activation.json')
 for key in ('owner','argv','manifest5_digest','white_module_sha'):assert before[key]==after[key]
 assert after['catalog']['completed']==before['catalog']['completed']
 save('compatibility.json',dict(verified=True,before=before,after=after))

def cleanup():
 assert json.loads((E/'compatibility.json').read_text())['verified']
 # Explicit exact-list irreversible phase. No retries; ledger diagnoses interruption.
 staged=json.loads((E/'STAGED.json').read_text())
 run(COMMON+f'''candidate={candidate!r};installed()
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);archive=cap.read_archive(plan);cap.preflight(root,plan,archive);export()
 assert h(Path({S+'/campaign_backup.py'!r}))==h(base/'source-shim.py')
 assert h('/root/.ssh/authorized_keys')=={staged['keys_sha']!r}
 assert not (base/'deletion-ledger.jsonl').exists(),'Never replay deletion'
 assert len(candidate['files'])==260 and sum(e['bytes'] for e in candidate['files'])==4563344334
 fds=protect();fdpaths={{x['target'] for x in fds}}
 for e in candidate['files']:
  p=Path(e['source']);assert p.is_relative_to(scene) and 'payload' in p.parts and str(p) not in fdpaths
  assert not p.is_symlink();off.checked(p,e['bytes'],e['sha256'])
 for e in candidate['preserved_payload']:off.checked(Path(e['source']),e['bytes'],e['sha256'])
 before=shutil.disk_usage(root).free
 with (base/'deletion-ledger.jsonl').open('x') as ledger:
  for e in candidate['files']:
   # Recheck protections+bound attestation immediately at irreversible use.
   fds=protect();assert e['source'] not in {{x['target'] for x in fds}}
   boundary.validate(json.loads((base/'snapshot.json').read_text()),config,identity,[{PIN!r}])
   p=Path(e['source']);off.checked(p,e['bytes'],e['sha256'])
   ledger.write(json.dumps(dict(action='intent',entry=e,utc=time.time()))+'\\n');ledger.flush();os.fsync(ledger.fileno())
   p.unlink()
   ledger.write(json.dumps(dict(action='deleted',entry=e,utc=time.time()))+'\\n');ledger.flush();os.fsync(ledger.fileno())
 assert all(not Path(e['source']).exists() for e in candidate['files'])
 for e in candidate['preserved_payload']:off.checked(Path(e['source']),e['bytes'],e['sha256'])
 ex=export();cap.verify_retained(plan,archive)
 free=shutil.disk_usage(root).free;budget=b.admission(root,'gs',0,plan)
 result=dict(files_deleted=260,deleted_bytes=4563344334,free_before=before,free_after=free,actual_free_delta=free-before,gs_budget=budget,uri_exports_after=len(ex),controls_retained=len(off.load_record(scene)[0]['controls']),events_retained=len(candidate['preserved_payload']),ledger_sha=h(base/'deletion-ledger.jsonl'),utc=time.time())
 with (base/'cleanup-result.json').open('x') as f:json.dump(result,f,indent=2)
 print('CLEANED='+json.dumps(result))
''','CLEANED')

def main():
 {'stage':stage,'attest':attest,'activate':activate,'cleanup':cleanup}[sys.argv[1]]()
if __name__=='__main__':main()
