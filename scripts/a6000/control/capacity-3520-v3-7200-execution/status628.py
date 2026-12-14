"""Read-only precise current ledger progress; no locks/signals/retries."""
import json,time
from execute628 import source,d,E,save
code=f'''from pathlib import Path
import json,time,shutil
base=Path({d['base']!r});root=base.parent.parent
ledger=base/'deletion-ledger.jsonl';rows=[]
if ledger.exists():
 lines=ledger.read_text().splitlines()
 for line in lines:
  try:rows.append(json.loads(line))
  except json.JSONDecodeError:pass
last=rows[-1] if rows else None
print('STATUS='+json.dumps(dict(utc=time.time(),state=json.loads((root/'state.json').read_text()),ledger_exists=ledger.exists(),intents=sum(r['action']=='intent' for r in rows),deleted=sum(r['action']=='deleted' for r in rows),deleted_bytes=sum(r['entry']['bytes'] for r in rows if r['action']=='deleted'),last_action=last['action'] if last else None,last_utc=last['utc'] if last else None,cleanup_exists=(base/'cleanup-result.json').exists(),launch_intent=(base/'launch-intent.json').exists(),launch=(base/'launch.json').exists(),free_bytes=shutil.disk_usage(root).free)))
'''
x=source(code,'STATUS=');save('status-'+str(time.time_ns())+'.json',x);print(json.dumps(x,indent=2))
