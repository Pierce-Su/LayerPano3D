"""Finalize local review archive and verify exact fork publication; no remote compute writes."""
import hashlib,json,shutil,subprocess,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'capacity-bc66';repo=ROOT/'offload-repo'
selfpath=Path(__file__).resolve();dest=repo/'scripts/a6000/control/capacity-bc66'/selfpath.name
shutil.copy2(selfpath,dest)
subprocess.run(['git','add',str(dest.relative_to(repo))],cwd=repo,check=True)
subprocess.run(['git','-c','user.name=Hermes Developer','-c','user.email=developer@hermes.local','commit','-m','Record deterministic local capacity review archive finalization'],cwd=repo,check=True)
subprocess.run(['git','push','origin','capacity-bc66-t_07c283e2'],cwd=repo,check=True)
head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()
assert subprocess.check_output(['git','ls-remote','origin','refs/heads/capacity-bc66-t_07c283e2'],cwd=repo,text=True).split()[0]==head
subprocess.run(['git','diff','--check'],cwd=repo,check=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
summary=json.loads((OUT/'handoff.json').read_text());summary.update(publication_commit=head,publication_github_exact_readback=True)
for path in (OUT/'handoff.json',ROOT/'capacity-bc66-handoff.json'):
 if path.exists():json.loads(path.read_text())
 path.write_text(json.dumps(summary,indent=2,sort_keys=True))
resolution=dict(review='Independent read-only code/data review plus actual remote in-memory preflight',p1=dict(found='Old0150 archive pins0627 storage-index from stage2-6 while currentbc66 legitimately pins its completed8stage migration pointer. Initial preflight failed, no external writes.',fix='Exact current archive pointer SHA may supersede ancestral pointer ONLY for ancestral pending scene; current migration hash, receipts, canonical sizeSHA checked; old archives/migrations immutable.',tests='Actual c.migrate fixture advances5→8 stages, rejects unpinned/corrupt pointer; all166 focused pass; real source read-only preflight passes.',transitions=summary['derived_storage_transitions']),p2=dict(scope='Catalog advertises accounting+exact receipt lineage only, not repeated full failed-tree/payload integrity. Full0568 diagnostic/tree and all retained controls verify at preflight/launch.',documented='CAPACITY_SERIAL.md'),unresolved_blockers=[],authorization='All deployment/source or NAS cleanup/relaunch remains HOLD pending separate exactversion/list GO')
(OUT/'review-resolution.json').write_text(json.dumps(resolution,indent=2))
publication=dict(commit=head,runtime=summary['runtime_commit'],branch='capacity-bc66-t_07c283e2',origin='https://github.com/Pierce-Su/LayerPano3D.git',exact_ls_remote=True,diff_check='PASS',remote_runtime_changed=False)
(OUT/'publication.json').write_text(json.dumps(publication,indent=2))
inventory=OUT/'file-inventory.json';json.loads(inventory.read_text())
inventory.write_text(json.dumps({str(f.relative_to(OUT)):dict(bytes=f.stat().st_size,sha256=sha(f)) for f in sorted(OUT.rglob('*')) if f.is_file() and f!=inventory},indent=2,sort_keys=True))
archive=ROOT/'capacity-bc66-handoff.zip'
with zipfile.ZipFile(archive) as z:assert z.testzip() is None
# Rebuild from the complete local package; no remote state is touched.
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
 for f in sorted(OUT.rglob('*')):
  if f.is_file():z.write(f,'capacity-bc66/'+str(f.relative_to(OUT)))
 for name in ('audit_capacity_bc66.py','collect_capacity_bc66.py','prepare_capacity_bc66.py','archive_rejected_capacity_bc66.py','run_serial_capacity_tests.py','package_capacity_bc66.py','publish_capacity_bc66.py','finalize_capacity_bc66.py','capacity-bc66-audit.log','capacity-bc66-collect.log','capacity-bc66-collect2.log','capacity-bc66-collect3.log','capacity-bc66-preparation.log','capacity-bc66-preparation-fixed.log','capacity-bc66-tests166.log','capacity-bc66-final-audit.log','capacity-bc66-publication.log'):
  z.write(ROOT/name,'evidence/'+name)
 for name in ('capacity_continuation.py','serial_capacity.py','test_serial_capacity.py','CAPACITY_SERIAL.md'):
  z.write(repo/'scripts/a6000'/name,'code/'+name)
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None
 read=json.loads(z.read('capacity-bc66/handoff.json'));assert read==summary
 manifest=json.loads(z.read('capacity-bc66/file-inventory.json'))
 for rel,info in manifest.items():
  data=z.read('capacity-bc66/'+rel);assert len(data)==info['bytes'] and hashlib.sha256(data).hexdigest()==info['sha256']
print(json.dumps(dict(publication=publication,zip=str(archive),bytes=archive.stat().st_size,sha256=sha(archive),zip_integrity='PASS',internal_file_inventory='ALL sizeSHA PASS',candidate=summary['candidate'],plan_identity=summary['plan_identity'],tests=summary['verification']),indent=2))
