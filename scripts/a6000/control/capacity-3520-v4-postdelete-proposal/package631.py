"""Verify and publish review artifacts. No compute/NAS writes or execution."""
import hashlib,json,re,shutil,subprocess,zipfile
from pathlib import Path
R=Path(__file__).resolve().parent;D=R/'capacity-3520-v4-postdelete';REPO=R/'offload-repo'
P=REPO/'scripts/a6000/control/capacity-3520-v4-postdelete-proposal'
h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
for name,want in json.loads((D/'freeze.json').read_text()).items():assert h(D/name)==want,name
p=json.loads((D/'plan.json').read_text());dep=json.loads((D/'deployment.json').read_text());req=json.loads((D/'request.json').read_text())
assert hashlib.sha256(json.dumps(p,sort_keys=True).encode()).hexdigest()==dep['identity']
assert p['runtime_commit']==dep['commit']=='88ac4e2ce9f9fa87d97c525cc0ad659ff46af944'
for rel,want in p['code_sha256'].items():assert h(REPO/rel)==want,rel
old=json.loads((R/'capacity-3520-v3-7200/plan.json').read_text())
for key in ('scenes','offload_manifests','native_code_sha256','reserve_bytes','growth_bytes','resume_identity','historical_fault'):
    assert p[key]==old[key],key
assert req['issued']==1797247268.2901142 and req['expires']==1797254468.2901142
assert json.loads((D/'backup-config.json').read_text())['identity']==dep['identity']
log=(R/'run631-unique-regressions.log').read_text();assert re.search(r'Ran 192 tests in 36.892s',log) and log.rstrip().endswith('OK')
assert len(set(re.findall(r'^test_\w+ \(([^)]+)\) \.\.\. ok$',log,re.M)))==192
P.mkdir(exist_ok=False)
for q in D.iterdir():
    if q.is_file() and q.name!='runtime.bundle':shutil.copy2(q,P/q.name)
for name in ('run631-README.txt','prepare631.py','audit631.py','audit_parent631.py','test631.py','package631.py',
             'run631-freeze.log','run631-unique-regressions.log','run631-final-tests.log','run631-source-audit.log','run631-parent-readback.log','run631-white-audit.json','window626-regressions.log'):
    shutil.copy2(R/name,P/name)
for pattern in ('run631-source-audit-*.json','run631-parent-readback-*.json'):
    for q in R.glob(pattern):shutil.copy2(q,P/q.name)
parent=P/'parent-evidence';parent.mkdir()
for name in ('request.json','collect-result.json','collect-timing.jsonl','SOURCE.json','INSTALLED.json','snapshot-final-stability.json','DIAGNOSIS.json','summary.json'):
    shutil.copy2(R/'capacity-3520-v3-7200-execution'/name,parent/name)
# Include the5 changed runtime/test sources, in addition to fork runtime ID.
code=P/'runtime-sources';code.mkdir()
for name in ('serial_capacity.py','offload_boundary.py','capacity_3520_derived.py','test_superseded_offload.py','test_capacity_3520_derived.py'):
    shutil.copy2(REPO/'scripts/a6000'/name,code/name)
inv={str(q.relative_to(P)):dict(bytes=q.stat().st_size,sha256=h(q)) for q in P.rglob('*') if q.is_file()}
(P/'inventory.json').write_text(json.dumps(inv,indent=2,sort_keys=True))
archive=R/'run631-postdelete-focused-review.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
    for q in P.rglob('*'):
        if q.is_file():z.write(q,str(q.relative_to(P)))
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    for name,entry in inv.items():
        raw=z.read(name);assert len(raw)==entry['bytes'] and hashlib.sha256(raw).hexdigest()==entry['sha256']
summary=dict(campaign_complete=False,status='FOCUSED_REVIEW_REQUIRED_NO_DEPLOYMENT',runtime_commit=dep['commit'],
    plan_identity=dep['identity'],plan_file_sha=h(D/'plan.json'),tests_unique=192,new_tests=18,tests_seconds=36.892,
    original218_executions_unique174=True,archive=str(archive),archive_sha256=h(archive),archive_bytes=archive.stat().st_size,
    verified_inventory_files=len(inv),parent_proof=dep['parent_proof'],original_issued=req['issued'],expires=req['expires'],
    source_free_bytes=144408936448,retained_controls=2862,retained_events=108,manifest_pins=38,
    final_deleted_files=7074,final_deleted_bytes=124106941107,cleanup_replayed=False,remote_mutations=0,launched=False,
    completed=56,failed=1,pending=11,next='0833GS',requires='fresh source retained+originalinputs / ALL38 ALLfile finalstat / exact installed readback / one launch only AFTER focused review')
(R/'run631-summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True))
print(json.dumps(summary,indent=2))
