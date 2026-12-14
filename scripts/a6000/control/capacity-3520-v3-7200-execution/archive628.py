"""Archive real run628 evidence in user's isolated fork branch. No remote mutation."""
import hashlib,json,shutil,subprocess,datetime as dt,zipfile
from pathlib import Path
R=Path(__file__).resolve().parent;E=R/'capacity-3520-v3-7200-execution';P=R/'offload-repo/scripts/a6000/control/capacity-3520-v3-7200-execution'
P.mkdir(exist_ok=False)
x=json.loads((E/'DIAGNOSIS.json').read_text());request=json.loads((E/'request.json').read_text());collect=json.loads((E/'collect-result.json').read_text());source=json.loads((E/'SOURCE.json').read_text());installed=json.loads((E/'INSTALLED.json').read_text())
timing=[json.loads(l) for l in (E/'collect-timing.jsonl').read_text().splitlines()];last=timing[-1]
summary=dict(status='HOLD_POST_DELETE_RUNTIME_COMPATIBILITY_FAILURE',campaign_complete=False,runtime_commit='d14fb5283f8533d357d7d1976913d8200733a10c',plan_identity=request['plan_identity'],candidate_sha256='c0a88563ed1cfc8ed2e0f3ad78cb1d022c1ad3a3a36012e69851b2809c226b1e',command='python execute628.py cleanup',command_exit=1,failed_gate=x['preflight_error'],collector=dict(pid=last['pid'],seconds=last['elapsed'],files=collect['files'],bytes=collect['bytes'],exit=0,request_issued=request['issued'],expires=request['expires']),source=dict(files=source['files'],bytes=source['bytes'],seconds=source['elapsed'],finished=source['utc']),stability=installed['stability'],snapshot_installed_sha256=installed['snapshot_sha'],deletion=dict(intents=x['intents'],deleted=x['deleted'],bytes=x['deleted_bytes'],all_exact_absent=x['all_exact_absent'],ledger_sha256=x['ledger_sha'],remote_ledger='/workspace/outputs/layerpano3d-vvt-batch70-65255216/control/capacity-3520-v3-7200/deletion-ledger.jsonl'),retained_controls=sum(v['controls'] for v in x['retained'].values()),retained_events=sum(v['events'] for v in x['retained'].values()),uri_manifest_pins=len(x['exports']),logical_URI_exports=sum(x['exports'].values()),free_bytes=x['free_bytes'],old_migration_scenes=len(x['old_migration_conflicts']),old_migration_nonlocal_references=sum(v['missing_canonical'] for v in x['old_migration_conflicts']),state=x['state'],launch_intent=False,launched=False,one_shot_consumed=False,cleanup_result_exists=False,readback_utc=x['utc'],source_adapter='new exactv3 active; original white worker/key/native unchanged',tests_this_run='3 task-local syntax/scope/guard checks PASS; real read-only installed/retained/protection gate PASS; 218runtime regressions belong to prior independent review627, not rerun628')
text=f'''Run628 EXECUTION FAILURE / HOLD -- campaign NOT complete

Actual operations, not a preparation package:
  New v3 staged immutable with exact readback.
  Single ALL38 full NAS size/SHA: {collect['files']} files/{collect['bytes']} bytes,
  exit0 in {last['elapsed']:.6f}s; fixed7200 request unchanged.
  Fresh source size/SHA: {source['files']} files/{source['bytes']} bytes,
  {source['elapsed']:.6f}s, completed {source['utc']}.
  Late ALLfile five-field NAS stability began {installed['stability']['started']},
  strictly after source finish;14092 paths PASS. Snapshot installed/readback.
  Source adapter activated and originalwhite compatibility before/after PASS.
  Exact deletion completed7074 intent+deleted pairs/{x['deleted_bytes']} bytes.
  All exact absences +2862controls108events retained fullpathset/sizeSHA,
  ALL38 URI exports + original0568 controls and partial integrity READBACK PASS.
  Fresh free{x['free_bytes']} bytes;10GB admission passes.

FAILURE:
  python execute628.py cleanup returned1 at POST-delete preflight.
  serial_capacity.verify_controls:101 calls compact_storage.verify:121 on an
  authenticated superseded storage pointer. That verifier requires every old
  canonical payload locally even when this exact completed scene now has verified
  offload records and NAS URI proof. First failure index0627 depth.npy.
  This is a runtime compatibility defect, not a NAShash failure, corrupted
  control, expired request, wrong deletion list or lack of disk space.
  All27 selected scenes have old local migration metadata; the historical
  superseded-pointer chain reaches0627 first. No migration/control was edited.

CURRENT SAFE STATE:
  Original352032b driver106935 exit75 remains paused before0833GS.
  56complete+0568failed+11pending; maximum67successes.
  No cleanup-result (postgate prevented publication), no launch-intent,
  no launch, no one-shot; no retry, no signal, no second writer.
  Original white3244935/key/native/sole watcher unchanged; source adapter nowv3.
  Ledger is final evidence, NOT permission to rerun cleanup.

NEXT PM DECISION (same card, same Developer):
  Need a minimal offload-aware superseded-migration validation fix with negative
  regressions, and reviewed exact-version reconciliation of the existing final
  ledger. Do not weaken KEEP/FD/deps/controls/failed protection or local consumer
  rejection. Do not forge cleanup-result or reuse failed conditional GO.
  Decide exact launch proof/context for new runtime version; existing snapshot
  binds old identity and must not be relabeled/refreshed. Ordinary900s remains.
  No new collector or runtime mutation is authorized by this failure handoff.
  GPU remains idle; PM must route prompt remediation rather than claim resumed.

Evidence paths in this folder are real readbacks. Original snapshot and final
snapshot are both retained; no asset data or credentials are archived here.
'''
(E/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True));(E/'README.txt').write_text(text)
for name in ['preflight628.py','execute628.py','test_execute628.py','observe628.py','status628.py','diagnose628.py','final628.py','archive628.py']:
 shutil.copy2(R/name,P/name)
for name in ['run628-preflight.json','run628-white-audit.json','run628-final-white-audit.json']:
 shutil.copy2(R/name,P/name)
for q in E.iterdir():
 if q.is_file() and q.name!='runtime.bundle':shutil.copy2(q,P/q.name)
inv={str(q.relative_to(P)):dict(bytes=q.stat().st_size,sha256=hashlib.sha256(q.read_bytes()).hexdigest()) for q in P.rglob('*') if q.is_file()}
(P/'inventory.json').write_text(json.dumps(inv,indent=2,sort_keys=True))
zip_path=R/'run628-execution-failure.zip'
with zipfile.ZipFile(zip_path,'x',compression=zipfile.ZIP_DEFLATED) as z:
 for q in P.rglob('*'):
  if q.is_file():z.write(q,str(q.relative_to(P)))
with zipfile.ZipFile(zip_path) as z:assert z.testzip() is None
print(json.dumps(dict(archive=str(zip_path),bytes=zip_path.stat().st_size,sha256=hashlib.sha256(zip_path.read_bytes()).hexdigest(),inventory_files=len(inv),summary=summary),indent=2))
