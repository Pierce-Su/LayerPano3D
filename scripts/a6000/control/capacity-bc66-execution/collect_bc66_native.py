"""Read-only real0647 GS stdout/timing/GPU evidence; no model signal/retry."""
import json,time
from execute_bc66 import COMMON,E,source,save
code=COMMON+'''scene=Path(rows['647']['scene']);partial=list(scene.glob('.stage_7_gs.partial-*'))
assert len(partial)==1, '0647 GS advanced: inspect natural stage, do not replay'
p=partial[0];names=[x.name for x in p.iterdir() if x.is_file()]
files={name:dict(text=(p/name).read_text(),bytes=(p/name).stat().st_size) for name in names if name in ['stdout.log','time.txt','gpu.csv','job.json','launch-intent.json','disk.jsonl','disk-monitor.jsonl','exit.json']}
print('NATIVE='+json.dumps(dict(utc=time.time(),partial=str(p),files=files,names=names,gpu=subprocess.check_output(['nvidia-smi','--query-gpu=memory.used,utilization.gpu','--format=csv,noheader'],text=True))))
'''
obj=source(code,'NATIVE=');save('native0647-'+str(time.time_ns())+'.json',obj)
text=obj['files']['stdout.log']['text']
lines=text.replace('\r','\n').splitlines()
training=[line for line in lines if any(s in line.lower() for s in ('training progress','loss=','loss:', 'iteration','optimizing','saving gaussians','layer:','layer '))]
print(json.dumps(dict(utc=obj['utc'],partial=obj['partial'],log_bytes=obj['files']['stdout.log']['bytes'],gpu=obj['gpu'],files=obj['names'],training_lines=training[-30:]),indent=2))
