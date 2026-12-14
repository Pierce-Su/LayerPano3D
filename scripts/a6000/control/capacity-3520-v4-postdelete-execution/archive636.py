"""Archive real run636 continuation in user fork; no campaign mutation."""
import hashlib,json,shutil,subprocess,zipfile,re
from pathlib import Path
R=Path(__file__).resolve().parent;E=R/'capacity-3520-v4-postdelete-execution';P=R/'offload-repo/scripts/a6000/control/capacity-3520-v4-postdelete-execution'
h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert not P.exists();P.mkdir()
launch=json.loads((E/'LAUNCHED.json').read_text());inst=json.loads((E/'INSTALLED.json').read_text());src=json.loads((E/'SOURCE.json').read_text());stat=json.loads((E/'stability-result.json').read_text());obs=json.loads(sorted(E.glob('observation-*.json'),key=lambda q:q.stat().st_mtime)[-1].read_text())
log=(R/'run636-192tests.log').read_text();ids=re.findall(r'^test_\w+ \(([^)]+)\) \.\.\. ok$',log,re.M);assert len(ids)==len(set(ids))==192 and '\nOK\n' in log
assert obs['state']['identity']==launch['identity'] and obs['driver']['pid']==launch['pid']
assert obs['oneshot']['consumed']<stat['expires'];assert stat['stability']['started']>src['utc']
summary=dict(task='t_07c283e2',status='GENUINE_ONE_0833_GS_SUCCESSOR_RUNNING',campaign_complete=False,execution_owner='developer',runtime_commit='88ac4e2ce9f9fa87d97c525cc0ad659ff46af944',plan_identity=launch['identity'],launch=launch,observation=obs,derived_proof=dict(parent_snapshot_sha256='d955f98612ddf010e0d565f3e9196f4a80abe61d7a0e86a81e4d75e82296ffd5',installed_snapshot_sha256=inst['snapshot_sha'],issued=1797247268.2901142,expires=stat['expires'],fresh_source_finished=src['utc'],late_actual_all_file_stat=stat['stability'],new_fullhash_performed=False,timestamp_renewed=False),cleanup=dict(status='ALREADY_EXECUTED_IN_RUN628',replayed=False,new_deleted_files=0,cleanup_result_forged=False,ledger=obs['ledger']),retained_controls=sum(v['controls'] for v in src['retained'].values()),retained_events=sum(v['events'] for v in src['retained'].values()),pins=len(src['exports']),logical_exports=sum(src['exports'].values()),prefix0833=src['prefix0833'],tests_unique_passed=192,watcher=dict(job_id='d7bb140d46e5',enabled=True,schedule='every 5m',deliver='bot-chat:project-manager',no_agent=True,new_watcher_created=False,binding_readback=json.loads((R/'recovery0568-monitor.json').read_text()),production_entrypoint_exit=0,production_stdout_bytes=(R/'run636-production-watchdog.log').stat().st_size),safety=dict(native_unchanged=True,pins_unchanged=True,white_original_pid=3244935,keys_unchanged=True,signals=0,retries=0,failed0568_preserved=True,max_successes=67),local_observation_limitations=['Initial observer during preflight rejected historical state identity; raw observation confirmed advancing original launched PID, never replayed.','Second local observer serialization had duplicate log_tail keyword; corrected observer only, no remote runtime or workload change.','Initial white audit local filename collided with earlier run631 file after remote read-only audit; run636-exclusive evidence saved.'])
(E/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True))
text=f'''Run636 actual execution handoff -- campaign NOT complete

Reviewed runtime88ac4e2 / plan {launch['identity']}
ONE successor driver {launch['pid']} launched at {launch['utc']}.
Actual exact argv/PID, consumed oneshot,0833GS run_layerpano model and training
log/GPU activity independently read back. See observation files for exact times,
processes, logs, freebytes and accounting; these are not all68 completion.

No cleanup replay: original7074files124106941107B deletion remains run628 fact;
immutable ledger33c8d11b... reconciled; cleanup-result remains absent, not forged.
Only new named reviewed v4 runtime/metadata/shim staged. Native code, assets,
sidecars38pins, white3244935, SSHkeys and original0568failure/partials unchanged.

Fresh retained {summary['retained_controls']} controls/{summary['retained_events']}events + inputs/KEEP/FD/dependencies /
0833 five-stage canonical prefix + originalfault verified under original lock.
Actual late ALL38/14092file five-field NAS stat started {stat['stability']['started']}
AFTER source finished {src['utc']}. New source production parent/ledger/newcontext
validation passed; installed snapshot SHA {inst['snapshot_sha']}.
This is derived proof lineage, NOT new fullhash or timestamp refresh. Original
issued1797247268.2901142/expires1797254468.2901142 preserved; one-shot consumed
{obs['oneshot']['consumed']} before expiry.10GB reserve admission PASS.

Same existing sole5min watchdog d7bb140d46e5 now reads exact newidentity/PID /
runtime/exit binding; enabled bot-chat:project-manager, gateway running per list.
Production entrypoint exercised exit0, healthy empty stdout, no new watcher.
192 unique regressions rerun PASS (not192 newly added tests).

Current phase: serial remaining queue is live; preserve no-replay/no-kill/no-prune.
Developer remains sole execution owner. Await natural stage/scene/capacity/fault
with SAME watcher; PM coordinates next wake of SAME task. Max67 successes due
original0568 method failure. Do not mark task complete or request duplicate review.
Do not use expired boundary proof to launch another process or rerun cleanup.

Preparation metadata deployment.json remains frozen historical review-request
status; execution authority is PM1027/accepted exactversion and actual gate
readbacks, not rewritten preparation status. Runtime still88ac4e2 even after
archival commits. Any discrepancy must HOLD, never retry/repair identity silently.
'''
(E/'README.txt').write_text(text)
for name in ['execute636.py','observe636.py','raw636.py','preflight636.py','test_execute636.py','archive636.py','test631.py','run636-preflight.log','run636-stage.log','run636-source.log','run636-stability.log','run636-install.log','run636-activate.log','run636-launch.log','run636-raw-first.log','run636-observation-third.log','run636-production-watchdog.log','run636-192tests.log']:
 shutil.copy2(R/name,P/name)
for q in E.iterdir():
 if q.is_file() and q.name!='runtime.bundle':shutil.copy2(q,P/q.name)
inv={str(q.relative_to(P)):dict(bytes=q.stat().st_size,sha256=h(q)) for q in P.rglob('*') if q.is_file()}
(P/'inventory.json').write_text(json.dumps(inv,indent=2,sort_keys=True))
zpath=R/'run636-actual-continuation.zip'
with zipfile.ZipFile(zpath,'x',compression=zipfile.ZIP_DEFLATED) as z:
 for q in P.rglob('*'):
  if q.is_file():z.write(q,str(q.relative_to(P)))
with zipfile.ZipFile(zpath) as z:assert z.testzip() is None
print(json.dumps(dict(archive=str(zpath),bytes=zpath.stat().st_size,sha256=h(zpath),inventory_files=len(inv),tests=len(ids),snapshot_sha=inst['snapshot_sha'],current=obs['state']['index'],stage=obs['state']['stage'],completed=len(obs['state']['completed']),pending=len(obs['state']['pending']),failed=obs['state']['failed'],free_bytes=obs['free_bytes']),indent=2))
