"""Read-only inspection before resume; print only relay PID/argv summary."""
import json
import sys
import shlex
import subprocess
from remote import BASE
WHITE=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=15','pierce@140.113.214.34']
code="""from pathlib import Path
import json,os
found=[]
for p in Path('/proc').iterdir():
 if not p.name.isdigit() or int(p.name)==os.getpid():continue
 try:
  cmd=(p/'cmdline').read_bytes().replace(b'\\0',b' ').decode()
  if cmd.startswith('python3 -c') and 'Manifest-bound binary SSH relay.' in cmd[:130]:found.append(dict(pid=int(p.name),argv_prefix=cmd[:130]))
 except (FileNotFoundError,PermissionError,ProcessLookupError):pass
print(json.dumps(found))
"""
for name, cmd in [('source',BASE),('destination',WHITE)]:
 r=subprocess.run(cmd+['python3 -c '+shlex.quote(code)],capture_output=True,text=True,timeout=60)
 print(name,r.returncode,r.stdout,r.stderr)
 r.check_returncode()
 if '--observe' not in sys.argv:
     assert json.loads(r.stdout)==[], 'old relay still alive: no replay'
