"""Read-only 0920 source/NAS/partial integrity. Does not invoke queue/query/pull."""
import json,contextlib,io
from pathlib import Path
from direct_inspect import white
from deploy_direct import pack
from deploy_campaign_backup import W,S
from remote import py
ROOT=Path(__file__).resolve().parent
code=f'''from pathlib import Path
import json,hashlib,time,os
r=Path({W!r});scene=r/'scenes/index_0920';dest=Path('/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D');entries=json.loads((scene/'manifest.json').read_text())
def h(p):
 x=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8388608),b''):x.update(b)
 return x.hexdigest()
results=[];partials=[]
for e in entries:
 p=dest/e['destination_relative']
 if p.exists():
  before=p.stat();sha=h(p);after=p.stat();results.append(dict(relative=e['destination_relative'],bytes=after.st_size,sha256=sha,match=sha==e['sha256'] and after.st_size==e['bytes'],stable=(before.st_size,before.st_mtime_ns,before.st_ino)==(after.st_size,after.st_mtime_ns,after.st_ino)))
 for q in p.parent.glob('.'+p.name+'.relay-partial-*'):
  st=q.stat();partials.append(dict(path=str(q),source=e['source'],expected_bytes=e['bytes'],bytes=st.st_size,sha256=h(q),stable=st.st_size==q.stat().st_size and st.st_mtime_ns==q.stat().st_mtime_ns))
files={{p.name:p.read_text() for p in scene.iterdir() if p.suffix=='.log' or p.name in ['owner.json','selection.json','ssh-process-0.json','ssh-process-1.json']}}
writers=[]
for p in Path('/proc').iterdir():
 if not p.name.isdigit():continue
 try:
  a=(p/'cmdline').read_bytes().replace(b'\\0',b' ').decode()
  if 'python' in a and ('campaign_backup.py worker' in a or str(scene/'direct_pull.py')+' pull' in a):writers.append(dict(pid=int(p.name),argv=a))
 except (OSError,UnicodeError):pass
acceptances=[dict(index=int(p.parent.name.split('_')[1]),sha256=h(p),data=json.loads(p.read_text())) for p in (r/'scenes').glob('*/acceptance.json')]
print('INTEGRITY='+json.dumps(dict(epoch=time.time(),files=files,results=results,partials=partials,writers=writers,acceptances=acceptances,manifest_sha256=h(scene/'manifest.json'),manifest_files=len(entries),manifest_bytes=sum(e['bytes'] for e in entries),missing_files=len(entries)-len(results),completed_files=len(results),completed_bytes=sum(e['bytes'] for e in results),complete_matches=all(x['match'] and x['stable'] for x in results))))
'''
with contextlib.redirect_stdout(io.StringIO()):raw=white(pack(code),timeout=300)
w=json.loads(next(x[10:] for x in raw.splitlines() if x.startswith('INTEGRITY=')))
with (ROOT/'run645-white-integrity.json').open('x') as f:json.dump(w,f,indent=2)
print(json.dumps({k:v for k,v in w.items() if k not in ['results','acceptances']},indent=2))
code=f'''from pathlib import Path
import json,hashlib,time
r=Path({S!r});entries=json.loads((r/'scenes/index_0920/manifest.json').read_text())
def h(p,n=None):
 x=hashlib.sha256()
 with p.open('rb') as f:
  while n is None or n>0:
   b=f.read(8388608 if n is None else min(n,8388608))
   if not b:break
   x.update(b)
   if n is not None:n-=len(b)
 return x.hexdigest()
results=[]
for e in entries:
 p=Path(e['source']);before=p.stat();sha=h(p);after=p.stat();results.append(dict(source=str(p),bytes=after.st_size,sha256=sha,match=sha==e['sha256'] and after.st_size==e['bytes'],stable=(before.st_size,before.st_mtime_ns,before.st_ino)==(after.st_size,after.st_mtime_ns,after.st_ino)))
partials={w['partials']!r}
for q in partials:
 q['source_prefix_sha256']=h(Path(q['source']),q['bytes']);q['matches_source_prefix']=q['sha256']==q['source_prefix_sha256']
print('INTEGRITY='+json.dumps(dict(epoch=time.time(),manifest=entries,results=results,partials=partials,all_source_size_sha_stable=all(x['match'] and x['stable'] for x in results))))
'''
with contextlib.redirect_stdout(io.StringIO()):raw=py(pack(code))
s=json.loads(next(x[10:] for x in raw.splitlines() if x.startswith('INTEGRITY=')))
with (ROOT/'run645-source-integrity.json').open('x') as f:json.dump(s,f,indent=2)
a=json.loads((ROOT/'run645-white-initial.json').read_text())
print(json.dumps(dict(source_files=len(s['results']),source_all_verified=s['all_source_size_sha_stable'],source_manifest_equals_NAS=s['manifest']==a['manifest'],partial_prefixes=s['partials']),indent=2))
