"""Read-only campaign backup and workload evidence."""
import json
from pathlib import Path
from direct_inspect import white
from remote import py
from deploy_direct import pack
from deploy_campaign_backup import W,S,ROOT

WHITE_CODE=f'''from pathlib import Path
import json,time,shutil
root=Path({W!r})
def load(p):return json.loads(p.read_text()) if p.exists() else None
def proc(pid):
 p=Path('/proc')/str(pid)/'cmdline'
 return p.read_bytes().replace(b'\\0',b' ').decode() if p.exists() else None
state=load(root/'queue-state.json');owner=load(root/'queue-owner.json')
scene=root/'scenes'/('index_%04d'%state['current']) if state and 'current' in state else None
data=dict(owner=owner,owner_argv=proc(owner['pid']) if owner else None,state=state,exit=load(root/'queue-exit.json'),free_bytes=shutil.disk_usage(root).free,utc=time.time())
if scene:
 entries=load(scene/'manifest.json') or []
 dest=Path('/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D')
 assets=list((dest/'photorealistic'/scene.name).rglob('*'))
 logs=(scene/'progress.jsonl').read_text().splitlines() if (scene/'progress.jsonl').exists() else []
 data.update(scene=str(scene),manifest_files=len(entries),manifest_bytes=sum(e['bytes'] for e in entries),nas_physical_bytes=sum(p.stat().st_size for p in assets if p.is_file()),nas_physical_files=sum(p.is_file() for p in assets),progress=[json.loads(l) for l in logs[-4:]],scene_owner=load(scene/'owner.json'),scene_exit=load(scene/'exit.json'),result=load(scene/'result.json'),acceptance=load(scene/'acceptance.json'))
 data['scene_argv']=proc(data['scene_owner']['pid']) if data['scene_owner'] else None
 data['ssh']=[dict(receipt=load(p),live_argv=proc(load(p)['pid'])) for p in scene.glob('ssh-process-*.json')]
 data['queue_log_tail']=(root/'queue.log').read_text()[-3000:]
print('SNAPSHOT='+json.dumps(data))
'''
SOURCE_CODE=f'''from pathlib import Path
import json,subprocess,time,shutil
s=Path({S!r});b=Path('/workspace/outputs/layerpano3d-vvt-batch70-65255216')
state=json.loads((b/'state.json').read_text())
scene=b/'LayerPano3D/photorealistic'/('index_%04d'%state['index'])
def proc(pid):
 p=Path('/proc')/str(pid)/'cmdline'
 return p.read_bytes().replace(b'\\0',b' ').decode() if p.exists() else None
partials=[]
for p in scene.glob('.stage_*.partial-*'):
 job=json.loads((p/'job.json').read_text()) if (p/'job.json').exists() else None
 log=p/'stdout.log'
 partials.append(dict(path=str(p),job=job,live_argv=proc(job['pid']) if job else None,log_bytes=log.stat().st_size if log.exists() else None,log_mtime=log.stat().st_mtime if log.exists() else None,log_tail=log.read_text(errors='replace')[-1800:] if log.exists() else None))
readers=[]
for p in Path('/proc').glob('[0-9]*/cmdline'):
 try:
  text=p.read_bytes().replace(b'\\0',b' ').decode()
  if str(s/'campaign_backup.py')+' source' in text and 'python3 -c' not in text:readers.append(dict(pid=int(p.parent.name),argv=text))
 except (OSError,UnicodeError):pass
print('SNAPSHOT='+json.dumps(dict(utc=time.time(),state=state,driver_argv=proc(32349),driver_exit=json.loads((b/'compact-driver-exit.json').read_text()) if (b/'compact-driver-exit.json').exists() else None,partials=partials,readers=readers,free_bytes=shutil.disk_usage(b).free,gpu=subprocess.check_output(['nvidia-smi','--query-gpu=memory.used,utilization.gpu','--format=csv,noheader'],text=True))))
'''

def parse(out):return json.loads(next(l.removeprefix('SNAPSHOT=') for l in out.splitlines() if l.startswith('SNAPSHOT=')))
if __name__=='__main__':
 data=dict(white=parse(white(pack(WHITE_CODE))),source=parse(py(pack(SOURCE_CODE))))
 p=ROOT/'campaign-snapshot-latest.json';p.write_text(json.dumps(data,indent=2))
 print(json.dumps(data,indent=2))
