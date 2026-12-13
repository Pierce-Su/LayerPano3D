import json
from pathlib import Path
from remote import py
from deploy_direct import pack
ROOT=Path(__file__).resolve().parent
CODE='''from pathlib import Path
import hashlib,json
b=Path('/workspace/outputs/layerpano3d-vvt-batch70-65255216');repo=Path('/workspace/LayerPano3D')
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
state=json.loads((b/'state.json').read_text());completed={}
for index in state['completed']:
 s=b/'LayerPano3D/photorealistic'/('index_%04d'%index)
 completed[str(index)]={str(p.relative_to(s)):h(p) for p in [s/'complete.json',*sorted(s.glob('stage_*/receipt.json'))]}
d=Path('/workspace/outputs/layerpano3d-diagnostics-t_07c283e2/observe0568-908e964-v1')
names=['result.json','started.json','job.json','exit.json','observe_0568.py','model-config.json']
paths=['gen_panodepth.py','gen_autolayering.py','gen_layerdata.py','pasd/run_layers_pasd.py','gen_traindata.py','run_layerpano.py','rendering/render_video_360.py','rendering/render_video_zigzag.py']
print('META='+json.dumps(dict(completed_controls=completed,diagnostic=dict(result_path=str(d/'result.json'),hashes={str(d/n):h(d/n) for n in names}),native_code_sha256={p:h(repo/p) for p in paths},source_module_sha=h(Path('/workspace/outputs/layerpano3d-backup-campaign-t_07c283e2-v1/campaign_backup.py')))))
'''
out=py(pack(CODE));data=json.loads(next(l[5:] for l in out.splitlines() if l.startswith('META=')))
(ROOT/'recovery0568-metadata.json').write_text(json.dumps(data,indent=2))
print('CONTROL_METADATA_SAVED',len(data['completed_controls']))
