from pathlib import Path
import base64,json,subprocess
from remote_task import remote
R=Path(__file__).resolve().parent
bundle=base64.b64encode((R/'rescue.bundle').read_bytes()).decode()
code='''from pathlib import Path
import base64,subprocess,json,time,os
root=Path('/workspace/outputs/rescue-sand-0568-t_90e5c7bb')
root.mkdir()
repo=Path('/workspace/rescue-sand-0568-checkout-t_90e5c7bb')
(root/'code.bundle').write_bytes(base64.b64decode(BUNDLE))
subprocess.run(['git','clone','--shared','/workspace/LayerPano3D',str(repo)],check=True)
subprocess.run(['git','-C',str(repo),'fetch',str(root/'code.bundle'),'HEAD'],check=True)
subprocess.run(['git','-C',str(repo),'checkout','-b','rescue-sand-0568-t_90e5c7bb','FETCH_HEAD'],check=True)
cmd='source /workspace/layerpano3d-a6000/env.sh; export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1; '
with (root/'tests.log').open('x') as log:
 p=subprocess.run(['/bin/bash','-lc',cmd+'/workspace/layerpano3d-a6000/venv/bin/python -m unittest discover -s scripts/rescue0568 -v'],cwd=repo,stdout=log,stderr=subprocess.STDOUT,timeout=60)
assert p.returncode==0,(root/'tests.log').read_text()
print('TESTS', (root/'tests.log').read_text())
argv=['/bin/bash','-lc',cmd+'exec /workspace/layerpano3d-a6000/venv/bin/python scripts/rescue0568/experiment.py prepare']
with (root/'prepare.log').open('x') as log:
 p=subprocess.Popen(argv,cwd=repo,stdout=log,stderr=subprocess.STDOUT)
 job=dict(pid=p.pid,argv=argv,utc=time.time(),commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip())
 (root/'prepare-job.json').write_text(json.dumps(job,indent=2));print('START',json.dumps(job),flush=True)
 try: rc=p.wait(timeout=85)
 except subprocess.TimeoutExpired:
  print('PREPARE_STILL_RUNNING_NO_RETRY',flush=True);raise
 (root/'prepare-exit.json').write_text(json.dumps(dict(exit=rc,pid=p.pid,utc=time.time())))
 print('PREPARE_EXIT',rc)
 print((root/'prepare.log').read_text()[-3000:])
 if rc==0:print((root/'cache.json').read_text())
'''.replace('BUNDLE',repr(bundle))
remote(code,'install-prepare')
