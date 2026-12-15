"""Single authorized manual-assisted 0568 downstream run. No reroll/resume/deletion.
Uses existing author's downstream commands, parameters and validators. No model
or segmentation inference before layerdata. Original native failure stays failed.
"""
import argparse
import datetime as dt
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'a6000'))
import native_pilot as n
import native_batch as b
import experiment as e

CHECKOUT=Path(__file__).resolve().parents[2]
ROOT=Path('/workspace/outputs/rescue-sand-mountain-full-0568-t_118fbaaf')
PARENT=Path('/workspace/outputs/rescue-sand-mountain-0568-t_96fe6f92')
STAGES=('layerdata','sr','traindata','gs','render360','renderzigzag')
EVENT='rescue-sand-mountain-full-0568-t_118fbaaf-finished'
GROWTH={s:g*n.GIB for s,g in zip(STAGES,(4,4,24,16,2,2))}


def utc(): return dt.datetime.now(dt.timezone.utc).isoformat()


def commands(stage):
    cmd=n.commands(ROOT/'data',e.RGB,'outdoor')[n.STAGES.index(stage)]
    if stage.startswith('render'):
        cmd+=['--input_ply',str(final_ply(ROOT/'data/scene'))]
    return cmd


def final_ply(scene):
    found={int(p.stem.removeprefix('gsplat_layer')):p for p in scene.glob('gsplat_layer*.ply')}
    if not found: raise RuntimeError('No actual final cumulative GS')
    return found[max(found)]


def cached_inputs():
    result={'rgb.png':e.RGB,'depth.npy':e.PANO/'depth.npy','depth_pred.png':e.PARTIAL/'depth_pred.png'}
    for i in range(2):
        for suffix in ('_mask.png','_mask_smooth.png'):
            rel=f'layer{i}/layer{i}{suffix}'
            result[rel]=PARENT/'native'/rel
    return result


def preflight():
    native=e.guard()
    assert not ROOT.exists(), 'One-shot namespace collision: inspect existing job, never replay'
    assert not subprocess.check_output(['git','diff','HEAD','--binary'],cwd=CHECKOUT)
    source=json.loads((PARENT/'start.json').read_text())
    for p,v in source['source_receipt'].items(): assert e.sha(p)==v['sha256']
    assert e.inventory(e.SCENE)==json.loads((e.ROOT/'prepare-start.json').read_text())['historical_before']
    import numpy as np
    from PIL import Image
    raws=[]
    for i,name in enumerate(('sand','mountain')):
        raw=np.array(Image.open(PARENT/'native'/f'layer{i}/layer{i}_mask.png'))>0
        assert np.array_equal(raw,np.array(Image.open(PARENT/(name+'-raw.png')))>0)
        assert e.sha(PARENT/'native'/f'layer{i}/layer{i}_mask_smooth.png')==e.sha(PARENT/(name+'-smooth.png'))
        raws.append(raw)
    assert [int(x.sum()) for x in raws]==[451227,353516] and not (raws[0]&raws[1]).any()
    for p in cached_inputs().values(): assert p.is_file()
    assert (CHECKOUT/'checkpoints').is_dir()
    assert e.sha(CHECKOUT/'gen_autolayering.py')==e.NATIVE_SHA
    for rel in ('gen_layerdata.py','pasd/run_layers_pasd.py','gen_traindata.py','run_layerpano.py',
                'LayerPano.py','rendering/render_video_360.py','rendering/render_video_zigzag.py'):
        assert e.sha(CHECKOUT/rel)==e.sha(e.PRODUCTION/rel), 'Author/runtime source mismatch: '+rel
    assert shutil.disk_usage('/workspace').free > sum(GROWTH.values())+b.RESERVE_BYTES
    import torch
    assert torch.cuda.is_available()
    assert float((torch.tensor([2.],device='cuda')*3).cpu()[0])==6.
    return dict(utc=utc(),native_sha=e.sha(native),free_bytes=shutil.disk_usage('/workspace').free,
                reserve_bytes=b.RESERVE_BYTES,stage_growth_bytes=GROWTH,
                checkpoint_manifest_sha=e.sha('/workspace/layerpano3d-a6000/weights-manifest.json'),
                source_inputs={k:dict(uri='vast://65255216'+str(v),sha256=e.sha(v),bytes=v.stat().st_size) for k,v in cached_inputs().items()},
                stage3='Frozen native-tail raw/smooth reused by explicit I/O adapter; NOT full stage3 success receipt',
                source_stage2='Cached original panodepth and depth_pred unchanged; not regenerated',
                native_stage6='Author traindata intrinsically estimates SR-input base depth and inpaints layered depth; no upstream stage2 rerun, no injected semantic depth planes',
                provenance='manual-assisted rescue, sand filter exception + AGENT_MANUAL partial cliffs; original native0568 remains method_failed',
                torch_version=torch.__version__,python=sys.executable,
                commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=CHECKOUT,text=True).strip())


def main(execute=False):
    lock=(e.BATCH/'.batch.lock').open('r')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    info=preflight()
    if not execute:
        print(json.dumps(info,indent=2)); return 0
    before={str(p):e.inventory(p) for p in (PARENT,e.ROOT,e.SCENE)}
    ROOT.mkdir(); data=ROOT/'data'; layering=data/'layering';layering.mkdir(parents=True)
    b.save(ROOT/'source-adapter.json',info)
    b.save(ROOT/'protected-before.json',before)
    # Copy only 4 tiny masks: downstream recomputes smooth, never write through
    # links to frozen parent. RGB/depth remain read-only references.
    for rel,src in cached_inputs().items():
        dest=layering/rel;dest.parent.mkdir(parents=True,exist_ok=True)
        if rel.startswith('layer'): shutil.copy2(src,dest)
        else: dest.symlink_to(src)
    state=dict(pid=os.getpid(),started_utc=utc(),status='running',completed=[],provenance=info['provenance'])
    code=1
    try:
        for stage in STAGES:
            free=shutil.disk_usage(ROOT).free
            if free < GROWTH[stage]+b.RESERVE_BYTES:
                raise RuntimeError(f'Space precondition failed at {stage}: free={free}; preserve all')
            logdir=ROOT/'logs'/stage;logdir.mkdir(parents=True)
            state.update(stage=stage,updated_utc=utc());b.save(ROOT/'state.json',state)
            cmd=commands(stage)
            env=dict(os.environ,HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_DATASETS_OFFLINE='1',
                     PYTHONDONTWRITEBYTECODE='1')
            start=time.monotonic()
            with (logdir/'stdout.log').open('x') as log,(logdir/'gpu.csv').open('x') as gpu,(logdir/'disk.jsonl').open('x') as disk:
                monitor=subprocess.Popen(['nvidia-smi','--query-gpu=timestamp,memory.used,utilization.gpu','--format=csv','--loop-ms=1000'],stdout=gpu,stderr=subprocess.STDOUT)
                try:
                    child=subprocess.Popen([str(Path(os.environ['LAYERPANO_NATIVE_PREFIX'])/'bin/time'),'-v','-o',str(logdir/'time.txt')]+cmd,cwd=CHECKOUT,env=env,stdout=log,stderr=subprocess.STDOUT)
                    job=dict(pid=child.pid,argv=cmd,cwd=str(CHECKOUT),started_utc=utc())
                    b.save(logdir/'job.json',job)
                    print(json.dumps(dict(event='stage_started',stage=stage,**job)),flush=True)
                    while True:
                        disk.write(json.dumps(dict(utc=utc(),free_bytes=shutil.disk_usage(ROOT).free))+'\n');disk.flush()
                        try: rc=child.wait(timeout=15); break
                        except subprocess.TimeoutExpired: pass
                finally: monitor.terminate();monitor.wait()
            result=dict(actual_child_os_exit=rc,ended_utc=utc(),wall_seconds=time.monotonic()-start)
            b.save(logdir/'exit.json',result)
            if rc: raise RuntimeError(f'{stage} actual OS exit {rc}; no reroll; see {logdir}')
            n.validate(stage,data)
            b.save(logdir/'validated.json',dict(stage=stage,utc=utc(),validation='native_pilot.validate',**result))
            state['completed'].append(stage);b.save(ROOT/'state.json',state)
            print(json.dumps(dict(event='stage_validated',stage=stage,**result)),flush=True)
        assert all(e.inventory(Path(p))==v for p,v in before.items()),'Protected source tree changed'
        final=final_ply(data/'scene')
        b.save(ROOT/'result.json',dict(status='completed',provenance=info['provenance'],final_ply=str(final),
               final_sha256=e.sha(final),source_protection_exact=True,completed=state['completed'],utc=utc(),
               output_inventory=e.inventory(data)))
        state['status']='completed';code=0
    except Exception as exc:
        state.update(status='failed',error=repr(exc));raise
    finally:
        state['ended_utc']=utc();b.save(ROOT/'state.json',state)
        b.save(ROOT/'driver-exit.json',dict(exit=code,utc=utc(),pid=os.getpid()))
        subprocess.run(['tmux','wait-for','-S',EVENT],check=False)
    return code


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--execute',action='store_true');a=p.parse_args()
    sys.exit(main(a.execute))
