"""Detached launcher: capture actual driver OS exit, then signal completion event."""
import os
import subprocess
import sys
from pathlib import Path
import full_rescue as f

log=Path('/workspace/rescue-sand-mountain-full-0568-t_118fbaaf.log')
receipt=Path('/workspace/rescue-sand-mountain-full-0568-t_118fbaaf-launch.json')
assert not log.exists() and not receipt.exists(), 'Refuse duplicate launch'
with log.open('x') as out:
    child=subprocess.Popen([sys.executable,str(Path(__file__).with_name('full_rescue.py')),'--execute'],stdout=out,stderr=subprocess.STDOUT)
    f.b.save(receipt,dict(launcher_pid=os.getpid(),driver_pid=child.pid,utc=f.utc(),log=str(log),status='running'))
    rc=child.wait()
f.b.save(receipt,dict(launcher_pid=os.getpid(),driver_pid=child.pid,utc=f.utc(),log=str(log),status='exited',actual_driver_os_exit=rc))
subprocess.run(['tmux','wait-for','-S',f.EVENT],check=False)
sys.exit(rc)
