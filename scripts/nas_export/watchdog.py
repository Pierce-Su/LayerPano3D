"""Read-only same-card watchdog; reports to PM via the configured cron route.

Never starts/retries a transfer. Only inspects this task's namespace and exact
owner PID. The PM resumes the same card, never a replacement transfer owner.
"""
import datetime as dt
import json
from pathlib import Path
import subprocess
import time

D=Path('/home/pierce/.hermes/kanban/workspaces/t_b3d7913d/export-final')
ROOT='/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D'
PROV='_provenance/local-preservation-65255216/v1-t_b3d7913d'

def load(name):
    p=D/name
    return json.loads(p.read_text()) if p.exists() else None

def main():
    now=time.time();owner=load('owner.json');progress=load('progress.json');exit=load('exit.json')
    lines=[json.loads(line) for line in (D/'progress.jsonl').read_text().splitlines()]
    remote_pid=next((e['pid'] for e in reversed(lines) if e.get('event')=='owner'),None)
    assert remote_pid is not None
    script="""import json,os
from pathlib import Path
p=Path(ROOT)/PROV
parts=list((p/'partials').glob('*.partial'))
process=Path('/proc/PID/cmdline')
alive=process.exists() and b'39ed844a952018035a9584a1207e6cc3e8c8b79f33e81e74ed5730b6129ec209' in process.read_bytes()
print(json.dumps(dict(receiver_pid=PID,receiver_alive=alive,partial_files=len(parts),task_written_bytes=sum(x.stat().st_size for x in parts),latest_mtime=max([x.stat().st_mtime for x in parts],default=0),completion_receipts=[x.name for x in p.glob('exit-*.json')],group_receipts=[x.name for x in (p/'receipts').glob('*.json')])))
""".replace('ROOT',repr(ROOT)).replace('PROV',repr(PROV)).replace('PID',str(remote_pid))
    cmd=['ssh','-o','BatchMode=yes','-o','ConnectTimeout=20','pierce@140.113.214.34','python3 -']
    r=subprocess.run(cmd,input=script,text=True,capture_output=True,timeout=80)
    remote=json.loads(r.stdout) if r.returncode==0 else dict(probe_exit=r.returncode,stderr=r.stderr[-1800:])
    previous=load('watchdog-latest.json')
    sample=dict(utc=dt.datetime.now(dt.timezone.utc).isoformat(),epoch=now,owner=owner,progress=progress,exit=exit,remote=remote)
    plan=load('frozen-plan.json');assert plan is not None
    done={e['destination'] for e in lines if e['event'] in ('published','skip')}
    groups={}
    for e in plan['files']:
        g=groups.setdefault(e['group'],dict(planned_files=0,planned_bytes=0,published_or_verified_skip_files=0,published_or_verified_skip_bytes=0))
        g['planned_files']+=1;g['planned_bytes']+=e['bytes']
        if e['destination'] in done:g['published_or_verified_skip_files']+=1;g['published_or_verified_skip_bytes']+=e['bytes']
    sample['group_progress']=groups
    sample['current_requested_file']=next((e['destination'] for e in reversed(lines) if e['event']=='need'),None)
    if previous and 'task_written_bytes' in remote and 'task_written_bytes' in previous['remote']:
        delta=remote['task_written_bytes']-previous['remote']['task_written_bytes'];seconds=now-previous['epoch']
        sample['measured_delta_bytes']=delta;sample['measured_seconds']=seconds
        sample['measured_bytes_per_second']=delta/seconds
        # Native received bytes exclude existing verified skip bytes; fixed plan
        # totals are pinned and do not imply acceptance before full SHA closure.
        need=35993878412-981284785
        if delta>0:sample['transfer_only_eta_seconds']=(need-remote['task_written_bytes'])/(delta/seconds)
    (D/'watchdog-latest.json').write_text(json.dumps(sample,sort_keys=True,indent=2)+'\n')
    with (D/'watchdog-samples.jsonl').open('a') as f:f.write(json.dumps(sample,sort_keys=True)+'\n')
    print('INTERNAL PM — SAME CARD t_b3d7913d, sole developer transfer owner; NO Vast calls, new queue, restart, cleanup or user spam.')
    print(json.dumps(sample,sort_keys=True))
    print('If t_b3d7913d is scheduled, use kanban_unblock on this SAME card to wake developer for fresh progress/exit/lock/receipt checks. Do not create a duplicate owner. On completion/HOLD wake immediately; do not infer NAS acceptance from bytes. Pause this watchdog only after final acceptance+PM review or an explicit HOLD handoff. Existing older watchdogs remain untouched.')

if __name__=='__main__':main()
