"""Freeze review artifacts; local-only. Campaign intentionally remains unfinished."""
import hashlib,json,re,subprocess,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'capacity-bc66';REPO=ROOT/'offload-repo'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(name):return json.loads((OUT/name).read_text())
def save(name,data):
 p=OUT/name
 with p.open('x') as f:json.dump(data,f,indent=2,sort_keys=True)
p=load('plan.json');d=load('deployment.json');e=load('source-preflight.json');a=load('final/source-boundary.json');w=load('final/white-boundary.json');catalog=load('final/white-credential-catalog.json');c=load('exact-cleanup-candidate.json');snap=load('plan-bound-nas-snapshot.json')
assert a['state']==load('archive.json')['state'] and a['exit']['exit']==75 and not a['models'] and not a['compute'] and a['batch_lock_available']
assert w['owner']['pid']==3244935 and w['argv'] and w['exit'] is None
assert len(catalog['catalog']['completed'])==45 and 627 in catalog['catalog']['completed'] and 568 not in catalog['catalog']['completed']
assert len(a['state']['completed'])==45 and len(a['state']['pending'])==22 and len(a['state']['failed'])==1
universe={row['index'] for row in p['scenes']};assert len(universe)==68 and set(a['state']['completed'])|{568}|set(a['state']['pending'])==universe
assert len({f['source'] for f in c['files']})==len(c['files'])
indices=set(c['indices']);assert indices=={14,30,37,88,100,106,114,160,168,177}
for f in c['files']:assert '/index_%04d/'%next(i for i in indices if '/index_%04d/'%i in f['source']) in f['source'] and 'payload' in Path(f['source']).parts
for rel,h in p['code_sha256'].items():assert sha(REPO/rel)==h
text=(ROOT/'capacity-bc66-tests166.log').read_text();assert text.rstrip().endswith('OK')
ids=re.findall(r'^test_\w+ \(([^)]+)\) \.\.\. ok$',text,re.M);assert len(ids)==166 and len(set(ids))==166
count=sum(len(x['controls']) for x in c['scenes'].values());events=sum(len(x['preserve_payload']) for x in c['scenes'].values())
assert sum(f['bytes'] for f in c['files'])==c['reclaimable_bytes']
assert sum(x['source_files'] for x in c['scenes'].values())==len(c['files'])+count+events
archive=load('archive.json');older=json.loads((ROOT/'capacity-v2/archive.json').read_text());transitions=[]
for rel,oldsha in older['retained_controls'].items():
 newsha=archive['retained_controls'].get(rel)
 if newsha is not None and newsha!=oldsha:transitions.append(dict(path=rel,old_sha256=oldsha,new_sha256=newsha))
assert all(t['path'].endswith('index_0627/storage-index.json') for t in transitions)
required=p['reserve_bytes']+p['growth_bytes']['gs'];projected=a['free_bytes']+c['reclaimable_bytes'];margin=projected-required
previous=json.loads((ROOT/'capacity-execution/DELETED.json').read_text()) if (ROOT/'capacity-execution/DELETED.json').exists() else None
prior_handoff=json.loads((ROOT/'capacity-execution-handoff.json').read_text());observed=prior_handoff['deletion']['free_after']-a['free_bytes']
heuristic=margin//max(v['reclaimable_bytes'] for v in c['scenes'].values())
summary=dict(task='t_07c283e2',campaign_complete=False,milestone='bc66 capacity boundary audit and exact ten-scene payload successor proposal; no remote writes/deployment/deletion/launch',status='PM exactversion/list review required, ALL actions HOLD',runtime_commit=d['commit'],publication_branch='capacity-bc66-t_07c283e2',plan_identity=d['identity'],predecessor=p['resume_identity'],counts=dict(total=68,completed=45,method_failed=1,pending=22,maximum_successes=67,nas_accepted_controls=len(w['state']['verified'])+len(w['state']['skipped_prior_verified'])),completed=a['state']['completed'],failed=a['state']['failed'],pending=a['state']['pending'],boundary=dict(utc=a['utc'],index=647,stage='gs',pid=102947,exit75=a['exit'],free_bytes=a['free_bytes'],required_gs_bytes=required,shortfall_bytes=max(0,required-a['free_bytes']),no_model_writer=True,no_gpu_compute=True,batch_lock_acquired=True,stage2_through6_preserved=True,no_gs_partial=True,failed0568_tree_unchanged=True,native_head=a['repo_head'],native_tracked_diff=a['repo_diff']),white=dict(pid=3244935,status=w['state']['status'],exit=None,worker_sha256=w['worker_sha256'],real_original_credential_catalog=catalog['catalog'],mixed0627_completed_real_verified=True,worker_key_trust_expiry_queue_unchanged=True),candidate=dict(indices=c['indices'],manifest_pins=c['manifest_pins'],files=len(c['files']),reclaimable_bytes=c['reclaimable_bytes'],sha256=sha(OUT/'exact-cleanup-candidate.json'),full_source_and_nas_candidate_files=sum(v['source_files'] for v in c['scenes'].values()),full_source_and_nas_candidate_bytes=sum(v['source_bytes'] for v in c['scenes'].values()),controls_retained=count,payload_events_retained=events,external_dependencies=[],write_fds=[],keep=[],all_new_sidecars_uninstalled=True),plan_bound_full_nas=dict(manifests=len(snap['responses']),files=sum(len(v['entries']) for v in snap['responses'].values()),bytes=sum(f['bytes'] for v in snap['responses'].values() for f in v['entries']),issued=snap['request']['issued'],finished=snap['finished'],expires=snap['request']['expires'],semantics=snap['semantics'],review_only=True,refresh_required_before_actual_cleanup_launch=True),resolver=dict(proposed_same_production_function=True,installed0005_sidecar_read=True,new_runtime_and_ten_sidecars_installed=False,logical_uri_count=sum(v['logical_uri_count'] for v in e['proofs'].values()),per_scene=e['proofs'],local_byte_consumers_all_refused=True,pending_stage_payloads_rehashed=e['pending_verified']),runway=dict(projected_free_after_candidate=projected,projected_gs_margin=margin,observed_previous_boundary_interval_net_growth=observed,heuristic_previous_sized_increments_within_margin=heuristic,no_all22_guarantee=True,policy='stage admission remains decimal10GB reserve+measured copy+unchanged conservative growth; actual retained/growth varies, no hard during-stage guarantee'),derived_storage_transitions=transitions,verification=dict(tests=166,unique=True,result='PASS',test_seconds=float(re.search(r'Ran \d+ tests in ([\d.]+)s',text).group(1)),diff_check='PASS',read_only_actual_source_preflight=True,no_source_state_exit_pause_changes=True,failed_tree_original_diagnostic_and_history_rechecked=True),limitations=['No newly installed runtime/sidecar/source-shim proof: preparation only. Must read exact installed code/plan/sidecar/resolver after separately approved staging.','Review snapshot cannot authorize deletion/launch, even if not yet expired. Fresh plan-bound all11 full-NAS attestation required at execution.','Catalog is accounting/receipt lineage, not full failed-tree or payload integrity; those are checked at preflight/launch.','No automatic cleanup or fault exception; source/NAS cleanup/deployment/restart remain HOLD.','One early in-memory proposal rejected legitimate advancing0627 storage-index; rejected local package/evidence preserved, no remote mutation. Fixed with current pinned pointer/migration and real-migration regression.','First all10 NAS hash command hit local420s tool timeout; exact reader independently absent before per-scene retry. Per-scene results persisted; all10 completed.'],next='ONE PM exactversion/list review; if GO, immutable new staging/readback + original-white credential compatibility + fresh all11 attestation + exact sourcehash/FD/KEEP/dependency checks, then only2612 exact payload unlink with durable ledger, retained/NASURI/free/admission proof, one0647GS successor. Never reuse consumed bc66 launch or faultlaunch. Watcher/white stay original; no other cleanup implicit.')
save('handoff.json',summary)
(ROOT/'capacity-bc66-handoff.json').write_text(json.dumps(summary,indent=2,sort_keys=True))
save('file-inventory.json',{str(f.relative_to(OUT)):dict(bytes=f.stat().st_size,sha256=sha(f)) for f in sorted(OUT.rglob('*')) if f.is_file()})
archivezip=ROOT/'capacity-bc66-handoff.zip'
with zipfile.ZipFile(archivezip,'w',zipfile.ZIP_DEFLATED) as z:
 for f in sorted(OUT.rglob('*')):
  if f.is_file():z.write(f,'capacity-bc66/'+str(f.relative_to(OUT)))
 for name in ('audit_capacity_bc66.py','collect_capacity_bc66.py','prepare_capacity_bc66.py','archive_rejected_capacity_bc66.py','run_serial_capacity_tests.py','package_capacity_bc66.py','capacity-bc66-audit.log','capacity-bc66-collect.log','capacity-bc66-collect2.log','capacity-bc66-collect3.log','capacity-bc66-preparation.log','capacity-bc66-preparation-fixed.log','capacity-bc66-tests166.log','capacity-bc66-final-audit.log'):
  z.write(ROOT/name,'evidence/'+name)
 for name in ('capacity_continuation.py','serial_capacity.py','test_serial_capacity.py','CAPACITY_SERIAL.md'):
  z.write(REPO/'scripts/a6000'/name,'code/'+name)
with zipfile.ZipFile(archivezip) as z:assert z.testzip() is None
print(json.dumps(dict(runtime=d['commit'],identity=d['identity'],counts=summary['counts'],candidate=summary['candidate'],runway=summary['runway'],resolver_uri_count=summary['resolver']['logical_uri_count'],tests=summary['verification'],zip=str(archivezip),zip_bytes=archivezip.stat().st_size,zip_sha256=sha(archivezip),zip_integrity='PASS'),indent=2))
