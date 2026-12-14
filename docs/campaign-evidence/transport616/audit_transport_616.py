"""Read-only current owner audit; no model/worker lifecycle actions."""
import json,time,sys
from pathlib import Path
from capacity_v2_prepare import source
ROOT=Path(__file__).resolve().parent
binding=json.loads((ROOT/'recovery0568-monitor.json').read_text())
code=f'''from pathlib import Path
import sys,json
sys.path.insert(0,{str(Path(binding['observer']).parent)!r})
import observe_fault
s=observe_fault.snapshot({binding['launch_path']!r})
print('AUDIT='+json.dumps(s))
'''
try:
 d=source(code,'AUDIT=')
 p=ROOT/('transport616-source-'+str(time.time_ns())+'.json');p.write_text(json.dumps(d,indent=2))
 print('EVIDENCE',p)
 print(json.dumps({k:v for k,v in d.items() if k not in ('scenes','plan')},indent=2))
 print('SCENE_SUMMARY',json.dumps([dict(scene=s.get('scene'),complete=s.get('complete'),partials=s.get('partials')) for s in d.get('scenes',[]) if s.get('partials')],indent=2))
except Exception as e:
 print('READ_ONLY_SOURCE_FAILED',type(e).__name__,str(e));sys.exit(1)
