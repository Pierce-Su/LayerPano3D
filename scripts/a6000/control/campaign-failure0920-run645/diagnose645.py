"""Read-only original campaign worker failure inspection. No retry or mutation."""
import json
from pathlib import Path
from direct_inspect import white
from deploy_direct import pack
from deploy_campaign_backup import W
from remote import py
ROOT=Path(__file__).resolve().parent
WHITE_CODE=f'''from pathlib import Path
import json,time,hashlib,os
r=Path({W!r})
def read(p):
 if not p.exists():return None
 if p.suffix=='.json':return json.loads(p.read_text())
 return p.read_bytes()[-24000:].decode(errors='replace')
o=read(r/'queue-owner.json');pid=o['pid'];p=Path('/proc')/str(pid)
s=read(r/'queue-state.json');index=s.get('current');scene=r/'scenes'/('index_%04d'%index)
files={{str(x.relative_to(r)):read(x) for x in [r/'queue-exit.json',r/'queue.log',r/'catalog-stderr.log',scene/'exit.json',scene/'result.json',scene/'driver.log',scene/'settings.json',scene/'acceptance.json']}}
manifest=read(scene/'manifest.json')
listing=[dict(path=str(x.relative_to(scene)),size=x.stat().st_size) for x in scene.rglob('*') if x.is_file()]
print('DIAG='+json.dumps(dict(epoch=time.time(),owner=o,alive=p.exists(),argv=(p/'cmdline').read_bytes().replace(b'\\0',b' ').decode() if (p/'cmdline').exists() else None,state=s,files=files,scene_listing=listing,manifest=manifest,code_sha256={{n:hashlib.sha256((r/n).read_bytes()).hexdigest() for n in ['campaign_backup.py','direct_pull.py','nas_stream.py']}},disk=os.statvfs(r).f_bavail*os.statvfs(r).f_frsize)))
'''
SOURCE_CODE='''from pathlib import Path
import json,time,subprocess,shutil
r=Path('/workspace/outputs/layerpano3d-vvt-batch70-65255216');s=json.loads((r/'state.json').read_text())
procs=[]
for p in Path('/proc').iterdir():
 if not p.name.isdigit():continue
 try:
  a=(p/'cmdline').read_bytes().replace(b'\\0',b' ').decode()
  if any(x in a for x in ['native_compact.py','run_layerpano.py','inference_pasd','stage4','upscale','diffusion_pano.py']) and 'python3 -c' not in a:procs.append(dict(pid=int(p.name),argv=a))
 except (OSError,UnicodeError):pass
print('DIAG='+json.dumps(dict(epoch=time.time(),state=s,free_bytes=shutil.disk_usage(r).free,processes=procs,gpu=subprocess.run(['nvidia-smi','--query-compute-apps=pid,process_name,used_memory','--format=csv,noheader'],capture_output=True,text=True).stdout)))
'''
def collect(name,raw):
 d=json.loads(next(x[5:] for x in raw.splitlines() if x.startswith('DIAG=')))
 p=ROOT/('run645-'+name+'.json')
 with p.open('x') as f:json.dump(d,f,indent=2)
 print('SAVED',p)
if __name__=='__main__':
 collect('white-initial',white(pack(WHITE_CODE),timeout=180))
 collect('source-initial',py(pack(SOURCE_CODE)))
