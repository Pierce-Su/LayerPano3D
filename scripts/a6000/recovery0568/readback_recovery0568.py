"""Independent exact successor + original white owner readback, no replay."""
import json
from pathlib import Path
from remote import py
from deploy_direct import pack
from direct_inspect import white
from activate_recovery0568_source import WHITE_CODE,parse
ROOT=Path(__file__).resolve().parent;d=json.loads((ROOT/'recovery0568-deployment-v1/deployment.json').read_text())
CODE=f'''from pathlib import Path
import json,subprocess,sys,shutil,hashlib
base=Path({d['base']!r});root=base.parent.parent;sys.path.insert(0,str(base/'runtime/scripts/a6000'))
import fault_continuation as f;import native_pilot as n
launch=json.loads((base/'launch.json').read_text());state=json.loads((root/'state.json').read_text())
def proc(pid):
 p=Path('/proc')/str(pid)/'cmdline'
 return p.read_bytes().replace(b'\\0',b' ').decode() if p.exists() else None
scene=root/'LayerPano3D/photorealistic'/('index_%04d'%state['index'])
partials=[]
for p in scene.glob('.stage_*.partial-*'):
 job=f.load(p/'job.json') if (p/'job.json').exists() else None;log=p/'stdout.log'
 partials.append(dict(path=str(p),job=job,argv=proc(job['pid']) if job else None,log_bytes=log.stat().st_size if log.exists() else None,log_tail=log.read_text(errors='replace')[-3000:] if log.exists() else None,prepared=f.load(p/'prepared.json') if (p/'prepared.json').exists() else None))
archive=f.load(base/'archive.json');failed=root/'LayerPano3D/photorealistic/index_0568'
original_exit=f.load(root/'compact-driver-exit.json');old_plan_sha=n.sha(root/'control/compact-plan.json')
print('LIVE='+json.dumps(dict(launch=launch,owner_argv=proc(launch['pid']),state=state,exit=f.load(Path(launch['exit_path'])) if Path(launch['exit_path']).exists() else None,partials=partials,original_exit=original_exit,original_plan_sha=old_plan_sha,historical0568_unchanged=n.inventory(failed)==archive['failed_files'],free_bytes=shutil.disk_usage(root).free,gpu=subprocess.check_output(['nvidia-smi','--query-gpu=memory.used,utilization.gpu','--format=csv,noheader'],text=True),source_catalog=f.catalog(root,base/'plan.json',launch['identity']),source_shim_sha=n.sha(Path({d['source_root']!r})/'campaign_backup.py'),utc=__import__('time').time())))
'''
if __name__=='__main__':
 source=parse(py(pack(CODE)),'LIVE=');white_data=parse(white(pack(WHITE_CODE)),'WHITE=')
 data=dict(source=source,white=white_data)
 (ROOT/'recovery0568-live.json').write_text(json.dumps(data,indent=2))
 assert source['owner_argv'].startswith(d['process_prefix']),source['owner_argv']
 assert source['state']['identity']==d['identity'];assert source['historical0568_unchanged']
 assert white_data['catalog']['identity']==d['identity'] and white_data['owner']['pid']==3244935
 assert 568 not in white_data['catalog']['completed']
 print(json.dumps(dict(pid=source['launch']['pid'],state=source['state'],exit=source['exit'],free_bytes=source['free_bytes'],gpu=source['gpu'],white_pid=white_data['owner']['pid'],backup_compatible=True),indent=2))
