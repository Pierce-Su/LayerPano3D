"""Read-only source event-reader identity and retained controls audit."""
import json
from remote import py
from deploy_direct import pack
from deploy_campaign_backup import ROOT
review=json.loads((ROOT/'campaign-first-payload-cleanup-review.json').read_text())
code=f'''from pathlib import Path
import hashlib,json
controls={review['preserve_controls']!r}
for e in controls:
 p=Path(e['source']);assert p.stat().st_size==e['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==e['sha256']
p=Path('/proc/1650');argv=(p/'cmdline').read_bytes().replace(b'\\0',b' ').decode()
fds=[]
for n in (46,48,49,50):
 fd=p/'fd'/str(n);target=str(fd.readlink())
 info=(p/'fdinfo'/str(n)).read_text();flags=next(l.split()[1] for l in info.splitlines() if l.startswith('flags:'))
 fds.append(dict(fd=n,target=target,flags_octal=flags,access_mode=int(flags,8)&3))
print('READER='+json.dumps(dict(pid=1650,is_tensorboard='tensorboard' in argv,executable=str((p/'exe').readlink()),fds=fds,all_fds_readonly=all(f['access_mode']==0 for f in fds),retained_controls_verified=len(controls),all_controls_unchanged=True,no_signal=True,no_deletion=True)))
'''
out=py(pack(code));data=json.loads(next(l.removeprefix('READER=') for l in out.splitlines() if l.startswith('READER=')))
(ROOT/'campaign-0005-event-reader.json').write_text(json.dumps(data,indent=2))
print(json.dumps(data,indent=2))
