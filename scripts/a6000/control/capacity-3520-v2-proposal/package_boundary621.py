"""Verify and archive exact v2 proposal; never mark campaign complete."""
import hashlib,json,re,shutil,subprocess,zipfile
from pathlib import Path
R=Path(__file__).resolve().parent;O=R/'capacity-3520-v2';repo=R/'offload-repo'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(n):return json.loads((O/n).read_text())
p=load('plan.json');d=load('deployment.json');c=load('exact-cleanup-candidate.json');a=load('source-boundary.json');e=load('source-metadata-preflight.json');b=load('budget-selection.json');s=load('source-path-safety.json');w=load('white-boundary.json');rows=load('source-manifests.json')
assert hashlib.sha256(json.dumps(p,sort_keys=True).encode()).hexdigest()==d['identity']==c['plan_identity']
assert sha(O/'exact-cleanup-candidate.json')==d['candidate_sha256']
assert c['approved'] is False and not d['approved'] and d['final_NAS_snapshot'] is None and not d['installed_proof']
assert len(c['files'])==len({f['source'] for f in c['files']})==7074 and sum(f['bytes'] for f in c['files'])==124106941107
old=json.loads((R/'capacity-next-preparation/exact-cleanup-candidate.json').read_text());assert set(c['indices'])<=set(old['indices']) and len(c['indices'])==27
assert sum([len(a['state']['completed']),len(a['state']['pending']),len(a['state']['failed'])])==68
assert len(a['state']['completed'])==56 and len(a['state']['pending'])==11 and a['state']['index']==833 and a['exit']['exit']==75 and not a['models'] and not a['compute'] and a['batch_lock_available']
assert e['metadata_preflight_pass'] and len(e['pending_verified'])==5 and all(x['index']==833 for x in e['pending_verified'])
verified=[load('source-verified-'+k+'.json') for k in rows]
assert all(x['source_full_sizeSHA'] and not x['NAS_fresh'] and not x['sidecar_installed'] and x['pin']==rows[str(x['index'])]['pin'] for x in verified)
assert len(verified)==27 and sum(x['files'] for x in verified)==sum(len(v['entries']) for v in rows.values())
assert w['owner']['pid']==3244935 and len(w['catalog']['completed'])==56
assert len(set(w['state']['verified'])|set(w['state']['skipped_prior_verified']))==56
assert not s['KEEP'] and not s['dependencies'] and all(f['mode']==0 and f['source'] not in {e['source'] for e in c['files']} for f in s['fds'])
ordered=sorted((v['reclaimable_bytes'] for v in rows.values()),reverse=True)
assert b['free_snapshot_bytes']+sum(ordered)>=b['required_bytes']>b['free_snapshot_bytes']+sum(ordered[:-1])
for rel,h in p['code_sha256'].items():assert sha(repo/rel)==h
text=(R/'capacity-3520-tests166-fixed.log').read_text();ids=re.findall(r'^test_\w+ \(([^)]+)\) \.\.\. ok$',text,re.M);assert len(ids)==len(set(ids))==166 and text.rstrip().endswith('OK')
text2=(R/'capacity-3520-aggregate-tests.log').read_text();assert 'Ran 3 tests' in text2 and text2.rstrip().endswith('OK')
summary=dict(task='t_07c283e2',campaign_complete=False,status='EXACT v2 proposal / PM staged GO required; ALL cleanup/deploy/launch HOLD',runtime_commit=d['commit'],plan_identity=d['identity'],predecessor=p['resume_identity'],candidate_sha256=d['candidate_sha256'],indices=c['indices'],candidate_files=len(c['files']),candidate_bytes=c['reclaimable_bytes'],controls_retained=c['preserved_controls'],events_retained=c['preserved_payload'],full_source_hash_files=sum(x['files'] for x in verified),full_source_hash_bytes=sum(x['bytes'] for x in verified),source_readonly_retained_fds=len(s['fds']),counts=dict(completed=56,method_failed=1,pending=11,total=68,maximum_successes=67),boundary=dict(pid=106935,index=833,stage='gs',exit75=True,free_bytes=a['free_bytes'],no_model_writer=True,no_GPU_compute=True,original_lock=True,pending_stage2to6_SHA_verified=True,failed0568_unchanged=True),backup=dict(original_pid=3244935,catalog_completed=56,verified_new=len(w['state']['verified']),prior=w['state']['skipped_prior_verified'],fresh_allpin_NAS_snapshot=False),budget=b,tests=dict(existing=166,aggregate_subprocess=3,total=len(ids)+3),remote_mutations=0,final_installed_URI_compatibility=False,all38pin_final_attestation=False,aggregate_fix='Only collector aggregate response8MB; permanifest2MB and freshness<=900s unchanged',failed_collections=['foreground420s cancellation','tracked850s read-only collector timeout; no valid snapshot'],requirements=c['requirements'],uncertainty='Remaining-scene estimate is not guarantee. ALL38 NAS throughput inside freshness window remains unverified; fail closed if final collection fails. No fictional snapshot/source URI verification.',previous_local_plan='capacity-3520/plan.json rejected transport candidate; never deployed')
with (O/'handoff.json').open('x') as f:json.dump(summary,f,indent=2,sort_keys=True)
# Archive exact input evidence plus scripts; review hashes remain clearly old.
files={str(q.relative_to(O)):q for q in O.rglob('*') if q.is_file()}
for n in ('audit_boundary621.py','select_boundary621.py','safety_boundary621.py','freeze_boundary621_v2.py','hash_source621.py','config_boundary621.py','size_boundary621.py','package_boundary621.py','capacity-3520-audit.log','capacity-3520-tests166-fixed.log','capacity-3520-aggregate-tests.log','capacity-3520-v2-freeze.log','capacity-3520-v2-source-hashes.log'):
 files['evidence/'+n]=R/n
for k in rows:files['previous-NAS-preparation/verified-scene-'+k+'.json']=R/'capacity-next-preparation'/('verified-scene-'+k+'.json')
files['evidence/transport-size-audit.json']=R/'capacity-3520/transport-size-audit.json'
inv={n:dict(bytes=q.stat().st_size,sha256=sha(q)) for n,q in files.items()}
zpath=R/'capacity-3520-v2-handoff.zip'
with zipfile.ZipFile(zpath,'w',zipfile.ZIP_DEFLATED) as z:
 for n,q in files.items():z.write(q,n)
 z.writestr('INVENTORY.json',json.dumps(inv,indent=2,sort_keys=True))
with zipfile.ZipFile(zpath) as z:
 assert z.testzip() is None
 for n,v in inv.items():
  data=z.read(n);assert len(data)==v['bytes'] and hashlib.sha256(data).hexdigest()==v['sha256']
arch=repo/'scripts/a6000/control/capacity-3520-v2-proposal';arch.mkdir(exist_ok=True)
for n in ('audit_boundary621.py','select_boundary621.py','safety_boundary621.py','freeze_boundary621_v2.py','hash_source621.py','config_boundary621.py','size_boundary621.py','package_boundary621.py'):shutil.copy2(R/n,arch/n)
for n in ('handoff.json','deployment.json','budget-selection.json'):shutil.copy2(O/n,arch/n)
(arch/'INVENTORY.json').write_text(json.dumps(inv,indent=2,sort_keys=True))
print(json.dumps(dict(summary=summary,zip=str(zpath),zip_bytes=zpath.stat().st_size,zip_sha256=sha(zpath),inventory_files=len(inv),verification='PASS'),indent=2))
