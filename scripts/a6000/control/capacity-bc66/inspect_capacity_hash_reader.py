"""Inspect possible read-only audit left behind by local tool timeout."""
from direct_inspect import white
from deploy_direct import pack
white(pack(r'''from pathlib import Path
import json
rows=[]
for p in Path('/proc').glob('[0-9]*/cmdline'):
 try:
  args=p.read_bytes().split(b'\0')
  if any(x in (b'/usr/bin/python3',b'python3') for x in args) and any(b'fresh full sizeSHA; review snapshot only' in x for x in args):rows.append(dict(pid=int(p.parent.name),argv_prefix=[x.decode(errors='replace')[:120] for x in args[:2]]))
 except OSError:pass
print(json.dumps(dict(audit_readers=rows)))
'''))
