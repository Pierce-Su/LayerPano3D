"""Read-only successor observation. Install/bind only after exact-version GO."""
import json
from pathlib import Path
import sys
import time
from nas_stream import signature
import successor as s


def observe(plan_path, binding_path):
    plan, binding = s.load(plan_path), s.load(binding_path)
    root = Path(plan['successor_root'])
    s.require(binding['plan_sha256'] == s.digest(plan_path), 'observer plan binding')
    owner = s.load(root/'queue-owner.json')
    s.require(owner['pid'] == binding['pid'], 'observer owner PID changed')
    proc = Path('/proc')/str(owner['pid'])/'cmdline'
    argv = proc.read_bytes().replace(b'\0', b' ').decode() if proc.exists() else None
    state = s.load(root/'queue-state.json')
    outcome = s.load(root/'queue-exit.json') if (root/'queue-exit.json').exists() else None
    data = dict(utc=time.time(),owner=owner,owner_argv=argv,owner_matches_binding=argv==binding['process_prefix'],
                state=state,exit=outcome,progress=[],nas_physical_bytes=0)
    if 'current' in state:
        scene = root/'scenes'/('index_%04d'%state['current'])
        attempt = scene/plan['attempt_name']
        entries = s.load(attempt/'manifest.json') if (attempt/'manifest.json').exists() else []
        log = attempt/'progress.jsonl'
        progress=[]
        if log.exists():
            for line in log.read_text().splitlines()[-5:]:
                try:progress.append(json.loads(line))
                except json.JSONDecodeError:pass  # Only an actively appended last line.
        physical = Path(plan['destination_root'])/'photorealistic'/scene.name
        data.update(progress=progress,manifest_files=len(entries),manifest_bytes=sum(e['bytes'] for e in entries),
                    nas_physical_bytes=sum(p.stat().st_size for p in physical.rglob('*') if p.is_file()),
                    scene_exit=s.load(attempt/'exit.json') if (attempt/'exit.json').exists() else None,
                    result=s.load(attempt/'result.json') if (attempt/'result.json').exists() else None,
                    acceptance=s.load(scene/'acceptance.json') if (scene/'acceptance.json').exists() else None)
    # A success exit is partial campaign success, never all-success; GPU independent.
    if outcome and outcome.get('exit')==0:
        s.require(outcome.get('all_success') is False and outcome.get('failed')==plan['failed'],
                  'terminal method-failure accounting changed')
    return data


if __name__=='__main__':
    s.require(len(sys.argv)==3,'PLAN BINDING required')
    print('SNAPSHOT='+json.dumps(observe(Path(sys.argv[1]),Path(sys.argv[2]))))
