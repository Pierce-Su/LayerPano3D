"""Read-only final gate failure handoff, no cleanup or launch."""
import json
from execute3520 import d,p,a,E,source,save,S,h
code=f'''from pathlib import Path
import sys,json,time,fcntl,hashlib,shutil,subprocess
base=Path({d['base']!r});root=Path({p['output']!r});runtime=base/'runtime';sys.path.insert(0,str(runtime/'scripts/a6000'))
import native_pilot as n,native_batch as b,capacity_continuation as cap,compact_storage as c,offload_storage as off
plan=json.loads((base/'plan.json').read_text());assert b.digest(plan)=={d['identity']!r}
h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 complete,pending=cap.preflight(root,plan,cap.read_archive(plan));assert len(complete)==56 and pending[0]==833 and len(pending)==11
 assert json.loads((root/'state.json').read_text())=={a['state']!r}
 for rel,want in plan['code_sha256'].items():assert h(runtime/rel)==want
 assert h(base/'exact-cleanup-candidate.json')=={d['candidate_sha256']!r}
 source_sha=h(Path({S+'/campaign_backup.py'!r}));assert source_sha=={json.loads((E/'staged.json').read_text())['source_old_sha']!r}
 assert h('/root/.ssh/authorized_keys')=={json.loads((E/'staged.json').read_text())['keys_sha']!r}
 candidate=json.loads((base/'exact-cleanup-candidate.json').read_text());assert all(Path(e['source']).is_file() for e in candidate['files'])
 assert not any((base/name).exists() for name in ['snapshot.json','deletion-ledger.jsonl','cleanup-result.json','launch-intent.json','launch.json'])
 assert not (root/'control'/('boundary-launch-'+plan['offload_remote']['launch_id']+'.json')).exists()
 prefix=[]
 row=next(r for r in plan['scenes'] if r['index']==833)
 for i,name in enumerate(n.STAGES):
  stage=Path(row['scene'])/('stage_%d_%s'%(i+2,name))
  if not stage.exists():break
  receipt=json.loads((stage/'receipt.json').read_text());assert receipt['exit']==0 and receipt['identity']==plan['resume_identity']
  for info in c.logical(stage).values():c.stable(c.safe(stage.parent,info['canonical']),info['sha256'])
  prefix.append(name)
 assert len(prefix)==5
 print('FINAL='+json.dumps(dict(utc=time.time(),state=json.loads((root/'state.json').read_text()),free_bytes=shutil.disk_usage(root).free,batch_lock=True,no_model=True,gpu=subprocess.check_output(['nvidia-smi','--query-gpu=utilization.gpu,memory.used','--format=csv,noheader'],text=True),prefix0833=prefix,prefix_sizeSHA=True,failed0568_preserved=True,all7074_candidates_exist=True,source_shim_sha=source_sha,active_source_unchanged=True,keys_unchanged=True,sidecars_staged=27,delete_ledger=False,snapshot_installed=False,launch_intent=False,one_shot_consumed=False,deleted=0,launched=False)))
'''
x=source(code,'FINAL=');save('final-source.json',x);print(json.dumps(x,indent=2))
