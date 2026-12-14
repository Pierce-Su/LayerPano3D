"""Final read-only owner/adapter/key/process and guide readback."""
import json,time
from pathlib import Path
from execute628 import R,E,d,stage,S,source,save
code=f'''from pathlib import Path
import json,hashlib,time,subprocess,fcntl
base=Path({d['base']!r});root=base.parent.parent
h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert h({S+'/campaign_backup.py'!r})==h(base/'source-shim.py')
 assert h('/root/.ssh/authorized_keys')=={stage['keys_sha']!r}
 assert not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
 guide=Path('/etc/vast-agents-guide.md')
 print('FINAL='+json.dumps(dict(utc=time.time(),active_adapter_sha=h({S+'/campaign_backup.py'!r}),keys_unchanged=True,no_gpu_writer=True,batch_lock_available=True,driver_state=json.loads((root/'state.json').read_text()),cleanup_result=(base/'cleanup-result.json').exists(),launch=(base/'launch.json').exists(),guide=guide.read_text() if guide.exists() else None)))
'''
x=source(code,'FINAL=');save('FINAL.json',x);print(json.dumps(x,indent=2))
text=(R/'audit_window626_white.py').read_text().replace('window626-white-audit.json','run628-final-white-audit.json')
exec(compile(text,str(R/'audit_window626_white.py'),'exec'),{'__file__':str(R/'audit_window626_white.py'),'__name__':'run628_final_white_readonly'})
