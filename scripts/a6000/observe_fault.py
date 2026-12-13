"""Read-only successor observer; original exits remain historical, not active."""
import json
from pathlib import Path
import sys
import native_batch as b
import observe_compact as original


def snapshot(launch_path):
    launch = original.load(Path(launch_path))
    plan = original.load(Path(launch['plan']))
    if b.digest(plan) != launch['identity']:
        raise RuntimeError('Observer successor binding changed')
    data=original.snapshot()
    data.update(launch=launch,driver_process=original.live(launch['pid']),
                driver_exit=original.load(Path(launch['exit_path'])),
                historical_compact_exit=data['driver_exit'],
                driver_expected_argv_prefix=launch['process_prefix'],
                expected_identity=launch['identity'])
    state=data.get('state') or {}
    if state.get('identity') != launch['identity']:
        raise RuntimeError('Observer active state identity mismatch')
    completed=state['completed'];failed=state['failed'];pending=state['pending']
    if len(set(completed)|{f['index'] for f in failed}|set(pending)) != 68:
        raise RuntimeError('Observer partition mismatch')
    data['campaign_accounting']=dict(total=68,completed=len(completed),failed=failed,pending=len(pending),
                                      all_success=False,predecessor=plan['resume_identity'])
    return data

if __name__=='__main__':print(json.dumps(snapshot(sys.argv[1]),indent=2))
