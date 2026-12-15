from pathlib import Path
import json,base64,shlex,subprocess,hashlib,sys
from remote_task import BASE
R=Path(__file__).resolve().parent
names=sys.argv[1:]
code="from pathlib import Path;import json,base64,hashlib;root=Path('/workspace/outputs/rescue-sand-0568-t_90e5c7bb');print('DATA='+json.dumps({n:dict(data=base64.b64encode((root/n).read_bytes()).decode(),sha=hashlib.sha256((root/n).read_bytes()).hexdigest()) for n in "+repr(names)+"}))"
p=subprocess.run(BASE+['python3 -c '+shlex.quote(code)],capture_output=True,text=True,timeout=145)
p.check_returncode()
data=json.loads(next(l[5:] for l in p.stdout.splitlines() if l.startswith('DATA=')))
for n,v in data.items():
 b=base64.b64decode(v['data']);assert hashlib.sha256(b).hexdigest()==v['sha']
 dest=R/'artifacts'/n;dest.parent.mkdir(parents=True,exist_ok=True)
 if dest.exists():assert dest.read_bytes()==b
 else:dest.write_bytes(b)
 print(n,len(b),v['sha'])
