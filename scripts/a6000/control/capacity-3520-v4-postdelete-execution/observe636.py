"""Read-only exact run636 successor observation; no replay or signals."""
import json,time
from execute636 import R,D,E,d,plan,COMMON,source,save
launch=json.loads((E/'LAUNCHED.json').read_text())
code=COMMON+f'''import observe_fault
installed();ledger=reconciled();snapshot=observe_fault.snapshot({d['base']+'/launch.json'!r})
assert snapshot['expected_identity']==identity
assert snapshot['driver_process']['pid']=={launch['pid']}
assert json.loads((base/'launch.json').read_text())=={launch!r}
active=[]
for item in snapshot['scenes']:
 for partial in item['partials']:
  if item['scene']=='index_0568':continue
  log=Path(partial['path'])/'stdout.log'
  active.append(dict(partial,scene=item['scene'],log_bytes=log.stat().st_size if log.exists() else 0,log_tail=log.read_text(errors='replace')[-2400:] if log.exists() else ''))
models=[]
for path in Path('/proc').glob('[0-9]*/cmdline'):
 try:
  args=path.read_bytes().split(b'\\0')
  if any(a.decode(errors='replace').endswith(('run_layerpano.py','render_video_360.py','render_video_zigzag.py','gen_panodepth.py')) for a in args):models.append(dict(pid=int(path.parent.name),argv=b' '.join(args).decode(errors='replace')))
 except OSError:pass
one=root/'control'/('boundary-launch-'+config['launch_id']+'.json')
print('OBSERVED='+json.dumps(dict(utc=snapshot['utc'],state=snapshot['state'],driver=snapshot['driver_process'],exit=snapshot['driver_exit'],accounting=snapshot['campaign_accounting'],free_bytes=snapshot['free_bytes'],gpu=snapshot['gpu'],active=active,models=models,ledger=ledger,oneshot=json.loads(one.read_text()) if one.exists() else None,snapshot_sha=h(base/'snapshot.json'),source_sha=h({__import__('capacity_v2_prepare').S+'/campaign_backup.py'!r}),driver_log=(base/'driver.log').read_text()[-7000:])))
'''
x=source(code,'OBSERVED=');save('observation-'+str(time.time_ns())+'.json',x);print(json.dumps(x,indent=2))
