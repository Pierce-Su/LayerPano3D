"""Read-only bounded white snapshot; all output metadata, never bulk."""
import json
from pathlib import Path
from direct_inspect import white
from deploy_direct import W,pack
code=f'''from pathlib import Path
import json,time,datetime as dt
r=Path({W!r});result=dict(utc=dt.datetime.now(dt.timezone.utc).isoformat())
for name in ['owner.json','selection.json','exit.json','result.json','backup-acceptance.json','settings.json','ssh-process-0.json','ssh-process-1.json']:
 p=r/name
 if p.exists():
  item=json.loads(p.read_text())
  if name=='selection.json':item={{k:v for k,v in item.items() if k!='missing_indices'}}
  result[name]=item
p=r/'progress.jsonl';latest={{}}
if p.exists():
 for line in p.read_text().splitlines():
  try:
   item=json.loads(line);latest[item['stream']]={{k:v for k,v in item.items() if k!='verified_entries'}}
  except json.JSONDecodeError:pass
 result['progress_age_seconds']=time.time()-p.stat().st_mtime
result['latest_stream_progress']=latest
result['received_bytes']=sum(x.get('received_bytes',x.get('logical_bytes',0)) for x in latest.values())
for name in ['owner.json','ssh-process-0.json','ssh-process-1.json']:
 if name in result:
  pid=result[name]['pid'];p=Path('/proc')/str(pid)/'cmdline'
  result[name]['live_argv']=p.read_bytes().replace(b'\\0',b' ').decode() if p.exists() else None
old=Path('/proc/2271921/cmdline');result['old_receiver_exited']=not old.exists() or not old.read_bytes()
s=Path('/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D/photorealistic/index_0003')
result['nas_logical_bytes_including_preserved_partials']=sum(p.stat().st_size for p in s.rglob('*') if p.is_file())
migration=Path('/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D/_provenance/batch70-65255216-t_07c283e2/storage-v2')
if (migration/'result.json').exists():
 result['storage_migration']=json.loads((migration/'result.json').read_text())
 result['storage_migration']['age_seconds']=time.time()-(migration/'result.json').stat().st_mtime
 owner=json.loads((migration/'launch.json').read_text())
 pid=owner['pid'];proc=Path('/proc')/str(pid)/'cmdline'
 result['storage_migration']['live_argv']=proc.read_bytes().replace(b'\\0',b' ').decode() if proc.exists() else None
print(json.dumps(result))
'''
if __name__=='__main__':
 out=white(pack(code));data=json.loads(out.strip());Path('direct-live-snapshot.json').write_text(json.dumps(data,indent=2))
