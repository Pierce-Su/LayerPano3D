"""Readback durable relay progress plus NAS logical bytes; no writes to endpoints."""
import datetime as dt
import json
from pathlib import Path
import subprocess
import time
from backup_scene0003 import ROOT, WHITE, DEST

launch=json.loads((ROOT/'backup-scene0003-launch.json').read_text())
records=[json.loads(x) for x in (ROOT/'backup-scene0003-progress.jsonl').read_text().splitlines()]
last=records[-1] if records else {}
first=records[0] if records else {}
window=last.get('monotonic',0)-first.get('monotonic',0)
rate=(last.get('received_bytes',0)-first.get('received_bytes',0))/window if window>0 else None
r=subprocess.run(WHITE+['du -sb '+DEST+'/photorealistic/index_0003'],text=True,capture_output=True,timeout=30)
r.check_returncode()
pid=launch['pid']
report=dict(utc=dt.datetime.now(dt.timezone.utc).isoformat(),pid=pid,process_argv=(Path('/proc')/str(pid)/'cmdline').read_bytes().replace(b'\0',b' ').decode(),driver_uptime_seconds=time.monotonic()-launch['started_monotonic'],last_progress=last,expected_files=launch['files'],expected_logical_bytes=launch['logical_bytes'],nas_scene_du_logical_bytes=int(r.stdout.split()[0]),window_seconds=window,window_bytes_per_second=rate,window_decimal_MB_per_second=rate/1e6 if rate else None,estimated_remaining_minutes=(launch['logical_bytes']-last.get('received_bytes',0))/rate/60 if rate else None,estimate_not_complete_scene_throughput=True,exit_receipt_exists=(ROOT/'backup-scene0003-exit.json').exists(),cleanup_performed=False)
observation=max((ROOT/'observations').glob('*.json'),key=lambda p:p.name)
gpu=json.loads(observation.read_text())
report['gpu_snapshot']={k:gpu[k] for k in ('utc','state','free_bytes','gpu','driver_exit','driver_process')}
(ROOT/'backup-live-snapshot.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
