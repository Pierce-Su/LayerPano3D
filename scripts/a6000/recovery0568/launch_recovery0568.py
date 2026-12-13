"""ONE authorized successor launch. Never replay this file after any interruption."""
import json,shlex
from pathlib import Path
from remote import py
from deploy_direct import pack
ROOT=Path(__file__).resolve().parent;d=json.loads((ROOT/'recovery0568-deployment-v1/deployment.json').read_text())
compat=json.loads((ROOT/'recovery0568-backup-compatibility.json').read_text());assert compat['verified']
code=f'''from pathlib import Path
import json,os,fcntl,subprocess,sys,hashlib,shlex
base=Path({d['base']!r});root=base.parent.parent;runtime=base/'runtime'
sys.path.insert(0,str(runtime/'scripts/a6000'));import fault_continuation as f;import native_batch as b;import native_pilot as n
plan=json.loads((base/'plan.json').read_text());assert b.digest(plan)=={d['identity']!r}
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert not (base/'launch.json').exists() and not (root/'control'/('fault-launch-intent-'+{d['identity']!r}+'.json')).exists()
 archive=f.read_archive(plan);f.verify_retained(plan,archive)
 assert json.loads((root/'state.json').read_text())==archive['state']
 assert not Path('/proc/32349').exists()
 assert not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
 assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=runtime,text=True).strip()=={d['commit']!r}
 assert not subprocess.check_output(['git','diff','HEAD','--binary'],cwd=runtime)
 assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=n.REPO,text=True).strip()==plan['repo_head']
 assert not subprocess.check_output(['git','diff','HEAD','--binary'],cwd=n.REPO)
 for rel,h in plan['code_sha256'].items():assert n.sha(runtime/rel)==h
 source=Path({d['source_root']!r});assert n.sha(source/'campaign_backup.py')=={d['source_new_sha']!r};assert n.sha(source/'campaign_backup.pre-fault.py')=={d['source_old_sha']!r}
 activation=json.loads((base/'source-activation.json').read_text());assert n.sha('/root/.ssh/authorized_keys')==activation['authorized_keys_sha']
 assert f.catalog(root,base/'plan.json',{d['identity']!r})['completed']==archive['state']['completed']
 for row in plan['scenes']:
  if row['index'] in plan['fault_continuation']['pending']:
   assert not Path(row['scene']).exists()
   assert n.sha(row['source'])==row['identity']['source_sha256']
 with (base/'backup-compatibility-proof.json').open('x') as proof:json.dump({compat!r},proof)
 with (base/'dispatch-preflight.json').open('x') as proof:json.dump(dict(utc=b.utc(),old_fault_preserved=True,batch_lock_available=True,no_gpu=True,code=plan['runtime_commit'],pending=plan['fault_continuation']['pending']),proof)
argv={d['argv']!r};shell='source /workspace/layerpano3d-a6000/env.sh; exec '+shlex.join(argv)
with (base/'driver.log').open('xb') as log:
 child=subprocess.Popen(['bash','-lc',shell],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True,close_fds=True)
launch=dict(pid=child.pid,argv=argv,identity={d['identity']!r},plan=str(base/'plan.json'),process_prefix={d['process_prefix']!r},exit_path={d['exit_path']!r},utc=b.utc(),predecessor_pid=32349,predecessor_exit=1)
with (base/'launch.json').open('x') as stream:json.dump(launch,stream,indent=2);stream.flush();os.fsync(stream.fileno())
print('LAUNCH='+json.dumps(launch))
'''
out=py(pack(code));launch=json.loads(next(l[7:] for l in out.splitlines() if l.startswith('LAUNCH=')))
(ROOT/'recovery0568-launch.json').write_text(json.dumps(launch,indent=2))
binding=dict(launch,observer=d['runtime']+'/scripts/a6000/observe_fault.py',launch_path=d['launch_path'],runtime_commit=d['commit'])
with (ROOT/'recovery0568-monitor.json').open('x') as stream:json.dump(binding,stream,indent=2)
print('ONE_SUCCESSOR_LAUNCHED',launch['pid'])
