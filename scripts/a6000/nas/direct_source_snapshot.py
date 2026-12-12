from remote import py
from deploy_direct import pack,S
py(pack(f'''from pathlib import Path
import json
found=[]
for p in Path('/proc').iterdir():
 if not p.name.isdigit():continue
 try:
  argv=(p/'cmdline').read_bytes().replace(b'\\0',b' ').decode()
  if argv.startswith('/usr/bin/python3 {S}/direct_pull.py source'):
   found.append(dict(pid=int(p.name),argv=argv))
 except (FileNotFoundError,PermissionError,ProcessLookupError):pass
print(json.dumps(dict(direct_readers=found,old_relay_sender_exited=not Path('/proc/24669/cmdline').exists())))
'''))
