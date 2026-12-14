"""Raw read-only launch reconciliation even if observer identity has not advanced."""
import json,time
from execute636 import source,E,d,plan,save
code=f'''from pathlib import Path
import json,subprocess,time
base=Path({d['base']!r});root=Path({plan['output']!r});launch=json.loads((base/'launch.json').read_text());pid=launch['pid'];proc=Path('/proc')/str(pid)
paths=[root/'state.json',Path({d['exit_path']!r}),base/'launch-intent.json',root/'control'/('boundary-launch-'+{plan['offload_remote']['launch_id']!r}+'.json')]
print('RAW='+json.dumps(dict(utc=time.time(),files={{str(p):json.loads(p.read_text()) if p.exists() else None for p in paths}},pid=pid,argv=(proc/'cmdline').read_bytes().replace(b'\\0',b' ').decode() if proc.exists() else None,driver_log=(base/'driver.log').read_text()[-14000:],gpu=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,process_name,used_gpu_memory','--format=csv,noheader'],text=True))))
'''
x=source(code,'RAW=');save('raw-observation-'+str(time.time_ns())+'.json',x);print(json.dumps(x,indent=2))
