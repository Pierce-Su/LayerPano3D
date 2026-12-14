import json,hashlib,zipfile,subprocess
from pathlib import Path
R=Path(__file__).resolve().parent;E=R/'capacity-3520-v4-postdelete-execution';P=R/'offload-repo/scripts/a6000/control/capacity-3520-v4-postdelete-execution'
h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
inv=json.loads((P/'inventory.json').read_text())
for name,v in inv.items():assert (P/name).stat().st_size==v['bytes'] and h(P/name)==v['sha256']
with zipfile.ZipFile(R/'run636-actual-continuation.zip') as z:assert z.testzip() is None;count=len(z.namelist())
last=json.loads(sorted(E.glob('observation-*.json'),key=lambda q:q.stat().st_mtime)[-1].read_text())
assert last['driver']['pid']==135203 and last['exit'] is None
binding=json.loads((R/'recovery0568-monitor.json').read_text());assert binding['identity']==last['state']['identity'] and binding['pid']==135203
head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=R/'offload-repo',text=True).strip();remote=subprocess.check_output(['git','ls-remote','origin','refs/heads/capacity3520-7200-t_07c283e2'],cwd=R/'offload-repo',text=True).split()[0];assert head==remote
print(json.dumps(dict(inventory_files=len(inv),zip_files=count,zip_crc='PASS',head=head,remote_exact=True,binding_verified=True,observation_utc=last['utc'],completed=len(last['state']['completed']),pending=len(last['state']['pending']),failed=last['state']['failed'],stage=last['state']['stage'],index=last['state']['index'],free_bytes=last['free_bytes'],gpu=last['gpu'],models=last['models'],active=[dict(scene=a['scene'],log_bytes=a['log_bytes'],log_tail=a['log_tail'][-600:]) for a in last['active']]),indent=2))
