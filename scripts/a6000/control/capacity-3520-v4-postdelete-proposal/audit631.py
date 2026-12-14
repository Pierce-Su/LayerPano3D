"""Read-only source audit of proposed interpretation; no install/delete/launch."""
import json,time
from pathlib import Path
from execute628 import COMMON,source
R=Path(__file__).resolve().parent
text=(R/'offload-repo/scripts/a6000/serial_capacity.py').read_text()
code=COMMON+f'''import serial_capacity as serial
exec(compile({text!r},'<review-only-serial631>','exec'),serial.__dict__)
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 installed();snapshot_check();protection=protections();kept=retained(True);ex=exports();verify_original()
 ledger=[json.loads(line) for line in (base/'deletion-ledger.jsonl').read_text().splitlines()]
 intents=[x['entry'] for x in ledger if x['action']=='intent'];deleted=[x['entry'] for x in ledger if x['action']=='deleted']
 assert intents==deleted==candidate['files'];assert all(not Path(e['source']).exists() for e in deleted)
 complete,pending=preflight()
 for name in ('cleanup-result.json','launch-intent.json','launch.json'):assert not (base/name).exists()
 assert not (root/'control'/('boundary-launch-'+config['launch_id']+'.json')).exists()
 print('AUDIT='+json.dumps(dict(utc=time.time(),state=json.loads((root/'state.json').read_text()),ledger_sha=h(base/'deletion-ledger.jsonl'),intents=len(intents),deleted=len(deleted),all_exact_absent=True,retained=kept,exports=ex,protections=protection,preflight='PASS with proposed serial module in memory only',source_shim_sha=h(base/'source-shim.py'),free_bytes=shutil.disk_usage(root).free,budget=b.admission(root,'gs',0,plan),snapshot_sha=h(base/'snapshot.json'),complete=complete,pending=pending,remote_mutations=0)))
'''
x=source(code,'AUDIT=')
p=R/('run631-source-audit-'+str(time.time_ns())+'.json');p.write_text(json.dumps(x,indent=2,sort_keys=True))
print(p);print(json.dumps({k:v for k,v in x.items() if k not in ('protections','retained','exports','state')},indent=2))
