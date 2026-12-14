"""Read-only final post-unlink diagnosis; never resumes or retries cleanup."""
import json,time
from execute628 import COMMON,source,save,E,d
code=COMMON+'''with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);installed();snapshot_check();protection=protections();kept=retained(True);ex=exports();verify_original()
 ledger=[json.loads(line) for line in (base/'deletion-ledger.jsonl').read_text().splitlines()]
 intents=[x['entry'] for x in ledger if x['action']=='intent'];deleted=[x['entry'] for x in ledger if x['action']=='deleted']
 assert intents==deleted==candidate['files'];assert all(not Path(e['source']).exists() for e in deleted)
 conflicts=[]
 for key,scene in scenes.items():
  pointer=scene/'storage-index.json'
  if not pointer.exists():continue
  ptr=json.loads(pointer.read_text());migration=c.safe(scene,ptr['migration']);assert h(migration)==ptr['equivalence_sha256']
  data=json.loads(migration.read_text());missing=[]
  for e in data['entries']:
   path=c.safe(scene,e['canonical'])
   if not path.exists():
    assert str(path) in {e['source'] for e in candidate['files']}
    missing.append(dict(canonical=e['canonical'],sha256=e['sha256'],size=e['size']))
  conflicts.append(dict(index=int(key),pointer_sha=h(pointer),migration_sha=h(migration),missing_canonical=len(missing),example=missing[:1]))
 error=None
 try:preflight()
 except Exception as exc:error=dict(type=type(exc).__name__,message=str(exc))
 assert error and 'index_0627' in error['message']
 assert not (base/'cleanup-result.json').exists() and not (base/'launch-intent.json').exists() and not (base/'launch.json').exists()
 assert not (root/'control'/('boundary-launch-'+config['launch_id']+'.json')).exists()
 budget=b.admission(root,'gs',0,plan)
 print('DIAGNOSIS='+json.dumps(dict(utc=time.time(),state=json.loads((root/'state.json').read_text()),ledger_sha=h(base/'deletion-ledger.jsonl'),intents=len(intents),deleted=len(deleted),deleted_bytes=sum(e['bytes'] for e in deleted),all_exact_absent=True,retained=kept,exports=ex,protections=protection,old_migration_conflicts=conflicts,preflight_error=error,source_shim_sha=h(base/'source-shim.py'),free_bytes=shutil.disk_usage(root).free,budget=budget,cleanup_result=False,launch_intent=False,launch=False,one_shot=False,remote_mutations=0)))
'''
x=source(code,'DIAGNOSIS=');save('DIAGNOSIS.json',x)
print(json.dumps({k:v for k,v in x.items() if k not in ('protections','retained','exports','state')},indent=2))
