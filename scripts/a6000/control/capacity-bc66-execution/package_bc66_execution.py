"""Publish executed metadata-only controls, verify evidence, package handoff.
No remote generation/storage actions. Publication is to isolated user-fork branch.
"""
import csv, datetime as dt, hashlib, io, json, re, shutil, subprocess, zipfile
from pathlib import Path
R=Path(__file__).resolve().parent;E=R/'capacity-bc66-execution';repo=R/'offload-repo'
sha=lambda b:hashlib.sha256(b).hexdigest()
load=lambda p:json.loads(p.read_text())
d=load(R/'capacity-bc66/deployment.json');p=load(R/'capacity-bc66/plan.json');candidate=load(R/'capacity-bc66/exact-cleanup-candidate.json')
readback=load(E/'remote-controls.json');files=readback['files']
for name,item in files.items():assert sha(item['text'].encode())==item['sha256'] and len(item['text'].encode())==item['bytes'],name
for name in ('plan.json','archive.json','exact-cleanup-candidate.json','backup-config.json','source-shim.py'):
 assert files[name]['sha256']==sha((R/'capacity-bc66'/name).read_bytes()),name
snap=json.loads(files['snapshot.json']['text']);request=snap['request']
assert request['plan_identity']==d['identity'] and request['nonce']==p['offload_remote']['nonce'] and request['launch_id']==p['offload_remote']['launch_id']
assert 0<request['expires']-request['issued']<=900
ledger=[json.loads(line) for line in files['deletion-ledger.jsonl']['text'].splitlines()]
assert len(ledger)==5224
assert [x['entry'] for x in ledger if x['action']=='intent']==candidate['files']
assert [x['entry'] for x in ledger if x['action']=='deleted']==candidate['files']
assert all(request['issued']<=x['utc']<=request['expires'] for x in ledger)
launch=json.loads(files['launch.json']['text']);launch_epoch=dt.datetime.fromisoformat(launch['utc']).timestamp()
assert request['issued']<=launch_epoch<=request['expires']
assert launch==load(E/'launch.json') and launch['identity']==d['identity'] and launch['pid']==106935
clean=json.loads(files['cleanup-result.json']['text']);assert clean['ledger_sha']==files['deletion-ledger.jsonl']['sha256']
assert clean['deleted_bytes']==sum(x['bytes'] for x in candidate['files'])==43772800835
assert clean['actual_free_delta']==clean['free_after']-clean['free_before']
assert clean['controls_retained']==1032 and clean['events_retained']==40 and sum(clean['uri_exports'].values())==7355
assert clean['gs_budget']['free_bytes']>=clean['gs_budget']['copy_bytes']+clean['gs_budget']['growth_bytes']+clean['gs_budget']['reserve_bytes']
compat=load(E/'compatibility.json');assert compat['verified']
for key in ('owner','argv','manifest5_digest','worker_sha'):assert compat['before'][key]==compat['after'][key]
observations=sorted([load(path) for path in E.glob('OBSERVED-*.json')],key=lambda o:o['utc']);o=observations[-1];s=o['state']
assert s['identity']==d['identity'] and o['driver']['pid']==106935 and o['exit'] is None
assert o['deletion_readback']['absent'] and o['deletion_readback']['ledger_sha']==files['deletion-ledger.jsonl']['sha256']
assert len(set(s['completed']+s['pending']+[x['index'] for x in s['failed']]))==68
assert len(s['completed'])+len(s['pending'])+len(s['failed'])==68 and [x['index'] for x in s['failed']]==[568]
w=load(sorted(E.glob('white-after-launch-*.json'))[-1]);assert w['catalog']['identity']==d['identity'] and 627 in w['catalog']['completed'] and 568 not in w['catalog']['completed']
credentials=load(E/'original-credential-bindings.json');trust=load(E/'original-source-trust.json')
assert credentials['pid']==3244935 and credentials['scope_original'] and credentials['original_public_key_matches'] and trust['exact_original_line']
assert trust['authorized_sha']==load(E/'staged.json')['keys_sha']
native=load(sorted(E.glob('native0647-*.json'))[-1]);csvrows=list(csv.DictReader(io.StringIO(native['files']['gpu.csv']['text']),skipinitialspace=True))
maxgpu=max(int(x['utilization.gpu [%]'].split()[0]) for x in csvrows)
assert maxgpu>=95 and 'Training progress:' in native['files']['stdout.log']['text']
log_sizes=[x['active'][0]['log_bytes'] for x in observations if x['active'] and x['active'][0]['scene']=='index_0647']
assert len(log_sizes)>=2 and log_sizes[-1]>log_sizes[0]
test=(R/'capacity-bc66-execution-tests.log').read_text();match=re.search(r'Ran 166 tests in ([0-9.]+)s',test);assert match and test.rstrip().endswith('OK')
control=repo/'scripts/a6000/control/capacity-bc66-execution';control.mkdir(exist_ok=True)
names=['execute_bc66.py','archive_bc66_execution.py','collect_bc66_native.py','package_bc66_execution.py']
for name in names:shutil.copy2(R/name,control/name)
assert subprocess.check_output(['git','branch','--show-current'],cwd=repo,text=True).strip()=='capacity-bc66-t_07c283e2'
subprocess.run(['git','add','scripts/a6000/CAPACITY_BC66_EXECUTED.md','scripts/a6000/control/capacity-bc66-execution'],cwd=repo,check=True)
subprocess.run(['git','diff','--cached','--check'],cwd=repo,check=True)
subprocess.run(['git','-c','user.name=Hermes Developer','-c','user.email=developer@hermes.local','commit','-m','Archive exact ten-scene offload and sole bc66 capacity successor execution'],cwd=repo,check=True)
subprocess.run(['git','push','origin','HEAD:refs/heads/capacity-bc66-t_07c283e2'],cwd=repo,check=True)
head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip();remote=subprocess.check_output(['git','ls-remote','origin','refs/heads/capacity-bc66-t_07c283e2'],cwd=repo,text=True).split()[0];assert head==remote
subprocess.run(['git','diff','--check'],cwd=repo,check=True)
summary=dict(task='t_07c283e2',campaign_complete=False,milestone='Reviewed bc66 exact ten-scene source payload cleanup and unique0647GS continuation executed, independently read back and under same-owner natural-event supervision',publication_branch='capacity-bc66-t_07c283e2',publication_commit=head,github_exact_readback=True,runtime_commit=d['commit'],native_commit=readback['native_head'],plan_identity=d['identity'],predecessor=p['resume_identity'],snapshot_utc=o['utc'],generation_pid=106935,status=s['status'],index=s['index'],stage=s['stage'],exit=o['exit'],completed=s['completed'],failed=s['failed'],pending=s['pending'],counts=dict(completed=len(s['completed']),method_failed=len(s['failed']),pending=len(s['pending']),total=68,maximum_successes=67),free_bytes=o['free_bytes'],gpu_snapshot=o['gpu'],native_gpu_max_percent=maxgpu,native_gpu_samples=len(csvrows),native_training_stdout_bytes=native['files']['stdout.log']['bytes'],growing_log_bytes=log_sizes,actual_models=o['models'],deletion=clean,independent_deletion_readback=o['deletion_readback'],candidate_sha256=d['candidate_sha256'],approved_indices=candidate['indices'],fresh_nas=dict(manifests=len(snap['responses']),files=sum(len(x['entries']) for x in snap['responses'].values()),bytes=sum(e['bytes'] for x in snap['responses'].values() for e in x['entries']),issued=request['issued'],expires=request['expires'],all_unlinks_and_launch_within_window=True,consumed_one_shot=True,verification_semantics='controller-preverified boundary snapshot; not ongoing live NAS access'),original_nas_worker=dict(pid=3244935,exit=w['exit'],catalog_identity=w['catalog']['identity'],mixed0627_actual_completed_catalog_verified=True,mixed0647_actual_completed_catalog_verified=647 in w['catalog']['completed'],key_public_scope_endpoint_expiry_original=True,authorized_keys_sha_unchanged=True),tests=dict(unique=166,seconds=float(match[1]),result='PASS',diff_check='PASS'),watchdog=dict(job='d7bb140d46e5',enabled=True,interval='5m',deliver='bot-chat:project-manager',existing_script='layerpano_batch68_t07c283e2_watchdog.py',binding='recovery0568-monitor.json',actual_entrypoint_exit=0,gateway='active',name_updated_and_list_readback=True,no_duplicate=True),remote_control_files=len(files),ledger_records=len(ledger),all_further_cleanup='HOLD',nas_deleted=False,limitations=['0647 still running at recorded snapshot; mixed0647 completed credential catalog must be verified after natural completion.','No all22 capacity guarantee; unchanged conservative stage admission and decimal10GB reserve remain, not a during-stage hard quota.','A raw-SHA git bundle attempt failed locally before any remote mutation; pinned named HEAD bundle succeeded and installed exact reviewed runtime.','First observer arrived before startup ownership transition; mismatch inspected read-only, no replay or fabricated fault; subsequent exact new state/PID/child passed.','No new cleanup/fault exception, backup worker, key, expiry or native quality change.'],wake='SAME Developer on first actual0647 completion for mixed completed catalog, or106935 natural space75/fault/exhaustion/lostowner, or original3244935 terminal/stall. Never replay/delete/relaunch from this evidence.')
path=R/'capacity-bc66-execution-handoff.json'
with path.open('x') as f:json.dump(summary,f,indent=2,sort_keys=True)
allfiles=[q for q in E.iterdir() if q.is_file() and q.suffix!='.bundle']+[path]+[R/name for name in names]+list(R.glob('capacity-bc66-execution-*.log'))+[repo/'scripts/a6000/CAPACITY_BC66_EXECUTED.md']
assert len(set(allfiles))==len(allfiles)
inventory={str(q.relative_to(R)):dict(bytes=q.stat().st_size,sha256=sha(q.read_bytes())) for q in allfiles}
zip_path=R/'capacity-bc66-execution-handoff.zip'
with zipfile.ZipFile(zip_path,'x',zipfile.ZIP_DEFLATED) as z:
 for q in allfiles:z.write(q,str(q.relative_to(R)))
 z.writestr('file-inventory.json',json.dumps(inventory,indent=2,sort_keys=True))
with zipfile.ZipFile(zip_path) as z:
 assert z.testzip() is None
 for name,item in inventory.items():
  data=z.read(name);assert len(data)==item['bytes'] and sha(data)==item['sha256'],name
pub=dict(publication_commit=head,remote_exact=remote,handoff=str(path),zip=str(zip_path),zip_bytes=zip_path.stat().st_size,zip_sha256=sha(zip_path.read_bytes()),inventory_files=len(inventory),integrity='PASS',snapshot_utc=o['utc'])
with (R/'capacity-bc66-execution-publication.json').open('x') as f:json.dump(pub,f,indent=2)
print(json.dumps(pub,indent=2))
