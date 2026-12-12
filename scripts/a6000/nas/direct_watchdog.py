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
    return dict(alert=receipt is not None or not alive or age>600,terminal=receipt is not None,alive=alive,age_seconds=age,bucket=data.get('received_bytes',0)//1_000_000_000)

def check():
    r=subprocess.run(['python',str(ROOT/'direct_snapshot.py')],cwd=ROOT,capture_output=True,text=True,timeout=100)
    if r.returncode:raise RuntimeError('white snapshot failed: exit'+str(r.returncode))
    data=json.loads((ROOT/'direct-live-snapshot.json').read_text());state=classify(data)
    previous=ROOT/'direct-monitor-last.json'
    old=json.loads(previous.read_text()) if previous.exists() else {}
    fingerprint={k:v for k,v in state.items() if k!='age_seconds'}
    previous.write_text(json.dumps(fingerprint))
    if old==fingerprint and not state['alert']:return
    print('INTERNAL PM ONLY t_07c283e2 — WHITE DIRECT, minipc control only')
    print(json.dumps(dict(state=state,snapshot=data),ensure_ascii=False))
    if state['alert']:
        print('ACTION PM: immediately unblock SAME t_07c283e2 Developer for direct terminal/fault/stall readback, full1189 paths sizeSHA/timings and EXACT task-key revocation after verified success. No GPU replay, no source deletion, no rent, no parallel writer. Old relay exit is intentional handoff, NOT current backup failure. White root/owner/result in snapshot. Do not wait only for GPU capacity.')
    else:print('Direct backup remains INCOMPLETE; continue original GPU queue, same-card scheduled until direct terminal/stall or GPU terminal/capacity. No cleanup.')

if __name__=='__main__':
    try:check()
    except Exception as e:print('ALERT PM t_07c283e2 direct monitor fault '+repr(e)+'; unblock same Developer, never replay.')
    runpy.run_path(str(ROOT/'watchdog.py'),run_name='__main__')
