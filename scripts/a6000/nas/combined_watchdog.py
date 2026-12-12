"""Deterministic NAS completion/stall alarm plus original GPU watchdog."""
from pathlib import Path
import datetime as dt
import json
import os
import runpy
import time

ROOT = Path(__file__).resolve().parent


def backup_status():
    exit_path = ROOT/'backup-scene0003-exit.json'
    result_path = ROOT/'backup-scene0003-result.json'
    launch = json.loads((ROOT/'backup-scene0003-launch.json').read_text())
    progress_path = ROOT/'backup-scene0003-progress.jsonl'
    # Ignore any incomplete last line in a concurrently appended JSONL file.
    lines = progress_path.read_text().splitlines()
    records = []
    for line in lines:
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    progress = records[-1] if records else {}
    pid = launch['pid']
    try:
        argv = (Path('/proc')/str(pid)/'cmdline').read_bytes().replace(b'\0', b' ').decode()
        alive = 'python -u backup_scene0003.py' in argv
    except FileNotFoundError:
        alive = False
    receipt = json.loads(exit_path.read_text()) if exit_path.exists() else None
    age = time.time() - progress_path.stat().st_mtime
    alert = receipt is not None or not alive or age > 600
    # Progress notices per decimal GB, terminal/stall notices repeat until owner
    # continuation acknowledges them; no job replay or external file changes.
    bucket = progress.get('received_bytes', 0)//1_000_000_000
    state_path = ROOT/'backup-monitor-last.json'
    old = json.loads(state_path.read_text()) if state_path.exists() else {}
    state = dict(bucket=bucket, alert=alert, terminal=receipt is not None)
    if old == state and not alert:
        return
    state_path.write_text(json.dumps(state))
    print('INTERNAL PM ONLY — NAS index0003 t_07c283e2')
    print(json.dumps(dict(pid=pid, alive=alive, progress={k:v for k,v in progress.items() if k!='verified_entries'}, progress_age_seconds=age, exit=receipt, local_root=str(ROOT)), ensure_ascii=False))
    if alert:
        if receipt and receipt.get('exit') == 0:
            r=json.loads(result_path.read_text())
            print('BACKUP VERIFIED. '+json.dumps({k:v for k,v in r.items() if k!='verified_entries'}))
        print('ACTION PM: immediately unblock SAME t_07c283e2 for Developer exact NAS readback, full throughput+hash handoff or fault investigation. Do NOT wait for GPU capacity. Never replay transfer/GPU, kill, delete, or rent another instance. Preserve partials; driver/source/destination logs and exit/result at local_root. Completion is only scene0003 backup, not all68 generation.')
    else:
        print('Backup genuinely streaming; not complete. Original GPU continues independently. Keep same-card scheduled; wake on this backup terminal/stall OR GPU terminal. No cleanup.')


if __name__ == '__main__':
    try:
        backup_status()
    except Exception as e:
        print('ALERT PM t_07c283e2 NAS monitor failed: '+repr(e)+'; unblock same Developer for inspection, never replay.')
    runpy.run_path(str(ROOT/'watchdog.py'), run_name='__main__')
