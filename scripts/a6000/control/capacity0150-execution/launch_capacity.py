"""ONE PM955 capacity launch. NEVER replay; observe launch/exit after ambiguity."""
import json,shlex
from pathlib import Path
from execute_capacity import COMMON,E,ROOT,d,identity,run,save,whiteproof
assert json.loads((E/'compatibility.json').read_text())['verified']
assert json.loads((E/'CLEANED.json').read_text())['files_deleted']==260
argv=d['argv'];prefix=' '.join(argv)+' '
code=COMMON+f'''installed()
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert not (base/'launch.json').exists() and not Path({d['exit_path']!r}).exists()
 assert not (root/'control'/('boundary-launch-'+config['launch_id']+'.json')).exists()
 archive=cap.read_archive(plan);complete,pending=cap.preflight(root,plan,archive);export();protect()
 assert json.loads((base/'cleanup-result.json').read_text())['files_deleted']==260
 candidate=json.loads((base/'exact-cleanup-candidate.json').read_text())
 assert all(not Path(e['source']).exists() for e in candidate['files'])
 for row in plan['scenes']:assert n.sha(row['source'])==row['identity']['source_sha256']
 budget=b.admission(root,'gs',0,plan)
 assert not (root/'control/pause-request.json').exists()
 argv={argv!r};shell='source /workspace/layerpano3d-a6000/env.sh; exec '+__import__('shlex').join(argv)
 with (base/'launch-intent.json').open('x') as f:json.dump(dict(identity=identity,utc=b.utc(),budget=budget,argv=argv),f);f.flush();os.fsync(f.fileno())
 # Durable intent prevents replay; release before child acquires the same lock.
 fcntl.flock(lock,fcntl.LOCK_UN)
 with (base/'driver.log').open('xb') as log:
  child=subprocess.Popen(['bash','-lc',shell],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True,close_fds=True)
 launch=dict(pid=child.pid,argv=argv,identity=identity,plan=str(base/'plan.json'),process_prefix={prefix!r},exit_path={d['exit_path']!r},utc=b.utc(),predecessor_pid=88778,predecessor_exit=75)
 with (base/'launch.json').open('x') as f:json.dump(launch,f,indent=2);f.flush();os.fsync(f.fileno())
 print('LAUNCHED='+json.dumps(launch))
'''
launch=run(code,'LAUNCHED')
binding=dict(launch,observer=d['runtime']+'/scripts/a6000/observe_fault.py',launch_path=d['base']+'/launch.json',runtime_commit=d['commit'])
p=ROOT/'recovery0568-monitor.json';save('watchdog-binding-before.json',json.loads(p.read_text()));save('watchdog-binding.json',binding)
# Atomic existing binding update; sole existing cron entrypoint remains unchanged.
tmp=ROOT/'capacity-watchdog-binding.new.json';tmp.write_text(json.dumps(binding,indent=2));tmp.replace(p)
print('BOUND_EXISTING_WATCHDOG',launch['pid'])
