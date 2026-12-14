"""Publish reviewable exact626 proposal, preserving runtime commit separately."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import zipfile
R=Path(__file__).resolve().parent
REPO=R/'offload-repo'
D=R/'capacity-3520-v3-7200'
DEST=REPO/'scripts/a6000/control/capacity-3520-v3-7200-proposal'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert not DEST.exists()
DEST.mkdir(parents=True)
for p in D.iterdir():
    if p.is_file():shutil.copy2(p,DEST/p.name)
helpers=['prepare_window626.py','collect_window626.py','stage_window626.py','audit_window626_white.py','size_window626.py','test_window626_controller.py','package_window626.py']
for name in helpers:shutil.copy2(R/name,DEST/name)
shutil.copy2(R/'window626-README.txt',DEST/'README.txt')
(DEST/'evidence').mkdir()
for name in ['window626-regressions.log','window626-preparation.log','window626-controller-fixture.json','window626-controller-fixture.log','window626-white-audit.json','window626-white-audit.log','window626-size-bound.json']:
    shutil.copy2(R/name,DEST/'evidence'/name)
d=json.loads((D/'deployment.json').read_text());p=json.loads((D/'plan.json').read_text());c=json.loads((D/'exact-cleanup-candidate.json').read_text());original=json.loads((R/'capacity-3520-v2/exact-cleanup-candidate.json').read_text())
assert c['files']==original['files']
assert len(c['files'])==len({e['source'] for e in c['files']})==7074
assert sum(e['bytes'] for e in c['files'])==124106941107
assert c['preserved_controls']==2862 and c['preserved_payload']==108
assert hashlib.sha256(json.dumps(p,sort_keys=True).encode()).hexdigest()==d['identity']
assert sha(D/'exact-cleanup-candidate.json')==d['candidate_sha256']
for rel,want in p['code_sha256'].items():assert sha(REPO/rel)==want
log=(R/'window626-regressions.log').read_text()
tests=int(re.search(r'Ran (\d+) tests',log).group(1));assert tests==218 and log.rstrip().endswith('OK')
newtests=len(re.findall(r'^    def test_', (REPO/'scripts/a6000/test_capacity_3520_window.py').read_text(),re.M))
summary=dict(task='t_07c283e2',run=626,status='Focused newexact-version review required; campaign NOT complete',runtime_commit=d['commit'],plan_identity=d['identity'],plan_file_sha256=sha(D/'plan.json'),candidate_sha256=d['candidate_sha256'],original_candidate_sha256=d['original_candidate_sha256'],candidate_files=len(c['files']),candidate_bytes=sum(e['bytes'] for e in c['files']),candidate_scenes=len(c['indices']),candidate_file_array_unchanged=True,all_manifest_pins=len(p['offload_manifests']),window_seconds=7200,ordinary_default_seconds=900,tests_passed=tests,new_window_tests=newtests,controller_fixture=json.loads((R/'window626-controller-fixture.json').read_text()),reconciliation=json.loads((D/'staged-v2-reconciliation.json').read_text()),white_metadata=dict(files=14092,bytes=172522510083,stat_samples=38,full_NAS_sizeSHA=False),snapshot_size_bound=json.loads((R/'window626-size-bound.json').read_text()),new_collector_executed=False,remote_mutations=0,deleted=0,launched=False,scientific_changes=False,reviewer_requested='project-manager',same_execution_owner='developer')
(DEST/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True))
inventory={str(q.relative_to(DEST)):dict(bytes=q.stat().st_size,sha256=sha(q)) for q in sorted(DEST.rglob('*')) if q.is_file()}
(DEST/'inventory.json').write_text(json.dumps(inventory,indent=2,sort_keys=True))
archive=R/'capacity-3520-v3-7200-review.zip'
assert not archive.exists()
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
    for q in sorted(DEST.rglob('*')):
        if q.is_file():z.write(q,str(q.relative_to(DEST)))
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    for name,want in inventory.items():
        raw=z.read(name);assert len(raw)==want['bytes'] and hashlib.sha256(raw).hexdigest()==want['sha256']
publication=dict(runtime_commit=d['commit'],plan_identity=d['identity'],candidate_sha256=d['candidate_sha256'],archive=str(archive),archive_bytes=archive.stat().st_size,archive_sha256=sha(archive),verified_inventory_files=len(inventory),tests=tests,new_window_tests=newtests)
(R/'window626-publication.json').write_text(json.dumps(publication,indent=2))
print(json.dumps(publication,indent=2))
