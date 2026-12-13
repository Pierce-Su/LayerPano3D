"""Fresh read-only execution evidence; no launch, delete, signal or retry."""
import json,time
from execute_capacity import COMMON,E,ROOT,d,identity,run,whiteproof
launch=json.loads((E/'LAUNCHED.json').read_text())
code=COMMON+f'''import observe_fault
snapshot=observe_fault.snapshot({d['base']+'/launch.json'!r})
assert snapshot['state']['identity']==identity
assert snapshot['driver_process']['pid']=={launch['pid']}
assert snapshot['driver_process']['argv'].startswith({launch['process_prefix']!r})
assert snapshot['driver_exit'] is None
archive=cap.read_archive(plan)
for rel,hash_ in archive['retained_controls'].items():assert h(root/rel)==hash_
import fault_continuation as fault
old=archive['plan'];fault.verify_retained(old,fault.read_archive(old))
active=[]
for item in snapshot['scenes']:
 for p in item['partials']:
  if item['scene']=='index_0568':continue
  path=Path(p['path']);log=path/'stdout.log'
  active.append(dict(scene=item['scene'],**p,log_bytes=log.stat().st_size if log.exists() else 0))
processes=[]
for p in Path('/proc').glob('[0-9]*/cmdline'):
 try:
  args=p.read_bytes().split(b'\\0')
  if any(x.decode(errors='replace').endswith(('run_layerpano.py','render_video_360.py','render_video_zigzag.py','gen_panodepth.py')) for x in args):processes.append(dict(pid=int(p.parent.name),argv=b' '.join(args).decode(errors='replace')))
 except OSError:pass
assert all(p['scene']!='index_0568' for p in active)
ledger=[json.loads(line) for line in (base/'deletion-ledger.jsonl').read_text().splitlines()]
deleted=[x['entry'] for x in ledger if x['action']=='deleted'];candidate=json.loads((base/'exact-cleanup-candidate.json').read_text())
assert deleted==candidate['files'] and len(deleted)==260
assert all(not Path(e['source']).exists() for e in deleted)
for e in candidate['preserved_payload']:off.checked(Path(e['source']),e['bytes'],e['sha256'])
assert all(h(scene/rel)==v['sha256'] for rel,v in off.load_record(scene)[0]['controls'].items())
result=dict(deletion_readback=dict(files=len(deleted),bytes=sum(e['bytes'] for e in deleted),ledger_sha=h(base/'deletion-ledger.jsonl'),absent=True,all_controls_and_four_events_rehashed=True),utc=snapshot['utc'],state=snapshot['state'],driver=snapshot['driver_process'],exit=snapshot['driver_exit'],accounting=snapshot['campaign_accounting'],free_bytes=snapshot['free_bytes'],gpu=snapshot['gpu'],active=active,models=processes,driver_log=(base/'driver.log').read_text()[-4000:],failed_tree_and_prior_controls_unchanged=True,predecessor_exit=json.loads((root/plan['predecessor_exit']).read_text()),cleanup=json.loads((base/'cleanup-result.json').read_text()),boundary_launch=json.loads((root/'control'/('boundary-launch-'+config['launch_id']+'.json')).read_text()))
print('OBSERVED='+json.dumps(result))
'''
# Numbered local evidence enables successive observations, without overwrites.
label='OBSERVED'+str(int(time.time()));code=code.replace("print('OBSERVED='", "print("+repr(label+'=')+"");result=run(code,label)
proof=whiteproof('white-after-launch-'+str(int(time.time()))+'.json')
assert proof['catalog']['identity']==identity
assert proof['white_module_sha']==json.loads((E/'white-after-activation.json').read_text())['white_module_sha']
print('VERIFIED_LIVE_SUCCESSOR_AND_ORIGINAL_WHITE',result['driver']['pid'])
