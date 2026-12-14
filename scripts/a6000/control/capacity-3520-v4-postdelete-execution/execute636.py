"""Reviewed v4 postdelete operational continuation. NEVER deletes or renews proof."""
import base64,hashlib,json,os,shlex,subprocess,sys,time
from pathlib import Path
import execute628 as old
from capacity_v2_prepare import source,S,W,CODE,bootstrap,WHITE
R=Path(__file__).resolve().parent;D=R/'capacity-3520-v4-postdelete';E=R/'capacity-3520-v4-postdelete-execution'
d=json.loads((D/'deployment.json').read_text());plan=json.loads((D/'plan.json').read_text());archive=json.loads((D/'archive.json').read_text())
request=json.loads((D/'request.json').read_text());h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert d['commit']=='88ac4e2ce9f9fa87d97c525cc0ad659ff46af944'
assert d['identity']=='def1697c916e7deb3ed1d83e499c69bb0d91ac5d4407b9ef1f364b805b0ad1fd'
assert h(D/'plan.json')=='f128cef0a4dfa22e4c932a8bfebc828166c14b9b2dfa8d4be9458d7e54a04578'
for name,want in json.loads((D/'freeze.json').read_text()).items():assert h(D/name)==want
for rel,want in plan['code_sha256'].items():assert h(R/'offload-repo'/rel)==want
E.mkdir(exist_ok=True)
def save(name,obj):
 with (E/name).open('x') as f:json.dump(obj,f,indent=2,sort_keys=True);f.flush();os.fsync(f.fileno())
def run(code,label):
 x=source(code,label+'=');save(label+'.json',x);print(label,json.dumps(x),flush=True);return x
# Preserve reviewed original retained/protection/URI checks, but bind new named context.
COMMON=old.COMMON.replace('base=Path('+repr(old.d['base'])+')','base=Path('+repr(d['base'])+')')
COMMON=COMMON.replace('identity='+repr(old.d['identity']),'identity='+repr(d['identity']))
COMMON=COMMON.replace("base/'exact-cleanup-candidate.json'",'Path('+repr(plan['offload_remote']['parent_proof']['candidate'])+')')
COMMON=COMMON.replace(repr(old.d['commit']),repr(d['commit']))
COMMON=COMMON.replace('request='+repr(old.request) if hasattr(old,'request') else 'request='+repr(json.loads((old.E/'request.json').read_text())),'request='+repr(request))
COMMON+='''import capacity_3520_derived as derived
def reconciled():
 parent=derived.load(plan['offload_remote']['parent_proof']);assert parent['request']['expires']==1797254468.2901142
 assert not Path(plan['offload_remote']['parent_proof']['ledger']).with_name('cleanup-result.json').exists()
 assert not (base/'cleanup-result.json').exists();return dict(ledger_sha=derived.LEDGER_SHA,files=7074,bytes=124106941107,cleanup='ALREADY_EXECUTED')
'''
def stage():
 assert not (E/'STAGED.json').exists(),'Never replay stage'
 bundle=E/'runtime.bundle';subprocess.run(['git','bundle','create',str(bundle),'HEAD','^70654f9994c06d0cece3c25222ecf1784aae58d5'],cwd=R/'offload-repo',check=True)
 names=list(json.loads((D/'freeze.json').read_text()))+['freeze.json'];files={n:(D/n).read_text() for n in names}
 code=f'''from pathlib import Path
import fcntl,subprocess,json,hashlib,base64,os,time
root=Path({plan['output']!r});base=Path({d['base']!r});repo=Path('/workspace/LayerPano3D');archive={archive!r}
h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert json.loads((root/'state.json').read_text())==archive['state']
 assert json.loads((root/archive['predecessor_exit']).read_text())==archive['exit']
 assert archive['state']['pid']==106935 and archive['exit']['exit']==75 and not Path('/proc/106935').exists()
 assert not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
 assert not base.exists(),'Already staged; reconcile NEVER replay'
 assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()=='9abcf26e98933a38b18367d164e764ea798474db'
 assert not subprocess.check_output(['git','diff','HEAD','--binary'],cwd=repo)
 assert h({S+'/campaign_backup.py'!r})=={old.stage['hashes']['source-shim.py']!r}
 assert h('/root/.ssh/authorized_keys')=={old.stage['keys_sha']!r}
 base.mkdir(mode=0o700)
 bundle=base/'runtime.bundle';bundle.write_bytes(base64.b64decode({base64.b64encode(bundle.read_bytes()).decode()!r}));assert h(bundle)=={h(bundle)!r}
 subprocess.run(['git','bundle','verify',str(bundle)],cwd=repo,check=True)
 subprocess.run(['git','fetch',str(bundle),'HEAD'],cwd=repo,check=True)
 subprocess.run(['git','worktree','add','--detach',str(base/'runtime'),{d['commit']!r}],cwd=repo,check=True)
 for name,text in {files!r}.items():
  with (base/name).open('x') as f:f.write(text);f.flush();os.fsync(f.fileno())
  (base/name).chmod(0o444)
 for rel,want in {plan['code_sha256']!r}.items():assert h(base/'runtime'/rel)==want
 for rel,want in {plan['native_code_sha256']!r}.items():assert h(repo/rel)==want
 assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=base/'runtime',text=True).strip()=={d['commit']!r}
 assert not subprocess.check_output(['git','diff','HEAD','--binary'],cwd=base/'runtime')
 for name,want in {json.loads((D/'freeze.json').read_text())!r}.items():assert h(base/name)==want
 print('STAGED='+json.dumps(dict(utc=time.time(),commit={d['commit']!r},identity={d['identity']!r},hashes={{n:h(base/n) for n in {names!r}}},source_sha=h({S+'/campaign_backup.py'!r}),keys_sha=h('/root/.ssh/authorized_keys'),deleted=0,launched=False)))
'''
 return run(code,'STAGED')
def freshsource():
 # New reviewed runtime checks historical state using its unchanged valid parent
 # proof; the new derived envelope is intentionally unusable until late NAS stat.
 return run(COMMON+f'''with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);installed();ledger=reconciled();started=time.monotonic()
 newplan=plan;newidentity=identity;newconfig=config;newbase=base;base=Path({old.d['base']!r})
 plan=json.loads(Path({old.d['plan_remote']!r}).read_text());identity={old.d['identity']!r};config=dict(plan['offload_remote'],plan_identity=identity,manifest_pins=list(plan['offload_manifests'].values()))
 request={json.loads((old.E/'request.json').read_text())!r}
 snapshot_check();preflight();protection=protections();kept=retained(True);ex=exports();verify_original()
 for row in plan['scenes']:assert n.sha(row['source'])==row['identity']['source_sha256']
 prefix=[];row=rows['833']
 for i,name in enumerate(n.STAGES):
  path=Path(row['scene'])/('stage_%d_%s'%(i+2,name))
  if not path.exists():break
  receipt=json.loads((path/'receipt.json').read_text());assert receipt['exit']==0 and receipt['identity']==plan['resume_identity']
  for info in c.logical(path).values():c.stable(c.safe(path.parent,info['canonical']),info['sha256'])
  prefix.append(name)
 assert len(prefix)==5;preflight();deadline()
 print('SOURCE='+json.dumps(dict(utc=time.time(),elapsed=time.monotonic()-started,retained=kept,exports=ex,protections=protection,ledger=ledger,prefix0833=prefix,all_inputs_sha=True,failed0568_verified=True,free_bytes=shutil.disk_usage(root).free,deleted=0,launched=False)))
''','SOURCE')
def stability():
 assert not (E/'stability-owner.json').exists(),'Never replay stability'
 payload=json.loads((D/'derived-envelope-NEEDS-FRESH-STAT.json').read_text());assert payload['request']==request
 source_end=json.loads((E/'SOURCE.json').read_text())['utc'];assert time.time()>source_end
 sys.path.insert(0,str(CODE));import offload_boundary as boundary
 boundary.context(request)
 server=dict(control_root=W,data_root='/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D',manifests={pin:dict(manifest='scenes/index_%04d/manifest.json'%int(k),acceptance='scenes/index_%04d/acceptance.json'%int(k)) for k,pin in plan['offload_manifests'].items()})
 code=bootstrap(('offload_remote','offload_boundary','capacity_3520_window'))+f'''import os,time
import capacity_3520_window as campaign
print(json.dumps(dict(event='start',pid=os.getpid(),utc=time.time())),file=sys.stderr,flush=True)
payload=json.load(sys.stdin);result=campaign.stability(payload,{server!r})
print(json.dumps(dict(event='finish',pid=os.getpid(),utc=time.time())),file=sys.stderr,flush=True)
print(json.dumps(result),flush=True)
'''
 with (E/'stability-stdout.json').open('xb') as out,(E/'stability-timing.jsonl').open('xb') as err:
  child=subprocess.Popen(WHITE+['/usr/bin/python3 -c '+shlex.quote(code)],stdin=subprocess.PIPE,stdout=out,stderr=err)
  save('stability-owner.json',dict(controller_pid=os.getpid(),ssh_pid=child.pid,started=time.time(),expires=request['expires'],request=request))
  print('STABILITY_STARTED',child.pid,flush=True)
  child.communicate(json.dumps(payload).encode(),timeout=request['expires']-time.time())
 assert child.returncode==0 and (E/'stability-stdout.json').stat().st_size<=boundary.SNAPSHOT_LIMIT
 snap=json.loads((E/'stability-stdout.json').read_text());assert snap['request']==request
 assert snap['stability']['started']>=source_end and snap['finished']==payload['finished'] and snap['stat_identities']==payload['stat_identities']
 for key in set(payload)-{'stability'}:assert snap[key]==payload[key],key
 save('snapshot-final-stability.json',snap);save('stability-result.json',dict(status='ACTUAL_ALL38_STAT_OBTAINED_NEEDS_SOURCE_VALIDATION',source_finished=source_end,stability=snap['stability'],utc=time.time(),expires=request['expires']))
 print('ALL38_ACTUAL_STAT_COMPLETE_NO_LAUNCH',flush=True)
def install():
 final=json.loads((E/'snapshot-final-stability.json').read_text());source_end=json.loads((E/'SOURCE.json').read_text())['utc']
 return run(COMMON+f'''snapshot={final!r}
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);installed();ledger=reconciled();protections()
 assert snapshot['request']==request;boundary.validate(snapshot,config,identity,pins)
 assert snapshot['stability']['started']>={source_end!r}
 target=base/'snapshot.json';assert not target.exists()
 with target.open('x') as f:json.dump(snapshot,f,sort_keys=True);f.flush();os.fsync(f.fileno())
 target.chmod(0o444);assert json.loads(target.read_text())==snapshot
 snapshot_check();preflight();ex=exports();kept=retained(True);verify_original()
 print('INSTALLED='+json.dumps(dict(utc=time.time(),snapshot_sha=h(target),stability=snapshot['stability'],source_finished={source_end!r},ledger=ledger,exports=ex,retained=kept,deleted=0,launched=False)))
''','INSTALLED')
def whiteproof(label):
 old.E=E
 return old.whiteproof(label)
def activate():
 before=whiteproof('white-before-activation')
 result=run(COMMON+f'''with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);installed();preflight();snapshot_check();exports();protections();retained(True);verify_original();reconciled()
 target=Path({S+'/campaign_backup.py'!r});assert h(target)=={old.stage['hashes']['source-shim.py']!r}
 temp=target.with_name('capacity-3520-v4-postdelete-publish.py');deadline()
 with temp.open('xb') as f:f.write((base/'source-shim.py').read_bytes());f.flush();os.fsync(f.fileno())
 temp.chmod(0o444);deadline();os.replace(temp,target);assert h(target)==h(base/'source-shim.py')
 print('ACTIVATED='+json.dumps(dict(utc=time.time(),active_sha=h(target),expected_sha=h(base/'source-shim.py'),keys_sha=h('/root/.ssh/authorized_keys'))))
''','ACTIVATED')
 after=whiteproof('white-after-activation')
 for key in ('owner','argv','manifest5_digest','worker_sha'):assert before[key]==after[key]
 assert after['catalog']['completed']==before['catalog']['completed'];save('compatibility.json',dict(verified=True,before=before,after=after));return result
def launch():
 assert json.loads((E/'compatibility.json').read_text())['verified']
 argv=d['argv'];prefix=' '.join(argv)+' '
 result=run(COMMON+f'''with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);installed();preflight();snapshot_check();exports();protections();retained(True);verify_original();ledger=reconciled()
 assert json.loads((base/'continuation.json').read_text())['cleanup_allowed'] is False
 assert h({S+'/campaign_backup.py'!r})==h(base/'source-shim.py')
 assert not any((base/n).exists() for n in ['launch.json','launch-intent.json','cleanup-result.json']) and not Path({d['exit_path']!r}).exists()
 assert not (root/'control'/('boundary-launch-'+config['launch_id']+'.json')).exists()
 for row in plan['scenes']:assert n.sha(row['source'])==row['identity']['source_sha256']
 budget=b.admission(root,'gs',0,plan);assert budget['reserve_bytes']==10000000000
 assert not (root/'control/pause-request.json').exists();argv={argv!r};shell='source /workspace/layerpano3d-a6000/env.sh; exec '+__import__('shlex').join(argv);deadline()
 with (base/'launch-intent.json').open('x') as f:json.dump(dict(identity=identity,utc=b.utc(),budget=budget,ledger=ledger,argv=argv),f);f.flush();os.fsync(f.fileno())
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
 return result
if __name__=='__main__':
 {'stage':stage,'source':freshsource,'stability':stability,'install':install,'activate':activate,'launch':launch}[sys.argv[1]]()
