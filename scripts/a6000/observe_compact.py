"""Read-only compact observer; old driver receipts remain historical."""
import datetime as dt
import json
from pathlib import Path
import shutil
import subprocess
ROOT=Path('/workspace/outputs/layerpano3d-vvt-batch70-65255216')
def load(p):return json.loads(p.read_text()) if p.exists() else None
def live(pid):
    try:
        p=Path('/proc')/str(pid)
        return dict(pid=pid,argv=(p/'cmdline').read_bytes().replace(b'\0',b' ').decode(),stat=(p/'stat').read_text())
    except (FileNotFoundError,ProcessLookupError):return dict(pid=pid,live=False)

def snapshot():
    compact=(ROOT/'control/compact-launch.json').exists()
    launch=load(ROOT/('control/compact-launch.json' if compact else 'control/launch.json'))
    scenes=[]
    for scene in sorted((ROOT/'LayerPano3D/photorealistic').glob('index_*')):
        stages=[]
        for stage in sorted(scene.glob('stage_*')):
            receipt=load(stage/'receipt.json')
            if receipt:stages.append(dict(stage=stage.name,receipt={k:v for k,v in receipt.items() if k not in ('files','inputs')},storage_index=load(scene/'storage-index.json')))
        partials=[]
        for p in sorted(scene.glob('.*partial-*')):
            job=load(p/'job.json');log=p/'stdout.log'
            partials.append(dict(path=str(p),job=job,process=live(job['pid']) if job else None,
               log_tail=log.read_text(errors='replace')[-2500:] if log.exists() else '',warning=load(p/'warning.json'),exit=load(p/'exit.json')))
        scenes.append(dict(scene=scene.name,complete=load(scene/'complete.json'),stages=stages,partials=partials))
    return dict(utc=dt.datetime.now(dt.timezone.utc).isoformat(),state=load(ROOT/'state.json'),launch=launch,
      driver_process=live(launch['pid']) if launch else None,driver_exit=load(ROOT/('compact-driver-exit.json' if compact else 'driver-exit.json')),
      historical_driver_exit=load(ROOT/'driver-exit.json'),free_bytes=shutil.disk_usage(ROOT).free,scenes=scenes,
      gpu=subprocess.check_output(['nvidia-smi','--query-gpu=memory.used,utilization.gpu','--format=csv,noheader'],text=True),
      driver_expected_argv_prefix=('python -u /workspace/LayerPano3D/scripts/a6000/native_compact.py ' if compact else 'python -u /workspace/outputs/layerpano3d-vvt-batch70-65255216/control/run.py '))
if __name__=='__main__':print(json.dumps(snapshot(),indent=2))
