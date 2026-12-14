"""Read-only process tree/log evidence for current owner; no lifecycle writes."""
import json,time
from pathlib import Path
from capacity_v2_prepare import source
ROOT=Path(__file__).resolve().parent
code='''from pathlib import Path
import json,subprocess,time,shutil
r=Path('/workspace/outputs/layerpano3d-vvt-batch70-65255216')
s=json.loads((r/'state.json').read_text());assert s['pid']==106935
assert s['identity']=='352032b855f2011308f237de668036cfad8da481dd5454807d4bbb7f7049f69c'
processes=[]
for p in Path('/proc').glob('[0-9]*'):
 try:
  raw=(p/'stat').read_text();ppid=int(raw[raw.rindex(')')+2:].split()[1]);argv=(p/'cmdline').read_bytes().replace(b'\\0',b' ').decode()
  processes.append(dict(pid=int(p.name),ppid=ppid,argv=argv,stat=raw))
 except (OSError,ValueError,UnicodeError):pass
ids={106935}
while True:
 expanded=ids|{p['pid'] for p in processes if p['ppid'] in ids}
 if expanded==ids:break
 ids=expanded
scene=r/'LayerPano3D/photorealistic'/('index_%04d'%s['index'])
logs=[]
for stage in scene.iterdir():
 if stage.is_dir() and (stage.name.startswith('stage_') or stage.name.startswith('.stage_')):
  p=stage/'stdout.log'
  if p.exists():
   with p.open('rb') as f:f.seek(max(0,p.stat().st_size-2200));tail=f.read().decode(errors='replace')
   logs.append(dict(path=str(p),bytes=p.stat().st_size,mtime=p.stat().st_mtime,tail=tail))
print('DETAIL='+json.dumps(dict(utc=time.time(),state=s,tree=[p for p in processes if p['pid'] in ids],logs=logs,free_bytes=shutil.disk_usage(r).free,gpu=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,process_name,used_gpu_memory','--format=csv,noheader'],text=True))))
'''
d=source(code,'DETAIL=')
p=ROOT/('transport616-detail-'+str(time.time_ns())+'.json');p.write_text(json.dumps(d,indent=2))
print('EVIDENCE',p);print(json.dumps(d,indent=2))
