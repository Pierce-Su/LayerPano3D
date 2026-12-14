"""Fresh read-only reconciliation for reviewed run628; no regeneration."""
import json,hashlib,contextlib,io,time
from pathlib import Path
from capacity_v2_prepare import source
R=Path(__file__).resolve().parent
O=R/'capacity-3520-v3-7200'; OLD=R/'capacity-3520-v2'; E=R/'capacity-3520-execution'
d=json.loads((O/'deployment.json').read_text()); old=json.loads((OLD/'deployment.json').read_text()); p=json.loads((O/'plan.json').read_text())
staged=json.loads((E/'staged.json').read_text()); sidecars=json.loads((E/'sidecars.json').read_text())['result']
for n,w in json.loads((O/'freeze.json').read_text()).items():assert hashlib.sha256((O/n).read_bytes()).hexdigest()==w
assert d['commit']=='d14fb5283f8533d357d7d1976913d8200733a10c'
assert d['identity']=='5a03657e0a5d4b547144881098f0e949d67443c971185b5ac8d73deb6b103433'
code=f'''from pathlib import Path
import sys,json,time,fcntl,hashlib,subprocess,shutil
base=Path({old['base']!r});root=Path({p['output']!r});sys.path.insert(0,str(base/'runtime/scripts/a6000'))
import native_batch as b,capacity_continuation as cap,offload_storage as off
h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
plan=json.loads((base/'plan.json').read_text());assert b.digest(plan)=={old['identity']!r}
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 complete,pending=cap.preflight(root,plan,cap.read_archive(plan));assert len(complete)==56 and len(pending)==11 and pending[0]==833
 for rel,want in plan['code_sha256'].items():assert h(base/'runtime'/rel)==want
 for name,want in {staged['hashes']!r}.items():assert h(base/name)==want
 from deploy_campaign_backup import S
'''
# S is controller metadata, not a module deployed on source.
from capacity_v2_prepare import S
code=code[:code.index(' from deploy_campaign_backup import S')]+f''' assert h({S+'/campaign_backup.py'!r})=={staged['source_old_sha']!r}
 assert h('/root/.ssh/authorized_keys')=={staged['keys_sha']!r}
 assert not Path({d['base']!r}).exists(),'NEW path exists; inspect NEVER replay'
 assert not any((base/n).exists() for n in ['snapshot.json','deletion-ledger.jsonl','cleanup-result.json','launch-intent.json','launch.json'])
 assert not (root/'control'/('boundary-launch-'+plan['offload_remote']['launch_id']+'.json')).exists()
 count=0
 for key,row in {sidecars!r}.items():
  scene=root/'LayerPano3D/photorealistic'/('index_%04d'%int(key))
  for name,want in row['hashes'].items():assert h(scene/'.storage'/name)==want
  record,entries=off.load_record(scene);assert record['manifest_sha256']==row['pin'];count+=1
 candidate=json.loads((base/'exact-cleanup-candidate.json').read_text());assert all(Path(e['source']).is_file() for e in candidate['files'])
 assert not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
 print('RECONCILED='+json.dumps(dict(utc=time.time(),complete=complete,pending=pending,failed=cap.read_archive(plan)['state']['failed'],free_bytes=shutil.disk_usage(root).free,sidecars=count,all7074_present=True,old_files_hash_verified=True,active_source_unchanged=True,keys_unchanged=True,newpath_absent=True,deleted=0,launched=False)))
'''
x=source(code,'RECONCILED=')
with (R/'run628-preflight.json').open('x') as f:json.dump(x,f,indent=2,sort_keys=True)
print(json.dumps(x),flush=True)
# Reuse the exact reviewed white read-only audit, changing only local exclusive output.
text=(R/'audit_window626_white.py').read_text().replace("window626-white-audit.json","run628-white-audit.json")
exec(compile(text,str(R/'audit_window626_white.py'),'exec'),{'__file__':str(R/'audit_window626_white.py'),'__name__':'run628_white_readonly'})
