"""Read-only exact successor observations; never launches/deletes/retries."""
import json,time
from execute628 import R,D,E,d,plan,COMMON,source,save
launch=json.loads((E/'LAUNCHED.json').read_text())
code=COMMON+f'''import observe_fault
installed();snapshot=observe_fault.snapshot({d['base']+'/launch.json'!r})
assert snapshot['state']['identity']==identity
assert snapshot['driver_process']['pid']=={launch['pid']}
ledger=[json.loads(line) for line in (base/'deletion-ledger.jsonl').read_text().splitlines()]
deleted=[x['entry'] for x in ledger if x['action']=='deleted']
assert deleted==candidate['files'] and len(deleted)==7074
assert all(not Path(e['source']).exists() for e in deleted)
active=[]
for item in snapshot['scenes']:
 for partial in item['partials']:
  if item['scene']=='index_0568':continue
  log=Path(partial['path'])/'stdout.log'
  active.append(dict(scene=item['scene'],**partial,log_bytes=log.stat().st_size if log.exists() else 0,log_tail=log.read_text(errors='replace')[-1800:] if log.exists() else ''))
models=[]
for path in Path('/proc').glob('[0-9]*/cmdline'):
 try:
  args=path.read_bytes().split(b'\\0')
  if any(a.decode(errors='replace').endswith(('run_layerpano.py','render_video_360.py','render_video_zigzag.py','gen_panodepth.py')) for a in args):models.append(dict(pid=int(path.parent.name),argv=b' '.join(args).decode(errors='replace')))
 except OSError:pass
print('OBSERVED='+json.dumps(dict(utc=snapshot['utc'],state=snapshot['state'],driver=snapshot['driver_process'],exit=snapshot['driver_exit'],accounting=snapshot['campaign_accounting'],free_bytes=snapshot['free_bytes'],gpu=snapshot['gpu'],active=active,models=models,deletion_readback=dict(files=len(deleted),bytes=sum(e['bytes'] for e in deleted),ledger_sha=h(base/'deletion-ledger.jsonl'),absent=True),cleanup=json.loads((base/'cleanup-result.json').read_text()),driver_log=(base/'driver.log').read_text()[-4000:])))
'''
x=source(code,'OBSERVED=');save('observation-'+str(time.time_ns())+'.json',x);print(json.dumps(x,indent=2))
