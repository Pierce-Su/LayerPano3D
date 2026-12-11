import subprocess,json,time
from pathlib import Path
r=Path('/workspace/layerpano3d-a6000');results=[]
for name in ['gpu','knn','raster','attention','solver','imports']:
 t=time.time();p=subprocess.run(['python',str(Path(__file__).with_name('smoke_a6000.py')),name],cwd='/workspace/LayerPano3D',stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
 (r/('smoke-'+name+'.log')).write_text(p.stdout)
 results.append({'test':name,'exit':p.returncode,'seconds':time.time()-t,'log':str(r/('smoke-'+name+'.log'))})
 (r/'smoke-results.json').write_text(json.dumps(results,indent=2));print(name,p.returncode,p.stdout[-2000:],flush=True)
raise SystemExit(int(any(x['exit'] for x in results)))
