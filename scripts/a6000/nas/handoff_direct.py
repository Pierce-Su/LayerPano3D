"""Exact old-relay handoff. Signals only identity-checked original backup PIDs.
No GPU writes, root changes, deletion, or payload through minipc.
"""
import json,time,os,fcntl,signal
from pathlib import Path
from direct_inspect import white
from deploy_direct import W,S,pack
from remote import py

def main():
 # Read actual benchmark and key permission before modifying the old owner.
 white(pack(f'''from pathlib import Path
import json
r=Path({W!r});key=Path.home()/'.ssh/layerpano-t_07c283e2-direct0003'
assert key.stat().st_mode&0o777==0o600
assert not (r/'taskkey').exists()
for n in ['probe.json','probe2.json']:
 print(n,(r/n).read_text())
assert not (r/'owner.json').exists() and not (r/'exit.json').exists()
'''))
 # Stop receiver only after readiness. SIGTERM preserves current partial; its
 # entire unverified current file will be transferred again, never range-guessed.
 white(pack('''from pathlib import Path
import os,signal,time,json
pid=2271921
p=Path('/proc')/str(pid)/'cmdline'
if p.exists():
 fd=os.pidfd_open(pid)
 argv=p.read_bytes().replace(b'\\0',b' ').decode()
 assert argv.startswith('python3 -c """Manifest-bound binary SSH relay.') and ' receive /mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D ' in argv,'wrong receiver identity'
 signal.pidfd_send_signal(fd,signal.SIGTERM)
 for _ in range(100):
  if not p.exists() or not p.read_bytes():break
  time.sleep(.1)
 assert not p.exists() or not p.read_bytes(),'receiver still alive'
 os.close(fd)
print(json.dumps(dict(old_receiver=pid,exited=True,partial_preserved=True)))
'''))
 time.sleep(2)
 # The sender can remain blocked after the receiver has gone. Stop only the
 # precise original sender after identity+pidfd binding, never a pattern kill.
 py(pack('''from pathlib import Path
import os,signal,time,json
pid=24669;p=Path('/proc')/str(pid)/'cmdline'
if p.exists() and p.read_bytes():
 fd=os.pidfd_open(pid)
 argv=p.read_bytes().replace(b'\\0',b' ').decode()
 assert argv.startswith('python3 -c """Manifest-bound binary SSH relay.') and 'send(json.loads(zlib.decompress' in argv,'wrong sender identity'
 signal.pidfd_send_signal(fd,signal.SIGTERM)
 for _ in range(100):
  if not p.exists() or not p.read_bytes():break
  time.sleep(.1)
 assert not p.exists() or not p.read_bytes()
 os.close(fd)
print(json.dumps(dict(old_sender=pid,exited=True,gpu_driver20019_untouched=True)))
'''))
 # Original local driver must finish and release its exclusive lock.
 for _ in range(100):
  p=Path('/proc/1847033/cmdline')
  if not p.exists() or not p.read_bytes():break
  time.sleep(.1)
 assert not p.exists() or not p.read_bytes(),'local relay still alive; no new writer'
 with Path('backup-scene0003.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  old=json.loads(Path('backup-scene0003-exit.json').read_text())
  assert old['exit']!=0
  Path('direct-handoff.json').write_text(json.dumps(dict(old_relay_exited=True,old_relay_exit=old,partial_preserved=True,source_deleted=False),indent=2))
 white(pack(f'''from pathlib import Path
import subprocess,json,os
r=Path({W!r});assert not (r/'owner.json').exists()
p=Path('/proc/2271921/cmdline');assert not p.exists() or not p.read_bytes()
with (r/'driver.log').open('ab') as log:
 p=subprocess.Popen(['/usr/bin/python3','-u',str(r/'direct_pull.py'),'pull'],stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
print(json.dumps(dict(launched_pid=p.pid,argv=['/usr/bin/python3','-u',str(r/'direct_pull.py'),'pull'],root=str(r))))
'''))
if __name__=='__main__':main()
