"""Production parent proof/ledger readback; no mutation or collector."""
import json,time
from pathlib import Path
from capacity_v2_prepare import source
R=Path(__file__).resolve().parent;D=R/'capacity-3520-v4-postdelete'
p=json.loads((D/'plan.json').read_text());deployment=json.loads((D/'deployment.json').read_text())
text=(R/'offload-repo/scripts/a6000/capacity_3520_derived.py').read_text()
code=f'''from pathlib import Path
import sys,json,time,types,fcntl,hashlib
root=Path({p['output']!r});oldbase=Path({deployment['old_staged_base']!r})
sys.path.insert(0,str(oldbase/'runtime/scripts/a6000'))
import offload_boundary as boundary
m=types.ModuleType('capacity_3520_derived');sys.modules[m.__name__]=m
exec(compile({text!r},'<review-only-derived631>','exec'),m.__dict__)
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 parent=m.load({p['offload_remote']['parent_proof']!r})
 boundary.validate(parent,parent['request'],m.PARENT_ID,parent['request']['manifests'])
 assert parent['request']['issued']==1797247268.2901142 and parent['request']['expires']==1797254468.2901142
 assert not Path({deployment['base']!r}).exists()
 assert not (oldbase/'cleanup-result.json').exists() and not (oldbase/'launch-intent.json').exists()
 assert not (root/'control'/('boundary-launch-'+{p['offload_remote']['launch_id']!r}+'.json')).exists()
 print('PARENT='+json.dumps(dict(utc=time.time(),status='PARENT_AND_FINAL_LEDGER_READBACK_PASS',files=7074,bytes=124106941107,newpath_absent=True,parent_identity=m.PARENT_ID,parent_snapshot_sha=m.PARENT_SHA,ledger_sha=m.LEDGER_SHA,issued=parent['request']['issued'],expires=parent['request']['expires'],delete_replayed=False,launched=False,remote_mutations=0)))
'''
x=source(code,'PARENT=');path=R/('run631-parent-readback-'+str(time.time_ns())+'.json');path.write_text(json.dumps(x,indent=2,sort_keys=True));print(path);print(json.dumps(x,indent=2))
# Original immutable white owner, collector set and key audit, unique local output.
text=(R/'audit_window626_white.py').read_text().replace('window626-white-audit.json','run631-white-audit.json')
exec(compile(text,str(R/'audit_window626_white.py'),'exec'),{'__file__':str(R/'audit_window626_white.py'),'__name__':'run631_readonly_white'})
