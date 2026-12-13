"""Read-only campaign queue watcher. Always runs original GPU watcher as well."""
import datetime as dt
import json
from pathlib import Path
import runpy
import time
import shlex
import subprocess
from campaign_snapshot import WHITE_CODE,parse
from direct_inspect import WHITE
from deploy_direct import pack
ROOT=Path(__file__).resolve().parent

def classify(data, now=None):
    now=now if now is not None else time.time()
    state=data.get('state') or {}
    alive='campaign_backup.py worker' in (data.get('owner_argv') or '')
    progress=data.get('progress') or []
    stamps=[dt.datetime.fromisoformat(p['utc']).timestamp() for p in progress if 'utc' in p]
    stamps.append(dt.datetime.fromisoformat(state.get('updated_utc') or (data.get('owner') or {})['started_utc']).timestamp())
    age=now-max(stamps)
    transferring=state.get('status')=='transferring'
    terminal=data.get('exit') is not None
    fault=terminal or not alive or state.get('status')=='failed' or (transferring and age>600)
    return dict(alert=fault,alive=alive,status=state.get('status'),current=state.get('current'),verified=state.get('verified',[]),terminal=terminal,stalled=transferring and age>600,age_seconds=age,received_bucket=data.get('nas_physical_bytes',0)//1_000_000_000)

def check():
    result=subprocess.run(WHITE+['/usr/bin/python3 -c '+shlex.quote(pack(WHITE_CODE))],capture_output=True,text=True,timeout=90)
    assert result.returncode==0,'white transport exit'+str(result.returncode)
    data=parse(result.stdout)
    stamp=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    evidence=ROOT/'observations'/('campaign-'+stamp+'.json')
    evidence.write_text(json.dumps(data,indent=2))
    state=classify(data)
    prior=ROOT/'campaign-watchdog-last.json'
    old=json.loads(prior.read_text()) if prior.exists() else {}
    fingerprint={k:v for k,v in state.items() if k not in ('age_seconds','received_bucket')}
    prior.write_text(json.dumps(fingerprint))
    # Every independently verified scene wakes PM for prompt exact cleanup review;
    # queue already advances automatically, without waking a second writer.
    if old==fingerprint and not state['alert']:
        return
    print('INTERNAL PM ONLY t_07c283e2 CAMPAIGN WHITE DIRECT — not user Discord')
    print(json.dumps(dict(state=state,nas_physical_bytes=data.get('nas_physical_bytes'),manifest_bytes=data.get('manifest_bytes'),evidence=str(evidence))))
    if state['alert']:
        print('ACTION PM: inspect/unblock SAME Developer for campaign terminal/fault/stall or final key revocation; observation failure is UNKNOWN. Do not replay GPU32349, parallel writer, delete source, relax trust or reuse retired0003 exporter.')
    elif state['verified']!=old.get('verified',[]):
        print('ACTION PM: new per-scene source/NAS sizeSHA + independent acceptance and cleanup-candidates available under campaign-direct-v1/scenes/index_NNNN. Queue auto-continues. Request exact verified SOURCE PAYLOAD cleanup review promptly; never delete unverified/current partial or source controls. Keep same campaign key until queue closure then revoke.')
    else:
        print('Campaign queue live, auto-consumes completed immutable scenes. NAS partial bytes are NOT verified coverage. Original GPU supervision follows.')

def main():
    try:
        reader = runpy.run_path(str(ROOT/'offload-repo/scripts/a6000/nas_read_watchdog.py'))
        reader['check'](ROOT, WHITE)
    except Exception as error:
        print('INTERNAL PM ONLY t_07c283e2 reader lifecycle observation UNKNOWN '+type(error).__name__+'; inspect SAME Developer, never re-register or replay.')
    try:
        check()
    except Exception as error:
        # No raw remote outputs/credentials in PM delivery.
        print('INTERNAL PM ONLY t_07c283e2 campaign observation UNKNOWN '+type(error).__name__+'; inspect SAME Developer, never replay.')
    finally:
        runpy.run_path(str(ROOT/'direct_watchdog.py'),run_name='__main__')

if __name__=='__main__':main()
