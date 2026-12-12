"""Read-only direct transfer alarm; original GPU watchdog remains unchanged."""
import datetime as dt
import json
from pathlib import Path
import subprocess
import runpy
import time
ROOT=Path(__file__).resolve().parent

def classify(data,now=None):
    owner=data.get('owner.json',{})
    alive='direct_pull.py pull' in (owner.get('live_argv') or '')
    receipt=data.get('exit.json')
    age=data.get('progress_age_seconds')
    if age is None:
        started=dt.datetime.fromisoformat(owner['started_utc']).timestamp()
        age=(now if now is not None else time.time())-started
    acceptance=data.get('backup-acceptance.json',{})
    result=data.get('result.json',{})
    closed=(receipt is not None and receipt.get('exit')==0
        and result.get('status')=='verified' and result.get('files')==1189
        and result.get('bytes')==14252966985
        and result.get('all_destination_size_sha256') is True
        and result.get('all_source_stable_sha256') is True
        and acceptance.get('all_relativepath_size_sha256_equal') is True
        and acceptance.get('task_publickey_revoked') is True
        and acceptance.get('revocation_independent_readback_verified') is True
        and acceptance.get('other_authorized_keys_preserved') is True
        and acceptance.get('files')==result.get('files')
        and acceptance.get('bytes')==result.get('bytes')
        and acceptance.get('manifest_sha256')==result.get('manifest_sha256')
        and result.get('manifest_sha256')=='61053dbb76e600a18502ccdbf6988c3a06cbe600d7435f75e2638369e38169a3')
    migration=data.get('storage_migration')
    migration_alert=False
    if migration and not data.get('compact_storage_audited',False):
        migration_alert=(migration.get('status') in ('failed','verified')
            or 'storage-v2/worker.py' not in (migration.get('live_argv') or '')
            or migration.get('age_seconds',0)>1800)
    return dict(alert=(not closed and (receipt is not None or not alive or age>600)) or migration_alert,terminal=receipt is not None,alive=alive,age_seconds=age,bucket=data.get('received_bytes',0)//1_000_000_000,closed_backup=closed,migration_alert=migration_alert)

def check():
    r=subprocess.run(['python',str(ROOT/'direct_snapshot.py')],cwd=ROOT,capture_output=True,text=True,timeout=100)
    if r.returncode:raise RuntimeError('white snapshot failed: exit'+str(r.returncode))
    data=json.loads((ROOT/'direct-live-snapshot.json').read_text())
    audit_path=ROOT/'compact-storage-acceptance.json'
    audit=json.loads(audit_path.read_text()) if audit_path.exists() else {}
    data['compact_storage_audited']=(audit.get('status')=='verified' and audit.get('all_canonical_size_sha_verified') is True
        and audit.get('source_scene_count')==7 and audit.get('nas_scene')=='index_0003'
        and audit.get('historical_partials_preserved') is True)
    state=classify(data)
    previous=ROOT/'direct-monitor-last.json'
    old=json.loads(previous.read_text()) if previous.exists() else {}
    fingerprint={k:v for k,v in state.items() if k!='age_seconds'}
    previous.write_text(json.dumps(fingerprint))
    if old==fingerprint and not state['alert']:return
    print('INTERNAL PM ONLY t_07c283e2 — WHITE DIRECT, minipc control only')
    print(json.dumps(dict(state=state,snapshot=data),ensure_ascii=False))
    if state['migration_alert']:
        print('ACTION PM: same-card Developer audit current storage-v2 NAS migration terminal/lost writer, new physical layout and exact old-to-new equivalence; preserve3 historical partials. Old1189-path acceptance is historical, not current physical layout. Do not restart GPU or migration worker.')
    elif state['alert']:
        print('ACTION PM: immediately unblock SAME t_07c283e2 Developer for direct terminal/fault/stall readback, full1189 paths sizeSHA/timings and EXACT task-key revocation after verified success. No GPU replay, no source deletion, no rent, no parallel writer. Old relay exit is intentional handoff, NOT current backup failure. White root/owner/result in snapshot. Do not wait only for GPU capacity.')
    elif state['closed_backup']:print('Scene0003 backup acceptance and exact task-key revocation audited; backup-only alert closed. Original GPU watchdog below remains active. No source cleanup authorized.')
    else:print('Direct backup remains INCOMPLETE; continue original GPU queue, same-card scheduled until direct terminal/stall or GPU terminal/capacity. No cleanup.')

def main():
    try:check()
    except Exception as e:print('ALERT PM t_07c283e2 direct monitor fault '+repr(e)+'; unblock same Developer, never replay.')
    runpy.run_path(str(ROOT/'watchdog.py'),run_name='__main__')

if __name__=='__main__':main()
