"""Read-only deterministic paid-GPU watchdog; never generation/cleanup writes."""
from pathlib import Path
import datetime as dt
import hashlib
import json
import subprocess

BASE=Path('/home/pierce/.hermes/kanban/workspaces/t_07c283e2')
cmd=['/home/pierce/vast-ssh-workflow/vast-ssh','--config','/home/pierce/.config/vast-ssh/config.json','--non-interactive','--id','65255216','--','python3','/workspace/LayerPano3D/scripts/a6000/observe_compact.py']
binding_path=BASE/'recovery0568-monitor.json'
binding=json.loads(binding_path.read_text()) if binding_path.exists() else None
if binding:
    cmd[-1]=binding['observer'];cmd.append(binding['launch_path'])
def monitor_fault(category, returncode=None):
    # No captured remote output: it may contain credentials. Keep only bounded
    # transport metadata and never turn a failed observation into a job verdict.
    now=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    fault=dict(utc=now,category=category,returncode=returncode,
               workload_outcome='unknown',target_instance=65255216,
               current_driver=binding['pid'] if binding else 32349,retired_driver=32349 if binding else 20019)
    (BASE/'observations').mkdir(exist_ok=True)
    (BASE/'observations'/f'{now}-monitor-fault.json').write_text(json.dumps(fault,indent=2))
    if binding:
        print('ALERT PM t_07c283e2: successor monitor '+category+'; workload UNKNOWN. Inspect exact successor '+str(binding['pid'])+' identity '+binding['identity']+'; old32349 exit1 is historical. Unblock SAME Developer, never replay/kill/delete/Discord.')
        raise SystemExit(0)
    print('ALERT PM t_07c283e2: exact65255216 read-only monitor '+category+
          ((' exit'+str(returncode)) if returncode is not None else '')+
          '. Workload outcome UNKNOWN: inspect CURRENT compact driver32349 identity b80829800c8b22a58ebd5a8ac3a5361ceb5430bec39837aa33d946705d758f34 and compact-driver-exit.json; driver20019 is RETIRED (historical exit75), never replay it. NEVER replay/kill/delete or relax trust. Unblock SAME Developer. Do not post user Discord automatically.')
    raise SystemExit(0)
try:
    r=subprocess.run(cmd,text=True,capture_output=True,timeout=100)
except subprocess.TimeoutExpired:
    monitor_fault('transport-timeout')
except OSError:
    monitor_fault('transport-launch-error')
if r.returncode:
    monitor_fault('transport-exit',r.returncode)
try:
    start=r.stdout.index('{')
    data=json.loads(r.stdout[start:])
except Exception:
    print('ALERT PM t_07c283e2: observer unreadable; inspect original job, never replay; unblock same-card Developer.')
    raise SystemExit(0)
now=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
(BASE/'observations').mkdir(exist_ok=True)
(BASE/'observations'/f'{now}.json').write_text(json.dumps(data,indent=2))
state=data.get('state') or {}
completed=[s['scene'] for s in data['scenes'] if s['complete']]
stages=[(s['scene'],stage['stage']) for s in data['scenes'] for stage in s['stages']]
warnings=[p['path'] for s in data['scenes'] for p in s['partials'] if p['warning']]
driver=data['driver_process'] or {}
terminal=state.get('status') in ('paused','failed','completed','completed-with-method-failure') or data['driver_exit'] is not None
expected=data.get('driver_expected_argv_prefix','python -u /workspace/outputs/layerpano3d-vvt-batch70-65255216/control/run.py ')
allowed=('python -u /workspace/outputs/layerpano3d-vvt-batch70-65255216/control/run.py ', 'python -u /workspace/LayerPano3D/scripts/a6000/native_compact.py ')
if binding:allowed=(binding['process_prefix'],)
lost=expected not in allowed or not driver.get('argv') or not driver['argv'].startswith(expected)
if binding:lost=lost or state.get('identity')!=binding['identity'] or data.get('expected_identity')!=binding['identity'] or driver.get('pid')!=binding['pid']
low=data['free_bytes']<10_000_000_000
compact_checkpoint=('index_0100' in completed and not (BASE/'compact-native-acceptance.json').exists())
marker=dict(completed=completed,stages=stages,status=state.get('status'),index=state.get('index'),stage=state.get('stage'),warnings=warnings,lost=lost,low=low,compact_checkpoint=compact_checkpoint)
fp=hashlib.sha256(json.dumps(marker,sort_keys=True).encode()).hexdigest()
previous=BASE/'monitor-last.json'
old=json.loads(previous.read_text()) if previous.exists() else {}
previous.write_text(json.dumps(dict(fingerprint=fp,utc=now)))
if old.get('fingerprint')==fp and not terminal and not lost and not low and not warnings and not compact_checkpoint:
    raise SystemExit(0)
print('INTERNAL PM ONLY — LayerPano65255216 t_07c283e2 read-only watchdog '+now)
print(json.dumps(dict(state=state,campaign_accounting=data.get('campaign_accounting'),completed_scenes=completed,completed_count=len(completed),completed_stages=stages,driver_exit=data['driver_exit'],driver_process=driver,free_bytes=data['free_bytes'],gpu=data['gpu'],warning_partials=warnings),ensure_ascii=False,indent=2))
print('Developer remains sole execution owner; do not replay/modify code/kill/prune/stop-rent. Scene0003 NAS status is separately reported by combined watcher; no cleanup authorized.')
if compact_checkpoint:
    print('ACTION PM: same-card Developer audit first production compact scene0100 GS/render360/renderzigzag receipts, actual original-PLY argv and render-only bytes, without replay/stopping healthy queue. This is a storage-policy validation milestone, not all68 completion.')
if terminal or lost or low or warnings:
    print('ACTION PM: record milestone/fault on t_07c283e2 and unblock scheduled SAME card for Developer continuation/audit/manifests. Do not create competing GPU writer. Capacity pause means preserve/export, not failed or all68 done. If failed/lost/low, urgently report paid-GPU state and preserve partials. Full snapshot '+str(BASE/'observations'/f'{now}.json'))
else:
    print('Original durable queue continues scene-major. Same-card Developer can remain scheduled until terminal capacity pause/failure/completion; watchdog stays every5m. PM unifies user communication.')
