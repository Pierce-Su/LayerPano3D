import subprocess,shlex,json,sys
from pathlib import Path
from remote import BASE
WHITE=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=15','pierce@140.113.214.34']
def white(code, timeout=90):
 r=subprocess.run(WHITE+['/usr/bin/python3 -c '+shlex.quote(code)],text=True,capture_output=True,timeout=timeout); print(r.stdout);print(r.stderr);r.check_returncode();return r.stdout
if __name__=='__main__':
 white("""from pathlib import Path
import json
root=Path('/mnt/NAS/E3DQA_project/assets/vv_t/Matrix-3D/receipts/direct-v2')
print(json.dumps([str(p) for p in root.rglob('*') if p.suffix in ('.py','.pyz')]))
""")
 sys.path.insert(0,'/home/pierce/vast-ssh-workflow')
 import vast_ssh
 cfg=vast_ssh.configuration('/home/pierce/.config/vast-ssh/config.json')
 rows=vast_ssh.query(cfg)
 row=next(r for r in rows if r['id']==65255216 and r['actual_status']=='running')
 host,port=vast_ssh.endpoint(row)
 data=dict(instance_id=65255216,host=host,port=port,user=cfg['user'],alias='vast-instance-65255216')
 Path('direct-endpoint.json').write_text(json.dumps(data,indent=2))
 print(data)
